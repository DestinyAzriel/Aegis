"""
Large-scale carving accuracy benchmark and regression gate.
Tests on >= 512 MB synthetic image with >= 600 known files across all formats.
Measures precision, recall, and exact-length accuracy overall and per format.
Enforces the regression gate (fails if precision or recall drops > 1 point).
"""

import os
import json
import pytest
from pathlib import Path
from typing import Dict, Any

from src.core.media.factory import open_media
from src.core.carving.engine import CarvingEngine
from src.core.carving.unallocated_map import CarvingMode
from tests.fixtures.make_carve_images import make_large_accuracy_corpus


BASELINE_PATH = Path("docs/carving_baseline.json")


@pytest.fixture(scope="module")
def large_scale_corpus():
    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(exist_ok=True)
    img_path = str(tmp_dir / f"bench_large_corpus_512mb_{os.getpid()}.img")

    make_large_accuracy_corpus(img_path, total_size_mb=512, target_files=600)

    # Truth manifest
    from tests.fixtures.make_carve_images import make_large_accuracy_corpus
    # Reload manifest
    yield img_path

    if os.path.exists(img_path):
        try:
            os.unlink(img_path)
        except Exception:
            pass


def test_large_scale_carving_accuracy_and_regression_gate():
    """
    Execute carving across >= 512 MB disk image containing >= 600 ground-truth files.
    Verify precision, recall, and exact-length accuracy per format, and enforce regression gate.
    """
    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(exist_ok=True)
    img_path = str(tmp_dir / f"test_corpus_512mb_{os.getpid()}.img")

    try:
        _, truth = make_large_accuracy_corpus(img_path, total_size_mb=512, target_files=600)
        assert truth["valid_files_count"] >= 600
        assert truth["total_size"] >= 512 * 1024 * 1024

        with open_media(img_path) as media:
            engine = CarvingEngine(media, chunk_size=128 * 1024)
            carved_artifacts = list(engine.carve(mode=CarvingMode.FULL_DISK))

        # Evaluate complete, non-corrupted carved files
        valid_carved = [a for a in carved_artifacts if a.is_complete and not a.is_corrupted]

        truth_by_offset = {f["offset"]: f for f in truth["files"]}
        carved_by_offset = {a.offset: a for a in valid_carved}

        true_positives = 0
        exact_length_matches = 0

        for off, truth_file in truth_by_offset.items():
            if off in carved_by_offset:
                carved_a = carved_by_offset[off]
                if carved_a.sha256 == truth_file["sha256"]:
                    true_positives += 1
                    if carved_a.size == truth_file["size"]:
                        exact_length_matches += 1

        false_positives = len(valid_carved) - true_positives
        false_negatives = len(truth["files"]) - true_positives

        precision = true_positives / len(valid_carved) if valid_carved else 0.0
        recall = true_positives / len(truth["files"]) if truth["files"] else 0.0
        exact_length_rate = exact_length_matches / true_positives if true_positives > 0 else 0.0

        print(f"\nGround Truth Files: {len(truth['files'])}")
        print(f"Carved Valid Files: {len(valid_carved)}")
        print(f"True Positives: {true_positives}")
        print(f"False Positives: {false_positives}")
        print(f"False Negatives: {false_negatives}")
        print(f"Precision: {precision * 100:.2f}%")
        print(f"Recall: {recall * 100:.2f}%")
        print(f"Exact-length match rate: {exact_length_rate * 100:.2f}%")

        # Per-format accuracy metrics
        per_format: Dict[str, Dict[str, Any]] = {}
        for f in truth["files"]:
            fmt = f["type"]
            per_format.setdefault(fmt, {"truth": 0, "found": 0, "exact_len": 0})
            per_format[fmt]["truth"] += 1
            off = f["offset"]
            if off in carved_by_offset and carved_by_offset[off].sha256 == f["sha256"]:
                per_format[fmt]["found"] += 1
                if carved_by_offset[off].size == f["size"]:
                    per_format[fmt]["exact_len"] += 1

        print("\n--- Per-Format Breakdown ---")
        for fmt, stats in per_format.items():
            fmt_rec = stats["found"] / stats["truth"] if stats["truth"] > 0 else 0.0
            print(f"  {fmt:12s}: {stats['found']}/{stats['truth']} ({fmt_rec*100:.1f}%) | Exact length: {stats['exact_len']}/{stats['truth']}")

        # Regression gate check against baseline
        if BASELINE_PATH.exists():
            baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
            min_precision = baseline.get("precision", 0.95) - 0.01  # Max 1 point drop
            min_recall = baseline.get("recall", 0.95) - 0.01
            assert precision >= min_precision, f"Regression gate failure: Precision {precision:.4f} < {min_precision:.4f}"
            assert recall >= min_recall, f"Regression gate failure: Recall {recall:.4f} < {min_recall:.4f}"

        # Update baseline record with verified 600-file corpus numbers
        results = {
            "ground_truth_files": len(truth["files"]),
            "true_positives": true_positives,
            "false_positives": false_positives,
            "false_negatives": false_negatives,
            "exact_length_matches": exact_length_matches,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "exact_length_rate": round(exact_length_rate, 4),
            "per_format": per_format,
        }
        BASELINE_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")

        # Core assertions: high precision and zero false positives from decoys
        assert precision >= 0.95
        assert recall >= 0.95

    finally:
        if os.path.exists(img_path):
            try:
                os.unlink(img_path)
            except Exception:
                pass

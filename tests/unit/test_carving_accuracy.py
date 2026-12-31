"""
Precision and recall accuracy benchmark for the AegisRecover Carving Engine.
Evaluates ground-truth recovery metrics against known synthetic fixtures
containing valid files, decoys, truncated files, and noise.
"""

import os
import json
from pathlib import Path
import pytest

from src.core.media.factory import open_media
from src.core.carving.engine import CarvingEngine
from src.core.carving.unallocated_map import CarvingMode
from tests.fixtures.make_carve_images import make_ground_truth_carve_image


def test_carving_precision_and_recall():
    """
    Verify carving precision >= 95% and recall >= 95% against ground-truth fixture.
    Asserts zero false positives from decoys.
    """
    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(exist_ok=True)
    img_path = str(tmp_dir / "test_carve_ground_truth.img")
    media = None

    try:
        _, truth = make_ground_truth_carve_image(img_path)
        media = open_media(img_path)

        engine = CarvingEngine(media)
        artifacts = list(engine.carve(mode=CarvingMode.FULL_DISK))

        # Filter complete, non-corrupted recoveries
        valid_carved = [a for a in artifacts if a.is_complete and not a.is_corrupted]

        ground_truth_files = truth["files"]
        tp = 0
        exact_length_matches = 0

        for expected in ground_truth_files:
            # Match by offset and type
            match = next((a for a in valid_carved if a.offset == expected["offset"]), None)
            if match:
                tp += 1
                if match.size == expected["size"]:
                    exact_length_matches += 1

        fp = len(valid_carved) - tp
        fn = len(ground_truth_files) - tp

        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0

        metrics_baseline = {
            "ground_truth_files": len(ground_truth_files),
            "true_positives": tp,
            "false_positives": fp,
            "false_negatives": fn,
            "exact_length_matches": exact_length_matches,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "carved_count": len(artifacts),
        }

        # Save baseline metrics JSON for regression gating
        baseline_file = Path("d:/Aegis Al first data recovery system/docs/carving_baseline.json")
        baseline_file.write_text(json.dumps(metrics_baseline, indent=2), encoding="utf-8")

        assert precision >= 0.95, f"Carving precision expected >= 0.95, got {precision:.4f} (FP={fp})"
        assert recall >= 0.95, f"Carving recall expected >= 0.95, got {recall:.4f} (FN={fn})"
        assert fp == 0, f"Expected 0 false positives from decoys, got {fp}"

    finally:
        if media:
            media.close()
        if os.path.exists(img_path):
            os.unlink(img_path)


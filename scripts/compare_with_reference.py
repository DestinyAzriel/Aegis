"""Compare Aegis recovered output folder against a reference tool output folder."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


def index_folder(root: Path) -> tuple[dict[str, list[dict]], list[dict]]:
    by_sha: dict[str, list[dict]] = {}
    records: list[dict] = []
    if not root.exists():
        return by_sha, records
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        data = p.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        rec = {
            "name": p.name,
            "rel_path": str(p.relative_to(root)),
            "size_bytes": len(data),
            "sha256": sha,
            "ext": p.suffix.lower(),
        }
        records.append(rec)
        by_sha.setdefault(sha, []).append(rec)
    return by_sha, records


SUPPORTED_CARVE_EXTS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".bmp",
    ".pdf",
    ".zip",
    ".docx",
    ".xlsx",
    ".pptx",
    ".mp4",
}


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--aegis-dir", required=True)
    parser.add_argument("--reference-dir", required=True)
    parser.add_argument("--manifest", default="")
    parser.add_argument("--out-json", required=True)
    args = parser.parse_args()

    aegis_dir = Path(args.aegis_dir)
    ref_dir = Path(args.reference_dir)
    manifest_arg = args.manifest
    out_json = Path(args.out_json)

    aegis_sha, aegis_recs = index_folder(aegis_dir)
    ref_sha, ref_recs = index_folder(ref_dir)

    truth_by_sha: dict[str, dict] = {}
    if manifest_arg and Path(manifest_arg).exists():
        m = json.loads(Path(manifest_arg).read_text(encoding="utf-8"))
        for item in m.get("files", []):
            truth_by_sha[item["sha256"]] = item

    aegis_set = set(aegis_sha.keys())
    ref_set = set(ref_sha.keys())
    both_shas = sorted(aegis_set & ref_set)
    ref_only_shas = sorted(ref_set - aegis_set)
    aegis_only_shas = sorted(aegis_set - ref_set)

    def classify_miss(ref_rec: dict) -> str:
        sha = ref_rec["sha256"]
        ext = ref_rec["ext"]
        truth = truth_by_sha.get(sha)
        if truth:
            if truth.get("overwritten"):
                return "overwritten"
            if "fragmented" in str(truth.get("intended_state", "")):
                return "fragmented"
            if truth.get("intended_state") == "existing":
                return "existing_file_excluded_by_default"
        if ext not in SUPPORTED_CARVE_EXTS:
            return "unsupported_format"
        return "parser_gap"

    ref_only_classified = [{**ref_sha[sha][0], "classification": classify_miss(ref_sha[sha][0])} for sha in ref_only_shas]
    summary = {
        "aegis_dir": str(aegis_dir),
        "reference_dir": str(ref_dir),
        "ground_truth_manifest": manifest_arg or None,
        "counts": {
            "aegis_total_files": len(aegis_recs),
            "reference_total_files": len(ref_recs),
            "both_unique_hashes": len(both_shas),
            "reference_only_unique_hashes": len(ref_only_classified),
            "aegis_only_unique_hashes": len(aegis_only_shas),
        },
        "reference_only_items": ref_only_classified,
        "aegis_only_items": [aegis_sha[s][0] for s in aegis_only_shas],
    }

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary["counts"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

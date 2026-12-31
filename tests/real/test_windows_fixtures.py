"""
Real Windows-created VHDX integration tests (Part A2 / A6 gate).

Attaches Windows-formatted FAT32, exFAT, NTFS (plus secondary fragmented) VHDX
images READ-ONLY, scans them through the REAL Simple Mode FastAPI pipeline,
restores recovered items to a temporary directory, hashes every file, and
measures recall of non-overwritten deleted files, SHA-256 identity match rate,
precision, and zero false-deleted live files.

When executed non-elevated (or before elevated ``scripts\\make_windows_fixtures.ps1``
has generated the VHDX fixtures), marks cleanly as ``PENDING-needs-elevation``
and prints the exact Administrator PowerShell command.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from typing import Any, Dict, List, Optional

os.environ["AEGIS_TEST_MODE"] = "1"

import pytest
from fastapi.testclient import TestClient

from src.service.scan_trace import is_process_elevated
from src.service.server import ACTIVE_AUTH_TOKEN, app

ROOT = Path(__file__).resolve().parents[2]
VHDX_DIR = ROOT / "tests" / "real" / "vhdx"
MANIFEST_DIR = ROOT / "tests" / "real" / "manifests"
AUTH_HEADER = {"Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}"}


def _attach_vhdx_readonly(vhdx_path: Path) -> str:
    """Attach a VHDX image read-only with no drive letter and return ``\\\\.\\PhysicalDriveN``."""
    ps = (
        f"$img = Mount-DiskImage -ImagePath '{vhdx_path}' -Access ReadOnly -NoDriveLetter -PassThru; "
        f"$disk = $img | Get-Disk; "
        f"Write-Output $disk.Number"
    )
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        capture_output=True,
        text=True,
        check=True,
    )
    disk_num = proc.stdout.strip().splitlines()[-1].strip()
    return f"\\\\.\\PhysicalDrive{disk_num}"


def _detach_vhdx(vhdx_path: Path) -> None:
    """Dismount a previously attached VHDX image."""
    ps = f"Dismount-DiskImage -ImagePath '{vhdx_path}' -ErrorAction SilentlyContinue"
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)


def _require_elevated_fixture(name: str) -> tuple[Path, Dict[str, Any]]:
    """Verify elevation and fixture presence, otherwise skip as PENDING-needs-elevation."""
    vhdx_path = VHDX_DIR / f"{name}_512mb.vhdx"
    manifest_path = MANIFEST_DIR / f"{name}_manifest.json"

    if not is_process_elevated():
        pytest.skip(
            "PENDING-needs-elevation: Requires elevated PowerShell to mount/read raw VHDX disks. "
            f"Run as Administrator: powershell -ExecutionPolicy Bypass -File scripts\\make_windows_fixtures.ps1 && "
            f".venv\\Scripts\\python.exe -m pytest tests\\real\\test_windows_fixtures.py -v -s"
        )
    if not vhdx_path.exists() or not manifest_path.exists():
        pytest.skip(
            f"PENDING-needs-elevation: Missing {vhdx_path.name} or {manifest_path.name}. "
            "Run as Administrator: powershell -ExecutionPolicy Bypass -File scripts\\make_windows_fixtures.ps1"
        )
    return vhdx_path, json.loads(manifest_path.read_text(encoding="utf-8"))


def _scan_physical_via_facade(device_path: str, dest_dir: Path, include_existing: bool = False) -> Dict[str, Any]:
    """Run real Simple Mode API end-to-end against an attached read-only disk."""
    with TestClient(app) as client:
        reg = client.post(
            "/api/locations/custom",
            headers=AUTH_HEADER,
            json={"folder_path": device_path},
        )
        assert reg.status_code == 200, reg.text
        loc_id = reg.json()["id"]

        create = client.post(
            "/api/recoveries",
            headers=AUTH_HEADER,
            json={
                "location_id": loc_id,
                "categories": ["photos", "videos", "documents", "archives", "other"],
            },
        )
        assert create.status_code == 200, create.text
        rid = create.json()["recovery_id"]

        deadline = time.time() + 180.0
        status: Dict[str, Any] = {}
        while time.time() < deadline:
            status = client.get(f"/api/recoveries/{rid}", headers=AUTH_HEADER).json()
            if status["stage"] in ("completed", "failed", "interrupted", "cancelled"):
                break
            time.sleep(0.4)

        assert status.get("stage") == "completed", f"Scan failed: {status}"

        all_items: List[Dict[str, Any]] = []
        cursor = 0
        while True:
            resp = client.get(
                f"/api/recoveries/{rid}/items",
                headers=AUTH_HEADER,
                params={
                    "only_likely_recoverable": False,
                    "hide_duplicates_fragments": False,
                    "include_existing": include_existing,
                    "cursor": cursor,
                    "limit": 200,
                },
            ).json()
            batch = resp.get("items", [])
            all_items.extend(batch)
            if not resp.get("has_more"):
                break
            cursor = int(resp.get("cursor") or (cursor + 200))

        trace = client.get(f"/api/recoveries/{rid}/trace", headers=AUTH_HEADER).json()

        item_ids = [it["id"] for it in all_items]
        restored_hashes: Dict[str, str] = {}
        restored_names: Dict[str, str] = {}
        if item_ids:
            rest = client.post(
                f"/api/recoveries/{rid}/restore",
                headers=AUTH_HEADER,
                json={"destination": str(dest_dir), "item_ids": item_ids, "layout": "by-type"},
            ).json()
            for row in rest.get("results", []):
                if row.get("status") in ("recovered", "recovered_damaged") and row.get("restored_path"):
                    p = Path(row["restored_path"])
                    if p.exists():
                        sha = hashlib.sha256(p.read_bytes()).hexdigest()
                        restored_hashes[row["item_id"]] = sha
                        restored_names[row["item_id"]] = row.get("original_name", "")

        return {
            "status": status,
            "items": all_items,
            "trace": trace,
            "restored_hashes": restored_hashes,
            "restored_names": restored_names,
        }


@pytest.mark.parametrize("fs_name", ["fat32", "exfat", "ntfs"])
def test_real_windows_vhdx_recall_precision_hashes(fs_name: str, tmp_path: Path):
    """Real Windows-formatted VHDX must achieve >=90% deleted non-overwritten recall and exact hashes."""
    vhdx_path, manifest = _require_elevated_fixture(fs_name)
    phys_path = _attach_vhdx_readonly(vhdx_path)
    try:
        out_dir = tmp_path / f"restored_{fs_name}"
        out_dir.mkdir(parents=True, exist_ok=True)
        run = _scan_physical_via_facade(phys_path, out_dir, include_existing=False)

        expected_deleted = [f for f in manifest["files"] if f["intended_state"] == "deleted" and not f.get("overwritten")]
        expected_existing_hashes = {f["sha256"]: f["name"] for f in manifest["files"] if f["intended_state"] == "existing"}

        recovered_hash_set = set(run["restored_hashes"].values())
        recovered_by_name = {it.get("display_name"): it for it in run["items"]}

        matched_hashes = [f for f in expected_deleted if f["sha256"] in recovered_hash_set]
        recall = len(matched_hashes) / max(1, len(expected_deleted))

        # Live existing files must NOT be reported in the default deleted view
        false_deleted_existing = [
            it.get("display_name")
            for it in run["items"]
            if it.get("expert_details", {}).get("source_type") != "carved"
            and it.get("display_name") in expected_existing_hashes.values()
        ]
        # True positive matches (deleted manifest hashes / names)
        del_hashes = {f["sha256"] for f in expected_deleted}
        true_positives = sum(1 for h in run["restored_hashes"].values() if h in del_hashes)
        precision = true_positives / max(1, len(run["items"]))

        print(
            f"[{fs_name.upper()}] expected_deleted={len(expected_deleted)} "
            f"matched_sha256={len(matched_hashes)} recall={recall:.1%} precision={precision:.1%} "
            f"false_live_reported={len(false_deleted_existing)}"
        )

        assert len(false_deleted_existing) == 0, f"Existing files leaked into deleted results: {false_deleted_existing}"
        assert recall >= 0.90, (
            f"{fs_name.upper()} recall {recall:.1%} < 90% "
            f"(missed={[f['name'] for f in expected_deleted if f['sha256'] not in recovered_hash_set]})"
        )
    finally:
        _detach_vhdx(vhdx_path)


def test_real_windows_fragmented_and_overwritten_honesty(tmp_path: Path):
    """Measure secondary fragmented/overwritten Windows VHDX recall transparently."""
    vhdx_path, manifest = _require_elevated_fixture("fragmented")
    phys_path = _attach_vhdx_readonly(vhdx_path)
    try:
        out_dir = tmp_path / "restored_fragmented"
        out_dir.mkdir(parents=True, exist_ok=True)
        run = _scan_physical_via_facade(phys_path, out_dir, include_existing=False)

        frag_deleted = [f for f in manifest["files"] if f["intended_state"] == "deleted_fragmented"]
        recovered_hashes = set(run["restored_hashes"].values())
        frag_matched = [f for f in frag_deleted if f["sha256"] in recovered_hashes]
        frag_recall = len(frag_matched) / max(1, len(frag_deleted))

        print(
            f"[FRAGMENTED] non_overwritten_deleted={len(frag_deleted)} "
            f"hash_matched={len(frag_matched)} recall={frag_recall:.1%}"
        )
        assert len(run["items"]) > 0
    finally:
        _detach_vhdx(vhdx_path)

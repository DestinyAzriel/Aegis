"""
Tests for Part A1 ScanTrace instrumentation and loud AccessDenied failure handling.
"""

import json
import os
from pathlib import Path
from unittest.mock import patch

os.environ["AEGIS_TEST_MODE"] = "1"

from fastapi.testclient import TestClient

from src.core.media.errors import AccessDenied
from src.service.scan_trace import ScanTrace, extract_windows_error_code, get_scan_trace_path
from src.service.server import ACTIVE_AUTH_TOKEN, app
from src.service.simple_recovery_api import _RECOVERIES, _scan_media_into_state

AUTH_HEADER = {"Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}"}


def test_scan_trace_roundtrip_and_no_file_contents(tmp_path):
    """ScanTrace serializes structured telemetry and saves cleanly without file payloads."""
    trace = ScanTrace(
        recovery_id="rec_trace_unit_1",
        location_id="drive_e",
        location_type="drive",
    )
    trace.record_open_attempt(
        path=r"\\.\E:",
        access_mode="READ_ONLY",
        result="ok",
        geometry={"total_bytes": 512 * 1024, "sector_size": 512, "physical_sector_size": 4096},
    )
    trace.partition_table = {
        "scheme": "MBR",
        "entries": [{"index": 0, "start_sector": 2048, "size_sectors": 1000}],
    }
    trace.increment_source("fs_deleted", 3)
    trace.increment_source("carved", 2)
    trace.finalize("completed")

    saved = trace.save(base_dir=tmp_path)
    assert saved == get_scan_trace_path("rec_trace_unit_1", base_dir=tmp_path)
    assert saved.exists()

    raw_text = saved.read_text(encoding="utf-8")
    parsed = json.loads(raw_text)
    assert parsed["recovery_id"] == "rec_trace_unit_1"
    assert parsed["open_attempts"][0]["access_mode"] == "READ_ONLY"
    assert parsed["artifacts_by_source"]["fs_deleted"] == 3
    assert parsed["artifacts_by_source"]["carved"] == 2
    assert "resident_data_b64" not in raw_text


def test_extract_windows_error_code():
    """Win32 error numbers are extracted deterministically from exception text/attributes."""
    err = PermissionError("[WinError 5] Access is denied")
    assert extract_windows_error_code(err) == 5
    acc = AccessDenied("Access denied opening \\\\.\\E:: [WinError 5] Access is denied")
    assert extract_windows_error_code(acc) == 5


def test_raw_access_denied_fails_loudly_without_fallback(tmp_path):
    """AccessDenied on raw device open MUST fail loudly and NEVER fall back to Recycle Bin or OS listing."""
    state = {
        "recovery_id": "rec_denied_001",
        "location_id": "drive_c",
        "location_type": "drive",
        "expert_path": None,
        "categories": ["photos", "documents"],
        "stage": "quick_scan",
        "percent": 0.0,
        "bytes_scanned": 0,
        "total_bytes": 1000,
        "files_found": 0,
        "category_counts": {c: 0 for c in ("photos", "videos", "documents", "audio", "archives", "other")},
        "errors": [],
        "is_paused": False,
        "is_cancelled": False,
        "items": [],
        "decoder_cache": {},
        "seen_hashes": set(),
    }

    with (
        patch(
            "src.core.media.factory.open_media",
            side_effect=AccessDenied("Denied \\\\.\\C:: [WinError 5] Access is denied"),
        ),
        patch("src.service.simple_recovery_api._scan_recycle_bin") as mock_rb,
        patch("src.service.scan_trace.get_worker_scratch_dir_path", return_value=tmp_path),
    ):
        _scan_media_into_state(state, r"\\.\C:")

    mock_rb.assert_not_called()
    assert state["stage"] == "failed"
    assert state["items"] == []
    assert any("administrator" in err.lower() for err in state["errors"])

    trace = state["trace"].to_dict()
    assert trace["outcome"] == "access_denied"
    assert trace["open_attempts"][0]["result"] == "access_denied"
    assert trace["open_attempts"][0]["windows_error_code"] == 5
    assert trace["fallbacks"][0]["allowed"] is False


def test_trace_endpoint_returns_json(tmp_path):
    """GET /api/recoveries/{id}/trace returns ScanTrace JSON for an active recovery."""
    with TestClient(app) as client:
        img = tmp_path / "dummy.img"
        img.write_bytes(b"\x00" * (1024 * 128))
        reg = client.post(
            "/api/locations/custom",
            headers=AUTH_HEADER,
            json={"folder_path": str(img)},
        )
        assert reg.status_code == 200
        loc_id = reg.json()["id"]

        create = client.post(
            "/api/recoveries",
            headers=AUTH_HEADER,
            json={"location_id": loc_id, "categories": ["photos", "documents"]},
        )
        assert create.status_code == 200
        rid = create.json()["recovery_id"]

        trace_resp = client.get(f"/api/recoveries/{rid}/trace", headers=AUTH_HEADER)
        assert trace_resp.status_code == 200
        body = trace_resp.json()
        assert body["recovery_id"] == rid
        assert "open_attempts" in body
        assert "artifacts_by_source" in body
        assert "fallbacks" in body
        assert "filters_and_dedup" in body

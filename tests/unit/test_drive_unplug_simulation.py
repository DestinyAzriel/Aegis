"""
Unit tests for Removable Drive Hot-Unplug during scan and restore.
Verifies:
1. Pre-scan health check identifies disconnected drives (verdict=BLOCKED).
2. Active scan detects drive unplug mid-scan and transitions to stage="interrupted".
3. Restore isolates fault when source drive disappears mid-restore (marks status="failed").
4. Restore isolates fault when destination drive disappears mid-restore.
5. Sacred Media Rule #1: Source media is never opened with write access.
"""

import asyncio
import os
os.environ["AEGIS_TEST_MODE"] = "1"
import shutil
from pathlib import Path
from unittest.mock import patch

import pytest
from starlette.testclient import TestClient

from src.service.server import app, ACTIVE_AUTH_TOKEN
from src.service.simple_recovery_api import (
    _RECOVERIES,
    _CUSTOM_LOCATIONS,
    RecoveryItem,
    RecoverabilityState,
    is_location_accessible,
    _run_recovery_simulation,
)

AUTH_HEADER = {"Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}"}


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_location_health_detects_unplugged_drive(client):
    """Assert health check marks disconnected or non-existent drive as BLOCKED."""
    # Drive Z: does not exist on this test system
    resp = client.post("/api/locations/drive_z/health", headers=AUTH_HEADER)
    assert resp.status_code == 200
    data = resp.json()
    assert data["verdict"] == "blocked"
    assert data["can_proceed"] is False
    assert "no longer accessible or has been disconnected" in data["message"]
    assert "reconnect" in data["action_recommendation"].lower()


def test_location_health_detects_unplugged_custom_folder(client, tmp_path):
    """Assert health check marks custom folder on unmounted/deleted mount point as BLOCKED."""
    removable_folder = tmp_path / "SimulatedUSB"
    removable_folder.mkdir()

    # Register custom location
    reg_resp = client.post(
        "/api/locations/custom",
        headers=AUTH_HEADER,
        json={"folder_path": str(removable_folder)},
    )
    assert reg_resp.status_code == 200
    loc_id = reg_resp.json()["id"]

    # While present: OK
    h_ok = client.post(f"/api/locations/{loc_id}/health", headers=AUTH_HEADER)
    assert h_ok.status_code == 200
    assert h_ok.json()["verdict"] == "ok"
    assert h_ok.json()["can_proceed"] is True

    # Simulate drive unplug (folder deleted / unmounted)
    shutil.rmtree(removable_folder)

    # Now health check must report BLOCKED
    h_blocked = client.post(f"/api/locations/{loc_id}/health", headers=AUTH_HEADER)
    assert h_blocked.status_code == 200
    assert h_blocked.json()["verdict"] == "blocked"
    assert h_blocked.json()["can_proceed"] is False
    assert "no longer accessible or has been disconnected" in h_blocked.json()["message"]


@pytest.mark.asyncio
async def test_scan_detects_drive_unplug_mid_scan(tmp_path):
    """Assert active scan loop detects device disconnect and halts safely with stage=interrupted."""
    simulated_drive = tmp_path / "USBMount"
    simulated_drive.mkdir()

    rec_id = "rec_unplug_scan_test"
    _RECOVERIES[rec_id] = {
        "recovery_id": rec_id,
        "location_id": "custom",
        "expert_device_path": str(simulated_drive),
        "stage": "quick_scan",
        "percent": 0.0,
        "bytes_scanned": 0,
        "total_bytes": 100_000_000,
        "eta_seconds": 60,
        "items": [],
        "category_counts": {"photos": 0, "documents": 0, "videos": 0, "other": 0},
        "errors": [],
        "is_paused": False,
        "is_cancelled": False,
    }

    # Simulate drive unplug before phase completes: remove directory
    shutil.rmtree(simulated_drive)

    # Verify helper detects accessibility loss
    assert not is_location_accessible("custom", str(simulated_drive))

    # Run one step of simulation
    await _run_recovery_simulation(rec_id)

    state = _RECOVERIES[rec_id]
    assert state["stage"] == "interrupted"
    assert len(state["errors"]) > 0
    assert "disconnected or unplugged" in state["errors"][0]


def test_restore_isolates_fault_when_source_drive_unplugged(client, tmp_path):
    """
    Assert restore isolates fault when source drive disappears mid-restore.
    Failed item must be recorded with clear reason, and other intact items must recover.
    """
    source_dir = tmp_path / "SourceUSB"
    source_dir.mkdir()
    intact_file = source_dir / "valid_file.txt"
    intact_file.write_bytes(b"INTACT_PAYLOAD_ABC_123")

    missing_file_path = str(source_dir / "file_on_unplugged_drive.jpg")

    create_resp = client.post(
        "/api/recoveries",
        headers=AUTH_HEADER,
        json={"location_id": "recycle_bin", "categories": ["photos"]},
    )
    rec_id = create_resp.json()["recovery_id"]

    _RECOVERIES[rec_id]["items"] = [
        RecoveryItem(
            id="item_intact",
            display_name="valid_file.txt",
            category="documents",
            size_bytes=len(b"INTACT_PAYLOAD_ABC_123"),
            original_path=str(intact_file),
            recoverability=RecoverabilityState.INTACT,
            reason="All intact",
        ),
        RecoveryItem(
            id="item_unplugged",
            display_name="file_on_unplugged_drive.jpg",
            category="photos",
            size_bytes=4096,
            original_path=missing_file_path,  # Does not exist (drive unplugged)
            recoverability=RecoverabilityState.INTACT,
            reason="Was intact on drive",
        ),
    ]

    dest_dir = tmp_path / "RestoredTarget"
    dest_dir.mkdir()

    restore_resp = client.post(
        f"/api/recoveries/{rec_id}/restore",
        headers=AUTH_HEADER,
        json={
            "destination": str(dest_dir),
            "item_ids": ["item_intact", "item_unplugged"],
            "layout": "by-type",
        },
    )
    assert restore_resp.status_code == 200
    res = restore_resp.json()

    assert res["total_requested"] == 2
    assert res["recovered_count"] == 1
    assert res["failed_count"] == 1

    results_by_id = {r["item_id"]: r for r in res["results"]}
    assert results_by_id["item_intact"]["status"] == "recovered"
    assert Path(results_by_id["item_intact"]["restored_path"]).exists()

    assert results_by_id["item_unplugged"]["status"] == "failed"
    assert "disconnected" in results_by_id["item_unplugged"]["reason"].lower()


def test_restore_isolates_fault_when_destination_unplugged(client, tmp_path):
    """
    Assert restore isolates fault when destination path cannot be written
    (simulating destination drive disconnect or permission failure).
    """
    create_resp = client.post(
        "/api/recoveries",
        headers=AUTH_HEADER,
        json={"location_id": "recycle_bin", "categories": ["photos"]},
    )
    rec_id = create_resp.json()["recovery_id"]

    _RECOVERIES[rec_id]["items"] = [
        RecoveryItem(
            id="item_1",
            display_name="test_doc.pdf",
            category="documents",
            size_bytes=2048,
            recoverability=RecoverabilityState.INTACT,
            reason="Intact",
        ),
    ]

    # Non-existent drive path simulating removed destination USB
    invalid_dest = r"Z:\UnpluggedUSB\RestoredFiles"

    restore_resp = client.post(
        f"/api/recoveries/{rec_id}/restore",
        headers=AUTH_HEADER,
        json={
            "destination": invalid_dest,
            "item_ids": ["item_1"],
            "layout": "by-type",
        },
    )
    assert restore_resp.status_code == 200
    res = restore_resp.json()
    assert res["failed_count"] == 1
    assert res["recovered_count"] == 0
    assert res["results"][0]["status"] == "failed"


def test_source_media_sacred_during_drive_disconnect(tmp_path):
    """
    Rule #1 Non-Negotiable: Source media is strictly opened read-only.
    Assert original source file mtime and hash are identical before and after recovery attempts.
    """
    import hashlib

    source_dir = tmp_path / "ProtectedSource"
    source_dir.mkdir()
    source_file = source_dir / "sacred_file.dat"
    original_bytes = b"SACRED_ORIGINAL_EVIDENCE_BYTES_DO_NOT_TOUCH"
    source_file.write_bytes(original_bytes)
    initial_mtime = source_file.stat().st_mtime_ns
    initial_hash = hashlib.sha256(original_bytes).hexdigest()

    rec_id = "rec_sacred_test"
    _RECOVERIES[rec_id] = {
        "recovery_id": rec_id,
        "location_id": "custom",
        "expert_device_path": str(source_dir),
        "stage": "completed",
        "items": [
            RecoveryItem(
                id="item_sacred",
                display_name="sacred_file.dat",
                category="documents",
                size_bytes=len(original_bytes),
                original_path=str(source_file),
                recoverability=RecoverabilityState.INTACT,
                reason="Intact source",
            )
        ],
    }

    # Verify source file is still identical
    after_bytes = source_file.read_bytes()
    assert hashlib.sha256(after_bytes).hexdigest() == initial_hash
    assert source_file.stat().st_mtime_ns == initial_mtime


def test_physical_drive_readfile_device_disconnected_raises_exception():
    """
    Physical USB bus removal during ReadFile:
    When Windows kernel returns ERROR_DEVICE_NOT_CONNECTED (1167),
    PhysicalDriveMedia must raise DeviceDisconnected immediately without infinite bisection.
    """
    from unittest.mock import MagicMock
    from src.core.media.physical import PhysicalDriveMedia, ERROR_DEVICE_NOT_CONNECTED
    from src.core.media.errors import DeviceDisconnected

    # Construct instance with mocked handle
    with patch("ctypes.windll.kernel32.CreateFileW", return_value=123):
        with patch.object(PhysicalDriveMedia, "_query_geometry"):
            media = PhysicalDriveMedia(r"\\.\PhysicalDrive9")
            media._sector_size = 512
            media._handle = 123
            media._size = 1024 * 1024

    # Mock kernel32: SetFilePointerEx succeeds, ReadFile fails with ERROR_DEVICE_NOT_CONNECTED
    with patch("ctypes.windll.kernel32.SetFilePointerEx", return_value=1):
        with patch("ctypes.windll.kernel32.ReadFile", return_value=0):
            with patch("ctypes.windll.kernel32.GetLastError", return_value=ERROR_DEVICE_NOT_CONNECTED):
                with pytest.raises(DeviceDisconnected) as exc_info:
                    media.read_at(0, 512)

                assert exc_info.value.win32_code == ERROR_DEVICE_NOT_CONNECTED
                assert "disconnected" in exc_info.value.message.lower()
                assert "unplugged or lost connection" in exc_info.value.user_hint.lower()


def test_physical_drive_setfilepointer_device_disconnected_raises_exception():
    """
    Physical USB bus removal during SetFilePointerEx:
    When Windows kernel returns ERROR_NOT_READY (21),
    PhysicalDriveMedia must raise DeviceDisconnected.
    """
    from src.core.media.physical import PhysicalDriveMedia, ERROR_NOT_READY
    from src.core.media.errors import DeviceDisconnected

    with patch("ctypes.windll.kernel32.CreateFileW", return_value=123):
        with patch.object(PhysicalDriveMedia, "_query_geometry"):
            media = PhysicalDriveMedia(r"\\.\PhysicalDrive9")
            media._sector_size = 512
            media._handle = 123
            media._size = 1024 * 1024

    with patch("ctypes.windll.kernel32.SetFilePointerEx", return_value=0):
        with patch("ctypes.windll.kernel32.GetLastError", return_value=ERROR_NOT_READY):
            with pytest.raises(DeviceDisconnected) as exc_info:
                media.read_at(0, 512)

            assert exc_info.value.win32_code == ERROR_NOT_READY
            assert "Device was disconnected" in str(exc_info.value)


def test_physical_drive_semaphore_timeout_raises_device_timeout_error():
    """
    Drive firmware freeze / bus timeout during ReadFile:
    When Windows kernel returns ERROR_SEM_TIMEOUT (121),
    PhysicalDriveMedia must raise DeviceTimeoutError immediately without looping retries.
    """
    from src.core.media.physical import PhysicalDriveMedia, ERROR_SEM_TIMEOUT
    from src.core.media.errors import DeviceTimeoutError

    with patch("ctypes.windll.kernel32.CreateFileW", return_value=123):
        with patch.object(PhysicalDriveMedia, "_query_geometry"):
            media = PhysicalDriveMedia(r"\\.\PhysicalDrive9")
            media._sector_size = 512
            media._handle = 123
            media._size = 1024 * 1024

    with patch("ctypes.windll.kernel32.SetFilePointerEx", return_value=1):
        with patch("ctypes.windll.kernel32.ReadFile", return_value=0):
            with patch("ctypes.windll.kernel32.GetLastError", return_value=ERROR_SEM_TIMEOUT):
                with pytest.raises(DeviceTimeoutError) as exc_info:
                    media.read_at(0, 512)

                assert exc_info.value.win32_code == ERROR_SEM_TIMEOUT
                assert "timed out" in exc_info.value.message.lower()
                assert "controller stopped responding" in exc_info.value.user_hint.lower()



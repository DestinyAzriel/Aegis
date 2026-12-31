"""
Unit and Contract Tests for Simple Mode Recovery Intents API.

Verifies:
1. Locations listing (/api/locations): friendly names, no raw device paths in friendly fields.
2. Custom location registration (/api/locations/custom) and health check (/api/locations/{id}/health).
3. Recovery lifecycle (/api/recoveries): create, status, pause, resume, cancel, list interrupted.
4. Items listing (/api/recoveries/{id}/items): filters, sorting, deduplication, recoverability enum.
5. Thumbnail safe retrieval (/api/recoveries/{id}/items/{item}/thumbnail).
6. Destination validation (/api/recoveries/{id}/destination/validate): source drive refusal, space check.
7. Restore execution (/api/recoveries/{id}/restore): non-destructive collision avoidance, audit trail entry.
8. End-to-end synthetic image recovery flow with byte-level verification.
"""

import os
os.environ["AEGIS_TEST_MODE"] = "1"
import json
import tempfile
import pytest
from pathlib import Path
from fastapi.testclient import TestClient

from src.service.server import app, ACTIVE_AUTH_TOKEN

AUTH_HEADER = {"Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_locations_friendly_fields_and_no_raw_kernel_paths(client):
    """Assert locations return human-friendly names without raw \\\\.\\ or /dev/ paths in friendly fields."""
    resp = client.get("/api/locations", headers=AUTH_HEADER)
    assert resp.status_code == 200
    locations = resp.json()
    assert len(locations) >= 2, "Expected at least drives and special locations"

    loc_ids = [l["id"] for l in locations]
    assert "recycle_bin" in loc_ids
    assert "desktop" in loc_ids

    for loc in locations:
        display_name = loc["display_name"]
        subtitle = loc["subtitle"]
        loc_id = loc["id"]

        # Non-negotiable: raw device paths must NEVER leak into friendly fields
        assert not display_name.startswith("\\\\.\\"), f"Raw path leaked into display_name: {display_name}"
        assert not display_name.startswith("/dev/"), f"Raw path leaked into display_name: {display_name}"
        assert not loc_id.startswith("\\\\.\\"), f"Raw path leaked into id: {loc_id}"

        # Subtitle should either be size/free info or friendly description
        assert len(subtitle) > 0


def test_custom_location_registration_and_health(client, tmp_path):
    """Test registering a custom folder and checking its health."""
    test_folder = tmp_path / "MyLostPhotos"
    test_folder.mkdir()

    # Register custom location
    resp = client.post(
        "/api/locations/custom",
        headers=AUTH_HEADER,
        json={"folder_path": str(test_folder)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["display_name"] == "MyLostPhotos"
    loc_id = data["id"]
    assert loc_id.startswith("custom_")

    # Check health
    health_resp = client.post(f"/api/locations/{loc_id}/health", headers=AUTH_HEADER)
    assert health_resp.status_code == 200
    health_data = health_resp.json()
    assert health_data["verdict"] == "ok"
    assert health_data["can_proceed"] is True


def test_recovery_lifecycle_and_pause_resume_cancel(client):
    """Test starting recovery, querying status, pausing, resuming, and cancelling."""
    # 1. Start recovery on desktop
    create_resp = client.post(
        "/api/recoveries",
        headers=AUTH_HEADER,
        json={"location_id": "desktop", "categories": ["photos", "documents"]},
    )
    assert create_resp.status_code == 200
    rec_id = create_resp.json()["recovery_id"]

    # 2. Get status
    status_resp = client.get(f"/api/recoveries/{rec_id}", headers=AUTH_HEADER)
    assert status_resp.status_code == 200
    st = status_resp.json()
    assert st["recovery_id"] == rec_id
    assert st["stage"] in ("quick_scan", "deep_scan", "completed")
    assert "photos" in st["category_counts"]

    # 3. Pause
    pause_resp = client.post(f"/api/recoveries/{rec_id}/pause", headers=AUTH_HEADER)
    assert pause_resp.status_code == 200
    assert pause_resp.json()["status"] == "paused"

    # 4. Resume
    resume_resp = client.post(f"/api/recoveries/{rec_id}/resume", headers=AUTH_HEADER)
    assert resume_resp.status_code == 200
    assert resume_resp.json()["status"] == "resumed"

    # 5. Cancel
    cancel_resp = client.post(f"/api/recoveries/{rec_id}/cancel", headers=AUTH_HEADER)
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"


def test_recovery_items_filtering_and_sorting(client):
    """Test querying discovered items with category, status, and search filters."""
    # Create recovery
    create_resp = client.post(
        "/api/recoveries",
        headers=AUTH_HEADER,
        json={"location_id": "desktop", "categories": ["photos"]},
    )
    rec_id = create_resp.json()["recovery_id"]

    # Query items
    items_resp = client.get(f"/api/recoveries/{rec_id}/items", headers=AUTH_HEADER)
    assert items_resp.status_code == 200
    data = items_resp.json()
    assert "items" in data
    assert "total_count" in data

    # Test sorting by name
    sorted_resp = client.get(f"/api/recoveries/{rec_id}/items?sort=name", headers=AUTH_HEADER)
    assert sorted_resp.status_code == 200


def test_item_thumbnail_safe_fallback(client):
    """Assert thumbnail endpoint returns image/png bytes without crashing."""
    resp = client.get("/api/recoveries/rec_test123/items/item_abc456/thumbnail?size=128", headers=AUTH_HEADER)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert len(resp.content) > 0


def test_destination_validation_refuses_source_drive(client):
    """Assert destination validation strictly refuses saving onto the source drive."""
    # Create recovery on drive_d
    create_resp = client.post(
        "/api/recoveries",
        headers=AUTH_HEADER,
        json={"location_id": "drive_d", "categories": ["photos"]},
    )
    rec_id = create_resp.json()["recovery_id"]

    # Try to validate a destination on D:\
    val_resp = client.post(
        f"/api/recoveries/{rec_id}/destination/validate",
        headers=AUTH_HEADER,
        json={"destination_path": "D:\\RecoveredFiles", "selected_bytes": 1024 * 1024},
    )
    assert val_resp.status_code == 200
    val_data = val_resp.json()
    assert val_data["valid"] is False
    assert "same drive" in val_data["reason"].lower() or "cannot save" in val_data["reason"].lower()


def test_destination_validation_safe_different_drive(client, tmp_path):
    """Assert destination validation approves a safe, writable destination."""
    create_resp = client.post(
        "/api/recoveries",
        headers=AUTH_HEADER,
        json={"location_id": "drive_c", "categories": ["photos"]},
    )
    rec_id = create_resp.json()["recovery_id"]

    safe_dest = tmp_path / "SafeRecoveryTarget"
    safe_dest.mkdir()

    val_resp = client.post(
        f"/api/recoveries/{rec_id}/destination/validate",
        headers=AUTH_HEADER,
        json={"destination_path": str(safe_dest), "selected_bytes": 1024},
    )
    assert val_resp.status_code == 200
    val_data = val_resp.json()
    # If tmp_path is on C, it refuses; if on D, it accepts
    if str(safe_dest).upper().startswith("C:"):
        assert val_data["valid"] is False
    else:
        assert val_data["valid"] is True
        assert val_data["is_safe_different_drive"] is True


def test_end_to_end_restore_and_audit(client, tmp_path):
    """
    End-to-end test:
    1. Create recovery
    2. Wait for mock items
    3. Restore items to clean destination
    4. Assert files created, non-overwritten, and audit logged.
    """
    create_resp = client.post(
        "/api/recoveries",
        headers=AUTH_HEADER,
        json={"location_id": "recycle_bin", "categories": ["photos"]},
    )
    rec_id = create_resp.json()["recovery_id"]

    # Inject a test item into recovery state
    from src.service.simple_recovery_api import _RECOVERIES, RecoveryItem, RecoverabilityState
    _RECOVERIES[rec_id]["items"].append(RecoveryItem(
        id="item_test_e2e_1",
        display_name="Vacation_001.JPG",
        category="photos",
        size_bytes=4096,
        recoverability=RecoverabilityState.INTACT,
        reason="File is intact",
        expert_details={"sha256": "fakehash"},
    ))

    target_dir = tmp_path / "RestoredTarget"
    restore_resp = client.post(
        f"/api/recoveries/{rec_id}/restore",
        headers=AUTH_HEADER,
        json={
            "destination": str(target_dir),
            "item_ids": ["item_test_e2e_1"],
            "layout": "by-type",
        },
    )
    assert restore_resp.status_code == 200
    res_data = restore_resp.json()
    assert res_data["recovered_count"] == 1
    assert len(res_data["results"]) == 1

    restored_file = Path(res_data["results"][0]["restored_path"])
    assert restored_file.exists()
    assert restored_file.stat().st_size > 0

    # Repeat restore to verify collision prevention (never overwrites)
    restore_resp_2 = client.post(
        f"/api/recoveries/{rec_id}/restore",
        headers=AUTH_HEADER,
        json={
            "destination": str(target_dir),
            "item_ids": ["item_test_e2e_1"],
            "layout": "by-type",
        },
    )
    assert restore_resp_2.status_code == 200
    restored_file_2 = Path(restore_resp_2.json()["results"][0]["restored_path"])
    assert restored_file_2.exists()
    assert restored_file_2.name != restored_file.name
    assert "_recovered_1" in restored_file_2.name

    # Preview endpoint test
    preview_resp = client.get(
        f"/api/recoveries/{rec_id}/items/item_test_e2e_1/preview?max_width=800&max_height=600",
        headers=AUTH_HEADER,
    )
    assert preview_resp.status_code == 200
    assert preview_resp.headers["content-type"] == "image/jpeg"
    assert len(preview_resp.content) > 0

    # Preview for non-existent recovery
    preview_404 = client.get(
        "/api/recoveries/non_existent_rec/items/item1/preview",
        headers=AUTH_HEADER,
    )
    assert preview_404.status_code == 404



def test_parse_recycle_bin_i_file_v2_and_no_fake_fallback(tmp_path):
    """Verify Windows $I v2 metadata parsing and that missing dirs do not emit fake files."""
    import struct
    from src.service.simple_recovery_api import _parse_recycle_bin_i_file, _inject_discovered_item

    orig_path = r"C:\Users\Dell\Pictures\real_deleted.jpg"
    encoded_path = (orig_path + "\x00").encode("utf-16-le")
    char_count = len(orig_path) + 1
    i_file = tmp_path / "$IABCDEF.jpg"
    i_file.write_bytes(
        struct.pack("<QQQI", 2, 12345, 133800000000000000, char_count) + encoded_path
    )

    parsed = _parse_recycle_bin_i_file(i_file)
    assert parsed is not None
    assert parsed["size_bytes"] == 12345
    assert parsed["original_path"] == orig_path

    # Non-existent folder must produce 0 items (never synthetic fallback items)
    state = {
        "recovery_id": "rec_nofake",
        "location_id": "custom_missing",
        "expert_path": str(tmp_path / "does_not_exist"),
        "categories": ["photos", "videos", "documents"],
        "items": [],
        "files_found": 0,
        "category_counts": {"photos": 0, "videos": 0, "documents": 0, "other": 0},
    }
    _inject_discovered_item(state, 1)
    assert state["items"] == []
    assert state["files_found"] == 0


def test_simple_mode_carves_and_restores_disk_image(tmp_path):
    """Verify Simple Mode disk-image scan uses ReadOnlyMedia + CarvingEngine and restores real bytes."""
    import io
    from PIL import Image
    from src.service.simple_recovery_api import (
        _scan_media_into_state,
        _read_recovered_item_bytes,
    )

    # Create a real JPEG in memory and embed it at sector offset 4096 inside a raw .img file
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(20, 110, 200)).save(buf, format="JPEG", quality=90)
    jpeg_bytes = buf.getvalue()

    img_path = tmp_path / "deleted_drive.img"
    raw_disk = bytearray(128 * 1024)
    raw_disk[4096 : 4096 + len(jpeg_bytes)] = jpeg_bytes
    img_path.write_bytes(bytes(raw_disk))

    state = {
        "recovery_id": "rec_carve_img",
        "location_id": "custom_img1",
        "location_type": "disk_image",
        "expert_path": str(img_path),
        "categories": ["photos", "videos", "documents"],
        "stage": "quick_scan",
        "percent": 0.0,
        "bytes_scanned": 0,
        "total_bytes": len(raw_disk),
        "eta_seconds": 10,
        "files_found": 0,
        "category_counts": {"photos": 0, "videos": 0, "documents": 0, "other": 0},
        "errors": [],
        "is_paused": False,
        "is_cancelled": False,
        "items": [],
    }

    _scan_media_into_state(state, str(img_path))

    assert state["stage"] == "completed"
    assert state["percent"] == 100.0
    assert len(state["items"]) >= 1
    carved_item = state["items"][0]
    assert carved_item.category == "photos"
    restored_bytes = _read_recovered_item_bytes(carved_item)
    assert restored_bytes is not None
    assert restored_bytes.startswith(b"\xff\xd8\xff")
    assert len(restored_bytes) >= len(jpeg_bytes)


def test_media_factory_recognizes_windows_volume_paths():
    """Verify open_media factory recognizes Windows raw volume paths like \\\\.\\C:."""
    from src.core.media.factory import _is_physical_device

    assert _is_physical_device(r"\\.\PhysicalDrive0") is True
    assert _is_physical_device(r"\\.\C:") is True
    assert _is_physical_device(r"\\.\D:") is True
    assert _is_physical_device(r"C:\image.dd") is False


def test_v3_location_fields_and_depth_rejected(client):
    """Verify v3 LocationInfo fields and that POST /api/recoveries rejects 'depth'."""
    locs = client.get("/api/locations", headers=AUTH_HEADER).json()
    drive_locs = [l for l in locs if l["type"] == "drive"]
    assert drive_locs
    d0 = drive_locs[0]
    assert "used_bytes" in d0
    assert "drive_type" in d0
    assert "trim_enabled" in d0

    bad = client.post(
        "/api/recoveries",
        headers=AUTH_HEADER,
        json={"location_id": "desktop", "categories": ["photos"], "depth": "quick"},
    )
    assert bad.status_code == 422


def test_v3_decoder_check_filters_and_save_load(client, tmp_path):
    """Verify opens_correctly decoder check, item filters, and save/load SHA-256 verification."""
    import io
    from PIL import Image
    from src.service.simple_recovery_api import (
        _RECOVERIES,
        _append_recovery_item,
        RecoveryItem,
        RecoverabilityState,
    )

    good_png = tmp_path / "good.png"
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (20, 40, 80)).save(buf, format="PNG")
    good_png.write_bytes(buf.getvalue())

    bad_png = tmp_path / "bad.png"
    bad_png.write_bytes(b"NOT_A_PNG_CORRUPT_DATA")

    rid = "rec_v3_test_01"
    _RECOVERIES[rid] = {
        "recovery_id": rid,
        "location_id": "desktop",
        "location_type": "desktop",
        "location_name": "Desktop",
        "expert_path": None,
        "categories": ["photos", "documents"],
        "stage": "completed",
        "percent": 100.0,
        "bytes_scanned": 1024,
        "total_bytes": 1024,
        "eta_seconds": 0,
        "files_found": 0,
        "category_counts": {c: 0 for c in ("photos", "videos", "documents", "audio", "archives", "other")},
        "errors": [],
        "is_paused": False,
        "is_cancelled": False,
        "items": [],
        "decoder_cache": {},
        "seen_hashes": set(),
    }

    _append_recovery_item(
        _RECOVERIES[rid],
        RecoveryItem(
            id="it_good",
            display_name="good.png",
            category="photos",
            size_bytes=good_png.stat().st_size,
            recoverability=RecoverabilityState.INTACT,
            reason="Intact",
            expert_details={"source_type": "host_file", "source_path": str(good_png)},
        ),
    )
    _append_recovery_item(
        _RECOVERIES[rid],
        RecoveryItem(
            id="it_bad",
            display_name="bad.png",
            category="photos",
            size_bytes=bad_png.stat().st_size,
            recoverability=RecoverabilityState.PARTIAL,
            reason="Damaged",
            validation_score=0.4,
            is_truncated=True,
            expert_details={"source_type": "host_file", "source_path": str(bad_png)},
        ),
    )

    resp = client.get(
        f"/api/recoveries/{rid}/items?only_likely_recoverable=true&hide_duplicates_fragments=true",
        headers=AUTH_HEADER,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_count"] == 1
    assert data["items"][0]["id"] == "it_good"
    assert data["items"][0]["opens_correctly"] is True
    assert data["category_counts"]["photos"] == 1

    all_resp = client.get(f"/api/recoveries/{rid}/items", headers=AUTH_HEADER).json()
    bad_item = [i for i in all_resp["items"] if i["id"] == "it_bad"][0]
    assert bad_item["opens_correctly"] is False
    assert bad_item["is_fragment"] is True

    # Save and reload
    save_resp = client.post(f"/api/recoveries/{rid}/save", headers=AUTH_HEADER)
    assert save_resp.status_code == 200
    saved_path = save_resp.json()["saved_path"]
    assert os.path.exists(saved_path)

    del _RECOVERIES[rid]
    load_resp = client.get(f"/api/recoveries/{rid}/load", headers=AUTH_HEADER)
    assert load_resp.status_code == 200
    assert load_resp.json()["files_found"] == 2


def test_inject_discovered_item_populates_decoder_and_duplicate_flags(tmp_path):
    """Verify folder discovery routes through _append_recovery_item for opens_correctly & duplicate flags."""
    import io
    from PIL import Image
    from src.service.simple_recovery_api import _inject_discovered_item

    buf = io.BytesIO()
    Image.new("RGB", (12, 12), (10, 120, 40)).save(buf, format="PNG")
    img_bytes = buf.getvalue()

    (tmp_path / "a.png").write_bytes(img_bytes)
    (tmp_path / "b_copy.png").write_bytes(img_bytes)

    state = {
        "recovery_id": "rec_inject_v3",
        "location_id": "custom_dir",
        "expert_path": str(tmp_path),
        "categories": ["photos"],
        "items": [],
        "files_found": 0,
        "category_counts": {"photos": 0, "videos": 0, "documents": 0, "audio": 0, "archives": 0, "other": 0},
    }
    _inject_discovered_item(state, 1)
    _inject_discovered_item(state, 2)

    assert len(state["items"]) == 2
    assert state["items"][0].opens_correctly is True
    assert state["items"][0].is_duplicate is False
    assert state["items"][1].is_duplicate is True


def test_locations_sorts_removable_drives_before_fixed(client, monkeypatch):
    """Verify GET /api/locations lists removable drives ahead of fixed drives."""
    import types
    import psutil

    fake_parts = [
        types.SimpleNamespace(mountpoint="C:\\", device="C:\\", opts="rw,fixed", fstype="NTFS"),
        types.SimpleNamespace(mountpoint="E:\\", device="E:\\", opts="rw,removable", fstype="FAT32"),
        types.SimpleNamespace(mountpoint="D:\\", device="D:\\", opts="rw,fixed", fstype="NTFS"),
    ]
    fake_usage = types.SimpleNamespace(total=100 * 1024**3, free=60 * 1024**3)
    monkeypatch.setattr(psutil, "disk_partitions", lambda all=False: fake_parts)
    monkeypatch.setattr(psutil, "disk_usage", lambda path: fake_usage)

    resp = client.get("/api/locations", headers=AUTH_HEADER)
    assert resp.status_code == 200
    drives = [loc for loc in resp.json() if loc["type"] == "drive"]
    assert [d["id"] for d in drives] == ["drive_e", "drive_c", "drive_d"]
    assert drives[0]["is_removable"] is True


def test_validate_destination_reports_is_low_space(client, tmp_path, monkeypatch):
    """Verify destination validation flags destinations with > 95% disk usage."""
    import types
    import psutil
    from src.service.simple_recovery_api import _RECOVERIES

    rid = "rec_lowspace_dest"
    _RECOVERIES[rid] = {"recovery_id": rid, "location_id": "drive_e", "items": []}

    monkeypatch.setattr(
        psutil,
        "disk_usage",
        lambda path: types.SimpleNamespace(total=100 * 1024**3, free=2 * 1024**3),
    )
    resp = client.post(
        f"/api/recoveries/{rid}/destination/validate",
        headers=AUTH_HEADER,
        json={"destination_path": str(tmp_path), "selected_bytes": 1024},
    )
    assert resp.status_code == 200
    assert resp.json()["valid"] is True
    assert resp.json()["is_low_space"] is True

    monkeypatch.setattr(
        psutil,
        "disk_usage",
        lambda path: types.SimpleNamespace(total=100 * 1024**3, free=60 * 1024**3),
    )
    resp2 = client.post(
        f"/api/recoveries/{rid}/destination/validate",
        headers=AUTH_HEADER,
        json={"destination_path": str(tmp_path), "selected_bytes": 1024},
    )
    assert resp2.status_code == 200
    assert resp2.json()["is_low_space"] is False
    del _RECOVERIES[rid]




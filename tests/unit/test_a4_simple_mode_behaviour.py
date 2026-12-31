"""
Tests for Part A4 Simple Mode product behaviour:
- Deleted-only default listing (hides existing files unless include_existing=True)
- Honest deleted vs FS-entries vs carved breakdown counts
- Matched-existing duplicate count tracking
- Friendly carved names ("Recovered Photo 001.jpg", etc.)
- NTFS raw scan $Recycle.Bin $I/$R pairing for BOTH "In the Recycle Bin" and "Emptied from the Recycle Bin"
"""

from __future__ import annotations

import hashlib
import os
import struct

os.environ["AEGIS_TEST_MODE"] = "1"

from fastapi.testclient import TestClient

from src.service.server import ACTIVE_AUTH_TOKEN, app
from src.service.simple_recovery_api import (
    _RECOVERIES,
    RecoverabilityState,
    RecoveryItem,
    _append_recovery_item,
    _scan_media_into_state,
)

AUTH_HEADER = {"Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}"}


def test_items_hide_existing_and_report_breakdown_counts(tmp_path):
    """By default /items excludes existing & matched-existing files and exposes accurate breakdown counts."""
    with TestClient(app) as client:
        d = tmp_path / "dummy_img.img"
        d.write_bytes(b"\x00" * 65536)
        reg = client.post("/api/locations/custom", headers=AUTH_HEADER, json={"folder_path": str(d)})
        loc_id = reg.json()["id"]
        create = client.post(
            "/api/recoveries",
            headers=AUTH_HEADER,
            json={"location_id": loc_id, "categories": ["photos", "documents"]},
        )
        rid = create.json()["recovery_id"]
        state = _RECOVERIES[rid]
        state["items"].clear()
        state["category_counts"] = {c: 0 for c in ("photos", "videos", "documents", "audio", "archives", "other")}
        state["files_found"] = 0

        _append_recovery_item(
            state,
            RecoveryItem(
                id="item_live_1",
                display_name="existing_doc.docx",
                category="documents",
                size_bytes=12000,
                recoverability=RecoverabilityState.INTACT,
                reason="Currently exists on this drive.",
                is_existing=True,
                source_kind="existing",
            ),
        )
        _append_recovery_item(
            state,
            RecoveryItem(
                id="item_del_1",
                display_name="deleted_photo.jpg",
                category="photos",
                size_bytes=24000,
                recoverability=RecoverabilityState.INTACT,
                reason="Deleted entry intact.",
                is_existing=False,
                source_kind="deleted",
            ),
        )
        _append_recovery_item(
            state,
            RecoveryItem(
                id="item_carved_1",
                display_name="Recovered Photo 001.jpg",
                category="photos",
                size_bytes=18000,
                recoverability=RecoverabilityState.INTACT,
                reason="Recovered intact from free space.",
                is_existing=False,
                source_kind="carved",
            ),
        )
        _append_recovery_item(
            state,
            RecoveryItem(
                id="item_matched_1",
                display_name="Recovered Document 001.docx",
                category="documents",
                size_bytes=12000,
                recoverability=RecoverabilityState.INTACT,
                reason="Matched live file.",
                is_existing=False,
                is_matched_existing=True,
                source_kind="carved",
            ),
        )

        # Default request excludes live existing & matched-existing files (sorted case-insensitively by name)
        resp_default = client.get(f"/api/recoveries/{rid}/items", headers=AUTH_HEADER).json()
        names_default = [i["display_name"] for i in resp_default["items"]]
        assert names_default == ["deleted_photo.jpg", "Recovered Photo 001.jpg"]
        assert resp_default["deleted_total_count"] == 2
        assert resp_default["fs_deleted_count"] == 1
        assert resp_default["carved_count"] == 1
        assert resp_default["existing_total_count"] == 1
        assert resp_default["matched_existing_count"] == 1

        # include_existing=true shows all 4 items
        resp_all = client.get(
            f"/api/recoveries/{rid}/items",
            headers=AUTH_HEADER,
            params={"include_existing": True},
        ).json()
        assert len(resp_all["items"]) == 4


def test_ntfs_raw_scan_pairs_in_bin_and_emptied_recycle_bin(tmp_path):
    """Raw NTFS scan detects both ALLOCATED in-bin and DELETED emptied-bin $I/$R pairs with original names."""
    # Build minimal NTFS image with /$Recycle.Bin/S-1-5-21/ holding live $I1/$R1 and deleted $I2/$R2
    cluster_size = 1024
    rec_size = 1024
    img = bytearray(64 * 1024)
    img[3:7] = b"NTFS"
    struct.pack_into("<H", img, 11, 512)
    img[13] = 2
    struct.pack_into("<Q", img, 40, 128)
    struct.pack_into("<Q", img, 48, 2)  # $MFT at cluster 2 (0x800)
    img[64] = 0xF6
    img[510:512] = b"\x55\xAA"

    def make_rec(flags: int, attrs: bytes) -> bytes:
        r = bytearray(rec_size)
        r[0:4] = b"FILE"
        struct.pack_into("<HH", r, 4, 48, 3)
        struct.pack_into("<HH", r, 20, 56, flags)
        r[56 : 56 + len(attrs)] = attrs
        struct.pack_into("<I", r, 56 + len(attrs), 0xFFFFFFFF)
        usn = b"\x02\x00"
        r[48:50] = usn
        r[50:52] = r[510:512]
        r[52:54] = r[1022:1024]
        r[510:512] = usn
        r[1022:1024] = usn
        return bytes(r)

    def make_res_attr(atype: int, payload: bytes) -> bytes:
        hdr = bytearray(24)
        total = (24 + len(payload) + 7) & ~7
        struct.pack_into("<II", hdr, 0, atype, total)
        struct.pack_into("<IH", hdr, 16, len(payload), 24)
        out = bytearray(total)
        out[0:24] = hdr
        out[24 : 24 + len(payload)] = payload
        return bytes(out)

    def make_fn(parent_id: int, name: str) -> bytes:
        fn = bytearray(66 + len(name) * 2)
        struct.pack_into("<Q", fn, 0, parent_id)
        fn[64] = len(name)
        fn[65] = 1
        fn[66:] = name.encode("utf-16-le")
        return bytes(fn)

    def make_i_v2(orig_path: str, size: int) -> bytes:
        return struct.pack("<QQQI", 2, size, 133800000000000000, len(orig_path) + 1) + (orig_path + "\x00").encode("utf-16-le")

    mft_base = 2 * cluster_size
    # Record 5: root
    img[mft_base + 5 * rec_size : mft_base + 6 * rec_size] = make_rec(0x03, make_res_attr(0x30, make_fn(5, ".")))
    # Record 10: $Recycle.Bin dir
    img[mft_base + 10 * rec_size : mft_base + 11 * rec_size] = make_rec(0x03, make_res_attr(0x30, make_fn(5, "$Recycle.Bin")))
    # Record 11: SID subdir
    img[mft_base + 11 * rec_size : mft_base + 12 * rec_size] = make_rec(0x03, make_res_attr(0x30, make_fn(10, "S-1-5-21-1000")))

    # Live in Recycle Bin: $IAAAA1.pdf & $RAAAA1.pdf
    p1 = b"%PDF-1.4 IN_BIN_CONTENT"
    img[mft_base + 12 * rec_size : mft_base + 13 * rec_size] = make_rec(
        0x01,
        make_res_attr(0x30, make_fn(11, "$IAAAA1.pdf")) + make_res_attr(0x80, make_i_v2(r"C:\Docs\InBinReport.pdf", len(p1))),
    )
    img[mft_base + 13 * rec_size : mft_base + 14 * rec_size] = make_rec(
        0x01,
        make_res_attr(0x30, make_fn(11, "$RAAAA1.pdf")) + make_res_attr(0x80, p1),
    )

    # Emptied from Recycle Bin: deleted $IBBBB2.pdf & deleted $RBBBB2.pdf
    p2 = b"%PDF-1.4 EMPTIED_BIN_CONTENT"
    img[mft_base + 14 * rec_size : mft_base + 15 * rec_size] = make_rec(
        0x00,
        make_res_attr(0x30, make_fn(11, "$IBBBB2.pdf")) + make_res_attr(0x80, make_i_v2(r"C:\Docs\EmptiedReport.pdf", len(p2))),
    )
    img[mft_base + 15 * rec_size : mft_base + 16 * rec_size] = make_rec(
        0x00,
        make_res_attr(0x30, make_fn(11, "$RBBBB2.pdf")) + make_res_attr(0x80, p2),
    )

    img_file = tmp_path / "ntfs_rb.img"
    img_file.write_bytes(bytes(img))

    state = {
        "recovery_id": "rec_ntfs_rb_test",
        "location_id": "custom_img",
        "location_type": "disk_image",
        "expert_path": str(img_file),
        "categories": ["documents"],
        "stage": "quick_scan",
        "percent": 0.0,
        "bytes_scanned": 0,
        "total_bytes": len(img),
        "files_found": 0,
        "category_counts": {c: 0 for c in ("photos", "videos", "documents", "audio", "archives", "other")},
        "errors": [],
        "is_paused": False,
        "is_cancelled": False,
        "items": [],
        "decoder_cache": {},
        "seen_hashes": set(),
    }
    _scan_media_into_state(state, str(img_file))

    items = state["items"]
    by_name = {i.display_name: i for i in items}
    assert "InBinReport.pdf" in by_name
    assert by_name["InBinReport.pdf"].source_kind == "recycle_in_bin"
    assert "EmptiedReport.pdf" in by_name
    assert by_name["EmptiedReport.pdf"].source_kind == "recycle_emptied"

"""
TDD Regression tests for Part A3 core engine & facade fixes.
Written BEFORE fixes to verify each defect fails deterministically, then passes after the fix.
"""

from __future__ import annotations

import hashlib
import io
import os
import struct
import zipfile
from pathlib import Path
from unittest.mock import patch

os.environ["AEGIS_TEST_MODE"] = "1"

import pytest

from src.core.carving.deduplication import CarvingDeduplicator
from src.core.carving.engine import CarvingEngine
from src.core.carving.unallocated_map import CarvingMode
from src.core.filesystems.fat.bpb import FatBpb
from src.core.filesystems.fat.directory import lfn_checksum, parse_fat_directory_entries
from src.core.filesystems.fat.parser import FatFileSystem
from src.core.filesystems.index import FileSystemIndex
from src.core.filesystems.model import DataRun, FsNode, NodeKind, NodeState, Recoverability
from src.core.filesystems.ntfs.parser import NtfsFileSystem
from src.core.media.base import ReadOnlyMedia
from src.core.media.factory import open_media
from src.core.partition import get_partition_map
from src.service.simple_recovery_api import _resolve_media_target


class TrackingBufferMedia(ReadOnlyMedia):
    """ReadOnlyMedia test helper over in-memory bytes recording all read offsets."""

    def __init__(self, data: bytes, sector_size: int = 512):
        super().__init__()
        self._buf = data
        self._sec = sector_size
        self.read_offsets: list[tuple[int, int]] = []

    @property
    def size(self) -> int:
        return len(self._buf)

    @property
    def sector_size(self) -> int:
        return self._sec

    @property
    def physical_sector_size(self) -> int:
        return self._sec

    @property
    def identity(self) -> dict:
        return {"path": "mem://tracking", "serial": "0001"}

    @property
    def is_physical(self) -> bool:
        return False

    def _read_aligned(self, aligned_offset: int, aligned_length: int) -> bytes:
        self.read_offsets.append((aligned_offset, aligned_length))
        return self._buf[aligned_offset : aligned_offset + aligned_length]

    def close(self) -> None:
        self._is_closed = True


def _make_docx_payload(seed_text: str) -> bytes:
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>',
        )
        zf.writestr("word/document.xml", f"<w:document>{seed_text * 400}</w:document>")
    return bio.getvalue()


def _build_fat32_image_zeroed_deleted_chain(file_payload: bytes, filename: str = "Report_Deleted_MultiCluster.pdf") -> bytes:
    """Build a valid FAT32 volume image where deleted multi-cluster file has zeroed FAT chain (Windows behavior)."""
    bps = 512
    spc = 1
    reserved = 32
    num_fats = 2
    spf = 32
    total_sectors = 2048
    root_cluster = 2

    img = bytearray(total_sectors * bps)
    # Boot sector
    img[0:3] = b"\xEB\x58\x90"
    img[3:11] = b"MSWIN4.1"
    struct.pack_into("<H", img, 11, bps)
    img[13] = spc
    struct.pack_into("<H", img, 14, reserved)
    img[16] = num_fats
    struct.pack_into("<H", img, 19, 0)
    img[21] = 0xF8
    struct.pack_into("<H", img, 22, 0)
    struct.pack_into("<I", img, 32, total_sectors)
    struct.pack_into("<I", img, 36, spf)
    struct.pack_into("<I", img, 44, root_cluster)
    img[82:90] = b"FAT32   "
    img[510:512] = b"\x55\xAA"

    fat_start = reserved * bps
    data_start = (reserved + num_fats * spf) * bps

    # FAT[0], FAT[1], FAT[2]=EOC (root dir)
    for f_off in (fat_start, fat_start + spf * bps):
        struct.pack_into("<III", img, f_off, 0x0FFFFFF8, 0x0FFFFFFF, 0x0FFFFFFF)

    # Write deleted file payload contiguously in clusters 4..(4+N-1); leave FAT entries 0 (Windows Shift+Delete!)
    start_clus = 4
    needed = (len(file_payload) + bps - 1) // bps
    payload_off = data_start + (start_clus - 2) * bps
    img[payload_off : payload_off + len(file_payload)] = file_payload

    # Build LFN + deleted 8.3 entry in root directory (cluster 2)
    root_off = data_start + (root_cluster - 2) * bps
    sfn = bytearray(b"REPORT~1PDF")
    orig_sfn = bytes(sfn)
    chk = lfn_checksum(orig_sfn)

    # Encode 2 LFN entries cleanly (marked deleted 0xE5 as Windows does)
    name_utf16 = filename.encode("utf-16-le") + b"\x00\x00"
    while len(name_utf16) % 26 != 0:
        name_utf16 += b"\xff\xff"
    num_lfn = len(name_utf16) // 26
    cursor = root_off
    for seq_idx in range(num_lfn, 0, -1):
        chunk = name_utf16[(seq_idx - 1) * 26 : seq_idx * 26]
        lfn_ent = bytearray(32)
        lfn_ent[0] = 0xE5  # deleted LFN sequence byte
        lfn_ent[1:11] = chunk[0:10]
        lfn_ent[11] = 0x0F
        lfn_ent[13] = chk
        lfn_ent[14:26] = chunk[10:22]
        lfn_ent[28:32] = chunk[22:26]
        img[cursor : cursor + 32] = lfn_ent
        cursor += 32

    sfn[0] = 0xE5  # deleted SFN
    sfn_ent = bytearray(32)
    sfn_ent[0:11] = sfn
    sfn_ent[11] = 0x20
    struct.pack_into("<H", sfn_ent, 20, (start_clus >> 16) & 0xFFFF)
    struct.pack_into("<H", sfn_ent, 26, start_clus & 0xFFFF)
    struct.pack_into("<I", sfn_ent, 28, len(file_payload))
    img[cursor : cursor + 32] = sfn_ent

    return bytes(img)


def _exfat_entry_checksum(entry_set_bytes: bytes) -> int:
    checksum = 0
    for idx, b in enumerate(entry_set_bytes):
        if idx in (2, 3):
            continue
        checksum = (((checksum & 1) << 15) | (checksum >> 1)) + b
        checksum &= 0xFFFF
    return checksum


def _make_exfat_entry_set(
    name: str,
    start_cluster: int,
    size_bytes: int,
    *,
    in_use: bool = True,
    is_dir: bool = False,
    no_fat_chain: bool = True,
) -> bytes:
    name_u16 = name.encode("utf-16-le")
    name_slots = max(1, (len(name_u16) + 29) // 30)
    sec_count = 1 + name_slots
    buf = bytearray(32 * (1 + sec_count))

    # 0x85 / 0x05 File Entry
    buf[0] = 0x85 if in_use else 0x05
    buf[1] = sec_count
    attrs = 0x0010 if is_dir else 0x0020
    struct.pack_into("<H", buf, 4, attrs)

    # 0xC0 / 0x40 Stream Extension
    buf[32] = 0xC0 if in_use else 0x40
    buf[33] = 0x03 if no_fat_chain else 0x01  # bit0 AllocationPossible, bit1 NoFatChain
    buf[35] = len(name)
    struct.pack_into("<Q", buf, 32 + 8, size_bytes)
    struct.pack_into("<I", buf, 32 + 20, start_cluster)
    struct.pack_into("<Q", buf, 32 + 24, size_bytes)

    # 0xC1 / 0x41 File Name entries
    for s in range(name_slots):
        off = (2 + s) * 32
        buf[off] = 0xC1 if in_use else 0x41
        chunk = name_u16[s * 30 : (s + 1) * 30]
        buf[off + 2 : off + 2 + len(chunk)] = chunk

    chk = _exfat_entry_checksum(bytes(buf))
    struct.pack_into("<H", buf, 2, chk)
    return bytes(buf)


def _build_exfat_image_nofatchain(
    alloc_payload: bytes,
    deleted_payload: bytes,
    nested_deleted_payload: bytes,
) -> bytes:
    """Build an exFAT volume image with Allocation Bitmap (0x81), NoFatChain=1 live & deleted files, and deleted subdir."""
    bps = 512
    spc = 2
    cluster_size = bps * spc  # 1024 B clusters
    fat_offset_sec = 24
    fat_len_sec = 8
    heap_offset_sec = 40
    total_clusters = 256
    total_sectors = heap_offset_sec + total_clusters * spc

    img = bytearray(total_sectors * bps)
    img[0:3] = b"\xEB\x76\x90"
    img[3:11] = b"EXFAT   "
    struct.pack_into("<Q", img, 72, total_sectors)
    struct.pack_into("<I", img, 80, fat_offset_sec)
    struct.pack_into("<I", img, 84, fat_len_sec)
    struct.pack_into("<I", img, 88, heap_offset_sec)
    struct.pack_into("<I", img, 92, total_clusters)
    struct.pack_into("<I", img, 96, 4)  # root_cluster = 4
    img[108] = 9   # 512 B sectors
    img[109] = 1   # 2 sectors/cluster = 1024 B clusters
    img[110] = 1
    img[510:512] = b"\x55\xAA"

    heap_off = heap_offset_sec * bps

    def clus_off(c: int) -> int:
        return heap_off + (c - 2) * cluster_size

    # Cluster 2: Allocation Bitmap (32 bytes = 256 clusters)
    # Mark cluster 2 (bitmap), 3 (upcase), 4 (root), and alloc_payload clusters (10..) as IN USE (1)
    # Leave deleted_payload (20..), deleted subdir (30), and nested deleted (31..) as FREE (0)
    bitmap = bytearray(total_clusters // 8)

    def mark_alloc(start_c: int, count: int) -> None:
        for c in range(start_c, start_c + count):
            idx = c - 2
            bitmap[idx // 8] |= (1 << (idx % 8))

    mark_alloc(2, 1)  # bitmap
    mark_alloc(3, 1)  # upcase
    mark_alloc(4, 1)  # root dir

    alloc_clus = 10
    alloc_need = (len(alloc_payload) + cluster_size - 1) // cluster_size
    mark_alloc(alloc_clus, alloc_need)
    img[clus_off(alloc_clus) : clus_off(alloc_clus) + len(alloc_payload)] = alloc_payload

    del_clus = 20
    img[clus_off(del_clus) : clus_off(del_clus) + len(deleted_payload)] = deleted_payload

    del_dir_clus = 30
    nested_clus = 31
    img[clus_off(nested_clus) : clus_off(nested_clus) + len(nested_deleted_payload)] = nested_deleted_payload

    img[clus_off(2) : clus_off(2) + len(bitmap)] = bitmap

    # Root directory (cluster 4) entries:
    # 0x81 Allocation Bitmap entry (32 bytes)
    root_buf = bytearray()
    bm_ent = bytearray(32)
    bm_ent[0] = 0x81
    struct.pack_into("<I", bm_ent, 20, 2)
    struct.pack_into("<Q", bm_ent, 24, len(bitmap))
    root_buf.extend(bm_ent)

    # Allocated live file (NoFatChain=1)
    root_buf.extend(_make_exfat_entry_set("live_doc.docx", alloc_clus, len(alloc_payload), in_use=True, no_fat_chain=True))
    # Deleted multi-cluster root file (NoFatChain=1)
    root_buf.extend(_make_exfat_entry_set("deleted_budget_2025.xlsx", del_clus, len(deleted_payload), in_use=False, no_fat_chain=True))
    # Deleted subdirectory (NoFatChain=1)
    root_buf.extend(_make_exfat_entry_set("DeletedSubfolder", del_dir_clus, cluster_size, in_use=False, is_dir=True, no_fat_chain=True))
    img[clus_off(4) : clus_off(4) + len(root_buf)] = root_buf

    # Deleted subdir cluster 30 contains nested deleted file
    sub_buf = _make_exfat_entry_set(
        "nested_photo.jpg",
        nested_clus,
        len(nested_deleted_payload),
        in_use=False,
        no_fat_chain=True,
    )
    img[clus_off(del_dir_clus) : clus_off(del_dir_clus) + len(sub_buf)] = sub_buf

    return bytes(img)


def test_get_partition_map_volume_vbr_skips_tail_gpt_seek(tmp_path):
    """VBR volume sector 0 must be recognized without reading tail sector (backup GPT stall)."""
    img_bytes = _build_exfat_image_nofatchain(b"A" * 2048, b"B" * 3072, b"C" * 1500)
    tracker = TrackingBufferMedia(img_bytes, sector_size=512)
    tail_threshold = (tracker.size // 512 - 4) * 512

    with patch("src.core.partition.open_media", return_value=tracker):
        pmap = get_partition_map(r"\\.\E:")

    tail_reads = [off for off, _ in tracker.read_offsets if off >= tail_threshold]
    assert tail_reads == [], f"Tail sectors read unnecessarily on VBR volume: {tail_reads}"
    assert pmap.get("partitions"), "Expected single volume entry for VBR"
    assert pmap["partitions"][0]["start_sector"] == 0


def test_resolve_media_target_routes_drive_root_and_raw_device():
    """Windows drive roots picked via folder picker & \\\\.\\ devices must resolve to raw ReadOnlyMedia targets."""
    drive_state = {
        "location_id": "custom_e_folder",
        "location_type": "custom_folder",
        "expert_path": "E:\\",
    }
    raw_state = {
        "location_id": "custom_phys",
        "location_type": "custom_folder",
        "expert_path": r"\\.\PhysicalDrive9",
    }
    if os.name == "nt":
        assert _resolve_media_target(drive_state) == r"\\.\E:"
    assert _resolve_media_target(raw_state) == r"\\.\PhysicalDrive9"


def test_fat32_deleted_multicluster_zeroed_fat_chain_recovers_full_sha256():
    """Deleted FAT32 multi-cluster file with zeroed FAT chain reconstructs all clusters contiguously."""
    payload = b"%PDF-1.4\n" + (b"FAT32_MULTICLUSTER_BODY_" * 300) + b"\n%%EOF\n"
    expected_sha = hashlib.sha256(payload).hexdigest()
    img = _build_fat32_image_zeroed_deleted_chain(payload, filename="Long Deleted Quarterly Report.pdf")
    media = TrackingBufferMedia(img)

    fs = FatFileSystem(media)
    fs.mount()
    nodes = list(fs.walk())
    target = next((n for n in nodes if "Long Deleted Quarterly Report.pdf" in n.name), None)
    assert target is not None, f"Deleted LFN node missing: {[n.name for n in nodes]}"
    assert target.state == NodeState.DELETED
    assert sum(r.length_bytes for r in target.data_runs) == len(payload)

    recovered = b"".join(fs.open_data(target))[: target.size_bytes]
    assert hashlib.sha256(recovered).hexdigest() == expected_sha


def test_exfat_nofatchain_deleted_and_bitmap_and_deleted_subdir():
    """exFAT must load Allocation Bitmap, recover full NoFatChain live & deleted runs, and walk deleted subdirs."""
    alloc_docx = _make_docx_payload("LIVE_ALLOCATED_")
    del_xlsx = _make_docx_payload("DELETED_XLSX_MULTI_")
    nested_del = b"\xFF\xD8\xFF\xE0" + (b"EXFAT_NESTED_JPEG_" * 140) + b"\xFF\xD9"

    img = _build_exfat_image_nofatchain(alloc_docx, del_xlsx, nested_del)
    media = TrackingBufferMedia(img)

    fs = FatFileSystem(media)
    fs.mount()
    assert fs.allocation_bitmap() is not None and len(fs.allocation_bitmap()) > 0

    nodes = list(fs.walk())
    by_name = {n.name: n for n in nodes}

    assert "live_doc.docx" in by_name
    live_node = by_name["live_doc.docx"]
    assert live_node.state == NodeState.ALLOCATED
    assert sum(r.length_bytes for r in live_node.data_runs) == len(alloc_docx)

    assert "deleted_budget_2025.xlsx" in by_name
    del_node = by_name["deleted_budget_2025.xlsx"]
    assert del_node.state == NodeState.DELETED
    del_bytes = b"".join(fs.open_data(del_node))[: del_node.size_bytes]
    assert hashlib.sha256(del_bytes).hexdigest() == hashlib.sha256(del_xlsx).hexdigest()

    assert "nested_photo.jpg" in by_name, f"Deleted subfolder child missing: {list(by_name)}"
    nested_node = by_name["nested_photo.jpg"]
    nested_bytes = b"".join(fs.open_data(nested_node))[: nested_node.size_bytes]
    assert hashlib.sha256(nested_bytes).hexdigest() == hashlib.sha256(nested_del).hexdigest()


def test_fat_orphaned_deleted_lfn_does_not_corrupt_next_allocated_file():
    """Orphaned deleted LFN entries (0xE5) must not rename the subsequent allocated SFN."""
    raw = bytearray()
    # Orphan deleted LFN entry belonging to an overwritten file
    lfn = bytearray(32)
    lfn[0] = 0xE5
    name_u16 = "WrongOldName.txt".encode("utf-16-le") + b"\x00\x00"
    while len(name_u16) < 26:
        name_u16 += b"\xff\xff"
    lfn[1:11] = name_u16[0:10]
    lfn[11] = 0x0F
    lfn[13] = 0xAB
    lfn[14:26] = name_u16[10:22]
    lfn[28:32] = name_u16[22:26]
    raw.extend(lfn)

    # Followed immediately by an allocated 8.3 entry
    sfn = bytearray(32)
    sfn[0:11] = b"KEEPME  TXT"
    sfn[11] = 0x20
    struct.pack_into("<H", sfn, 26, 3)
    struct.pack_into("<I", sfn, 28, 128)
    raw.extend(sfn)

    parsed = parse_fat_directory_entries(bytes(raw), "FAT32")
    assert len(parsed) == 1
    assert parsed[0]["is_deleted"] is False
    assert parsed[0]["name"] == "KEEPME.TXT"


def test_fat_orphaned_deleted_lfn_before_live_lfn_sequence():
    """Orphaned deleted LFN right before an active LFN (0x41) must NOT merge into live filename."""
    raw = bytearray()
    # Orphan deleted LFN entry
    orphan_lfn = bytearray(32)
    orphan_lfn[0] = 0xE5
    orphan_u16 = "StaleDeletedGarbage_".encode("utf-16-le")
    orphan_lfn[1:11] = orphan_u16[0:10]
    orphan_lfn[11] = 0x0F
    orphan_lfn[13] = 0xAA
    orphan_lfn[14:26] = orphan_u16[10:22]
    orphan_lfn[28:32] = orphan_u16[22:26]
    raw.extend(orphan_lfn)

    # Followed immediately by an active 1-slot LFN + SFN
    sfn_name = b"BUDGET~1DOC"
    chk = lfn_checksum(sfn_name)
    live_lfn = bytearray(32)
    live_lfn[0] = 0x41
    live_u16 = ("Budget.docx\x00".encode("utf-16-le") + b"\xff" * 26)[:26]
    live_lfn[1:11] = live_u16[0:10]
    live_lfn[11] = 0x0F
    live_lfn[13] = chk
    live_lfn[14:26] = live_u16[10:22]
    live_lfn[28:32] = live_u16[22:26]
    raw.extend(live_lfn)

    sfn = bytearray(32)
    sfn[0:11] = sfn_name
    sfn[11] = 0x20
    struct.pack_into("<H", sfn, 26, 5)
    struct.pack_into("<I", sfn, 28, 2048)
    raw.extend(sfn)

    parsed = parse_fat_directory_entries(bytes(raw), "FAT32")
    assert len(parsed) == 1
    assert parsed[0]["name"] == "Budget.docx"


def test_carving_deduplicator_and_ooxml_carving_works():
    """CarvingEngine with CarvingDeduplicator active must link duplicates without AttributeError."""
    payload = _make_docx_payload("CARVED_DOCX_TEST_")
    img = bytearray(256 * 1024)
    img[16384 : 16384 + len(payload)] = payload
    media = TrackingBufferMedia(bytes(img))

    dedup = CarvingDeduplicator()
    dedup.register_known_file(hashlib.sha256(payload).hexdigest(), "node_existing_1")
    engine = CarvingEngine(media, deduplicator=dedup)
    arts = list(engine.carve(mode=CarvingMode.FULL_DISK))

    assert len(arts) >= 1
    docx_hits = [a for a in arts if a.extension == "docx"]
    assert docx_hits, f"Expected DOCX subtype classification, got {[a.file_type for a in arts]}"
    assert docx_hits[0].linked_node_id == "node_existing_1"


def test_physical_volume_length_prefers_ioctl_disk_get_length_info():
    """PhysicalDriveMedia must use IOCTL_DISK_GET_LENGTH_INFO so logical volume sizes match volume length."""
    import ctypes
    from src.core.media.physical import PhysicalDriveMedia, IOCTL_DISK_GET_DRIVE_GEOMETRY_EX, IOCTL_STORAGE_QUERY_PROPERTY

    fake_calls = []

    def fake_dev_io(handle, code, in_buf, in_sz, out_buf, out_sz, bytes_ret, ov):
        fake_calls.append(code)
        if code == 0x0007405C:  # IOCTL_DISK_GET_LENGTH_INFO
            ctypes.memmove(out_buf, ctypes.byref(ctypes.c_int64(60 * 1024 * 1024)), 8)
            return 1
        if code == IOCTL_DISK_GET_DRIVE_GEOMETRY_EX:
            # Whole disk size is larger (e.g. 64 MB) than partition/volume length (60 MB)
            raw = bytearray(ctypes.sizeof(ctypes.c_int64) * 6)
            struct.pack_into("<I", raw, 8, 512)
            struct.pack_into("<q", raw, 24, 64 * 1024 * 1024)
            n = min(len(raw), out_sz)
            ctypes.memmove(out_buf, bytes(raw[:n]), n)
            return 1
        if code == IOCTL_STORAGE_QUERY_PROPERTY:
            return 0
        return 0

    pm = object.__new__(PhysicalDriveMedia)
    pm._handle = 1234
    pm._size = 0
    pm._sector_size = 512
    pm._physical_sector_size = 512

    fake_kernel32 = type("K32", (), {"DeviceIoControl": staticmethod(fake_dev_io)})()
    if hasattr(ctypes, "windll"):
        with patch.object(ctypes.windll, "kernel32", fake_kernel32):
            pm._query_geometry()
        assert pm._size == 60 * 1024 * 1024, f"Got {pm._size} instead of volume length {60*1024*1024}"


def test_ntfs_fragmented_mft_recovers_deleted_record_in_second_extent():
    """NtfsFileSystem.walk must translate MFT record offsets via self._mft_runs (fragmented $MFT)."""
    # Record 0 at cluster 2 (offset 0x2000), MFT extent 1 = 4 records (0..3), extent 2 at cluster 20 (offset 0xA000) = records 4..7 (incl root rec 5 + deleted file rec 6!)
    cluster_size = 1024
    rec_size = 1024
    img = bytearray(64 * 1024)

    # Minimal NTFS boot sector at offset 0
    img[3:7] = b"NTFS"
    struct.pack_into("<H", img, 11, 512)
    img[13] = 2  # cluster_size = 1024
    struct.pack_into("<Q", img, 40, 128)  # volume sectors
    struct.pack_into("<Q", img, 48, 2)    # MFT cluster = 2
    img[64] = 0xF6  # clusters per MFT record = -10 => 1024 B
    img[510:512] = b"\x55\xAA"

    def make_mft_rec(rec_id: int, flags: int, attrs_bytes: bytes) -> bytes:
        rec = bytearray(rec_size)
        rec[0:4] = b"FILE"
        usa_off = 48
        usa_cnt = 3
        struct.pack_into("<H", rec, 4, usa_off)
        struct.pack_into("<H", rec, 6, usa_cnt)
        first_attr = 56
        struct.pack_into("<H", rec, 20, first_attr)
        struct.pack_into("<H", rec, 22, flags)
        rec[first_attr : first_attr + len(attrs_bytes)] = attrs_bytes
        end_pos = first_attr + len(attrs_bytes)
        struct.pack_into("<I", rec, end_pos, 0xFFFFFFFF)
        # Apply fixup USA
        usn = b"\x01\x00"
        rec[usa_off : usa_off + 2] = usn
        rec[usa_off + 2 : usa_off + 4] = rec[510:512]
        rec[usa_off + 4 : usa_off + 6] = rec[1022:1024]
        rec[510:512] = usn
        rec[1022:1024] = usn
        return bytes(rec)

    def make_attr(attr_type: int, non_res: int, payload: bytes, runlist: bytes = b"", data_len: int = 0) -> bytes:
        if not non_res:
            hdr = bytearray(24)
            total = 24 + len(payload)
            total = (total + 7) & ~7
            struct.pack_into("<II", hdr, 0, attr_type, total)
            hdr[8] = 0
            struct.pack_into("<IH", hdr, 16, len(payload), 24)
            out = bytearray(total)
            out[0:24] = hdr
            out[24 : 24 + len(payload)] = payload
            return bytes(out)
        else:
            hdr = bytearray(64)
            total = 64 + len(runlist)
            total = (total + 7) & ~7
            struct.pack_into("<II", hdr, 0, attr_type, total)
            hdr[8] = 1
            struct.pack_into("<H", hdr, 32, 64)
            struct.pack_into("<QQQ", hdr, 40, data_len, data_len, data_len)
            out = bytearray(total)
            out[0:64] = hdr
            out[64 : 64 + len(runlist)] = runlist
            return bytes(out)

    # Record 0 ($MFT): non-resident $DATA with 2 fragments: 4 clusters @ clus 2 (4 recs), 4 clusters @ clus 20 (recs 4..7)
    # Runlist: header 0x11 -> len=4, lcn=2; header 0x11 -> len=4, delta=+18 (2+18=20); 0x00 terminator
    mft_runs = bytes([0x11, 4, 2, 0x11, 4, 18, 0x00])
    rec0_attrs = make_attr(0x80, 1, b"", runlist=mft_runs, data_len=8192)
    img[2 * cluster_size : 2 * cluster_size + rec_size] = make_mft_rec(0, 0x01, rec0_attrs)

    # Record 5 (Root directory .) at cluster 21 (second record of extent 2 -> record 5)
    fn_root = bytearray(68)
    struct.pack_into("<Q", fn_root, 0, 5)
    fn_root[64] = 1
    fn_root[65] = 1
    fn_root[66:68] = b".\x00"
    rec5 = make_mft_rec(5, 0x03, make_attr(0x30, 0, bytes(fn_root)))
    img[20 * cluster_size + 1 * rec_size : 20 * cluster_size + 2 * rec_size] = rec5

    # Put a misleading stale/non-MFT FILE signature at linear offset (mft_offset + 6 * rec_size)
    # Linear MFT scan would mistakenly read THAT record (with wrong name "wrong_linear_ghost.txt") or assign wrong ID!
    wrong_name = "wrong_linear_ghost.txt"
    fn_wrong = bytearray(66 + len(wrong_name) * 2)
    struct.pack_into("<Q", fn_wrong, 0, 5)
    fn_wrong[64] = len(wrong_name)
    fn_wrong[65] = 1
    fn_wrong[66:] = wrong_name.encode("utf-16-le")
    img[2 * cluster_size + 6 * rec_size : 2 * cluster_size + 7 * rec_size] = make_mft_rec(
        99, 0x00, make_attr(0x30, 0, bytes(fn_wrong))
    )

    # Record 6 (Deleted small resident file) in extent 2 (offset = cluster 20 + 2 * 1024)
    secret_payload = b"FragMFTDeletedSecret!"
    name = "deleted_in_mft_extent2.txt"
    fn_del = bytearray(66 + len(name) * 2)
    struct.pack_into("<Q", fn_del, 0, 5)
    fn_del[64] = len(name)
    fn_del[65] = 1
    fn_del[66:] = name.encode("utf-16-le")
    rec6_attrs = make_attr(0x30, 0, bytes(fn_del)) + make_attr(0x80, 0, secret_payload)
    rec6 = make_mft_rec(6, 0x00, rec6_attrs)  # flags=0x00 (DELETED file)
    img[20 * cluster_size + 2 * rec_size : 20 * cluster_size + 3 * rec_size] = rec6

    media = TrackingBufferMedia(bytes(img))
    ntfs = NtfsFileSystem(media)
    ntfs.mount()
    nodes = list(ntfs.walk())
    by_name = {n.name: n for n in nodes}
    assert "deleted_in_mft_extent2.txt" in by_name, f"Missing extent-2 deleted MFT file: {list(by_name)}"
    assert by_name["deleted_in_mft_extent2.txt"].source_record_id == 6
    assert "wrong_linear_ghost.txt" not in by_name
    assert by_name["deleted_in_mft_extent2.txt"].resident_data == secret_payload


def test_exfat_entry_without_stream_extension_does_not_raise():
    """Corrupt exFAT 0x05 entry set missing 0x40 stream extension must not raise UnboundLocalError."""
    from src.core.filesystems.fat.exfat import parse_exfat_directory_entries

    buf = bytearray(96)
    buf[0] = 0x05  # deleted File entry
    buf[1] = 1     # secondary_count = 1
    struct.pack_into("<H", buf, 4, 0x0010)  # Directory attr
    buf[32] = 0x41  # FileName without StreamExtension 0x40
    buf[34:42] = "test".encode("utf-16-le")

    entries = parse_exfat_directory_entries(bytes(buf))
    assert len(entries) == 1
    assert entries[0]["name"] == "test"
    assert entries[0]["start_cluster"] == 0


def test_parse_recycle_bin_i_bytes_v2_and_allocated_exclusion(tmp_path):
    """parse_recycle_bin_i_bytes decodes Windows $I v2 headers without duplicating parser logic."""
    from src.core.recycle_bin import parse_recycle_bin_i_bytes

    orig = r"C:\Users\Owner\Documents\deleted_report.pdf"
    orig_u16 = (orig + "\x00").encode("utf-16-le")
    raw_i = struct.pack("<QQQI", 2, 123456, 133800000000000000, len(orig) + 1) + orig_u16
    parsed = parse_recycle_bin_i_bytes(raw_i)
    assert parsed is not None
    assert parsed["size_bytes"] == 123456
    assert parsed["original_path"] == orig


def test_exfat_renamed_deleted_dir_same_cluster_does_not_mark_live_files_deleted():
    """Windows exFAT folder rename ('New folder' del=True -> 'Main' del=False at same cluster) must keep live files ALLOCATED."""
    bps = 512
    spc = 2
    cluster_size = bps * spc  # 1024 B
    fat_offset_sec = 24
    fat_len_sec = 8
    heap_offset_sec = 40
    total_clusters = 256
    total_sectors = heap_offset_sec + total_clusters * spc

    img = bytearray(total_sectors * bps)
    img[0:3] = b"\xEB\x76\x90"
    img[3:11] = b"EXFAT   "
    struct.pack_into("<Q", img, 72, total_sectors)
    struct.pack_into("<I", img, 80, fat_offset_sec)
    struct.pack_into("<I", img, 84, fat_len_sec)
    struct.pack_into("<I", img, 88, heap_offset_sec)
    struct.pack_into("<I", img, 92, total_clusters)
    struct.pack_into("<I", img, 96, 4)  # root cluster 4
    img[108] = 9
    img[109] = 1
    img[110] = 1
    img[510:512] = b"\x55\xAA"

    heap_off = heap_offset_sec * bps

    def clus_off(c: int) -> int:
        return heap_off + (c - 2) * cluster_size

    bitmap = bytearray(total_clusters // 8)

    def mark_alloc(start_c: int, count: int) -> None:
        for c in range(start_c, start_c + count):
            idx = c - 2
            bitmap[idx // 8] |= 1 << (idx % 8)

    live_docx = _make_docx_payload("LIVE_IN_RENAMED_FOLDER_")
    del_jpg = b"\xFF\xD8\xFF\xE0" + (b"TRUE_DELETED_IN_LIVE_DIR_" * 50) + b"\xFF\xD9"

    mark_alloc(2, 1)   # bitmap
    mark_alloc(3, 1)   # upcase
    mark_alloc(4, 1)   # root
    mark_alloc(10, 1)  # shared directory cluster ('New folder' del=True AND 'From Main account' del=False)
    live_need = (len(live_docx) + cluster_size - 1) // cluster_size
    mark_alloc(20, live_need)
    img[clus_off(20) : clus_off(20) + len(live_docx)] = live_docx
    # del_jpg cluster 35 left FREE in bitmap
    img[clus_off(35) : clus_off(35) + len(del_jpg)] = del_jpg
    img[clus_off(2) : clus_off(2) + len(bitmap)] = bitmap

    # Root directory has deleted alias 'New folder' FIRST, then live 'From Main account' pointing to SAME cluster 10
    root_buf = bytearray()
    bm_ent = bytearray(32)
    bm_ent[0] = 0x81
    struct.pack_into("<I", bm_ent, 20, 2)
    struct.pack_into("<Q", bm_ent, 24, len(bitmap))
    root_buf.extend(bm_ent)
    root_buf.extend(_make_exfat_entry_set("New folder", 10, cluster_size, in_use=False, is_dir=True, no_fat_chain=True))
    root_buf.extend(_make_exfat_entry_set("From Main account", 10, cluster_size, in_use=True, is_dir=True, no_fat_chain=True))
    img[clus_off(4) : clus_off(4) + len(root_buf)] = root_buf

    # Cluster 10 holds 1 live file and 1 genuinely deleted file
    sub_buf = bytearray()
    sub_buf.extend(_make_exfat_entry_set("Existing_Handbook.docx", 20, len(live_docx), in_use=True, no_fat_chain=True))
    sub_buf.extend(_make_exfat_entry_set("Deleted_Photo_Inside.jpg", 35, len(del_jpg), in_use=False, no_fat_chain=True))
    img[clus_off(10) : clus_off(10) + len(sub_buf)] = sub_buf

    media = TrackingBufferMedia(bytes(img))
    fs = FatFileSystem(media)
    fs.mount()
    nodes = [n for n in fs.walk() if n.kind == NodeKind.FILE]
    by_name = {n.name: n for n in nodes}

    assert "Existing_Handbook.docx" in by_name
    assert by_name["Existing_Handbook.docx"].state == NodeState.ALLOCATED
    assert by_name["Existing_Handbook.docx"].full_path == "/From Main account/Existing_Handbook.docx"

    assert "Deleted_Photo_Inside.jpg" in by_name
    assert by_name["Deleted_Photo_Inside.jpg"].state == NodeState.DELETED
    assert by_name["Deleted_Photo_Inside.jpg"].recoverability == Recoverability.INTACT


def test_recoverability_exfat_bitmap_respects_data_start_offset():
    """compute_recoverability must subtract exFAT data_start_offset before indexing AllocationBitmap bits."""
    from src.core.filesystems.recoverability import compute_recoverability

    cluster_size = 4096
    data_start_offset = 10 * cluster_size  # 10 clusters before heap (bit 0 = cluster 2 = byte data_start_offset)
    # Build bitmap: target file is at cluster index 5 in heap (bit 5 == 0 -> FREE!),
    # whereas shifted index (10 + 5 = 15) has bit 15 == 1 (ALLOCATED)!
    bitmap = bytearray(8)
    bitmap[15 // 8] |= 1 << (15 % 8)

    node = FsNode(
        node_id="fat:del:1",
        name="photo.jpg",
        kind=NodeKind.FILE,
        state=NodeState.DELETED,
        size_bytes=4096,
        data_runs=[DataRun(start_byte=data_start_offset + 5 * cluster_size, length_bytes=4096)],
    )
    rec, frac, _ = compute_recoverability(
        node=node,
        bitmap=bytes(bitmap),
        cluster_size=cluster_size,
        volume_offset=0,
        data_start_offset=data_start_offset,
    )
    assert rec == Recoverability.INTACT
    assert frac == 0.0

    # Inversely, a moved/overwritten file whose true bit (bit 5) IS allocated while bit 15 is 0 -> METADATA_ONLY
    bitmap2 = bytearray(8)
    bitmap2[5 // 8] |= 1 << (5 % 8)
    rec2, frac2, _ = compute_recoverability(
        node=node,
        bitmap=bytes(bitmap2),
        cluster_size=cluster_size,
        volume_offset=0,
        data_start_offset=data_start_offset,
    )
    assert rec2 == Recoverability.METADATA_ONLY
    assert frac2 == 1.0


def test_simple_scan_renamed_exfat_excludes_live_files_and_detects_matched_copy(tmp_path):
    """End-to-end Simple Mode scan on exFAT with folder rename + live docx + freed duplicate must hide existing files."""
    from src.service.simple_recovery_api import _RECOVERIES, _scan_media_into_state

    bps = 512
    spc = 2
    cluster_size = bps * spc
    fat_offset_sec = 24
    fat_len_sec = 8
    heap_offset_sec = 40
    total_clusters = 256
    total_sectors = heap_offset_sec + total_clusters * spc

    img = bytearray(total_sectors * bps)
    img[0:3] = b"\xEB\x76\x90"
    img[3:11] = b"EXFAT   "
    struct.pack_into("<Q", img, 72, total_sectors)
    struct.pack_into("<I", img, 80, fat_offset_sec)
    struct.pack_into("<I", img, 84, fat_len_sec)
    struct.pack_into("<I", img, 88, heap_offset_sec)
    struct.pack_into("<I", img, 92, total_clusters)
    struct.pack_into("<I", img, 96, 4)
    img[108] = 9
    img[109] = 1
    img[110] = 1
    img[510:512] = b"\x55\xAA"

    heap_off = heap_offset_sec * bps

    def clus_off(c: int) -> int:
        return heap_off + (c - 2) * cluster_size

    bitmap = bytearray(total_clusters // 8)

    def mark_alloc(start_c: int, count: int) -> None:
        for c in range(start_c, start_c + count):
            idx = c - 2
            bitmap[idx // 8] |= 1 << (idx % 8)

    # Real valid JPEG + DOCX
    from PIL import Image
    jbuf = io.BytesIO()
    Image.new("RGB", (32, 32), (40, 120, 200)).save(jbuf, format="JPEG", quality=90)
    live_jpeg = jbuf.getvalue()
    jbuf2 = io.BytesIO()
    Image.new("RGB", (32, 32), (200, 40, 60)).save(jbuf2, format="JPEG", quality=90)
    true_deleted_jpeg = jbuf2.getvalue()

    live_docx = _make_docx_payload("LIVE_BOOKLET_NEVER_SHOW_AS_DELETED_")

    mark_alloc(2, 1)
    mark_alloc(3, 1)
    mark_alloc(4, 1)
    mark_alloc(10, 1)
    mark_alloc(20, (len(live_docx) + cluster_size - 1) // cluster_size)
    mark_alloc(30, (len(live_jpeg) + cluster_size - 1) // cluster_size)
    img[clus_off(20) : clus_off(20) + len(live_docx)] = live_docx
    img[clus_off(30) : clus_off(30) + len(live_jpeg)] = live_jpeg

    # Unallocated freed space contains:
    # (a) copy of live_jpeg at cluster 50 (should be matched-existing duplicate)
    # (b) genuinely deleted JPEG at cluster 60 (must appear as recoverable!)
    img[clus_off(50) : clus_off(50) + len(live_jpeg)] = live_jpeg
    img[clus_off(60) : clus_off(60) + len(true_deleted_jpeg)] = true_deleted_jpeg
    img[clus_off(2) : clus_off(2) + len(bitmap)] = bitmap

    root_buf = bytearray()
    bm_ent = bytearray(32)
    bm_ent[0] = 0x81
    struct.pack_into("<I", bm_ent, 20, 2)
    struct.pack_into("<Q", bm_ent, 24, len(bitmap))
    root_buf.extend(bm_ent)
    root_buf.extend(_make_exfat_entry_set("New folder", 10, cluster_size, in_use=False, is_dir=True, no_fat_chain=True))
    root_buf.extend(_make_exfat_entry_set("Main Docs", 10, cluster_size, in_use=True, is_dir=True, no_fat_chain=True))
    # Also simulate moved/overwritten file: deleted entry pointing to SAME live cluster 30!
    root_buf.extend(_make_exfat_entry_set("Moved_Live_Photo.jpg", 30, len(live_jpeg), in_use=False, no_fat_chain=True))
    img[clus_off(4) : clus_off(4) + len(root_buf)] = root_buf

    sub_buf = bytearray()
    sub_buf.extend(_make_exfat_entry_set("Live_Booklet.docx", 20, len(live_docx), in_use=True, no_fat_chain=True))
    sub_buf.extend(_make_exfat_entry_set("Live_Photo.jpg", 30, len(live_jpeg), in_use=True, no_fat_chain=True))
    sub_buf.extend(_make_exfat_entry_set("Deleted_Only_Photo.jpg", 60, len(true_deleted_jpeg), in_use=False, no_fat_chain=True))
    img[clus_off(10) : clus_off(10) + len(sub_buf)] = sub_buf

    img_file = tmp_path / "exfat_rename_and_live.img"
    img_file.write_bytes(bytes(img))

    from fastapi.testclient import TestClient
    from src.service.server import ACTIVE_AUTH_TOKEN, app

    headers = {"Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}"}
    with TestClient(app) as client:
        reg = client.post("/api/locations/custom", headers=headers, json={"folder_path": str(img_file)}).json()
        rec = client.post(
            "/api/recoveries",
            headers=headers,
            json={"location_id": reg["id"], "categories": ["photos", "documents", "archives"]},
        ).json()
        rid = rec["recovery_id"]
        import time
        for _ in range(40):
            st = client.get(f"/api/recoveries/{rid}", headers=headers).json()
            if st["stage"] in ("completed", "failed"):
                break
            time.sleep(0.1)

        resp = client.get(
            f"/api/recoveries/{rid}/items",
            headers=headers,
            params={"only_likely_recoverable": True, "hide_duplicates_fragments": True, "include_existing": False},
        ).json()
        names = [it["display_name"] for it in resp["items"]]
        # Neither Live_Booklet.docx, Live_Photo.jpg, Moved_Live_Photo.jpg, nor carved live_docx should appear!
        assert "Live_Booklet.docx" not in names
        assert "Live_Photo.jpg" not in names
        assert "Moved_Live_Photo.jpg" not in names
        assert not any(n.endswith(".docx") for n in names), f"Carved inside live docx! {names}"
        assert "Deleted_Only_Photo.jpg" in names, f"True deleted photo missing: {names}"
        assert resp["matched_existing_count"] >= 1


def test_recycle_bin_scan_fails_loudly_without_elevation_on_windows():
    """Verify Recycle Bin never silently claims 'completed / All stages complete' when unelevated on Windows."""
    import asyncio
    from src.service import simple_recovery_api as api

    rid = "rec_rb_elev_test"
    state = {
        "recovery_id": rid,
        "location_id": "recycle_bin",
        "location_type": "recycle_bin",
        "expert_path": "$Recycle.Bin",
        "expert_device_path": "$Recycle.Bin",
        "categories": ["photos", "documents"],
        "stage": "queued",
        "percent": 0.0,
        "bytes_scanned": 0,
        "total_bytes": 0,
        "eta_seconds": 0,
        "items": [],
        "errors": [],
        "is_cancelled": False,
        "is_paused": False,
    }
    api._RECOVERIES[rid] = state
    try:
        with (
            patch("src.service.simple_recovery_api._scan_recycle_bin", return_value=[]),
            patch("src.service.simple_recovery_api.os.name", "nt"),
            patch("src.service.scan_trace.is_process_elevated", return_value=False),
            patch("src.service.simple_recovery_api.is_location_accessible", return_value=True),
        ):
            asyncio.run(api._run_recovery_simulation(rid))
        assert state["stage"] == "failed"
        assert state["errors"], "Expected clear administrator permission error"
        assert "administrator permission" in state["errors"][0].lower()
    finally:
        api._RECOVERIES.pop(rid, None)



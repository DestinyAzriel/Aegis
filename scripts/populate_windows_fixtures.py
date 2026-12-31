"""
Populate a Windows-formatted volume with realistic varied test files, record
SHA-256 ground-truth manifests, and perform real Windows deletions (Shift+Delete,
NTFS Recycle Bin, emptied Recycle Bin, and optional fragmented/overwritten mode).

Run ONLY against synthetic disposable virtual-disk test volumes created by
``scripts/make_windows_fixtures.ps1`` — NEVER against real evidence media.
"""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import hashlib
import io
import json
import os
from pathlib import Path
import random
import struct
import time
from typing import Any, Dict, List
import zipfile

from PIL import Image, ImageDraw


_FO_DELETE = 0x0003
_FOF_SILENT = 0x0004
_FOF_NOCONFIRMATION = 0x0010
_FOF_ALLOWUNDO = 0x0040
_FOF_NOERRORUI = 0x0400


class _SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("wFunc", wintypes.UINT),
        ("pFrom", wintypes.LPCWSTR),
        ("pTo", wintypes.LPCWSTR),
        ("fFlags", ctypes.c_uint16),
        ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", ctypes.c_void_p),
        ("lpszProgressTitle", wintypes.LPCWSTR),
    ]


def send_to_recycle_bin(target_path: Path) -> None:
    """Move a file to Windows $Recycle.Bin on its volume via SHFileOperationW."""
    if os.name != "nt":
        raise RuntimeError("Windows Recycle Bin deletion requires Windows.")
    op = _SHFILEOPSTRUCTW()
    op.hwnd = None
    op.wFunc = _FO_DELETE
    op.pFrom = str(target_path.resolve()) + "\x00\x00"
    op.pTo = None
    op.fFlags = _FOF_ALLOWUNDO | _FOF_NOCONFIRMATION | _FOF_SILENT | _FOF_NOERRORUI
    rc = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if rc != 0 or op.fAnyOperationsAborted:
        raise OSError(f"SHFileOperationW failed (rc={rc}) deleting {target_path}")


def _make_jpeg_bytes(seed: int, width: int, height: int, quality: int = 90, extra_bytes: int = 0) -> bytes:
    rng = random.Random(seed)
    img = Image.new("RGB", (width, height), (rng.randint(20, 220), rng.randint(20, 220), rng.randint(20, 220)))
    draw = ImageDraw.Draw(img)
    for _ in range(12):
        x0 = rng.randint(0, max(1, width - 10))
        y0 = rng.randint(0, max(1, height - 10))
        x1 = rng.randint(x0, width)
        y1 = rng.randint(y0, height)
        col = (rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255))
        draw.rectangle([x0, y0, x1, y1], fill=col)
    bio = io.BytesIO()
    img.save(bio, format="JPEG", quality=quality)
    data = bio.getvalue()
    if extra_bytes > 0:
        # Valid trailing APP0/comment-style padding before EOI or appended metadata
        pad = os.urandom(0)  # deterministic pseudo-random bytes
        rng_bytes = bytes(rng.getrandbits(8) for _ in range(extra_bytes))
        eoi = data.rfind(b"\xff\xd9")
        if eoi > 0:
            # Insert JPEG COM marker (0xFF 0xFE + length) for valid JPEG compliance
            pos = eoi
            rem = rng_bytes
            out = bytearray(data[:pos])
            idx = 0
            while idx < len(rem):
                chunk = rem[idx : idx + 60000]
                seg_len = len(chunk) + 2
                out.extend(b"\xff\xfe")
                out.extend(struct.pack(">H", seg_len))
                out.extend(chunk)
                idx += len(chunk)
            out.extend(data[pos:])
            data = bytes(out)
    return data


def _make_pdf_bytes(seed: int, title: str, repeat_blocks: int = 1) -> bytes:
    rng = random.Random(seed)
    lines = [f"AegisRecover Windows Fixture Document #{seed}: {title}"]
    for i in range(repeat_blocks):
        lines.append(f"Section {i:03d} token={rng.randint(100000, 999999)}")
    text_payload = "\n".join(lines).replace("(", "[").replace(")", "]")
    stream = f"BT /F1 12 Tf 50 750 Td ({text_payload[:2000]}) Tj ET".encode("latin1", errors="replace")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>\nendobj\n",
        (
            f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"\nendstream\nendobj\n"
        ),
    ]
    if repeat_blocks > 20:
        # Multi-KB comment block inside PDF body for realistic file sizes
        comment = ("% " + ("AEGIS_PDF_FIXTURE_" * 40) + "\n") * (repeat_blocks // 5)
        objs.insert(3, b"5 0 obj\n<< /Note (padding) >>\nendobj\n" + comment.encode("ascii"))

    buf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: List[int] = [0]
    for o in objs:
        offsets.append(len(buf))
        buf.extend(o)
    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return bytes(buf)


def _make_ooxml_bytes(seed: int, kind: str = "docx", payload_bytes: int = 8192) -> bytes:
    bio = io.BytesIO()
    rng = random.Random(seed)
    body_text = "".join(rng.choice("ABCDEFGHJKLMNPQRSTUVWXYZ0123456789 ") for _ in range(payload_bytes))
    with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_STORED) as zf:
        if kind == "docx":
            zf.writestr(
                "[Content_Types].xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Default Extension="xml" ContentType="application/xml"/>'
                '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                "</Types>",
            )
            zf.writestr(
                "_rels/.rels",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                "</Relationships>",
            )
            zf.writestr("word/document.xml", f"<w:document><w:body><w:p><w:r><w:t>{body_text}</w:t></w:r></w:p></w:body></w:document>")
        else:
            zf.writestr(
                "[Content_Types].xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="xml" ContentType="application/xml"/>'
                '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                "</Types>",
            )
            zf.writestr("xl/workbook.xml", f"<workbook><sheets><sheet name='Data_{seed}' sheetId='1'/></sheets><meta>{body_text}</meta></workbook>")
    return bio.getvalue()


def _make_zip_bytes(seed: int, size_hint: int = 32768) -> bytes:
    bio = io.BytesIO()
    rng = random.Random(seed)
    blob = bytes(rng.getrandbits(8) for _ in range(size_hint))
    with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr(f"notes_{seed}.txt", f"AegisRecover zip fixture {seed}\n".encode("utf-8"))
        zf.writestr(f"payload_{seed}.bin", blob)
    return bio.getvalue()


def _make_mp4_bytes(seed: int, mdat_bytes: int = 131072) -> bytes:
    rng = random.Random(seed)
    ftyp = struct.pack(">I4sI4s", 24, b"ftyp", 0x200, b"isom") + b"isomiso2"
    moov_payload = b"mvhd" + bytes(48)
    moov = struct.pack(">I4s", 8 + len(moov_payload), b"moov") + moov_payload
    body = bytes(rng.getrandbits(8) for _ in range(mdat_bytes))
    mdat = struct.pack(">I4s", 8 + len(body), b"mdat") + body
    return ftyp + moov + mdat


def _build_fixture_specs() -> List[Dict[str, Any]]:
    """Build 44 diverse fixture entries (>= 40 files) spanning categories, sizes, folders, long & Unicode names."""
    specs: List[Dict[str, Any]] = []

    # 16 JPEGs from varied dimensions & sizes (small to multi-MB)
    jpeg_specs = [
        ("Photos/Vacation_2025/beach_sunset_morning.jpg", 120, 90, 0, True),
        ("Photos/Vacation_2025/mountain_panorama_highres.jpg", 320, 240, 240_000, True),
        ("Photos/Vacation_2025/IMG_20250819_Long_Descriptive_Family_Reunion_Photo.jpg", 240, 180, 95_000, False),
        ("Photos/Camera/portrait_studio_shot_01.jpg", 160, 120, 18_000, True),
        ("Photos/Camera/portrait_studio_shot_02.jpg", 160, 120, 22_000, False),
        ("Photos/Camera/nação_férias_verão_2025.jpg", 180, 140, 12_000, True),
        ("Photos/Receipts/grocery_receipt_november.jpg", 100, 140, 4_000, True),
        ("Photos/Receipts/fuel_receipt_december.jpg", 100, 140, 5_000, False),
        ("Photos/Large_Backup_Panorama_Merged_Edition_001.jpg", 400, 300, 1_800_000, True),
        ("Photos/Large_Live_Keep_Wallpaper_002.jpg", 400, 300, 1_400_000, False),
        ("Photos/thumb_tiny_01.jpg", 32, 32, 0, True),
        ("Photos/thumb_tiny_02.jpg", 32, 32, 0, False),
        ("DCIM/100MEDIA/DSC_0041.jpg", 200, 150, 45_000, True),
        ("DCIM/100MEDIA/DSC_0042.jpg", 200, 150, 48_000, False),
        ("DCIM/100MEDIA/DSC_0043_café_photo.jpg", 200, 150, 35_000, True),
        ("DCIM/100MEDIA/DSC_0044.jpg", 200, 150, 37_000, False),
    ]
    for idx, (rel, w, h, extra, deleted) in enumerate(jpeg_specs, start=100):
        specs.append({
            "rel_path": rel,
            "category": "photos",
            "deleted": deleted,
            "bytes": _make_jpeg_bytes(idx, w, h, extra_bytes=extra),
        })

    # 10 PDFs
    pdf_specs = [
        ("Documents/Tax Receipts/Tax_Return_2025_Submitted_Final.pdf", 40, True),
        ("Documents/Tax Receipts/Bank_Statement_January_2025.pdf", 35, False),
        ("Documents/Tax Receipts/résumé_café_東京_2025.pdf", 12, True),
        ("Documents/Work/Architecture_Design_Review_Very_Long_Document_Name_v12.pdf", 180, True),
        ("Documents/Work/Onboarding_Checklist_Keep.pdf", 15, False),
        ("Documents/Work/Contract_Signed_2025.pdf", 650, True),
        ("Documents/Work/Invoice_2025_11_Keep.pdf", 25, False),
        ("Documents/tiny_note_receipt.pdf", 1, True),
        ("Documents/large_manual_spec_deleted.pdf", 950, True),
        ("Documents/reference_manual_keep.pdf", 500, False),
    ]
    for idx, (rel, rep, deleted) in enumerate(pdf_specs, start=200):
        specs.append({
            "rel_path": rel,
            "category": "documents",
            "deleted": deleted,
            "bytes": _make_pdf_bytes(idx, rel, repeat_blocks=rep),
        })

    # 8 Office docs (.docx / .xlsx)
    office_specs = [
        ("Work/Reports/Quarterly_Financial_Summary_and_Forecast_2025_Final_Reviewed.docx", "docx", 24000, True),
        ("Work/Reports/Weekly_Team_Notes_Live.docx", "docx", 12000, False),
        ("Work/Reports/Project_Budget_Tracker_2025.xlsx", "xlsx", 18000, True),
        ("Work/Reports/Inventory_List_Live.xlsx", "xlsx", 15000, False),
        ("Work/Proposals/Client_Proposal_Malawi_Draft_Deleted.docx", "docx", 42000, True),
        ("Work/Proposals/Client_Proposal_Signed_Live.docx", "docx", 32000, False),
        ("Work/Budget_2026_Final_v3_Unicode_Orçamento.xlsx", "xlsx", 22000, True),
        ("Work/TimeTable_Keep.docx", "docx", 9000, False),
    ]
    for idx, (rel, kind, pay, deleted) in enumerate(office_specs, start=300):
        specs.append({
            "rel_path": rel,
            "category": "documents",
            "deleted": deleted,
            "bytes": _make_ooxml_bytes(idx, kind=kind, payload_bytes=pay),
        })

    # 6 ZIP archives
    for idx in range(6):
        deleted = idx % 2 == 0
        rel = (
            f"Archives/backup_bundle_2025_{idx:02d}_{'deleted' if deleted else 'keep'}.zip"
            if idx != 4
            else "Archives/Long_Archive_Name_For_LFN_Testing_Project_Backup_2025.zip"
        )
        specs.append({
            "rel_path": rel,
            "category": "archives",
            "deleted": deleted,
            "bytes": _make_zip_bytes(400 + idx, size_hint=16384 + idx * 12000),
        })

    # 4 MP4 videos
    for idx in range(4):
        deleted = idx % 2 == 0
        rel = f"Videos/clip_2025_{idx:02d}_{'deleted' if deleted else 'keep'}.mp4"
        specs.append({
            "rel_path": rel,
            "category": "videos",
            "deleted": deleted,
            "bytes": _make_mp4_bytes(500 + idx, mdat_bytes=120_000 + idx * 65_536),
        })

    # Small (< 512 B) text/note files (tests NTFS MFT resident $DATA recovery)
    tiny_specs = [
        ("Notes/tiny_resident_secret_note.txt", True, b"AegisRecover resident tiny file test note #1\n"),
        ("Notes/tiny_resident_keep.txt", False, b"AegisRecover resident existing file keep #2\n"),
    ]
    for rel, deleted, data in tiny_specs:
        specs.append({
            "rel_path": rel,
            "category": "other",
            "deleted": deleted,
            "bytes": data,
        })

    return specs


def populate_standard_volume(root: Path, fs_name: str, manifest_path: Path) -> None:
    """Populate 46 files onto root, hash all, delete ~50% via Windows APIs, write manifest."""
    specs = _build_fixture_specs()
    records: List[Dict[str, Any]] = []

    for item in specs:
        dest = root / item["rel_path"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        raw = item["bytes"]
        dest.write_bytes(raw)
        sha = hashlib.sha256(raw).hexdigest()
        records.append({
            "rel_path": item["rel_path"],
            "name": dest.name,
            "category": item["category"],
            "size_bytes": len(raw),
            "sha256": sha,
            "intended_state": "deleted" if item["deleted"] else "existing",
            "delete_mode": None,
            "overwritten": False,
        })

    # Flush OS buffers before deletion to ensure files are cleanly on disk
    time.sleep(0.5)

    deleted_records = [r for r in records if r["intended_state"] == "deleted"]
    for idx, rec in enumerate(deleted_records):
        target = root / rec["rel_path"]
        if fs_name.lower() == "ntfs" and idx < 6:
            # 3 stay in Recycle Bin, 3 moved to Recycle Bin then permanently emptied
            send_to_recycle_bin(target)
            rec["delete_mode"] = "recycle_bin_emptied" if idx >= 3 else "recycle_bin"
        else:
            os.unlink(target)
            rec["delete_mode"] = "shift_delete"

    # For NTFS emptied-bin items: permanently delete the emptied subset from $Recycle.Bin
    if fs_name.lower() == "ntfs":
        rb_root = root / "$Recycle.Bin"
        emptied_names = {r["name"] for r in deleted_records if r["delete_mode"] == "recycle_bin_emptied"}
        if rb_root.exists() and emptied_names:
            for sid_dir in rb_root.iterdir():
                if not sid_dir.is_dir():
                    continue
                files_in_sid = list(sid_dir.iterdir())
                for i_file in files_in_sid:
                    if not i_file.name.startswith("$I"):
                        continue
                    try:
                        raw_i = i_file.read_bytes()
                        orig = ""
                        if len(raw_i) >= 28:
                            version = struct.unpack_from("<Q", raw_i, 0)[0]
                            if version == 2:
                                (pchars,) = struct.unpack_from("<I", raw_i, 24)
                                orig = raw_i[28 : 28 + pchars * 2].decode("utf-16-le", errors="ignore").rstrip("\x00")
                            elif version == 1 and len(raw_i) >= 544:
                                orig = raw_i[24:544].decode("utf-16-le", errors="ignore").rstrip("\x00")
                        if Path(orig).name in emptied_names:
                            r_file = sid_dir / ("$R" + i_file.name[2:])
                            if r_file.exists():
                                os.unlink(r_file)
                            os.unlink(i_file)
                    except Exception:
                        pass

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    summary = {
        "filesystem": fs_name.upper(),
        "total_files": len(records),
        "deleted_count": sum(1 for r in records if r["intended_state"] == "deleted"),
        "existing_count": sum(1 for r in records if r["intended_state"] == "existing"),
        "files": records,
    }
    manifest_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")


def populate_fragmented_volume(root: Path, fs_name: str, manifest_path: Path) -> None:
    """Create a secondary fragmented / partially overwritten test volume."""
    records: List[Dict[str, Any]] = []
    # Phase 1: Write alternating spacer + target files so gaps form on deletion
    spacers: List[Path] = []
    targets: List[Path] = []
    for i in range(12):
        sp = root / f"spacer_{i:02d}.bin"
        sp.write_bytes(bytes([0x55]) * 262_144)
        spacers.append(sp)
        tg_bytes = _make_jpeg_bytes(700 + i, 220, 160, extra_bytes=220_000)
        tg = root / f"frag_source_{i:02d}.jpg"
        tg.write_bytes(tg_bytes)
        targets.append(tg)
        records.append({
            "rel_path": tg.name,
            "name": tg.name,
            "category": "photos",
            "size_bytes": len(tg_bytes),
            "sha256": hashlib.sha256(tg_bytes).hexdigest(),
            "intended_state": "existing" if i >= 8 else ("overwritten" if i < 2 else "deleted_fragmented"),
            "delete_mode": "shift_delete" if i < 8 else None,
            "overwritten": i < 2,
        })

    # Delete first 4 spacers to create holes across non-contiguous clusters
    for idx in (0, 2, 4, 6):
        os.unlink(spacers[idx])

    # Write a 1MB fragmented JPG spanning non-contiguous freed spacer holes, then delete it!
    frag_jpg = _make_jpeg_bytes(999, 420, 320, extra_bytes=950_000)
    frag_path = root / "fragmented_multi_hole_panorama.jpg"
    frag_path.write_bytes(frag_jpg)
    records.append({
        "rel_path": frag_path.name,
        "name": frag_path.name,
        "category": "photos",
        "size_bytes": len(frag_jpg),
        "sha256": hashlib.sha256(frag_jpg).hexdigest(),
        "intended_state": "deleted_fragmented",
        "delete_mode": "shift_delete",
        "overwritten": False,
    })

    # Delete target files 0..7; overwrite space freed by targets 0..1 with new live blocker files
    for i in range(8):
        os.unlink(targets[i])
    os.unlink(frag_path)

    blocker_bytes = _make_pdf_bytes(888, "Overwriting_live_file", repeat_blocks=220)
    blocker = root / "live_overwrite_blocker.pdf"
    blocker.write_bytes(blocker_bytes)
    records.append({
        "rel_path": blocker.name,
        "name": blocker.name,
        "category": "documents",
        "size_bytes": len(blocker_bytes),
        "sha256": hashlib.sha256(blocker_bytes).hexdigest(),
        "intended_state": "existing",
        "delete_mode": None,
        "overwritten": False,
    })

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    summary = {
        "filesystem": fs_name.upper(),
        "fixture_type": "fragmented_and_overwritten",
        "total_files": len(records),
        "deleted_count": sum(1 for r in records if r["intended_state"].startswith("deleted")),
        "overwritten_count": sum(1 for r in records if r["overwritten"]),
        "existing_count": sum(1 for r in records if r["intended_state"] == "existing"),
        "files": records,
    }
    manifest_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Populate real Windows test volumes with manifest.")
    parser.add_argument("--root", required=True, help="Drive root (e.g. X:\\)")
    parser.add_argument("--fs", required=True, choices=["fat32", "exfat", "ntfs"], help="Filesystem label")
    parser.add_argument("--manifest", required=True, help="Output manifest JSON path")
    parser.add_argument("--fragmented", action="store_true", help="Create fragmented/overwritten fixture")
    args = parser.parse_args()

    root = Path(args.root)
    manifest = Path(args.manifest)
    if args.fragmented:
        populate_fragmented_volume(root, args.fs, manifest)
    else:
        populate_standard_volume(root, args.fs, manifest)
    print(f"Manifest written: {manifest}")


if __name__ == "__main__":
    main()

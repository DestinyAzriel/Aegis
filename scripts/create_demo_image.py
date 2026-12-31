"""
Create a synthetic media dataset for AegisRecover demo mode.
Contains known ground-truth files:
1. Deleted/intact photos (JPEG, PNG) with distinct geometric scenes and 'DEMO XXXX' markings
2. Damaged JPEG (truncated/corrupted payload)
3. PDF documents
4. MP4 videos
5. Files with carved/unnamed identifiers
"""

import os
import hashlib
import time
from pathlib import Path
from PIL import Image, ImageDraw


def create_demo_dataset(dest_dir: Path) -> dict:
    dest_dir.mkdir(parents=True, exist_ok=True)
    manifest = {}

    # Color palettes and scene geometries for synthetic scenes
    scenes = [
        ("DEMO 1001", (640, 480), (35, 75, 130), [(40, 40, 240, 240), (300, 100, 580, 380)], "beach_holiday_01.jpg"),
        ("DEMO 1002", (800, 600), (45, 110, 65), [(60, 80, 400, 500), (450, 60, 720, 320)], "mountain_trek_02.jpg"),
        ("DEMO 1003", (480, 360), (140, 70, 35), [(50, 50, 300, 280), (200, 180, 420, 320)], "family_reunion_03.jpg"),
        ("DEMO 1004", (720, 540), (70, 45, 110), [(100, 80, 500, 420), (300, 250, 660, 480)], "city_skyline_04.jpg"),
        ("DEMO 1005", (600, 450), (30, 95, 115), [(80, 60, 420, 360), (250, 120, 520, 380)], "nature_reserve_05.jpg"),
    ]

    # 1. Intact Photos (JPEG with distinct shapes + DEMO XXXX labels)
    for idx, (label, dims, base_col, shapes, filename) in enumerate(scenes, start=1):
        img = Image.new("RGB", dims, color=base_col)
        d = ImageDraw.Draw(img)

        # Draw geometric shapes (triangles, rectangles, ellipses)
        s1 = shapes[0]
        s2 = shapes[1]
        d.rectangle(s1, fill=(base_col[0] + 40, base_col[1] + 30, base_col[2] + 40), outline=(255, 255, 255), width=3)
        d.ellipse(s2, fill=(base_col[0] + 60, base_col[1] + 50, base_col[2] + 20), outline=(255, 220, 100), width=4)

        # Clear high-contrast text badge
        d.rectangle([20, 20, 220, 70], fill=(0, 0, 0))
        d.text((35, 32), label, fill=(255, 255, 255))
        d.text((35, 50), f"AegisRecover Intact ({dims[0]}x{dims[1]})", fill=(180, 220, 255))

        path = dest_dir / filename
        img.save(path, format="JPEG", quality=90)
        manifest[path.name] = {
            "type": "photo",
            "status": "intact",
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }

    # 2. Damaged JPEG (Intentionally truncated)
    img_dmg = Image.new("RGB", (640, 480), color=(160, 45, 45))
    d_dmg = ImageDraw.Draw(img_dmg)
    d_dmg.rectangle([40, 40, 580, 420], outline=(255, 200, 50), width=4)
    d_dmg.rectangle([30, 30, 260, 80], fill=(0, 0, 0))
    d_dmg.text((45, 45), "DEMO 9901 (DAMAGED)", fill=(255, 80, 80))
    temp_dmg = dest_dir / "temp_damaged.jpg"
    img_dmg.save(temp_dmg, format="JPEG", quality=85)
    dmg_bytes = temp_dmg.read_bytes()
    temp_dmg.unlink()

    # Truncate to simulate lost clusters
    damaged_path = dest_dir / "corrupted_archive_photo.jpg"
    damaged_path.write_bytes(dmg_bytes[: len(dmg_bytes) // 2])
    manifest[damaged_path.name] = {
        "type": "photo",
        "status": "damaged",
        "sha256": hashlib.sha256(damaged_path.read_bytes()).hexdigest(),
    }

    # 3. PDF Document
    pdf_content = (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>\nendobj\n"
        b"4 0 obj\n<< /Length 75 >>\nstream\n"
        b"BT /F1 16 Tf 50 720 Td (DEMO 2001 - AegisRecover Audit Report 2026) Tj ET\n"
        b"endstream\nendobj\n"
        b"xref\n0 5\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n"
        b"0000000115 00000 n \n0000000216 00000 n \n"
        b"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n345\n%%EOF\n"
    )
    doc_path = dest_dir / "financial_audit_2026.pdf"
    doc_path.write_bytes(pdf_content)
    manifest[doc_path.name] = {
        "type": "document",
        "status": "intact",
        "sha256": hashlib.sha256(doc_path.read_bytes()).hexdigest(),
    }

    # 4. MP4 Video (Valid ftyp header + payload)
    mp4_header = b"\x00\x00\x00\x1cftypisom\x00\x00\x02\x00isomiso2mp41\x00\x00\x00\x08free"
    mp4_body = os.urandom(1024 * 32)
    video_path = dest_dir / "drone_inspection_flight.mp4"
    video_path.write_bytes(mp4_header + mp4_body)
    manifest[video_path.name] = {
        "type": "video",
        "status": "intact",
        "sha256": hashlib.sha256(video_path.read_bytes()).hexdigest(),
    }

    # 5. Carved fragments with unknown identifiers
    carved_img = Image.new("RGB", (320, 240), color=(40, 110, 80))
    d_carve = ImageDraw.Draw(carved_img)
    d_carve.rectangle([20, 20, 200, 60], fill=(0, 0, 0))
    d_carve.text((30, 32), "DEMO 3001 (CARVED)", fill=(255, 255, 255))
    unnamed_jpeg = dest_dir / "unnamed_carve_0042.jpg"
    carved_img.save(unnamed_jpeg, format="JPEG", quality=80)
    manifest[unnamed_jpeg.name] = {
        "type": "photo",
        "status": "unknown_name",
        "sha256": hashlib.sha256(unnamed_jpeg.read_bytes()).hexdigest(),
    }

    unnamed_dat = dest_dir / "lost_cluster_block_0109.dat"
    unnamed_dat.write_bytes(b"DATA_FRAGMENT_MAGIC_HEADER\x00\x01" + os.urandom(4096))
    manifest[unnamed_dat.name] = {
        "type": "other",
        "status": "unknown_name",
        "sha256": hashlib.sha256(unnamed_dat.read_bytes()).hexdigest(),
    }

    return manifest


def create_sparse_demo_disk(dest_file: Path, size_gb: float = 2.0) -> int:
    """Create a realistic sparse disk image without allocating real disk space."""
    dest_file.parent.mkdir(parents=True, exist_ok=True)
    target_bytes = int(size_gb * 1024 * 1024 * 1024)
    with open(dest_file, "wb") as f:
        # Write MBR-like header
        mbr_header = b"\xEB\x3C\x90AEGIS_DEMO_IMG\x00" + (b"\x00" * 492) + b"\x55\xAA"
        f.write(mbr_header)
        # Truncate to sparse size
        f.seek(target_bytes - 1)
        f.write(b"\x00")
    return target_bytes


if __name__ == "__main__":
    demo_dir = Path("D:/tmp/aegis_demo_media")
    created = create_demo_dataset(demo_dir)
    print(f"Created {len(created)} demo files in {demo_dir}:")
    for name, info in created.items():
        print(f" - {name} ({info['type']}, {info['status']}): {info['sha256'][:16]}...")

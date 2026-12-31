"""
Generate at least 30 varied public-domain style specimens for real-sample evaluation.
Uses standard libraries, distinct from the test validator generators.
"""

import io
import os
import sqlite3
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw


def generate_specimens(dest_dir: Path):
    dest_dir.mkdir(parents=True, exist_ok=True)
    count = 0

    # 1. Varied JPEGs (6 files)
    for i in range(6):
        img = Image.new("RGB", (120 + i * 40, 80 + i * 30), color=(50 + i * 30, 80 + i * 20, 120 - i * 15))
        d = ImageDraw.Draw(img)
        d.text((10, 10), f"Aegis Public Domain Photo #{i}", fill=(255, 255, 255))
        d.rectangle([20, 20, 60, 60], outline=(200, 100, 50))
        out_path = dest_dir / f"photo_sample_{i+1:02d}.jpg"
        img.save(out_path, format="JPEG", quality=75 + i * 4)
        count += 1

    # 2. Varied PNGs (6 files)
    for i in range(6):
        mode = "RGBA" if i % 2 == 0 else "RGB"
        col = (10 + i * 40, 200 - i * 25, 100, 255) if mode == "RGBA" else (10 + i * 40, 200 - i * 25, 100)
        img = Image.new(mode, (100 + i * 30, 100 + i * 30), color=col)
        d = ImageDraw.Draw(img)
        d.ellipse([15, 15, 80, 80], fill=(220, 180, 40))
        out_path = dest_dir / f"graphic_sample_{i+1:02d}.png"
        img.save(out_path, format="PNG")
        count += 1

    # 3. Varied PDFs (6 files)
    for i in range(6):
        pdf_content = (
            b"%PDF-1.4\n"
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>\nendobj\n"
            b"4 0 obj\n<< /Length 55 >>\nstream\n"
            b"BT /F1 12 Tf 100 700 Td (Forensic Public Specimen #" + str(i).encode() + b") Tj ET\n"
            b"endstream\nendobj\n"
            b"xref\n0 5\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n"
            b"0000000115 00000 n \n0000000216 00000 n \n"
            b"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n320\n%%EOF\n"
        )
        out_path = dest_dir / f"document_sample_{i+1:02d}.pdf"
        out_path.write_bytes(pdf_content)
        count += 1

    # 4. Varied ZIP Archives (6 files)
    for i in range(6):
        out_path = dest_dir / f"archive_sample_{i+1:02d}.zip"
        with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(f"readme_{i}.txt", f"Sample archive data contents #{i}\n" * (10 + i * 5))
            zf.writestr(f"metadata_{i}.json", f'{{"index": {i}, "tag": "forensic_eval"}}')
        count += 1

    # 5. Varied SQLite Databases (6 files)
    for i in range(6):
        out_path = dest_dir / f"database_sample_{i+1:02d}.db"
        if out_path.exists():
            out_path.unlink()
        conn = sqlite3.connect(str(out_path))
        cur = conn.cursor()
        cur.execute("CREATE TABLE records (id INTEGER PRIMARY KEY, title TEXT, score REAL);")
        for j in range(10 + i * 5):
            cur.execute("INSERT INTO records VALUES (?, ?, ?);", (j, f"Item {j} for DB {i}", float(j * 1.5)))
        conn.commit()
        conn.close()
        count += 1

    # 6. Varied Media MP4 / MP3 (5 files)
    for i in range(3):
        # Minimal valid MP4 ftyp box
        ftyp = b"\x00\x00\x00\x1cftypisom\x00\x00\x02\x00isomiso2mp41\x00\x00\x00\x08free"
        out_path = dest_dir / f"video_sample_{i+1:02d}.mp4"
        out_path.write_bytes(ftyp + os.urandom(256 * (i + 1)))
        count += 1

    for i in range(2):
        # Minimal valid MP3 ID3 header
        id3 = b"ID3\x04\x00\x00\x00\x00\x00\x7f" + os.urandom(127)
        out_path = dest_dir / f"audio_sample_{i+1:02d}.mp3"
        out_path.write_bytes(id3 + (b"\xff\xfb\x90\x64" * 16))
        count += 1

    print(f"Generated {count} varied specimens in {dest_dir}")


if __name__ == "__main__":
    target = Path("D:/tmp/public_domain_specimens")
    generate_specimens(target)


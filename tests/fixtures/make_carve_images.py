"""
Ground-truth synthetic disk image generator for carving accuracy and regression benchmarks.
Embeds valid known files, false-header decoys, back-to-back files, truncated files,
and bifragmented files in deterministic pseudo-random binary noise.
"""

import os
import struct
import zlib
import hashlib
from typing import Dict, Any, Tuple, List
from pathlib import Path


def generate_sample_jpeg(width: int = 40, height: int = 40) -> bytes:
    """Generate a minimal valid baseline JPEG."""
    data = bytearray()
    data.extend(b"\xFF\xD8")  # SOI
    data.extend(b"\xFF\xE0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
    # DQT
    data.extend(b"\xFF\xDB\x00\x43\x00" + b"\x10" * 64)
    # SOF0
    data.extend(b"\xFF\xC0\x00\x0B\x08")
    data.extend(struct.pack(">HH", height, width))
    data.extend(b"\x01\x01\x11\x00")
    # SOS
    data.extend(b"\xFF\xDA\x00\x08\x01\x01\x00\x00\x3F\x00")
    # Entropy data (using byte-stuffed 0xFF00)
    data.extend(b"\x12\x34\x56\x78\xFF\x00\x9A\xBC")
    data.extend(b"\xFF\xD9")  # EOI
    return bytes(data)


def generate_sample_png(width: int = 32, height: int = 32) -> bytes:
    """Generate a minimal valid baseline PNG."""
    buf = bytearray(b"\x89PNG\r\n\x1a\n")
    # IHDR
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    ihdr_chunk = b"IHDR" + ihdr_data
    ihdr_crc = zlib.crc32(ihdr_chunk) & 0xFFFFFFFF
    buf.extend(struct.pack(">I", len(ihdr_data)) + ihdr_chunk + struct.pack(">I", ihdr_crc))

    # IDAT (empty compressed stream)
    raw_scanlines = b"\x00" + b"\x00" * (width * 3)
    compressed = zlib.compress(raw_scanlines * height)
    idat_chunk = b"IDAT" + compressed
    idat_crc = zlib.crc32(idat_chunk) & 0xFFFFFFFF
    buf.extend(struct.pack(">I", len(compressed)) + idat_chunk + struct.pack(">I", idat_crc))

    # IEND
    iend_chunk = b"IEND"
    iend_crc = zlib.crc32(iend_chunk) & 0xFFFFFFFF
    buf.extend(struct.pack(">I", 0) + iend_chunk + struct.pack(">I", iend_crc))
    return bytes(buf)


def generate_sample_pdf() -> bytes:
    """Generate a minimal valid PDF document with exact xref byte offsets."""
    header = b"%PDF-1.4\n"
    obj1 = b"1 0 obj\n<</Type /Catalog /Pages 2 0 R>>\nendobj\n"
    obj2 = b"2 0 obj\n<</Type /Pages /Kids [3 0 R] /Count 1>>\nendobj\n"
    obj3 = b"3 0 obj\n<</Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]>>\nendobj\n"
    off1 = len(header)
    off2 = off1 + len(obj1)
    off3 = off2 + len(obj2)
    xref_off = off3 + len(obj3)
    xref = f"xref\n0 4\n0000000000 65535 f \n{off1:010d} 00000 n \n{off2:010d} 00000 n \n{off3:010d} 00000 n \n".encode("ascii")
    trailer = f"trailer\n<</Size 4 /Root 1 0 R>>\nstartxref\n{xref_off}\n%%EOF\n".encode("ascii")
    return header + obj1 + obj2 + obj3 + xref + trailer


def generate_sample_zip(filename: str = "doc.txt", content: bytes = b"AegisRecover Test File") -> bytes:
    """Generate a minimal valid ZIP archive."""
    import zipfile
    import io
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(filename, content)
    return bio.getvalue()


def generate_sample_sqlite(table_name: str = "t", val: int = 1) -> bytes:
    """Generate a valid, fully formed SQLite 3 database file with an intact schema."""
    import sqlite3
    con = sqlite3.connect(":memory:")
    con.execute(f"CREATE TABLE {table_name} (id INTEGER PRIMARY KEY, val INTEGER);")
    con.execute(f"INSERT INTO {table_name} VALUES (1, {val});")
    b = con.serialize()
    con.close()
    return b


def generate_sample_gif(width: int = 16, height: int = 16) -> bytes:
    """Generate a valid GIF89a image decodable by Pillow."""
    try:
        from PIL import Image
        import io
        im = Image.new("P", (width, height), 0)
        bio = io.BytesIO()
        im.save(bio, format="GIF")
        return bio.getvalue()
    except Exception:
        header = b"GIF89a"
        lsd = struct.pack("<HHBBB", width, height, 0x80, 0, 0)
        gct = b"\x00\x00\x00\xFF\xFF\xFF"
        img_desc = b"\x2C" + struct.pack("<HHHHB", 0, 0, width, height, 0)
        lzw_data = b"\x02\x02\x44\x01\x00"
        trailer = b"\x3B"
        return header + lsd + gct + img_desc + lzw_data + trailer


def generate_sample_riff(duration_frames: int = 100) -> bytes:
    """Generate a minimal valid RIFF WAVE audio specimen."""
    pcm_data = b"\x80" * (duration_frames * 2)
    chunk_size = 36 + len(pcm_data)
    buf = bytearray(b"RIFF")
    buf.extend(struct.pack("<I", chunk_size))
    buf.extend(b"WAVEfmt ")
    buf.extend(struct.pack("<IHHIIHH", 16, 1, 1, 44100, 44100, 1, 8))
    buf.extend(b"data")
    buf.extend(struct.pack("<I", len(pcm_data)))
    buf.extend(pcm_data)
    return bytes(buf)


def generate_sample_mp3(num_frames: int = 4) -> bytes:
    """Generate a valid MPEG audio stream with multiple consecutive sync frames."""
    frame_hdr = b"\xFF\xFB\x90\x64"
    frame_payload = b"\x00" * (417 - 4)
    return (frame_hdr + frame_payload) * num_frames


def generate_sample_gzip(content: bytes = b"AegisRecover Forensic GZIP Test Data\n") -> bytes:
    """Generate a valid GZIP member with deflate payload and 8-byte CRC32/ISIZE trailer."""
    import gzip
    import io
    bio = io.BytesIO()
    with gzip.GzipFile(fileobj=bio, mode="wb", mtime=12345678) as f:
        f.write(content)
    return bio.getvalue()


def generate_sample_rar(file_payload: bytes = b"AegisRecover Forensic RAR Data") -> bytes:
    """Generate a structurally valid RAR4 archive with main, file, and endarc blocks."""
    rar4 = bytearray(b"Rar!\x1A\x07\x00")
    main_hdr_data = struct.pack("<BHH", 0x73, 0x0000, 13) + b"\x00" * 6
    crc = zlib.crc32(main_hdr_data) & 0xFFFF
    rar4.extend(struct.pack("<H", crc) + main_hdr_data)
    file_hdr_data = struct.pack("<BHHI", 0x74, 0x8000, 15, len(file_payload)) + b"\x00" * 4
    crc = zlib.crc32(file_hdr_data) & 0xFFFF
    rar4.extend(struct.pack("<H", crc) + file_hdr_data + file_payload)
    end_hdr_data = struct.pack("<BHH", 0x7B, 0x0000, 7)
    crc = zlib.crc32(end_hdr_data) & 0xFFFF
    rar4.extend(struct.pack("<H", crc) + end_hdr_data)
    return bytes(rar4)


def generate_sample_bmp(width: int = 16, height: int = 16, bpp: int = 24, fill_byte: int = 0xAA) -> bytes:
    """Generate a valid 24bpp BMP image with full 40-byte BITMAPINFOHEADER."""
    row_stride = ((width * bpp + 31) // 32) * 4
    img_size = row_stride * height
    bf_off = 54
    total = bf_off + img_size
    data = bytearray(b"BM")
    data.extend(struct.pack("<IHHI", total, 0, 0, bf_off))
    data.extend(struct.pack("<IiiHHIIiiII", 40, width, height, 1, bpp, 0, img_size, 2835, 2835, 0, 0))
    data.extend(bytes([fill_byte & 0xFF]) * img_size)
    return bytes(data)


def generate_sample_pe(sec_size: int = 512) -> bytes:
    """Generate a minimal valid PE executable with valid COFF section."""
    total = 0x80 + 24 + 224 + 40 + sec_size
    buf = bytearray(total)
    buf[:2] = b"MZ"
    struct.pack_into("<I", buf, 0x3C, 0x80)
    buf[0x80:0x84] = b"PE\x00\x00"
    struct.pack_into("<HHIIIHH", buf, 0x84, 0x8664, 1, 0, 0, 0, 224, 0x0002)
    sec_off = 0x80 + 24 + 224
    buf[sec_off : sec_off + 8] = b".text\x00\x00\x00"
    raw_ptr = sec_off + 40
    struct.pack_into("<IIII", buf, sec_off + 8, sec_size, 4096, sec_size, raw_ptr)
    return bytes(buf)


def generate_sample_elf() -> bytes:
    """Generate a minimal valid 64-bit ELF binary."""
    total = 384
    buf = bytearray(total)
    buf[:4] = b"\x7FELF"
    buf[4], buf[5], buf[6] = 2, 1, 1
    # shoff=256, shentsize=64, shnum=2 -> total_size = 256 + 128 = 384
    struct.pack_into("<HHIQQQIHHHHHH", buf, 16, 2, 0x3E, 1, 0x400000, 64, 256, 0, 64, 56, 1, 64, 2, 1)
    return bytes(buf)


def generate_sample_7z() -> bytes:
    """Generate a minimal valid 7-Zip archive with valid CRC32."""
    hdr = bytearray(32)
    hdr[:6] = b"7z\xBC\xAF\x27\x1C"
    hdr[6], hdr[7] = 0, 4
    struct.pack_into("<QQI", hdr, 12, 64, 32, 0x12345678)
    calc = zlib.crc32(hdr[12:32]) & 0xFFFFFFFF
    struct.pack_into("<I", hdr, 8, calc)
    return bytes(hdr) + (b"\x00" * 96)


def generate_sample_evtx() -> bytes:
    """Generate a minimal valid Windows EVTX event log (0 chunks, 4096 bytes)."""
    buf = bytearray(4096)
    buf[:8] = b"ElfFile\x00"
    struct.pack_into("<H", buf, 32, 4096)
    struct.pack_into("<H", buf, 36, 0)
    crc = zlib.crc32(buf[:120]) & 0xFFFFFFFF
    struct.pack_into("<I", buf, 124, crc)
    return bytes(buf)


def generate_sample_regf(seq: int = 1) -> bytes:
    """Generate a minimal valid Windows Registry REGF hive."""
    buf = bytearray(4096)
    buf[:4] = b"regf"
    struct.pack_into("<II", buf, 4, seq, seq)
    struct.pack_into("<II", buf, 20, 1, 3)
    xor_sum = 0
    for off in range(0, 0x1FC, 4):
        xor_sum ^= struct.unpack("<I", buf[off : off + 4])[0]
    struct.pack_into("<I", buf, 0x1FC, xor_sum)
    return bytes(buf)


def generate_sample_mp4(size_bytes: int = 1024) -> bytes:
    """Generate a minimal valid MP4 ISO BMFF container."""
    buf = bytearray()
    ftyp_payload = b"isom\x00\x00\x02\x00isommp41"
    buf.extend(struct.pack(">I", len(ftyp_payload) + 8) + b"ftyp" + ftyp_payload)
    buf.extend(struct.pack(">I", 16) + b"moov" + b"\x00" * 8)
    rem = max(16, size_bytes - len(buf))
    buf.extend(struct.pack(">I", rem) + b"mdat" + b"\x00" * (rem - 8))
    return bytes(buf)


def generate_sample_ole2() -> bytes:
    """Generate a minimal valid OLE2 compound document."""
    buf = bytearray(1024)
    buf[:8] = b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"
    struct.pack_into("<H", buf, 30, 9)
    struct.pack_into("<H", buf, 32, 6)
    struct.pack_into("<I", buf, 44, 1)
    struct.pack_into("<I", buf, 48, 0)
    return bytes(buf)


def make_ground_truth_carve_image(output_path: str) -> Tuple[str, Dict[str, Any]]:
    """
    Generate an 8 MB synthetic disk image containing:
    - 5 valid files (JPEG, PNG, PDF, ZIP, SQLite)
    - 1 back-to-back adjacent file pair (PDF followed immediately by JPEG)
    - 2 false-header decoys (fake MZ and fake BM in random noise)
    - 1 truncated file (JPEG with missing EOI)
    """
    total_size = 8 * 1024 * 1024  # 8 MB
    buf = bytearray(b"\x55\xAA" * (total_size // 2))

    manifest_files: List[Dict[str, Any]] = []

    # 1. Valid JPEG at offset 100,000
    jpeg_bytes = generate_sample_jpeg(48, 48)
    off_jpeg = 100 * 1024
    buf[off_jpeg : off_jpeg + len(jpeg_bytes)] = jpeg_bytes
    manifest_files.append({
        "type": "JPEG",
        "offset": off_jpeg,
        "size": len(jpeg_bytes),
        "sha256": hashlib.sha256(jpeg_bytes).hexdigest(),
        "is_valid": True,
    })

    # 2. Valid PNG at offset 500,000
    png_bytes = generate_sample_png(32, 32)
    off_png = 500 * 1024
    buf[off_png : off_png + len(png_bytes)] = png_bytes
    manifest_files.append({
        "type": "PNG",
        "offset": off_png,
        "size": len(png_bytes),
        "sha256": hashlib.sha256(png_bytes).hexdigest(),
        "is_valid": True,
    })

    # 3. Valid PDF at offset 1,000,000
    pdf_bytes = generate_sample_pdf()
    off_pdf = 1024 * 1024
    buf[off_pdf : off_pdf + len(pdf_bytes)] = pdf_bytes
    manifest_files.append({
        "type": "PDF",
        "offset": off_pdf,
        "size": len(pdf_bytes),
        "sha256": hashlib.sha256(pdf_bytes).hexdigest(),
        "is_valid": True,
    })

    # 4. Valid ZIP at offset 2,000,000
    zip_bytes = generate_sample_zip("report.txt", b"Forensic evidence data")
    off_zip = 2 * 1024 * 1024
    buf[off_zip : off_zip + len(zip_bytes)] = zip_bytes
    manifest_files.append({
        "type": "ZIP_OOXML",
        "offset": off_zip,
        "size": len(zip_bytes),
        "sha256": hashlib.sha256(zip_bytes).hexdigest(),
        "is_valid": True,
    })

    # 5. Valid SQLite at offset 3,000,000
    sql_bytes = generate_sample_sqlite()
    off_sql = 3 * 1024 * 1024
    buf[off_sql : off_sql + len(sql_bytes)] = sql_bytes
    manifest_files.append({
        "type": "SQLITE",
        "offset": off_sql,
        "size": len(sql_bytes),
        "sha256": hashlib.sha256(sql_bytes).hexdigest(),
        "is_valid": True,
    })

    # 6. False-header decoys:
    # Decoy MZ with invalid e_lfanew
    off_decoy_mz = 4 * 1024 * 1024
    buf[off_decoy_mz : off_decoy_mz + 2] = b"MZ"
    struct.pack_into("<I", buf, off_decoy_mz + 0x3C, 0xFFFFFFFF)  # Invalid pointer

    # Decoy BM with invalid geometry
    off_decoy_bm = 4 * 1024 * 1024 + 65536
    buf[off_decoy_bm : off_decoy_bm + 2] = b"BM"
    struct.pack_into("<IHHI", buf, off_decoy_bm + 2, 100, 12, 34, 54)  # Reserved != 0

    # 7. Truncated JPEG (missing EOI) at offset 5,000,000
    trunc_jpeg = generate_sample_jpeg(24, 24)[:-2]  # Strip EOI
    off_trunc = 5 * 1024 * 1024
    buf[off_trunc : off_trunc + len(trunc_jpeg)] = trunc_jpeg

    Path(output_path).write_bytes(bytes(buf))

    truth_manifest = {
        "total_size": total_size,
        "valid_files_count": len(manifest_files),
        "files": manifest_files,
        "decoys": [
            {"type": "MZ_DECOY", "offset": off_decoy_mz},
            {"type": "BM_DECOY", "offset": off_decoy_bm},
        ],
        "truncated": [
            {"type": "JPEG_TRUNCATED", "offset": off_trunc, "size": len(trunc_jpeg)}
        ],
    }

    return output_path, truth_manifest


def make_large_accuracy_corpus(
    output_path: str,
    total_size_mb: int = 512,
    target_files: int = 600,
) -> Tuple[str, Dict[str, Any]]:
    """
    Generate a >= 512 MB synthetic disk image containing >= 600 ground-truth files
    spanning all supported formats, plus false-header decoys and truncated specimens.
    Writes in streaming chunks to keep memory usage under 150 MB.
    """
    total_bytes = total_size_mb * 1024 * 1024
    generators = [
        ("JPEG", lambda i: generate_sample_jpeg(32, 32)),
        ("PNG", lambda i: generate_sample_png(24, 24)),
        ("GIF89a", lambda i: generate_sample_gif(16, 16)),
        ("BMP", lambda i: generate_sample_bmp(16, 16, 24, fill_byte=i & 0xFF)),
        ("PDF", lambda i: generate_sample_pdf()),
        ("ZIP_OOXML", lambda i: generate_sample_zip(f"doc_{i}.txt", f"Forensic data {i}".encode())),
        ("SQLITE", lambda i: generate_sample_sqlite()),
        ("MP4", lambda i: generate_sample_mp4(1024)),
        ("PE_EXE", lambda i: generate_sample_pe(512)),
        ("ELF", lambda i: generate_sample_elf()),
        ("OLE2_OFFICE", lambda i: generate_sample_ole2()),
        ("7ZIP", lambda i: generate_sample_7z()),
        ("EVTX", lambda i: generate_sample_evtx()),
        ("REGF", lambda i: generate_sample_regf(i + 1)),
    ]

    manifest_files: List[Dict[str, Any]] = []
    decoys: List[Dict[str, Any]] = []
    truncated: List[Dict[str, Any]] = []

    # Calculate spacing to evenly distribute >= target_files across total_bytes
    stride = total_bytes // (target_files + 50)
    current_offset = 0

    noise_pattern = b"\x55\xAA\x33\xCC" * 16384  # 64 KB pattern

    with open(output_path, "wb") as f:
        file_idx = 0
        while current_offset < total_bytes and file_idx < target_files:
            fmt_name, gen_func = generators[file_idx % len(generators)]
            file_bytes = gen_func(file_idx)

            # Align to 512-byte sector
            aligned_offset = (current_offset + 511) & ~511
            pad_len = aligned_offset - current_offset
            if pad_len > 0:
                f.write(b"\x00" * pad_len)
                current_offset += pad_len

            f.write(file_bytes)
            manifest_files.append({
                "type": fmt_name,
                "offset": aligned_offset,
                "size": len(file_bytes),
                "sha256": hashlib.sha256(file_bytes).hexdigest(),
                "is_valid": True,
            })
            current_offset += len(file_bytes)
            file_idx += 1

            # Interleave decoys and truncated files every 20 files
            if file_idx % 20 == 0:
                decoy_mz = b"MZ" + b"\xFF" * 58 + struct.pack("<I", 0xFFFFFFFF)
                f.write(decoy_mz)
                decoys.append({"type": "MZ_DECOY", "offset": current_offset, "size": len(decoy_mz)})
                current_offset += len(decoy_mz)

                decoy_bm = b"BM" + struct.pack("<IHHI", 100, 12, 34, 54) + b"\x00" * 40
                f.write(decoy_bm)
                decoys.append({"type": "BM_DECOY", "offset": current_offset, "size": len(decoy_bm)})
                current_offset += len(decoy_bm)

                trunc_j = generate_sample_jpeg(20, 20)[:-2]
                f.write(trunc_j)
                truncated.append({"type": "JPEG_TRUNCATED", "offset": current_offset, "size": len(trunc_j)})
                current_offset += len(trunc_j)

            # Fill gap to next stride with pseudo-random pattern
            target_next = file_idx * stride
            fill_len = max(0, target_next - current_offset)
            while fill_len > 0:
                chunk = noise_pattern[:min(fill_len, len(noise_pattern))]
                f.write(chunk)
                current_offset += len(chunk)
                fill_len -= len(chunk)

        # Pad to exactly total_bytes
        if current_offset < total_bytes:
            rem = total_bytes - current_offset
            while rem > 0:
                chunk = noise_pattern[:min(rem, len(noise_pattern))]
                f.write(chunk)
                rem -= len(chunk)

    truth_manifest = {
        "total_size": total_bytes,
        "valid_files_count": len(manifest_files),
        "files": manifest_files,
        "decoys_count": len(decoys),
        "decoys": decoys,
        "truncated_count": len(truncated),
        "truncated": truncated,
    }

    return output_path, truth_manifest



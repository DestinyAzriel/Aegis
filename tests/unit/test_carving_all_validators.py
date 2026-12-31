"""
Comprehensive validator unit tests covering all modules in src/core/carving/formats/.
For every validator module:
  - Valid sample: complete, correct structure and detected length.
  - Truncated sample: incomplete or truncated structure correctly flagged.
  - Corrupted field sample: checksum mismatch, invalid dimension, or bad metadata.
  - Decoy sample: false-positive magic bytes followed by garbage rejected or given low score.
"""

import struct
import zlib
import pytest

from src.core.carving.formats.jpeg import validate_jpeg
from src.core.carving.formats.png import validate_png
from src.core.carving.formats.gif import validate_gif
from src.core.carving.formats.bmp import validate_bmp
from src.core.carving.formats.pdf import validate_pdf
from src.core.carving.formats.zip_ooxml import validate_zip
from src.core.carving.formats.media_container import validate_isobmff_mp4, validate_riff
from src.core.carving.formats.database import validate_sqlite
from src.core.carving.formats.executable import validate_pe, validate_elf
from src.core.carving.formats.compound import validate_ole2
from src.core.carving.formats.archive import validate_7z, validate_rar, validate_gzip
from src.core.carving.formats.audio import validate_mp3
from src.core.carving.formats.system_logs import validate_evtx, validate_regf


# ===========================================================================
# 1. JPEG
# ===========================================================================
def test_jpeg_valid():
    data = (
        b"\xFF\xD8\xFF\xE0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        b"\xFF\xC0\x00\x0B\x08\x00\x10\x00\x10\x01\x01\x11\x00"
        b"\xFF\xDA\x00\x08\x01\x01\x00\x00\x3F\x00\x12\x34\xFF\xD9"
    )
    res = validate_jpeg(data)
    assert res.score >= 0.95 and res.complete and not res.truncated
    assert res.detected_length == len(data)


def test_jpeg_truncated():
    data = b"\xFF\xD8\xFF\xC0\x00\x0B\x08\x00\x10\x00\x10\x01\x01\x11\x00\xFF\xDA\x00\x08\x01\x01\x00\x00\x3F\x00\x12"
    res = validate_jpeg(data)
    assert not res.complete and res.truncated


def test_jpeg_corrupted_field():
    # Corrupted marker length < 2
    data = b"\xFF\xD8\xFF\xE0\x00\x01JFIF"
    res = validate_jpeg(data)
    assert res.score <= 0.2 and res.truncated


def test_jpeg_decoy():
    # False SOI followed by non-JPEG random noise
    data = b"\xFF\xD8\xAA\xBB\xCC\xDD\xEE\xFF"
    res = validate_jpeg(data)
    assert not res.complete


# ===========================================================================
# 2. PNG
# ===========================================================================
def test_png_valid():
    buf = bytearray(b"\x89PNG\r\n\x1a\n")
    ihdr = b"IHDR" + struct.pack(">IIBBBBB", 16, 16, 8, 2, 0, 0, 0)
    buf.extend(struct.pack(">I", 13) + ihdr + struct.pack(">I", zlib.crc32(ihdr) & 0xFFFFFFFF))
    iend = b"IEND"
    buf.extend(struct.pack(">I", 0) + iend + struct.pack(">I", zlib.crc32(iend) & 0xFFFFFFFF))
    res = validate_png(bytes(buf))
    assert res.score == 1.0 and res.complete and res.detected_length == len(buf)


def test_png_truncated():
    buf = bytearray(b"\x89PNG\r\n\x1a\n")
    ihdr = b"IHDR" + struct.pack(">IIBBBBB", 16, 16, 8, 2, 0, 0, 0)
    buf.extend(struct.pack(">I", 13) + ihdr + struct.pack(">I", zlib.crc32(ihdr) & 0xFFFFFFFF))
    # Missing IEND
    res = validate_png(bytes(buf))
    assert not res.complete and res.truncated


def test_png_corrupted_crc():
    buf = bytearray(b"\x89PNG\r\n\x1a\n")
    ihdr = b"IHDR" + struct.pack(">IIBBBBB", 16, 16, 8, 2, 0, 0, 0)
    # Bad CRC (0xDEADBEEF)
    buf.extend(struct.pack(">I", 13) + ihdr + struct.pack(">I", 0xDEADBEEF))
    iend = b"IEND"
    buf.extend(struct.pack(">I", 0) + iend + struct.pack(">I", zlib.crc32(iend) & 0xFFFFFFFF))
    res = validate_png(bytes(buf))
    assert res.metadata.get("crc_errors", 0) > 0
    assert res.score < 1.0


def test_png_decoy():
    res = validate_png(b"\x89PNG\r\n\x1a\nGARBAGE_PAYLOAD")
    assert not res.complete


# ===========================================================================
# 3. GIF
# ===========================================================================
def test_gif_valid():
    # GIF89a minimal: 6-byte magic + 7-byte screen desc + trailer (0x3B)
    data = b"GIF89a" + struct.pack("<HHBBB", 10, 10, 0, 0, 0) + b"\x3B"
    res = validate_gif(data)
    assert res.score >= 0.90 and res.complete and res.detected_length == len(data)


def test_gif_truncated():
    data = b"GIF89a" + struct.pack("<HHBBB", 10, 10, 0, 0, 0)
    res = validate_gif(data)
    assert not res.complete and res.truncated


def test_gif_corrupted():
    # Corrupted block intro
    data = b"GIF89a" + struct.pack("<HHBBB", 10, 10, 0, 0, 0) + b"\xFF\xAA\xBB"
    res = validate_gif(data)
    assert not res.complete


def test_gif_decoy():
    res = validate_gif(b"GIF89a\x00\x00\x00\x00\x00\x00\x00INVALID")
    assert not res.complete


# ===========================================================================
# 4. BMP
# ===========================================================================
def test_bmp_valid():
    width, height, bpp = 8, 8, 24
    row_stride = ((width * bpp + 31) // 32) * 4
    img_size = row_stride * height
    bf_off = 54
    total = bf_off + img_size
    data = bytearray(b"BM")
    data.extend(struct.pack("<IHHI", total, 0, 0, bf_off))
    data.extend(struct.pack("<IiiHHI", 40, width, height, 1, bpp, 0))
    data.extend(b"\x00" * img_size)
    res = validate_bmp(bytes(data))
    assert res.score >= 0.90 and res.complete and res.detected_length == total


def test_bmp_truncated():
    # Truncated header (< 54 bytes)
    data = b"BM" + struct.pack("<IHHI", 1000, 0, 0, 54)
    res = validate_bmp(data)
    assert not res.complete and res.score == 0.0


def test_bmp_corrupted():
    data = bytearray(b"BM")
    data.extend(struct.pack("<IHHI", 100, 0, 0, 54))
    data.extend(struct.pack("<IiiHHI", 99, 10, 10, 1, 24, 0))  # Invalid bi_size != 40
    res = validate_bmp(bytes(data))
    assert res.score <= 0.2


def test_bmp_decoy():
    # 'BM' followed by random text / noise
    data = b"BM" + b"\x55\xAA" * 26
    res = validate_bmp(data)
    assert res.score <= 0.2


# ===========================================================================
# 5. PDF
# ===========================================================================
def test_pdf_valid():
    data = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\nxref\n0 2\nstartxref\n30\n%%EOF\n"
    res = validate_pdf(data)
    assert res.score >= 0.95 and res.complete and res.detected_length == len(data)


def test_pdf_truncated():
    data = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\n"
    res = validate_pdf(data)
    assert not res.complete and res.truncated


def test_pdf_corrupted():
    data = b"%PDF-1.4\n" + b"\x00" * 200
    res = validate_pdf(data)
    assert not res.complete


def test_pdf_decoy():
    data = b"%PDF-" + b"NOT_A_PDF_DOCUMENT_TEXT_PAYLOAD" * 5
    res = validate_pdf(data)
    assert not res.complete


# ===========================================================================
# 6. ZIP / OOXML
# ===========================================================================
def test_zip_valid():
    import zipfile
    import io
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("test.txt", b"AegisRecover Forensic ZIP Validation")
    data = bio.getvalue()
    res = validate_zip(data)
    assert res.score >= 0.95 and res.complete and res.detected_length == len(data)


def test_zip_truncated():
    # Only local header without EOCD
    data = b"PK\x03\x04\x14\x00\x00\x00\x00\x00\x00\x00\x00\x00" + b"\x00" * 30
    res = validate_zip(data)
    assert not res.complete and res.truncated


def test_zip_corrupted():
    # PK\x03\x04 followed by corrupted fields
    data = b"PK\x03\x04\x00\x00" + b"\xFF" * 40
    res = validate_zip(data)
    assert not res.complete


def test_zip_decoy():
    data = b"PK\x03\x04" + b"\xAA\x55" * 20
    res = validate_zip(data)
    assert not res.complete


# ===========================================================================
# 7. MP4 / ISOBMFF
# ===========================================================================
def test_mp4_valid():
    data = bytearray()
    ftyp_payload = b"isom\x00\x00\x02\x00isommp41"
    data.extend(struct.pack(">I", len(ftyp_payload) + 8) + b"ftyp" + ftyp_payload)
    data.extend(struct.pack(">I", 16) + b"moov" + b"\x00" * 8)
    data.extend(struct.pack(">I", 16) + b"mdat" + b"\x00" * 8)
    res = validate_isobmff_mp4(bytes(data))
    assert res.score >= 0.90 and res.complete and res.detected_length == len(data)


def test_mp4_truncated():
    data = struct.pack(">I", 100000) + b"ftypisom"
    res = validate_isobmff_mp4(data)
    assert not res.complete and res.truncated


def test_mp4_corrupted():
    # Non-printable atom box type
    data = struct.pack(">I", 32) + b"\x00\x01\x02\x03" + b"\x00" * 24
    res = validate_isobmff_mp4(data)
    assert not res.complete


def test_mp4_decoy():
    data = b"\x00\x00\x00\x18ftyp" + b"\xFF" * 40
    res = validate_isobmff_mp4(data)
    assert not res.complete


# ===========================================================================
# 8. RIFF (WAV / WEBP)
# ===========================================================================
def test_riff_valid():
    # RIFF WAV: 12-byte header + fmt chunk + data chunk
    data = bytearray(b"RIFF")
    data.extend(struct.pack("<I", 36))  # size - 8
    data.extend(b"WAVE")
    data.extend(b"fmt " + struct.pack("<I", 16) + b"\x01\x00\x01\x00\x44\xAC\x00\x00\x88\x58\x01\x00\x02\x00\x10\x00")
    data.extend(b"data" + struct.pack("<I", 4) + b"\x00\x00\x00\x00")
    res = validate_riff(bytes(data))
    assert res.score >= 0.90 and res.complete and res.detected_length == 44


def test_riff_truncated():
    # Header shorter than 12 bytes
    data = b"RIFF" + struct.pack("<I", 10000)
    res = validate_riff(data)
    assert not res.complete and res.score == 0.0


def test_riff_corrupted():
    # Bad declared size < 12
    data = b"RIFF" + struct.pack("<I", 2) + b"WAVE"
    res = validate_riff(data)
    assert res.score <= 0.2 and not res.complete


def test_riff_decoy():
    data = b"RIFF" + b"\x00\x00\x00\x00GARBAGE_PAYLOAD"
    res = validate_riff(data)
    assert not res.complete


# ===========================================================================
# 9. SQLite 3
# ===========================================================================
def test_sqlite_valid():
    data = bytearray(4096 * 2)
    data[:16] = b"SQLite format 3\x00"
    struct.pack_into(">H", data, 16, 4096)
    data[18] = 1
    data[19] = 1
    struct.pack_into(">I", data, 28, 2)  # 2 pages
    res = validate_sqlite(bytes(data))
    assert res.score == 1.0 and res.complete and res.detected_length == 8192


def test_sqlite_truncated():
    # Truncated header (< 100 bytes)
    data = b"SQLite format 3\x00" + b"\x00" * 40
    res = validate_sqlite(data)
    assert not res.complete and res.score == 0.0


def test_sqlite_corrupted():
    data = bytearray(100)
    data[:16] = b"SQLite format 3\x00"
    struct.pack_into(">H", data, 16, 3000)  # Invalid: not power of 2
    res = validate_sqlite(bytes(data))
    assert res.score <= 0.2


def test_sqlite_decoy():
    data = b"SQLite format 3\x00" + b"\xFF" * 84
    res = validate_sqlite(data)
    assert not res.complete


# ===========================================================================
# 10. PE Executable
# ===========================================================================
def test_pe_valid():
    buf = bytearray(1024)
    buf[:2] = b"MZ"
    struct.pack_into("<I", buf, 0x3C, 0x80)
    buf[0x80:0x84] = b"PE\x00\x00"
    struct.pack_into("<HHIIIHH", buf, 0x84, 0x8664, 1, 0, 0, 0, 224, 0x0002)
    sec_off = 0x80 + 24 + 224
    buf[sec_off : sec_off + 8] = b".text\x00\x00\x00"
    struct.pack_into("<IIII", buf, sec_off + 8, 512, 4096, 512, 512)
    res = validate_pe(bytes(buf))
    assert res.score >= 0.95 and res.complete and res.detected_length == 1024


def test_pe_truncated():
    buf = bytearray(200)
    buf[:2] = b"MZ"
    struct.pack_into("<I", buf, 0x3C, 0x80)
    # File ends before section table finishes
    res = validate_pe(bytes(buf))
    assert not res.complete


def test_pe_corrupted():
    buf = bytearray(200)
    buf[:2] = b"MZ"
    struct.pack_into("<I", buf, 0x3C, 0x80)
    buf[0x80:0x84] = b"XX\x00\x00"  # Invalid PE magic
    res = validate_pe(bytes(buf))
    assert res.score <= 0.2


def test_pe_decoy():
    # Decoy MZ with bad e_lfanew
    buf = bytearray(b"MZ" + b"\xFF" * 100)
    struct.pack_into("<I", buf, 0x3C, 0xFFFFFFFF)
    res = validate_pe(bytes(buf))
    assert res.score <= 0.1


# ===========================================================================
# 11. ELF Executable
# ===========================================================================
def test_elf_valid():
    buf = bytearray(512)
    buf[:4] = b"\x7FELF"
    buf[4] = 2  # 64-bit
    buf[5] = 1  # LSB
    buf[6] = 1  # current ver
    struct.pack_into("<HHIQQQIHHHHHH", buf, 16, 2, 0x3E, 1, 0x400000, 64, 256, 0, 64, 56, 1, 64, 2, 1)
    res = validate_elf(bytes(buf))
    assert res.score >= 0.90 and res.complete


def test_elf_truncated():
    # Header shorter than 52 bytes
    buf = bytearray(30)
    buf[:4] = b"\x7FELF"
    res = validate_elf(bytes(buf))
    assert not res.complete


def test_elf_corrupted():
    buf = bytearray(128)
    buf[:4] = b"\x7FELF"
    buf[4] = 99  # Invalid class
    res = validate_elf(bytes(buf))
    assert res.score <= 0.2


def test_elf_decoy():
    buf = b"\x7FELF\x00\x00\x00\x00\x00\x00\x00\x00GARBAGE"
    res = validate_elf(buf)
    assert res.score <= 0.2


# ===========================================================================
# 12. OLE2 Compound Document
# ===========================================================================
def test_ole2_valid():
    buf = bytearray(1024)
    buf[:8] = b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"
    struct.pack_into("<H", buf, 30, 9)  # sector_shift=9 (512 bytes)
    struct.pack_into("<H", buf, 32, 6)  # mini_sector_shift=6
    struct.pack_into("<I", buf, 44, 1)  # 1 FAT sector
    struct.pack_into("<I", buf, 48, 0)  # first dir sector
    res = validate_ole2(bytes(buf))
    assert res.score >= 0.90 and res.complete and res.detected_length == 1024


def test_ole2_truncated():
    # Header shorter than 512 bytes
    buf = bytearray(200)
    buf[:8] = b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"
    res = validate_ole2(bytes(buf))
    assert not res.complete and res.score == 0.0


def test_ole2_corrupted():
    buf = bytearray(512)
    buf[:8] = b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"
    struct.pack_into("<H", buf, 30, 7)  # Invalid sector shift != 9 or 12
    res = validate_ole2(bytes(buf))
    assert res.score <= 0.2


def test_ole2_decoy():
    buf = b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1" + b"\x00" * 60
    res = validate_ole2(buf)
    assert not res.complete


# ===========================================================================
# 13. 7-Zip, RAR, GZIP
# ===========================================================================
def test_7z_valid_and_corrupt():
    hdr = bytearray(32)
    hdr[:6] = b"7z\xBC\xAF\x27\x1C"
    hdr[6], hdr[7] = 0, 4
    struct.pack_into("<QQI", hdr, 12, 100, 50, 0x12345678)
    calc = zlib.crc32(hdr[12:32]) & 0xFFFFFFFF
    struct.pack_into("<I", hdr, 8, calc)

    res_v = validate_7z(bytes(hdr))
    assert res_v.score == 1.0 and res_v.complete and res_v.detected_length == 182

    # Corrupted CRC
    struct.pack_into("<I", hdr, 8, 0xBAD0DEAD)
    res_c = validate_7z(bytes(hdr))
    assert res_c.score <= 0.2 and not res_c.complete


def test_rar_valid_and_decoy():
    res_v = validate_rar(b"Rar!\x1A\x07\x01\x00\x00\x01\x02")
    assert res_v.score >= 0.90 and res_v.complete

    res_d = validate_rar(b"Rar!\x1A\x07\xFF\xFFINVALID")
    assert not res_d.complete


def test_gzip_valid_and_truncated():
    """Test upgraded GZIP validator (RFC 1952 deflate stream walk + CRC32/ISIZE trailer check)."""
    import gzip
    # Build a genuine GZIP stream so the deflate-walk validator can verify CRC32+ISIZE.
    valid_gzip = gzip.compress(b"AegisRecover GZIP validator test data 1234567890" * 10)
    res_v = validate_gzip(valid_gzip)
    assert res_v.score >= 0.90 and res_v.complete, (
        f"Expected valid GZIP to pass: score={res_v.score}, complete={res_v.complete}, reason={res_v.reason}"
    )
    assert res_v.detected_length == len(valid_gzip), (
        f"Exact length mismatch: detected {res_v.detected_length}, expected {len(valid_gzip)}"
    )

    # Too short (header only, no deflate stream)
    res_t = validate_gzip(b"\x1F\x8B\x08")
    assert not res_t.complete, "Expected truncated GZIP header to fail"

    # Genuine truncated stream (cut off mid-deflate)
    res_trunc = validate_gzip(valid_gzip[:len(valid_gzip) // 2])
    assert not res_trunc.complete, "Expected mid-cut GZIP to be incomplete"
    assert res_trunc.score >= 0.4, f"Truncated stream should score >= 0.4, got {res_trunc.score}"


# ===========================================================================
# 14. Audio (MP3)
# ===========================================================================
def test_mp3_valid_and_decoy():
    # Valid MPEG-1 Layer 3 128kbps 44.1kHz frame header: requires >= 3 consecutive frames
    frame_hdr = b"\xFF\xFB\x90\x64"  # Sync + 128kbps + 44100Hz + no padding
    frame_data = frame_hdr + b"\x00" * 413  # 417 bytes frame len
    triple_frame = frame_data * 3
    res_v = validate_mp3(triple_frame)
    assert res_v.score >= 0.80 and res_v.complete

    # Decoy: 0xFFFB followed by random garbage
    decoy = b"\xFF\xFB\x90\x64" + b"\xFF\xFF\xFF\xFF" * 10
    res_d = validate_mp3(decoy)
    assert res_d.score <= 0.35 or not res_d.complete


# ===========================================================================
# 15. System Logs (EVTX and REGF)
# ===========================================================================
def test_evtx_valid_and_corrupt():
    buf = bytearray(4096)
    buf[:8] = b"ElfFile\x00"
    struct.pack_into("<H", buf, 32, 4096)  # header_size = 4096
    struct.pack_into("<H", buf, 36, 1)     # num_chunks = 1
    crc = zlib.crc32(buf[:120]) & 0xFFFFFFFF
    struct.pack_into("<I", buf, 124, crc)

    res_v = validate_evtx(bytes(buf))
    assert res_v.score == 1.0 and res_v.complete and res_v.detected_length == 4096 + 65536

    # Corrupt CRC
    struct.pack_into("<I", buf, 124, 0x11223344)
    res_c = validate_evtx(bytes(buf))
    assert res_c.score <= 0.40 and not res_c.complete


def test_regf_valid_and_decoy():
    buf = bytearray(4096)
    buf[:4] = b"regf"
    struct.pack_into("<II", buf, 20, 1, 3)  # v1.3
    # Checksum: XOR of first 0x1FC bytes in 4-byte words
    xor_sum = 0
    for off in range(0, 0x1FC, 4):
        val = struct.unpack("<I", buf[off : off + 4])[0]
        xor_sum ^= val
    struct.pack_into("<I", buf, 0x1FC, xor_sum)

    res_v = validate_regf(bytes(buf))
    assert res_v.score == 1.0 and res_v.complete

    # Decoy with bad checksum
    struct.pack_into("<I", buf, 0x1FC, 0xDEADBEEF)
    res_d = validate_regf(bytes(buf))
    assert res_d.score <= 0.40 and not res_d.complete

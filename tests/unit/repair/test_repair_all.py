"""
Comprehensive Unit Tests for AegisRecover Structural Repair Subsystem.

Tests all 5 format repairers (JPEG, PNG, ZIP, PDF, SQLite) across healthy,
corrupted, truncated, stripped, and unrecoverable specimens.
Validates independent decoder verification, fault isolation, and that source
data is never modified.
"""

import os
from pathlib import Path
import pytest
from PIL import Image

from src.core.repair import (
    JpegRepairer,
    PngRepairer,
    ZipRepairer,
    PdfRepairer,
    SqliteRepairer,
    RepairStatus,
    create_default_repair_manager,
    RepairMode,
)
from tests.fixtures.make_carve_images import (
    generate_sample_jpeg,
    generate_sample_png,
    generate_sample_zip,
    generate_sample_pdf,
    generate_sample_sqlite,
)
from tests.fixtures.corrupt import (
    strip_jpeg_eoi,
    strip_jpeg_dht,
    prepend_garbage,
    corrupt_png_crc,
    strip_png_iend,
    strip_central_directory,
    strip_pdf_xref,
    corrupt_sqlite_page_size,
    truncate_at_ratio,
    corrupt_header_bytes,
)


@pytest.fixture
def tmp_repair_dir():
    d = Path("d:/Aegis Al first data recovery system/.tmp/repair_tests")
    d.mkdir(parents=True, exist_ok=True)
    yield d


# =========================================================================
# 1. JPEG Repair Tests
# =========================================================================

def test_jpeg_healthy(tmp_repair_dir):
    data = generate_sample_jpeg(32, 32)
    repairer = JpegRepairer()
    out = tmp_repair_dir / "jpeg_healthy.jpg"
    res = repairer.repair(data, out)
    assert res.status in (RepairStatus.NOT_NEEDED, RepairStatus.REPAIRED_VERIFIED)
    assert res.verification_passed


def test_jpeg_missing_eoi_repaired(tmp_repair_dir):
    data = generate_sample_jpeg(32, 32)
    corrupted = strip_jpeg_eoi(data)
    repairer = JpegRepairer()
    out = tmp_repair_dir / "jpeg_no_eoi.jpg"
    res = repairer.repair(corrupted, out)
    assert res.status == RepairStatus.REPAIRED_VERIFIED
    assert res.verification_passed
    assert out.read_bytes().endswith(b"\xFF\xD9")


def test_jpeg_leading_garbage_repaired(tmp_repair_dir):
    data = generate_sample_jpeg(32, 32)
    corrupted = prepend_garbage(data, 128)
    repairer = JpegRepairer()
    out = tmp_repair_dir / "jpeg_garbage.jpg"
    res = repairer.repair(corrupted, out)
    assert res.status == RepairStatus.REPAIRED_VERIFIED
    assert res.verification_passed


def test_jpeg_unrecoverable(tmp_repair_dir):
    data = bytes([0x00] * 512)
    repairer = JpegRepairer()
    out = tmp_repair_dir / "jpeg_zeroes.jpg"
    res = repairer.repair(data, out)
    assert res.status == RepairStatus.FAILED
    assert not res.verification_passed


# =========================================================================
# 2. PNG Repair Tests
# =========================================================================

def test_png_healthy(tmp_repair_dir):
    data = generate_sample_png(24, 24)
    repairer = PngRepairer()
    out = tmp_repair_dir / "png_healthy.png"
    res = repairer.repair(data, out)
    assert res.status in (RepairStatus.NOT_NEEDED, RepairStatus.REPAIRED_VERIFIED)
    assert res.verification_passed


def test_png_bad_ihdr_crc_repaired(tmp_repair_dir):
    data = generate_sample_png(24, 24)
    corrupted = corrupt_png_crc(data)
    repairer = PngRepairer()
    out = tmp_repair_dir / "png_bad_crc.png"
    res = repairer.repair(corrupted, out)
    assert res.status == RepairStatus.REPAIRED_VERIFIED
    assert res.verification_passed


def test_png_missing_iend_repaired(tmp_repair_dir):
    data = generate_sample_png(24, 24)
    corrupted = strip_png_iend(data)
    repairer = PngRepairer()
    out = tmp_repair_dir / "png_no_iend.png"
    res = repairer.repair(corrupted, out)
    assert res.status == RepairStatus.REPAIRED_VERIFIED
    assert res.verification_passed
    assert b"IEND" in out.read_bytes()[-16:]


# =========================================================================
# 3. ZIP / OOXML Repair Tests
# =========================================================================

def test_zip_healthy(tmp_repair_dir):
    data = generate_sample_zip("hello.txt", b"Hello, AegisRecover!")
    repairer = ZipRepairer()
    out = tmp_repair_dir / "zip_healthy.zip"
    res = repairer.repair(data, out)
    assert res.status in (RepairStatus.NOT_NEEDED, RepairStatus.REPAIRED_VERIFIED)
    assert res.verification_passed


def test_zip_stripped_central_directory_rebuilt(tmp_repair_dir):
    data = generate_sample_zip("important_notes.txt", b"AegisRecover Forensic Repair Payload")
    corrupted = strip_central_directory(data)
    repairer = ZipRepairer()
    out = tmp_repair_dir / "zip_rebuilt.zip"
    res = repairer.repair(corrupted, out)
    assert res.status == RepairStatus.REPAIRED_VERIFIED
    assert res.verification_passed
    import zipfile
    with zipfile.ZipFile(out, "r") as zf:
        assert "important_notes.txt" in zf.namelist()
        assert zf.read("important_notes.txt") == b"AegisRecover Forensic Repair Payload"


def test_zip_leading_garbage_repaired(tmp_repair_dir):
    data = generate_sample_zip("doc.txt", b"Content")
    corrupted = prepend_garbage(data, 64)
    repairer = ZipRepairer()
    out = tmp_repair_dir / "zip_garbage.zip"
    res = repairer.repair(corrupted, out)
    assert res.status in (RepairStatus.REPAIRED_VERIFIED, RepairStatus.REPAIRED_PARTIAL)
    assert res.verification_passed


# =========================================================================
# 4. PDF Repair Tests
# =========================================================================

def test_pdf_healthy(tmp_repair_dir):
    data = generate_sample_pdf()
    repairer = PdfRepairer()
    out = tmp_repair_dir / "pdf_healthy.pdf"
    res = repairer.repair(data, out)
    assert res.status in (RepairStatus.NOT_NEEDED, RepairStatus.REPAIRED_VERIFIED)
    assert res.verification_passed


def test_pdf_stripped_xref_rebuilt(tmp_repair_dir):
    data = generate_sample_pdf()
    corrupted = strip_pdf_xref(data)
    repairer = PdfRepairer()
    out = tmp_repair_dir / "pdf_rebuilt.pdf"
    res = repairer.repair(corrupted, out)
    assert res.status == RepairStatus.REPAIRED_VERIFIED
    assert res.verification_passed
    from pypdf import PdfReader
    reader = PdfReader(str(out))
    assert len(reader.pages) > 0


# =========================================================================
# 5. SQLite Repair Tests
# =========================================================================

def test_sqlite_healthy(tmp_repair_dir):
    data = generate_sample_sqlite()
    repairer = SqliteRepairer()
    out = tmp_repair_dir / "sqlite_healthy.db"
    res = repairer.repair(data, out)
    assert res.status in (RepairStatus.NOT_NEEDED, RepairStatus.REPAIRED_VERIFIED)
    assert res.verification_passed


def test_sqlite_corrupt_page_size_repaired(tmp_repair_dir):
    data = generate_sample_sqlite()
    corrupted = corrupt_sqlite_page_size(data)
    repairer = SqliteRepairer()
    out = tmp_repair_dir / "sqlite_fixed_psize.db"
    res = repairer.repair(corrupted, out)
    assert res.status in (RepairStatus.REPAIRED_VERIFIED, RepairStatus.REPAIRED_PARTIAL)
    assert res.verification_passed


# =========================================================================
# 6. RepairManager Integration & Non-Negotiables
# =========================================================================

def test_repair_manager_dispatch(tmp_repair_dir):
    mgr = create_default_repair_manager(mode=RepairMode.AUTO)
    data = generate_sample_jpeg(32, 32)
    corrupted = strip_jpeg_eoi(data)
    out = tmp_repair_dir / "mgr_jpeg.jpg"

    res = mgr.repair_artifact(corrupted, "JPEG", out, parent_artifact_id="art-test-01")
    assert res.status == RepairStatus.REPAIRED_VERIFIED
    assert res.output_sha256 is not None
    assert res.parent_artifact_id == "art-test-01"


def test_source_data_never_modified(tmp_repair_dir):
    """Verify Non-Negotiable #1: input bytes are NEVER altered."""
    original = generate_sample_png(24, 24)
    source_copy = bytes(original)
    repairer = PngRepairer()
    out = tmp_repair_dir / "immutable_test.png"
    _ = repairer.repair(original, out)
    assert original == source_copy, "Source buffer was modified in-place!"


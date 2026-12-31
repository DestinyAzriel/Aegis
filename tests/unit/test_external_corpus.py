"""
Tests for real external forensic test corpus images.
Per docs/TEST_CORPUS.md, skips cleanly if the external images are not downloaded locally.
"""

from __future__ import annotations

import os
import sys
import hashlib
import pytest
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

CORPUS_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "disk_images"

REAL_NTFS_VHD = CORPUS_DIR / "real_ntfs.vhd"
CFREDS_IMAGE = CORPUS_DIR / "rh-investigation.dd"
DOMEX_IMAGE = CORPUS_DIR / "nps-2009-domexusers.raw"


def _verify_sha256(path: Path, expected_hash: str) -> bool:
    if not path.exists():
        return False
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1048576):
            h.update(chunk)
    return h.hexdigest().lower() == expected_hash.lower()


class TestExternalCorpus:
    def test_real_ntfs_vhd(self):
        """Test NTFS parsing against a real VHD formatted by Windows diskpart."""
        if not REAL_NTFS_VHD.exists():
            pytest.skip(
                f"Pending: Real NTFS VHD not found at {REAL_NTFS_VHD}. "
                "Run tests/fixtures/make_real_ntfs_vhd.bat as Administrator to generate it."
            )

        from src.core.media.factory import open_media
        from src.core.filesystems.ntfs.parser import NtfsFileSystem

        with open_media(str(REAL_NTFS_VHD)) as m:
            fs = NtfsFileSystem(m)
            assert fs.probe() > 0.0
            nodes = list(fs.walk())
            assert len(nodes) > 0

    def test_cfreds_hacking_image(self):
        """Test against NIST CFReDS external forensic dataset."""
        expected = "68b3d60d0e65d21a224a1b02b5db03a7d4cb94132be06915b497f1bb657ff178"
        if not CFREDS_IMAGE.exists():
            pytest.skip(
                f"Pending: NIST CFReDS image not found at {CFREDS_IMAGE}. "
                "See docs/TEST_CORPUS.md for download instructions."
            )
        assert _verify_sha256(CFREDS_IMAGE, expected), "CFReDS image hash mismatch!"

    def test_digital_corpora_fat32(self):
        """Test against Digital Corpora nps-2009-domexusers dataset."""
        expected = "d829910c7320b9e843e990c7e2b17f22e861219b1875e52c92330a1387d55928"
        if not DOMEX_IMAGE.exists():
            pytest.skip(
                f"Pending: Digital Corpora image not found at {DOMEX_IMAGE}. "
                "See docs/TEST_CORPUS.md for download instructions."
            )
        assert _verify_sha256(DOMEX_IMAGE, expected), "Digital Corpora image hash mismatch!"


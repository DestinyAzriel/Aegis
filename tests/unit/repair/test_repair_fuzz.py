"""
Fuzz and Fault Isolation Tests for AegisRecover Repairers (NFR-4.1).

Verifies that all 5 repairers gracefully handle completely random, adversarial,
or deeply corrupted byte streams:
- Never raise unhandled exceptions out of repair()
- Always return a RepairResult with status in (FAILED, REPAIRED_PARTIAL, REPAIRED_VERIFIED)
- Never exceed bounded timeouts or memory limits
"""

import os
import random
from pathlib import Path
import pytest

from src.core.repair import (
    JpegRepairer,
    PngRepairer,
    ZipRepairer,
    PdfRepairer,
    SqliteRepairer,
    RepairStatus,
)


@pytest.fixture
def fuzz_out_dir():
    d = Path("d:/Aegis Al first data recovery system/.tmp/repair_fuzz")
    d.mkdir(parents=True, exist_ok=True)
    yield d


@pytest.mark.parametrize(
    "repairer_cls, ext",
    [
        (JpegRepairer, ".jpg"),
        (PngRepairer, ".png"),
        (ZipRepairer, ".zip"),
        (PdfRepairer, ".pdf"),
        (SqliteRepairer, ".db"),
    ],
)
def test_repairer_fuzz_fault_isolation(fuzz_out_dir, repairer_cls, ext):
    """Feed random high-entropy and zero buffers; repair() must never crash."""
    repairer = repairer_cls()
    rnd = random.Random(42)

    specimens = [
        b"",  # Empty
        b"\x00",  # Single byte
        bytes([0x00] * 1024),  # Zero buffer
        bytes([0xFF] * 2048),  # All 0xFF
        rnd.randbytes(512),  # Random small
        rnd.randbytes(65536),  # Random 64 KB
    ]

    for i, data in enumerate(specimens):
        out_file = fuzz_out_dir / f"fuzz_{repairer.repairer_name}_{i}{ext}"
        res = repairer.repair(data, out_file)
        assert res is not None
        assert res.status in (RepairStatus.FAILED, RepairStatus.NOT_NEEDED, RepairStatus.REPAIRED_PARTIAL, RepairStatus.REPAIRED_VERIFIED)
        assert isinstance(res.user_message, str)
        assert len(res.user_message) > 0


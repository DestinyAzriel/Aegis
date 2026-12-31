"""
Unit tests for AegisRecover Sandbox Isolation, Limits, and Fault Containment.
"""

import os
import struct
import zlib
import zipfile
import io
import pytest
from pathlib import Path

from src.core.sandbox.broker import SandboxBroker
from src.core.sandbox.limits import (
    SandboxLimits,
    ResourceLimitExceededError,
    verify_zip_safety,
    verify_png_dimensions,
    verify_sqlite_header_limits,
    verify_gzip_deflate_safety,
)


@pytest.fixture(scope="module")
def broker():
    b = SandboxBroker()
    yield b
    b.close()


def test_sandbox_broker_ping(broker):
    """Assert sandbox broker initializes worker and responds to ping."""
    assert broker.ping() is True


def test_sandbox_broker_classify(broker):
    """Assert sandboxed classification operates cleanly over IPC."""
    # Test zero block
    zero_block = bytes([0x00] * 512)
    resp = broker.classify(zero_block)
    assert resp.get("status") == "OK"
    result = resp.get("result", {})
    assert result.get("label") == "ZERO_SPARSE"
    assert result.get("method") in ("onnx-v1", "heuristic-v1")


def test_sandbox_network_isolation():
    """Assert worker environment has network capabilities completely disabled."""
    # Verify that in worker context, socket is blocked
    import subprocess
    import sys
    
    code = """
from src.core.sandbox import worker
import socket
try:
    s = socket.socket()
    print("NETWORK_ACCESSIBLE")
except PermissionError:
    print("NETWORK_BLOCKED_SUCCESS")
"""
    res = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert "NETWORK_BLOCKED_SUCCESS" in res.stdout


def test_zip_bomb_detection():
    """Assert zip bomb with massive expansion ratio is rejected by pre-checks."""
    # Create small zip with 10MB zeroes compressed into few bytes
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("huge_bomb.bin", b"\x00" * (15 * 1024 * 1024))
    
    zip_bytes = buf.getvalue()
    
    # Custom tight limits
    tight_limits = SandboxLimits(max_zip_ratio=50.0)
    with pytest.raises(ResourceLimitExceededError) as exc_info:
        verify_zip_safety(zip_bytes, tight_limits)
    assert exc_info.value.limit_name == "max_zip_ratio"


def test_png_absurd_dimension_detection():
    """Assert PNG claiming 100,000 x 100,000 dimensions is rejected before Pillow decode."""
    # Construct raw PNG header with 100000x100000 IHDR
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr_data = struct.pack(">IIBBBBB", 100000, 100000, 8, 2, 0, 0, 0)
    ihdr_chunk = struct.pack(">I", len(ihdr_data)) + b"IHDR" + ihdr_data + b"\x00\x00\x00\x00"
    fake_png = sig + ihdr_chunk
    
    with pytest.raises(ResourceLimitExceededError) as exc_info:
        verify_png_dimensions(fake_png)
    assert exc_info.value.limit_name == "max_image_dimension"


def test_sqlite_huge_page_count_detection():
    """Assert SQLite database claiming 2 billion pages is rejected before disk allocation."""
    hdr = bytearray(b"SQLite format 3\x00" + bytes(84))
    # page size 4096 (offset 16-17)
    struct.pack_into(">H", hdr, 16, 4096)
    # page count 2,000,000,000 (offset 28-31)
    struct.pack_into(">I", hdr, 28, 2_000_000_000)
    
    with pytest.raises(ResourceLimitExceededError) as exc_info:
        verify_sqlite_header_limits(bytes(hdr))
    assert exc_info.value.limit_name == "max_sqlite_page_count"


def test_worker_crash_and_recovery(broker):
    """
    Assert worker crash is safely contained:
    - Broker catches termination
    - Returns safe error without raising
    - Re-spawns worker
    - Next command succeeds cleanly (NFR-4.1)
    """
    broker._ensure_worker()
    assert broker._worker_proc is not None
    broker._worker_proc.kill()
    broker._worker_proc.wait()
    
    # Dispatching next command should detect crash and handle gracefully
    res = broker.dispatch("PING", {}, b"", timeout=2.0)
    assert res.get("status") in ("CRASHED", "OK")
    
    # Worker is revived and can process tasks
    assert broker.ping() is True

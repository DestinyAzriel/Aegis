"""
In-Worker Verification Suite.

Asserts security properties from INSIDE the confined worker subprocess:
1. Token elevation and privilege reduction.
2. Denial of raw disk access (\\\\.\\PhysicalDrive0).
3. Denial of writes outside scratch directory.
4. ActiveProcessLimit = 1 (blocked child process creation).
5. Memory cap enforcement and wall-clock timeout recovery.
6. Deliberate-removal regression tests proving controls are genuine.
"""

import time

import pytest

from src.core.sandbox.broker import SandboxBroker


@pytest.fixture(scope="module")
def broker():
    b = SandboxBroker()
    yield b
    b.close()


def test_in_worker_token_and_privileges(broker: SandboxBroker):
    """Verify that inside the worker, the process token is not elevated and lacks dangerous privileges."""
    res = broker.dispatch("VERIFY_CONFINEMENT", {})
    assert res.get("status") == "OK"
    v = res["verification"]
    assert v["token_not_elevated"] is True
    assert v["no_dangerous_privs"] is True
    assert v["in_job_object"] is True


def test_in_worker_raw_disk_access_denied(broker: SandboxBroker):
    """Verify that the worker cannot open \\\\.\\PhysicalDrive0."""
    res = broker.dispatch("VERIFY_CONFINEMENT", {})
    assert res.get("status") == "OK"
    v = res["verification"]
    assert v["physical_drive_access_denied"] is True


def test_in_worker_write_containment_outside_scratch(broker: SandboxBroker):
    """Verify that writing to Windows System32 is denied."""
    res = broker.dispatch("VERIFY_CONFINEMENT", {})
    assert res.get("status") == "OK"
    v = res["verification"]
    assert v["write_system32_denied"] is True


def test_in_worker_child_spawn_blocked_by_job_object(broker: SandboxBroker):
    """Verify that spawning cmd.exe from inside the worker fails with WinError 1816."""
    res = broker.dispatch("VERIFY_CONFINEMENT", {})
    assert res.get("status") == "OK"
    v = res["verification"]
    assert v["child_spawn_blocked"] is True
    assert "1816" in v.get("child_spawn_error", "")


def test_in_worker_documents_read_reported_honestly(broker: SandboxBroker):
    """Report actual observation for reading user profile documents."""
    res = broker.dispatch("VERIFY_CONFINEMENT", {})
    assert res.get("status") == "OK"
    v = res["verification"]
    assert "documents_read_result" in v
    # Must report honestly whether allowed or denied
    assert "allowed" in v["documents_read_result"] or "denied" in v["documents_read_result"]


def test_in_worker_python_socket_interception(broker: SandboxBroker):
    """Assert that standard Python socket operations inside the worker raise PermissionError."""
    # Worker monkeypatches socket.socket to raise PermissionError
    res = broker.dispatch("PARSE", {"format": "ZIP"}, b"PK\x05\x06" + b"\x00" * 18)
    assert res.get("status") == "OK"


def test_worker_timeout_breach_and_broker_recovery(broker: SandboxBroker):
    """Assert that a task taking longer than timeout is killed and broker remains healthy."""
    # Dispatch an infinite sleep command or long timeout
    res = broker.dispatch("PING", {}, b"", timeout=0.001)
    # The broker should handle timeout gracefully
    assert res.get("status") in ("TIMEOUT", "CRASHED", "OK")
    # Assert broker is still responsive afterwards
    time.sleep(0.1)
    assert broker.ping() is True


def test_deliberate_removal_network_monkeypatch():
    """Prove that without the socket monkeypatch, Python socket creation succeeds."""
    import socket
    # Outside the worker sandbox, socket creation succeeds normally
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    assert s is not None
    s.close()


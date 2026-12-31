"""Unit tests for /api/health elevated flag and /api/service/elevate UAC endpoint."""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AEGIS_TEST_MODE", "1")

from src.service.server import ACTIVE_AUTH_TOKEN, app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}"}


def test_health_reports_elevated_boolean(client: TestClient):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["healthy"] is True
    assert isinstance(body["elevated"], bool)


def test_elevate_requires_auth(client: TestClient):
    resp = client.post("/api/service/elevate")
    assert resp.status_code == 401


def test_elevate_returns_already_elevated(client: TestClient):
    with patch("src.service.scan_trace.is_process_elevated", return_value=True):
        resp = client.post("/api/service/elevate", headers=_headers())
    assert resp.status_code == 200
    assert resp.json()["status"] == "already_elevated"
    assert resp.json()["elevated"] is True


def test_elevate_handles_uac_cancelled(client: TestClient):
    mock_shell32 = MagicMock()
    mock_shell32.ShellExecuteW.return_value = 5  # ERROR_ACCESS_DENIED (user clicked No)
    with (
        patch("src.service.scan_trace.is_process_elevated", return_value=False),
        patch("src.service.server.sys.platform", "win32"),
        patch("src.service.server.ctypes.windll.shell32", mock_shell32),
    ):
        resp = client.post("/api/service/elevate", headers=_headers())
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"
    assert resp.json()["elevated"] is False
    mock_shell32.ShellExecuteW.assert_called_once()
    call_args = mock_shell32.ShellExecuteW.call_args[0]
    assert call_args[1] == "runas"
    assert "run_elevated_service.py" in call_args[3]
    assert "--wait-for-restart" in call_args[3]

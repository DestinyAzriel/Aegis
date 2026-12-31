import pytest
import os
from fastapi.testclient import TestClient
from fastapi.routing import APIRoute

# Enable test mode for test runner
os.environ["AEGIS_TEST_MODE"] = "1"

from src.service.server import app, ACTIVE_AUTH_TOKEN
from src.core.config import CONFIG

@pytest.fixture(scope="module")
def client():
    CONFIG["ignore_admin_check"] = True
    return TestClient(app, base_url="http://127.0.0.1:8002")

def test_routes_require_authentication(client):
    """
    Enumerate all API routes programmatically and verify:
    - /api/health succeeds without token.
    - All other routes return 401 without Bearer token.
    - All other routes do NOT return 401 with valid Bearer token.
    """
    assert len(ACTIVE_AUTH_TOKEN) >= 32
    
    # Excluded routes: health check, openapi, swagger docs
    open_routes = {"/api/health", "/docs", "/openapi.json"}
    
    routes_checked = 0
    for route in app.routes:
        if isinstance(route, APIRoute):
            path = route.path
            if path in open_routes or any(path.startswith(prefix) for prefix in ["/docs", "/openapi.json"]):
                continue
                
            # Test unauthenticated request
            method = list(route.methods)[0]
            # Replace path parameters with dummy values for probe
            probe_path = path.replace("{client_id}", "test_client") \
                             .replace("{job_id}", "test_job") \
                             .replace("{session_id}", "test_session") \
                             .replace("{device_id}", "test_device") \
                             .replace("{artifact_id}", "test_artifact") \
                             .replace("{case_id}", "test_case")

            # Request without token
            res_unauth = client.request(method, probe_path, headers={"Host": "127.0.0.1:8002"})
            assert res_unauth.status_code == 401, f"Route {method} {path} must return 401 when unauthenticated"
            assert "unauthorized" in res_unauth.text.lower()
            
            # Request with valid token
            res_auth = client.request(
                method,
                probe_path,
                headers={"Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}", "Host": "127.0.0.1:8002"}
            )
            assert res_auth.status_code != 401, f"Route {method} {path} should not return 401 with valid Bearer token"
            
            routes_checked += 1
            
    assert routes_checked > 10, f"Expected to check at least 10 routes, checked {routes_checked}"

def test_host_header_rejection(client):
    """Verify Host headers outside allowlist (e.g. DNS rebinding attempts) are rejected with HTTP 400."""
    res = client.get("/api/health", headers={"Host": "evil-rebinding.com"})
    assert res.status_code == 400
    assert "Invalid Host Header" in res.text

def test_origin_header_rejection(client):
    """Verify unauthorized Origin headers are rejected with HTTP 403."""
    res = client.get(
        "/api/health",
        headers={"Host": "127.0.0.1:8002", "Origin": "http://malicious-site.com"}
    )
    assert res.status_code == 403
    assert "Forbidden Origin" in res.text


def test_testserver_host_allowed_only_in_test_mode(client, monkeypatch):
    """Verify 'testserver' Host header is allowed in test mode, but rejected in production."""
    # 1. When AEGIS_TEST_MODE is set to '1', 'testserver' is permitted
    monkeypatch.setenv("AEGIS_TEST_MODE", "1")
    res_test = client.get("/api/health", headers={"Host": "testserver"})
    assert res_test.status_code == 200

    # 2. When AEGIS_TEST_MODE is not set (production simulation), 'testserver' is rejected
    monkeypatch.delenv("AEGIS_TEST_MODE", raising=False)
    res_prod = client.get("/api/health", headers={"Host": "testserver"})
    assert res_prod.status_code == 400
    assert "Invalid Host Header" in res_prod.text



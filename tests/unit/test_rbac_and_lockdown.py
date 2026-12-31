"""
Unit tests for Role-Based Access Control (RBAC), Role-Scoped Tokens, and Hardened Lockdown Flow.
"""

import os
import time
import pytest
from fastapi.testclient import TestClient

os.environ["AEGIS_TEST_MODE"] = "1"

from src.service.server import app, ACTIVE_AUTH_TOKEN
from src.security.rbac import Role, RoleTokenManager, GLOBAL_TOKEN_MGR
from src.service.lockdown import GLOBAL_LOCKDOWN
from src.core.config import CONFIG


@pytest.fixture(scope="module")
def client():
    CONFIG["ignore_admin_check"] = True
    return TestClient(app, base_url="http://127.0.0.1:8002")


def test_rbac_token_issuance_and_hierarchy(client):
    """Assert admin can issue scoped tokens for examiner and auditor."""
    headers = {"Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}", "Host": "127.0.0.1:8002"}
    
    # 1. Issue Examiner token
    resp_ex = client.post(
        "/api/auth/token",
        json={"role": "examiner", "actor": "forensic_analyst_1", "ttl_seconds": 1800},
        headers=headers,
    )
    assert resp_ex.status_code == 200
    examiner_token = resp_ex.json()["token"]
    
    # 2. Issue Auditor token
    resp_au = client.post(
        "/api/auth/token",
        json={"role": "auditor", "actor": "court_auditor_jane", "ttl_seconds": 1800},
        headers=headers,
    )
    assert resp_au.status_code == 200
    auditor_token = resp_au.json()["token"]
    
    # 3. Test Examiner token accessing /api/devices (ALLOWED)
    ex_headers = {"Authorization": f"Bearer {examiner_token}", "Host": "127.0.0.1:8002"}
    resp_ex_dev = client.get("/api/devices", headers=ex_headers)
    assert resp_ex_dev.status_code == 200, "Examiner must be allowed to list devices"
    
    # 4. Test Auditor token accessing /api/devices (FORBIDDEN 403)
    au_headers = {"Authorization": f"Bearer {auditor_token}", "Host": "127.0.0.1:8002"}
    resp_au_dev = client.get("/api/devices", headers=au_headers)
    assert resp_au_dev.status_code == 403, "Auditor must be blocked from physical devices"
    assert "Auditor role does not permit access" in resp_au_dev.json().get("message", "")


def test_token_revocation(client):
    """Assert revoked token immediately returns 401."""
    mgr = RoleTokenManager()
    tok = mgr.issue_token(Role.EXAMINER, "test_user")
    
    # Valid before revocation
    ctx = mgr.validate_token(tok)
    assert ctx.role == Role.EXAMINER
    
    # Revoke
    mgr.revoke_token(ctx.token_id)
    with pytest.raises(Exception):
        mgr.validate_token(tok)


def test_rate_limiter_lockout():
    """Assert repeated authentication failures trigger temporary lockout."""
    mgr = RoleTokenManager()
    client_ip = "192.168.1.100"
    
    # 4 failures should not lock
    for _ in range(4):
        try:
            mgr.validate_token("bad_token_data", client_ip=client_ip)
        except Exception:
            pass
    assert mgr.rate_limiter.is_locked(client_ip) is False
    
    # 5th failure triggers lockout
    try:
        mgr.validate_token("bad_token_data", client_ip=client_ip)
    except Exception:
        pass
    assert mgr.rate_limiter.is_locked(client_ip) is True


def test_hardened_lockdown_flow(client):
    """
    Assert production lockdown protocol:
    1. ENGAGE freezes system
    2. Attempt release with bad nonce/pin fails 403
    3. Generate fresh single-use nonce
    4. Release with correct PIN succeeds 200
    5. Replaying used nonce fails
    """
    headers = {"Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}", "Host": "127.0.0.1:8002"}
    
    # 1. Engage lockdown
    res_lock = client.post(
        "/system/lockdown",
        json={"action": "ENGAGE", "reason": "Suspected intrusion during scan"},
        headers=headers,
    )
    assert res_lock.status_code == 200
    assert res_lock.json()["status"] == "LOCKED"
    assert GLOBAL_LOCKDOWN.is_locked is True
    
    # 2. Release with wrong PIN fails 403
    res_bad_pin = client.post(
        "/api/lockdown/release",
        json={"action": "RELEASE", "nonce": "fake_nonce", "admin_pin": "000000"},
        headers=headers,
    )
    assert res_bad_pin.status_code == 403
    assert GLOBAL_LOCKDOWN.is_locked is True
    
    # 3. Request fresh nonce
    res_nonce = client.post("/api/lockdown/nonce", headers=headers)
    assert res_nonce.status_code == 200
    valid_nonce = res_nonce.json()["nonce"]
    assert len(valid_nonce) >= 16
    
    # 4. Release with correct PIN & fresh nonce succeeds
    res_release = client.post(
        "/api/lockdown/release",
        json={"action": "RELEASE", "nonce": valid_nonce, "admin_pin": "849201", "reason": "Investigator validated integrity"},
        headers=headers,
    )
    assert res_release.status_code == 200
    assert res_release.json()["status"] == "RELEASED"
    assert GLOBAL_LOCKDOWN.is_locked is False
    
    # 5. Replaying the consumed nonce fails
    res_replay = client.post(
        "/api/lockdown/release",
        json={"action": "RELEASE", "nonce": valid_nonce, "admin_pin": "849201"},
        headers=headers,
    )
    assert res_replay.status_code == 403


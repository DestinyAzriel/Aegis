import os
import json
import pytest
from src.core.config import load_config, save_config, DEFAULTS

def test_forensic_hardening_defaults():
    """Verify that new forensic hardening defaults are correctly configured."""
    config = load_config()
    
    # Assert existing core defaults are present
    assert config["backend_port"] == 8002
    assert config["max_artifact_size_mb"] == 500
    
    # Assert newly added forensic hardening defaults are present
    assert config["enforce_write_block"] is True
    assert config["default_hash_algorithm"] == "SHA-256"
    assert config["auto_verify_on_ingestion"] is True
    assert config["session_timeout_minutes"] == 30
    assert config["wiping_standard"] == "DoD_3Pass"
    assert config["air_gapped_mode"] is False
    assert config["ml_confidence_threshold"] == 0.85
    assert config["compliance_standard"] == "ISO_27037"

def test_config_save_and_reload(tmp_path, monkeypatch):
    """Verify that saving configuration updates preserves new forensic parameters."""
    test_config_file = tmp_path / "test_aegis_config.json"
    
    # Override CONFIG_PATH to point to our temp file
    monkeypatch.setattr("src.core.config.CONFIG_PATH", str(test_config_file))
    
    # Save updates with modified forensic parameters
    updates = {
        "investigator_name": "Chief Investigator Miller",
        "enforce_write_block": False,
        "default_hash_algorithm": "SHA-512",
        "session_timeout_minutes": 15,
        "wiping_standard": "Gutmann_35Pass",
        "air_gapped_mode": True,
        "ml_confidence_threshold": 0.90,
        "compliance_standard": "NIST_800_88"
    }
    
    # Perform save
    saved = save_config(updates)
    
    # Assert saved dict matches updates
    assert saved["investigator_name"] == "Chief Investigator Miller"
    assert saved["enforce_write_block"] is False
    assert saved["default_hash_algorithm"] == "SHA-512"
    assert saved["session_timeout_minutes"] == 15
    assert saved["wiping_standard"] == "Gutmann_35Pass"
    assert saved["air_gapped_mode"] is True
    assert saved["ml_confidence_threshold"] == 0.90
    assert saved["compliance_standard"] == "NIST_800_88"
    
    # Verify file is written
    assert test_config_file.exists()
    
    # Reload config and assert persistence
    reloaded = load_config()
    assert reloaded["investigator_name"] == "Chief Investigator Miller"
    assert reloaded["enforce_write_block"] is False
    assert reloaded["default_hash_algorithm"] == "SHA-512"
    assert reloaded["session_timeout_minutes"] == 15
    assert reloaded["wiping_standard"] == "Gutmann_35Pass"
    assert reloaded["air_gapped_mode"] is True
    assert reloaded["ml_confidence_threshold"] == 0.90
    assert reloaded["compliance_standard"] == "NIST_800_88"

def test_settings_api_endpoints(monkeypatch, tmp_path):
    """Test the GET and POST /api/settings REST endpoints directly via TestClient."""
    from src.core.config import CONFIG
    CONFIG["ignore_admin_check"] = True
    
    from fastapi.testclient import TestClient
    from src.service.server import app, ACTIVE_AUTH_TOKEN
    
    test_config_file = tmp_path / "test_aegis_config_api.json"
    monkeypatch.setattr("src.core.config.CONFIG_PATH", str(test_config_file))
    
    client = TestClient(app, headers={"Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}"})
    
    # 1. Test GET /api/settings (nominal load)
    r_get = client.get("/api/settings")
    assert r_get.status_code == 200
    data_get = r_get.json()
    assert data_get["backend_port"] == 8002
    assert data_get["enforce_write_block"] is True
    
    # 2. Test POST /api/settings (update config parameters with PIN)
    payload = {
        "investigator_name": "Agent Carter",
        "enforce_write_block": False,
        "default_hash_algorithm": "BLAKE3",
        "compliance_standard": "CUSTOM",
        "current_pin": "0000"
    }
    r_post = client.post("/api/settings", json=payload)
    assert r_post.status_code == 200
    data_post = r_post.json()
    assert data_post["investigator_name"] == "Agent Carter"
    assert data_post["enforce_write_block"] is False
    assert data_post["default_hash_algorithm"] == "BLAKE3"
    assert data_post["compliance_standard"] == "CUSTOM"
    
    # 3. Test GET again to ensure the persistence layer has committed the updates
    r_get2 = client.get("/api/settings")
    assert r_get2.status_code == 200
    data_get2 = r_get2.json()
    assert data_get2["investigator_name"] == "Agent Carter"
    assert data_get2["enforce_write_block"] is False
    assert data_get2["default_hash_algorithm"] == "BLAKE3"
    assert data_get2["compliance_standard"] == "CUSTOM"


def test_settings_security_and_validation(monkeypatch, tmp_path):
    """Test safety-critical PIN verification, invalid input validation, and settings verification endpoint."""
    from src.core.config import CONFIG
    CONFIG["ignore_admin_check"] = True
    
    from fastapi.testclient import TestClient
    from src.service.server import app, ACTIVE_AUTH_TOKEN
    import json
    
    test_config_file = tmp_path / "test_aegis_config_security.json"
    monkeypatch.setattr("src.core.config.CONFIG_PATH", str(test_config_file))
    
    client = TestClient(app, headers={"Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}"})
    
    # 1. Test changing safety-critical settings without PIN fails (403)
    payload_no_pin = {
        "enforce_write_block": False
    }
    r = client.post("/api/settings", json=payload_no_pin)
    assert r.status_code == 403
    
    # 2. Test changing safety-critical settings with wrong PIN fails (403)
    payload_wrong_pin = {
        "enforce_write_block": False,
        "current_pin": "wrong_pin"
    }
    r = client.post("/api/settings", json=payload_wrong_pin)
    assert r.status_code == 403
    
    # 3. Test changing safety-critical settings with correct PIN succeeds (200)
    payload_correct_pin = {
        "enforce_write_block": False,
        "current_pin": "0000"
    }
    r = client.post("/api/settings", json=payload_correct_pin)
    assert r.status_code == 200
    assert r.json()["enforce_write_block"] is False
    
    # 4. Test validation of invalid hash algorithm (400)
    payload_bad_hash = {
        "default_hash_algorithm": "MD5"
    }
    r = client.post("/api/settings", json=payload_bad_hash)
    assert r.status_code == 400
    
    # 5. Test validation of invalid wiping standard (400)
    payload_bad_wipe = {
        "wiping_standard": "Gutmann_99Pass"
    }
    r = client.post("/api/settings", json=payload_bad_wipe)
    assert r.status_code == 400

    # 6. Test validation of session timeout out of bounds (400)
    payload_bad_timeout = {
        "session_timeout_minutes": 2
    }
    r = client.post("/api/settings", json=payload_bad_timeout)
    assert r.status_code == 400
    
    # 7. Test verification endpoint on a nominal signed config
    client.post("/api/settings", json={"enforce_write_block": True, "current_pin": "0000"})
    r_verify = client.get("/api/settings/verify")
    assert r_verify.status_code == 200
    assert r_verify.json()["status"] == "NOMINAL"
    assert r_verify.json()["integrity_verified"] is True

    # 8. Test configuration signature tampering detection
    with open(test_config_file, 'r') as f:
        config_data = json.load(f)
    config_data["enforce_write_block"] = False  # offline manual modification
    with open(test_config_file, 'w') as f:
        json.dump(config_data, f, indent=2)
        
    # Calling settings verify endpoint should detect TAMPERED
    r_verify_tampered = client.get("/api/settings/verify")
    assert r_verify_tampered.status_code == 200
    assert r_verify_tampered.json()["status"] == "TAMPERED"
    assert r_verify_tampered.json()["integrity_verified"] is False



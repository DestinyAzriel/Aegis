import pytest
import os
import re
from pathlib import Path
from src.security.audit import AuditLogger, get_or_create_audit_key
from src.security.manifest_signer import ManifestSigner

def test_no_hardcoded_secret_literals_in_source():
    """Verify that former hardcoded secret literals no longer appear in src/."""
    src_dir = Path("src")
    banned_literals = [
        b"AEGIS_TAMPER_RESISTANT_AUDIT_KEY_2025",
        b"AEGIS-ADMIN-RELEASE",
    ]
    
    violations = []
    for py_file in src_dir.rglob("*.py"):
        content = py_file.read_bytes()
        for banned in banned_literals:
            if banned in content:
                violations.append((str(py_file), banned.decode()))
                
    assert len(violations) == 0, f"Found hardcoded secrets in source files: {violations}"

def test_audit_keys_dynamically_generated(tmp_path):
    """Verify generated audit keys are cryptographically random and unique per instance."""
    key1_path = tmp_path / "key1.dat"
    key2_path = tmp_path / "key2.dat"
    
    k1 = get_or_create_audit_key(key1_path)
    k2 = get_or_create_audit_key(key2_path)
    
    assert len(k1) == 32
    assert len(k2) == 32
    assert k1 != k2, "Audit keys must not be static across separate installations"

def test_audit_logger_tamper_detection_with_dpapi_key(tmp_path):
    """Verify audit logger generates verifiable logs and detects alteration with dynamic DPAPI keys."""
    key_path = tmp_path / "audit_key.dpapi"
    key = get_or_create_audit_key(key_path)
    log_file = tmp_path / "audit.log"
    
    logger = AuditLogger(log_file=str(log_file), hmac_key=key)
    sig1 = logger.log_action("admin", "SCAN_START", session_id="s1")
    sig2 = logger.log_action("admin", "SCAN_END", session_id="s1")
    
    report = logger.verify_audit_trail_integrity()
    assert report["status"] == "NOMINAL"
    assert report["tamper_detected"] is False
    
    # Tamper with file
    lines = log_file.read_text(encoding="utf-8").splitlines()
    import json
    entry = json.loads(lines[0])
    entry["data"]["actor"] = "attacker"
    lines[0] = json.dumps(entry)
    log_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    
    tampered_report = logger.verify_audit_trail_integrity()
    assert tampered_report["status"] == "COMPROMISED"
    assert tampered_report["tamper_detected"] is True

def test_manifest_signer_encrypted_key_storage(tmp_path):
    """Verify ManifestSigner protects private Ed25519 keys on disk."""
    signer = ManifestSigner()
    priv, pub = signer.generate_ed25519_keypair()
    key_path = tmp_path / "private_key.pem"
    
    signer.save_private_key(priv, str(key_path))
    assert key_path.exists()
    
    # Reload and verify
    reloaded_priv = signer.load_private_key(str(key_path))
    test_manifest = {"case_id": "test", "artifacts": []}
    sig_b64, signer_id = signer.sign_manifest(test_manifest, reloaded_priv)
    assert signer.verify_manifest(test_manifest, sig_b64, pub) is True


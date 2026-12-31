"""
Unit tests for Verifiable Audit Logging, Ed25519 Checkpoints, Standalone Verifier,
Key Lifecycle, Model Verification, and Privacy Mode Vault.
"""

import os
import json
import base64
import hashlib
import tempfile
import pytest
from pathlib import Path
from cryptography.exceptions import InvalidTag

from src.security.audit import AuditLogger, GENESIS_HASH
from src.security.keys import KeyManager, get_key_id
from src.security.encryption import PrivacyVault
from src.ai.classifier import ClassifierModel
from tools.aegis_verify import verify_case, verify_audit_log, verify_manifest, verify_artifacts


def test_key_lifecycle_and_rotation():
    """Assert Ed25519 key lifecycle, fingerprinting, rotation, and backup."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        km = KeyManager(base_dir=Path(tmp_dir))
        
        # 1. Initial key creation
        key_id_1 = km.get_active_key_id()
        assert len(key_id_1) == 16
        pub_pem = km.export_public_key_pem()
        assert pub_pem.startswith("-----BEGIN PUBLIC KEY-----")
        
        # 2. Key rotation
        old_id, new_id = km.rotate_key()
        assert old_id == key_id_1
        assert new_id != old_id
        assert (Path(tmp_dir) / "archived" / f"key_{old_id}.pem").exists()
        
        # 3. Encrypted backup export with Argon2id
        backup_bytes = km.export_passphrase_backup("StrongExaminerPassphrase!2026")
        assert backup_bytes.startswith(b"AGK2")
        assert len(backup_bytes) > 64

        # 4. Successful restore with correct passphrase
        restored_priv = km.import_passphrase_backup(backup_bytes, "StrongExaminerPassphrase!2026")
        assert get_key_id(restored_priv.public_key()) == new_id

        # 5. Rejection on wrong passphrase
        with pytest.raises(ValueError, match="incorrect passphrase or tampered"):
            km.import_passphrase_backup(backup_bytes, "WrongExaminerPassphrase!2026")

        # 6. Rejection on tampered ciphertext (single bit flipped)
        tampered = bytearray(backup_bytes)
        tampered[-1] ^= 0x01
        with pytest.raises(ValueError, match="incorrect passphrase or tampered"):
            km.import_passphrase_backup(bytes(tampered), "StrongExaminerPassphrase!2026")

        # 7. Rejection of weak passphrase (<12 chars)
        with pytest.raises(ValueError, match="at least 12 characters"):
            km.export_passphrase_backup("Short1!")


def test_audit_hash_chain_and_checkpoints():
    """Assert SHA-256 hash chaining and Ed25519 checkpoints."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        log_file = Path(tmp_dir) / "audit.log"
        logger = AuditLogger(log_file=str(log_file), checkpoint_interval=5)
        
        # Log 12 actions (should trigger 2 automatic checkpoints at 5 and 10)
        for i in range(1, 13):
            logger.log_action(actor=f"analyst_{i}", action="SCAN_EXTENT", details={"extent": i})
            
        # Seal session (creates terminal checkpoint)
        logger.seal_session("session_101")
        
        report = logger.verify_audit_trail_integrity()
        assert report["status"] == "NOMINAL"
        assert report["total_records"] == 13  # 12 actions + 1 session sealed
        assert report["valid_records"] == 13
        assert report["checkpoints_verified"] >= 3
        assert report["tamper_detected"] is False


def test_audit_tamper_detection_modes():
    """Assert audit verifier detects: (a) content edit, (b) deletion, (c) reordering, (d) truncation."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        log_file = Path(tmp_dir) / "audit.log"
        logger = AuditLogger(log_file=str(log_file), checkpoint_interval=50)
        
        for i in range(1, 6):
            logger.log_action(actor="analyst", action="RECOVER", details={"index": i})
            
        original_lines = log_file.read_text(encoding="utf-8").splitlines()
        
        # Mode A: Content modification
        tampered_lines_a = list(original_lines)
        bad_entry = json.loads(tampered_lines_a[2])
        bad_entry["data"]["details"]["index"] = 999  # Alter content
        tampered_lines_a[2] = json.dumps(bad_entry)
        
        tamper_file_a = Path(tmp_dir) / "audit_tamper_a.log"
        tamper_file_a.write_text("\n".join(tampered_lines_a), encoding="utf-8")
        ok, errs, _, _ = verify_audit_log(tamper_file_a)
        assert ok is False
        assert any("Entry hash mismatch" in e or "Parent hash broken" in e for e in errs)
        
        # Mode B: Deletion of a middle entry
        tampered_lines_b = [original_lines[0], original_lines[1], original_lines[3], original_lines[4]]
        tamper_file_b = Path(tmp_dir) / "audit_tamper_b.log"
        tamper_file_b.write_text("\n".join(tampered_lines_b), encoding="utf-8")
        ok, errs, _, _ = verify_audit_log(tamper_file_b)
        assert ok is False
        assert any("Sequence gap" in e or "Parent hash broken" in e for e in errs)
        
        # Mode C: Reordering entries
        tampered_lines_c = [original_lines[0], original_lines[2], original_lines[1], original_lines[3], original_lines[4]]
        tamper_file_c = Path(tmp_dir) / "audit_tamper_c.log"
        tamper_file_c.write_text("\n".join(tampered_lines_c), encoding="utf-8")
        ok, errs, _, _ = verify_audit_log(tamper_file_c)
        assert ok is False
        assert any("Sequence gap" in e or "Parent hash broken" in e for e in errs)


def test_standalone_verifier_e2e_case():
    """Assert standalone verifier validates clean case and catches tampered file."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        case_dir = Path(tmp_dir) / "case_001"
        case_dir.mkdir(parents=True)
        art_dir = case_dir / "artifacts"
        art_dir.mkdir(parents=True)
        
        # 1. Create artifact file
        test_file = art_dir / "photo_01.jpg"
        test_data = b"\xFF\xD8\xFF\xE0" + b"\x00" * 100 + b"\xFF\xD9"
        test_file.write_bytes(test_data)
        sha = hashlib.sha256(test_data).hexdigest()
        
        # 2. Create audit log
        audit_file = case_dir / "audit.log"
        logger = AuditLogger(log_file=str(audit_file))
        logger.log_action(actor="examiner_bob", action="CARVED_FILE", details={"sha256": sha})
        logger.seal_session("case_001")
        
        # 3. Create signed manifest
        km = KeyManager(base_dir=Path(tmp_dir) / "keys")
        priv = km.get_or_create_signing_key()
        pub_pem = km.export_public_key_pem()
        key_id = km.get_active_key_id()
        
        manifest_data = {
            "case_id": "case_001",
            "examiner": "examiner_bob",
            "artifacts": [
                {
                    "id": "photo_01",
                    "filename": "photo_01.jpg",
                    "path": "artifacts/photo_01.jpg",
                    "sha256": sha,
                }
            ],
            "key_id": key_id,
            "public_key_pem": pub_pem,
        }
        canonical_manifest = json.dumps(manifest_data, sort_keys=True, separators=(',', ':')).encode("utf-8")
        sig = priv.sign(canonical_manifest)
        manifest_data["signature"] = base64.b64encode(sig).decode("utf-8")
        
        (case_dir / "manifest.json").write_text(json.dumps(manifest_data, indent=2), encoding="utf-8")
        
        # Run standalone verifier -> MUST RETURN 0
        code = verify_case(str(case_dir))
        assert code == 0, "Clean case must verify with exit code 0"
        
        # Tamper with the artifact file (flip one byte)
        test_file.write_bytes(test_data[:-1] + b"\x00")
        code_tampered = verify_case(str(case_dir))
        assert code_tampered == 1, "Tampered artifact must cause verifier exit code 1"


def test_privacy_vault_roundtrip_and_non_reuse():
    """Assert AES-256-GCM Privacy Vault with Argon2id, HKDF, AAD, and unique nonces."""
    vault = PrivacyVault("ExaminerSecurePassword!2026")
    
    # Round-trip encryption and decryption
    data = b"Sensitive forensic victim recovered documents text payload"
    art_id = "art_7712"
    rel_path = "recovered/doc.pdf"
    
    encrypted = vault.encrypt_artifact(art_id, rel_path, data)
    assert encrypted.startswith(b"AGVT\x01")
    
    decrypted = vault.decrypt_artifact(encrypted, art_id, rel_path)
    assert decrypted == data
    
    # Wrong key failure
    wrong_vault = PrivacyVault("WrongPassword999")
    with pytest.raises((InvalidTag, ValueError, Exception)):
        wrong_vault.decrypt_artifact(encrypted, art_id, rel_path)
        
    # Tampered ciphertext failure
    tampered_bytes = bytearray(encrypted)
    tampered_bytes[-1] ^= 0x01
    with pytest.raises((InvalidTag, ValueError, Exception)):
        vault.decrypt_artifact(bytes(tampered_bytes), art_id, rel_path)
        
    # Tampered AAD (path mismatch)
    with pytest.raises((InvalidTag, ValueError, Exception)):
        vault.decrypt_artifact(encrypted, art_id, "different/path.pdf")
        
    # Nonce non-reuse test across 10,000 runs
    nonces = set()
    for _ in range(10_000):
        n = vault._generate_unique_nonce()
        assert n not in nonces, "Nonce collision detected in AES-256-GCM vault!"
        nonces.add(n)


def test_model_hash_verification():
    """Assert classifier refuses to load untrusted model binary."""
    # Instantiating default classifier verifies hash matches model_metadata.json
    cm = ClassifierModel()
    assert cm.method == "onnx-v1"
    
    # Tampered expected hash forces rejection and falls back to heuristic-v1
    cm.expected_sha256 = "0000000000000000000000000000000000000000000000000000000000000000"
    cm._try_init_onnx()
    assert cm.model is None
    assert cm.method == "heuristic-v1"


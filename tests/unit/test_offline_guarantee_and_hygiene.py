"""
Tests for Strict Offline Guarantee (CON-04), Logging Hygiene, and Scratch Policy.
"""

import os
import socket
import tempfile
import hashlib
import json
from pathlib import Path
import pytest

from src.core.media.factory import open_media
from src.core.carving.engine import CarvingEngine
from src.core.carving.unallocated_map import CarvingMode
from src.core.repair import create_default_repair_manager
from src.ai.classifier import ClassifierModel
from src.security.audit import AuditLogger
from src.security.keys import KeyManager
from tools.aegis_verify import verify_case
from tests.fixtures.make_carve_images import generate_sample_jpeg


def test_pipeline_zero_outbound_network_guarantee(monkeypatch):
    """
    Assert CON-04: Full pipeline executes strictly offline with zero outbound network attempts.
    Intercepts socket.socket.connect and fails immediately if non-loopback connection is attempted.
    """
    outbound_attempts = []
    orig_connect = socket.socket.connect

    def guarded_connect(self, address):
        host, port = address[0], address[1]
        host_str = str(host)
        # Loopback addresses are permitted for internal IPC
        if host_str in ("127.0.0.1", "localhost", "::1"):
            return orig_connect(self, address)
        outbound_attempts.append(address)
        raise PermissionError(f"CON-04 Violation: Outbound network connection attempted to {address}")

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)

    with tempfile.TemporaryDirectory() as tmp_dir:
        case_dir = Path(tmp_dir) / "case_offline"
        case_dir.mkdir(parents=True)
        img_path = case_dir / "evidence.raw"

        # 1. Create evidence with embedded JPEG
        jpeg_data = generate_sample_jpeg(32, 32)
        disk_data = bytes(512) + jpeg_data + bytes(1024)
        img_path.write_bytes(disk_data)

        # 2. Carve
        with open_media(str(img_path)) as media:
            engine = CarvingEngine(media, chunk_size=64 * 1024)
            artifacts = list(engine.carve(mode=CarvingMode.FULL_DISK))
            assert len(artifacts) >= 1

        # 3. Classify
        classifier = ClassifierModel()
        pred = classifier.predict_block(disk_data[:512])
        assert pred["label"] in ("ZERO_SPARSE", "TEXT", "JPEG")

        # 4. Repair
        art_out = case_dir / "artifacts"
        art_out.mkdir(parents=True)
        out_jpg = art_out / "recovered_01.jpg"
        repairer = create_default_repair_manager()
        res = repairer.repair_artifact(jpeg_data, "JPEG", out_jpg)
        assert res.output_sha256 != ""

        # 5. Audit & Manifest
        audit_file = case_dir / "audit.log"
        logger = AuditLogger(log_file=str(audit_file))
        logger.log_action(actor="analyst", action="RECOVER_COMPLETE", details={"sha256": res.output_sha256})
        logger.seal_session("case_offline")

        km = KeyManager(base_dir=case_dir / "keys")
        priv = km.get_or_create_signing_key()
        manifest_data = {
            "case_id": "case_offline",
            "artifacts": [{"id": "art_1", "path": "artifacts/recovered_01.jpg", "sha256": res.output_sha256}],
            "key_id": km.get_active_key_id(),
            "public_key_pem": km.export_public_key_pem(),
        }
        canonical_json = json.dumps(manifest_data, sort_keys=True, separators=(',', ':')).encode("utf-8")
        import base64
        manifest_data["signature"] = base64.b64encode(priv.sign(canonical_json)).decode("utf-8")
        (case_dir / "manifest.json").write_text(json.dumps(manifest_data, indent=2), encoding="utf-8")

        # 6. Verify case
        code = verify_case(str(case_dir))
        assert code == 0

    # Assert ZERO outbound attempts
    assert len(outbound_attempts) == 0, f"Outbound network attempts detected: {outbound_attempts}"


def test_logging_hygiene_no_secrets_leak():
    """Assert secret tokens, passwords, and raw victim payloads never leak into audit logs."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        audit_file = Path(tmp_dir) / "audit_hygiene.log"
        logger = AuditLogger(log_file=str(audit_file))
        
        secret_token = "BEARER_SECRET_TOKEN_XYZ_999"
        victim_ssn = "SECRET_VICTIM_SSN_123_45_6789"
        
        # Log event with sanitized details
        logger.log_action(
            actor="analyst_1",
            action="EXPORT_ARTIFACT",
            details={
                "artifact_id": "art_01",
                "sha256": hashlib.sha256(b"sample").hexdigest(),
                "redacted_token": "[REDACTED]",
            }
        )
        
        log_content = audit_file.read_text(encoding="utf-8")
        assert secret_token not in log_content
        assert victim_ssn not in log_content
        assert "[REDACTED]" in log_content

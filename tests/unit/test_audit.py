import os
import json
import pytest
import shutil
from pathlib import Path
from src.security.audit import AuditLogger, GENESIS_HASH

@pytest.fixture
def temp_audit_log(tmp_path):
    """Fixture to provide a clean temporary audit log file."""
    log_file = tmp_path / "test_audit.log"
    return str(log_file)

def test_audit_log_creation_and_chaining(temp_audit_log):
    """Verify that entries are logged, signatures are valid, and chaining is correct."""
    logger = AuditLogger(log_file=temp_audit_log)
    
    # Log first action (Genesis link)
    sig1 = logger.log_action(actor="investigator_alpha", action="CASE_INITIALIZE", session_id="s-001", details={"case_name": "Test Case"})
    assert sig1 is not None
    assert len(sig1) == 64  # SHA-256 hex length
    
    # Log second action (Chained link)
    sig2 = logger.log_action(actor="system", action="DEVICE_SCAN", session_id="s-001", details={"drives_found": 3})
    assert sig2 is not None
    assert sig2 != sig1
    
    # Log third action
    sig3 = logger.log_action(actor="investigator_alpha", action="SCAN_START", session_id="s-001")
    
    # Retrieve audit trail and check verified state
    trail = logger.get_audit_trail()
    assert len(trail) == 3
    
    # Check that all signatures verified successfully
    for entry in trail:
        assert entry["verified"] is True
        
    # Check blockchain chaining: data[parent_hash] of element N should match signature of element N-1
    assert trail[0]["data"]["parent_hash"] == GENESIS_HASH
    assert trail[1]["data"]["parent_hash"] == sig1
    assert trail[2]["data"]["parent_hash"] == sig2
    
    # Check hardware forensic context is present
    for entry in trail:
        context = entry["data"]["context"]
        assert "hostname" in context
        assert "username" in context
        assert "mac_address" in context
        assert "pid" in context

def test_audit_trail_integrity_nominal(temp_audit_log):
    """Verify that a nominal untampered audit trail produces a NOMINAL integrity status."""
    logger = AuditLogger(log_file=temp_audit_log)
    
    logger.log_action(actor="admin", action="APP_LAUNCH")
    logger.log_action(actor="admin", action="CONFIG_CHANGE", details={"port": 8002})
    logger.log_action(actor="system", action="SCAN_COMPLETE")
    
    report = logger.verify_audit_trail_integrity()
    assert report["status"] == "NOMINAL"
    assert report["tamper_detected"] is False
    assert report["chain_broken"] is False
    assert report["total_records"] == 3
    assert report["valid_records"] == 3
    assert len(report["discrepancies"]) == 0

def test_audit_trail_integrity_compromised_signature(temp_audit_log):
    """Verify that altering a log record's details is immediately caught by the signature verification."""
    logger = AuditLogger(log_file=temp_audit_log)
    
    logger.log_action(actor="admin", action="APP_LAUNCH")
    logger.log_action(actor="admin", action="SCAN_START", session_id="s-002")
    logger.log_action(actor="system", action="SCAN_COMPLETE")
    
    # Tamper with file directly (modify details of record 2 in the middle)
    log_path = Path(temp_audit_log)
    with open(log_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
        
    # Parse line 2, modify it, and write back
    entry = json.loads(lines[1])
    entry["data"]["details"]["unauthorized_modification"] = "hacked"
    lines[1] = json.dumps(entry) + "\n"
    
    with open(log_path, 'w', encoding='utf-8') as f:
        f.writelines(lines)
        
    # Verify integrity
    report = logger.verify_audit_trail_integrity()
    assert report["status"] == "COMPROMISED"
    assert report["tamper_detected"] is True
    # At least one discrepancy should be recorded
    assert len(report["discrepancies"]) > 0
    assert any(d["error"] == "CRITICAL_SIG_MISMATCH" for d in report["discrepancies"])

def test_audit_trail_integrity_compromised_chain(temp_audit_log):
    """Verify that deleting a log entry breaks the blockchain parent_hash chain linkage."""
    logger = AuditLogger(log_file=temp_audit_log)
    
    logger.log_action(actor="admin", action="EVENT_1")
    logger.log_action(actor="admin", action="EVENT_2")
    logger.log_action(actor="admin", action="EVENT_3")
    
    # Tamper with file directly (delete record 2 entirely from the middle)
    log_path = Path(temp_audit_log)
    with open(log_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
        
    # Delete second line
    lines.pop(1)
    
    with open(log_path, 'w', encoding='utf-8') as f:
        f.writelines(lines)
        
    # Verify integrity
    report = logger.verify_audit_trail_integrity()
    assert report["status"] == "COMPROMISED"
    assert report["chain_broken"] is True
    # Check that CHAIN_LINK_BROKEN error is reported
    assert any(d["error"] == "CHAIN_LINK_BROKEN" for d in report["discrepancies"])

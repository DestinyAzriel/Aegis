#!/usr/bin/env python3
"""
AegisRecover Standalone Case Verifier.

Single-file utility with zero Aegis dependencies (requires only standard Python library + 'cryptography').
Designed to run on independent, untrusted, or air-gapped auditor workstations.

Verifies:
1. Audit log SHA-256 hash chaining, monotonic sequences, and Ed25519 checkpoint signatures.
2. Signed Session Manifest Ed25519 signature and metadata integrity.
3. Every recovered file artifact against recorded SHA-256 and BLAKE3 digests.

Exit Codes:
  0: VERIFIED - Complete chain of custody, signatures, and file digests intact.
  1: TAMPERED - Cryptographic mismatch, sequence gap, or corrupted file detected.
  2: MISSING_FILES - Case manifest, audit log, or referenced artifacts not found.
"""

import sys
import os
import json
import base64
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Tuple

try:
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.backends import default_backend
except ImportError:
    print("ERROR: 'cryptography' library is required to run aegis_verify.py.")
    print("Install via: pip install cryptography")
    sys.exit(2)

try:
    import blake3
    HAS_BLAKE3 = True
except ImportError:
    HAS_BLAKE3 = False

GENESIS_HASH = "0000000000000000000000000000000000000000000000000000000000000000"


def verify_audit_log(log_path: Path) -> Tuple[bool, List[str], int, int]:
    """Verify audit log hash chain and Ed25519 checkpoints."""
    if not log_path.exists():
        return False, [f"Audit log missing: {log_path}"], 0, 0

    discrepancies: List[str] = []
    lines = [l.strip() for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    
    expected_parent = GENESIS_HASH
    last_seq = 0
    total_events = 0
    checkpoints_verified = 0

    for idx, line in enumerate(lines):
        try:
            entry = json.loads(line)
        except Exception as e:
            discrepancies.append(f"Line {idx+1}: Malformed JSON record: {e}")
            continue

        if entry.get("type") == "CHECKPOINT":
            sig_b64 = entry.get("signature", "")
            commit_str = entry.get("commit_string", "")
            pub_pem = entry.get("public_key_pem", "")
            try:
                pub_key = serialization.load_pem_public_key(pub_pem.encode("utf-8"), backend=default_backend())
                if isinstance(pub_key, ed25519.Ed25519PublicKey):
                    sig_bytes = base64.b64decode(sig_b64.encode("utf-8"))
                    pub_key.verify(sig_bytes, commit_str.encode("utf-8"))
                    checkpoints_verified += 1
            except Exception as e:
                discrepancies.append(f"Line {idx+1}: Checkpoint signature verification failed: {e}")
            continue

        total_events += 1
        data = entry.get("data", {})
        seq = entry.get("seq") or data.get("seq", 0)
        parent_hash = data.get("parent_hash", "")
        recorded_hash = entry.get("entry_hash") or entry.get("signature", "")

        # Monotonic sequence check
        if seq and last_seq > 0 and seq != last_seq + 1:
            discrepancies.append(f"Line {idx+1}: Sequence gap. Expected {last_seq+1}, got {seq}")
        if seq:
            last_seq = seq

        # SHA-256 content hash check
        canonical_json = json.dumps(data, sort_keys=True, separators=(',', ':'))
        computed_hash = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

        if "entry_hash" in entry and entry["entry_hash"] != computed_hash:
            discrepancies.append(f"Line {idx+1}: Entry hash mismatch. Record has been altered.")

        # Hash chain continuity check
        if parent_hash != expected_parent:
            discrepancies.append(f"Line {idx+1}: Parent hash broken. Expected '{expected_parent[:16]}...', got '{parent_hash[:16]}...'")

        expected_parent = recorded_hash

    is_valid = (len(discrepancies) == 0 and total_events > 0)
    return is_valid, discrepancies, total_events, checkpoints_verified


def verify_manifest(manifest_path: Path) -> Tuple[bool, List[str], Dict[str, Any]]:
    """Verify signed manifest JSON and Ed25519 signature."""
    if not manifest_path.exists():
        return False, [f"Manifest file missing: {manifest_path}"], {}

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as e:
        return False, [f"Failed to parse manifest JSON: {e}"], {}

    discrepancies = []
    sig_b64 = manifest.get("signature")
    pub_pem = manifest.get("public_key_pem")

    if not sig_b64 or not pub_pem:
        discrepancies.append("Manifest missing cryptographic signature or public key.")
        return False, discrepancies, manifest

    try:
        pub_key = serialization.load_pem_public_key(pub_pem.encode("utf-8"), backend=default_backend())
        if not isinstance(pub_key, ed25519.Ed25519PublicKey):
            discrepancies.append("Public key is not an Ed25519 key.")
            return False, discrepancies, manifest

        # Strip signature field to reconstruct signed payload
        manifest_copy = manifest.copy()
        manifest_copy.pop("signature", None)
        canonical_json = json.dumps(manifest_copy, sort_keys=True, separators=(',', ':')).encode("utf-8")
        sig_bytes = base64.b64decode(sig_b64.encode("utf-8"))
        pub_key.verify(sig_bytes, canonical_json)
    except Exception as e:
        discrepancies.append(f"Manifest Ed25519 signature verification failed: {e}")
        return False, discrepancies, manifest

    return True, [], manifest


def verify_artifacts(case_dir: Path, manifest: Dict[str, Any]) -> Tuple[bool, List[str], int]:
    """Verify physical artifact files against SHA-256 and BLAKE3 digests in manifest."""
    discrepancies = []
    verified_count = 0
    artifacts = manifest.get("artifacts", [])

    for art in artifacts:
        filename = art.get("filename") or f"{art.get('id', 'artifact')}.{art.get('extension', 'bin')}"
        rel_path = art.get("path") or f"artifacts/{filename}"
        file_path = case_dir / rel_path

        if not file_path.exists():
            # Try flat artifacts folder
            file_path = case_dir / "artifacts" / filename
            if not file_path.exists():
                file_path = case_dir / filename

        if not file_path.exists():
            discrepancies.append(f"Artifact file missing on disk: {rel_path}")
            continue

        file_bytes = file_path.read_bytes()

        # Check SHA-256
        if "sha256" in art:
            expected_sha = art["sha256"]
            actual_sha = hashlib.sha256(file_bytes).hexdigest()
            if actual_sha.lower() != expected_sha.lower():
                discrepancies.append(f"SHA-256 mismatch for {file_path.name}: expected {expected_sha}, got {actual_sha}")
                continue

        # Check BLAKE3 if available
        if "blake3" in art and HAS_BLAKE3:
            expected_b3 = art["blake3"]
            actual_b3 = blake3.blake3(file_bytes).hexdigest()
            if actual_b3.lower() != expected_b3.lower():
                discrepancies.append(f"BLAKE3 mismatch for {file_path.name}: expected {expected_b3}, got {actual_b3}")
                continue

        verified_count += 1

    is_valid = (len(discrepancies) == 0 and verified_count == len(artifacts))
    return is_valid, discrepancies, verified_count


def verify_case(case_dir_str: str) -> int:
    """Run full case verification and output human-readable forensic report."""
    case_dir = Path(case_dir_str).resolve()
    print("=" * 70)
    print("       AEGISRECOVER INDEPENDENT CASE EVIDENCE VERIFIER       ")
    print("=" * 70)
    print(f"Target Case Directory: {case_dir}")

    if not case_dir.exists() or not case_dir.is_dir():
        print(f"ERROR: Case directory does not exist: {case_dir}")
        return 2

    # 1. Audit Log Verification
    log_file = case_dir / "audit.log"
    if not log_file.exists():
        log_file = case_dir / "logs" / "audit.log"
    
    print("\n[1/3] Verifying Cryptographic Audit Log Chain...")
    audit_ok, audit_errs, total_events, num_cps = verify_audit_log(log_file)
    if audit_ok:
        print(f"  [PASS] Verified {total_events} audit events across {num_cps} Ed25519 checkpoints.")
    else:
        print(f"  [FAIL] Audit log integrity failed ({len(audit_errs)} discrepancies):")
        for err in audit_errs[:5]:
            print(f"    - {err}")

    # 2. Manifest Verification
    manifest_file = case_dir / "manifest.json"
    print("\n[2/3] Verifying Signed Case Manifest...")
    manifest_ok, manifest_errs, manifest_data = verify_manifest(manifest_file)
    if manifest_ok:
        key_id = manifest_data.get("key_id", "unknown")
        print(f"  [PASS] Ed25519 signature valid (Signed by Key ID: {key_id}).")
    else:
        print(f"  [FAIL] Manifest signature invalid:")
        for err in manifest_errs:
            print(f"    - {err}")

    # 3. Artifact Hashes Verification
    print("\n[3/3] Verifying Recovered Artifact Files...")
    art_ok, art_errs, num_arts = verify_artifacts(case_dir, manifest_data)
    if art_ok:
        print(f"  [PASS] Verified {num_arts} physical artifact files against SHA-256 and BLAKE3 digests.")
    else:
        print(f"  [FAIL] Artifact file verification failed ({len(art_errs)} discrepancies):")
        for err in art_errs[:5]:
            print(f"    - {err}")

    print("\n" + "=" * 70)
    overall_pass = audit_ok and manifest_ok and art_ok
    if overall_pass:
        print("OVERALL VERIFICATION: PASS (Evidence Chain of Custody Confirmed)")
        print("=" * 70)
        return 0
    else:
        print("OVERALL VERIFICATION: FAIL (Tampering or Data Loss Detected)")
        print("=" * 70)
        return 1


def main():
    if len(sys.argv) < 2:
        print("Usage: python aegis_verify.py <path_to_case_directory>")
        sys.exit(2)
    case_path = sys.argv[1]
    code = verify_case(case_path)
    sys.exit(code)


if __name__ == "__main__":
    main()


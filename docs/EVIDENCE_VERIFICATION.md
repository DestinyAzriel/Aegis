# AegisRecover Independent Case Evidence Verification Guide

**Audience:** Forensic Examiners, Court Auditors, Legal Defense Experts  
**Objective:** Independently verify the cryptographic authenticity, chain of custody, and physical integrity of an AegisRecover case export without trusting the recovery station or installing the Aegis platform.

---

## 1. Prerequisites
- Any clean, independent workstation (Linux, macOS, or Windows).
- Python 3.8+ installed.
- Standard cryptographic library:
  ```bash
  pip install cryptography
  ```
  *(Optional: `pip install blake3` if BLAKE3 verification is desired; SHA-256 is verified by default).*

---

## 2. Target Case Folder Structure
An exported AegisRecover case folder contains:
```
case_export/
  ├── manifest.json       # Signed JSON manifest containing case metadata and artifact digests
  ├── audit.log           # Cryptographic append-only event log with Ed25519 checkpoints
  └── artifacts/          # Recovered evidence files
        ├── photo_01.jpg
        ├── document_02.pdf
        └── ...
```

---

## 3. Running the Standalone Verifier

Copy `tools/aegis_verify.py` from the release package to the auditor workstation (it has zero Aegis core dependencies).

Run the verifier pointing to the case folder:
```bash
python tools/aegis_verify.py /path/to/case_export
```
Or, if `aegisrecover` CLI is installed:
```bash
aegisrecover verify-case /path/to/case_export
```

---

## 4. Verification Steps Performed Automatically

1. **Audit Chain Verification:**
   - Calculates the SHA-256 hash of each audit log entry.
   - Validates that `parent_hash` matches the preceding record's cryptographic digest.
   - Asserts that event sequence numbers (`seq`) are strictly monotonic (detects deleted, inserted, or reordered records).
   - Verifies the digital signature on every periodic and terminal checkpoint using the embedded Ed25519 public key.
2. **Manifest Signature Verification:**
   - Validates the Ed25519 digital signature of `manifest.json`.
   - Confirms that the manifest was signed by the registered Examiner Key ID.
3. **Artifact File Hash Verification:**
   - Reads every recovered artifact on physical storage.
   - Computes the SHA-256 (and BLAKE3) digest of each file.
   - Asserts 100% bit-exact match against the digests recorded in the signed manifest.

---

## 5. Interpreting Verification Output

### Successful Verification (Exit Code 0)
```text
======================================================================
       AEGISRECOVER INDEPENDENT CASE EVIDENCE VERIFIER       
======================================================================
Target Case Directory: D:\Cases\Case_2026_11_A

[1/3] Verifying Cryptographic Audit Log Chain...
  [PASS] Verified 142 audit events across 3 Ed25519 checkpoints.

[2/3] Verifying Signed Case Manifest...
  [PASS] Ed25519 signature valid (Signed by Key ID: 4a8f9c1b2e3d4f50).

[3/3] Verifying Recovered Artifact Files...
  [PASS] Verified 28 physical artifact files against SHA-256 and BLAKE3 digests.

======================================================================
OVERALL VERIFICATION: PASS (Evidence Chain of Custody Confirmed)
======================================================================
```

### Tamper Detected (Exit Code 1)
If an audit record was modified, an artifact was replaced, or an entry was deleted:
```text
[1/3] Verifying Cryptographic Audit Log Chain...
  [FAIL] Audit log integrity failed (1 discrepancies):
    - Line 44: Entry hash mismatch. Record has been altered.
...
OVERALL VERIFICATION: FAIL (Tampering or Data Loss Detected)
```
Any non-zero exit code indicates that evidence spoliation, accidental alteration, or record omission has occurred.


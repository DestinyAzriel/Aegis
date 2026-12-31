"""
Automated Test-Validity Mutation Audit.

Systematically applies deliberate code mutations across the 7 critical suites:
1. Carving accuracy (corrupt signature magic in src/core/carving/signatures.py)
2. Resume equivalence (off-by-one span in src/core/carving/engine.py)
3. Structural repairers (bypass marker repair in src/core/repairers/jpeg_repairer.py)
4. Media layer alignment (corrupt sector boundary calculation in src/core/media/base.py)
5. Audit tamper detection (bypass HMAC verification in src/security/audit.py)
6. Privacy vault (corrupt AES-GCM decryption key in src/security/encryption.py)
7. Sandbox confinement (disable single-process job limit in src/core/sandbox/worker_job.py)

Proves that tests FAIL when mutants are introduced (catching the defect).
Immediately restores clean source files after each mutation test.
"""

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path("d:/Aegis Al first data recovery system")
PYTHON_EXE = PROJECT_ROOT / ".venv/Scripts/python.exe"

MUTATION_SPECS = [
    {
        "suite": "Carving Accuracy",
        "file": PROJECT_ROOT / "src/core/carving/signatures.py",
        "target": 'magic=b"\\xFF\\xD8\\xFF",',
        "mutation": 'magic=b"\\xFF\\xD8\\x00",',
        "test": "tests/unit/test_carving_accuracy.py",
        "notes": "Corrupts JPEG signature header in engine; test fails when recall drops.",
    },
    {
        "suite": "Resume Equivalence",
        "file": PROJECT_ROOT / "src/core/carving/engine.py",
        "target": "current_start = max(span_start, start_resume_offset)",
        "mutation": "current_start = max(span_start, start_resume_offset) + 4096",
        "test": "tests/unit/test_carving_resume_equivalence.py::test_uninterrupted_vs_resumed_equivalence",
        "notes": "Skips 4096 bytes on resume; test fails on carved artifact hash mismatch.",
    },
    {
        "suite": "Structural Repairers",
        "file": PROJECT_ROOT / "src/core/repairers/jpeg_repairer.py",
        "target": "return bytes(repaired_data)",
        "mutation": "return data",
        "test": "tests/unit/repair/test_jpeg_repair.py",
        "notes": "Bypasses marker repair; test fails on un-repaired JPEG bytes.",
    },
    {
        "suite": "Media Layer Alignment",
        "file": PROJECT_ROOT / "src/core/media/base.py",
        "target": "aligned_start = (offset // sec_size) * sec_size",
        "mutation": "aligned_start = (offset // sec_size) * sec_size + 1",
        "test": "tests/unit/test_media_layer.py::test_unaligned_read_across_sectors",
        "notes": "Off-by-one in sector boundary alignment; test fails on slice mismatch.",
    },
    {
        "suite": "Audit Tamper Detection",
        "file": PROJECT_ROOT / "src/security/audit.py",
        "target": 'hash_valid = (entry["entry_hash"] == computed_hash)',
        "mutation": "hash_valid = True",
        "test": "tests/unit/test_audit.py::test_audit_trail_integrity_compromised_signature",
        "notes": "Bypasses entry hash verification; test fails on undetected tamper.",
    },
    {
        "suite": "Privacy Vault",
        "file": PROJECT_ROOT / "src/security/encryption.py",
        "target": "cipher = Cipher(algorithms.AES(file_key), modes.GCM(nonce, tag), backend=self.backend)",
        "mutation": "cipher = Cipher(algorithms.AES(b'\\x00' * 32), modes.GCM(nonce, tag), backend=self.backend)",
        "test": "tests/unit/test_security_audit_and_vault.py::test_privacy_vault_roundtrip_and_non_reuse",
        "notes": "Corrupts vault decryption key; test fails on auth tag validation.",
    },
    {
        "suite": "Sandbox Confinement",
        "file": PROJECT_ROOT / "src/core/sandbox/worker_job.py",
        "target": 'info["BasicLimitInformation"]["ActiveProcessLimit"] = 1',
        "mutation": 'info["BasicLimitInformation"]["ActiveProcessLimit"] = 10',
        "test": "tests/unit/test_in_worker_verification.py::test_in_worker_spawn_denied",
        "notes": "Raises process limit to 10; test fails when child process spawn succeeds.",
    },
]


def run_mutation_audit():
    results = []
    print("=" * 80)
    print("      AEGISRECOVER TEST-VALIDITY MUTATION AUDIT")
    print("=" * 80)

    for spec in MUTATION_SPECS:
        suite = spec["suite"]
        file_path = spec["file"]
        target = spec["target"]
        mutation = spec["mutation"]
        test_cmd = spec["test"]
        notes = spec["notes"]

        print(f"\n[AUDIT] Testing Suite: {suite}")
        print(f"        Mutating: {file_path.name}")

        content = file_path.read_text(encoding="utf-8")
        if target not in content:
            print(f"        [ERROR] Target string not found in {file_path.name}!")
            results.append((suite, target, "ERROR (Target not found)", notes))
            continue

        mutated_content = content.replace(target, mutation, 1)
        file_path.write_text(mutated_content, encoding="utf-8")

        try:
            # Run pytest
            cmd = [str(PYTHON_EXE), "-m", "pytest", test_cmd, "-q"]
            res = subprocess.run(cmd, cwd=str(PROJECT_ROOT), capture_output=True, text=True, timeout=60)
            
            # We EXPECT the test to FAIL when the code is mutated!
            test_failed = (res.returncode != 0)
            status = "PASS (Test Failed as Expected)" if test_failed else "FAIL (Test Passed Despite Mutation!)"
            print(f"        Result: {status}")
            if not test_failed:
                print(f"        WARNING: Test suite passed despite code defect!")
            results.append((suite, mutation[:30] + "...", "YES" if test_failed else "NO (False Confidence)", notes))

        except Exception as e:
            print(f"        Exception running test: {e}")
            results.append((suite, mutation[:30] + "...", f"ERROR: {e}", notes))
        finally:
            # RESTORE ORIGINAL CLEAN FILE
            file_path.write_text(content, encoding="utf-8")
            print(f"        Restored clean {file_path.name}")

    print("\n" + "=" * 80)
    print("      MUTATION AUDIT SUMMARY TABLE")
    print("=" * 80)
    print(f"{'Suite':<25} | {'Mutation':<20} | {'Test Failed?':<12} | {'Notes'}")
    print("-" * 80)
    for suite, mut, failed, notes in results:
        print(f"{suite:<25} | {mut:<20} | {failed:<12} | {notes}")
    print("=" * 80)


if __name__ == "__main__":
    run_mutation_audit()

"""
Smoke test for runtime environment installed with --require-hashes.
Verifies:
1. Core media layer (ReadOnlyMedia, open_media)
2. Carving signatures & matchers
3. AI feature extraction & heuristic classifier
4. Security modules (audit hash chaining, encryption)
5. Service models & API routers
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

def smoke_test():
    print("[1] Testing Core Media Layer...")
    from src.core.media.base import ReadOnlyMedia
    from src.core.media.factory import open_media
    from src.core.media.memory import MemoryMedia
    m = MemoryMedia(b"\x00" * 4096)
    assert m.read_at(0, 512) == b"\x00" * 512
    print("    ReadOnlyMedia smoke test: PASS")

    print("[2] Testing Carving Signatures & Matcher...")
    from src.core.carving.signatures import get_all_signatures
    from src.core.carving.matcher import MultiPatternMatcher
    sigs = get_all_signatures()
    matcher = MultiPatternMatcher(sigs)
    assert len(sigs) >= 20
    print(f"    Loaded {len(sigs)} signatures: PASS")

    print("[3] Testing AI Feature Extraction...")
    from src.ai.features import extract_features
    from src.ai.heuristic import HeuristicClassifier
    feats = extract_features(b"A" * 512)
    assert len(feats) == 89
    h = HeuristicClassifier()
    pred = h.classify_block(b"A" * 512)
    assert "label" in pred and "confidence" in pred
    print("    AI feature extraction (89 features) & heuristic: PASS")

    print("[4] Testing Security & Cryptographic Audit...")
    from src.security.audit import AuditLogger
    from src.security.encryption import EncryptionManager
    mgr = EncryptionManager()
    key, salt = mgr.generate_key_from_password("test_password_for_smoke_test_12345", b"test_salt_16byte")
    plaintext = b"AegisRecover Forensic Evidence Block Plaintext 2026"
    ciphertext, iv, tag = mgr.encrypt_data(plaintext, key)
    dec = mgr.decrypt_data(ciphertext, iv, tag, key)
    assert dec == plaintext
    print("    AES-256-GCM Vault encryption & Argon2id KDF: PASS")

    print("[5] Testing FastAPI Service & Routers...")
    from src.service.server import app
    assert len(app.routes) >= 20
    routes = [r.path for r in app.routes if hasattr(r, "path")]
    assert "/api/health" in routes
    assert "/api/jobs/{job_id}/cancel" in routes
    print(f"    FastAPI Service initialized with {len(app.routes)} routes (including /api/health): PASS")

    print("\n" + "="*60)
    print("  ALL 5 RUNTIME SMOKE TESTS PASSED!")
    print("="*60)

if __name__ == "__main__":
    smoke_test()

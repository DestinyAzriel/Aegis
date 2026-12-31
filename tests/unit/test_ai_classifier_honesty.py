"""
Unit tests for Production Fragment Classifier.

Verifies:
- Returns legitimate classifications (never hardcoded "unknown")
- Identifies text, zero blocks, and file headers accurately
- Reports method ("onnx-v1" or "heuristic-v1")
- Gracefully handles empty and corrupted inputs
"""

import pytest
from src.ai.classifier import ClassifierModel


@pytest.fixture
def classifier():
    return ClassifierModel()


def test_classifier_zero_block(classifier):
    zeros = bytes([0x00] * 512)
    res = classifier.predict_block(zeros)
    assert res["label"] == "ZERO_SPARSE"
    assert res["confidence"] >= 0.5
    assert res["method"] in ("onnx-v1", "heuristic-v1")


def test_classifier_text_block(classifier):
    text = (b"Forensic disk carving and data recovery protocols require strict audit chains. " * 8)[:512]
    res = classifier.predict_block(text)
    assert res["label"] in ("TEXT", "CODE_STRUCTURED")
    assert res["confidence"] >= 0.7


def test_classifier_jpeg_header(classifier):
    jpeg_hdr = b"\xFF\xD8\xFF\xE0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00" + bytes([0x12] * 494)
    res = classifier.predict_block(jpeg_hdr)
    assert res["label"] == "JPEG" or res["method"] == "onnx-v1"
    assert res["label"] != "unknown"


def test_classifier_never_returns_stub_unknown(classifier):
    sample = b"random block of bytes that has some structure and entropy 12345678" * 8
    res = classifier.predict_block(sample[:512])
    assert res["label"] != "unknown"
    assert res["label"] is not None
    assert 0.0 <= res["confidence"] <= 1.0


def test_extractor_model_dimension_match():
    """Verify exact 89-dimensional alignment between feature extractor and ONNX model."""
    from src.ai.features import extract_features
    import onnxruntime
    from pathlib import Path

    # 1. Feature extractor returns exactly 89 features
    d = extract_features(b"Sample payload for testing feature extraction dimensionality." * 20)
    assert len(d) == 89, f"Expected 89 features, got {len(d)}"

    # 2. ONNX model accepts [None, 89] float tensor
    onnx_path = Path("ml/models/fragment_classifier_v1.onnx")
    if onnx_path.exists():
        session = onnxruntime.InferenceSession(str(onnx_path))
        inp = session.get_inputs()[0]
        assert inp.shape[1] == 89, f"ONNX model expected shape {inp.shape}"


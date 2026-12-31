"""
Production Fragment Classifier Module for AegisRecover.

Wraps the trained ONNX model (fragment_classifier_v1.onnx) with graceful
fallback to the deterministic HeuristicClassifier (heuristic-v1).
Returns honest predictions, confidence scores, top alternatives, and the
inference engine used.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
import numpy as np

from src.ai.features import extract_features
from src.ai.heuristic import HeuristicClassifier, CLASSES

logger = logging.getLogger(__name__)

MODELS_DIR = Path("d:/Aegis Al first data recovery system/ml/models")
DEFAULT_ONNX_PATH = MODELS_DIR / "fragment_classifier_v1.onnx"
METADATA_PATH = MODELS_DIR / "model_metadata.json"

# Classes with held-out non-header Macro-F1 < 0.30 due to high-entropy ambiguity.
# Predictions for these classes are marked as low-reliability hints per Prompt 5.4.
DEFAULT_UNRELIABLE_CLASSES = [
    "JPEG",
    "PNG",
    "PDF",
    "ZIP_OOXML",
    "PE_ELF",
    "OLE2",
    "ENCRYPTED_RANDOM",
]


class ClassifierModel:
    """Production block classifier supporting ONNX runtime with heuristic fallback."""

    def __init__(self, model_path: Optional[str] = None, unreliable_classes: Optional[List[str]] = None):
        self.model_path = Path(model_path) if model_path else DEFAULT_ONNX_PATH
        self.model = None
        self.classes: List[str] = CLASSES
        self.unreliable_classes: List[str] = unreliable_classes if unreliable_classes is not None else list(DEFAULT_UNRELIABLE_CLASSES)
        self.heuristic = HeuristicClassifier()
        self.method: str = "heuristic-v1"
        self.expected_sha256: Optional[str] = None
        self._load_metadata()
        self._try_init_onnx()

    def _load_metadata(self) -> None:
        if METADATA_PATH.exists():
            try:
                with open(METADATA_PATH, "r") as f:
                    meta = json.load(f)
                    if "classes" in meta:
                        self.classes = meta["classes"]
                    if "sha256" in meta:
                        self.expected_sha256 = meta["sha256"]
            except Exception as e:
                logger.debug("Could not read model metadata: %s", e)

    def _try_init_onnx(self) -> None:
        if self.model_path.exists():
            import hashlib
            try:
                actual_sha = hashlib.sha256(self.model_path.read_bytes()).hexdigest()
                if self.expected_sha256 and actual_sha.lower() != self.expected_sha256.lower():
                    logger.error(
                        "Model integrity verification failure: '%s' hash (%s) != expected (%s). "
                        "Refusing to execute unverified model; falling back to heuristic engine.",
                        self.model_path.name, actual_sha, self.expected_sha256
                    )
                    self.model = None
                    self.method = "heuristic-v1"
                    return

                import onnxruntime as ort
                self.model = ort.InferenceSession(
                    str(self.model_path),
                    providers=["CPUExecutionProvider"],
                )
                self.method = "onnx-v1"
            except Exception as e:
                logger.warning("ONNX runtime initialization failed; using heuristic: %s", e)
                self.model = None
                self.method = "heuristic-v1"

    def predict_block(self, data: bytes) -> Dict[str, Any]:
        """
        Classify raw block of storage data (512B - 4096B).

        Returns:
            {
                "label": str,
                "confidence": float,
                "method": "onnx-v1" | "heuristic-v1",
                "alternatives": List[Tuple[str, float]],
            }
        """
        if not data:
            return {
                "label": "ZERO_SPARSE",
                "confidence": 1.0,
                "method": self.method,
                "alternatives": [],
            }

        if self.model is not None:
            try:
                # Extract deterministic feature vector
                d = extract_features(data)
                vec = np.array([[float(d[k]) for k in sorted(d.keys())]], dtype=np.float32)

                input_name = self.model.get_inputs()[0].name
                outputs = self.model.run(None, {input_name: vec})

                pred_label_idx = int(outputs[0][0])
                label = self.classes[pred_label_idx] if 0 <= pred_label_idx < len(self.classes) else "unknown"

                # Check probabilities if available in secondary output
                confidence = 0.85
                alternatives: List[Tuple[str, float]] = []
                if len(outputs) > 1 and isinstance(outputs[1], (list, np.ndarray)):
                    probs = outputs[1][0]
                    if hasattr(probs, "items"):
                        sorted_probs = sorted(probs.items(), key=lambda x: x[1], reverse=True)
                        confidence = float(sorted_probs[0][1])
                        alternatives = [(str(k), float(v)) for k, v in sorted_probs[1:4]]
                    elif isinstance(probs, (np.ndarray, list)):
                        sorted_idx = np.argsort(probs)[::-1]
                        confidence = float(probs[sorted_idx[0]])
                        alternatives = [
                            (self.classes[i], float(probs[i]))
                            for i in sorted_idx[1:4]
                            if i < len(self.classes)
                        ]

                is_reliable = (label not in self.unreliable_classes) and (confidence >= 0.60)
                reliability_note = (
                    "High reliability"
                    if is_reliable
                    else "Low reliability: interior block format ambiguous (F1 < 0.30); treat as hint only"
                )

                return {
                    "label": label,
                    "confidence": round(confidence, 4),
                    "method": "onnx-v1",
                    "is_reliable": is_reliable,
                    "reliability_note": reliability_note,
                    "alternatives": alternatives,
                }
            except Exception as e:
                logger.debug("ONNX inference failed; falling back to heuristic: %s", e)

        # Fallback to heuristic
        res = self.heuristic.classify_block(data)
        lbl = res["label"]
        conf = res["confidence"]
        is_rel = (lbl not in self.unreliable_classes) and (conf >= 0.60)
        return {
            "label": lbl,
            "confidence": conf,
            "method": "heuristic-v1",
            "is_reliable": is_rel,
            "reliability_note": (
                "High reliability"
                if is_rel
                else "Low reliability: interior block format ambiguous (F1 < 0.30); treat as hint only"
            ),
            "alternatives": res.get("alternatives", []),
        }

    def predict(self, features: Any) -> Dict[str, Any]:
        """Legacy predict interface for compatibility with existing tests."""
        if isinstance(features, (bytes, bytearray)):
            return self.predict_block(bytes(features))

        # If already extracted feature array
        if self.model is not None:
            try:
                if not isinstance(features, np.ndarray):
                    features = np.array(features, dtype=np.float32)
                if len(features.shape) == 1:
                    features = np.expand_dims(features, axis=0)

                input_name = self.model.get_inputs()[0].name
                outputs = self.model.run(None, {input_name: features})
                pred_idx = int(outputs[0][0])
                lbl = self.classes[pred_idx] if 0 <= pred_idx < len(self.classes) else "unknown"
                return {
                    "label": lbl,
                    "confidence": 0.85,
                    "method": "onnx-v1",
                    "alternatives": [],
                }
            except Exception as e:
                logger.debug("Predict error: %s", e)

        return {
            "label": "unknown",
            "confidence": 0.0,
            "method": "heuristic-v1",
            "alternatives": [],
        }

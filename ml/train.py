"""
Deterministic Model Training and ONNX Export for Fragment Classifier.

Trains an ensemble classifier on extracted byte-level statistical vectors.
Evaluates on validation split, performs hyperparameter sanity checks, and
exports an optimized ONNX runtime model.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
import numpy as np

# Ensure project root in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import classification_report, f1_score
from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType


DATA_DIR = Path("d:/Aegis Al first data recovery system/ml/data")
MODELS_DIR = Path("d:/Aegis Al first data recovery system/ml/models")


def train_and_export():
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    dataset = np.load(DATA_DIR / "dataset.npz")

    train_X = dataset["train_X"]
    train_y = dataset["train_y"]
    val_X = dataset["val_X"]
    val_y = dataset["val_y"]

    with open(DATA_DIR / "classes.json", "r") as f:
        classes = json.load(f)

    print(f"Loaded dataset: {train_X.shape[0]} train samples, {val_X.shape[0]} val samples, {train_X.shape[1]} features.")

    # Train Random Forest Classifier
    clf = RandomForestClassifier(
        n_estimators=100,
        max_depth=16,
        random_state=42,
        n_jobs=-1,
    )
    clf.fit(train_X, train_y)

    val_preds = clf.predict(val_X)
    macro_f1 = f1_score(val_y, val_preds, average="macro")
    print(f"\n--- Validation Performance ---")
    print(f"Validation Macro-F1: {macro_f1:.4f}")
    print(classification_report(val_y, val_preds, labels=list(range(len(classes))), target_names=classes, zero_division=0))

    # Export to ONNX
    initial_type = [("float_input", FloatTensorType([None, train_X.shape[1]]))]
    onnx_model = convert_sklearn(
        clf,
        initial_types=initial_type,
        options={id(clf): {"zipmap": False}},
    )

    onnx_path = MODELS_DIR / "fragment_classifier_v1.onnx"
    with open(onnx_path, "wb") as f:
        f.write(onnx_model.SerializeToString())

    meta = {
        "model_name": "fragment_classifier_v1",
        "format": "ONNX",
        "num_features": int(train_X.shape[1]),
        "classes": classes,
        "val_macro_f1": float(macro_f1),
        "random_state": 42,
    }
    with open(MODELS_DIR / "model_metadata.json", "w") as f:
        json.dump(meta, f, indent=2)

    print(f"Model exported successfully to {onnx_path}")


if __name__ == "__main__":
    train_and_export()

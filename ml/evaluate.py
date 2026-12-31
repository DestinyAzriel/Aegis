"""
Honest Evaluation and Model Gate for Fragment Classification.

Compares Heuristic Baseline against the trained ML ONNX Model on the strictly
held-out Test Set (origin-file split).

NON-NEGOTIABLE SHIPPING GATE (AGENTS.md & Prompt 5):
The ML model is approved and shipped ONLY IF its Macro-F1 exceeds the heuristic
baseline by >= 5.0% (+0.05). If not, the system deploys 'heuristic-v1'.
Nothing is faked or tuned to pass.
"""

from __future__ import annotations

import sys
import json
import time
from pathlib import Path
import numpy as np

# Ensure project root in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sklearn.metrics import classification_report, confusion_matrix, f1_score
import onnxruntime as ort

from src.ai.heuristic import HeuristicClassifier, CLASSES


DATA_DIR = Path("d:/Aegis Al first data recovery system/ml/data")
MODELS_DIR = Path("d:/Aegis Al first data recovery system/ml/models")


def run_evaluation() -> dict:
    dataset = np.load(DATA_DIR / "dataset.npz")
    test_X = dataset["test_X"]
    test_y = dataset["test_y"]

    with open(DATA_DIR / "test_raw_blocks.json", "r") as f:
        test_raw = json.load(f)

    with open(DATA_DIR / "classes.json", "r") as f:
        classes = json.load(f)

    cls_to_idx = {name: i for i, name in enumerate(classes)}

    # 1. Evaluate Heuristic Classifier
    heuristic = HeuristicClassifier()
    heuristic_preds = []

    h_start = time.perf_counter()
    for item in test_raw:
        blk = bytes.fromhex(item["hex"])
        res = heuristic.classify_block(blk)
        predicted_cls = res["label"]
        heuristic_preds.append(cls_to_idx.get(predicted_cls, 0))
    h_time = time.perf_counter() - h_start
    h_latency_us = (h_time / len(test_raw)) * 1_000_000

    heuristic_f1 = f1_score(test_y, heuristic_preds, average="macro", zero_division=0)

    # 2. Evaluate ONNX Model
    onnx_path = MODELS_DIR / "fragment_classifier_v1.onnx"
    session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    input_name = session.get_inputs()[0].name

    ml_start = time.perf_counter()
    # Batch run
    ml_out = session.run(None, {input_name: test_X})
    ml_preds = ml_out[0]
    ml_time = time.perf_counter() - ml_start
    ml_latency_us = (ml_time / len(test_X)) * 1_000_000

    ml_f1 = f1_score(test_y, ml_preds, average="macro", zero_division=0)

    diff = ml_f1 - heuristic_f1
    gate_passed = diff >= 0.05
    decision = "onnx-v1" if gate_passed else "heuristic-v1"

    print("=================================================================")
    print("        AEGISRECOVER FRAGMENT CLASSIFIER EVALUATION REPORT       ")
    print("=================================================================")
    print(f"Test Set Size:           {len(test_X)} blocks across {len(classes)} classes")
    print(f"Split Strategy:          Strict File-Wise (Zero Data Leakage)")
    print("-----------------------------------------------------------------")
    print(f"Heuristic Baseline F1:   {heuristic_f1:.4f}  (latency: {h_latency_us:.1f} µs/block)")
    print(f"ML (RandomForest) F1:    {ml_f1:.4f}  (latency: {ml_latency_us:.1f} µs/block)")
    print(f"Absolute Difference:     {diff:+.4f} ({diff*100:+.2f}%)")
    print(f"Required Margin:         +0.0500 (+5.00%)")
    print(f"Shipping Gate Passed:    {gate_passed}")
    print(f"FINAL SHIPPED ENGINE:    {decision}")
    print("-----------------------------------------------------------------")
    print("\n[ML Per-Class Performance]")
    print(classification_report(test_y, ml_preds, labels=list(range(len(classes))), target_names=classes, zero_division=0))
    print("\n[Heuristic Per-Class Performance]")
    print(classification_report(test_y, heuristic_preds, labels=list(range(len(classes))), target_names=classes, zero_division=0))

    report = {
        "test_samples": int(len(test_X)),
        "heuristic_macro_f1": float(heuristic_f1),
        "heuristic_latency_us": float(h_latency_us),
        "ml_macro_f1": float(ml_f1),
        "ml_latency_us": float(ml_latency_us),
        "f1_difference": float(diff),
        "gate_passed": bool(gate_passed),
        "selected_engine": decision,
    }

    with open(MODELS_DIR / "evaluation_report.json", "w") as f:
        json.dump(report, f, indent=2)

    return report


if __name__ == "__main__":
    run_evaluation()

"""
Extracts and prints detailed classifier evaluation metrics from eval_v2.
Outputs:
- Per-class precision, recall, F1 (both 512B and 4096B)
- Confusion matrices
- Calibration tables with bin counts
- Identification of unreliable classes (F1 < 0.30)
"""

import sys
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
from sklearn.metrics import classification_report, confusion_matrix
import onnxruntime as ort

from src.ai.features import extract_features
from ml.build_eval_v2 import EVAL_DIR, CLASSES

def evaluate_detailed(block_size: int):
    data_dir = EVAL_DIR / f"test_{block_size}b"
    onnx_path = EVAL_DIR / f"classifier_{block_size}b.onnx"
    if not onnx_path.exists():
        onnx_path = Path("ml/models/fragment_classifier_v1.onnx")

    session = ort.InferenceSession(str(onnx_path))
    input_name = session.get_inputs()[0].name

    y_true = []
    y_pred = []
    probs = []

    for c_idx, cls_name in enumerate(CLASSES):
        cls_dir = data_dir / cls_name
        if not cls_dir.exists():
            continue
        for b_file in cls_dir.glob("*.bin"):
            raw = b_file.read_bytes()
            feats = extract_features(raw)
            feat_vec = np.array(list(feats.values()), dtype=np.float32).reshape(1, -1)
            out = session.run(None, {input_name: feat_vec})
            # Onnx output: out[0] is label or probs
            if len(out) >= 2 and isinstance(out[1], list):
                # skl2onnx classifier outputs [labels, [{class: prob}]]
                prob_dict = out[1][0]
                pred_label = max(prob_dict, key=prob_dict.get)
                pred_conf = prob_dict[pred_label]
            else:
                prob_arr = out[1] if len(out) > 1 else out[0]
                pred_idx = int(np.argmax(prob_arr))
                pred_label = CLASSES[pred_idx] if pred_idx < len(CLASSES) else str(pred_idx)
                pred_conf = float(np.max(prob_arr))

            y_true.append(cls_name)
            y_pred.append(pred_label)
            probs.append(pred_conf)

    report_dict = classification_report(y_true, y_pred, labels=CLASSES, output_dict=True, zero_division=0)
    cm = confusion_matrix(y_true, y_pred, labels=CLASSES)

    # Calibration
    bins = [(0.0, 0.5), (0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.0)]
    calib = []
    for low, high in bins:
        in_bin = [i for i, p in enumerate(probs) if low <= p < high or (high == 1.0 and p == 1.0)]
        if not in_bin:
            calib.append({"bin": f"[{low:.1f}-{high:.1f})", "count": 0, "accuracy": 0.0})
        else:
            correct = sum(1 for i in in_bin if y_true[i] == y_pred[i])
            calib.append({
                "bin": f"[{low:.1f}-{high:.1f})",
                "count": len(in_bin),
                "accuracy": round(correct / len(in_bin), 4),
            })

    unreliable = [cls for cls in CLASSES if report_dict.get(cls, {}).get("f1-score", 0.0) < 0.30]

    return {
        "block_size": block_size,
        "total_blocks": len(y_true),
        "classification_report": report_dict,
        "confusion_matrix": cm.tolist(),
        "calibration": calib,
        "unreliable_classes": unreliable,
    }

def main():
    print("Generating detailed evaluation tables...")
    for bs in [512, 4096]:
        res = evaluate_detailed(bs)
        out_path = Path(f"docs/plans/classifier_detailed_{bs}b.json")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w") as f:
            json.dump(res, f, indent=2)

        print(f"\n{'='*70}")
        print(f"  PER-CLASS METRICS TABLE ({bs}B BLOCKS) — TOTAL {res['total_blocks']} BLOCKS")
        print(f"{'='*70}")
        print(f"{'Class':<18} {'Precision':<10} {'Recall':<10} {'F1-Score':<10} {'Support':<8}")
        print("-" * 70)
        for cls in CLASSES:
            m = res["classification_report"][cls]
            flag = " [UNRELIABLE < 0.30]" if m["f1-score"] < 0.30 else ""
            print(f"{cls:<18} {m['precision']:<10.4f} {m['recall']:<10.4f} {m['f1-score']:<10.4f} {int(m['support']):<8}{flag}")
        print("-" * 70)
        macro = res["classification_report"]["macro avg"]
        print(f"{'MACRO AVG':<18} {macro['precision']:<10.4f} {macro['recall']:<10.4f} {macro['f1-score']:<10.4f}")
        print(f"\nUnreliable Classes (< 0.30 F1): {res['unreliable_classes']}")
        print(f"\nCalibration Table:")
        for c in res["calibration"]:
            print(f"  Bin {c['bin']:<12}: Count = {c['count']:<6} Accuracy = {c['accuracy']*100:.2f}%")

if __name__ == "__main__":
    main()


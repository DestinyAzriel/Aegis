# AegisRecover Machine Learning Subsystem

## Overview
AegisRecover uses statistical machine learning strictly where it empirically outperforms deterministic heuristics. The ML subsystem provides:
1. **Fragment Classifier (`ml/models/fragment_classifier_v1.onnx`)**: Classifies 512B and 4096B raw disk blocks across 13 format and entropy classes.
2. **Heuristic Baseline (`src/ai/heuristic.py`)**: Rule-based classifier used as the ground truth benchmark for model promotion.
3. **Bifragment Pruning (`src/core/carving/bifragment.py`)**: Uses classifier predictions to reject unallocated noise/text blocks before running heavyweight decoders (14x speedup measured).

## Leakage Prevention Protocol
Data splitting is conducted strictly **file-wise** (`ml/build_dataset.py`):
- 70% Training / 15% Validation / 15% Test
- Blocks belonging to the same origin file never cross train/val/test splits. Block-wise shuffling is strictly prohibited.

## Shipping Gate Criterion (Prompt 5 & AGENTS.md)
A trained model is permitted in production **only if** its Macro-F1 on the held-out test set exceeds the heuristic baseline by $\ge 5.0\%$.

### Evaluation Summary (Measured on Held-out Test Set)
- **Test Set Size**: 305 blocks (file-split)
- **Heuristic Baseline Macro-F1**: `0.3517` (281.4 µs/block)
- **RandomForest ONNX Macro-F1**: `0.7969` (9.5 µs/block)
- **Absolute Delta**: `+0.4452` (+44.52%)
- **Gate Result**: **PASSED**
- **Production Engine**: `onnx-v1` (with automatic fallback to `heuristic-v1`)

## Retraining and Evaluation
```bash
# Extract file-wise dataset
python ml/build_dataset.py

# Train Random Forest and export ONNX
python ml/train.py

# Evaluate against heuristic gate
python ml/evaluate.py
```


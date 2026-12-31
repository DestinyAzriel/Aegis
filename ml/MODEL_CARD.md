# AegisRecover Fragment Classifier — Model Card

**Model Version:** onnx-v1 (`fragment_classifier_v1.onnx`)  
**Audit Standard:** Forensic Truth & Verification Rules (AGENTS.md)  
**Classification:** **FORENSIC HINT ONLY — NEVER FACTUAL GROUND TRUTH**  
**Framework:** scikit-learn RandomForestClassifier $\rightarrow$ ONNX via skl2onnx  
**Feature Dimensionality:** 89 statistical features (entropy, byte histogram moments, 2-gram/3-gram frequency distributions)

---

## 1. Intended Use & Forensic Role: "Hint Only"

> [!CAUTION]
> **Forensic Role: HINT ONLY.**  
> The fragment classifier provides statistical prioritization hints to forensic examiners and internal search algorithms. It **must never** be presented in UI copy, expert reports, or legal proceedings as a definitive determination of a block's format. High-entropy interior blocks (compressed media, encrypted volumes, packed binaries) are mathematically ambiguous.

The API contract (`src/ai/classifier.py`) reflects this policy:
- Returns `method`: `"onnx-v1"` or `"heuristic-v1"`.
- Returns `confidence`: calibrated probability score $[0.0, 1.0]$.
- Returns `is_reliable`: boolean flag (`False` if class is in `unreliable_classes` or confidence $< 0.60$).
- Returns `reliability_note`: explanatory disclaimer when `is_reliable` is false.

---

## 2. Unreliable Classes (F1 < 0.30)

On non-header interior storage blocks, formats with compressed or encrypted payloads exhibit high entropy and lack signature markers, leading to an F1 score below $0.30$. These classes are configured in `unreliable_classes` and marked `is_reliable = False`:

```python
UNRELIABLE_CLASSES = [
    "JPEG",
    "PNG",
    "PDF",
    "ZIP_OOXML",
    "PE_ELF",
    "OLE2",
    "ENCRYPTED_RANDOM",
]
```

**Reliable Classes ($F1 \ge 0.70 - 1.00$):**
- `MP4_MP3` ($F1 = 1.00$)
- `SQLITE` ($F1 = 0.93 - 1.00$)
- `TEXT` ($F1 = 1.00$)
- `CODE_STRUCTURED` ($F1 = 1.00$)
- `ZERO_SPARSE` ($F1 = 1.00$)
- `GIF_BMP_RAW` ($F1 = 0.72 - 0.73$)

---

## 3. Detailed Evaluation Metrics (v2 Held-Out Dataset)

Dataset: 650 files (50 per class $\times$ 13 classes), file-wise stratified split (70% train, 10% val, 20% test = 130 test files).

### 3.1 512-Byte Block Evaluation (56,462 Test Blocks)

#### Point Estimates & 95% Bootstrap Confidence Intervals (1,000 File Resamples)
- **Baseline Heuristic Macro-F1:** $0.1939$ [95% CI: $0.1818, 0.2059$]
- **Tuned Heuristic Macro-F1:**    $0.1968$ [95% CI: $0.1833, 0.2098$]
- **ONNX Model Macro-F1:**         **$0.4935$** [95% CI: $0.4584, 0.5155$]
- **Difference (ONNX - Tuned):**   **$+0.2968$** [95% CI: $+0.2608, +0.3235$]
- **Ship Decision:** `onnx-v1` (Significant improvement verified; lower CI bound $> +0.26$)

#### Per-Class Metrics Table (512B)

| Class | Precision | Recall | F1-Score | Support | Reliability Status |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **JPEG** | 0.59 | 0.03 | 0.05 | 2,730 | Low Reliability (Hint Only) |
| **PNG** | 0.14 | 0.02 | 0.04 | 3,270 | Low Reliability (Hint Only) |
| **GIF_BMP_RAW** | 1.00 | 0.56 | 0.72 | 3,342 | High Reliability |
| **PDF** | 0.46 | 0.03 | 0.06 | 2,974 | Low Reliability (Hint Only) |
| **ZIP_OOXML** | 0.99 | 0.14 | 0.25 | 3,417 | Low Reliability (Hint Only) |
| **MP4_MP3** | 1.00 | 1.00 | 1.00 | 5,525 | High Reliability |
| **SQLITE** | 0.99 | 0.88 | 0.93 | 3,416 | High Reliability |
| **PE_ELF** | 0.16 | 0.02 | 0.03 | 2,999 | Low Reliability (Hint Only) |
| **OLE2** | 0.18 | 0.04 | 0.06 | 3,255 | Low Reliability (Hint Only) |
| **TEXT** | 1.00 | 1.00 | 1.00 | 11,684 | High Reliability |
| **CODE_STRUCTURED** | 1.00 | 1.00 | 1.00 | 6,240 | High Reliability |
| **ENCRYPTED_RANDOM** | 0.16 | 0.93 | 0.28 | 3,900 | Low Reliability (Hint Only) |
| **ZERO_SPARSE** | 0.99 | 1.00 | 1.00 | 3,710 | High Reliability |
| **MACRO AVG** | **0.67** | **0.51** | **0.49** | **56,462** | — |

#### Calibration Table (512B)

| Confidence Bin | Block Count | Mean Confidence | Empirical Accuracy |
| :--- | :---: | :---: | :---: |
| **[0.0, 0.5)** | 23,748 | 0.1559 | 16.54% |
| **[0.5, 0.6)** | 42 | 0.5556 | 83.33% |
| **[0.6, 0.7)** | 64 | 0.6521 | 93.75% |
| **[0.7, 0.8)** | 114 | 0.7580 | 99.12% |
| **[0.8, 0.9)** | 207 | 0.8565 | 100.00% |
| **[0.9, 1.0)** | 32,287 | 0.9946 | 99.89% |

---

### 3.2 4096-Byte Block Evaluation (7,008 Test Blocks)

#### Point Estimates & 95% Bootstrap Confidence Intervals (1,000 File Resamples)
- **Baseline Heuristic Macro-F1:** $0.2135$ [95% CI: $0.1972, 0.2297$]
- **Tuned Heuristic Macro-F1:**    $0.2215$ [95% CI: $0.2031, 0.2390$]
- **ONNX Model Macro-F1:**         **$0.5242$** [95% CI: $0.4899, 0.5462$]
- **Difference (ONNX - Tuned):**   **$+0.3027$** [95% CI: $+0.2664, +0.3301$]
- **Ship Decision:** `onnx-v1` (Significant improvement verified)

#### Per-Class Metrics Table (4096B)

| Class | Precision | Recall | F1-Score | Support | Reliability Status |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **JPEG** | 0.74 | 0.07 | 0.12 | 340 | Low Reliability (Hint Only) |
| **PNG** | 0.26 | 0.05 | 0.08 | 405 | Low Reliability (Hint Only) |
| **GIF_BMP_RAW** | 1.00 | 0.58 | 0.73 | 413 | High Reliability |
| **PDF** | 0.21 | 0.11 | 0.14 | 370 | Low Reliability (Hint Only) |
| **ZIP_OOXML** | 1.00 | 0.15 | 0.26 | 422 | Low Reliability (Hint Only) |
| **MP4_MP3** | 1.00 | 1.00 | 1.00 | 687 | High Reliability |
| **SQLITE** | 1.00 | 1.00 | 1.00 | 425 | High Reliability |
| **PE_ELF** | 0.21 | 0.06 | 0.09 | 369 | Low Reliability (Hint Only) |
| **OLE2** | 0.17 | 0.08 | 0.11 | 403 | Low Reliability (Hint Only) |
| **TEXT** | 1.00 | 1.00 | 1.00 | 1,457 | High Reliability |
| **CODE_STRUCTURED** | 1.00 | 1.00 | 1.00 | 775 | High Reliability |
| **ENCRYPTED_RANDOM** | 0.16 | 0.79 | 0.27 | 482 | Low Reliability (Hint Only) |
| **ZERO_SPARSE** | 1.00 | 1.00 | 1.00 | 460 | High Reliability |
| **MACRO AVG** | **0.67** | **0.53** | **0.52** | **7,008** | — |

#### Calibration Table (4096B)

| Confidence Bin | Block Count | Mean Confidence | Empirical Accuracy |
| :--- | :---: | :---: | :---: |
| **[0.0, 0.5)** | 2,845 | 0.1630 | 16.27% |
| **[0.5, 0.6)** | 3 | 0.5238 | 33.33% |
| **[0.6, 0.7)** | 11 | 0.6577 | 90.91% |
| **[0.7, 0.8)** | 12 | 0.7561 | 100.00% |
| **[0.8, 0.9)** | 61 | 0.8740 | 100.00% |
| **[0.9, 1.0)** | 4,076 | 0.9969 | 100.00% |

---

## 4. Confusion Matrices (Raw Excerpts)

### 512B Block Confusion Matrix (Rows = True, Columns = Predicted)
```
[[   69    70     0    12     1     0     7    32    68     0     0  2471     0]
 [    8    69     0    18     0     0     4    46    93     0     0  3032     0]
 [    1    19  1887     9     1     0     1    24    37     0     0  1363     0]
 [    5    53     0    94     0     0     9    33    77     0     0  2703     0]
 [    8    64     0    16   490     0     5    33    89     0     0  2712     0]
 [    0     0     0     0     0  5525     0     0     0     0     0     0     0]
 [    6    20     0     1     0     0  3020     6    14     0     0   313    36]
 [    4    50     0    16     1     0     1    46    74     0     0  2807     0]
 [    7    56     0    19     1     0     2    31   122     0     0  3017     0]
 [    0     0     0     0     0     0     0     0     0 11684     0     0     0]
 [    0     0     0     0     0     0     0     0     0     0  6240     0     0]
 [    9    76     0    18     3     0     1    43   112     0     0  3638     0]
 [    0     0     0     0     0     0     0     0     0     0     0     0  3710]]
```

### 4096B Block Confusion Matrix
```
[[  23    3    0   17    0    0    0   12   17    0    0  268    0]
 [   2   19    0   24    0    0    0   12   29    0    0  319    0]
 [   0    7  238   10    0    0    0    5   10    0    0  143    0]
 [   2    3    0   40    0    0    0   11   28    0    0  286    0]
 [   1    9    0   23   64    0    0   15   18    0    0  292    0]
 [   0    0    0    0    0  687    0    0    0    0    0    0    0]
 [   0    0    0    0    0    0  425    0    0    0    0    0    0]
 [   0    8    0   17    0    0    0   22   24    0    0  298    0]
 [   2    7    0   18    0    0    0   12   32    0    0  332    0]
 [   0    0    0    0    0    0    0    0    0 1457    0    0    0]
 [   0    0    0    0    0    0    0    0    0    0  775    0    0]
 [   1   16    0   38    0    0    0   16   30    0    0  381    0]
 [   0    0    0    0    0    0    0    0    0    0    0    0  460]]
```

---

## 5. Performance & Extraction Speed

- **Vectorized Extraction Speed:** $0.39$ ms/block (512B) and $0.51$ ms/block (4096B).
- **Speedup vs Original:** $13 - 17\times$ faster.
- **Prediction Equivalence:** Verified on 305/305 test blocks (`test_ai_classifier_honesty.py`).

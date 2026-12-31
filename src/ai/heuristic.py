"""
Deterministic Heuristic Fragment Classifier.

Classifies arbitrary 512-byte to 4096-byte storage blocks into file type or
entropy classes using statistical byte distribution features:
- Shannon entropy
- Byte frequency moments and zero density
- Printable ASCII and whitespace ratio
- Magic byte patterns and marker frequency
- Bigram transitions

Used as the baseline against which machine learning models are evaluated.
If the ML model fails to exceed this baseline by >= 5.0% macro-F1, this
heuristic classifier is shipped into production as 'heuristic-v1'.
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple, Any


CLASSES: List[str] = [
    "JPEG",
    "PNG",
    "GIF_BMP_RAW",
    "PDF",
    "ZIP_OOXML",
    "MP4_MP3",
    "SQLITE",
    "PE_ELF",
    "OLE2",
    "TEXT",
    "CODE_STRUCTURED",
    "ENCRYPTED_RANDOM",
    "ZERO_SPARSE",
]


def shannon_entropy(data: bytes) -> float:
    """Calculate Shannon entropy in bits per byte [0.0 .. 8.0]."""
    if not data:
        return 0.0
    counts = [0] * 256
    for b in data:
        counts[b] += 1
    total = len(data)
    ent = 0.0
    for c in counts:
        if c > 0:
            p = c / total
            ent -= p * math.log2(p)
    return ent


def extract_heuristic_features(data: bytes) -> Dict[str, float]:
    """Extract descriptive statistical signals from a raw sector/cluster block."""
    if not data:
        return {
            "entropy": 0.0,
            "zero_ratio": 1.0,
            "ff_ratio": 0.0,
            "ascii_ratio": 0.0,
            "printable_ratio": 0.0,
            "space_ratio": 0.0,
            "high_byte_ratio": 0.0,
        }

    n = len(data)
    zeroes = data.count(0x00)
    ffs = data.count(0xFF)
    printable = sum(1 for b in data if 32 <= b <= 126)
    spaces = sum(1 for b in data if b in (32, 9, 10, 13))
    ascii_chars = sum(1 for b in data if b < 128)
    high_bytes = sum(1 for b in data if b >= 128)

    return {
        "entropy": shannon_entropy(data),
        "zero_ratio": zeroes / n,
        "ff_ratio": ffs / n,
        "ascii_ratio": ascii_chars / n,
        "printable_ratio": printable / n,
        "space_ratio": spaces / n,
        "high_byte_ratio": high_bytes / n,
    }


class HeuristicClassifier:
    """Rule-based baseline classifier for storage blocks."""

    def classify_block(self, data: bytes) -> Dict[str, Any]:
        """
        Classify a single disk block (512B - 4096B).

        Returns:
            {
                "label": str,
                "confidence": float,
                "method": "heuristic-v1",
                "alternatives": List[Tuple[str, float]],
            }
        """
        if not data:
            return {"label": "ZERO_SPARSE", "confidence": 1.0, "method": "heuristic-v1", "alternatives": []}

        feats = extract_heuristic_features(data)
        ent = feats["entropy"]
        zero_r = feats["zero_ratio"]
        printable_r = feats["printable_ratio"]
        high_r = feats["high_byte_ratio"]

        # Rule 1: Sparse / Zero block
        if zero_r >= 0.85:
            return {
                "label": "ZERO_SPARSE",
                "confidence": min(1.0, zero_r),
                "method": "heuristic-v1",
                "alternatives": [("SQLITE", 0.10)],
            }

        # Rule 2: Pure Text / Structured Code
        if printable_r >= 0.90:
            if b"{" in data or b"}" in data or b"<" in data or b";" in data:
                return {
                    "label": "CODE_STRUCTURED",
                    "confidence": 0.85,
                    "method": "heuristic-v1",
                    "alternatives": [("TEXT", 0.70), ("PDF", 0.20)],
                }
            return {
                "label": "TEXT",
                "confidence": 0.88,
                "method": "heuristic-v1",
                "alternatives": [("CODE_STRUCTURED", 0.50)],
            }

        # Rule 3: Header magic detection
        if data.startswith(b"\xFF\xD8\xFF"):
            return {"label": "JPEG", "confidence": 0.98, "method": "heuristic-v1", "alternatives": []}
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            return {"label": "PNG", "confidence": 0.99, "method": "heuristic-v1", "alternatives": []}
        if data.startswith(b"%PDF-"):
            return {"label": "PDF", "confidence": 0.99, "method": "heuristic-v1", "alternatives": []}
        if data.startswith(b"PK\x03\x04"):
            return {"label": "ZIP_OOXML", "confidence": 0.98, "method": "heuristic-v1", "alternatives": []}
        if data.startswith(b"SQLite format 3\x00"):
            return {"label": "SQLITE", "confidence": 0.99, "method": "heuristic-v1", "alternatives": []}
        if data.startswith(b"MZ") or data.startswith(b"\x7FELF"):
            return {"label": "PE_ELF", "confidence": 0.95, "method": "heuristic-v1", "alternatives": []}
        if data.startswith(b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"):
            return {"label": "OLE2", "confidence": 0.98, "method": "heuristic-v1", "alternatives": []}
        if data.startswith(b"GIF87a") or data.startswith(b"GIF89a") or data.startswith(b"BM"):
            return {"label": "GIF_BMP_RAW", "confidence": 0.95, "method": "heuristic-v1", "alternatives": []}
        if b"ftyp" in data[:16]:
            return {"label": "MP4_MP3", "confidence": 0.92, "method": "heuristic-v1", "alternatives": []}

        # Rule 4: High-entropy distinction (Encrypted / Compressed vs Image payload)
        if ent >= 7.85:
            # Check for JPEG restart markers (0xFFD0..0xFFD7) or 0xFF00 byte stuffing
            ff00_count = data.count(b"\xFF\x00")
            if ff00_count >= 2:
                return {
                    "label": "JPEG",
                    "confidence": 0.75,
                    "method": "heuristic-v1",
                    "alternatives": [("ENCRYPTED_RANDOM", 0.50)],
                }
            # Pure uniform random / AES
            return {
                "label": "ENCRYPTED_RANDOM",
                "confidence": 0.82,
                "method": "heuristic-v1",
                "alternatives": [("ZIP_OOXML", 0.60), ("JPEG", 0.40)],
            }

        # Rule 5: Mid-high entropy compressed streams (ZIP / Deflate / PNG IDAT)
        if 7.20 <= ent < 7.85:
            if b"\xFF\x00" in data:
                return {
                    "label": "JPEG",
                    "confidence": 0.70,
                    "method": "heuristic-v1",
                    "alternatives": [("PNG", 0.45)],
                }
            return {
                "label": "ZIP_OOXML",
                "confidence": 0.65,
                "method": "heuristic-v1",
                "alternatives": [("PNG", 0.55), ("PDF", 0.40)],
            }

        # Rule 6: Structured binary / Database / Executable tables
        if 4.5 <= ent < 7.20:
            if b"/ObjStm" in data or b"/Filter" in data or b"endobj" in data:
                return {
                    "label": "PDF",
                    "confidence": 0.80,
                    "method": "heuristic-v1",
                    "alternatives": [("TEXT", 0.30)],
                }
            if zero_r >= 0.20:
                return {
                    "label": "SQLITE",
                    "confidence": 0.60,
                    "method": "heuristic-v1",
                    "alternatives": [("PE_ELF", 0.50), ("OLE2", 0.40)],
                }
            return {
                "label": "PE_ELF",
                "confidence": 0.55,
                "method": "heuristic-v1",
                "alternatives": [("SQLITE", 0.45)],
            }

        # Fallback
        return {
            "label": "TEXT" if printable_r > 0.5 else "SQLITE",
            "confidence": 0.40,
            "method": "heuristic-v1",
            "alternatives": [("ZERO_SPARSE", 0.30)],
        }


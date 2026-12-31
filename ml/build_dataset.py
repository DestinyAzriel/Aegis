"""
Corpus and Feature Extraction Pipeline for Storage Fragment Classification.

Extracts fixed-size sector/cluster blocks (512 bytes and 4096 bytes) from synthetic
and real file samples across 13 distinct classes.

NON-NEGOTIABLE LEAKAGE PREVENTION:
Splitting is performed STRICTLY FILE-WISE (by whole origin files, NOT by blocks).
All blocks from a given file belong exclusively to Train (70%), Validation (15%),
or Test (15%). Blocks from the same file never cross split boundaries.
"""

from __future__ import annotations

import os
import sys
import json
import random
from pathlib import Path

# Ensure project root is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
from typing import List, Dict, Tuple, Any

from tests.fixtures.make_carve_images import (
    generate_sample_jpeg,
    generate_sample_png,
    generate_sample_gif,
    generate_sample_pdf,
    generate_sample_zip,
    generate_sample_sqlite,
    generate_sample_riff,
    generate_sample_mp3,
    generate_sample_gzip,
)
from src.ai.features import extract_features
from src.ai.heuristic import CLASSES


def extract_vector(block: bytes) -> List[float]:
    """Convert extract_features dict to deterministic float vector."""
    d = extract_features(block)
    # Sort keys for deterministic alignment
    return [float(d[k]) for k in sorted(d.keys())]


OUTPUT_DIR = Path("d:/Aegis Al first data recovery system/ml/data")


def create_synthetic_files() -> Dict[str, List[bytes]]:
    """Generate multiple independent files for each class."""
    files_by_class: Dict[str, List[bytes]] = {cls_name: [] for cls_name in CLASSES}
    rnd = random.Random(1337)

    # 1. JPEG (20 files)
    for i in range(20):
        w = 32 + (i % 8) * 16
        h = 32 + (i % 5) * 16
        files_by_class["JPEG"].append(generate_sample_jpeg(w, h))

    # 2. PNG (20 files)
    for i in range(20):
        w = 24 + (i % 6) * 12
        h = 24 + (i % 4) * 12
        files_by_class["PNG"].append(generate_sample_png(w, h))

    # 3. GIF_BMP_RAW (20 files)
    for i in range(10):
        files_by_class["GIF_BMP_RAW"].append(generate_sample_gif(16 + i, 16 + i))
    for i in range(10):
        # BMP raw
        header = b"BM" + (54 + 64 * 64 * 3).to_bytes(4, "little") + b"\x00\x00\x00\x00\x36\x00\x00\x00"
        dib = (40).to_bytes(4, "little") + (64).to_bytes(4, "little") + (64).to_bytes(4, "little") + b"\x01\x00\x18\x00" + b"\x00" * 24
        pixels = bytes([(i * 17 + p) % 256 for p in range(64 * 64 * 3)])
        files_by_class["GIF_BMP_RAW"].append(header + dib + pixels)

    # 4. PDF (20 files)
    for i in range(20):
        files_by_class["PDF"].append(generate_sample_pdf())

    # 5. ZIP_OOXML (20 files)
    for i in range(10):
        files_by_class["ZIP_OOXML"].append(generate_sample_zip(f"doc_{i}.txt", f"Text contents for zip member {i} ".encode("utf-8") * 20))
    for i in range(10):
        files_by_class["ZIP_OOXML"].append(generate_sample_gzip(f"Gzip data member payload {i} ".encode("utf-8") * 30))

    # 6. MP4_MP3 (20 files)
    for i in range(10):
        files_by_class["MP4_MP3"].append(generate_sample_riff(128 + i * 32))
    for i in range(10):
        files_by_class["MP4_MP3"].append(generate_sample_mp3(4 + i % 4))

    # 7. SQLITE (20 files)
    for i in range(20):
        files_by_class["SQLITE"].append(generate_sample_sqlite())

    # 8. PE_ELF (20 files)
    for i in range(10):
        # Synthetic PE
        dos_hdr = b"MZ" + b"\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xFF\xFF" + b"\x00" * 46 + b"\x80\x00\x00\x00"
        dos_stub = b"This program cannot be run in DOS mode.\r\r\n$" + b"\x00" * 23
        pe_sig = b"PE\x00\x00\x4C\x01\x03\x00" + rnd.randbytes(1024)
        files_by_class["PE_ELF"].append(dos_hdr + dos_stub + pe_sig)
    for i in range(10):
        # Synthetic ELF
        elf_hdr = b"\x7FELF\x02\x01\x01\x00" + b"\x00" * 8 + b"\x02\x00\x3E\x00\x01\x00\x00\x00" + rnd.randbytes(1024)
        files_by_class["PE_ELF"].append(elf_hdr)

    # 9. OLE2 (20 files)
    for i in range(20):
        ole_hdr = b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1" + b"\x00" * 16 + b"\x3E\x00\x03\x00\xFE\xFF\x09\x00\x06\x00\x00\x00" + rnd.randbytes(2048)
        files_by_class["OLE2"].append(ole_hdr)

    # 10. TEXT (20 files)
    for i in range(20):
        sentences = [
            "Forensic data recovery requires strict adherence to immutable chain-of-custody protocols.",
            "Digital artifacts must be hashed with cryptographic algorithms including SHA-256 and BLAKE3.",
            "Filesystem metadata contains timestamps, permissions, and directory linkage structures.",
            "All disk blocks are acquired in read-only mode to prevent write contamination.",
        ]
        text_content = "\n".join(rnd.choices(sentences, k=30) + [f"Specimen index #{i}"])
        files_by_class["TEXT"].append(text_content.encode("utf-8"))

    # 11. CODE_STRUCTURED (20 files)
    for i in range(20):
        code_snip = f"""
        function calculateChecksum_{i}(buffer) {{
            let crc = 0xFFFFFFFF;
            for (let i = 0; i < buffer.length; i++) {{
                crc = (crc >>> 8) ^ table[(crc ^ buffer[i]) & 0xFF];
            }}
            return (crc ^ (-1)) >>> 0;
        }}
        const config_{i} = {{ "port": 8080, "host": "127.0.0.1", "debug": true, "items": [{i}, 2, 3] }};
        class SessionHandler_{i} {{
            constructor(id) {{ this.id = id; this.active = true; }}
        }}
        """ * 5
        files_by_class["CODE_STRUCTURED"].append(code_snip.encode("utf-8"))

    # 12. ENCRYPTED_RANDOM (20 files)
    for i in range(20):
        files_by_class["ENCRYPTED_RANDOM"].append(rnd.randbytes(4096 + i * 256))

    # 13. ZERO_SPARSE (20 files)
    for i in range(20):
        files_by_class["ZERO_SPARSE"].append(bytes([0x00] * (4096 + i * 512)))

    return files_by_class


def slice_blocks_from_file(data: bytes, block_size: int = 512) -> List[bytes]:
    """Slice file into non-overlapping blocks of specified size."""
    blocks: List[bytes] = []
    for off in range(0, len(data), block_size):
        chunk = data[off:off + block_size]
        if len(chunk) == block_size:
            blocks.append(chunk)
    return blocks


def build_and_save_dataset():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    files_by_class = create_synthetic_files()

    train_X: List[List[float]] = []
    train_y: List[int] = []

    val_X: List[List[float]] = []
    val_y: List[int] = []

    test_X: List[List[float]] = []
    test_y: List[int] = []

    # Store raw test blocks for heuristic evaluation
    test_blocks: List[Tuple[bytes, int]] = []

    for cls_idx, cls_name in enumerate(CLASSES):
        files = files_by_class[cls_name]
        n_files = len(files)
        # 70% train (first 14), 15% val (next 3), 15% test (last 3)
        n_train = int(n_files * 0.70)
        n_val = int(n_files * 0.15)

        train_files = files[:n_train]
        val_files = files[n_train:n_train + n_val]
        test_files = files[n_train + n_val:]

        for f in train_files:
            for blk in slice_blocks_from_file(f, 512):
                train_X.append(extract_vector(blk))
                train_y.append(cls_idx)

        for f in val_files:
            for blk in slice_blocks_from_file(f, 512):
                val_X.append(extract_vector(blk))
                val_y.append(cls_idx)

        for f in test_files:
            for blk in slice_blocks_from_file(f, 512):
                test_X.append(extract_vector(blk))
                test_y.append(cls_idx)
                test_blocks.append((blk, cls_idx))

    print(f"Dataset extracted: Train={len(train_X)} blocks, Val={len(val_X)} blocks, Test={len(test_X)} blocks.")

    # Save test raw blocks for raw byte heuristic evaluation
    with open(OUTPUT_DIR / "test_raw_blocks.json", "w") as f:
        # store hex representations
        json.dump([{"hex": blk.hex(), "label": lbl} for blk, lbl in test_blocks], f)

    np.savez_compressed(
        OUTPUT_DIR / "dataset.npz",
        train_X=np.array(train_X, dtype=np.float32),
        train_y=np.array(train_y, dtype=np.int64),
        val_X=np.array(val_X, dtype=np.float32),
        val_y=np.array(val_y, dtype=np.int64),
        test_X=np.array(test_X, dtype=np.float32),
        test_y=np.array(test_y, dtype=np.int64),
    )

    with open(OUTPUT_DIR / "classes.json", "w") as f:
        json.dump(CLASSES, f, indent=2)

    print("Dataset saved successfully to ml/data/dataset.npz")


if __name__ == "__main__":
    build_and_save_dataset()

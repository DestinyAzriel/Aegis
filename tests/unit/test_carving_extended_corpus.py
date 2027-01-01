"""Full-engine corpus benchmark for the 9 extended carving formats.

Builds a synthetic disk image containing multiple specimens of:
``TIFF_LE``, ``TIFF_BE``, ``PSD``, ``ICO``, ``FLAC``, ``OGG``, ``MKV_WEBM``,
``RTF``, ``BZIP2``, and ``XZ`` plus decoy/noise headers. Runs the real
``CarvingEngine.carve(mode=CarvingMode.FULL_DISK)`` via ``open_media()`` and
prints exact recall, precision, and exact-length match rate per format.
"""

from __future__ import annotations

import bz2
import hashlib
import lzma
import os
import struct
import zlib
from pathlib import Path
from typing import Dict, List, Tuple

from src.core.carving.engine import CarvingEngine
from src.core.carving.unallocated_map import CarvingMode
from src.core.media.factory import open_media


def _make_tiff(endian: str, seed: int) -> bytes:
    magic = b"II\x2a\x00" if endian == "<" else b"MM\x00\x2a"
    entries = 2 + (seed % 3)
    buf = bytearray(magic)
    buf.extend(struct.pack(endian + "I", 8))
    buf.extend(struct.pack(endian + "H", entries))
    for i in range(entries):
        buf.extend(struct.pack(endian + "HHII", 0x0100 + i, 4, 1, 64 + seed))
    buf.extend(struct.pack(endian + "I", 0))
    return bytes(buf)


def _make_psd(seed: int) -> bytes:
    w = 4 + (seed % 4)
    h = 4 + (seed % 3)
    header = b"8BPS" + struct.pack(">H", 1) + (b"\x00" * 6) + struct.pack(">HIIHH", 3, h, w, 8, 3)
    sections = struct.pack(">III", 0, 0, 0)
    img_data = struct.pack(">H", 0) + (bytes([0x40 + (seed % 100)]) * (w * h * 3))
    return header + sections + img_data


def _make_ico(seed: int) -> bytes:
    count = 1 + (seed % 2)
    dir_end = 6 + count * 16
    header = bytearray(b"\x00\x00\x01\x00" + struct.pack("<H", count))
    payloads: List[bytes] = []
    cur_off = dir_end
    for i in range(count):
        sz = 40 + i * 8 + (seed % 4) * 4
        header.extend(struct.pack("<BBBBHHII", 16, 16, 0, 0, 1, 32, sz, cur_off))
        payloads.append(b"\x28" + bytes([seed & 0xFF]) * (sz - 1))
        cur_off += sz
    return bytes(header) + b"".join(payloads)


def _make_flac(seed: int) -> bytes:
    si = bytearray(34)
    sr = [44100, 48000, 96000][seed % 3]
    packed = (sr << 44) | (1 << 41) | (15 << 36)
    struct.pack_into(">Q", si, 10, packed)
    return b"fLaC" + bytes([0x80, 0x00, 0x00, 34]) + bytes(si)


def _make_ogg(seed: int) -> bytes:
    payload = f"OpusHead_{seed:04d}".encode("ascii")
    hdr = b"OggS" + bytes([0, 0x06]) + (b"\x00" * 20) + bytes([1, len(payload)])
    return hdr + payload


def _make_rtf(seed: int) -> bytes:
    return f"{{\\rtf1\\ansi Document #{seed} {{\\b bold text}} end}}".encode("ascii")


def _make_bzip2(seed: int) -> bytes:
    payload = (f"AegisRecover real bzip2 stream specimen #{seed} " * 40).encode("ascii")
    return bz2.compress(payload, compresslevel=1 + (seed % 9))


def _make_xz(seed: int) -> bytes:
    payload = (f"AegisRecover real xz stream specimen #{seed} " * 40).encode("ascii")
    return lzma.compress(payload, format=lzma.FORMAT_XZ)


def _make_mkv(seed: int) -> bytes:
    doc = b"matroska" if seed % 2 == 0 else b"webm"
    # Valid EBML Header element (ID 0x1A45DFA3, VINT length, DocType element 0x4282)
    doctype_el = b"\x42\x82" + bytes([0x80 | len(doc)]) + doc
    ebml_body = b"\x42\x86\x81\x01" + doctype_el
    ebml_header = b"\x1A\x45\xDF\xA3" + bytes([0x80 | len(ebml_body)]) + ebml_body
    # Valid top-level Segment element (ID 0x18538067, known VINT length)
    seg_payload = (f"ClusterData_{seed:04d}" * 4).encode("ascii")
    segment = b"\x18\x53\x80\x67" + bytes([0x80 | len(seg_payload)]) + seg_payload
    return ebml_header + segment


def test_extended_formats_full_engine_corpus_recall(tmp_path: Path):
    """Embed 10 specimens of each new format + decoys and measure CarvingEngine recall."""
    img_path = tmp_path / f"extended_corpus_{os.getpid()}.img"
    sector = 512
    # 12 MB zeroed image with sector-aligned specimens spaced 64 KB apart
    total_size = 12 * 1024 * 1024
    buf = bytearray(total_size)

    factories = [
        ("TIFF_LE", lambda s: _make_tiff("<", s), True),
        ("TIFF_BE", lambda s: _make_tiff(">", s), True),
        ("PSD", _make_psd, True),
        ("ICO", _make_ico, True),
        ("FLAC", _make_flac, True),
        ("OGG", _make_ogg, True),
        ("RTF", _make_rtf, True),
        ("BZIP2", _make_bzip2, True),
        ("XZ", _make_xz, True),
        ("MKV_WEBM", _make_mkv, True),
    ]

    truth: List[Tuple[str, int, bytes, bool]] = []
    cur_off = 64 * 1024
    for fmt, builder, exact_len_expected in factories:
        for seed in range(10):
            payload = builder(seed)
            buf[cur_off : cur_off + len(payload)] = payload
            truth.append((fmt, cur_off, payload, exact_len_expected))
            cur_off += 64 * 1024

    # Plant decoys that share magic bytes but fail structural validation
    decoys = [
        b"II\x2a\x00\x00\x00\x00\x00NOISE",
        b"8BPS\x00\x09" + b"\x00" * 40,
        b"fLaC" + b"\xFF" * 48,
        b"OggS" + b"\x00" * 40,
        b"\xFD7zXZ\x00\x00\x01\xDE\xAD\xBE\xEF",
        b"BZh0\x31\x41\x59\x26\x53\x59",
        b"\x1A\x45\xDF\xA3" + b"\x00" * 40,
        b"\x00\x00\x01\x00\x00\x00" + b"\x00" * 24,
    ]
    for d in decoys:
        buf[cur_off : cur_off + len(d)] = d
        cur_off += 64 * 1024

    img_path.write_bytes(bytes(buf))

    with open_media(str(img_path)) as media:
        engine = CarvingEngine(media, chunk_size=128 * 1024)
        carved = list(engine.carve(mode=CarvingMode.FULL_DISK))

    valid_carved = [a for a in carved if a.is_complete and not a.is_corrupted]
    carved_by_offset = {a.offset: a for a in valid_carved}
    truth_offsets = {off for _, off, _, _ in truth}

    per_format: Dict[str, Dict[str, int]] = {}
    for fmt, off, payload, exact_len_expected in truth:
        stats = per_format.setdefault(fmt, {"truth": 0, "found": 0, "exact_len": 0, "sha_match": 0})
        stats["truth"] += 1
        art = carved_by_offset.get(off)
        if art is not None:
            stats["found"] += 1
            if exact_len_expected:
                if art.size == len(payload):
                    stats["exact_len"] += 1
                if art.sha256 == hashlib.sha256(payload).hexdigest():
                    stats["sha_match"] += 1

    print("\n--- Extended Formats Full-Engine Corpus Results ---")
    for fmt, stats in per_format.items():
        print(
            f"  {fmt:10s}: found={stats['found']}/{stats['truth']} | "
            f"exact_len={stats['exact_len']}/{stats['truth']} | "
            f"sha_match={stats['sha_match']}/{stats['truth']}"
        )

    false_positives = [a for a in valid_carved if a.offset not in truth_offsets]
    print(f"  False positives on decoys/padding: {len(false_positives)}")

    assert len(false_positives) == 0, f"Unexpected false positives: {[a.to_dict() for a in false_positives]}"

    for fmt, _builder, exact_len_expected in factories:
        stats = per_format[fmt]
        assert stats["found"] == stats["truth"], f"{fmt}: recall {stats['found']}/{stats['truth']}"
        if exact_len_expected:
            assert stats["exact_len"] == stats["truth"], f"{fmt}: exact_len {stats['exact_len']}/{stats['truth']}"
            assert stats["sha_match"] == stats["truth"], f"{fmt}: sha_match {stats['sha_match']}/{stats['truth']}"

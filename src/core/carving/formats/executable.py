"""
Executable validators (PE / Windows EXE/DLL and ELF / Linux binaries).
Validates DOS headers, PE signature pointers, COFF section tables, and ELF header structures.
"""

import struct
from typing import Optional, Dict, Any
from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia


def validate_pe(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 500 * 1024 * 1024,
) -> ValidationResult:
    """
    Validate PE (Portable Executable - Windows EXE/DLL) header and calculate exact length.
    Strictly prevents false positives from short 'MZ' magic bytes.
    """
    if len(header_data) < 64 or header_data[:2] != b"MZ":
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid PE: Missing 'MZ' DOS header",
        )

    # Offset to PE header is at 0x3C in DOS header
    e_lfanew = struct.unpack("<I", header_data[0x3C:0x40])[0]

    # Strictest check: e_lfanew must be reasonably bounded (typically 0x80 - 0x400)
    if e_lfanew < 64 or e_lfanew > 4096:
        return ValidationResult(
            score=0.05,
            complete=False,
            truncated=False,
            reason=f"False positive MZ: Invalid e_lfanew pointer (0x{e_lfanew:X})",
        )

    buf = bytearray(header_data)
    needed = e_lfanew + 264
    if len(buf) < needed:
        if media:
            extra = media.read_at(media_offset + len(buf), needed - len(buf))
            buf.extend(extra)
        else:
            return ValidationResult(
                score=0.2,
                complete=False,
                truncated=True,
                reason="Truncated DOS stub: cannot reach PE header",
            )

    if len(buf) < e_lfanew + 24 or buf[e_lfanew : e_lfanew + 4] != b"PE\x00\x00":
        return ValidationResult(
            score=0.1,
            complete=False,
            truncated=False,
            reason="False positive MZ: Missing 'PE\\0\\0' signature at e_lfanew",
        )

    # COFF File Header (20 bytes following 'PE\0\0')
    coff_offset = e_lfanew + 4
    machine, num_sections, _, _, _, size_of_opt, charact = struct.unpack(
        "<HHIIIHH", buf[coff_offset : coff_offset + 20]
    )

    if num_sections == 0 or num_sections > 96:
        return ValidationResult(
            score=0.2,
            complete=False,
            truncated=False,
            reason=f"Corrupted PE: Abnormal section count {num_sections}",
        )

    # Optional Header and Section Table
    opt_header_offset = coff_offset + 20
    section_table_offset = opt_header_offset + size_of_opt
    section_table_size = num_sections * 40

    total_header_needed = section_table_offset + section_table_size
    if len(buf) < total_header_needed:
        if media:
            extra = media.read_at(media_offset + len(buf), total_header_needed - len(buf))
            buf.extend(extra)

    max_raw_end = total_header_needed
    sections = []
    pos = section_table_offset

    for _ in range(num_sections):
        if pos + 40 > len(buf):
            break
        sec_name = buf[pos : pos + 8].rstrip(b"\x00").decode("ascii", errors="ignore")
        vsize, vaddr, raw_size, raw_ptr = struct.unpack("<IIII", buf[pos + 8 : pos + 24])
        raw_end = raw_ptr + raw_size
        if raw_end > max_raw_end and raw_end <= max_size:
            max_raw_end = raw_end
        sections.append(sec_name)
        pos += 40

    metadata: Dict[str, Any] = {
        "machine": f"0x{machine:04X}",
        "sections": sections,
        "section_count": num_sections,
        "calculated_size": max_raw_end,
    }

    return ValidationResult(
        score=0.98,
        complete=True,
        truncated=False,
        reason=f"Valid PE executable ({num_sections} sections: {', '.join(sections[:4])}, {max_raw_end} bytes)",
        detected_length=max_raw_end,
        metadata=metadata,
    )


def validate_elf(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 500 * 1024 * 1024,
) -> ValidationResult:
    """Validate ELF (Linux/Unix executable or object) binary structure."""
    if len(header_data) < 52 or not header_data.startswith(b"\x7FELF"):
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid ELF: Missing '\\x7FELF' signature",
        )

    elf_class = header_data[4]    # 1 = 32-bit, 2 = 64-bit
    data_enc = header_data[5]     # 1 = Little-endian, 2 = Big-endian
    endian = "<" if data_enc == 1 else ">"

    if elf_class not in (1, 2) or data_enc not in (1, 2):
        return ValidationResult(
            score=0.2,
            complete=False,
            truncated=False,
            reason=f"Corrupted ELF: Invalid class ({elf_class}) or endian ({data_enc})",
        )

    if elf_class == 1:  # 32-bit
        shoff, = struct.unpack(f"{endian}I", header_data[32:36])
        shentsize, shnum = struct.unpack(f"{endian}HH", header_data[46:50])
    else:  # 64-bit
        shoff, = struct.unpack(f"{endian}Q", header_data[40:48])
        shentsize, shnum = struct.unpack(f"{endian}HH", header_data[58:62])

    total_size = shoff + (shentsize * shnum) if (shoff > 0 and shnum > 0) else len(header_data)
    total_size = min(total_size, max_size)

    metadata: Dict[str, Any] = {
        "is_64bit": (elf_class == 2),
        "little_endian": (data_enc == 1),
        "section_count": shnum,
        "calculated_size": total_size,
    }

    return ValidationResult(
        score=0.96,
        complete=True,
        truncated=False,
        reason=f"Valid ELF {'64-bit' if elf_class == 2 else '32-bit'} binary ({total_size} bytes)",
        detected_length=total_size,
        metadata=metadata,
    )


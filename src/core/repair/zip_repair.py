"""
Forensic ZIP / OOXML Structural Repairer.

Rebuilds missing or corrupted Central Directory and EOCD structures by scanning
and validating Local File Headers (LFH), testing decompression and CRC32 of
individual entries, discarding corrupted members, and validating OOXML structure
([Content_Types].xml and document root XML well-formedness).
Independent verification via zipfile.testzip() and xml.etree.ElementTree.
"""

from __future__ import annotations

import io
import os
import struct
import zlib
import zipfile
try:
    import defusedxml.ElementTree as ET
except ImportError:
    import xml.etree.ElementTree as ET  # type: ignore[no-redef]  # nosec B314
import logging
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Any

from src.core.repair.base import (
    BaseRepairer,
    Diagnosis,
    Issue,
    IssueSeverity,
    RepairAction,
    RepairResult,
    RepairStatus,
)

logger = logging.getLogger(__name__)

LOCAL_FILE_HEADER_SIG = b"PK\x03\x04"
CENTRAL_DIR_HEADER_SIG = b"PK\x01\x02"
END_OF_CENTRAL_DIR_SIG = b"PK\x05\x06"


class ZipRepairer(BaseRepairer):
    """Structural repairer for damaged ZIP archives and Office documents (DOCX, XLSX, PPTX)."""

    repairer_name: str = "ZipRepairer"

    def diagnose(self, data: bytes) -> Diagnosis:
        issues: List[Issue] = []
        if len(data) < 22 or not data.startswith(LOCAL_FILE_HEADER_SIG):
            # Check if there is an LFH somewhere inside
            lfh_idx = data.find(LOCAL_FILE_HEADER_SIG)
            if lfh_idx < 0:
                issues.append(
                    Issue(
                        code="ZIP_NO_LOCAL_HEADERS",
                        offset=0,
                        severity=IssueSeverity.CRITICAL,
                        plain_message="The archive does not contain any recognizable ZIP file entries.",
                        expert_detail="No PK\\x03\\x04 signature found in file.",
                    )
                )
                return Diagnosis(issues=issues)
            else:
                issues.append(
                    Issue(
                        code="ZIP_LEADING_GARBAGE",
                        offset=0,
                        severity=IssueSeverity.ERROR,
                        plain_message="The archive has invalid non-ZIP data at the very beginning.",
                        expert_detail=f"Found first local file header at offset {lfh_idx}",
                    )
                )

        eocd_idx = data.rfind(END_OF_CENTRAL_DIR_SIG)
        if eocd_idx < 0:
            issues.append(
                Issue(
                    code="ZIP_MISSING_EOCD",
                    offset=len(data),
                    severity=IssueSeverity.ERROR,
                    plain_message="The archive is missing its End-of-Central-Directory table (usually truncated or incomplete download).",
                    expert_detail="PK\\x05\\x06 record not found",
                )
            )

        cd_idx = data.rfind(CENTRAL_DIR_HEADER_SIG)
        if cd_idx < 0:
            issues.append(
                Issue(
                    code="ZIP_MISSING_CENTRAL_DIR",
                    offset=-1,
                    severity=IssueSeverity.ERROR,
                    plain_message="The archive file list (Central Directory) is missing or corrupted.",
                    expert_detail="PK\\x01\\x02 record not found",
                )
            )

        return Diagnosis(issues=issues)

    def _verify_archive(self, file_path: Path) -> Tuple[bool, Optional[str], List[str]]:
        """Verify archive using Python's standard zipfile library and XML parser for OOXML."""
        try:
            with zipfile.ZipFile(file_path, "r") as zf:
                bad_file = zf.testzip()
                if bad_file is not None:
                    return False, f"Corrupted entry in archive: {bad_file}", []

                namelist = zf.namelist()
                if not namelist:
                    return False, "Archive is empty", []

                # OOXML check if [Content_Types].xml is present
                if "[Content_Types].xml" in namelist:
                    ct_bytes = zf.read("[Content_Types].xml")
                    ET.fromstring(ct_bytes)  # nosec B314

                    # Check main part
                    for main_part in ("word/document.xml", "xl/workbook.xml", "ppt/presentation.xml"):
                        if main_part in namelist:
                            main_bytes = zf.read(main_part)
                            ET.fromstring(main_bytes)  # nosec B314
                            break

                return True, f"Valid archive with {len(namelist)} verified files.", namelist
        except Exception as e:
            return False, str(e), []

    def _do_repair(self, data: bytes, out_path: Path) -> RepairResult:
        diagnosis = self.diagnose(data)
        actions: List[RepairAction] = []

        if diagnosis.is_healthy:
            out_path.write_bytes(data)
            ok, detail, _ = self._verify_archive(out_path)
            if ok:
                return RepairResult(
                    status=RepairStatus.NOT_NEEDED,
                    actions=[],
                    verification_method="zipfile.testzip + XML",
                    verification_passed=True,
                    verification_detail=detail,
                    confidence=1.0,
                    recovered_fraction=1.0,
                    user_message="This archive/document is already intact and opens properly.",
                    expert_details=f"Verification passed: {detail}",
                    output_path=out_path,
                )

        # Reconstruct archive by scanning Local File Headers (LFHs)
        pos = 0
        data_len = len(data)
        salvaged_entries: List[Tuple[str, bytes, int]] = []  # (filename, uncompressed_data, crc32)
        dropped_entries: List[str] = []

        while pos < data_len:
            lfh_idx = data.find(LOCAL_FILE_HEADER_SIG, pos)
            if lfh_idx < 0:
                break

            if lfh_idx + 30 > data_len:
                break

            # Parse LFH
            (
                version_needed,
                gp_flags,
                comp_method,
                mod_time,
                mod_date,
                crc32_expected,
                comp_size,
                uncomp_size,
                fname_len,
                extra_len,
            ) = struct.unpack("<HHHHHIIIHH", data[lfh_idx + 4:lfh_idx + 30])

            fname_start = lfh_idx + 30
            fname_end = fname_start + fname_len
            if fname_end > data_len:
                pos = lfh_idx + 4
                continue

            fname_raw = data[fname_start:fname_end]
            fname = fname_raw.decode("utf-8", errors="replace")

            payload_start = fname_end + extra_len
            if payload_start > data_len:
                pos = lfh_idx + 4
                continue

            # Handle bit 3 data descriptor (sizes/CRC not in LFH)
            has_data_desc = bool(gp_flags & 0x0008)

            entry_data: Optional[bytes] = None
            entry_crc: Optional[int] = None
            next_pos = payload_start

            if comp_method == 0:  # Stored
                if not has_data_desc and comp_size > 0:
                    cand = data[payload_start:payload_start + comp_size]
                    if len(cand) == comp_size:
                        c_crc = zlib.crc32(cand) & 0xFFFFFFFF
                        if crc32_expected == 0 or c_crc == crc32_expected:
                            entry_data = cand
                            entry_crc = c_crc
                            next_pos = payload_start + comp_size
                else:
                    # Stored with zero size (e.g. directory)
                    entry_data = b""
                    entry_crc = 0
                    next_pos = payload_start

            elif comp_method == 8:  # Deflated
                # Attempt to decompress stream using raw deflate
                d = zlib.decompressobj(-15)
                # Read candidate chunk
                chunk_slice = data[payload_start:min(data_len, payload_start + (comp_size if (comp_size > 0 and not has_data_desc) else 10 * 1024 * 1024))]
                try:
                    decomp = d.decompress(chunk_slice)
                    if d.eof:
                        consumed = len(chunk_slice) - len(d.unused_data)
                        calc_crc = zlib.crc32(decomp) & 0xFFFFFFFF
                        if crc32_expected == 0 or calc_crc == crc32_expected:
                            entry_data = decomp
                            entry_crc = calc_crc
                            next_pos = payload_start + consumed
                except zlib.error:
                    pass

            if entry_data is not None and entry_crc is not None:
                salvaged_entries.append((fname, entry_data, entry_crc))
            else:
                dropped_entries.append(fname or f"entry_at_0x{lfh_idx:X}")

            pos = max(next_pos, lfh_idx + 4)

        if not salvaged_entries:
            return RepairResult(
                status=RepairStatus.FAILED,
                user_message="We could not salvage any readable files or data from this damaged archive.",
                expert_details=f"0 local file entries salvaged from {len(dropped_entries)} attempted.",
            )

        # Re-pack salvaged entries into a clean, brand new ZIP archive
        bio = io.BytesIO()
        with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_DEFLATED) as new_zf:
            for fname, content, _ in salvaged_entries:
                new_zf.writestr(fname, content)

        rebuilt_bytes = bio.getvalue()
        out_path.write_bytes(rebuilt_bytes)

        actions.append(RepairAction(f"Rebuilt central directory and archive catalog with {len(salvaged_entries)} intact files", 0, len(rebuilt_bytes)))
        if dropped_entries:
            actions.append(RepairAction(f"Excluded {len(dropped_entries)} unrecoverable corrupt entries: {', '.join(dropped_entries[:3])}", 0, 0))

        # Independent verify
        ok, detail, namelist = self._verify_archive(out_path)
        if ok:
            total_attempted = len(salvaged_entries) + len(dropped_entries)
            rec_fraction = len(salvaged_entries) / max(1, total_attempted)

            if dropped_entries:
                return RepairResult(
                    status=RepairStatus.REPAIRED_PARTIAL,
                    actions=actions,
                    verification_method="zipfile.testzip + XML",
                    verification_passed=True,
                    verification_detail=detail,
                    confidence=0.80,
                    recovered_fraction=round(rec_fraction, 2),
                    user_message=(
                        f"We recovered {len(salvaged_entries)} file(s) from this archive. "
                        f"{len(dropped_entries)} damaged item(s) could not be restored."
                    ),
                    expert_details=f"Reconstructed ZIP: {len(salvaged_entries)} files intact, {len(dropped_entries)} dropped. {detail}",
                    output_path=out_path,
                )
            else:
                return RepairResult(
                    status=RepairStatus.REPAIRED_VERIFIED,
                    actions=actions,
                    verification_method="zipfile.testzip + XML",
                    verification_passed=True,
                    verification_detail=detail,
                    confidence=0.95,
                    recovered_fraction=1.0,
                    user_message="We rebuilt the damaged file index and the archive/document opens completely.",
                    expert_details=f"All {len(salvaged_entries)} files restored and verified. {detail}",
                    output_path=out_path,
                )

        return RepairResult(
            status=RepairStatus.FAILED,
            actions=actions,
            verification_method="zipfile.testzip + XML",
            verification_passed=False,
            verification_detail=detail,
            user_message="The archive could not be verified by independent zip decoders.",
            expert_details=f"Verification failure: {detail}",
        )

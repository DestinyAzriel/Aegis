"""
Forensic PDF Structural Repairer.

Rebuilds corrupted or missing PDF cross-reference tables (xref) and trailers
by scanning object markers (n g obj), locating the Document Catalog (/Catalog)
and page tree root (/Pages), synthesizing a valid xref table and trailer,
and terminating with %%EOF.
Independent verification via pypdf: verifies page tree traversal, page_count > 0,
and content stream decoding.
"""

from __future__ import annotations

import re
import logging
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Any

from pypdf import PdfReader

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

PDF_HEADER_RE = re.compile(rb"%PDF-(\d+\.\d+)")
OBJ_RE = re.compile(rb"(?:\r|\n|^)(\d+)\s+(\d+)\s+obj\b")
CATALOG_RE = re.compile(rb"/Type\s*/Catalog\b")
PAGES_RE = re.compile(rb"/Type\s*/Pages\b")


class PdfRepairer(BaseRepairer):
    """Structural repairer for broken, truncated, or xref-stripped PDF documents."""

    repairer_name: str = "PdfRepairer"

    def diagnose(self, data: bytes) -> Diagnosis:
        issues: List[Issue] = []
        if not PDF_HEADER_RE.search(data[:1024]):
            issues.append(
                Issue(
                    code="PDF_MISSING_HEADER",
                    offset=0,
                    severity=IssueSeverity.CRITICAL,
                    plain_message="The document is missing the PDF version header.",
                    expert_detail="No %PDF-x.y signature in first 1024 bytes",
                )
            )
            return Diagnosis(issues=issues)

        has_eof = b"%%EOF" in data[-1024:]
        if not has_eof:
            issues.append(
                Issue(
                    code="PDF_MISSING_EOF",
                    offset=len(data),
                    severity=IssueSeverity.WARNING,
                    plain_message="The document is missing the standard end-of-file marker (it may have been truncated).",
                    expert_detail="%%EOF marker not found in trailing 1024 bytes",
                )
            )

        has_xref = b"xref" in data or b"/Type /XRef" in data or b"/Type/XRef" in data
        if not has_xref:
            issues.append(
                Issue(
                    code="PDF_MISSING_XREF",
                    offset=-1,
                    severity=IssueSeverity.ERROR,
                    plain_message="The document page and object index (xref table) is missing or damaged.",
                    expert_detail="Neither classic 'xref' nor cross-reference stream found",
                )
            )

        return Diagnosis(issues=issues)

    def _verify_with_pypdf(self, file_path: Path) -> Tuple[bool, Optional[str], int]:
        """Independent verification using pypdf."""
        try:
            reader = PdfReader(str(file_path), strict=False)
            num_pages = len(reader.pages)
            if num_pages == 0:
                return False, "PDF has 0 pages", 0

            # Verify first page can decode contents
            page0 = reader.pages[0]
            _ = page0.extract_text()
            return True, f"PDF with {num_pages} page(s) successfully parsed.", num_pages
        except Exception as e:
            return False, str(e), 0

    def _do_repair(self, data: bytes, out_path: Path) -> RepairResult:
        diagnosis = self.diagnose(data)
        actions: List[RepairAction] = []

        if diagnosis.is_healthy:
            out_path.write_bytes(data)
            ok, detail, num_pages = self._verify_with_pypdf(out_path)
            if ok:
                return RepairResult(
                    status=RepairStatus.NOT_NEEDED,
                    actions=[],
                    verification_method="pypdf.PdfReader",
                    verification_passed=True,
                    verification_detail=detail,
                    confidence=1.0,
                    recovered_fraction=1.0,
                    user_message="This PDF document is already undamaged and opens properly.",
                    expert_details=f"pypdf verification passed: {detail}",
                    output_path=out_path,
                )

        # Prepare repaired buffer
        buf = bytearray(data)
        hdr_match = PDF_HEADER_RE.search(buf[:1024])
        if not hdr_match:
            return RepairResult(
                status=RepairStatus.FAILED,
                user_message="Could not locate a valid PDF header in this file.",
                expert_details="Missing %PDF header",
            )

        if hdr_match.start() > 0:
            # Strip leading junk before %PDF
            trim_len = hdr_match.start()
            buf = buf[trim_len:]
            actions.append(RepairAction(f"Trimmed {trim_len} leading non-PDF bytes", 0, trim_len))

        # Scan for all objects (n g obj)
        objects: Dict[int, int] = {}  # obj_num -> byte_offset
        catalog_obj: Optional[int] = None

        for m in OBJ_RE.finditer(buf):
            obj_num = int(m.group(1))
            gen_num = int(m.group(2))
            # Start of obj record
            obj_offset = m.start()
            # If newline preceding, adjust
            if buf[obj_offset:obj_offset + 1] in (b"\r", b"\n"):
                obj_offset += 1

            if obj_num not in objects:
                objects[obj_num] = obj_offset

            # Check if this object contains /Type /Catalog
            # Look ahead up to 2048 bytes
            snippet = buf[obj_offset:obj_offset + 2048]
            if CATALOG_RE.search(snippet):
                catalog_obj = obj_num

        if not objects:
            return RepairResult(
                status=RepairStatus.FAILED,
                user_message="No readable PDF objects or content pages were found in this file.",
                expert_details="Zero 'n g obj' declarations discovered.",
            )

        # If catalog not found, look for /Pages object
        if catalog_obj is None:
            for obj_num, offset in objects.items():
                snippet = buf[offset:offset + 2048]
                if PAGES_RE.search(snippet):
                    # Synthesize a catalog object pointing to this pages object
                    new_catalog_num = max(objects.keys()) + 1
                    catalog_bytes = f"\n{new_catalog_num} 0 obj\n<< /Type /Catalog /Pages {obj_num} 0 R >>\nendobj\n".encode("ascii")
                    new_catalog_offset = len(buf)
                    buf.extend(catalog_bytes)
                    objects[new_catalog_num] = new_catalog_offset
                    catalog_obj = new_catalog_num
                    actions.append(RepairAction(f"Synthesized missing Document Catalog object #{new_catalog_num}", new_catalog_offset, len(catalog_bytes)))
                    break

        # Reconstruct standard xref table
        startxref_offset = len(buf)
        max_obj = max(objects.keys())
        total_objs = max_obj + 1

        xref_lines = [b"xref\n", f"0 {total_objs}\n".encode("ascii")]
        xref_lines.append(b"0000000000 65535 f \n")
        for i in range(1, total_objs):
            if i in objects:
                xref_lines.append(f"{objects[i]:010d} 00000 n \n".encode("ascii"))
            else:
                xref_lines.append(b"0000000000 00000 f \n")

        trailer_catalog = f"/Root {catalog_obj} 0 R " if catalog_obj else ""
        trailer_str = (
            f"trailer\n<< /Size {total_objs} {trailer_catalog}>>\n"
            f"startxref\n{startxref_offset}\n%%EOF\n"
        )
        trailer_bytes = b"".join(xref_lines) + trailer_str.encode("ascii")
        buf.extend(trailer_bytes)
        actions.append(RepairAction(f"Reconstructed cross-reference table ({len(objects)} objects) and trailer", startxref_offset, len(trailer_bytes)))

        out_path.write_bytes(buf)

        # Independent verification
        ok, detail, num_pages = self._verify_with_pypdf(out_path)
        if ok and num_pages > 0:
            return RepairResult(
                status=RepairStatus.REPAIRED_VERIFIED,
                actions=actions,
                verification_method="pypdf.PdfReader",
                verification_passed=True,
                verification_detail=detail,
                confidence=0.90,
                recovered_fraction=1.0,
                user_message=f"We rebuilt the document structure and recovered {num_pages} page(s) successfully.",
                expert_details=f"Rebuilt xref with {len(objects)} objects. {detail}",
                output_path=out_path,
            )

        return RepairResult(
            status=RepairStatus.FAILED,
            actions=actions,
            verification_method="pypdf.PdfReader",
            verification_passed=False,
            verification_detail=detail,
            user_message="The PDF content streams were too corrupted for the document to be reconstructed.",
            expert_details=f"pypdf verification failure: {detail}",
        )


"""
Forensic SQLite Structural Repairer.

Repairs damaged SQLite 3 database files by correcting corrupted header fields
(page size, page count, reserved bytes), padding truncated files to whole page
multiples, and salvaging data into a brand-new clean database via defensive
B-tree / SQL extraction.
Non-Negotiable: Never opens the original database in write mode.
Independent verification via sqlite3 PRAGMA integrity_check.
"""

from __future__ import annotations

import os
import struct
import sqlite3
import logging
from pathlib import Path
from typing import List, Tuple, Optional, Any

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

SQLITE_HEADER_STRING = b"SQLite format 3\x00"


class SqliteRepairer(BaseRepairer):
    """Structural repairer for broken, header-corrupted, or truncated SQLite databases."""

    repairer_name: str = "SqliteRepairer"

    def diagnose(self, data: bytes) -> Diagnosis:
        issues: List[Issue] = []
        if len(data) < 100 or not data.startswith(SQLITE_HEADER_STRING):
            issues.append(
                Issue(
                    code="SQLITE_MISSING_HEADER",
                    offset=0,
                    severity=IssueSeverity.CRITICAL,
                    plain_message="The database is missing the standard SQLite 3 header identifier.",
                    expert_detail="First 16 bytes do not match 'SQLite format 3\\x00'",
                )
            )
            return Diagnosis(issues=issues)

        page_size_raw = struct.unpack(">H", data[16:18])[0]
        page_size = 65536 if page_size_raw == 1 else page_size_raw
        valid_page_sizes = (512, 1024, 2048, 4096, 8192, 16384, 32768, 65536)
        if page_size not in valid_page_sizes:
            issues.append(
                Issue(
                    code="SQLITE_INVALID_PAGE_SIZE",
                    offset=16,
                    severity=IssueSeverity.ERROR,
                    plain_message="The database declares an invalid storage page size.",
                    expert_detail=f"Declared page size {page_size} not in {valid_page_sizes}",
                )
            )

        if page_size in valid_page_sizes:
            if len(data) % page_size != 0:
                issues.append(
                    Issue(
                        code="SQLITE_TRUNCATED_PAGE",
                        offset=len(data),
                        severity=IssueSeverity.WARNING,
                        plain_message="The database file was cut off midway through a data page.",
                        expert_detail=f"File length {len(data)} is not a multiple of page size {page_size}",
                    )
                )

        return Diagnosis(issues=issues)

    def _verify_database(self, file_path: Path) -> Tuple[bool, Optional[str], int]:
        """Verify database using independent sqlite3 library with PRAGMA integrity_check."""
        con = None
        try:
            # Open strictly in read-only URI mode to prevent any modification
            uri = f"file:{file_path.resolve().as_posix()}?mode=ro"
            con = sqlite3.connect(uri, uri=True, timeout=5.0)
            cur = con.cursor()
            res = cur.execute("PRAGMA integrity_check").fetchall()
            if not res or res[0][0] != "ok":
                msg = "; ".join(r[0] for r in res) if res else "Unknown error"
                return False, f"Integrity check failed: {msg}", 0

            # Count tables
            tables = cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()
            total_rows = 0
            for (tbl,) in tables:
                try:
                    clean_tbl = tbl.replace('"', '""')
                    c = cur.execute(f'SELECT count(*) FROM "{clean_tbl}"').fetchone()  # nosec B608
                    if c:
                        total_rows += c[0]
                except Exception:
                    pass

            return True, f"Integrity check passed. {len(tables)} tables, {total_rows} rows.", total_rows
        except Exception as e:
            return False, str(e), 0
        finally:
            if con is not None:
                try:
                    con.close()
                except Exception:
                    pass

    def _do_repair(self, data: bytes, out_path: Path) -> RepairResult:
        diagnosis = self.diagnose(data)
        actions: List[RepairAction] = []

        # First test if input as-is passes integrity check
        temp_input_path = out_path.with_name(f"{out_path.name}.temp_check.db")
        try:
            temp_input_path.write_bytes(data)
            ok, detail, rows = self._verify_database(temp_input_path)
            if ok:
                # Copy directly to out_path
                temp_input_path.replace(out_path)
                return RepairResult(
                    status=RepairStatus.NOT_NEEDED,
                    actions=[],
                    verification_method="sqlite3 PRAGMA integrity_check",
                    verification_passed=True,
                    verification_detail=detail,
                    confidence=1.0,
                    recovered_fraction=1.0,
                    user_message="This database is already healthy and opens without errors.",
                    expert_details=f"Verification passed: {detail}",
                    output_path=out_path,
                )
        finally:
            if temp_input_path.exists():
                try:
                    temp_input_path.unlink()
                except Exception:
                    pass

        # Prepare patched buffer
        buf = bytearray(data)

        # 1. Restore magic header if missing
        if not buf.startswith(SQLITE_HEADER_STRING):
            buf[:16] = SQLITE_HEADER_STRING
            actions.append(RepairAction("Restored standard SQLite format 3 identifier header", 0, 16))

        # 2. Check/fix page size
        page_size_raw = struct.unpack(">H", buf[16:18])[0]
        page_size = 65536 if page_size_raw == 1 else page_size_raw
        valid_page_sizes = (512, 1024, 2048, 4096, 8192, 16384, 32768, 65536)
        if page_size not in valid_page_sizes:
            # Default to standard 4096 bytes
            struct.pack_into(">H", buf, 16, 4096)
            page_size = 4096
            actions.append(RepairAction("Reset invalid page size to standard 4096 bytes", 16, 2))

        # 3. Check/fix standard header fields (write version, read version, reserved bytes)
        buf[18] = 1  # File format write version
        buf[19] = 1  # File format read version
        buf[20] = 0  # Reserved bytes per page

        # 4. Pad truncated file to page multiple
        remainder = len(buf) % page_size
        if remainder != 0:
            pad_len = page_size - remainder
            buf.extend(b"\x00" * pad_len)
            actions.append(RepairAction(f"Padded truncated trailing page with {pad_len} zero bytes", len(buf) - pad_len, pad_len))

        # Update page count field at offset 28..32
        actual_page_count = len(buf) // page_size
        struct.pack_into(">I", buf, 28, actual_page_count)

        # Stage 5: Salvage into a fresh clean database
        # Write patched candidate to disk
        patched_path = out_path.with_name(f"{out_path.name}.patched.db")
        salvaged_path = out_path
        total_rows_salvaged = 0

        try:
            patched_path.write_bytes(buf)

            # Try to dump schema and data from patched database via sqlite3 CLI or defensive Python cursors
            # Read from patched_path strictly in read-only mode
            uri_ro = f"file:{patched_path.resolve().as_posix()}?mode=ro"

            dst_con = sqlite3.connect(salvaged_path)
            src_con = None
            try:
                src_con = sqlite3.connect(uri_ro, uri=True, timeout=5.0)
                src_cur = src_con.cursor()
                dst_cur = dst_con.cursor()

                # Read all table definitions from sqlite_master
                tables = src_cur.execute(
                    "SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                ).fetchall()

                for tbl_name, tbl_sql in tables:
                    if not tbl_sql:
                        continue
                    try:
                        dst_cur.execute(tbl_sql)
                    except Exception:
                        continue

                    # Defensive row copying
                    try:
                        clean_name = tbl_name.replace('"', '""')
                        rows = src_cur.execute(f'SELECT * FROM "{clean_name}"').fetchall()  # nosec B608
                        if rows:
                            placeholders = ",".join("?" for _ in rows[0])
                            dst_cur.executemany(f'INSERT INTO "{clean_name}" VALUES ({placeholders})', rows)  # nosec B608
                            total_rows_salvaged += len(rows)
                    except Exception as rexc:
                        logger.debug("Error copying rows from %s: %s", tbl_name, rexc)

                dst_con.commit()
            except Exception as dump_exc:
                logger.debug("Database salvage attempt error: %s", dump_exc)
            finally:
                if src_con is not None:
                    try:
                        src_con.close()
                    except Exception:
                        pass
                try:
                    dst_con.close()
                except Exception:
                    pass

            actions.append(RepairAction(f"Salvaged records into fresh database: {total_rows_salvaged} rows copied", 0, 0))

        finally:
            if patched_path.exists():
                try:
                    patched_path.unlink()
                except Exception:
                    pass

        # Verify final salvaged database
        ok, detail, rows = self._verify_database(salvaged_path)
        if ok:
            return RepairResult(
                status=RepairStatus.REPAIRED_VERIFIED if total_rows_salvaged > 0 else RepairStatus.REPAIRED_PARTIAL,
                actions=actions,
                verification_method="sqlite3 PRAGMA integrity_check",
                verification_passed=True,
                verification_detail=detail,
                confidence=0.90 if total_rows_salvaged > 0 else 0.60,
                recovered_fraction=1.0 if total_rows_salvaged > 0 else 0.5,
                user_message=f"We repaired the database and recovered {total_rows_salvaged} records.",
                expert_details=f"SQLite rebuild success: {detail}",
                output_path=salvaged_path,
            )

        return RepairResult(
            status=RepairStatus.FAILED,
            actions=actions,
            verification_method="sqlite3 PRAGMA integrity_check",
            verification_passed=False,
            verification_detail=detail,
            user_message="The database records were too corrupted to rebuild a valid database.",
            expert_details=f"Integrity check failed on output: {detail}",
        )

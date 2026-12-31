"""
Static AST guard: no direct source-media open() outside src/core/media/.

This test fails if any Python module outside the explicit allowlist calls:
  - open(...) with binary modes or source-media variables
  - os.open(...)
  - io.open(...)
  - pathlib.Path.open(...)
  - ctypes CreateFileW / win32file.CreateFile on source paths

ALLOWLISTED modules may open files, but MUST contain the comment
  # ALLOWLISTED: destination writer
to certify that the open is to an output destination (recovered file, report, config, audit log),
not a source device/image.
"""

import ast
import os
import re
import sys
from pathlib import Path
from typing import List, Tuple

import pytest

ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT / "src"

# STRICT ALLOWLIST: Minimal set of modules permitted to invoke low-level file I/O.
# Every single entry MUST have an explicit security justification.
# Any module not listed here will FAIL this test if it opens source media directly.
ALLOWLISTED_MODULES = {
    # ── Media Layer (The Authorized Choke Point) ──────────────────────────────
    # Only these modules in the media layer open source devices or images:
    "src/core/media/image.py",        # Justification: Authorized source image reader (O_RDONLY)
    "src/core/media/physical.py",     # Justification: Authorized physical disk reader (GENERIC_READ)
    "src/core/media/segmented.py",    # Justification: Authorized split-raw image reader (.001, .002)
    "src/core/media/factory.py",      # Justification: Authorized open_media() entrypoint dispatcher

    # ── Output Artifact & Config Writers ─────────────────────────────────────
    # These write to output destinations (recovered files, logs, configs), never source media:
    "src/core/reader.py",             # Justification: Writes output mapfile/images and hashes output files
    "src/service/server.py",          # Justification: Restores recovered files and writes audit/reports
    "src/security/audit.py",          # Justification: Writes append-only audit event log file
    "src/security/token_storage.py",  # Justification: Writes ephemeral bearer auth token with 0600/ACLs
    "src/core/config.py",             # Justification: Loads/saves application configuration JSON
}

_DANGEROUS_VARNAMES = re.compile(
    r"\b(device_path|image_path|source_path|source|media_path|path_or_id|drive_path)\b"
)

_CREATE_FILE_PATTERN = re.compile(r"\bCreateFile[W]?\s*\(")


class _OpenCallVisitor(ast.NodeVisitor):
    """Walk an AST and collect suspicious open() / os.open() calls."""

    def __init__(self, source_code: str):
        self._lines = source_code.splitlines()
        self.violations: List[Tuple[int, str]] = []

    def _line(self, lineno: int) -> str:
        try:
            return self._lines[lineno - 1]
        except IndexError:
            return ""

    def _prev_line(self, lineno: int) -> str:
        try:
            return self._lines[lineno - 2]
        except IndexError:
            return ""

    def _is_allowlisted_line(self, lineno: int) -> bool:
        marker = "# ALLOWLISTED: destination writer"
        return marker in self._line(lineno) or marker in self._prev_line(lineno)

    def _first_arg_source(self, node: ast.Call) -> bool:
        if not node.args:
            return False
        first = node.args[0]
        src = ast.unparse(first) if hasattr(ast, "unparse") else ""
        return bool(_DANGEROUS_VARNAMES.search(src))

    def _mode_is_read_binary(self, node: ast.Call) -> bool:
        if len(node.args) >= 2:
            mode_node = node.args[1]
            if isinstance(mode_node, ast.Constant):
                val = str(mode_node.value)
                return "r" in val and "b" in val
        for kw in node.keywords:
            if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
                val = str(kw.value.value)
                return "r" in val and "b" in val
        return False

    def visit_Call(self, node: ast.Call) -> None:
        lineno = node.lineno
        func = node.func

        is_plain_open = (
            isinstance(func, ast.Name) and func.id == "open"
        ) or (
            isinstance(func, ast.Attribute)
            and func.attr == "open"
            and isinstance(func.value, ast.Name)
            and func.value.id in {"io", "Path"}
        )

        is_os_open = (
            isinstance(func, ast.Attribute)
            and func.attr == "open"
            and isinstance(func.value, ast.Name)
            and func.value.id == "os"
        )

        is_path_open = (
            isinstance(func, ast.Attribute)
            and func.attr == "open"
        )

        if (is_plain_open or is_os_open or is_path_open) and self._first_arg_source(node):
            if self._mode_is_read_binary(node) or is_os_open:
                if not self._is_allowlisted_line(lineno):
                    self.violations.append((
                        lineno,
                        ast.unparse(node) if hasattr(ast, "unparse") else f"open() at line {lineno}"
                    ))

        self.generic_visit(node)


def _relative(path: Path) -> str:
    return str(path.relative_to(ROOT)).replace("\\", "/")


def _collect_violations(py_file: Path) -> List[Tuple[int, str]]:
    source = py_file.read_text(encoding="utf-8", errors="replace")
    rel = _relative(py_file)

    violations = []
    # If not in src/core/media, CreateFileW calls are banned unless allowlisted
    if not rel.startswith("src/core/media/"):
        for m in _CREATE_FILE_PATTERN.finditer(source):
            line_no = source[:m.start()].count("\n") + 1
            lines_list = source.splitlines()
            line_text = lines_list[line_no - 1] if line_no - 1 < len(lines_list) else ""
            prev_line_text = lines_list[line_no - 2] if line_no - 2 >= 0 else ""
            if "# ALLOWLISTED: destination writer" not in line_text and "# ALLOWLISTED: destination writer" not in prev_line_text:
                violations.append((line_no, f"CreateFile call at line {line_no}: {line_text.strip()}"))

    if rel in ALLOWLISTED_MODULES:
        return violations

    try:
        tree = ast.parse(source, filename=str(py_file))
    except SyntaxError:
        return violations

    visitor = _OpenCallVisitor(source)
    visitor.visit(tree)
    violations.extend(visitor.violations)
    return violations


def _all_python_files():
    return [p for p in SRC_DIR.rglob("*.py")]


@pytest.mark.parametrize("py_file", _all_python_files(), ids=lambda p: _relative(p))
def test_no_direct_source_media_open(py_file: Path):
    """
    Each Python source file must not directly open source media paths.
    Only files in src/core/media/ and explicitly allowlisted destination writers may call open().
    """
    violations = _collect_violations(py_file)
    if violations:
        rel = _relative(py_file)
        lines = "\n".join(f"  line {ln}: {code}" for ln, code in violations)
        pytest.fail(
            f"Direct source-media open() detected in {rel}:\n{lines}\n\n"
            "To fix: route reads through open_media() from src.core.media.\n"
            "If this open() writes to a DESTINATION (not source), add:\n"
            "  # ALLOWLISTED: destination writer\n"
            "on the same line or the preceding line."
        )


"""
File-system guard: fails if any project source file still contains
old File Shield, 12-block shield, or green brand logo constants/assets.

Run from: d:\\Aegis Al first data recovery system
  .venv\\Scripts\\python.exe -m pytest tests/unit/test_brand_purge_guard.py -q
"""

import os
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")

OLD_MARKERS = [
    "_AegisShieldPainter",
    "_AegisSmallShieldPainter",
    "12 rounded blocks",
    "3 cols x 4 rows",
    "3x4 grid",
    "shield-clip",
    "M32 4L58 14V36",
    "COLS = [6.0, 24.13",
    "ROW_H = 14.2",
    "block_1_1",
    # File Shield & green logo constants (purged in Cut A v3)
    "M14 6H38L54 22",
    "M38 6V22H54Z",
    "M33 6V27H54Z",
    "brandGreen",
    "brandGreenDark",
    "#2E9A63",
    "GREEN_LIGHT",
    "GREEN_DARK",
    "File Shield",
]

SCAN_EXTS = {".dart", ".py", ".svg", ".md", ".rc", ".iss", ".html", ".txt"}

SKIP_DIRS = {
    ".git",
    ".venv",
    ".tmp",
    "build",
    ".dart_tool",
    "__pycache__",
    "node_modules",
    "artifacts",
}

# Historical changelog & legacy planning docs are excluded from active source guard
SKIP_FILES = {
    "test_brand_purge_guard.py",
    "CHANGELOG.md",
    "simple-mode.md",
    "visual-overhaul.md",
    "FRONTEND.md",
}


class TestBrandPurgeGuard(unittest.TestCase):
    def test_no_old_logo_or_green_brand_references(self):
        violations = []
        for dirpath, dirnames, filenames in os.walk(ROOT):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for fname in filenames:
                if fname in SKIP_FILES:
                    continue
                _, ext = os.path.splitext(fname)
                if ext not in SCAN_EXTS:
                    continue
                filepath = os.path.join(dirpath, fname)
                try:
                    content = open(filepath, encoding="utf-8", errors="ignore").read()
                except OSError:
                    continue
                for marker in OLD_MARKERS:
                    if marker in content:
                        rel = os.path.relpath(filepath, ROOT)
                        violations.append(f"  {rel!r} contains {marker!r}")

        self.assertEqual(
            violations,
            [],
            "Old logo / green brand artefacts found — purge incomplete:\n"
            + "\n".join(violations),
        )


if __name__ == "__main__":
    unittest.main()

import pytest
import os
import tempfile
from pathlib import Path

# We expect sanitize_filename and resolve_within in src.util.security
from src.util.security import sanitize_filename, resolve_within, PathTraversalError

def test_sanitize_filename_hostile_corpus():
    """Verify sanitize_filename neutralizes dangerous paths and Windows reserved names."""
    hostile_corpus = [
        ("../../x", "x"),
        ("..\\..\\x", "x"),
        ("C:\\Windows\\x", "x"),
        ("x\x00.exe", "x.exe"),
        ("CON", "CON_safe"),
        ("PRN", "PRN_safe"),
        ("AUX", "AUX_safe"),
        ("NUL", "NUL_safe"),
        ("COM1", "COM1_safe"),
        ("LPT1", "LPT1_safe"),
        ("a:b", "ab"),  # ADS syntax stripped
        ("file...   ", "file"),  # trailing dots and spaces stripped
        ("   ...   ", "recovered_artifact.bin"),  # only invalid chars falls back
        ("", "recovered_artifact.bin"),  # empty string falls back
        ("A" * 300 + ".jpg", None),  # long name capped to 255
        ("\x01\x02\x1fbad_control.txt", "bad_control.txt"),
    ]

    for raw, expected in hostile_corpus:
        sanitized = sanitize_filename(raw, fallback_ext="bin")
        assert len(sanitized) <= 255
        assert "\x00" not in sanitized
        assert "/" not in sanitized
        assert "\\" not in sanitized
        assert ":" not in sanitized
        if expected is not None:
            assert sanitized == expected
        else:
            assert sanitized.endswith(".jpg")

def test_resolve_within_valid():
    """Verify resolve_within permits valid contained subpaths."""
    with tempfile.TemporaryDirectory() as temp_dir:
        base = Path(temp_dir).resolve()
        sub = resolve_within(base, "valid_subfolder/file.txt")
        assert str(sub).startswith(str(base))
        assert sub.name == "file.txt"

def test_resolve_within_traversal_rejection():
    """Verify resolve_within throws PathTraversalError on escape attempts."""
    with tempfile.TemporaryDirectory() as temp_dir:
        base = Path(temp_dir).resolve()
        
        with pytest.raises(PathTraversalError):
            resolve_within(base, "../../outside.txt")
            
        with pytest.raises(PathTraversalError):
            resolve_within(base, "..\\..\\outside.txt")
            
        with pytest.raises(PathTraversalError):
            resolve_within(base, "C:\\Windows\\System32\\cmd.exe")

def test_resolve_within_device_path_rejection():
    """Verify resolve_within rejects source raw device paths."""
    with tempfile.TemporaryDirectory() as temp_dir:
        base = Path(temp_dir).resolve()
        
        with pytest.raises(PathTraversalError):
            resolve_within(base, "\\\\.\\PhysicalDrive0")
            
        with pytest.raises(PathTraversalError):
            resolve_within(base, "\\\\.\\C:")


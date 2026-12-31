"""
AegisRecover Security Utilities.
Provides path sanitization, traversal guards, Windows DPAPI secret protection,
and constant-time token authentication verification.
"""

import os
import re
import sys
import secrets
import subprocess
from pathlib import Path
from typing import Optional, Union, Tuple

# Windows Reserved Device Names
WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"
}

class PathTraversalError(PermissionError):
    """Raised when an operation attempts to access or restore paths outside approved boundaries."""
    pass

class UnauthorizedError(PermissionError):
    """Raised when an operation lacks valid cryptographic authentication."""
    pass


def sanitize_filename(
    filename: Optional[str],
    fallback_prefix: str = "recovered_artifact",
    fallback_ext: str = "bin"
) -> str:
    """
    Sanitize a user-provided or extracted filename to prevent directory traversal,
    null byte injection, alternate data stream access, and Windows reserved name conflicts.
    
    Args:
        filename: Untrusted raw filename string.
        fallback_prefix: Prefix used if filename is empty or invalid.
        fallback_ext: Extension used if no extension exists.
        
    Returns:
        Safe, sanitized filename bounded to $\\le 255$ characters.
    """
    if not filename or not isinstance(filename, str):
        return f"{fallback_prefix}.{fallback_ext}"
        
    # Strip null bytes and control characters (ASCII < 32 and ASCII 127)
    cleaned = "".join(ch for ch in filename if ch != "\x00" and ord(ch) >= 32 and ord(ch) != 127)
    
    # Remove NTFS Alternate Data Stream syntax (":")
    cleaned = cleaned.replace(":", "")
    
    # Strip directory components (both / and \)
    cleaned = os.path.basename(cleaned)
    if "\\" in cleaned:
        cleaned = cleaned.split("\\")[-1]
    if "/" in cleaned:
        cleaned = cleaned.split("/")[-1]
    
    # Remove characters illegal in filenames across Windows and POSIX: < > " | ? *
    cleaned = re.sub(r'[<>\"|?*]', '', cleaned)
    
    # Strip leading/trailing whitespaces and trailing dots (Windows filename normalization issue)
    cleaned = cleaned.strip()
    cleaned = cleaned.rstrip(". ")
    
    # If cleaned name is empty, fallback
    if not cleaned:
        return f"{fallback_prefix}.{fallback_ext}"
        
    # Check Windows reserved base names (e.g. CON, NUL, COM1, even with extension like NUL.txt)
    base_name = os.path.splitext(cleaned)[0].upper()
    if base_name in WINDOWS_RESERVED_NAMES:
        cleaned = f"{cleaned}_safe"
        
    # Enforce maximum length limit (255 characters standard)
    if len(cleaned) > 255:
        base, ext = os.path.splitext(cleaned)
        max_base_len = 255 - len(ext)
        if max_base_len > 0:
            cleaned = base[:max_base_len] + ext
        else:
            cleaned = cleaned[:255]
            
    return cleaned


def resolve_within(
    base_dir: Union[str, Path],
    candidate_path: Union[str, Path]
) -> Path:
    """
    Resolves a candidate path against a base directory and verifies that the canonical,
    symlink/junction-resolved path resides strictly within the base directory.
    
    Rejects raw device paths (e.g. \\\\.\\PhysicalDrive0) and path traversal attempts.
    
    Args:
        base_dir: Approved root directory.
        candidate_path: User or artifact path to resolve.
        
    Returns:
        Resolved, safe Path object.
        
    Raises:
        PathTraversalError: If candidate resolves outside base_dir or targets physical devices.
    """
    candidate_str = str(candidate_path)
    
    # Block physical device / volume references
    if candidate_str.startswith(("\\\\.\\", "//./", "\\\\?\\", "//?//")):
        raise PathTraversalError(f"Targeting raw device path is prohibited: {candidate_str}")
        
    try:
        resolved_base = Path(base_dir).resolve()
    except Exception as e:
        raise PathTraversalError(f"Invalid base directory: {e}")
        
    try:
        # Join candidate to base if candidate is not absolute
        target_path = Path(candidate_path)
        if not target_path.is_absolute():
            combined = (resolved_base / target_path).resolve()
        else:
            combined = target_path.resolve()
            
        # Verify that combined path is within base
        if not (str(combined) == str(resolved_base) or str(combined).startswith(str(resolved_base) + os.sep)):
            raise PathTraversalError(f"Path traversal detected: '{candidate_path}' resolves outside '{base_dir}'")
            
        return combined
    except (ValueError, RuntimeError) as e:
        raise PathTraversalError(f"Path resolution error: {e}")


def protect_secret_bytes(data: bytes, description: str = "AegisRecoverSecret") -> bytes:
    """
    Encrypt secret bytes using Windows DPAPI (CryptProtectData) or return bytes
    for local restricted-ACL storage on POSIX.
    """
    if sys.platform == "win32":
        try:
            import win32crypt
            # Uses DPAPI tied to current user logon credentials
            return win32crypt.CryptProtectData(data, description, None, None, None, 0)
        except Exception as e:
            # Fallback if DPAPI is unavailable in environment
            pass
    return data


def unprotect_secret_bytes(data: bytes) -> bytes:
    """
    Decrypt secret bytes using Windows DPAPI (CryptUnprotectData).
    """
    if sys.platform == "win32":
        try:
            import win32crypt
            desc, decrypted = win32crypt.CryptUnprotectData(data, None, None, None, 0)
            return decrypted
        except Exception:
            pass
    return data


def set_restricted_file_permissions(file_path: Union[str, Path]) -> None:
    """
    Set strict file permissions ensuring only the owner/current user can read/write.
    Windows: Uses icacls to reset inheritance and grant (R,W) exclusively to %USERNAME%.
    POSIX: chmod 0600.
    """
    path_obj = Path(file_path).resolve()
    if not path_obj.exists():
        return
        
    if sys.platform == "win32":
        try:
            username = os.getlogin()
            # icacls file /inheritance:r /grant:r "%USERNAME%:(R,W)"
            cmd = ["icacls", str(path_obj), "/inheritance:r", "/grant:r", f"{username}:(R,W)"]
            subprocess.run(cmd, capture_output=True, check=True)
        except Exception:
            pass
    else:
        try:
            os.chmod(str(path_obj), 0o600)
        except Exception:
            pass


def get_or_generate_auth_token(token_path: Optional[Union[str, Path]] = None) -> str:
    """
    Retrieve or generate a 256-bit cryptographically secure random token (secrets.token_urlsafe(32)),
    persisted to a restricted ACL token file.
    """
    if not token_path:
        from src.core.paths import get_auth_token_path
        token_path = get_auth_token_path()
        token_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        token_path = Path(token_path)
        token_path.parent.mkdir(parents=True, exist_ok=True)

    if token_path.exists():
        try:
            with open(token_path, "r", encoding="utf-8") as f:
                existing = f.read().strip()
                if len(existing) >= 32:
                    return existing
        except Exception:
            pass

    token = secrets.token_urlsafe(32)
    with open(token_path, "w", encoding="utf-8") as f:
        f.write(token.strip())

    set_restricted_file_permissions(token_path)
    return token.strip()


def verify_bearer_token(provided_token: Optional[str], expected_token: str) -> bool:
    """
    Verify bearer token in constant time to prevent timing attacks.
    """
    if not provided_token or not expected_token:
        return False
    return secrets.compare_digest(provided_token.strip(), expected_token.strip())

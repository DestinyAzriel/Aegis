"""
AegisRecover Canonical Runtime Paths.

Single source of truth for runtime directories, authentication tokens,
cryptographic keys, audit logs, databases, and worker binaries.
Shared across backend services, CLI, and verification scripts.
"""

import os
from pathlib import Path
from typing import Dict


def get_base_data_dir() -> Path:
    """Return the base user data directory (~/.aegisrecover by default)."""
    override = os.environ.get("AEGIS_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / ".aegisrecover").resolve()


def get_auth_token_path() -> Path:
    """Return the canonical path to the bearer authentication token."""
    return get_base_data_dir() / "auth_token"


def get_audit_key_path() -> Path:
    """Return the canonical path to the HMAC audit signing key."""
    bin_path = get_base_data_dir() / "audit_key.bin"
    legacy_path = get_base_data_dir() / "audit.key"
    if legacy_path.exists() and not bin_path.exists():
        return legacy_path
    return bin_path


def get_audit_log_path() -> Path:
    """Return the canonical path to the tamper-evident audit log."""
    return get_base_data_dir() / "logs" / "audit.log"


def get_keys_dir() -> Path:
    """Return the canonical directory for asymmetric key pairs."""
    return get_base_data_dir() / "keys"


def get_signing_key_path() -> Path:
    """Return the canonical path to the Ed25519 signing key."""
    return get_keys_dir() / "signing_key.pem"


def get_database_path() -> Path:
    """Return the canonical path to the sessions and cases SQLite database."""
    return get_base_data_dir() / "data" / "sessions.db"


def get_worker_sandbox_exe_path() -> Path:
    """Return the path to the dedicated worker binary copy."""
    return Path(".tmp/sandbox_bin/aegis_worker_sandbox.exe").resolve()


def get_worker_scratch_dir_path() -> Path:
    """Return the path to the worker's ACL-restricted scratch directory."""
    return Path(".tmp/sandbox_scratch").resolve()


def export_paths_dict() -> Dict[str, str]:
    """Export canonical paths as string dictionary for cross-process and script consumption."""
    return {
        "base_data_dir": str(get_base_data_dir()),
        "auth_token": str(get_auth_token_path()),
        "audit_key": str(get_audit_key_path()),
        "audit_log": str(get_audit_log_path()),
        "keys_dir": str(get_keys_dir()),
        "signing_key": str(get_signing_key_path()),
        "database": str(get_database_path()),
        "worker_exe": str(get_worker_sandbox_exe_path()),
        "worker_scratch": str(get_worker_scratch_dir_path()),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(export_paths_dict(), indent=2))

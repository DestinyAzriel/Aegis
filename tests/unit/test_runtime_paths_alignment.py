"""
Test Runtime Paths Alignment.

Enforces that backend services, CLI, Flutter client, and PowerShell owner scripts
all use the exact canonical runtime paths defined in src.core.paths.
"""

from pathlib import Path
import re
import pytest

from src.core.paths import (
    get_base_data_dir,
    get_auth_token_path,
    get_audit_key_path,
    get_audit_log_path,
    get_keys_dir,
    get_signing_key_path,
    get_database_path,
    get_worker_sandbox_exe_path,
    get_worker_scratch_dir_path,
    export_paths_dict,
)


def test_canonical_paths_under_base_data_dir():
    """Verify that user security data paths reside cleanly under base_data_dir."""
    base_dir = get_base_data_dir()
    assert get_auth_token_path().parent == base_dir
    assert get_audit_key_path().parent == base_dir
    assert get_audit_log_path().parent.parent == base_dir
    assert get_keys_dir().parent == base_dir
    assert get_signing_key_path().parent == get_keys_dir()
    assert get_database_path().parent.parent == base_dir


def test_server_and_security_runtime_alignment():
    """Verify that backend server and security utilities use src.core.paths."""
    from src.service.server import _TOKEN_PATH
    assert _TOKEN_PATH == get_auth_token_path()

    from src.security.keys import KeyManager
    km = KeyManager()
    assert km.base_dir == get_keys_dir()


def test_flutter_client_path_alignment():
    """Verify Flutter client matches the canonical ~/.aegisrecover/auth_token path."""
    api_service_dart = Path("aegis_forensic_desktop/lib/services/api_service.dart")
    if api_service_dart.exists():
        content = api_service_dart.read_text(encoding="utf-8")
        assert ".aegisrecover/auth_token" in content, (
            "Flutter api_service.dart does not reference canonical .aegisrecover/auth_token"
        )

    ws_service_dart = Path("aegis_forensic_desktop/lib/services/websocket_service.dart")
    if ws_service_dart.exists():
        content = ws_service_dart.read_text(encoding="utf-8")
        assert ".aegisrecover/auth_token" in content, (
            "Flutter websocket_service.dart does not reference canonical .aegisrecover/auth_token"
        )


def test_scripts_query_canonical_paths():
    """Verify scripts/test_second_user_cannot_read_token.ps1 queries src.core.paths."""
    script_path = Path("scripts/test_second_user_cannot_read_token.ps1")
    assert script_path.exists(), "test_second_user_cannot_read_token.ps1 must exist"
    content = script_path.read_text(encoding="utf-8")
    assert "src.core.paths" in content, (
        "scripts/test_second_user_cannot_read_token.ps1 must import and query src.core.paths"
    )


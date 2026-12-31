import pytest
from src.core.config import DEFAULTS
from src.service.server import validate_bind_address

def test_default_config_resolves_to_loopback():
    """Verify that default backend host is 127.0.0.1."""
    assert DEFAULTS["backend_host"] == "127.0.0.1"

def test_validate_bind_address_permits_loopback():
    """Verify that loopback bindings (127.0.0.1, localhost) succeed."""
    valid, msg = validate_bind_address("127.0.0.1", allow_remote=False, token="tok123")
    assert valid is True
    
    valid, msg = validate_bind_address("localhost", allow_remote=False, token="tok123")
    assert valid is True

def test_validate_bind_address_rejects_non_loopback_without_config_flag():
    """Verify that binding to 0.0.0.0 without allow_remote_binding is rejected."""
    with pytest.raises(ValueError, match="Refusing to bind to non-loopback"):
        validate_bind_address("0.0.0.0", allow_remote=False, token="tok123")

def test_validate_bind_address_rejects_non_loopback_without_token():
    """Verify that non-loopback binding even with flag is rejected if token is missing."""
    with pytest.raises(ValueError, match="without an active authentication token"):
        validate_bind_address("0.0.0.0", allow_remote=True, token="")


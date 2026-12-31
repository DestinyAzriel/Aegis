"""
Service policy manager module
"""

from typing import Dict, Any, Optional
import toml
from pathlib import Path

class PolicyManager:
    """Manages service-level policies."""
    
    def __init__(self, config_path: str = "./service_config.toml"):
        self.config_path = Path(config_path)
        self.policies: Dict[str, Any] = {}
        self._load_default_policies()
        self._load_config()
    
    def _load_default_policies(self):
        """Load default policy values."""
        self.policies = {
            "security": {
                "require_admin": True,
                "auth_required": True,
                "encryption_required": True,
                "max_connections": 10,
                "audit_logging": True,
                "session_timeout_hours": 24
            },
            "performance": {
                "max_workers": 4,
                "chunk_size": 4096,
                "read_timeout": 30,
                "max_concurrent_scans": 3
            },
            "storage": {
                "quota_gb": 10,
                "retention_days": 30,
                "compression_enabled": True,
                "backup_enabled": False
            },
            "compliance": {
                "enable_chain_of_custody": True,
                "digital_signatures_required": True,
                "audit_log_retention_days": 365
            }
        }
    
    def _load_config(self):
        """Load configuration from file."""
        if self.config_path.exists():
            try:
                config = toml.load(self.config_path)
                # Merge with default policies
                for section, values in config.items():
                    if section in self.policies:
                        self.policies[section].update(values)
                    else:
                        self.policies[section] = values
            except Exception as e:
                print(f"Warning: Failed to load config from {self.config_path}: {e}")
    
    def get_policy(self, section: str, key: str, default: Any = None) -> Any:
        """
        Get a policy value.
        
        Args:
            section: Policy section
            key: Policy key
            default: Default value if not found
            
        Returns:
            Policy value or default
        """
        return self.policies.get(section, {}).get(key, default)
    
    def set_policy(self, section: str, key: str, value: Any):
        """
        Set a policy value.
        
        Args:
            section: Policy section
            key: Policy key
            value: Policy value
        """
        if section not in self.policies:
            self.policies[section] = {}
        self.policies[section][key] = value
    
    def require_admin(self) -> bool:
        """Check if admin privileges are required."""
        return self.get_policy("security", "require_admin", True)
    
    def auth_required(self) -> bool:
        """Check if authentication is required."""
        return self.get_policy("security", "auth_required", True)
    
    def encryption_required(self) -> bool:
        """Check if encryption is required."""
        return self.get_policy("security", "encryption_required", True)
    
    def audit_logging_enabled(self) -> bool:
        """Check if audit logging is enabled."""
        return self.get_policy("security", "audit_logging", True)
    
    def chain_of_custody_enabled(self) -> bool:
        """Check if chain of custody tracking is enabled."""
        return self.get_policy("compliance", "enable_chain_of_custody", True)
    
    def digital_signatures_required(self) -> bool:
        """Check if digital signatures are required."""
        return self.get_policy("compliance", "digital_signatures_required", True)

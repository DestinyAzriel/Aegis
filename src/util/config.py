"""
Configuration parsing module
"""

import toml
import os
from pathlib import Path
from typing import Dict, Any, Optional

class ConfigManager:
    """Manages application configuration."""
    
    def __init__(self, config_paths: Optional[list] = None):
        if config_paths is None:
            config_paths = [
                "./aegisrecover.toml",
                "~/.aegisrecover/config.toml",
                "/etc/aegisrecover/config.toml"
            ]
        
        self.config_paths = [Path(p).expanduser() for p in config_paths]
        self.config = {}
        self._load_config()
    
    def _load_config(self):
        """Load configuration from files."""
        for path in self.config_paths:
            if path.exists():
                try:
                    with open(path, 'r') as f:
                        config = toml.load(f)
                        self.config = self._merge_configs(self.config, config)
                except Exception as e:
                    print(f"Warning: Failed to load config from {path}: {e}")
    
    def _merge_configs(self, base: dict, update: dict) -> dict:
        """
        Recursively merge two configuration dictionaries.
        
        Args:
            base: Base configuration
            update: Configuration to merge into base
            
        Returns:
            Merged configuration
        """
        for key, value in update.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                base[key] = self._merge_configs(base[key], value)
            else:
                base[key] = value
        return base
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get a configuration value.
        
        Args:
            key: Dot-separated key path (e.g., "database.host")
            default: Default value if key not found
            
        Returns:
            Configuration value or default
        """
        keys = key.split('.')
        value = self.config
        
        try:
            for k in keys:
                value = value[k]
            return value
        except (KeyError, TypeError):
            return default
    
    def set(self, key: str, value: Any):
        """
        Set a configuration value.
        
        Args:
            key: Dot-separated key path
            value: Value to set
        """
        keys = key.split('.')
        config = self.config
        
        # Navigate to the parent of the target key
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        
        # Set the value
        config[keys[-1]] = value

# Global config manager instance
config_manager = ConfigManager()

def get_config(key: str, default: Any = None) -> Any:
    """
    Get a configuration value from the global config manager.
    
    Args:
        key: Dot-separated key path
        default: Default value if key not found
        
    Returns:
        Configuration value or default
    """
    return config_manager.get(key, default)
"""
Authentication module
"""

from typing import Optional
import os
import secrets
from pathlib import Path

class AuthManager:
    """Manages authentication between CLI and service."""
    
    def __init__(self, token_file: str = "~/.aegis_token"):
        self.token_file = Path(token_file).expanduser()
        self.token = None
    
    def generate_token(self) -> str:
        """Generate a new authentication token."""
        self.token = secrets.token_urlsafe(32)
        return self.token
    
    def save_token(self, token: Optional[str] = None):
        """
        Save token to file.
        
        Args:
            token: Token to save (uses generated token if None)
        """
        if token is None:
            token = self.token
        
        if token is None:
            raise ValueError("No token to save")
        
        try:
            # Create parent directory if it doesn't exist
            self.token_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.token_file, 'w') as f:
                f.write(token)
        except Exception as e:
            print(f"Warning: Failed to save token: {e}")
    
    def load_token(self) -> Optional[str]:
        """
        Load token from file.
        
        Returns:
            Token string or None if not found
        """
        if not self.token_file.exists():
            return None
        
        try:
            with open(self.token_file, 'r') as f:
                token = f.read().strip()
            return token
        except Exception as e:
            print(f"Warning: Failed to load token: {e}")
            return None
    
    def validate_token(self, token: str) -> bool:
        """
        Validate a token.
        
        Args:
            token: Token to validate
            
        Returns:
            True if valid
        """
        stored_token = self.load_token()
        return stored_token is not None and secrets.compare_digest(stored_token, token)
    
    def clear_token(self):
        """Clear saved token."""
        if self.token_file.exists():
            try:
                self.token_file.unlink()
            except Exception as e:
                print(f"Warning: Failed to clear token: {e}")
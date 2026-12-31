"""
Local artifact storage module
"""

from pathlib import Path
import shutil
import os
from typing import Optional
import hashlib

class LocalStore:
    """Manages local artifact storage."""
    
    def __init__(self, base_path: str = "~/.aegisrecover"):
        self.base_path = Path(base_path).expanduser()
        self.base_path.mkdir(parents=True, exist_ok=True)
        self.sessions_path = self.base_path / "sessions"
        self.sessions_path.mkdir(exist_ok=True)
    
    def save_artifact(
        self, 
        session_id: str, 
        filename: str, 
        data: bytes,
        overwrite: bool = False
    ) -> str:
        """
        Save an artifact to local storage.
        
        Args:
            session_id: Session ID
            filename: Artifact filename
            data: Artifact data
            overwrite: Whether to overwrite existing file
            
        Returns:
            Path to saved artifact
        """
        # Create session directory
        session_dir = self.sessions_path / session_id
        session_dir.mkdir(exist_ok=True)
        
        # Create artifacts subdirectory
        artifacts_dir = session_dir / "artifacts"
        artifacts_dir.mkdir(exist_ok=True)
        
        # Save artifact
        artifact_path = artifacts_dir / filename
        if artifact_path.exists() and not overwrite:
            raise FileExistsError(f"Artifact {filename} already exists")
        
        with open(artifact_path, 'wb') as f:
            f.write(data)
        
        return str(artifact_path)
    
    def load_artifact(self, session_id: str, filename: str) -> bytes:
        """
        Load an artifact from local storage.
        
        Args:
            session_id: Session ID
            filename: Artifact filename
            
        Returns:
            Artifact data
        """
        artifact_path = self.sessions_path / session_id / "artifacts" / filename
        
        if not artifact_path.exists():
            raise FileNotFoundError(f"Artifact {filename} not found")
        
        with open(artifact_path, 'rb') as f:
            return f.read()
    
    def list_artifacts(self, session_id: str) -> list:
        """
        List artifacts for a session.
        
        Args:
            session_id: Session ID
            
        Returns:
            List of artifact filenames
        """
        artifacts_dir = self.sessions_path / session_id / "artifacts"
        
        if not artifacts_dir.exists():
            return []
        
        return [f.name for f in artifacts_dir.iterdir() if f.is_file()]
    
    def delete_artifact(self, session_id: str, filename: str):
        """
        Delete an artifact.
        
        Args:
            session_id: Session ID
            filename: Artifact filename
        """
        artifact_path = self.sessions_path / session_id / "artifacts" / filename
        
        if artifact_path.exists():
            artifact_path.unlink()
    
    def get_artifact_path(self, session_id: str, filename: str) -> str:
        """
        Get the path to an artifact.
        
        Args:
            session_id: Session ID
            filename: Artifact filename
            
        Returns:
            Path to artifact
        """
        return str(self.sessions_path / session_id / "artifacts" / filename)
    
    def calculate_quota_usage(self) -> int:
        """
        Calculate total storage usage.
        
        Returns:
            Total bytes used
        """
        total_size = 0
        for dirpath, _dirnames, filenames in os.walk(self.base_path):
            for filename in filenames:
                filepath = Path(dirpath) / filename
                if filepath.is_file():
                    total_size += filepath.stat().st_size
        return total_size
    
    def enforce_quota(self, max_bytes: int) -> bool:
        """
        Enforce storage quota by cleaning up old sessions.
        
        Args:
            max_bytes: Maximum allowed storage in bytes
            
        Returns:
            True if quota enforced successfully
        """
        current_usage = self.calculate_quota_usage()
        
        if current_usage <= max_bytes:
            return True
        
        # For now, just return False to indicate quota exceeded
        # In a real implementation, this would clean up old sessions
        return False
    
    def cleanup_session(self, session_id: str):
        """
        Clean up a session directory.
        
        Args:
            session_id: Session ID
        """
        session_dir = self.sessions_path / session_id
        
        if session_dir.exists():
            shutil.rmtree(session_dir)
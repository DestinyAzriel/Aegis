"""
Model operations module
"""

from typing import Optional, Dict, Any
from pathlib import Path
import hashlib
import os

class ModelRegistry:
    """Manages AI model versions and caching."""
    
    def __init__(self, model_dir: str = "./models"):
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(exist_ok=True)
        self.cache: Dict[str, str] = {}  # model_id -> path
    
    def register_model(
        self, 
        model_id: str, 
        model_path: str, 
        version: str,
        checksum: Optional[str] = None
    ) -> str:
        """
        Register a model in the registry.
        
        Args:
            model_id: Unique identifier for the model
            model_path: Path to the model file
            version: Model version
            checksum: Optional checksum for validation
            
        Returns:
            Path to registered model
        """
        # Copy model to registry
        model_name = f"{model_id}_v{version}.onnx"
        registered_path = self.model_dir / model_name
        
        # In a real implementation, this would copy the model file
        # For now, just store the path in cache
        self.cache[model_id] = model_path
        return str(registered_path)
    
    def get_model_path(self, model_id: str) -> Optional[str]:
        """
        Get path to registered model.
        
        Args:
            model_id: Model identifier
            
        Returns:
            Path to model or None if not found
        """
        return self.cache.get(model_id)
    
    def validate_checksum(self, file_path: str, expected_checksum: str) -> bool:
        """
        Validate file checksum.
        
        Args:
            file_path: Path to file
            expected_checksum: Expected checksum
            
        Returns:
            True if checksum matches
        """
        if not os.path.exists(file_path):
            return False
            
        # Calculate file checksum
        hasher = hashlib.sha256()
        with open(file_path, 'rb') as f:
            while True:
                chunk = f.read(4096)
                if not chunk:
                    break
                hasher.update(chunk)
        
        actual_checksum = hasher.hexdigest()
        return actual_checksum == expected_checksum
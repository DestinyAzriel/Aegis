"""
MinIO client module
"""

from typing import Optional
import os

# Placeholder for MinIO imports (would be imported when needed in a real implementation)
Minio = None
S3Error = Exception

class MinIOClient:
    """Client for MinIO/S3 storage."""
    
    def __init__(
        self,
        endpoint: str,
        access_key: str,
        secret_key: str,
        bucket_name: str = "aegisrecover",
        secure: bool = True
    ):
        if Minio is None:
            raise ImportError("minio package is required for MinIOClient but not available")
        
        self.client = Minio(
            endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure
        )
        self.bucket_name = bucket_name
        self._ensure_bucket_exists()
    
    def _ensure_bucket_exists(self):
        """Ensure the bucket exists."""
        try:
            if not self.client.bucket_exists(self.bucket_name):
                self.client.make_bucket(self.bucket_name)
        except S3Error as e:
            print(f"Warning: Failed to ensure bucket exists: {e}")
    
    def upload_artifact(
        self, 
        session_id: str, 
        filename: str, 
        file_path: str,
        metadata: Optional[dict] = None
    ) -> str:
        """
        Upload an artifact to MinIO.
        
        Args:
            session_id: Session ID
            filename: Artifact filename
            file_path: Path to local file
            metadata: Optional metadata
            
        Returns:
            Object name in MinIO
        """
        object_name = f"{session_id}/artifacts/{filename}"
        
        try:
            self.client.fput_object(
                self.bucket_name,
                object_name,
                file_path,
                metadata=metadata
            )
            return object_name
        except S3Error as e:
            raise Exception(f"Failed to upload artifact: {e}")
    
    def download_artifact(
        self, 
        session_id: str, 
        filename: str, 
        file_path: str
    ):
        """
        Download an artifact from MinIO.
        
        Args:
            session_id: Session ID
            filename: Artifact filename
            file_path: Path to save file
        """
        object_name = f"{session_id}/artifacts/{filename}"
        
        try:
            self.client.fget_object(
                self.bucket_name,
                object_name,
                file_path
            )
        except S3Error as e:
            raise Exception(f"Failed to download artifact: {e}")
    
    def delete_artifact(self, session_id: str, filename: str):
        """
        Delete an artifact from MinIO.
        
        Args:
            session_id: Session ID
            filename: Artifact filename
        """
        object_name = f"{session_id}/artifacts/{filename}"
        
        try:
            self.client.remove_object(self.bucket_name, object_name)
        except S3Error as e:
            raise Exception(f"Failed to delete artifact: {e}")
    
    def list_artifacts(self, session_id: str) -> list:
        """
        List artifacts for a session.
        
        Args:
            session_id: Session ID
            
        Returns:
            List of object names
        """
        prefix = f"{session_id}/artifacts/"
        
        try:
            objects = self.client.list_objects(
                self.bucket_name,
                prefix=prefix,
                recursive=True
            )
            # Convert to list to handle iterator properly
            object_list = list(objects)
            return [obj.object_name for obj in object_list]
        except S3Error as e:
            raise Exception(f"Failed to list artifacts: {e}")
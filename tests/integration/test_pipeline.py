"""
Integration tests for the full recovery pipeline
"""

import tempfile
from pathlib import Path
import sys
from typing import cast
from datetime import datetime

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from src.core.device import list_images
from src.core.reader import read_chunk, hash_file_blake3
from src.core.fragmenter import extract_fragments
from src.core.session import SessionManager, Session

def test_full_recovery_pipeline():
    """Test the full recovery pipeline."""
    # Create temporary directory and file
    with tempfile.TemporaryDirectory() as temp_dir:
        # Create test image
        img_path = Path(temp_dir) / "test.img"
        test_data = b"Test data for recovery pipeline. " * 100  # 3000 bytes
        img_path.write_bytes(test_data)

        # 1. Device discovery
        images = list_images(temp_dir)
        assert len(images) == 1
        assert images[0].name == "test.img"

        # 2. File reading
        chunk = read_chunk(str(img_path), 0, 10)
        assert chunk == test_data[:10]

        # 3. File hashing
        file_hash = hash_file_blake3(str(img_path))
        assert isinstance(file_hash, str)
        assert len(file_hash) == 64

        # 4. Fragment extraction
        fragments = list(extract_fragments(str(img_path), window_size=100, stride=50))
        assert len(fragments) > 0

        # 5. Session management
        # Use a file-based database for testing to ensure proper initialization
        session_db_path = Path(temp_dir) / "test_sessions.db"
        session_manager = SessionManager(str(session_db_path))
        session = session_manager.create_session(str(img_path))
        assert session.session_id.startswith("s-")
        assert session.source == str(img_path)
        assert session.status == "active"

        # 6. Job creation
        job = session_manager.create_job(session.session_id)
        assert job.job_id.startswith("job-")
        assert job.session_id == session.session_id
        assert job.state == "queued"

        # 7. Artifact handling
        # This would normally happen during scanning, but we'll simulate it
        from src.core.session import ArtifactEntry
        import uuid
        
        artifact = ArtifactEntry(
            artifact_id=f"art-{str(uuid.uuid4())[:8]}",
            job_id=job.job_id,
            session_id=session.session_id,
            file_name="test.img",
            file_type="bin",
            size_bytes=len(test_data),
            offset_bytes=0,
            lba=0,
            sha256=file_hash,
            carved_at=datetime.now().isoformat(),
            recovery_score=80,
            ml_confidence=0.95
        )
        
        session_manager.add_artifact(artifact)
        
        # 8. Manifest creation
        manifest = session_manager.create_manifest(session.session_id)
        assert manifest.session_id == session.session_id
        assert manifest.source == str(img_path)
        assert len(manifest.artifacts) == 1
        assert manifest.artifacts[0].artifact_id == artifact.artifact_id

        # 9. Session completion
        session_manager.update_session(session)
        updated_session = session_manager.get_session(session.session_id)
        assert updated_session is not None
        updated_session = cast(Session, updated_session)  # Type assertion for linter
        assert updated_session.status == "completed"
        assert updated_session.ended_at is not None

        print("Full recovery pipeline test passed!")
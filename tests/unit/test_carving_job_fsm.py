"""
Unit tests for the job state machine (FSM), pause/resume transitions,
checkpoint persistence, and source identity verification.
"""

import os
import tempfile
import pytest
from pathlib import Path
from datetime import datetime

from src.core.session import (
    SessionManager,
    JobState,
    IllegalStateTransitionError,
    SourceIdentityMismatchError,
    JobCheckpoint,
)
from src.core.media.factory import open_media


@pytest.fixture
def session_mgr(tmp_path: Path):
    db_file = str(tmp_path / "test_sessions.db")
    return SessionManager(db_file)


def test_valid_fsm_lifecycle(session_mgr: SessionManager):
    """Verify normal progression: QUEUED -> RUNNING -> PAUSED -> RUNNING -> COMPLETED."""
    sess = session_mgr.create_session(source="test.raw")
    job = session_mgr.create_job(sess.session_id)
    assert job.state.upper() == JobState.QUEUED.value

    # QUEUED -> RUNNING
    job = session_mgr.transition_job_state(job.job_id, JobState.RUNNING)
    assert job.state == JobState.RUNNING.value

    # RUNNING -> PAUSED
    job = session_mgr.transition_job_state(job.job_id, JobState.PAUSED)
    assert job.state == JobState.PAUSED.value

    # PAUSED -> RUNNING
    job = session_mgr.transition_job_state(job.job_id, JobState.RUNNING)
    assert job.state == JobState.RUNNING.value

    # RUNNING -> COMPLETED
    job = session_mgr.transition_job_state(job.job_id, JobState.COMPLETED)
    assert job.state == JobState.COMPLETED.value


def test_illegal_transitions_raise(session_mgr: SessionManager):
    """Verify that forbidden transitions raise IllegalStateTransitionError."""
    sess = session_mgr.create_session(source="test.raw")
    job = session_mgr.create_job(sess.session_id)

    # QUEUED -> PAUSED (prohibited without being RUNNING first)
    with pytest.raises(IllegalStateTransitionError):
        session_mgr.transition_job_state(job.job_id, JobState.PAUSED)

    # QUEUED -> COMPLETED (prohibited)
    with pytest.raises(IllegalStateTransitionError):
        session_mgr.transition_job_state(job.job_id, JobState.COMPLETED)

    # Move to COMPLETED
    session_mgr.transition_job_state(job.job_id, JobState.RUNNING)
    session_mgr.transition_job_state(job.job_id, JobState.COMPLETED)

    # COMPLETED -> RUNNING (terminal state cannot transition)
    with pytest.raises(IllegalStateTransitionError):
        session_mgr.transition_job_state(job.job_id, JobState.RUNNING)


def test_atomic_checkpoint_persistence(session_mgr: SessionManager, tmp_path: Path):
    """Verify checkpoint save and load with atomic replace."""
    job_id = "test-job-cp-001"
    cp = JobCheckpoint(
        job_id=job_id,
        session_id="sess-001",
        source_path="disk.raw",
        source_size=1048576,
        source_header_hash="aabbcc112233",
        checkpoint_offset=524288,
        bytes_scanned=524288,
        artifacts_found=7,
        seen_offsets_count=7,
    )

    session_mgr.save_checkpoint(cp)
    loaded = session_mgr.load_checkpoint(job_id)

    assert loaded is not None
    assert loaded.job_id == job_id
    assert loaded.checkpoint_offset == 524288
    assert loaded.artifacts_found == 7


def test_source_identity_verification(session_mgr: SessionManager):
    """Verify that source identity mismatches are detected and rejected."""
    import hashlib

    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(exist_ok=True)
    img_path = str(tmp_dir / "source.img")
    tampered_path = str(tmp_dir / "tampered.img")

    try:
        data = b"\xAA" * 1024 * 1024
        Path(img_path).write_bytes(data)

        header_hash = hashlib.sha256(data[:65536]).hexdigest()

        cp = JobCheckpoint(
            job_id="job-verify-1",
            session_id="sess-1",
            source_path=img_path,
            source_size=len(data),
            source_header_hash=header_hash,
            checkpoint_offset=512,
            bytes_scanned=512,
            artifacts_found=0,
        )

        # Matching source passes
        assert session_mgr.verify_source_identity(cp, img_path) is True

        # Modified content raises SourceIdentityMismatchError
        tampered_data = b"\xBB" * 1024 * 1024
        Path(tampered_path).write_bytes(tampered_data)

        with pytest.raises(SourceIdentityMismatchError):
            session_mgr.verify_source_identity(cp, tampered_path)

    finally:
        for p in (img_path, tampered_path):
            if os.path.exists(p):
                try:
                    os.unlink(p)
                except Exception:
                    pass


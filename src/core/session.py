"""
Session management module
"""

from enum import Enum
import hashlib
from typing import List, Optional, Dict, Any, Set
from pydantic import BaseModel, Field
from pathlib import Path
import json
import sqlite3
import uuid
import os
import tempfile
from datetime import datetime


class JobState(str, Enum):
    """Forensic job lifecycle states."""
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELED = "CANCELED"


class IllegalStateTransitionError(ValueError):
    """Raised when an invalid job state transition is attempted."""
    pass


class SourceIdentityMismatchError(ValueError):
    """Raised when a resumed source media does not match its checkpoint header/size."""
    pass


VALID_JOB_TRANSITIONS: Dict[JobState, Set[JobState]] = {
    JobState.QUEUED: {JobState.RUNNING, JobState.CANCELED},
    JobState.RUNNING: {JobState.PAUSED, JobState.COMPLETED, JobState.FAILED, JobState.CANCELED},
    JobState.PAUSED: {JobState.RUNNING, JobState.CANCELED, JobState.FAILED},
    JobState.COMPLETED: set(),
    JobState.FAILED: set(),
    JobState.CANCELED: set(),
}


class JobCheckpoint(BaseModel):
    """Checkpoint metadata for pausing and resuming long-running forensic scans."""
    job_id: str
    session_id: str
    source_path: str
    source_size: int
    source_header_hash: str
    checkpoint_offset: int
    bytes_scanned: int
    artifacts_found: int
    seen_offsets_count: int = 0
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())


class ArtifactEntry(BaseModel):
    """An artifact entry in the manifest."""
    artifact_id: str
    job_id: str
    session_id: str
    file_name: str
    file_type: str
    size_bytes: int
    offset_bytes: int
    lba: int
    sha256: str
    carved_at: str
    path: Optional[str] = ""
    recovery_score: int = 100
    ml_confidence: float = 1.0
    original_filename: Optional[str] = None
    recovery_method: str = "SIGNATURE_CARVING"
    created_at_mft: Optional[str] = None
    modified_at_mft: Optional[str] = None
    accessed_at_mft: Optional[str] = None
    is_verified: int = 0
    restored_path: Optional[str] = ""


class Job(BaseModel):
    """A scanning job."""
    job_id: str
    session_id: str
    state: str
    progress: float
    scanned_sectors: int = 0
    artifacts_found: int = 0
    error_msg: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    case_id: Optional[str] = None


class Session(BaseModel):
    """A recovery session."""
    session_id: str
    source: str
    mode: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    status: str
    manifest_path: Optional[str] = None


class Manifest(BaseModel):
    """A session manifest."""
    session_id: str
    source: str
    artifacts: List[ArtifactEntry]


class SessionManager:
    """Manages recovery sessions and jobs."""
    
    def __init__(self, db_path: str = "./sessions.db"):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Initialize the sessions database with proper schema (Task 4 & 5)."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Create sessions table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    source TEXT,
                    mode TEXT,
                    started_at TIMESTAMP,
                    ended_at TIMESTAMP,
                    status TEXT,
                    manifest_path TEXT
                )
            """)
            
            # Create artifacts table (Updated for Task 5)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS artifacts (
                    artifact_id TEXT PRIMARY KEY,
                    job_id TEXT,
                    session_id TEXT,
                    file_name TEXT,
                    file_type TEXT,
                    size_bytes INTEGER,
                    offset_bytes INTEGER,
                    lba INTEGER,
                    sha256 TEXT,
                    carved_at TIMESTAMP,
                    path TEXT,
                    recovery_score INTEGER,
                    ml_confidence REAL,
                    original_filename TEXT,
                    recovery_method TEXT DEFAULT 'SIGNATURE_CARVING',
                    created_at_mft TEXT,
                    modified_at_mft TEXT,
                    accessed_at_mft TEXT,
                    is_verified INTEGER DEFAULT 0,
                    restored_path TEXT
                )
            """)
            
            # Create jobs table (Updated for Task 4)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    session_id TEXT,
                    state TEXT,
                    progress REAL,
                    scanned_sectors INTEGER DEFAULT 0,
                    artifacts_found INTEGER DEFAULT 0,
                    error_msg TEXT,
                    created_at TIMESTAMP,
                    updated_at TIMESTAMP,
                    case_id TEXT
                )
            """)
            
            # Ensure all columns exist in jobs for existing tables
            for col, col_type in [
                ("scanned_sectors", "INTEGER DEFAULT 0"),
                ("artifacts_found", "INTEGER DEFAULT 0"),
                ("error_msg", "TEXT"),
                ("case_id", "TEXT")
            ]:
                try:
                    cursor.execute(f"ALTER TABLE jobs ADD COLUMN {col} {col_type}")
                except sqlite3.OperationalError:
                    pass  # Column already exists
                    
            # Ensure all columns exist in artifacts for existing tables
            for col, col_type in [
                ("recovery_method", "TEXT DEFAULT 'SIGNATURE_CARVING'"),
                ("created_at_mft", "TEXT"),
                ("modified_at_mft", "TEXT"),
                ("accessed_at_mft", "TEXT"),
                ("is_verified", "INTEGER DEFAULT 0"),
                ("restored_path", "TEXT")
            ]:
                try:
                    cursor.execute(f"ALTER TABLE artifacts ADD COLUMN {col} {col_type}")
                except sqlite3.OperationalError:
                    pass  # Column already exists
            
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Error initializing database: {e}")
            raise
    
    def create_session(self, source: str, mode: str = "quick") -> Session:
        session = Session(
            session_id=f"s-{str(uuid.uuid4())[:4]}",
            source=source,
            mode=mode,
            started_at=datetime.now(),
            status="active"
        )
        self._save_session(session)
        return session
    
    def _save_session(self, session: Session):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO sessions 
            (session_id, source, mode, started_at, ended_at, status, manifest_path)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            session.session_id, session.source, session.mode,
            session.started_at.isoformat(),
            session.ended_at.isoformat() if session.ended_at else None,
            session.status, session.manifest_path
        ))
        conn.commit()
        conn.close()

    def get_session(self, session_id: str) -> Optional[Session]:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return Session(
                session_id=row[0], source=row[1], mode=row[2],
                started_at=datetime.fromisoformat(row[3]),
                ended_at=datetime.fromisoformat(row[4]) if row[4] else None,
                status=row[5], manifest_path=row[6]
            )
        return None

    def create_job(self, session_id: str) -> Job:
        job = Job(
            job_id=f"job-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:4]}",
            session_id=session_id,
            state="queued",
            progress=0.0,
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        self._save_job(job)
        return job
    
    def _save_job(self, job: Job):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO jobs 
            (job_id, session_id, state, progress, scanned_sectors, artifacts_found, error_msg, created_at, updated_at, case_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            job.job_id, job.session_id, job.state, job.progress,
            job.scanned_sectors, job.artifacts_found, job.error_msg,
            job.created_at.isoformat(), job.updated_at.isoformat(),
            job.case_id
        ))
        conn.commit()
        conn.close()

    def get_job(self, job_id: str) -> Optional[Job]:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return Job(
                job_id=row[0], session_id=row[1], state=row[2], progress=row[3],
                scanned_sectors=row[4], artifacts_found=row[5], error_msg=row[6],
                created_at=datetime.fromisoformat(row[7]),
                updated_at=datetime.fromisoformat(row[8]),
                case_id=row[9] if len(row) > 9 else None
            )
        return None

    def update_job(self, job: Job):
        job.updated_at = datetime.now()
        self._save_job(job)

    def transition_job_state(self, job_id: str, new_state: JobState, reason: str = "") -> Job:
        """
        Transition a job into a new state according to the formal state transition table.
        Raises IllegalStateTransitionError if the requested transition is prohibited.
        """
        job = self.get_job(job_id)
        if not job:
            raise ValueError(f"Job not found: {job_id}")

        # Normalize current state string to JobState enum
        curr_state_str = job.state.upper()
        if curr_state_str == "CANCELLED":
            curr_state_str = "CANCELED"
        try:
            curr_state = JobState(curr_state_str)
        except ValueError:
            curr_state = JobState.QUEUED

        target_state = new_state if isinstance(new_state, JobState) else JobState(new_state.upper())

        valid_targets = VALID_JOB_TRANSITIONS.get(curr_state, set())
        if target_state not in valid_targets:
            raise IllegalStateTransitionError(
                f"Illegal state transition for job {job_id}: cannot transition from {curr_state.value} to {target_state.value}"
            )

        job.state = target_state.value
        if reason and not job.error_msg:
            job.error_msg = reason
        self.update_job(job)

        # Audit log integration
        try:
            from src.security.audit import AuditLogger
            audit = AuditLogger()
            audit.log_action(
                actor="system",
                action="JOB_STATE_TRANSITION",
                session_id=job.session_id,
                details={
                    "job_id": job_id,
                    "previous_state": curr_state.value,
                    "new_state": target_state.value,
                    "reason": reason,
                },
            )
        except Exception as e:
            # Fault isolation: audit logging failure does not halt state machine
            pass

        return job

    def get_checkpoint_path(self, job_id: str) -> Path:
        """Return the canonical checkpoint file path for a job."""
        cp_dir = Path(self.db_path).parent / "checkpoints"
        cp_dir.mkdir(parents=True, exist_ok=True)
        return cp_dir / f"{job_id}.checkpoint.json"

    def save_checkpoint(self, checkpoint: JobCheckpoint) -> None:
        """
        Persist a job checkpoint using atomic file write (temp + fsync + replace).
        Guarantees crash-resilience.
        """
        target_path = self.get_checkpoint_path(checkpoint.job_id)
        temp_dir = target_path.parent
        temp_file = temp_dir / f".{checkpoint.job_id}_{uuid.uuid4().hex[:6]}.tmp"

        payload = checkpoint.model_dump_json(indent=2)
        with open(temp_file, "w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())

        os.replace(temp_file, target_path)

    def load_checkpoint(self, job_id: str) -> Optional[JobCheckpoint]:
        """Load the persisted checkpoint for a job if available."""
        target_path = self.get_checkpoint_path(job_id)
        if not target_path.exists():
            return None
        try:
            with open(target_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return JobCheckpoint(**data)
        except Exception:
            return None

    def verify_source_identity(self, checkpoint: JobCheckpoint, current_source_path: str) -> bool:
        """
        Verify that the source media being resumed exactly matches the source media
        from which the checkpoint was taken (byte size and header SHA-256 match).
        Raises SourceIdentityMismatchError on mismatch.
        """
        from src.core.media.factory import open_media

        with open_media(current_source_path) as media:
            if media.size != checkpoint.source_size:
                raise SourceIdentityMismatchError(
                    f"Source size mismatch on resume: expected {checkpoint.source_size} bytes, got {media.size} bytes"
                )
            header_sample = media.read_at(0, min(65536, media.size))
            calc_hash = hashlib.sha256(header_sample).hexdigest()
            if calc_hash != checkpoint.source_header_hash:
                raise SourceIdentityMismatchError(
                    f"Source header hash mismatch on resume: media content has changed since checkpoint"
                )

        return True

    def add_artifact(self, artifact: ArtifactEntry):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO artifacts 
            (artifact_id, job_id, session_id, file_name, file_type, size_bytes, offset_bytes, lba, sha256, carved_at, path, recovery_score, ml_confidence, original_filename, recovery_method, created_at_mft, modified_at_mft, accessed_at_mft, is_verified, restored_path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            artifact.artifact_id, artifact.job_id, artifact.session_id,
            artifact.file_name, artifact.file_type, artifact.size_bytes,
            artifact.offset_bytes, artifact.lba, artifact.sha256,
            artifact.carved_at, artifact.path, artifact.recovery_score, artifact.ml_confidence,
            artifact.original_filename, artifact.recovery_method, artifact.created_at_mft,
            artifact.modified_at_mft, artifact.accessed_at_mft, artifact.is_verified,
            artifact.restored_path
        ))
        conn.commit()
        conn.close()

    def get_artifact(self, artifact_id: str) -> Optional[ArtifactEntry]:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM artifacts WHERE artifact_id = ?", (artifact_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return ArtifactEntry(
                artifact_id=row[0], job_id=row[1], session_id=row[2],
                file_name=row[3], file_type=row[4], size_bytes=row[5],
                offset_bytes=row[6], lba=row[7], sha256=row[8],
                carved_at=row[9], path=row[10], recovery_score=row[11], ml_confidence=row[12],
                original_filename=row[13], recovery_method=row[14], created_at_mft=row[15],
                modified_at_mft=row[16], accessed_at_mft=row[17], is_verified=row[18],
                restored_path=row[19] if len(row) > 19 else ""
            )
        return None

    def get_artifacts(self, job_id: Optional[str] = None, session_id: Optional[str] = None, limit: int = 50, offset: int = 0) -> List[ArtifactEntry]:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        if job_id:
            cursor.execute("SELECT * FROM artifacts WHERE job_id = ? LIMIT ? OFFSET ?", (job_id, limit, offset))
        elif session_id:
            cursor.execute("SELECT * FROM artifacts WHERE session_id = ? LIMIT ? OFFSET ?", (session_id, limit, offset))
        else:
            cursor.execute("SELECT * FROM artifacts LIMIT ? OFFSET ?", (limit, offset))
        
        rows = cursor.fetchall()
        conn.close()
        return [ArtifactEntry(
            artifact_id=row[0], job_id=row[1], session_id=row[2],
            file_name=row[3], file_type=row[4], size_bytes=row[5],
            offset_bytes=row[6], lba=row[7], sha256=row[8],
            carved_at=row[9], path=row[10], recovery_score=row[11], ml_confidence=row[12],
            original_filename=row[13], recovery_method=row[14], created_at_mft=row[15],
            modified_at_mft=row[16], accessed_at_mft=row[17], is_verified=row[18],
            restored_path=row[19] if len(row) > 19 else ""
        ) for row in rows]

    def list_sessions(self) -> List[Session]:
        """List all historical forensic sessions."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sessions ORDER BY started_at DESC")
        rows = cursor.fetchall()
        conn.close()
        return [
            Session(
                session_id=row[0], source=row[1], mode=row[2],
                started_at=datetime.fromisoformat(row[3]),
                ended_at=datetime.fromisoformat(row[4]) if row[4] else None,
                status=row[5], manifest_path=row[6]
            )
            for row in rows
        ]

    def update_session(self, session: Session):
        """Update an existing session."""
        session.ended_at = datetime.now()
        session.status = "completed"
        self._save_session(session)

    def create_manifest(self, session_id: str) -> Manifest:
        """Create a manifest for a session."""
        session = self.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")
        artifacts = self.get_artifacts(session_id=session_id, limit=1000)
        return Manifest(
            session_id=session.session_id,
            source=session.source,
            artifacts=artifacts
        )

    def get_artifact_count(self, session_id: Optional[str] = None) -> int:
        """Get total number of artifacts for a session."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        if session_id:
            cursor.execute("SELECT COUNT(*) FROM artifacts WHERE session_id = ?", (session_id,))
        else:
            cursor.execute("SELECT COUNT(*) FROM artifacts")
        count = cursor.fetchone()[0]
        conn.close()
        return count
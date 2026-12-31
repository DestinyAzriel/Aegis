"""
Tests for Artifact Repair REST API endpoints.

Tests POST /api/artifacts/{id}/repair and GET /api/artifacts/{id}/repairs.
"""

import os
import uuid
from pathlib import Path
import pytest

os.environ["AEGIS_TEST_MODE"] = "1"

from fastapi.testclient import TestClient
from src.service.server import app, session_manager, ACTIVE_AUTH_TOKEN
from src.core.session import Session, ArtifactEntry, Job
from tests.fixtures.make_carve_images import generate_sample_jpeg
from tests.fixtures.corrupt import strip_jpeg_eoi


@pytest.fixture
def auth_headers():
    return {
        "Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}",
        "Host": "127.0.0.1:8002",
    }


@pytest.fixture
def client():
    return TestClient(app)


def test_api_artifact_repair_endpoint(client, auth_headers):
    # 1. Create a synthetic image file with a damaged JPEG
    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    img_file = tmp_dir / "test_api_repair_source.raw"

    jpeg_data = generate_sample_jpeg(32, 32)
    damaged_jpeg = strip_jpeg_eoi(jpeg_data)

    img_file.write_bytes(damaged_jpeg)

    # 2. Register session and artifact in session_manager
    session = session_manager.create_session(source=str(img_file), mode="EXPERT")
    session_id = session.session_id
    job = session_manager.create_job(session_id=session_id)
    job_id = job.job_id
    artifact_id = f"test_art_{uuid.uuid4().hex[:8]}"

    art = ArtifactEntry(
        artifact_id=artifact_id,
        job_id=job_id,
        session_id=session_id,
        file_name="damaged.jpg",
        file_type="JPEG",
        size_bytes=len(damaged_jpeg),
        offset_bytes=0,
        lba=0,
        sha256="damaged_hash",
        carved_at="2026-11-13T00:00:00Z",
        path="",
        recovery_score=50,
        ml_confidence=0.5,
        original_filename="damaged.jpg",
        recovery_method="CARVER",
        is_verified=False,
    )
    session_manager.add_artifact(art)

    # 3. Call POST /api/artifacts/{artifact_id}/repair
    resp = client.post(f"/api/artifacts/{artifact_id}/repair", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "REPAIRED_VERIFIED"
    assert data["verification_passed"] is True
    assert data["repaired_artifact_id"] is not None

    # 4. Call GET /api/artifacts/{artifact_id}/repairs
    rep_resp = client.get(f"/api/artifacts/{artifact_id}/repairs", headers=auth_headers)
    assert rep_resp.status_code == 200
    rep_data = rep_resp.json()
    assert len(rep_data["repairs"]) >= 1
    assert rep_data["repairs"][0]["status"] == "REPAIRED_VERIFIED"

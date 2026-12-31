"""
API contract tests for filesystem-aware endpoints:
- GET  /api/sessions/{id}/fs/volumes
- GET  /api/sessions/{id}/fs/children
- GET  /api/sessions/{id}/fs/node/{node_id}
- GET  /api/sessions/{id}/fs/timeline
- POST /api/sessions/{id}/fs/restore
"""

from __future__ import annotations

import os
import sys
import tempfile
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.service.server import app, session_manager, ACTIVE_AUTH_TOKEN
from tests.fixtures.make_fs_images import make_ntfs_volume


@pytest.fixture(scope="module")
def client():
    with TestClient(app, base_url="http://127.0.0.1:8002") as c:
        yield c


@pytest.fixture(scope="module")
def auth_headers():
    return {
        "Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}",
        "Host": "127.0.0.1:8002",
    }


@pytest.fixture(scope="module")
def ntfs_session():
    # Create synthetic NTFS volume
    path, truth = make_ntfs_volume()
    # Create session via session_manager
    session_id = f"test_fs_session_{os.getpid()}"
    session = session_manager.create_session(source=path, mode="FORENSIC")
    yield session.session_id, path, truth
    try:
        os.unlink(path)
    except OSError:
        pass


class TestFilesystemApiVolumes:
    def test_get_volumes(self, client, auth_headers, ntfs_session):
        session_id, path, truth = ntfs_session
        resp = client.get(f"/api/sessions/{session_id}/fs/volumes", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "volumes" in data
        assert len(data["volumes"]) >= 1
        assert data["volumes"][0]["fs_type"] == "NTFS"

    def test_get_volumes_unknown_session(self, client, auth_headers):
        resp = client.get("/api/sessions/nonexistent_session_9999/fs/volumes", headers=auth_headers)
        assert resp.status_code == 404


class TestFilesystemApiChildren:
    def test_get_children_root(self, client, auth_headers, ntfs_session):
        session_id, path, truth = ntfs_session
        resp = client.get(f"/api/sessions/{session_id}/fs/children", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "children" in data
        assert "cursor" in data
        assert len(data["children"]) > 0

    def test_get_children_search(self, client, auth_headers, ntfs_session):
        session_id, path, truth = ntfs_session
        resp = client.get(f"/api/sessions/{session_id}/fs/children?q=hello", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert any("hello" in c["name"].lower() for c in data["children"])


class TestFilesystemApiNode:
    def test_get_node_detail(self, client, auth_headers, ntfs_session):
        session_id, path, truth = ntfs_session
        # Get children first to find a valid node_id
        c_resp = client.get(f"/api/sessions/{session_id}/fs/children", headers=auth_headers)
        assert c_resp.status_code == 200
        children = c_resp.json()["children"]
        assert len(children) > 0
        target = children[0]
        node_id = target["node_id"]

        resp = client.get(f"/api/sessions/{session_id}/fs/node/{node_id}", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "node" in data
        assert data["node"]["node_id"] == node_id
        assert "recoverability" in data["node"]


class TestFilesystemApiRestore:
    def test_restore_node(self, client, auth_headers, ntfs_session, tmp_path):
        session_id, path, truth = ntfs_session
        # Find hello.txt
        c_resp = client.get(f"/api/sessions/{session_id}/fs/children?q=hello", headers=auth_headers)
        assert c_resp.status_code == 200
        nodes = c_resp.json()["children"]
        hello_node = next((n for n in nodes if "hello" in n["name"].lower()), None)
        assert hello_node is not None

        restore_dir = str(tmp_path / "restored")
        req_body = {
            "node_id": hello_node["node_id"],
            "destination_path": restore_dir,
        }
        resp = client.post(f"/api/sessions/{session_id}/fs/restore", json=req_body, headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "SUCCESS"
        assert "extracted" in data
        assert os.path.exists(data["extracted"]["output_path"])
        # Check restored content
        with open(data["extracted"]["output_path"], "rb") as f:
            content = f.read()
        assert content == b"Hello World"

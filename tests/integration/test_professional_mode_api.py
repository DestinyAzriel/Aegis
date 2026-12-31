"""
Comprehensive tests & ground-truth E2E verification for Professional Mode API (/api/pro/*).

Covers:
1. Authentication (401) & Role-based Access Control (Auditor read-only -> 403 on mutations).
2. Strict Pydantic validation (extra="forbid" -> 422, unsafe restore destination -> 400).
3. Ground-truth E2E on a synthetic FAT32 disk image:
   create case -> attach source -> scan -> tree & pseudo-branches -> artifact query & facets ->
   hex range == source bytes -> search & strings -> inspector & classifier honesty ->
   sector map LOD -> bulk restore -> verify == VERIFIED -> export verifier bundle ->
   report generation (HTML autoescaping + CSV) -> tools/aegis_verify.py passes (exit 0) ->
   1-byte tamper -> tools/aegis_verify.py fails (exit 1) and /audit/verify returns TAMPERED.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AEGIS_TEST_MODE", "1")

from src.security.rbac import Role
from src.service.server import ACTIVE_AUTH_TOKEN, GLOBAL_TOKEN_MGR, app
from tests.fixtures.make_fs_images import make_fat32_volume


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _admin_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {ACTIVE_AUTH_TOKEN}"}


def _role_headers(role: Role, actor: str) -> dict[str, str]:
    tok = GLOBAL_TOKEN_MGR.issue_token(role=role, actor=actor, ttl_seconds=600)
    return {"Authorization": f"Bearer {tok}"}


def test_pro_auth_and_auditor_readonly(client: TestClient, tmp_path: Path):
    # Unauthenticated -> 401
    r = client.get("/api/pro/cases")
    assert r.status_code == 401

    auditor_hdr = _role_headers(Role.AUDITOR, "auditor_jane")
    examiner_hdr = _role_headers(Role.EXAMINER, "examiner_bob")

    # Auditor cannot create case -> 403
    r = client.post(
        "/api/pro/cases",
        headers=auditor_hdr,
        json={"title": "Test Case", "examiner": "Bob"},
    )
    assert r.status_code == 403
    assert r.json()["detail"]["error"] == "INSUFFICIENT_ROLE"

    # Examiner creates case -> 200
    r = client.post(
        "/api/pro/cases",
        headers=examiner_hdr,
        json={"title": "Auth Test <script>alert(1)</script>", "examiner": "Bob"},
    )
    assert r.status_code == 200, r.text
    case_id = r.json()["case_id"]

    # Auditor CAN read cases, audit, verify, and preview reports
    assert client.get("/api/pro/cases", headers=auditor_hdr).status_code == 200
    assert client.get(f"/api/pro/cases/{case_id}", headers=auditor_hdr).status_code == 200
    assert client.get(f"/api/pro/cases/{case_id}/audit", headers=auditor_hdr).status_code == 200
    assert client.post(f"/api/pro/cases/{case_id}/audit/verify", headers=auditor_hdr).status_code == 200

    # HTML autoescaping check on report preview
    prev = client.post(
        f"/api/pro/cases/{case_id}/reports/preview",
        headers=auditor_hdr,
        json={"template_id": "forensic_case_report"},
    )
    assert prev.status_code == 200
    assert "<script>alert(1)</script>" not in prev.json()["html"]
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in prev.json()["html"]

    # Auditor CANNOT update case, generate report, or export verifier bundle
    assert client.patch(f"/api/pro/cases/{case_id}", headers=auditor_hdr, json={"archived": True}).status_code == 403
    assert client.post(f"/api/pro/cases/{case_id}/reports/generate", headers=auditor_hdr, json={}).status_code == 403
    assert client.post(f"/api/pro/cases/{case_id}/audit/verifier-bundle", headers=auditor_hdr).status_code == 403

    # Strict validation (extra="forbid") -> 422
    assert (
        client.post(
            "/api/pro/cases",
            headers=examiner_hdr,
            json={"title": "X", "examiner": "Y", "unexpected_field": 1},
        ).status_code
        == 422
    )


def test_pro_ground_truth_e2e_and_tamper_detection(client: TestClient, tmp_path: Path):
    img_path_str, truth = make_fat32_volume(str(tmp_path / "synth_fat32.img"))
    img_path = Path(img_path_str)
    img_bytes = img_path.read_bytes()
    img_sha = hashlib.sha256(img_bytes).hexdigest()

    hdr = _admin_headers()

    # 1. Create case
    c_resp = client.post(
        "/api/pro/cases",
        headers=hdr,
        json={
            "title": "Synthetic FAT32 E2E",
            "examiner": "D. Examiner",
            "organisation": "Lab Unit",
        },
    )
    assert c_resp.status_code == 200, c_resp.text
    case_id = c_resp.json()["case_id"]

    # 2. Attach synthetic image read-only
    s_resp = client.post(
        f"/api/pro/cases/{case_id}/sources",
        headers=hdr,
        json={
            "source_path": str(img_path),
            "label": "Synthetic FAT32",
            "acquisition_hash": img_sha,
        },
    )
    assert s_resp.status_code == 200, s_resp.text
    media_id = s_resp.json()["media_id"]
    assert s_resp.json()["size_bytes"] == len(img_bytes)

    # 3. Scan asynchronously through ReadOnlyMedia and poll until completed
    scan_resp = client.post(
        f"/api/pro/cases/{case_id}/scan/start",
        headers=hdr,
        json={"media_id": media_id},
    )
    assert scan_resp.status_code == 200, scan_resp.text
    import time
    scan_state = scan_resp.json()
    for _ in range(100):
        if scan_state.get("status") in ("completed", "failed", "stopped"):
            break
        time.sleep(0.1)
        scan_state = client.get(f"/api/pro/cases/{case_id}", headers=hdr).json()["scan_state"]
    assert scan_state["status"] == "completed", scan_state
    assert scan_state["artifacts_found"] >= 1

    # 4. Evidence tree & pseudo-branches
    tree_root = client.get(f"/api/pro/cases/{case_id}/tree", headers=hdr)
    assert tree_root.status_code == 200
    vol_id = tree_root.json()["nodes"][0]["id"]
    tree_children = client.get(
        f"/api/pro/cases/{case_id}/tree",
        headers=hdr,
        params={"parent_id": vol_id},
    )
    assert tree_children.status_code == 200
    names = [n["name"] for n in tree_children.json()["nodes"]]
    assert "Unallocated space (carved)" in names
    assert "Unpartitioned gap" in names

    # 5. Query artifacts & facets
    q_resp = client.get(f"/api/pro/cases/{case_id}/artifacts", headers=hdr)
    assert q_resp.status_code == 200
    arts = q_resp.json()["items"]
    assert len(arts) >= 1
    assert "facets" in q_resp.json()
    target_art = arts[0]

    # 6. Hex range == exact source bytes
    hex_resp = client.get(
        f"/api/pro/cases/{case_id}/media/{media_id}/hex",
        headers=hdr,
        params={"offset": 0, "length": 512, "align": True},
    )
    assert hex_resp.status_code == 200
    assert bytes.fromhex(hex_resp.json()["hex"]) == img_bytes[:512]

    # 7. Search & strings extraction
    search_resp = client.get(
        f"/api/pro/cases/{case_id}/media/{media_id}/search",
        headers=hdr,
        params={"query": "MSWIN4.1", "encoding": "ascii"},
    )
    assert search_resp.status_code == 200
    assert search_resp.json()["count"] >= 1

    str_resp = client.get(
        f"/api/pro/cases/{case_id}/media/{media_id}/strings",
        headers=hdr,
        params={"offset": 0, "length": 512, "min_len": 4},
    )
    assert str_resp.status_code == 200
    assert any("MSWIN4.1" in s["value"] for s in str_resp.json()["strings"])

    # 8. Inspector + classifier honesty (no classifier attached -> null)
    insp_resp = client.get(
        f"/api/pro/cases/{case_id}/artifacts/{target_art['id']}/inspector",
        headers=hdr,
    )
    assert insp_resp.status_code == 200
    assert insp_resp.json()["classifier_hint"] is None

    # 9. Sector map LOD
    sm_resp = client.get(
        f"/api/pro/cases/{case_id}/media/{media_id}/sectormap",
        headers=hdr,
        params={"zoom": 0, "tile_count": 32},
    )
    assert sm_resp.status_code == 200
    assert len(sm_resp.json()["tiles"]) > 0

    # 10. Unsafe restore onto source media -> 400
    unsafe_resp = client.post(
        f"/api/pro/cases/{case_id}/artifacts/bulk",
        headers=hdr,
        json={
            "artifact_ids": [target_art["id"]],
            "action": "restore",
            "destination_dir": str(img_path),
        },
    )
    assert unsafe_resp.status_code == 400

    # 11. Safe bulk restore into case folder
    rest_resp = client.post(
        f"/api/pro/cases/{case_id}/artifacts/bulk",
        headers=hdr,
        json={"artifact_ids": [target_art["id"]], "action": "restore"},
    )
    assert rest_resp.status_code == 200
    restored_path = Path(rest_resp.json()["files"][0]["path"])
    assert restored_path.exists()

    # 12. Verify case integrity -> VERIFIED
    ver_resp = client.post(f"/api/pro/cases/{case_id}/audit/verify", headers=hdr)
    assert ver_resp.status_code == 200
    assert ver_resp.json()["status"] == "VERIFIED"

    # 13. Export verifier bundle & generate report
    bun_resp = client.post(f"/api/pro/cases/{case_id}/audit/verifier-bundle", headers=hdr)
    assert bun_resp.status_code == 200
    case_dir = Path(bun_resp.json()["bundle_dir"])
    assert (case_dir / "aegis_verify.py").exists()

    rep_resp = client.post(
        f"/api/pro/cases/{case_id}/reports/generate",
        headers=hdr,
        json={"format": "html"},
    )
    assert rep_resp.status_code == 200
    assert Path(rep_resp.json()["report_path"]).exists()

    # 14. Run standalone tools/aegis_verify.py on case folder -> exit 0
    proc_ok = subprocess.run(
        [sys.executable, str(case_dir / "aegis_verify.py"), str(case_dir)],
        capture_output=True,
        text=True,
    )
    assert proc_ok.returncode == 0, proc_ok.stdout + proc_ok.stderr

    # 15. One-byte tamper on restored artifact -> verifier FAILS (exit 1) & API returns TAMPERED
    data = bytearray(restored_path.read_bytes())
    if len(data) == 0:
        data.append(0xFF)
    else:
        data[0] ^= 0xFF
    restored_path.write_bytes(bytes(data))

    proc_tamper = subprocess.run(
        [sys.executable, str(case_dir / "aegis_verify.py"), str(case_dir)],
        capture_output=True,
        text=True,
    )
    assert proc_tamper.returncode == 1, proc_tamper.stdout + proc_tamper.stderr

    ver_tamper = client.post(f"/api/pro/cases/{case_id}/audit/verify", headers=hdr)
    assert ver_tamper.status_code == 200
    assert ver_tamper.json()["status"] == "TAMPERED"


def test_pro_scan_carves_unallocated_and_hashes(client: TestClient, tmp_path: Path):
    """Verify Professional Mode Phase 2 FS_AWARE carving emits and hashes unallocated JPEGs."""
    import blake3
    import io
    from PIL import Image

    img_path_str, _ = make_fat32_volume(str(tmp_path / "synth_carve_fat32.img"))
    img_path = Path(img_path_str)

    # Generate a real valid JPEG and place it in unallocated space near the end of the volume
    jpeg_buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(30, 120, 210)).save(jpeg_buf, format="JPEG", quality=90)
    jpeg_bytes = jpeg_buf.getvalue()
    expected_sha = hashlib.sha256(jpeg_bytes).hexdigest()
    expected_b3 = blake3.blake3(jpeg_bytes).hexdigest()

    vol = bytearray(img_path.read_bytes())
    # Place at a sector-aligned offset well past the allocated clusters (sector 500 = 256000 bytes)
    carve_offset = 500 * 512
    assert carve_offset + len(jpeg_bytes) <= len(vol)
    vol[carve_offset : carve_offset + len(jpeg_bytes)] = jpeg_bytes
    img_path.write_bytes(bytes(vol))

    hdr = _admin_headers()

    c_resp = client.post(
        "/api/pro/cases",
        headers=hdr,
        json={"title": "Pro Carving E2E", "examiner": "D. Examiner"},
    )
    assert c_resp.status_code == 200, c_resp.text
    case_id = c_resp.json()["case_id"]

    s_resp = client.post(
        f"/api/pro/cases/{case_id}/sources",
        headers=hdr,
        json={"source_path": str(img_path), "label": "Carve Test FAT32"},
    )
    assert s_resp.status_code == 200, s_resp.text
    media_id = s_resp.json()["media_id"]

    scan_resp = client.post(
        f"/api/pro/cases/{case_id}/scan/start",
        headers=hdr,
        json={"media_id": media_id},
    )
    assert scan_resp.status_code == 200, scan_resp.text
    import time
    scan_state = scan_resp.json()
    for _ in range(100):
        if scan_state.get("status") in ("completed", "failed", "stopped"):
            break
        time.sleep(0.1)
        scan_state = client.get(f"/api/pro/cases/{case_id}", headers=hdr).json()["scan_state"]
    assert scan_state["status"] == "completed", scan_state

    stages = {s["name"]: s["state"] for s in scan_state["stages"]}
    assert stages["Signature carving"] == "done"
    assert stages["Validation and hashing"] == "done"

    # Query carved pseudo-branch artifacts
    q_resp = client.get(
        f"/api/pro/cases/{case_id}/artifacts",
        headers=hdr,
        params={"tree_node_id": "PSEUDO-UNALLOCATED-CARVED"},
    )
    assert q_resp.status_code == 200
    carved_items = q_resp.json()["items"]
    assert len(carved_items) >= 1, f"Expected carved JPEG, got: {carved_items}"

    jpg_hits = [a for a in carved_items if a.get("sha256") == expected_sha]
    assert len(jpg_hits) == 1, f"Expected exact SHA-256 match in carved items: {carved_items}"
    hit = jpg_hits[0]
    assert hit["state"] == "CARVED"
    assert hit["source"] == "carved"
    assert hit["blake3"] == expected_b3

    # Restore carved hit and verify bytes match exactly
    rest_resp = client.post(
        f"/api/pro/cases/{case_id}/artifacts/bulk",
        headers=hdr,
        json={"artifact_ids": [hit["id"]], "action": "restore"},
    )
    assert rest_resp.status_code == 200
    restored_path = Path(rest_resp.json()["files"][0]["path"])
    assert restored_path.read_bytes() == jpeg_bytes

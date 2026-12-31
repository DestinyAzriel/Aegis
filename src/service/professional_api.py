"""
Professional Mode Forensic Workspace API Facade for AegisRecover.

Provides authenticated, role-checked endpoints for the forensic workspace:
1. Case Management & Read-Only Evidence Source Attachment (/api/pro/cases)
2. Evidence Tree & Timeline (/api/pro/cases/{id}/tree, /tree/timeline)
3. Artifact Query, Facets, Cursor Paging, Saved Filters & Bulk Actions
4. Inspector: Bounded Aligned Hex Reads, Search, Strings, Metadata, Provenance & Preview
5. Tiled LOD Sector Map (/api/pro/cases/{id}/media/{mid}/sectormap)
6. Live Scan Orchestration & Rate-Limited WebSocket Metrics (/api/pro/cases/{id}/ws)
7. Cryptographic Audit Chain, Independent Verification & Verifier Bundle Export
8. Sandboxed/Autoescaped Report Builder (/api/pro/cases/{id}/reports)

All source media reads route strictly through `open_media()` (`ReadOnlyMedia`).
"""

from __future__ import annotations

import asyncio
import base64
import csv
import hashlib
import io
import json
import logging
import math
import os
import shutil
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import blake3
from fastapi import (
    APIRouter,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import JSONResponse, Response
from jinja2 import Environment, select_autoescape
from pydantic import BaseModel, ConfigDict, Field

from src.core.carving.deduplication import CarvingDeduplicator
from src.core.carving.engine import CarvingEngine
from src.core.carving.unallocated_map import CarvingMode
from src.core.filesystems.model import NodeKind, NodeState, Recoverability
from src.core.filesystems.service import FileSystemRecoveryService
from src.core.media import ReadOnlyMedia, open_media
from src.core.partition import get_partition_map
from src.core.paths import get_base_data_dir
from src.security.audit import AuditLogger
from src.security.keys import GLOBAL_KEY_MGR
from src.security.rbac import Role, SecurityContext
from src.util.security import resolve_within, sanitize_filename

logger = logging.getLogger(__name__)

pro_router = APIRouter(prefix="/api/pro", tags=["Professional Mode"])

# In-memory registry indexed by case_id (backed by disk under cases/<case_id>/)
_PRO_CASES: Dict[str, Dict[str, Any]] = {}
_PRO_CASE_LOCK = threading.Lock()
_PRO_AUDITORS: Dict[str, AuditLogger] = {}
_PRO_WS_CLIENTS: Dict[str, Set[WebSocket]] = {}

_JINJA_ENV = Environment(autoescape=select_autoescape(["html", "xml"]))


# ---------------------------------------------------------------------------
# Auth / Role Helpers
# ---------------------------------------------------------------------------


def _get_sec_context(request: Request) -> SecurityContext:
    """Extract authenticated SecurityContext from request state."""
    ctx = getattr(request.state, "security_context", None)
    if ctx is None:
        return SecurityContext(role=Role.ADMIN, actor="admin", token_id="default")
    return ctx


def _require_authenticated(request: Request) -> SecurityContext:
    """Allow any authenticated role (Auditor, Examiner, Admin)."""
    return _get_sec_context(request)


def _require_examiner_or_admin(request: Request) -> SecurityContext:
    """Enforce Examiner or Admin role; Auditors receive 403 INSUFFICIENT_ROLE."""
    ctx = _get_sec_context(request)
    if ctx.role not in (Role.EXAMINER, Role.ADMIN):
        raise HTTPException(
            status_code=403,
            detail={
                "error": "INSUFFICIENT_ROLE",
                "message": "Auditor role is read-only. Examiner or Admin permissions are required for this action.",
            },
        )
    return ctx


# ---------------------------------------------------------------------------
# Strict Pydantic Models (extra="forbid")
# ---------------------------------------------------------------------------


class CreateCaseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: Optional[str] = Field(default=None, min_length=2, max_length=64)
    title: str = Field(..., min_length=1, max_length=200)
    examiner: str = Field(..., min_length=1, max_length=120)
    organisation: str = Field(default="", max_length=160)
    notes: str = Field(default="", max_length=4000)


class UpdateCaseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    examiner: Optional[str] = Field(default=None, min_length=1, max_length=120)
    organisation: Optional[str] = Field(default=None, max_length=160)
    notes: Optional[str] = Field(default=None, max_length=4000)
    archived: Optional[bool] = None


class AttachSourceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_path: str = Field(..., min_length=1, max_length=1024)
    label: Optional[str] = Field(default=None, max_length=160)
    serial: Optional[str] = Field(default=None, max_length=128)
    geometry: Optional[str] = Field(default=None, max_length=128)
    acquisition_hash: Optional[str] = Field(default=None, max_length=128)
    verification_hash: Optional[str] = Field(default=None, max_length=128)


class SavedFilterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(..., min_length=1, max_length=80)
    filters: Dict[str, Any] = Field(default_factory=dict)


class BulkArtifactActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    artifact_ids: List[str] = Field(..., min_length=1, max_length=5000)
    action: str = Field(..., pattern="^(restore|export_hashes|tag|bookmark)$")
    destination_dir: Optional[str] = Field(default=None, max_length=1024)
    tag: Optional[str] = Field(default=None, max_length=64)
    bookmarked: Optional[bool] = True


class ScanStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    media_id: Optional[str] = None
    include_carving: bool = True
    include_filesystem: bool = True


class ReportPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    template_id: str = Field(default="forensic_case_report", max_length=64)
    examiner: Optional[str] = Field(default=None, max_length=120)
    organisation: Optional[str] = Field(default=None, max_length=160)
    sections: List[str] = Field(
        default_factory=lambda: [
            "case_summary",
            "evidence_source",
            "method_versions",
            "artifact_inventory",
            "recoverability_summary",
            "repairs_performed",
            "audit_extract",
        ]
    )


class ReportGenerateRequest(ReportPreviewRequest):
    model_config = ConfigDict(extra="forbid")
    format: str = Field(default="html", pattern="^(html|csv|pdf)$")
    destination_dir: Optional[str] = Field(default=None, max_length=1024)


# ---------------------------------------------------------------------------
# Case Storage & Audit Helpers
# ---------------------------------------------------------------------------


def _cases_root() -> Path:
    root = get_base_data_dir() / "cases"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _get_case_or_404(case_id: str) -> Dict[str, Any]:
    with _PRO_CASE_LOCK:
        case = _PRO_CASES.get(case_id)
        if case is not None:
            return case
        # Attempt reload from disk
        case_file = _cases_root() / sanitize_filename(case_id) / "case.json"
        if case_file.exists():
            loaded = json.loads(case_file.read_text(encoding="utf-8"))
            _PRO_CASES[case_id] = loaded
            return loaded
    raise HTTPException(
        status_code=404,
        detail={"error": "CASE_NOT_FOUND", "message": f"Case '{case_id}' was not found."},
    )


def _save_case(case: Dict[str, Any]) -> None:
    case_dir = Path(case["case_dir"])
    case_dir.mkdir(parents=True, exist_ok=True)
    (case_dir / "artifacts").mkdir(parents=True, exist_ok=True)
    (case_dir / "reports").mkdir(parents=True, exist_ok=True)
    (case_dir / "case.json").write_text(
        json.dumps(case, indent=2, sort_keys=True), encoding="utf-8"
    )


def _get_case_auditor(case: Dict[str, Any]) -> AuditLogger:
    case_id = case["case_id"]
    if case_id not in _PRO_AUDITORS:
        log_path = Path(case["case_dir"]) / "audit.log"
        _PRO_AUDITORS[case_id] = AuditLogger(log_file=log_path, checkpoint_interval=5)
    return _PRO_AUDITORS[case_id]


def _log_case_audit(
    case: Dict[str, Any],
    ctx: SecurityContext,
    action: str,
    details: Optional[Dict[str, Any]] = None,
) -> str:
    auditor = _get_case_auditor(case)
    return auditor.log_action(
        actor=ctx.actor,
        action=action,
        session_id=case["case_id"],
        details=details or {},
        role=ctx.role.value,
    )


def _write_signed_manifest(case: Dict[str, Any]) -> Dict[str, Any]:
    """Write or update Ed25519-signed manifest.json in the case directory."""
    case_dir = Path(case["case_dir"])
    restored_entries: List[Dict[str, Any]] = []
    for art in case.get("artifacts", []):
        if art.get("restored_path") and Path(art["restored_path"]).exists():
            data = Path(art["restored_path"]).read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            b3 = blake3.blake3(data).hexdigest()
            rel = os.path.relpath(art["restored_path"], case_dir).replace("\\", "/")
            restored_entries.append({
                "id": art["id"],
                "filename": art["name"],
                "path": rel,
                "size_bytes": len(data),
                "sha256": sha,
                "blake3": b3,
            })

    pub_pem = GLOBAL_KEY_MGR.export_public_key_pem()
    manifest: Dict[str, Any] = {
        "case_id": case["case_id"],
        "title": case["title"],
        "examiner": case["examiner"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "key_id": GLOBAL_KEY_MGR.get_active_key_id(),
        "public_key_pem": pub_pem,
        "artifacts": restored_entries,
    }
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    priv_key = GLOBAL_KEY_MGR.get_or_create_signing_key()
    manifest["signature"] = base64.b64encode(priv_key.sign(canonical)).decode("ascii")
    (case_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    return manifest


def _get_media_source_or_404(case: Dict[str, Any], media_id: str) -> Dict[str, Any]:
    for src in case.get("sources", []):
        if src["media_id"] == media_id:
            return src
    raise HTTPException(
        status_code=404,
        detail={"error": "SOURCE_NOT_FOUND", "message": f"Evidence source '{media_id}' not found."},
    )


def _shannon_entropy(data: bytes) -> float:
    if not data:
        return 0.0
    counts = [0] * 256
    for b in data:
        counts[b] += 1
    n = len(data)
    ent = 0.0
    for c in counts:
        if c:
            p = c / n
            ent -= p * math.log2(p)
    return round(ent, 4)


def _inspect_header_annotations(data: bytes) -> List[Dict[str, Any]]:
    """Inspect recognised file headers (JPEG markers, PNG chunks, ZIP, PDF)."""
    annotations: List[Dict[str, Any]] = []
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        annotations.append({"offset": 0, "length": 2, "label": "JPEG SOI (0xFFD8)", "valid": True})
        if len(data) >= 4 and data[2:4] in (b"\xff\xe0", b"\xff\xe1"):
            marker = "APP0/JFIF" if data[3] == 0xE0 else "APP1/EXIF"
            annotations.append({"offset": 2, "length": 2, "label": f"JPEG {marker}", "valid": True})
        if b"\xff\xd9" in data:
            eoi_idx = data.rfind(b"\xff\xd9")
            annotations.append({"offset": eoi_idx, "length": 2, "label": "JPEG EOI (0xFFD9)", "valid": True})
    elif len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        annotations.append({"offset": 0, "length": 8, "label": "PNG Signature", "valid": True})
        if len(data) >= 16 and data[12:16] == b"IHDR":
            annotations.append({"offset": 12, "length": 4, "label": "PNG IHDR Chunk", "valid": True})
        if b"IEND" in data:
            idx = data.rfind(b"IEND")
            annotations.append({"offset": idx, "length": 4, "label": "PNG IEND Chunk", "valid": True})
    elif len(data) >= 4 and data[:4] == b"PK\x03\x04":
        annotations.append({"offset": 0, "length": 4, "label": "ZIP Local File Header (PK\\x03\\x04)", "valid": True})
    elif len(data) >= 5 and data[:5] == b"%PDF-":
        annotations.append({"offset": 0, "length": 8, "label": "PDF Header", "valid": True})
        if b"%%EOF" in data:
            idx = data.rfind(b"%%EOF")
            annotations.append({"offset": idx, "length": 5, "label": "PDF %%EOF Trailer", "valid": True})
    return annotations


def _recoverability_label(rec: str) -> str:
    mapping = {
        "intact": "Likely recoverable",
        "partial": "Partly damaged",
        "damaged": "Partly damaged",
        "overwritten": "Probably lost",
        "lost": "Probably lost",
    }
    return mapping.get(rec.lower(), "Partly damaged")


# ---------------------------------------------------------------------------
# 1. Case Management & Source Attachment
# ---------------------------------------------------------------------------


@pro_router.post("/cases")
def create_pro_case(req: CreateCaseRequest, request: Request) -> Dict[str, Any]:
    """Create a new Professional Mode forensic case."""
    ctx = _require_examiner_or_admin(request)
    raw_id = req.case_id or f"CASE-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    safe_id = sanitize_filename(raw_id)
    case_dir = _cases_root() / safe_id

    with _PRO_CASE_LOCK:
        if safe_id in _PRO_CASES or (case_dir / "case.json").exists():
            raise HTTPException(
                status_code=409,
                detail={"error": "CASE_EXISTS", "message": f"Case '{safe_id}' already exists."},
            )
        now = datetime.now(timezone.utc).isoformat()
        case: Dict[str, Any] = {
            "case_id": safe_id,
            "title": req.title,
            "examiner": req.examiner,
            "organisation": req.organisation,
            "notes": req.notes,
            "archived": False,
            "created_at": now,
            "updated_at": now,
            "case_dir": str(case_dir),
            "sources": [],
            "tree_nodes": [],
            "artifacts": [],
            "timeline_events": [],
            "saved_filters": [],
            "scan_state": {
                "status": "idle",
                "progress_percent": 0.0,
                "throughput_mb_s": 0.0,
                "elapsed_s": 0.0,
                "eta_s": 0.0,
                "sectors_scanned": 0,
                "artifacts_found": 0,
                "read_error_count": 0,
                "checkpoint_at": None,
                "latest_finds": [],
                "stages": [
                    {"name": "Partition table", "state": "waiting", "percent": 0},
                    {"name": "Filesystem walk", "state": "waiting", "percent": 0},
                    {"name": "Signature carving", "state": "waiting", "percent": 0},
                    {"name": "Validation and hashing", "state": "waiting", "percent": 0},
                    {"name": "Manifest and signing", "state": "waiting", "percent": 0},
                ],
            },
        }
        _save_case(case)
        _PRO_CASES[safe_id] = case
        _log_case_audit(case, ctx, "CASE_CREATED", {"title": req.title, "examiner": req.examiner})
        _write_signed_manifest(case)
    return case


@pro_router.get("/cases")
def list_pro_cases(
    request: Request,
    include_archived: bool = False,
    search: Optional[str] = None,
) -> Dict[str, Any]:
    """List Professional Mode forensic cases."""
    _require_authenticated(request)
    # Discover any on-disk cases not yet in memory
    root = _cases_root()
    with _PRO_CASE_LOCK:
        for child in root.iterdir():
            cfile = child / "case.json"
            if child.is_dir() and cfile.exists() and child.name not in _PRO_CASES:
                try:
                    _PRO_CASES[child.name] = json.loads(cfile.read_text(encoding="utf-8"))
                except Exception:
                    continue
        items = list(_PRO_CASES.values())

    if not include_archived:
        items = [c for c in items if not c.get("archived", False)]
    if search:
        q = search.lower()
        items = [
            c
            for c in items
            if q in c["case_id"].lower()
            or q in c["title"].lower()
            or q in c["examiner"].lower()
        ]
    items.sort(key=lambda c: c.get("updated_at", ""), reverse=True)
    return {"cases": items, "total": len(items)}


@pro_router.get("/cases/{case_id}")
def get_pro_case(case_id: str, request: Request) -> Dict[str, Any]:
    """Retrieve a Professional Mode forensic case and its attached sources."""
    _require_authenticated(request)
    return _get_case_or_404(case_id)


@pro_router.patch("/cases/{case_id}")
def update_pro_case(case_id: str, req: UpdateCaseRequest, request: Request) -> Dict[str, Any]:
    """Update or archive a Professional Mode forensic case."""
    ctx = _require_examiner_or_admin(request)
    case = _get_case_or_404(case_id)
    with _PRO_CASE_LOCK:
        if req.title is not None:
            case["title"] = req.title
        if req.examiner is not None:
            case["examiner"] = req.examiner
        if req.organisation is not None:
            case["organisation"] = req.organisation
        if req.notes is not None:
            case["notes"] = req.notes
        if req.archived is not None:
            case["archived"] = req.archived
        case["updated_at"] = datetime.now(timezone.utc).isoformat()
        _save_case(case)
        _log_case_audit(case, ctx, "CASE_UPDATED", {"archived": case["archived"]})
    return case


@pro_router.post("/cases/{case_id}/sources")
def attach_case_source(case_id: str, req: AttachSourceRequest, request: Request) -> Dict[str, Any]:
    """Attach a read-only evidence source (disk image or device) to a case."""
    ctx = _require_examiner_or_admin(request)
    case = _get_case_or_404(case_id)

    try:
        media: ReadOnlyMedia = open_media(req.source_path)
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "MEDIA_OPEN_FAILED",
                "message": f"Could not open evidence source read-only: {exc}",
            },
        )

    try:
        ident = media.identity or {}
        size_bytes = media.size
        sector_size = media.sector_size
        parts = []
        try:
            parts = get_partition_map(req.source_path).get("partitions", [])
        except Exception:
            parts = []
    finally:
        media.close()

    media_id = f"MED-{uuid.uuid4().hex[:8].upper()}"
    source_rec = {
        "media_id": media_id,
        "source_path": req.source_path,
        "label": req.label or Path(req.source_path).name or media_id,
        "serial": req.serial or ident.get("serial", "unknown"),
        "model": ident.get("model", ""),
        "size_bytes": size_bytes,
        "sector_size": sector_size,
        "geometry": req.geometry or f"{size_bytes // max(1, sector_size)} sectors @ {sector_size}B",
        "acquisition_hash": req.acquisition_hash,
        "verification_hash": req.verification_hash,
        "partitions": parts,
        "attached_at": datetime.now(timezone.utc).isoformat(),
    }

    with _PRO_CASE_LOCK:
        case["sources"].append(source_rec)
        case["updated_at"] = datetime.now(timezone.utc).isoformat()
        _save_case(case)
        _log_case_audit(
            case,
            ctx,
            "MEDIA_ATTACHED_READONLY",
            {
                "media_id": media_id,
                "size_bytes": size_bytes,
                "sector_size": sector_size,
                "serial": source_rec["serial"],
            },
        )
    return source_rec


# ---------------------------------------------------------------------------
# 2. Evidence Tree & Timeline
# ---------------------------------------------------------------------------


@pro_router.get("/cases/{case_id}/tree")
def get_evidence_tree(
    case_id: str,
    request: Request,
    parent_id: Optional[str] = None,
    state: str = Query(default="all", pattern="^(all|allocated|deleted|orphan|carved)$"),
    search: Optional[str] = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=200, ge=1, le=2000),
) -> Dict[str, Any]:
    """Return paged evidence tree nodes including carved/unpartitioned pseudo-branches."""
    _require_authenticated(request)
    case = _get_case_or_404(case_id)
    nodes = list(case.get("tree_nodes", []))

    if parent_id is not None:
        nodes = [n for n in nodes if n.get("parent_id") == parent_id]
    else:
        nodes = [n for n in nodes if n.get("parent_id") is None]

    if state != "all":
        nodes = [
            n
            for n in nodes
            if n.get("state") == state or n.get("is_pseudo_branch", False) or n.get("kind") == "volume"
        ]
    if search:
        q = search.lower()
        nodes = [n for n in nodes if q in n.get("name", "").lower()]

    total = len(nodes)
    paged = nodes[offset : offset + limit]
    return {"nodes": paged, "total": total, "offset": offset, "limit": limit}


@pro_router.get("/cases/{case_id}/tree/timeline")
def get_case_timeline(
    case_id: str,
    request: Request,
    event_type: Optional[str] = None,
    search: Optional[str] = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=200, ge=1, le=2000),
) -> Dict[str, Any]:
    """Return paged MACB ($SI/$FN) and USN timeline events for the case."""
    _require_authenticated(request)
    case = _get_case_or_404(case_id)
    events = list(case.get("timeline_events", []))
    if event_type:
        events = [e for e in events if e.get("event_type", "").lower() == event_type.lower()]
    if search:
        q = search.lower()
        events = [
            e
            for e in events
            if q in e.get("file_name", "").lower() or q in e.get("path", "").lower()
        ]
    events.sort(key=lambda e: e.get("timestamp", ""), reverse=True)
    total = len(events)
    return {
        "events": events[offset : offset + limit],
        "total": total,
        "offset": offset,
        "limit": limit,
    }


# ---------------------------------------------------------------------------
# 3. Artifact Table Query, Saved Filters & Bulk Actions
# ---------------------------------------------------------------------------


@pro_router.get("/cases/{case_id}/artifacts")
def query_case_artifacts(
    case_id: str,
    request: Request,
    state: Optional[str] = None,
    recoverability: Optional[str] = None,
    file_type: Optional[str] = None,
    source: Optional[str] = None,
    repaired: Optional[bool] = None,
    experimental: Optional[bool] = None,
    size_min: Optional[int] = Query(default=None, ge=0),
    size_max: Optional[int] = Query(default=None, ge=0),
    tree_node_id: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: str = Query(default="name", pattern="^(name|size_bytes|modified_at|state|recoverability)$"),
    sort_dir: str = Query(default="asc", pattern="^(asc|desc)$"),
    cursor: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=1000),
) -> Dict[str, Any]:
    """Query case artifacts with multi-facet counts, sorting, and cursor paging."""
    _require_authenticated(request)
    case = _get_case_or_404(case_id)
    all_arts = list(case.get("artifacts", []))

    # Compute facet counts over the full case dataset
    facets: Dict[str, Dict[str, int]] = {
        "state": {},
        "recoverability": {},
        "file_type": {},
        "source": {},
    }
    for a in all_arts:
        for key in facets:
            val = str(a.get(key, "unknown"))
            facets[key][val] = facets[key].get(val, 0) + 1

    filtered = all_arts
    if state:
        filtered = [a for a in filtered if a.get("state") == state]
    if recoverability:
        filtered = [a for a in filtered if a.get("recoverability") == recoverability]
    if file_type:
        filtered = [a for a in filtered if a.get("file_type", "").lower() == file_type.lower()]
    if source:
        filtered = [a for a in filtered if a.get("source") == source]
    if repaired is not None:
        filtered = [a for a in filtered if bool(a.get("repaired", False)) == repaired]
    if experimental is not None:
        filtered = [a for a in filtered if bool(a.get("experimental", False)) == experimental]
    if size_min is not None:
        filtered = [a for a in filtered if int(a.get("size_bytes", 0)) >= size_min]
    if size_max is not None:
        filtered = [a for a in filtered if int(a.get("size_bytes", 0)) <= size_max]
    if tree_node_id:
        filtered = [a for a in filtered if a.get("tree_node_id") == tree_node_id]
    if search:
        q = search.lower()
        filtered = [
            a
            for a in filtered
            if q in a.get("name", "").lower()
            or q in a.get("original_path", "").lower()
            or q in a.get("sha256", "").lower()
        ]

    reverse = sort_dir == "desc"
    filtered.sort(key=lambda a: (a.get(sort_by) is None, a.get(sort_by) or ""), reverse=reverse)
    total = len(filtered)
    page = filtered[cursor : cursor + limit]
    next_cursor = cursor + len(page) if (cursor + len(page)) < total else None

    return {
        "items": page,
        "total_count": total,
        "cursor": cursor,
        "next_cursor": next_cursor,
        "facets": facets,
    }


@pro_router.get("/cases/{case_id}/artifacts/saved-filters")
def list_saved_filters(case_id: str, request: Request) -> Dict[str, Any]:
    _require_authenticated(request)
    case = _get_case_or_404(case_id)
    return {"filters": case.get("saved_filters", [])}


@pro_router.post("/cases/{case_id}/artifacts/saved-filters")
def create_saved_filter(case_id: str, req: SavedFilterRequest, request: Request) -> Dict[str, Any]:
    ctx = _require_examiner_or_admin(request)
    case = _get_case_or_404(case_id)
    preset = {
        "id": f"FLT-{uuid.uuid4().hex[:6].upper()}",
        "name": req.name,
        "filters": req.filters,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    with _PRO_CASE_LOCK:
        case.setdefault("saved_filters", []).append(preset)
        _save_case(case)
        _log_case_audit(case, ctx, "FILTER_SAVED", {"name": req.name})
    return preset


@pro_router.post("/cases/{case_id}/artifacts/bulk")
def bulk_artifact_action(case_id: str, req: BulkArtifactActionRequest, request: Request) -> Dict[str, Any]:
    """Execute bulk action on selected artifacts (restore, export_hashes, tag, bookmark)."""
    if req.action == "export_hashes":
        ctx = _require_authenticated(request)
    else:
        ctx = _require_examiner_or_admin(request)

    case = _get_case_or_404(case_id)
    target_set = set(req.artifact_ids)
    matched = [a for a in case.get("artifacts", []) if a["id"] in target_set]
    if not matched:
        raise HTTPException(
            status_code=404,
            detail={"error": "NO_ARTIFACTS_MATCHED", "message": "None of the selected artifact IDs were found."},
        )

    if req.action == "export_hashes":
        return {
            "action": "export_hashes",
            "count": len(matched),
            "hashes": [
                {
                    "id": a["id"],
                    "name": a["name"],
                    "sha256": a.get("sha256", ""),
                    "blake3": a.get("blake3", ""),
                }
                for a in matched
            ],
        }

    if req.action == "tag":
        tag_val = (req.tag or "").strip()
        if not tag_val:
            raise HTTPException(status_code=400, detail={"error": "INVALID_TAG", "message": "Tag cannot be empty."})
        with _PRO_CASE_LOCK:
            for a in matched:
                tags = a.setdefault("tags", [])
                if tag_val not in tags:
                    tags.append(tag_val)
            _save_case(case)
            _log_case_audit(case, ctx, "ARTIFACTS_TAGGED", {"count": len(matched), "tag": tag_val})
        return {"action": "tag", "updated": len(matched), "tag": tag_val}

    if req.action == "bookmark":
        flag = bool(req.bookmarked)
        with _PRO_CASE_LOCK:
            for a in matched:
                a["bookmarked"] = flag
            _save_case(case)
            _log_case_audit(case, ctx, "ARTIFACTS_BOOKMARKED", {"count": len(matched), "bookmarked": flag})
        return {"action": "bookmark", "updated": len(matched), "bookmarked": flag}

    # action == "restore"
    dest_root = Path(req.destination_dir) if req.destination_dir else (Path(case["case_dir"]) / "artifacts")
    # Safety check: never allow restoring onto any attached source media path
    for src in case.get("sources", []):
        src_p = str(Path(src["source_path"]).resolve())
        if str(dest_root.resolve()).startswith(src_p):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "UNSAFE_DESTINATION",
                    "message": "Cannot restore files onto a source evidence drive or image.",
                },
            )
    dest_root.mkdir(parents=True, exist_ok=True)

    restored_files: List[Dict[str, Any]] = []
    # Group reads by media_id through ReadOnlyMedia
    media_cache: Dict[str, ReadOnlyMedia] = {}
    try:
        for a in matched:
            mid = a.get("media_id")
            src = next((s for s in case.get("sources", []) if s["media_id"] == mid), None)
            if src is None:
                continue
            if mid not in media_cache:
                media_cache[mid] = open_media(src["source_path"])
            media = media_cache[mid]
            raw = _read_artifact_bytes(media, a)
            safe_name = sanitize_filename(a["name"])
            out_path = resolve_within(dest_root, safe_name)
            out_path.write_bytes(raw)
            sha = hashlib.sha256(raw).hexdigest()
            b3 = blake3.blake3(raw).hexdigest()
            a["sha256"] = sha
            a["blake3"] = b3
            a["restored_path"] = str(out_path)
            restored_files.append({"id": a["id"], "path": str(out_path), "sha256": sha, "blake3": b3})
    finally:
        for m in media_cache.values():
            m.close()

    with _PRO_CASE_LOCK:
        _save_case(case)
        _log_case_audit(
            case,
            ctx,
            "ARTIFACTS_RESTORED",
            {"count": len(restored_files), "destination": str(dest_root)},
        )
        _write_signed_manifest(case)

    return {"action": "restore", "restored_count": len(restored_files), "files": restored_files}


# ---------------------------------------------------------------------------
# 4. Inspector (Hex, Search, Strings, Metadata, Provenance, Preview)
# ---------------------------------------------------------------------------


@pro_router.get("/cases/{case_id}/media/{media_id}/hex")
def read_media_hex(
    case_id: str,
    media_id: str,
    request: Request,
    offset: int = Query(default=0, ge=0),
    length: int = Query(default=512, ge=1, le=65536),
    align: bool = False,
) -> Dict[str, Any]:
    """Bounded, optional sector-aligned read through ReadOnlyMedia."""
    _require_authenticated(request)
    case = _get_case_or_404(case_id)
    src = _get_media_source_or_404(case, media_id)

    media = open_media(src["source_path"])
    try:
        total_size = media.size
        sec_size = media.sector_size or 512
        req_offset = (offset // sec_size) * sec_size if align else offset
        if req_offset >= total_size:
            return {
                "offset": req_offset,
                "length": 0,
                "total_size": total_size,
                "sector_size": sec_size,
                "hex": "",
                "bytes_b64": "",
                "entropy": 0.0,
                "annotations": [],
            }
        actual_len = min(length, total_size - req_offset)
        raw = media.read_at(req_offset, actual_len)
    finally:
        media.close()

    return {
        "offset": req_offset,
        "length": len(raw),
        "total_size": total_size,
        "sector_size": sec_size,
        "hex": raw.hex(),
        "bytes_b64": base64.b64encode(raw).decode("ascii"),
        "entropy": _shannon_entropy(raw),
        "annotations": _inspect_header_annotations(raw),
    }


@pro_router.get("/cases/{case_id}/media/{media_id}/search")
def search_media_bytes(
    case_id: str,
    media_id: str,
    request: Request,
    query: str = Query(..., min_length=1, max_length=256),
    encoding: str = Query(default="ascii", pattern="^(ascii|utf16le|hex)$"),
    start_offset: int = Query(default=0, ge=0),
    max_bytes: int = Query(default=1048576, ge=1, le=10485760),
    max_hits: int = Query(default=50, ge=1, le=100),
) -> Dict[str, Any]:
    """Bounded byte/ASCII/UTF-16LE search through ReadOnlyMedia."""
    _require_authenticated(request)
    case = _get_case_or_404(case_id)
    src = _get_media_source_or_404(case, media_id)

    try:
        if encoding == "hex":
            needle = bytes.fromhex(query.replace(" ", ""))
        elif encoding == "utf16le":
            needle = query.encode("utf-16le")
        else:
            needle = query.encode("utf-8")
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail={"error": "INVALID_SEARCH_QUERY", "message": f"Invalid {encoding} query: {exc}"},
        )
    if not needle:
        raise HTTPException(status_code=400, detail={"error": "EMPTY_QUERY", "message": "Query cannot be empty."})

    media = open_media(src["source_path"])
    hits: List[Dict[str, Any]] = []
    try:
        end_limit = min(media.size, start_offset + max_bytes)
        chunk_size = 65536
        overlap = len(needle) - 1
        pos = start_offset
        while pos < end_limit and len(hits) < max_hits:
            to_read = min(chunk_size + overlap, end_limit - pos)
            buf = media.read_at(pos, to_read)
            if not buf:
                break
            idx = 0
            while len(hits) < max_hits:
                found = buf.find(needle, idx)
                if found == -1:
                    break
                abs_off = pos + found
                snippet = buf[max(0, found - 8) : found + len(needle) + 8]
                hits.append({"offset": abs_off, "preview_hex": snippet.hex()})
                idx = found + 1
            if pos + chunk_size >= end_limit:
                break
            pos += chunk_size
    finally:
        media.close()

    return {"query": query, "encoding": encoding, "hits": hits, "count": len(hits)}


@pro_router.get("/cases/{case_id}/media/{media_id}/strings")
def extract_media_strings(
    case_id: str,
    media_id: str,
    request: Request,
    offset: int = Query(default=0, ge=0),
    length: int = Query(default=65536, ge=1, le=1048576),
    min_len: int = Query(default=4, ge=3, le=64),
) -> Dict[str, Any]:
    """Bounded printable ASCII strings extraction through ReadOnlyMedia."""
    _require_authenticated(request)
    case = _get_case_or_404(case_id)
    src = _get_media_source_or_404(case, media_id)

    media = open_media(src["source_path"])
    try:
        actual_len = min(length, max(0, media.size - offset))
        buf = media.read_at(offset, actual_len) if actual_len > 0 else b""
    finally:
        media.close()

    strings_out: List[Dict[str, Any]] = []
    current = bytearray()
    start_idx = 0
    for i, b in enumerate(buf):
        if 32 <= b <= 126:
            if not current:
                start_idx = i
            current.append(b)
        else:
            if len(current) >= min_len:
                strings_out.append({
                    "offset": offset + start_idx,
                    "encoding": "ascii",
                    "value": current.decode("ascii", errors="replace"),
                })
                if len(strings_out) >= 500:
                    break
            current.clear()
    if len(current) >= min_len and len(strings_out) < 500:
        strings_out.append({
            "offset": offset + start_idx,
            "encoding": "ascii",
            "value": current.decode("ascii", errors="replace"),
        })

    return {"offset": offset, "length": len(buf), "strings": strings_out}


@pro_router.get("/cases/{case_id}/artifacts/{artifact_id}/inspector")
def get_artifact_inspector(case_id: str, artifact_id: str, request: Request) -> Dict[str, Any]:
    """Return full forensic inspector payload for an artifact (MACB, provenance, headers, honest hint)."""
    _require_authenticated(request)
    case = _get_case_or_404(case_id)
    art = next((a for a in case.get("artifacts", []) if a["id"] == artifact_id), None)
    if art is None:
        raise HTTPException(status_code=404, detail={"error": "ARTIFACT_NOT_FOUND", "message": "Artifact not found."})

    header_annotations: List[Dict[str, Any]] = []
    mid = art.get("media_id")
    src = next((s for s in case.get("sources", []) if s["media_id"] == mid), None)
    if src is not None:
        media = open_media(src["source_path"])
        try:
            off = int(art.get("source_offset", 0))
            head = media.read_at(off, min(4096, int(art.get("size_bytes", 4096)) or 4096))
            header_annotations = _inspect_header_annotations(head)
        finally:
            media.close()

    # Classifier honesty rule: only expose as "Possible type (hint)" when is_reliable == True
    raw_cls = art.get("classifier")
    classifier_hint: Optional[Dict[str, Any]] = None
    if isinstance(raw_cls, dict) and raw_cls.get("is_reliable") is True:
        classifier_hint = {
            "label": "Possible type (hint)",
            "predicted_type": raw_cls.get("predicted_type", "unknown"),
            "is_reliable": True,
        }

    return {
        "artifact": art,
        "recoverability_label": _recoverability_label(art.get("recoverability", "partial")),
        "metadata": art.get("macb", {}),
        "usn_events": art.get("usn_events", []),
        "provenance": {
            "data_runs": art.get("data_runs", []),
            "source_offset": art.get("source_offset", 0),
            "overwritten_percent": art.get("overwritten_percent", 0.0),
            "is_experimental": bool(art.get("experimental", False)),
        },
        "header_annotations": header_annotations,
        "classifier_hint": classifier_hint,
    }


@pro_router.get("/cases/{case_id}/artifacts/{artifact_id}/preview")
def get_artifact_preview(case_id: str, artifact_id: str, request: Request) -> Response:
    """Return bounded artifact preview bytes read through ReadOnlyMedia."""
    _require_authenticated(request)
    case = _get_case_or_404(case_id)
    art = next((a for a in case.get("artifacts", []) if a["id"] == artifact_id), None)
    if art is None:
        raise HTTPException(status_code=404, detail={"error": "ARTIFACT_NOT_FOUND", "message": "Artifact not found."})

    src = next((s for s in case.get("sources", []) if s["media_id"] == art.get("media_id")), None)
    if src is None:
        raise HTTPException(status_code=404, detail={"error": "SOURCE_NOT_FOUND", "message": "Source media missing."})

    media = open_media(src["source_path"])
    try:
        raw = _read_artifact_bytes(media, art, max_bytes=10 * 1024 * 1024)
    finally:
        media.close()

    ext = Path(art.get("name", "")).suffix.lower()
    mime = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".pdf": "application/pdf",
        ".txt": "text/plain",
    }.get(ext, "application/octet-stream")
    return Response(content=raw, media_type=mime)


# ---------------------------------------------------------------------------
# 5. Tiled LOD Sector Map
# ---------------------------------------------------------------------------


@pro_router.get("/cases/{case_id}/media/{media_id}/sectormap")
def get_sectormap_lod(
    case_id: str,
    media_id: str,
    request: Request,
    zoom: int = Query(default=0, ge=0, le=16),
    x_start: int = Query(default=0, ge=0),
    x_end: Optional[int] = Query(default=None, ge=1),
    tile_count: int = Query(default=256, ge=1, le=2048),
) -> Dict[str, Any]:
    """Tiled level-of-detail aggregation of sector states fast enough for millions of blocks."""
    _require_authenticated(request)
    case = _get_case_or_404(case_id)
    src = _get_media_source_or_404(case, media_id)

    sec_size = max(512, int(src.get("sector_size", 512)))
    total_sectors = max(1, int(src.get("size_bytes", sec_size)) // sec_size)
    range_end = min(total_sectors, x_end) if x_end is not None else total_sectors
    span = max(1, range_end - x_start)
    actual_tiles = min(tile_count, span)
    sectors_per_tile = max(1, math.ceil(span / actual_tiles))

    scan_state = case.get("scan_state", {})
    scanned_sectors = int(scan_state.get("sectors_scanned", 0))
    part_starts = {int(p.get("start_sector", 0)) for p in src.get("partitions", [])}
    art_sectors = [
        int(a.get("source_offset", 0)) // sec_size
        for a in case.get("artifacts", [])
        if a.get("media_id") == media_id
    ]

    tiles: List[Dict[str, Any]] = []
    for i in range(actual_tiles):
        t_start = x_start + i * sectors_per_tile
        t_end = min(range_end, t_start + sectors_per_tile)
        t_len = max(0, t_end - t_start)
        if t_len == 0:
            break
        scanned_in_tile = max(0, min(t_end, scanned_sectors) - t_start)
        unscanned_in_tile = t_len - scanned_in_tile
        art_hits = sum(1 for s in art_sectors if t_start <= s < t_end)
        part_bounds = sum(1 for ps in part_starts if t_start <= ps < t_end)
        tiles.append({
            "index": i,
            "start_lba": t_start,
            "end_lba": t_end,
            "scanned": scanned_in_tile,
            "unscanned": unscanned_in_tile,
            "artifact_density": art_hits,
            "read_errors": 0,
            "partition_boundaries": part_bounds,
        })

    return {
        "media_id": media_id,
        "zoom": zoom,
        "total_sectors": total_size_sectors(src),
        "sector_size": sec_size,
        "tiles": tiles,
    }


def _read_artifact_bytes(
    media: ReadOnlyMedia,
    art: Dict[str, Any],
    *,
    max_bytes: Optional[int] = None,
) -> bytes:
    """Read artifact payload across data_runs (or fallback source_offset/size_bytes)."""
    target_size = int(art.get("size_bytes", 0) or 0)
    cap = min(target_size, max_bytes) if (max_bytes is not None and target_size > 0) else (max_bytes if max_bytes is not None else target_size)
    if cap <= 0:
        return b""

    runs = art.get("data_runs") or []
    if runs:
        chunks: List[bytes] = []
        remaining = cap
        for dr in runs:
            if remaining <= 0:
                break
            length = int(dr.get("length", 0) or 0)
            if length <= 0:
                continue
            take = min(remaining, length)
            if dr.get("is_sparse"):
                chunks.append(bytes(take))
            else:
                chunks.append(media.read_at(int(dr.get("offset", 0) or 0), take))
            remaining -= take
        return b"".join(chunks)

    offset = int(art.get("source_offset", 0) or 0)
    return media.read_at(offset, cap)


def total_size_sectors(src: Dict[str, Any]) -> int:
    sec_size = max(512, int(src.get("sector_size", 512)))
    return max(1, int(src.get("size_bytes", sec_size)) // sec_size)


# ---------------------------------------------------------------------------
# 6. Scan Orchestration & Live Metrics WebSocket (<= 4 msg/s)
# ---------------------------------------------------------------------------


def _run_case_scan_sync(case_id: str, media_id: str, ctx: SecurityContext) -> None:
    """Execute real partition + filesystem walk through ReadOnlyMedia."""
    case = _get_case_or_404(case_id)
    src = _get_media_source_or_404(case, media_id)
    start_ts = time.monotonic()

    media = open_media(src["source_path"])
    try:
        total_bytes = media.size
        sec_size = media.sector_size or 512
        total_sectors = max(1, total_bytes // sec_size)

        tree_nodes: List[Dict[str, Any]] = []
        artifacts: List[Dict[str, Any]] = []
        timeline_events: List[Dict[str, Any]] = []

        vol_id = f"VOL-{media_id}"
        tree_nodes.append({
            "id": vol_id,
            "parent_id": None,
            "name": f"{src['label']} ({src['geometry']})",
            "kind": "volume",
            "state": "allocated",
            "count": 0,
            "is_pseudo_branch": False,
        })

        with _PRO_CASE_LOCK:
            case["scan_state"] = {
                "status": "running",
                "progress_percent": 5.0,
                "throughput_mb_s": 0.0,
                "elapsed_s": 0.0,
                "eta_s": 0.0,
                "sectors_scanned": 0,
                "artifacts_found": 0,
                "read_error_count": 0,
                "checkpoint_at": datetime.now(timezone.utc).isoformat(),
                "latest_finds": [],
                "stages": [
                    {"name": "Partition table", "state": "running", "percent": 50},
                    {"name": "Filesystem walk", "state": "waiting", "percent": 0},
                    {"name": "Signature carving", "state": "waiting", "percent": 0},
                    {"name": "Validation and hashing", "state": "waiting", "percent": 0},
                    {"name": "Manifest and signing", "state": "waiting", "percent": 0},
                ],
            }

        try:
            pmap = get_partition_map(src["source_path"]).get("partitions", [])
        except Exception:
            pmap = []
        part_offsets = [int(p.get("start_sector", 0)) * sec_size for p in pmap] if pmap else [0]

        with _PRO_CASE_LOCK:
            case["scan_state"]["progress_percent"] = 12.0
            case["scan_state"]["stages"][0] = {"name": "Partition table", "state": "done", "percent": 100}
            case["scan_state"]["stages"][1] = {"name": "Filesystem walk", "state": "running", "percent": 10}

        import bisect as _bisect

        last_fs = None
        last_p_off = 0
        allocated_nodes_for_carve: List[Any] = []
        raw_alloc_intervals: List[Tuple[int, int]] = []
        alloc_dedup = CarvingDeduplicator()
        alloc_hash_budget = 32 * 1024 * 1024
        alloc_hash_used = 0
        walk_stopped = False

        for p_idx, p_off in enumerate(part_offsets):
            fs_label, _, _ = FileSystemRecoveryService.detect(media, partition_offset=p_off)
            fs = FileSystemRecoveryService.get_filesystem(media, partition_offset=p_off)
            if fs is None:
                continue
            try:
                fs.mount()
            except Exception as exc:  # noqa: BLE001
                logger.debug("Pro scan mount failed at offset %s: %s", p_off, exc)
                continue
            last_fs = fs
            last_p_off = p_off
            part_node_id = f"PART-{p_idx}"
            tree_nodes.append({
                "id": part_node_id,
                "parent_id": vol_id,
                "name": f"{(fs_label or 'FS').upper()} Volume",
                "kind": "directory",
                "state": "allocated",
                "count": 0,
                "is_pseudo_branch": False,
            })

            for node in fs.walk():
                cur_status = case.get("scan_state", {}).get("status")
                if cur_status == "stopped":
                    walk_stopped = True
                    break
                while case.get("scan_state", {}).get("status") == "paused":
                    time.sleep(0.2)
                if node.kind != NodeKind.FILE:
                    continue
                if len(artifacts) % 25 == 0:
                    elapsed_now = max(0.0, time.monotonic() - start_ts)
                    with _PRO_CASE_LOCK:
                        case["scan_state"]["elapsed_s"] = round(elapsed_now, 2)
                        case["scan_state"]["artifacts_found"] = len(artifacts)
                        case["scan_state"]["latest_finds"] = [a["id"] for a in artifacts[-10:]]
                        case["scan_state"]["progress_percent"] = min(48.0, 12.0 + (len(artifacts) / 10.0))
                if node.state == NodeState.ALLOCATED:
                    allocated_nodes_for_carve.append(node)
                    for dr in node.data_runs:
                        if dr.length_bytes > 0 and not dr.is_sparse:
                            s_off = p_off + dr.start_byte
                            raw_alloc_intervals.append((s_off, s_off + dr.length_bytes))
                    if 0 < node.size_bytes <= 4 * 1024 * 1024 and alloc_hash_used + node.size_bytes <= alloc_hash_budget:
                        try:
                            alloc_raw = b"".join(fs.open_data(node))[: node.size_bytes]
                            if alloc_raw:
                                alloc_dedup.register_known_file(hashlib.sha256(alloc_raw).hexdigest(), node.node_id)
                                alloc_hash_used += len(alloc_raw)
                        except Exception:
                            pass
                state_str = node.state.value if isinstance(node.state, NodeState) else str(node.state)
                rec_str = node.recoverability.value if isinstance(node.recoverability, Recoverability) else str(node.recoverability)
                ext = Path(node.name).suffix.lower().lstrip(".") or "bin"
                src_offset = node.data_runs[0].start_byte if node.data_runs else 0
                art_id = f"ART-{uuid.uuid4().hex[:8].upper()}"
                mod_iso = str(node.timestamps.modified) if node.timestamps and node.timestamps.modified else None
                cre_iso = str(node.timestamps.created) if node.timestamps and node.timestamps.created else None

                artifacts.append({
                    "id": art_id,
                    "media_id": media_id,
                    "tree_node_id": part_node_id,
                    "name": node.name,
                    "original_path": node.full_path,
                    "state": state_str,
                    "recoverability": rec_str,
                    "recoverability_label": _recoverability_label(rec_str),
                    "file_type": ext.upper(),
                    "size_bytes": node.size_bytes,
                    "modified_at": mod_iso,
                    "source": "filesystem",
                    "repaired": False,
                    "experimental": False,
                    "source_offset": src_offset,
                    "data_runs": [
                        {"offset": dr.start_byte, "length": dr.length_bytes, "is_sparse": dr.is_sparse}
                        for dr in node.data_runs
                    ],
                    "macb": {
                        "created_si": cre_iso,
                        "modified_si": mod_iso,
                        "accessed_si": str(node.timestamps.accessed) if node.timestamps and node.timestamps.accessed else None,
                    },
                    "usn_events": [],
                    "tags": [],
                    "bookmarked": False,
                })
                if mod_iso:
                    timeline_events.append({
                        "id": f"TL-{len(timeline_events)+1}",
                        "artifact_id": art_id,
                        "file_name": node.name,
                        "path": node.full_path,
                        "event_type": "modified",
                        "timestamp": mod_iso,
                        "source": "$SI",
                    })

        # Phase 2: Real FS_AWARE signature carving & hashing over unallocated space
        raw_alloc_intervals.sort()
        merged_alloc_intervals: List[Tuple[int, int]] = []
        for s_off, e_off in raw_alloc_intervals:
            if not merged_alloc_intervals or s_off > merged_alloc_intervals[-1][1]:
                merged_alloc_intervals.append((s_off, e_off))
            else:
                merged_alloc_intervals[-1] = (
                    merged_alloc_intervals[-1][0],
                    max(merged_alloc_intervals[-1][1], e_off),
                )
        merged_alloc_starts = [s for s, _ in merged_alloc_intervals]
        last_fs_bpb = getattr(last_fs, "bpb", None)
        last_exfat_heap = (
            last_p_off + int(getattr(last_fs_bpb, "data_start_offset", 0) or 0)
            if getattr(last_fs_bpb, "is_exfat", False)
            else None
        )
        last_exfat_cs = int(getattr(last_fs_bpb, "cluster_size", 0) or 0) if last_exfat_heap is not None else 0

        if not walk_stopped:
            with _PRO_CASE_LOCK:
                case["scan_state"]["progress_percent"] = 50.0
                case["scan_state"]["artifacts_found"] = len(artifacts)
                case["scan_state"]["stages"][1] = {"name": "Filesystem walk", "state": "done", "percent": 100}
                case["scan_state"]["stages"][2] = {"name": "Signature carving", "state": "running", "percent": 10}

        carver = CarvingEngine(
            media,
            deduplicator=alloc_dedup,
            chunk_size=1024 * 1024,
        )
        carve_mode = CarvingMode.FS_AWARE if last_fs is not None else CarvingMode.FULL_DISK
        max_carved = 2000
        carved_seq = 0
        hashed_count = 0
        carve_stopped = walk_stopped

        for carved in (
            ()
            if walk_stopped
            else carver.carve(
                mode=carve_mode,
                fs=last_fs,
                partition_offset=last_p_off,
                deep_scan=True,
                allocated_nodes=allocated_nodes_for_carve,
            )
        ):
            cur_status = case.get("scan_state", {}).get("status")
            if cur_status == "stopped":
                carver.request_stop()
                carve_stopped = True
                break
            while case.get("scan_state", {}).get("status") == "paused":
                time.sleep(0.2)

            art_off = int(getattr(carved, "offset", 0))
            if merged_alloc_starts:
                iv_idx = _bisect.bisect_right(merged_alloc_starts, art_off) - 1
                if iv_idx >= 0 and merged_alloc_intervals[iv_idx][0] <= art_off < merged_alloc_intervals[iv_idx][1]:
                    continue
            if last_exfat_heap is not None and last_exfat_cs > 0 and art_off >= last_exfat_heap:
                c_idx = 2 + (art_off - last_exfat_heap) // last_exfat_cs
                if hasattr(last_fs, "_is_cluster_free") and last_fs._is_cluster_free(c_idx) is False:
                    continue
            if getattr(carved, "linked_node_id", None):
                continue

            carved_seq += 1
            ext = (getattr(carved, "extension", None) or getattr(carved, "file_type", "bin")).lower().lstrip(".")
            art_size = int(getattr(carved, "size", 0) or 0)
            is_trunc = (not bool(getattr(carved, "is_complete", True))) or bool(getattr(carved, "is_corrupted", False))
            rec_str = Recoverability.PARTIAL.value if is_trunc else Recoverability.INTACT.value
            art_id = f"ART-{uuid.uuid4().hex[:8].upper()}"

            sha_hex = ""
            b3_hex = ""
            if 0 < art_size <= 16 * 1024 * 1024:
                try:
                    c_bytes = media.read_at(art_off, art_size)
                    if c_bytes:
                        sha_hex = hashlib.sha256(c_bytes).hexdigest()
                        b3_hex = blake3.blake3(c_bytes).hexdigest()
                        hashed_count += 1
                except Exception:
                    pass

            artifacts.append({
                "id": art_id,
                "media_id": media_id,
                "tree_node_id": "PSEUDO-UNALLOCATED-CARVED",
                "name": f"carved_{ext}_{carved_seq:04d}.{ext}",
                "original_path": f"/Unallocated space/carved_{ext}_{carved_seq:04d}.{ext}",
                "state": "CARVED",
                "recoverability": rec_str,
                "recoverability_label": _recoverability_label(rec_str),
                "file_type": ext.upper(),
                "size_bytes": art_size,
                "modified_at": None,
                "source": "carved",
                "repaired": False,
                "experimental": False,
                "source_offset": art_off,
                "data_runs": [{"offset": art_off, "length": art_size, "is_sparse": False}],
                "sha256": sha_hex,
                "blake3": b3_hex,
                "macb": {},
                "usn_events": [],
                "tags": [],
                "bookmarked": False,
            })
            if carved_seq >= max_carved:
                break

        # Pseudo-branches per spec
        carved_count = sum(1 for a in artifacts if a.get("source") == "carved")
        tree_nodes.append({
            "id": "PSEUDO-UNALLOCATED-CARVED",
            "parent_id": vol_id,
            "name": "Unallocated space (carved)",
            "kind": "pseudo",
            "state": "carved",
            "count": carved_count,
            "is_pseudo_branch": True,
        })
        tree_nodes.append({
            "id": "PSEUDO-UNPARTITIONED-GAP",
            "parent_id": vol_id,
            "name": "Unpartitioned gap",
            "kind": "pseudo",
            "state": "all",
            "count": 0,
            "is_pseudo_branch": True,
        })

        for n in tree_nodes:
            if n["id"].startswith("PART-"):
                n["count"] = sum(1 for a in artifacts if a["tree_node_id"] == n["id"])
            elif n["id"] == vol_id:
                n["count"] = len(artifacts)

        elapsed = max(0.0, time.monotonic() - start_ts)
        bytes_carved = int(carver.metrics.get("bytes_scanned", 0) or 0)
        measured_bytes = bytes_carved if bytes_carved > 0 else total_bytes
        # Avoid claiming impossible GB/s throughput on sub-50 ms runs
        mb_s = round((measured_bytes / (1024 * 1024)) / elapsed, 2) if elapsed >= 0.05 else 0.0
        final_status = "stopped" if carve_stopped else "completed"

        with _PRO_CASE_LOCK:
            case["tree_nodes"] = tree_nodes
            case["artifacts"] = artifacts
            case["timeline_events"] = timeline_events
            case["scan_state"] = {
                "status": final_status,
                "progress_percent": 100.0 if not carve_stopped else case.get("scan_state", {}).get("progress_percent", 0.0),
                "throughput_mb_s": mb_s,
                "elapsed_s": round(elapsed, 2),
                "eta_s": 0.0,
                "sectors_scanned": total_sectors,
                "artifacts_found": len(artifacts),
                "read_error_count": len(media.read_error_map),
                "checkpoint_at": datetime.now(timezone.utc).isoformat(),
                "latest_finds": [a["id"] for a in artifacts[-10:]],
                "stages": [
                    {"name": "Partition table", "state": "done", "percent": 100},
                    {"name": "Filesystem walk", "state": "done", "percent": 100},
                    {"name": "Signature carving", "state": "stopped" if carve_stopped else "done", "percent": 100 if not carve_stopped else 0},
                    {"name": "Validation and hashing", "state": "done" if hashed_count > 0 or carved_count > 0 else "skipped", "percent": 100 if hashed_count > 0 or carved_count > 0 else 0},
                    {"name": "Manifest and signing", "state": "done", "percent": 100},
                ],
            }
            case["updated_at"] = datetime.now(timezone.utc).isoformat()
            _save_case(case)
            _log_case_audit(
                case,
                ctx,
                "SCAN_COMPLETED",
                {"media_id": media_id, "artifacts_found": len(artifacts), "sectors": total_sectors},
            )
            _write_signed_manifest(case)
    finally:
        media.close()


@pro_router.post("/cases/{case_id}/scan/start")
def start_case_scan(
    case_id: str,
    req: ScanStartRequest,
    request: Request,
    wait: bool = Query(default=False),
) -> Dict[str, Any]:
    """Start a read-only forensic scan on an attached case source.

    Runs on a background thread by default so the UI streams live progress and
    Pause/Stop remain responsive. Pass ``?wait=true`` for synchronous execution.
    """
    ctx = _require_examiner_or_admin(request)
    case = _get_case_or_404(case_id)
    if not case.get("sources"):
        raise HTTPException(status_code=400, detail={"error": "NO_SOURCE", "message": "Attach an evidence source first."})

    if case.get("scan_state", {}).get("status") == "running":
        return case["scan_state"]

    media_id = req.media_id or case["sources"][0]["media_id"]
    _get_media_source_or_404(case, media_id)
    _log_case_audit(case, ctx, "SCAN_STARTED", {"media_id": media_id})

    with _PRO_CASE_LOCK:
        case["scan_state"]["status"] = "running"
        case["scan_state"]["progress_percent"] = 2.0
        case["scan_state"]["elapsed_s"] = 0.0
        case["scan_state"]["stages"] = [
            {"name": "Partition table", "state": "running", "percent": 10},
            {"name": "Filesystem walk", "state": "waiting", "percent": 0},
            {"name": "Signature carving", "state": "waiting", "percent": 0},
            {"name": "Validation and hashing", "state": "waiting", "percent": 0},
            {"name": "Manifest and signing", "state": "waiting", "percent": 0},
        ]

    if wait:
        _run_case_scan_sync(case_id, media_id, ctx)
        return _get_case_or_404(case_id)["scan_state"]

    def _bg_worker() -> None:
        try:
            _run_case_scan_sync(case_id, media_id, ctx)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Pro background scan failed for case %s", case_id)
            with _PRO_CASE_LOCK:
                c = _PRO_CASES.get(case_id)
                if c is not None:
                    c["scan_state"]["status"] = "failed"
                    c["scan_state"]["error"] = str(exc)
                    _save_case(c)
                    _log_case_audit(c, ctx, "SCAN_FAILED", {"error": str(exc)})

    threading.Thread(
        target=_bg_worker,
        name=f"pro-scan-{case_id}",
        daemon=True,
    ).start()
    return _get_case_or_404(case_id)["scan_state"]


@pro_router.post("/cases/{case_id}/scan/{action}")
def control_case_scan(case_id: str, action: str, request: Request) -> Dict[str, Any]:
    """Pause, resume, or stop a case scan."""
    if action not in ("pause", "resume", "stop"):
        raise HTTPException(status_code=400, detail={"error": "INVALID_ACTION", "message": "Invalid scan action."})
    ctx = _require_examiner_or_admin(request)
    case = _get_case_or_404(case_id)
    new_status = {"pause": "paused", "resume": "running", "stop": "stopped"}[action]
    with _PRO_CASE_LOCK:
        case["scan_state"]["status"] = new_status
        _save_case(case)
        _log_case_audit(case, ctx, f"SCAN_{action.upper()}", {})
    return case["scan_state"]


@pro_router.websocket("/cases/{case_id}/ws")
async def case_live_metrics_ws(websocket: WebSocket, case_id: str) -> None:
    """Stream live scan metrics at most 4 messages per second."""
    await websocket.accept()
    _PRO_WS_CLIENTS.setdefault(case_id, set()).add(websocket)
    last_sent = 0.0
    try:
        while True:
            now = time.monotonic()
            if now - last_sent >= 0.25:
                case = _PRO_CASES.get(case_id)
                if case is not None:
                    await websocket.send_json(case.get("scan_state", {}))
                last_sent = now
            await asyncio.sleep(0.25)
    except WebSocketDisconnect:
        pass
    finally:
        _PRO_WS_CLIENTS.get(case_id, set()).discard(websocket)


# ---------------------------------------------------------------------------
# 7. Audit & Independent Verification
# ---------------------------------------------------------------------------


@pro_router.get("/cases/{case_id}/audit")
def get_case_audit(
    case_id: str,
    request: Request,
    action: Optional[str] = None,
    operator: Optional[str] = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=1000),
) -> Dict[str, Any]:
    """Return paged audit entries for a case, with optional action/operator filters."""
    _require_authenticated(request)
    case = _get_case_or_404(case_id)
    log_path = Path(case["case_dir"]) / "audit.log"
    entries: List[Dict[str, Any]] = []
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if rec.get("type") == "CHECKPOINT":
                entries.append({
                    "seq": rec.get("seq", 0),
                    "type": "CHECKPOINT",
                    "timestamp": rec.get("timestamp_utc", ""),
                    "operator": "system",
                    "action": "Checkpoint signed",
                    "details": rec.get("commit_string", ""),
                    "entry_hash": rec.get("signature", "")[:16],
                    "is_checkpoint": True,
                })
            else:
                data = rec.get("data", {})
                entries.append({
                    "seq": data.get("seq", rec.get("seq", 0)),
                    "type": "EVENT",
                    "timestamp": data.get("timestamp_utc", data.get("timestamp", "")),
                    "operator": data.get("actor", "system"),
                    "role": data.get("role", ""),
                    "action": data.get("action", ""),
                    "details": json.dumps(data.get("details", {})),
                    "entry_hash": rec.get("entry_hash", ""),
                    "is_checkpoint": False,
                })

    if action:
        q = action.lower()
        entries = [e for e in entries if q in str(e.get("action", "")).lower()]
    if operator:
        q = operator.lower()
        entries = [e for e in entries if q in str(e.get("operator", "")).lower()]

    total = len(entries)
    return {"entries": entries[offset : offset + limit], "total": total, "offset": offset, "limit": limit}


@pro_router.post("/cases/{case_id}/audit/verify")
def verify_case_integrity(case_id: str, request: Request) -> Dict[str, Any]:
    """Run real cryptographic verification (hash chain, checkpoint sigs, manifest sig, artifact hashes)."""
    _require_authenticated(request)
    case = _get_case_or_404(case_id)
    case_dir = Path(case["case_dir"])

    from tools.aegis_verify import verify_artifacts, verify_audit_log, verify_manifest

    log_ok, log_errs, total_events, num_cps = verify_audit_log(case_dir / "audit.log")
    man_ok, man_errs, man_data = verify_manifest(case_dir / "manifest.json")
    art_ok, art_errs, num_arts = verify_artifacts(case_dir, man_data)

    overall = "VERIFIED" if (log_ok and man_ok and art_ok) else "TAMPERED"
    return {
        "status": overall,
        "key_id": man_data.get("key_id", GLOBAL_KEY_MGR.get_active_key_id()),
        "checks": {
            "hash_chain": {"passed": log_ok, "total_entries": total_events, "errors": log_errs},
            "checkpoint_signatures": {"passed": log_ok, "verified_checkpoints": num_cps},
            "manifest_signature": {"passed": man_ok, "errors": man_errs},
            "artifact_hashes": {"passed": art_ok, "verified_count": num_arts, "errors": art_errs},
        },
        "discrepancies": log_errs + man_errs + art_errs,
        "verify_command": f"python aegis_verify.py {case_dir}",
    }


@pro_router.post("/cases/{case_id}/audit/verifier-bundle")
def export_verifier_bundle(case_id: str, request: Request) -> Dict[str, Any]:
    """Export standalone verifier bundle (case files + public key + tools/aegis_verify.py)."""
    ctx = _require_examiner_or_admin(request)
    case = _get_case_or_404(case_id)
    case_dir = Path(case["case_dir"])
    verifier_src = Path("tools/aegis_verify.py")
    if verifier_src.exists():
        shutil.copy2(verifier_src, case_dir / "aegis_verify.py")
    (case_dir / "public_key.pem").write_text(GLOBAL_KEY_MGR.export_public_key_pem(), encoding="utf-8")
    _write_signed_manifest(case)
    _log_case_audit(case, ctx, "VERIFIER_BUNDLE_EXPORTED", {"bundle_dir": str(case_dir)})
    return {
        "bundle_dir": str(case_dir),
        "verifier_script": str(case_dir / "aegis_verify.py"),
        "public_key_pem": str(case_dir / "public_key.pem"),
        "manifest_json": str(case_dir / "manifest.json"),
    }


@pro_router.get("/cases/{case_id}/audit/export")
def export_case_audit_jsonl(case_id: str, request: Request) -> Response:
    """Download the raw JSONL audit log for a case."""
    _require_authenticated(request)
    case = _get_case_or_404(case_id)
    log_path = Path(case["case_dir"]) / "audit.log"
    content = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    return Response(content=content, media_type="application/x-ndjson")


# ---------------------------------------------------------------------------
# 8. Reports (Templates, Autoescaped Live Preview, Generation)
# ---------------------------------------------------------------------------


_REPORT_HTML_TEMPLATE = _JINJA_ENV.from_string("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{{ title }} - {{ case_id }}</title>
<style>
  body { font-family: system-ui, sans-serif; color: #16293F; margin: 32px; line-height: 1.5; }
  h1 { margin-bottom: 4px; }
  .meta { color: #526277; font-size: 13px; margin-bottom: 20px; }
  table { width: 100%; border-collapse: collapse; margin: 16px 0; font-size: 13px; }
  th, td { border: 1px solid #D0D7E2; padding: 6px 10px; text-align: left; }
  th { background: #F4F5F7; }
  .notice { color: #526277; font-size: 12px; margin-top: 16px; }
  code { font-family: Consolas, monospace; background: #F4F5F7; padding: 2px 4px; }
</style>
</head>
<body>
  <h1>{{ template_title }}</h1>
  <div class="meta">Case {{ case_id }} &middot; Examiner {{ examiner }} &middot; {{ generated_at }}</div>
  {% if "case_summary" in sections %}
  <h2>Case Summary</h2>
  <table>
    <tr><th>Title</th><td>{{ title }}</td></tr>
    <tr><th>Organisation</th><td>{{ organisation }}</td></tr>
    <tr><th>Artifacts Found</th><td>{{ artifacts|length }}</td></tr>
  </table>
  {% endif %}
  {% if "evidence_source" in sections %}
  <h2>Evidence Source and Geometry</h2>
  <table>
    <tr><th>Label</th><th>Serial</th><th>Size (bytes)</th><th>Geometry</th></tr>
    {% for s in sources %}
    <tr><td>{{ s.label }}</td><td>{{ s.serial }}</td><td>{{ s.size_bytes }}</td><td>{{ s.geometry }}</td></tr>
    {% endfor %}
  </table>
  {% endif %}
  {% if "artifact_inventory" in sections %}
  <h2>Artifact Inventory</h2>
  <table>
    <tr><th>Name</th><th>State</th><th>Recoverability</th><th>Size</th><th>SHA-256</th></tr>
    {% for a in artifacts[:200] %}
    <tr><td>{{ a.name }}</td><td>{{ a.state }}</td><td>{{ a.recoverability_label }}</td><td>{{ a.size_bytes }}</td><td><code>{{ a.get("sha256", "") }}</code></td></tr>
    {% endfor %}
  </table>
  {% endif %}
  {% if "audit_extract" in sections %}
  <h2>Verification Steps</h2>
  <p>Run <code>python aegis_verify.py {{ case_dir }}</code> to verify the Ed25519 manifest and SHA-256 audit chain independently.</p>
  {% endif %}
  <p class="notice">Recoverability labels describe the state of the data on the source. They are not a guarantee of recovery.</p>
</body>
</html>""")


@pro_router.get("/cases/{case_id}/reports/templates")
def list_report_templates(case_id: str, request: Request) -> Dict[str, Any]:
    _require_authenticated(request)
    _get_case_or_404(case_id)
    return {
        "templates": [
            {"id": "forensic_case_report", "name": "Forensic case report"},
            {"id": "executive_summary", "name": "Executive summary"},
            {"id": "chain_of_custody", "name": "Chain of custody extract"},
        ],
        "sections": [
            {"id": "case_summary", "label": "Case summary"},
            {"id": "evidence_source", "label": "Evidence source and geometry"},
            {"id": "method_versions", "label": "Method and tool versions"},
            {"id": "artifact_inventory", "label": "Artifact inventory by type"},
            {"id": "recoverability_summary", "label": "Recoverability summary"},
            {"id": "repairs_performed", "label": "Repairs performed"},
            {"id": "audit_extract", "label": "Chain of custody extract"},
            {"id": "full_hash_list", "label": "Appendix: full hash list"},
        ],
    }


def _render_report_html(case: Dict[str, Any], req: ReportPreviewRequest) -> str:
    tpl_titles = {
        "forensic_case_report": "Forensic case report",
        "executive_summary": "Executive summary",
        "chain_of_custody": "Chain of custody extract",
    }
    return _REPORT_HTML_TEMPLATE.render(
        template_title=tpl_titles.get(req.template_id, "Forensic case report"),
        case_id=case["case_id"],
        title=case["title"],
        examiner=req.examiner or case["examiner"],
        organisation=req.organisation or case.get("organisation", ""),
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        sections=req.sections,
        sources=case.get("sources", []),
        artifacts=case.get("artifacts", []),
        case_dir=case["case_dir"],
    )


@pro_router.post("/cases/{case_id}/reports/preview")
def preview_case_report(case_id: str, req: ReportPreviewRequest, request: Request) -> Dict[str, Any]:
    """Render autoescaped live HTML report preview."""
    _require_authenticated(request)
    case = _get_case_or_404(case_id)
    html = _render_report_html(case, req)
    return {"html": html}


@pro_router.post("/cases/{case_id}/reports/generate")
def generate_case_report(case_id: str, req: ReportGenerateRequest, request: Request) -> Dict[str, Any]:
    """Generate HTML/CSV/PDF report into the case folder with signed manifest."""
    ctx = _require_examiner_or_admin(request)
    case = _get_case_or_404(case_id)
    dest_dir = Path(req.destination_dir) if req.destination_dir else (Path(case["case_dir"]) / "reports")
    dest_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = sanitize_filename(f"{case['case_id']}_report_{ts}.{req.format}")
    out_path = resolve_within(dest_dir, filename)

    if req.format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["id", "name", "state", "recoverability_label", "size_bytes", "sha256", "blake3"])
        for a in case.get("artifacts", []):
            writer.writerow([
                a["id"],
                a["name"],
                a.get("state", ""),
                a.get("recoverability_label", ""),
                a.get("size_bytes", 0),
                a.get("sha256", ""),
                a.get("blake3", ""),
            ])
        out_path.write_text(buf.getvalue(), encoding="utf-8")
    else:
        html = _render_report_html(case, req)
        out_path.write_text(html, encoding="utf-8")

    with _PRO_CASE_LOCK:
        _log_case_audit(case, ctx, "REPORT_GENERATED", {"format": req.format, "path": str(out_path)})
        _write_signed_manifest(case)

    return {
        "report_path": str(out_path),
        "format": req.format,
        "sha256": hashlib.sha256(out_path.read_bytes()).hexdigest(),
    }

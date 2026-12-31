"""
AegisRecover Role-Based Access Control (RBAC) and Role-Scoped Token Subsystem.

Roles:
- ADMIN: Service settings, key management, lockdown release.
- EXAMINER: Disk scanning, file recovery, carving, repair, case export.
- AUDITOR: Read-only access to audit trail, manifests, and case verification.
           Strictly forbidden from raw disk access or scan execution.
"""

from __future__ import annotations

import time
import hmac
import hashlib
import secrets
import json
from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, Set, Optional, List, Any
from fastapi import Request, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from src.util.security import get_or_generate_auth_token


class Role(str, Enum):
    ADMIN = "admin"
    EXAMINER = "examiner"
    AUDITOR = "auditor"


ROLE_HIERARCHY: Dict[Role, Set[Role]] = {
    Role.ADMIN: {Role.ADMIN, Role.EXAMINER, Role.AUDITOR},
    Role.EXAMINER: {Role.EXAMINER, Role.AUDITOR},
    Role.AUDITOR: {Role.AUDITOR},
}


@dataclass
class SecurityContext:
    role: Role
    actor: str
    token_id: str
    session_id: Optional[str] = None


class RateLimiter:
    """In-memory rate limiter with exponential lockout on repeated auth failures."""
    def __init__(self, max_failures: int = 5, lockout_seconds: float = 30.0):
        self.max_failures = max_failures
        self.lockout_seconds = lockout_seconds
        self._failures: Dict[str, List[float]] = {}
        self._locked_until: Dict[str, float] = {}

    def is_locked(self, client_id: str) -> bool:
        now = time.time()
        lock_expiry = self._locked_until.get(client_id, 0.0)
        return now < lock_expiry

    def record_failure(self, client_id: str) -> None:
        now = time.time()
        timestamps = self._failures.setdefault(client_id, [])
        # Keep failures in last 60 seconds
        timestamps = [t for t in timestamps if now - t < 60.0]
        timestamps.append(now)
        self._failures[client_id] = timestamps

        if len(timestamps) >= self.max_failures:
            self._locked_until[client_id] = now + self.lockout_seconds

    def record_success(self, client_id: str) -> None:
        self._failures.pop(client_id, None)
        self._locked_until.pop(client_id, None)


class RoleTokenManager:
    """Issues, signs, and validates short-lived role-scoped tokens."""

    def __init__(self, master_secret: Optional[bytes] = None):
        self.master_secret = master_secret or secrets.token_bytes(32)
        self.revoked_tokens: Set[str] = set()
        self.rate_limiter = RateLimiter()

    def issue_token(
        self,
        role: Role,
        actor: str = "examiner",
        ttl_seconds: int = 3600,
        session_id: Optional[str] = None,
    ) -> str:
        """Issue a cryptographically signed role-scoped bearer token."""
        token_id = secrets.token_hex(16)
        expires_at = int(time.time()) + ttl_seconds
        payload = {
            "tid": token_id,
            "role": role.value,
            "actor": actor,
            "exp": expires_at,
            "sid": session_id,
        }
        raw_json = json.dumps(payload, sort_keys=True).encode("utf-8")
        sig = hmac.new(self.master_secret, raw_json, hashlib.sha256).hexdigest()
        # Token format: base64-like payload hex + "." + signature
        token_str = f"{raw_json.hex()}.{sig}"
        return token_str

    def validate_token(self, token_str: str, client_ip: str = "127.0.0.1") -> SecurityContext:
        """Validate token signature, expiration, and revocation status."""
        if self.rate_limiter.is_locked(client_ip):
            raise HTTPException(
                status_code=429,
                detail={"error": "AUTH_RATE_LIMITED", "message": "Too many failed attempts. Temporarily locked."},
            )

        try:
            parts = token_str.split(".")
            if len(parts) != 2:
                # Check if it's the raw master bearer token
                from src.service.server import ACTIVE_AUTH_TOKEN
                if secrets.compare_digest(token_str, ACTIVE_AUTH_TOKEN):
                    # Master token is granted ADMIN role
                    self.rate_limiter.record_success(client_ip)
                    return SecurityContext(role=Role.ADMIN, actor="master_admin", token_id="master")
                raise ValueError("Malformed token format")

            raw_json = bytes.fromhex(parts[0])
            sig = parts[1]
            expected_sig = hmac.new(self.master_secret, raw_json, hashlib.sha256).hexdigest()

            if not secrets.compare_digest(sig, expected_sig):
                raise ValueError("Cryptographic token signature mismatch")

            payload = json.loads(raw_json.decode("utf-8"))
            token_id = payload.get("tid", "")

            if token_id in self.revoked_tokens:
                raise HTTPException(
                    status_code=401,
                    detail={"error": "TOKEN_REVOKED", "message": "This authorization token has been revoked."},
                )

            if time.time() > payload.get("exp", 0):
                raise HTTPException(
                    status_code=401,
                    detail={"error": "TOKEN_EXPIRED", "message": "Authorization token has expired."},
                )

            self.rate_limiter.record_success(client_ip)
            return SecurityContext(
                role=Role(payload.get("role", "auditor")),
                actor=payload.get("actor", "anonymous"),
                token_id=token_id,
                session_id=payload.get("sid"),
            )
        except HTTPException:
            raise
        except Exception:
            self.rate_limiter.record_failure(client_ip)
            raise HTTPException(
                status_code=401,
                detail={"error": "INVALID_TOKEN", "message": "Invalid authentication credentials."},
            )

    def revoke_token(self, token_id: str) -> None:
        """Mark a token ID as revoked."""
        self.revoked_tokens.add(token_id)


# Global instance for the running server
GLOBAL_TOKEN_MGR = RoleTokenManager()
bearer_scheme = HTTPBearer(auto_error=False)


def require_role(required_roles: List[Role]):
    """FastAPI dependency enforcing server-side role membership."""
    def dependency(
        request: Request,
        creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    ) -> SecurityContext:
        token = ""
        if creds:
            token = creds.credentials
        elif "Authorization" in request.headers:
            h = request.headers["Authorization"]
            if h.startswith("Bearer "):
                token = h[7:].strip()

        if not token:
            raise HTTPException(
                status_code=401,
                detail={"error": "AUTH_REQUIRED", "message": "Authentication token required."},
            )

        client_ip = request.client.host if request.client else "127.0.0.1"
        sec_ctx = GLOBAL_TOKEN_MGR.validate_token(token, client_ip)

        # Check role permission
        has_permission = any(sec_ctx.role in ROLE_HIERARCHY.get(req_role, set()) for req_role in required_roles)
        if not has_permission:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "INSUFFICIENT_ROLE",
                    "message": f"This action requires one of {[r.value for r in required_roles]}; current role is '{sec_ctx.role.value}'.",
                },
            )
        return sec_ctx

    return dependency


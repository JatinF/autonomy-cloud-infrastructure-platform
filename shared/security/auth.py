"""Security helpers: mTLS peer identity verification, RBAC, and audit logging."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class AuditEntry:
    timestamp: str
    principal: str
    action: str
    resource: str
    allowed: bool


class SecurityContext:
    """In-process RBAC and mTLS identity validator with structured audit trail."""

    def __init__(self, allowed_certs: set[str] | None = None) -> None:
        self.allowed_certs = allowed_certs or {"edge-collector-airport-01", "fleet-sim-01"}
        self.audit_log: list[AuditEntry] = []

    def verify_mtls_identity(self, client_cn: str) -> bool:
        ok = client_cn in self.allowed_certs
        self.audit_log.append(
            AuditEntry(
                timestamp=datetime.now(timezone.utc).isoformat(),
                principal=client_cn,
                action="mtls_handshake",
                resource="telemetry-gateway",
                allowed=ok,
            )
        )
        return ok

    def authorize(self, role: str, action: str, resource: str) -> bool:
        role_perms = {
            "admin": {"read", "write", "replay", "deploy"},
            "operator": {"read", "replay"},
            "viewer": {"read"},
        }
        allowed = action in role_perms.get(role, set())
        self.audit_log.append(
            AuditEntry(
                timestamp=datetime.now(timezone.utc).isoformat(),
                principal=role,
                action=action,
                resource=resource,
                allowed=allowed,
            )
        )
        return allowed

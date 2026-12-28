import json
from typing import Any
from sqlalchemy.orm import Session

from app.models.media import AuditLog


def log_audit(
    db: Session,
    *,
    user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int | None = None,
    details: dict[str, Any] | str | None = None,
    ip_address: str | None = None,
) -> None:
    serialized = json.dumps(details, default=str) if isinstance(details, dict) else details
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=serialized,
            ip_address=ip_address,
        )
    )

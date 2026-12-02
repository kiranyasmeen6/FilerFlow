import uuid

from sqlalchemy.orm import Session

from .models import AuditEvent


def log_event(db: Session, actor_id: uuid.UUID | None, event_type: str, entity_type: str,
              entity_id: uuid.UUID, description: str):
    """Add an audit event to the session (the caller commits)."""
    db.add(AuditEvent(actor_user_id=actor_id, event_type=event_type, entity_type=entity_type,
                      entity_id=entity_id, event_description=description))

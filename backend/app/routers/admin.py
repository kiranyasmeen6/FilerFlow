"""Admin: manage accounts and verify consultants. Admins never see document contents."""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import log_event
from ..database import get_db
from ..models import (
    AuditEvent, ConsultantProfile, FinancialDocument, TaxYearWorkspace, User, UserRole, VerificationStatus, utcnow,
)
from ..schemas import AdminStatusIn, AdminUserOut, AdminVerifyIn
from ..security import require_roles

router = APIRouter(prefix="/api/admin", tags=["Admin"])
admin_only = require_roles(UserRole.ADMIN)


def admin_user_out(u: User) -> AdminUserOut:
    out = AdminUserOut.model_validate(u)
    if u.consultant_profile:
        out.consultant_verification = u.consultant_profile.verification_status
        out.professional_information = u.consultant_profile.professional_information
    return out


@router.get("/stats")
def stats(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    count = lambda stmt: db.scalar(stmt) or 0
    return {
        "taxpayers": count(select(func.count()).select_from(User).where(User.role == UserRole.TAXPAYER)),
        "consultants": count(select(func.count()).select_from(User).where(User.role == UserRole.CONSULTANT)),
        "pending_consultants": count(select(func.count()).select_from(ConsultantProfile)
                                     .where(ConsultantProfile.verification_status == VerificationStatus.PENDING)),
        "workspaces": count(select(func.count()).select_from(TaxYearWorkspace)),
        "documents": count(select(func.count()).select_from(FinancialDocument)),
    }


@router.get("/users", response_model=list[AdminUserOut])
def list_users(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return [admin_user_out(u) for u in db.scalars(select(User).order_by(User.created_at.desc())).all()]


@router.put("/users/{user_id}/status", response_model=AdminUserOut)
def set_status(user_id: uuid.UUID, data: AdminStatusIn, admin: User = Depends(admin_only),
               db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, "User not found.")
    if u.user_id == admin.user_id:
        raise HTTPException(400, "You cannot change your own account status.")
    u.account_status = data.account_status
    log_event(db, admin.user_id, "ACCOUNT_STATUS_CHANGED", "User", u.user_id, f"Set to {data.account_status.value}")
    db.commit()
    return admin_user_out(u)


@router.put("/consultants/{user_id}/verification", response_model=AdminUserOut)
def verify_consultant(user_id: uuid.UUID, data: AdminVerifyIn, admin: User = Depends(admin_only),
                      db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if u is None or u.consultant_profile is None:
        raise HTTPException(404, "Consultant not found.")
    p = u.consultant_profile
    p.verification_status = VerificationStatus(data.verification_status)
    p.verification_date = utcnow()
    p.verified_by = admin.user_id
    log_event(db, admin.user_id, "CONSULTANT_VERIFICATION", "ConsultantProfile", p.consultant_id,
              f"Consultant {data.verification_status}")
    db.commit()
    return admin_user_out(u)


@router.get("/audit-events")
def audit_events(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditEvent).order_by(AuditEvent.occurred_at.desc()).limit(200)).all()
    return [{"occurred_at": e.occurred_at, "event_type": e.event_type, "entity_type": e.entity_type,
             "actor_user_id": e.actor_user_id, "event_description": e.event_description} for e in rows]

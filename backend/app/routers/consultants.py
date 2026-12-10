"""Consultant verification endpoints.

- /api/consultant/verification...   the consultant fills details, uploads proofs, submits
- /api/consultants...               verified consultant directory and public profiles (any logged-in user)
- /api/admin/consultant-verifications...  admin review queue, document review and decision
"""
import uuid
from datetime import date
from pathlib import PurePath

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import log_event
from ..config import get_settings
from ..consultant_models import (
    CHANGES_REQUIRED, DOC_ACCEPTED, DOC_PENDING, DOC_REJECTED, DRAFT, REJECTED, REVOKED, STATES, SUBMITTED, VERIFIED,
    ConsultantCredential, ConsultantVerification,
)
from ..consultant_verification import (
    ADMIN_CHECKLIST, BODY_WEBSITES, CREDENTIAL_TYPES, DECLARATION, LANGUAGES, PROFESSIONAL_BODIES, PUBLIC_FIELDS,
    SPECIALISATIONS, CredentialReviewIn, DecisionIn, SubmitIn, VerificationDetailsIn, apply_decision,
    automatic_checks, badge_active, detail_problems, find_by_code, get_or_create, public_profile, requirements,
    verification_out,
)
from ..crypto import DecryptionError, decrypt_bytes, encrypt_bytes, sha256_hex
from ..database import get_db
from ..filetypes import ALLOWED, detect_kind
from ..models import AccountStatus, AuditEvent, ConsultantProfile, User, UserRole, VerificationStatus, utcnow
from ..security import get_current_user, require_roles
from ..storage import StorageError, get_storage

settings = get_settings()
consultant_only = require_roles(UserRole.CONSULTANT)
admin_only = require_roles(UserRole.ADMIN)
CREDENTIAL_KINDS = ("pdf", "jpg", "png", "webp")

me_router = APIRouter(prefix="/api/consultant/verification", tags=["Consultant verification"])
public_router = APIRouter(prefix="/api/consultants", tags=["Verified consultants"])
admin_router = APIRouter(prefix="/api/admin/consultant-verifications", tags=["Admin: consultant verification"])

EDITABLE = (DRAFT, CHANGES_REQUIRED, REJECTED, REVOKED)


def options() -> dict:
    return {
        "professional_bodies": PROFESSIONAL_BODIES, "body_websites": BODY_WEBSITES,
        "credential_types": {k: v[0] for k, v in CREDENTIAL_TYPES.items()},
        "specialisations": SPECIALISATIONS, "languages": LANGUAGES, "declaration": DECLARATION,
        "admin_checklist": [{"key": k, "label": l, "required": r} for k, l, r in ADMIN_CHECKLIST],
        "max_upload_mb": settings.max_upload_mb,
    }


def my_profile(user: User) -> ConsultantProfile:
    if user.consultant_profile is None:
        raise HTTPException(403, "Only consultants have a verification.")
    return user.consultant_profile


def full_state(db: Session, profile: ConsultantProfile, v: ConsultantVerification) -> dict:
    return {
        "verification": verification_out(v),
        "profile_status": profile.verification_status.value,
        "badge_active": badge_active(profile, v),
        "requirements": requirements(v),
        "missing": detail_problems(v),
        "checks": automatic_checks(db, v, profile.user),
        "can_edit_all": v.status in EDITABLE,
        "can_edit_public": v.status in EDITABLE or v.status == VERIFIED,
        "can_upload": v.status in EDITABLE or v.status == VERIFIED,
        "can_submit": (v.status in EDITABLE or v.status == VERIFIED) and not detail_problems(v),
        "public_profile": public_profile(profile, v, preview=not badge_active(profile, v)),
        "options": options(),
    }


# ================================================================== consultant (self-service)
@me_router.get("")
def my_verification(user: User = Depends(consultant_only), db: Session = Depends(get_db)):
    profile = my_profile(user)
    v = get_or_create(db, profile)
    db.commit()
    return full_state(db, profile, v)


@me_router.put("")
def save_details(data: VerificationDetailsIn, user: User = Depends(consultant_only), db: Session = Depends(get_db)):
    profile = my_profile(user)
    v = get_or_create(db, profile)
    if v.status == SUBMITTED:
        raise HTTPException(400, "Your application is being reviewed. You can make changes after the decision.")
    sent = data.model_dump(exclude_unset=True)
    if v.status == VERIFIED:
        locked = [k for k in sent if k not in PUBLIC_FIELDS and sent[k] != getattr(v, k)]
        if locked:
            raise HTTPException(400, "Your identity and licence details are verified and locked. To change them, "
                                     "upload the new document and press 'Submit for review' to renew.")
    for k, val in sent.items():
        setattr(v, k, val)
    log_event(db, user.user_id, "CONSULTANT_VERIFICATION_SAVED", "ConsultantProfile", profile.consultant_id,
              "Verification details saved")
    db.commit()
    return full_state(db, profile, v)


@me_router.post("/credentials", status_code=201)
async def upload_credential(
    file: UploadFile = File(...),
    credential_type: str = Form(...),
    title: str = Form(""),
    issued_by: str = Form(""),
    reference_number: str = Form(""),
    issue_date: str = Form(""),
    valid_until: str = Form(""),
    user: User = Depends(consultant_only),
    db: Session = Depends(get_db),
):
    profile = my_profile(user)
    v = get_or_create(db, profile)
    if v.status == SUBMITTED:
        raise HTTPException(400, "Your application is being reviewed. You can upload after the decision.")
    if credential_type not in CREDENTIAL_TYPES:
        raise HTTPException(400, "Choose what kind of document this is.")
    if credential_type in ("CNIC_FRONT", "CNIC_BACK", "SELFIE_WITH_CNIC"):
        if any(c.credential_type == credential_type and c.review_status != DOC_REJECTED for c in v.credentials):
            raise HTTPException(409, "You already uploaded this. Delete the old one first to replace it.")
    if len(v.credentials) >= 15:
        raise HTTPException(400, "You can upload at most 15 documents.")

    def parse_date(s: str, label: str):
        if not s:
            return None
        try:
            return date.fromisoformat(s)
        except ValueError:
            raise HTTPException(400, f"{label} must be a date like 2027-06-30.")
    d_issue, d_valid = parse_date(issue_date, "Issue date"), parse_date(valid_until, "Valid until")
    if d_issue and d_issue > date.today():
        raise HTTPException(400, "Issue date cannot be in the future.")
    if d_issue and d_valid and d_valid < d_issue:
        raise HTTPException(400, "'Valid until' is before the issue date.")

    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if not data:
        raise HTTPException(400, "The file is empty.")
    if len(data) > max_bytes:
        raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB.")
    name = PurePath(file.filename or "document").name[:255]
    kind = detect_kind(data, name)
    if kind not in CREDENTIAL_KINDS:
        raise HTTPException(415, "Please upload a PDF, JPG, PNG or WEBP file (a clear scan or photo).")
    file_hash = sha256_hex(data)
    if any(c.file_hash == file_hash for c in v.credentials):
        raise HTTPException(409, "You already uploaded this exact file.")

    cred_id = uuid.uuid4()
    path = f"consultants/{profile.consultant_id}/{cred_id}.enc"
    try:
        get_storage().upload(path, encrypt_bytes(data, cred_id.bytes))
    except StorageError as e:
        raise HTTPException(502, f"Could not store the file securely: {e}")
    clean = lambda s: " ".join(s.split())[:200] or None
    c = ConsultantCredential(
        credential_id=cred_id, consultant_id=profile.consultant_id, credential_type=credential_type,
        title=clean(title) or CREDENTIAL_TYPES[credential_type][0], issued_by=clean(issued_by),
        reference_number=clean(reference_number), issue_date=d_issue, valid_until=d_valid,
        document_name=name, mime_type=ALLOWED[kind], file_size=len(data), file_hash=file_hash, storage_path=path,
        is_public=CREDENTIAL_TYPES[credential_type][1],
    )
    db.add(c)
    log_event(db, user.user_id, "CONSULTANT_CREDENTIAL_UPLOADED", "ConsultantCredential", cred_id,
              f"{credential_type}: {name} (SHA-256 {file_hash[:12]}...)")
    db.commit()
    db.refresh(v)
    return full_state(db, profile, v)


def _own_credential(db: Session, user: User, credential_id: uuid.UUID) -> ConsultantCredential:
    profile = my_profile(user)
    c = db.get(ConsultantCredential, credential_id)
    if c is None or c.consultant_id != profile.consultant_id:
        raise HTTPException(404, "Document not found.")
    return c


@me_router.delete("/credentials/{credential_id}")
def delete_credential(credential_id: uuid.UUID, user: User = Depends(consultant_only), db: Session = Depends(get_db)):
    c = _own_credential(db, user, credential_id)
    v = c.verification
    if v.status == SUBMITTED:
        raise HTTPException(400, "Your application is being reviewed. You can change documents after the decision.")
    if c.review_status == DOC_ACCEPTED:
        raise HTTPException(400, "This document was already accepted by FilerFlow and cannot be deleted.")
    try:
        get_storage().delete(c.storage_path)
    except StorageError:
        pass
    log_event(db, user.user_id, "CONSULTANT_CREDENTIAL_DELETED", "ConsultantCredential", c.credential_id, c.document_name)
    db.delete(c)
    db.commit()
    db.refresh(v)
    return full_state(db, user.consultant_profile, v)


def _file_response(c: ConsultantCredential) -> Response:
    try:
        data = decrypt_bytes(get_storage().download(c.storage_path), c.credential_id.bytes)
    except (StorageError, DecryptionError) as e:
        raise HTTPException(502, f"Could not open the stored file: {e}")
    if sha256_hex(data) != c.file_hash:
        raise HTTPException(502, "The stored file does not match the fingerprint recorded at upload.")
    safe = c.document_name.encode("ascii", "ignore").decode().replace('"', "")
    return Response(content=data, media_type=c.mime_type,
                    headers={"Content-Disposition": f'inline; filename="{safe}"', "Cache-Control": "no-store"})


@me_router.get("/credentials/{credential_id}/file")
def my_credential_file(credential_id: uuid.UUID, user: User = Depends(consultant_only), db: Session = Depends(get_db)):
    return _file_response(_own_credential(db, user, credential_id))


@me_router.post("/submit")
def submit(data: SubmitIn, user: User = Depends(consultant_only), db: Session = Depends(get_db)):
    profile = my_profile(user)
    v = get_or_create(db, profile)
    if v.status == SUBMITTED:
        raise HTTPException(400, "Already submitted. Please wait for the review.")
    if not data.accept_declaration:
        raise HTTPException(400, "Please read and accept the declaration.")
    missing = detail_problems(v)
    if missing:
        raise HTTPException(400, "Please complete: " + "; ".join(missing) + ".")
    renewal = v.status == VERIFIED
    v.status = SUBMITTED
    v.submitted_at = utcnow()
    v.submission_count = (v.submission_count or 0) + 1
    v.declaration_accepted_at = utcnow()
    if profile.verification_status == VerificationStatus.REJECTED:
        profile.verification_status = VerificationStatus.PENDING
    log_event(db, user.user_id, "CONSULTANT_VERIFICATION_SUBMITTED", "ConsultantProfile", profile.consultant_id,
              ("Renewal" if renewal else "Application") + f" submitted (submission {v.submission_count})")
    db.commit()
    return full_state(db, profile, v)


# ================================================================== verified consultants (taxpayers)
def _verified_pairs(db: Session):
    rows = db.execute(select(ConsultantProfile, ConsultantVerification)
                      .join(ConsultantVerification, ConsultantVerification.consultant_id == ConsultantProfile.consultant_id)
                      .join(User, User.user_id == ConsultantProfile.user_id)
                      .where(ConsultantProfile.verification_status == VerificationStatus.VERIFIED,
                             User.account_status == AccountStatus.ACTIVE)).all()
    return [(p, v) for p, v in rows if badge_active(p, v)]


@public_router.get("")
def directory(q: str = "", city: str = "", specialisation: str = "", _: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    out = []
    ql = q.strip().lower()
    for p, v in _verified_pairs(db):
        pp = public_profile(p, v)
        hay = " ".join(str(x or "") for x in (pp["full_name"], pp["firm_name"], pp["city"],
                                              pp["highest_qualification"], pp["professional_body"])).lower()
        if ql and ql not in hay:
            continue
        if city and (pp["city"] or "").lower() != city.lower():
            continue
        if specialisation and specialisation not in pp["specialisations"]:
            continue
        out.append(pp)
    out.sort(key=lambda x: (-(x["years_experience"] or 0), x["full_name"]))
    return {"consultants": out, "specialisations": SPECIALISATIONS,
            "cities": sorted({p["city"] for p in out if p["city"]})}


@public_router.get("/check/{code}")
def check_code(code: str, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """A taxpayer types the FilerFlow ID a consultant gave them, to confirm the consultant is really verified."""
    v = find_by_code(db, code)
    p = db.get(ConsultantProfile, v.consultant_id) if v else None
    if p is None:
        return {"found": False, "message": "No FilerFlow consultant has this ID. Do not share documents with this person."}
    if not badge_active(p, v) or p.user.account_status != AccountStatus.ACTIVE:
        return {"found": True, "verified": False,
                "message": f"{p.user.full_name} is registered on FilerFlow but is NOT verified at the moment."}
    return {"found": True, "verified": True, "message": f"{p.user.full_name} is a verified FilerFlow consultant.",
            "consultant": public_profile(p, v)}


@public_router.get("/{consultant_id}")
def consultant_profile(consultant_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = db.get(ConsultantProfile, consultant_id)
    v = db.get(ConsultantVerification, consultant_id) if p else None
    own = p is not None and p.user_id == user.user_id
    if p is None or v is None or (not badge_active(p, v) and not own and user.role != UserRole.ADMIN):
        raise HTTPException(404, "This consultant is not verified on FilerFlow.")
    return public_profile(p, v, preview=not badge_active(p, v))


# ================================================================== admin review
def _admin_get(db: Session, user_id: uuid.UUID) -> tuple[ConsultantProfile, ConsultantVerification]:
    u = db.get(User, user_id)
    if u is None or u.consultant_profile is None:
        raise HTTPException(404, "Consultant not found.")
    v = get_or_create(db, u.consultant_profile)
    return u.consultant_profile, v


@admin_router.get("")
def queue(status: str = "", _: User = Depends(admin_only), db: Session = Depends(get_db)):
    rows = db.execute(select(ConsultantProfile, ConsultantVerification, User)
                      .join(User, User.user_id == ConsultantProfile.user_id)
                      .outerjoin(ConsultantVerification,
                                 ConsultantVerification.consultant_id == ConsultantProfile.consultant_id)).all()
    counts = {s: 0 for s in STATES}
    items = []
    for p, v, u in rows:
        st = v.status if v else DRAFT
        counts[st] += 1
        if status and st != status:
            continue
        creds = v.credentials if v else []
        items.append({
            "user_id": u.user_id, "consultant_id": p.consultant_id, "full_name": u.full_name, "email": u.email,
            "account_status": u.account_status.value, "status": st, "profile_status": p.verification_status.value,
            "badge_active": badge_active(p, v), "professional_body": v.professional_body if v else None,
            "city": v.city if v else None, "submitted_at": v.submitted_at if v else None,
            "submission_count": v.submission_count if v else 0, "verified_until": v.verified_until if v else None,
            "documents": len(creds), "documents_pending": sum(c.review_status == DOC_PENDING for c in creds),
            "failed_checks": sum(c["result"] == "fail" for c in automatic_checks(db, v, u)) if v and v.status == SUBMITTED else 0,
            "joined": u.created_at,
        })
    order = {SUBMITTED: 0, CHANGES_REQUIRED: 1, DRAFT: 2, VERIFIED: 3, REJECTED: 4, REVOKED: 5}
    items.sort(key=lambda x: (order.get(x["status"], 9), x["submitted_at"] or x["joined"]))
    return {"items": items, "counts": counts}


@admin_router.get("/{user_id}")
def review_detail(user_id: uuid.UUID, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    p, v = _admin_get(db, user_id)
    db.commit()
    u = p.user
    history = db.scalars(select(AuditEvent).where(AuditEvent.entity_id == p.consultant_id)
                         .order_by(AuditEvent.occurred_at.desc()).limit(50)).all()
    return {
        "user": {"user_id": u.user_id, "full_name": u.full_name, "email": u.email, "username": u.username,
                 "account_status": u.account_status.value, "created_at": u.created_at},
        "profile_status": p.verification_status.value, "badge_active": badge_active(p, v),
        "verification": verification_out(v), "admin_checklist": v.admin_checklist or {},
        "requirements": requirements(v), "checks": automatic_checks(db, v, u),
        "missing": detail_problems(v),
        "history": [{"occurred_at": e.occurred_at, "event_type": e.event_type, "event_description": e.event_description}
                    for e in history],
        "options": options(),
    }


@admin_router.get("/{user_id}/credentials/{credential_id}/file")
def admin_credential_file(user_id: uuid.UUID, credential_id: uuid.UUID, admin: User = Depends(admin_only),
                          db: Session = Depends(get_db)):
    p, _ = _admin_get(db, user_id)
    c = db.get(ConsultantCredential, credential_id)
    if c is None or c.consultant_id != p.consultant_id:
        raise HTTPException(404, "Document not found.")
    log_event(db, admin.user_id, "CONSULTANT_CREDENTIAL_VIEWED", "ConsultantCredential", c.credential_id,
              f"Admin opened {c.document_name}")
    db.commit()
    return _file_response(c)


@admin_router.put("/{user_id}/credentials/{credential_id}")
def review_credential(user_id: uuid.UUID, credential_id: uuid.UUID, data: CredentialReviewIn,
                      admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    p, v = _admin_get(db, user_id)
    c = db.get(ConsultantCredential, credential_id)
    if c is None or c.consultant_id != p.consultant_id:
        raise HTTPException(404, "Document not found.")
    if data.review_status == DOC_REJECTED and not (data.review_note or "").strip():
        raise HTTPException(400, "Write why this document is rejected, so the consultant can fix it.")
    c.review_status = data.review_status
    c.review_note = (data.review_note or "").strip() or None
    c.reviewed_at = utcnow()
    log_event(db, admin.user_id, "CONSULTANT_CREDENTIAL_" + data.review_status, "ConsultantProfile", p.consultant_id,
              f"{c.title or c.credential_type}: {data.review_status}" + (f" ({c.review_note})" if c.review_note else ""))
    db.commit()
    return review_detail(user_id, admin, db)


@admin_router.post("/{user_id}/decision")
def decide(user_id: uuid.UUID, data: DecisionIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    p, v = _admin_get(db, user_id)
    apply_decision(db, admin, p, v, data)
    db.commit()
    return review_detail(user_id, admin, db)

"""Consultant verification: requirements, automatic checks, admin decision and public (trust) profile.

How a consultant becomes "FilerFlow Verified":
1. Consultant fills identity + professional details and uploads proofs (CNIC both sides, selfie holding CNIC,
   highest degree, and at least one licence to practise: ICAP/ICMA/PIPFA/ACCA membership, FBR income tax
   practitioner registration or Bar Council licence). Files are AES-256-GCM encrypted like taxpayer documents.
2. Consultant accepts a declaration and submits. Automatic checks run (CNIC format, CNIC or files reused by
   another account, expired licences, name on CNIC vs account name, age).
3. An administrator opens every file, accepts or rejects each one, confirms the registration number on the
   issuing body's own register, ticks the manual checklist and decides: Verified, Changes required or Rejected.
4. Taxpayers see only verified consultants, with the checks that were done, the licence numbers (so they can
   check them on the issuing body's site themselves) and a FilerFlow verification ID. The badge expires on the
   earliest licence expiry date, or after one year, and the consultant renews by submitting again.
"""
import re
import uuid
from datetime import date, datetime, timedelta

from fastapi import HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import String, cast, func, select
from sqlalchemy.orm import Session

from .audit import log_event
from .consultant_models import (
    CHANGES_REQUIRED, DOC_ACCEPTED, DOC_PENDING, DOC_REJECTED, DRAFT, REJECTED, REVOKED, SUBMITTED, VERIFIED,
    ConsultantCredential, ConsultantVerification,
)
from .emailer import email_configured, send_email
from .models import ConsultantProfile, TaxpayerProfile, User, VerificationStatus, utcnow

# ------------------------------------------------------------------ reference lists
PROFESSIONAL_BODIES = {
    "ICAP": "Institute of Chartered Accountants of Pakistan (ICAP)",
    "ICMA": "Institute of Cost and Management Accountants of Pakistan (ICMA)",
    "PIPFA": "Pakistan Institute of Public Finance Accountants (PIPFA)",
    "ACCA": "Association of Chartered Certified Accountants (ACCA)",
    "BAR": "Pakistan / Provincial Bar Council (advocate)",
    "FBR_ITP": "FBR-registered Income Tax Practitioner",
    "OTHER": "Other",
}
# Where a taxpayer (or the admin) can check a member independently. Home pages only; each body has its own search.
BODY_WEBSITES = {
    "ICAP": "https://www.icap.org.pk",
    "ICMA": "https://www.icmap.com.pk",
    "PIPFA": "https://www.pipfa.org.pk",
    "ACCA": "https://www.accaglobal.com",
    "BAR": "https://www.pakistanbarcouncil.org",
    "FBR_ITP": "https://www.fbr.gov.pk",
}

CREDENTIAL_TYPES = {
    "CNIC_FRONT": ("CNIC (front side)", False),
    "CNIC_BACK": ("CNIC (back side)", False),
    "SELFIE_WITH_CNIC": ("Photo of you holding your CNIC", False),
    "DEGREE": ("Degree or qualification certificate", True),
    "MEMBERSHIP_CERTIFICATE": ("Professional body membership certificate (ICAP, ICMA, PIPFA, ACCA)", True),
    "FBR_ITP_LICENCE": ("FBR income tax practitioner registration", True),
    "BAR_LICENCE": ("Bar Council licence (advocate)", True),
    "PRACTICE_CERTIFICATE": ("Certificate of practice", True),
    "EXPERIENCE_LETTER": ("Experience letter from a firm or employer", True),
    "OTHER": ("Other supporting document", True),
}  # (label, may be listed on the public profile)
LICENCE_TYPES = ("MEMBERSHIP_CERTIFICATE", "FBR_ITP_LICENCE", "BAR_LICENCE", "PRACTICE_CERTIFICATE")

REQUIREMENTS = [
    # key, label, credential types that satisfy it
    ("CNIC_FRONT", "CNIC front side", ("CNIC_FRONT",)),
    ("CNIC_BACK", "CNIC back side", ("CNIC_BACK",)),
    ("SELFIE", "Photo of you holding your CNIC", ("SELFIE_WITH_CNIC",)),
    ("DEGREE", "Degree or qualification certificate", ("DEGREE",)),
    ("LICENCE", "At least one licence to practise (membership, FBR registration, Bar licence or practice certificate)",
     LICENCE_TYPES),
]

SPECIALISATIONS = [
    "Salaried individuals", "Business individuals", "Freelancers and IT exporters", "Wealth statement",
    "Property and capital gains", "Overseas Pakistanis", "Pensioners", "FBR notices and appeals",
]
LANGUAGES = ["Urdu", "English", "Punjabi", "Pashto", "Sindhi", "Saraiki", "Balochi", "Hindko"]

ADMIN_CHECKLIST = [
    ("identity", "CNIC images are clear, and the name, number and date of birth match the form", True),
    ("selfie", "The face in the selfie matches the CNIC photo", True),
    ("licence", "Licence / membership number confirmed on the issuing body's official register (or by contacting it)", True),
    ("qualification", "Degree or qualification certificate looks genuine and matches the stated qualification", True),
    ("contact", "Contacted the consultant by phone or email to confirm the application", False),
]

DECLARATION = ("I confirm that the information and documents I have provided are true and belong to me. I understand "
               "that FilerFlow will check them, may contact the issuing bodies, and will remove my verified status if "
               "anything is false. I will keep taxpayers' information confidential and only use it for the work they "
               "ask me to do.")

CNIC_RE = re.compile(r"^\d{5}-\d{7}-\d$")
PUBLIC_FIELDS = {"mobile", "city", "office_address", "firm_name", "specialisations", "languages", "bio"}


def normalize_cnic(v: str) -> str:
    d = re.sub(r"\D", "", v or "")
    return f"{d[:5]}-{d[5:12]}-{d[12]}" if len(d) == 13 else (v or "").strip()


def verification_code(consultant_id: uuid.UUID) -> str:
    return "FF-" + consultant_id.hex[:8].upper()


def mask_cnic(cnic: str | None) -> str | None:
    return f"{cnic[:5]}-*******-{cnic[-1]}" if cnic and CNIC_RE.match(cnic) else None


# ------------------------------------------------------------------ schemas
class VerificationDetailsIn(BaseModel):
    cnic: str | None = None
    name_on_cnic: str | None = Field(default=None, max_length=150)
    date_of_birth: date | None = None
    mobile: str | None = Field(default=None, max_length=20)
    city: str | None = Field(default=None, max_length=80)
    office_address: str | None = Field(default=None, max_length=500)
    firm_name: str | None = Field(default=None, max_length=150)
    highest_qualification: str | None = Field(default=None, max_length=150)
    professional_body: str | None = None
    membership_number: str | None = Field(default=None, max_length=40)
    fbr_itp_number: str | None = Field(default=None, max_length=40)
    ntn: str | None = Field(default=None, max_length=20)
    years_experience: int | None = Field(default=None, ge=0, le=60)
    specialisations: list[str] | None = None
    languages: list[str] | None = None
    bio: str | None = Field(default=None, max_length=1500)

    @field_validator("cnic")
    @classmethod
    def v_cnic(cls, v):
        if not v:
            return None
        v = normalize_cnic(v)
        if not CNIC_RE.match(v):
            raise ValueError("CNIC must be 13 digits, e.g. 35202-1234567-1")
        return v

    @field_validator("mobile")
    @classmethod
    def v_mobile(cls, v):
        if not v:
            return None
        d = re.sub(r"\D", "", v)
        if d.startswith("92"):
            d = "0" + d[2:]
        if not re.fullmatch(r"03\d{9}", d):
            raise ValueError("Mobile number must be like 0300-1234567")
        return f"{d[:4]}-{d[4:]}"

    @field_validator("professional_body")
    @classmethod
    def v_body(cls, v):
        if v and v not in PROFESSIONAL_BODIES:
            raise ValueError("Choose a professional body from the list")
        return v or None

    @field_validator("specialisations")
    @classmethod
    def v_spec(cls, v):
        return [s for s in v if s in SPECIALISATIONS] if v else []

    @field_validator("languages")
    @classmethod
    def v_lang(cls, v):
        return [s for s in v if s in LANGUAGES] if v else []

    @field_validator("name_on_cnic", "city", "office_address", "firm_name", "highest_qualification",
                     "membership_number", "fbr_itp_number", "ntn", "bio")
    @classmethod
    def v_strip(cls, v):
        v = " ".join(v.split()) if isinstance(v, str) else v
        return v or None


class SubmitIn(BaseModel):
    accept_declaration: bool


class CredentialReviewIn(BaseModel):
    review_status: str
    review_note: str | None = Field(default=None, max_length=500)

    @field_validator("review_status")
    @classmethod
    def v(cls, v):
        if v not in (DOC_ACCEPTED, DOC_REJECTED, DOC_PENDING):
            raise ValueError("review_status must be ACCEPTED, REJECTED or PENDING")
        return v


class DecisionIn(BaseModel):
    decision: str
    note: str | None = Field(default=None, max_length=2000)
    checklist: dict[str, bool] = {}

    @field_validator("decision")
    @classmethod
    def v(cls, v):
        if v not in (VERIFIED, CHANGES_REQUIRED, REJECTED, REVOKED):
            raise ValueError("decision must be VERIFIED, CHANGES_REQUIRED, REJECTED or REVOKED")
        return v


# ------------------------------------------------------------------ helpers
def get_or_create(db: Session, profile: ConsultantProfile) -> ConsultantVerification:
    v = db.get(ConsultantVerification, profile.consultant_id)
    if v is None:
        v = ConsultantVerification(consultant_id=profile.consultant_id, status=DRAFT,
                                   specialisations=[], languages=[])
        # an account verified before this feature existed keeps its badge but has to complete the details
        if profile.verification_status == VerificationStatus.VERIFIED:
            v.status = CHANGES_REQUIRED
            v.admin_note = "Please complete your verification details and upload your certificates to keep your badge."
        db.add(v)
        db.flush()
    return v


def badge_active(profile: ConsultantProfile, v: ConsultantVerification | None) -> bool:
    if profile.verification_status != VerificationStatus.VERIFIED or v is None:
        return False
    return v.verified_until is None or v.verified_until >= date.today()


def requirements(v: ConsultantVerification) -> list[dict]:
    out = []
    for key, label, types in REQUIREMENTS:
        docs = [c for c in v.credentials if c.credential_type in types]
        usable = [c for c in docs if c.review_status != DOC_REJECTED]
        accepted = [c for c in docs if c.review_status == DOC_ACCEPTED]
        out.append({"key": key, "label": label, "types": list(types), "uploaded": bool(usable),
                    "accepted": bool(accepted)})
    return out


def detail_problems(v: ConsultantVerification) -> list[str]:
    """What is still missing before the consultant can submit."""
    p = []
    if not v.cnic:
        p.append("CNIC number")
    if not v.name_on_cnic:
        p.append("Name exactly as on CNIC")
    if not v.date_of_birth:
        p.append("Date of birth")
    if not v.mobile:
        p.append("Mobile number")
    if not v.city:
        p.append("City")
    if not v.highest_qualification:
        p.append("Highest qualification")
    if not v.professional_body:
        p.append("Professional body or licence type")
    elif v.professional_body == "FBR_ITP" and not v.fbr_itp_number:
        p.append("FBR income tax practitioner registration number")
    elif v.professional_body != "FBR_ITP" and not v.membership_number:
        p.append("Membership / licence number")
    if v.years_experience is None:
        p.append("Years of experience")
    if not v.specialisations:
        p.append("At least one area of work")
    for r in requirements(v):
        if not r["uploaded"]:
            p.append(f"Upload: {r['label']}")
    return p


def _name_key(s: str | None) -> str:
    return " ".join(sorted(re.sub(r"[^a-z ]", "", (s or "").lower()).split()))


def automatic_checks(db: Session, v: ConsultantVerification, user: User) -> list[dict]:
    """Checks the system can do by itself. result: pass / warn / fail."""
    checks = []

    def add(key, label, result, detail=""):
        checks.append({"key": key, "label": label, "result": result, "detail": detail})

    if v.cnic and CNIC_RE.match(v.cnic):
        add("cnic_format", "CNIC number format", "pass", "13 digits")
        others = db.scalar(select(func.count()).select_from(ConsultantVerification).where(
            ConsultantVerification.cnic == v.cnic, ConsultantVerification.consultant_id != v.consultant_id)) or 0
        add("cnic_unique", "CNIC not used by another consultant account", "fail" if others else "pass",
            f"Used by {others} other consultant account(s)" if others else "")
        tp = db.scalar(select(func.count()).select_from(TaxpayerProfile).where(
            TaxpayerProfile.taxpayer_identification_number == v.cnic)) or 0
        if tp:
            add("cnic_taxpayer", "CNIC also used by a taxpayer account", "warn",
                "Could be the consultant's own taxpayer account. Confirm it is the same person.")
    else:
        add("cnic_format", "CNIC number format", "fail", "Missing or not 13 digits")

    if v.name_on_cnic:
        same = _name_key(v.name_on_cnic) == _name_key(user.full_name)
        add("name_match", "Name on CNIC matches the account name", "pass" if same else "warn",
            "" if same else f"Account name is '{user.full_name}', CNIC name is '{v.name_on_cnic}'")

    if v.date_of_birth:
        age = (date.today() - v.date_of_birth).days // 365
        add("age", "Age is 18 or above", "pass" if 18 <= age <= 100 else "fail", f"{age} years")

    hashes = [c.file_hash for c in v.credentials]
    if hashes:
        reused = db.scalar(select(func.count()).select_from(ConsultantCredential).where(
            ConsultantCredential.file_hash.in_(hashes), ConsultantCredential.consultant_id != v.consultant_id)) or 0
        add("files_unique", "Documents not uploaded by any other consultant", "fail" if reused else "pass",
            f"{reused} identical file(s) found on another account" if reused else "")

    today = date.today()
    expired = [c for c in v.credentials if c.valid_until and c.valid_until < today and c.review_status != DOC_REJECTED]
    soon = [c for c in v.credentials if c.valid_until and today <= c.valid_until < today + timedelta(days=60)]
    if expired:
        add("expiry", "No expired licences or certificates", "fail",
            ", ".join(f"{c.title or c.credential_type} expired {c.valid_until:%d %b %Y}" for c in expired))
    elif soon:
        add("expiry", "No expired licences or certificates", "warn",
            ", ".join(f"{c.title or c.credential_type} expires {c.valid_until:%d %b %Y}" for c in soon))
    elif any(c.credential_type in LICENCE_TYPES for c in v.credentials):
        add("expiry", "No expired licences or certificates", "pass")

    lic = [c for c in v.credentials if c.credential_type in LICENCE_TYPES and c.reference_number]
    number = v.fbr_itp_number if v.professional_body == "FBR_ITP" else v.membership_number
    if lic and number:
        norm = lambda s: re.sub(r"[^A-Z0-9]", "", (s or "").upper())
        hit = any(norm(c.reference_number) == norm(number) for c in lic)
        add("licence_number", "Licence number on the form matches an uploaded licence", "pass" if hit else "warn",
            "" if hit else "The number typed on the form is not the reference number of any uploaded licence")

    req = requirements(v)
    missing = [r["label"] for r in req if not r["uploaded"]]
    add("documents", "All required documents uploaded", "fail" if missing else "pass", "; ".join(missing))
    return checks


def credential_out(c: ConsultantCredential) -> dict:
    return {
        "credential_id": c.credential_id, "credential_type": c.credential_type,
        "type_label": CREDENTIAL_TYPES.get(c.credential_type, (c.credential_type,))[0],
        "title": c.title, "issued_by": c.issued_by, "reference_number": c.reference_number,
        "issue_date": c.issue_date, "valid_until": c.valid_until, "document_name": c.document_name,
        "mime_type": c.mime_type, "file_size": c.file_size, "file_hash": c.file_hash,
        "review_status": c.review_status, "review_note": c.review_note, "reviewed_at": c.reviewed_at,
        "uploaded_at": c.uploaded_at,
        "expired": bool(c.valid_until and c.valid_until < date.today()),
    }


DETAIL_FIELDS = ["cnic", "name_on_cnic", "date_of_birth", "mobile", "city", "office_address", "firm_name",
                 "highest_qualification", "professional_body", "membership_number", "fbr_itp_number", "ntn",
                 "years_experience", "specialisations", "languages", "bio"]


def verification_out(v: ConsultantVerification) -> dict:
    d = {k: getattr(v, k) for k in DETAIL_FIELDS}
    d.update({
        "status": v.status, "submitted_at": v.submitted_at, "submission_count": v.submission_count,
        "reviewed_at": v.reviewed_at, "admin_note": v.admin_note, "verified_until": v.verified_until,
        "declaration_accepted_at": v.declaration_accepted_at, "updated_at": v.updated_at,
        "verification_code": verification_code(v.consultant_id),
        "credentials": [credential_out(c) for c in v.credentials],
    })
    return d


def public_profile(profile: ConsultantProfile, v: ConsultantVerification, preview: bool = False) -> dict:
    """What taxpayers see. Never the CNIC, date of birth, files or admin notes."""
    u = profile.user
    creds = [{"type_label": CREDENTIAL_TYPES[c.credential_type][0], "title": c.title, "issued_by": c.issued_by,
              "reference_number": c.reference_number, "valid_until": c.valid_until}
             for c in v.credentials
             if c.review_status == DOC_ACCEPTED and CREDENTIAL_TYPES.get(c.credential_type, ("", False))[1]]
    body = v.professional_body
    return {
        "consultant_id": profile.consultant_id,
        "verification_code": verification_code(profile.consultant_id),
        "full_name": u.full_name, "firm_name": v.firm_name, "city": v.city, "office_address": v.office_address,
        "highest_qualification": v.highest_qualification,
        "professional_body": body, "professional_body_label": PROFESSIONAL_BODIES.get(body or "", None),
        "professional_body_website": BODY_WEBSITES.get(body or ""),
        "membership_number": v.membership_number, "fbr_itp_number": v.fbr_itp_number,
        "years_experience": v.years_experience, "specialisations": v.specialisations or [],
        "languages": v.languages or [], "bio": v.bio,
        "verified": badge_active(profile, v) and not preview,
        "verified_on": profile.verification_date, "verified_until": v.verified_until,
        "member_since": u.created_at,
        "verified_credentials": creds,
        "checks_done": [
            "Identity checked against CNIC (front, back and a selfie holding it)",
            "Qualification certificate checked",
            "Licence / membership number checked with the issuing body",
            "Documents checked for reuse on other accounts",
        ],
        "preview": preview,
    }


def notify(user: User, subject: str, body: str):
    if not email_configured():
        return
    try:
        send_email(user.email, subject, body)
    except Exception:  # email is a courtesy; the status is always visible in the app
        pass


def apply_decision(db: Session, admin: User, profile: ConsultantProfile, v: ConsultantVerification,
                   data: DecisionIn) -> None:
    d = data.decision
    note = (data.note or "").strip() or None
    if d in (CHANGES_REQUIRED, REJECTED, REVOKED) and not note:
        raise HTTPException(400, "Write a short note telling the consultant why.")
    if d in (VERIFIED, CHANGES_REQUIRED, REJECTED) and v.status != SUBMITTED:
        raise HTTPException(400, "Only a submitted application can be decided. Ask the consultant to submit it first.")
    if d == REVOKED and profile.verification_status != VerificationStatus.VERIFIED:
        raise HTTPException(400, "Only a verified consultant's badge can be withdrawn.")

    if d == VERIFIED:
        problems = []
        pending = [c for c in v.credentials if c.review_status == DOC_PENDING]
        if pending:
            problems.append(f"{len(pending)} document(s) not yet accepted or rejected")
        for r in requirements(v):
            if not r["accepted"]:
                problems.append(f"no accepted document for: {r['label']}")
        for key, label, required in ADMIN_CHECKLIST:
            if required and not data.checklist.get(key):
                problems.append(f"checklist not ticked: {label}")
        fails = [c["label"] for c in automatic_checks(db, v, profile.user) if c["result"] == "fail"]
        if fails:
            problems.append("automatic check failed: " + "; ".join(fails))
        if problems:
            raise HTTPException(400, "Cannot verify yet: " + ". ".join(problems) + ".")
        limit = date.today() + timedelta(days=365)
        expiries = [c.valid_until for c in v.credentials
                    if c.credential_type in LICENCE_TYPES and c.review_status == DOC_ACCEPTED and c.valid_until]
        v.verified_until = min([limit, *expiries])
        profile.verification_status = VerificationStatus.VERIFIED
        profile.verification_date = utcnow()
        profile.verified_by = admin.user_id
    elif d == REJECTED or d == REVOKED:
        profile.verification_status = VerificationStatus.REJECTED
        profile.verification_date = utcnow()
        profile.verified_by = admin.user_id
        if d == REVOKED:
            v.verified_until = None
    elif d == CHANGES_REQUIRED and profile.verification_status != VerificationStatus.VERIFIED:
        profile.verification_status = VerificationStatus.PENDING  # a renewal keeps the badge until it expires

    v.status = d
    v.admin_note = note
    v.admin_checklist = {k: bool(data.checklist.get(k)) for k, _, _ in ADMIN_CHECKLIST}
    v.reviewed_at = utcnow()
    v.reviewed_by = admin.user_id
    log_event(db, admin.user_id, "CONSULTANT_VERIFICATION_" + d, "ConsultantProfile", profile.consultant_id,
              f"{profile.user.full_name}: {d}" + (f" ({note[:150]})" if note else ""))

    until = f"{v.verified_until:%d %b %Y}" if v.verified_until else ""
    text = {
        VERIFIED: f"Your FilerFlow consultant account is now verified (ID {verification_code(profile.consultant_id)}). "
                  f"Your verified profile is visible to taxpayers until {until}.",
        CHANGES_REQUIRED: f"Your FilerFlow verification needs some changes:\n\n{note}\n\nPlease log in, update it and submit again.",
        REJECTED: f"Your FilerFlow consultant verification was not approved:\n\n{note}",
        REVOKED: f"Your FilerFlow verified badge has been withdrawn:\n\n{note}",
    }[d]
    notify(profile.user, "FilerFlow consultant verification", f"Assalam o Alaikum {profile.user.full_name},\n\n{text}\n\nFilerFlow")


def find_by_code(db: Session, code: str) -> ConsultantVerification | None:
    m = re.fullmatch(r"(?:FF-?)?([0-9A-Fa-f]{8})", code.strip())
    if not m:
        return None
    return db.scalar(select(ConsultantVerification).where(
        cast(ConsultantVerification.consultant_id, String).like(m.group(1).lower() + "%")))

"""Consultant verification (KYC) tables.

Kept in their own module so the tables are created automatically by Base.metadata.create_all
on an existing database (no migration needed). ConsultantProfile.verification_status (PENDING /
VERIFIED / REJECTED) stays the single switch that other modules check; the detailed workflow
state lives here:

  DRAFT -> SUBMITTED -> VERIFIED
                     -> CHANGES_REQUIRED -> SUBMITTED ...
                     -> REJECTED
  VERIFIED -> REVOKED (admin withdraws the badge)
"""
import uuid
from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, SmallInteger, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base
from .models import utcnow

# Workflow states (stored as text so new states never need a database enum change)
DRAFT = "DRAFT"
SUBMITTED = "SUBMITTED"
CHANGES_REQUIRED = "CHANGES_REQUIRED"
VERIFIED = "VERIFIED"
REJECTED = "REJECTED"
REVOKED = "REVOKED"
STATES = (DRAFT, SUBMITTED, CHANGES_REQUIRED, VERIFIED, REJECTED, REVOKED)

# Per-document review state
DOC_PENDING = "PENDING"
DOC_ACCEPTED = "ACCEPTED"
DOC_REJECTED = "REJECTED"


class ConsultantVerification(Base):
    """The consultant's identity and professional details, and the admin's decision."""
    __tablename__ = "consultant_verifications"

    consultant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("consultant_profiles.consultant_id", ondelete="CASCADE"), primary_key=True)
    status: Mapped[str] = mapped_column(String(20), default=DRAFT, index=True)

    # identity
    cnic: Mapped[str | None] = mapped_column(String(15), index=True)
    name_on_cnic: Mapped[str | None] = mapped_column(String(150))
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    mobile: Mapped[str | None] = mapped_column(String(20))
    city: Mapped[str | None] = mapped_column(String(80))
    office_address: Mapped[str | None] = mapped_column(Text)

    # professional
    firm_name: Mapped[str | None] = mapped_column(String(150))
    highest_qualification: Mapped[str | None] = mapped_column(String(150))
    professional_body: Mapped[str | None] = mapped_column(String(40))
    membership_number: Mapped[str | None] = mapped_column(String(40))
    fbr_itp_number: Mapped[str | None] = mapped_column(String(40))  # FBR Income Tax Practitioner registration
    ntn: Mapped[str | None] = mapped_column(String(20))
    years_experience: Mapped[int | None] = mapped_column(SmallInteger)
    specialisations: Mapped[list | None] = mapped_column(JSONB)
    languages: Mapped[list | None] = mapped_column(JSONB)
    bio: Mapped[str | None] = mapped_column(Text)
    declaration_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # review
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submission_count: Mapped[int] = mapped_column(SmallInteger, default=0)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.user_id", ondelete="SET NULL"))
    admin_note: Mapped[str | None] = mapped_column(Text)          # shown to the consultant
    admin_checklist: Mapped[dict | None] = mapped_column(JSONB)   # what the admin confirmed by hand
    verified_until: Mapped[date | None] = mapped_column(Date)     # badge expires; consultant renews
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    credentials: Mapped[list["ConsultantCredential"]] = relationship(
        back_populates="verification", cascade="all, delete-orphan", order_by="ConsultantCredential.uploaded_at")


class ConsultantCredential(Base):
    """One uploaded proof (CNIC, degree, membership certificate, FBR licence...). Encrypted like taxpayer documents."""
    __tablename__ = "consultant_credentials"

    credential_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    consultant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("consultant_verifications.consultant_id", ondelete="CASCADE"), index=True)
    credential_type: Mapped[str] = mapped_column(String(40))
    title: Mapped[str | None] = mapped_column(String(200))          # e.g. "ICAP membership certificate"
    issued_by: Mapped[str | None] = mapped_column(String(150))
    reference_number: Mapped[str | None] = mapped_column(String(60))
    issue_date: Mapped[date | None] = mapped_column(Date)
    valid_until: Mapped[date | None] = mapped_column(Date)
    document_name: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(100))
    file_size: Mapped[int] = mapped_column(BigInteger)
    file_hash: Mapped[str] = mapped_column(String(64), index=True)  # SHA-256 of the original bytes
    storage_path: Mapped[str] = mapped_column(Text)
    review_status: Mapped[str] = mapped_column(String(12), default=DOC_PENDING)
    review_note: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True)  # listed (title only, never the file) on the public profile

    verification: Mapped[ConsultantVerification] = relationship(back_populates="credentials")

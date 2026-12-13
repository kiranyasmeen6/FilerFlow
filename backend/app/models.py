"""Database models.

These follow the FilerFlow v2.1 ERD. Only the entities needed for the 30% milestone
are implemented here (9 of 26): User, TaxpayerProfile, ConsultantProfile,
TaxYearWorkspace, FinancialDocument, ExtractedFinancialRecord, DocumentLedgerEntry,
IntegrityCheck and AuditEvent. The rest (tax rules, returns, wealth, consultant
cases, payments) are added in later milestones.
"""
import enum
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    BigInteger, Date, DateTime, Enum, ForeignKey, Numeric, SmallInteger, String, Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def pg_enum(enum_cls, name):
    return Enum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e])


# ---------------------------------------------------------------- enumerated types
class UserRole(str, enum.Enum):
    TAXPAYER = "TAXPAYER"
    CONSULTANT = "CONSULTANT"
    ADMIN = "ADMIN"


class AccountStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"


class VerificationStatus(str, enum.Enum):  # consultant verification by Admin
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


class WorkspaceStatus(str, enum.Enum):
    OPEN = "OPEN"
    ARCHIVED = "ARCHIVED"


class ProcessingStatus(str, enum.Enum):
    UPLOADED = "UPLOADED"
    PROCESSING = "PROCESSING"
    AWAITING_REVIEW = "AWAITING_REVIEW"
    REVIEWED = "REVIEWED"
    FAILED = "FAILED"


class RecordVerification(str, enum.Enum):
    UNVERIFIED = "UNVERIFIED"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


class LedgerStatus(str, enum.Enum):
    PENDING = "PENDING"      # blockchain recording is added in a later milestone
    RECORDED = "RECORDED"
    FAILED = "FAILED"


class IntegrityStatus(str, enum.Enum):
    MATCH = "MATCH"
    MISMATCH = "MISMATCH"
    ERROR = "ERROR"


# ---------------------------------------------------------------- 1. users and profiles
class User(Base):
    __tablename__ = "users"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    auth_provider_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), unique=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(150))
    password_hash: Mapped[str] = mapped_column(String(100))  # bcrypt (local auth provider)
    role: Mapped[UserRole] = mapped_column(pg_enum(UserRole, "user_role"))
    account_status: Mapped[AccountStatus] = mapped_column(
        pg_enum(AccountStatus, "account_status"), default=AccountStatus.ACTIVE)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    taxpayer_profile: Mapped["TaxpayerProfile | None"] = relationship(back_populates="user", uselist=False)
    consultant_profile: Mapped["ConsultantProfile | None"] = relationship(
        back_populates="user", uselist=False, foreign_keys="ConsultantProfile.user_id")


class TaxpayerProfile(Base):
    __tablename__ = "taxpayer_profiles"

    taxpayer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), unique=True)
    taxpayer_category: Mapped[str | None] = mapped_column(String(50))
    taxpayer_identification_number: Mapped[str | None] = mapped_column(Text)  # CNIC / NTN
    contact_information: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user: Mapped[User] = relationship(back_populates="taxpayer_profile")
    workspaces: Mapped[list["TaxYearWorkspace"]] = relationship(back_populates="taxpayer")


class ConsultantProfile(Base):
    __tablename__ = "consultant_profiles"

    consultant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), unique=True)
    professional_information: Mapped[str | None] = mapped_column(Text)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        pg_enum(VerificationStatus, "verification_status"), default=VerificationStatus.PENDING)
    verification_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.user_id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user: Mapped[User] = relationship(back_populates="consultant_profile", foreign_keys=[user_id])


# ---------------------------------------------------------------- 2. tax years and documents
class TaxYearWorkspace(Base):
    __tablename__ = "tax_year_workspaces"
    __table_args__ = (UniqueConstraint("taxpayer_id", "tax_year", name="uq_workspace_taxpayer_year"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    taxpayer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("taxpayer_profiles.taxpayer_id", ondelete="CASCADE"))
    tax_year: Mapped[int] = mapped_column(SmallInteger)
    workspace_status: Mapped[WorkspaceStatus] = mapped_column(
        pg_enum(WorkspaceStatus, "workspace_status"), default=WorkspaceStatus.OPEN)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    taxpayer: Mapped[TaxpayerProfile] = relationship(back_populates="workspaces")
    documents: Mapped[list["FinancialDocument"]] = relationship(
        back_populates="workspace", cascade="all, delete-orphan")


class FinancialDocument(Base):
    __tablename__ = "financial_documents"

    document_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tax_year_workspaces.workspace_id", ondelete="CASCADE"))
    uploaded_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id"))
    document_name: Mapped[str] = mapped_column(String(255))
    document_type: Mapped[str] = mapped_column(String(50))
    storage_path: Mapped[str] = mapped_column(Text)
    mime_type: Mapped[str] = mapped_column(String(100))
    file_size: Mapped[int] = mapped_column(BigInteger)
    original_file_hash: Mapped[str] = mapped_column(String(64))  # SHA-256 hex of the original bytes
    processing_status: Mapped[ProcessingStatus] = mapped_column(
        pg_enum(ProcessingStatus, "processing_status"), default=ProcessingStatus.UPLOADED)
    # Implementation addition to the ERD: document-level extraction result
    # (detected type, key fields, OCR text excerpt, error message) shown on the review page.
    extraction_summary: Mapped[dict | None] = mapped_column(JSONB)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    workspace: Mapped[TaxYearWorkspace] = relationship(back_populates="documents")
    records: Mapped[list["ExtractedFinancialRecord"]] = relationship(
        back_populates="document", cascade="all, delete-orphan",
        order_by="ExtractedFinancialRecord.created_at")
    ledger_entries: Mapped[list["DocumentLedgerEntry"]] = relationship(
        back_populates="document", cascade="all, delete-orphan")
    integrity_checks: Mapped[list["IntegrityCheck"]] = relationship(
        back_populates="document", cascade="all, delete-orphan", order_by="IntegrityCheck.checked_at.desc()")


class ExtractedFinancialRecord(Base):
    __tablename__ = "extracted_financial_records"

    record_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("financial_documents.document_id", ondelete="CASCADE"))
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tax_year_workspaces.workspace_id", ondelete="CASCADE"))
    record_date: Mapped[date | None] = mapped_column(Date)
    description: Mapped[str | None] = mapped_column(Text)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency: Mapped[str] = mapped_column(String(3), default="PKR")
    extracted_data: Mapped[dict | None] = mapped_column(JSONB)
    extraction_confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    verification_status: Mapped[RecordVerification] = mapped_column(
        pg_enum(RecordVerification, "record_verification"), default=RecordVerification.UNVERIFIED)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    document: Mapped[FinancialDocument] = relationship(back_populates="records")


# ---------------------------------------------------------------- 7. integrity and audit
class DocumentLedgerEntry(Base):
    __tablename__ = "document_ledger_entries"

    ledger_entry_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("financial_documents.document_id", ondelete="CASCADE"))
    document_hash: Mapped[str] = mapped_column(String(64))
    hash_algorithm: Mapped[str] = mapped_column(String(20), default="SHA-256")
    blockchain_network: Mapped[str] = mapped_column(String(50), default="not-configured")
    smart_contract_reference: Mapped[str | None] = mapped_column(String(100))
    transaction_hash: Mapped[str | None] = mapped_column(String(100))
    block_reference: Mapped[str | None] = mapped_column(String(100))
    recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ledger_status: Mapped[LedgerStatus] = mapped_column(
        pg_enum(LedgerStatus, "ledger_status"), default=LedgerStatus.PENDING)

    document: Mapped[FinancialDocument] = relationship(back_populates="ledger_entries")


class IntegrityCheck(Base):
    __tablename__ = "integrity_checks"

    integrity_check_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("financial_documents.document_id", ondelete="CASCADE"))
    ledger_entry_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("document_ledger_entries.ledger_entry_id", ondelete="SET NULL"))
    calculated_hash: Mapped[str | None] = mapped_column(String(64))
    verification_status: Mapped[IntegrityStatus] = mapped_column(pg_enum(IntegrityStatus, "integrity_status"))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    failure_reason: Mapped[str | None] = mapped_column(Text)

    document: Mapped[FinancialDocument] = relationship(back_populates="integrity_checks")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    audit_event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.user_id", ondelete="SET NULL"))
    event_type: Mapped[str] = mapped_column(String(80))
    entity_type: Mapped[str] = mapped_column(String(60))
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    event_description: Mapped[str] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PasswordResetToken(Base):
    """One-time "forgot password" token. Only its SHA-256 hash is stored; it expires after a few minutes."""
    __tablename__ = "password_reset_tokens"

    token_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------------------------------------------------------------- 4. tax rules and prepared returns (M4/M5)
class RuleSetStatus(str, enum.Enum):
    # DRAFT (Admin is typing) -> SUBMITTED (waiting for a second person to check) -> APPROVED (used by the engine)
    # -> RETIRED (a newer approved version replaced it). A checker can send a SUBMITTED set back to DRAFT.
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    RETIRED = "RETIRED"


class ReturnStatus(str, enum.Enum):
    # SRDS lifecycle: DRAFT -> PROCESSING -> VALIDATED -> READY_FOR_APPROVAL -> APPROVED.
    # This milestone uses DRAFT (open issues) and VALIDATED (all checks passed, unreconciled amount is zero).
    DRAFT = "DRAFT"
    PROCESSING = "PROCESSING"
    VALIDATED = "VALIDATED"
    READY_FOR_APPROVAL = "READY_FOR_APPROVAL"
    APPROVED = "APPROVED"


class TaxRuleSet(Base):
    """Versioned tax rules for one tax year and taxpayer category. Rules are data, never code."""
    __tablename__ = "tax_rule_sets"
    __table_args__ = (UniqueConstraint("tax_year", "taxpayer_category", "version", name="uq_rule_set_version"),)

    rule_set_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tax_year: Mapped[int] = mapped_column(SmallInteger, index=True)
    taxpayer_category: Mapped[str] = mapped_column(String(30))  # SALARIED for this milestone
    version: Mapped[int] = mapped_column(SmallInteger, default=1)
    status: Mapped[RuleSetStatus] = mapped_column(pg_enum(RuleSetStatus, "rule_set_status"), default=RuleSetStatus.DRAFT)
    effective_from: Mapped[date] = mapped_column(Date)
    effective_to: Mapped[date] = mapped_column(Date)
    rules: Mapped[dict] = mapped_column(JSONB)
    source_reference: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # who entered, sent and checked the rules (empty for the rules seeded at start-up)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.user_id"))
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.user_id"))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.user_id"))
    change_note: Mapped[str | None] = mapped_column(Text)    # what changed and why (written by the Admin)
    checker_note: Mapped[str | None] = mapped_column(Text)   # checker's note on approval or when sending back
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReturnDraft(Base):
    """The values the taxpayer is still editing for a tax year (one per workspace)."""
    __tablename__ = "return_drafts"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tax_year_workspaces.workspace_id", ondelete="CASCADE"), primary_key=True)
    inputs: Mapped[dict] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PreparedTaxReturn(Base):
    """One calculated version of the return. Never overwritten: every calculation adds a new version."""
    __tablename__ = "prepared_tax_returns"
    __table_args__ = (UniqueConstraint("workspace_id", "version_number", name="uq_return_version"),)

    return_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tax_year_workspaces.workspace_id", ondelete="CASCADE"))
    version_number: Mapped[int] = mapped_column(SmallInteger)
    return_status: Mapped[ReturnStatus] = mapped_column(pg_enum(ReturnStatus, "return_status"), default=ReturnStatus.DRAFT)
    form_type: Mapped[str] = mapped_column(String(20), default="114(1)")
    rule_set_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tax_rule_sets.rule_set_id"))
    inputs: Mapped[dict] = mapped_column(JSONB)        # exact values used
    computation: Mapped[dict] = mapped_column(JSONB)   # breakdown, reconciliation, issues, IRIS field mapping
    taxable_income: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    tax_chargeable: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    tax_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    balance_payable: Mapped[Decimal] = mapped_column(Numeric(18, 2))  # negative = refundable
    unreconciled_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    rule_set: Mapped[TaxRuleSet] = relationship()


# ---------------------------------------------------------------- withholding tax data by CNIC (IRIS-style, DEMO)
class FbrWithholdingDemo(Base):
    """A small simulated copy of what FBR receives from withholding agents (employers, banks, mobile companies)
    against a CNIC. FilerFlow has no access to real FBR data; this table stands in for it in demos."""
    __tablename__ = "fbr_withholding_demo"

    row_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cnic: Mapped[str] = mapped_column(String(15), index=True)
    tax_year: Mapped[int] = mapped_column(SmallInteger)
    section: Mapped[str] = mapped_column(String(20))
    withholding_agent: Mapped[str] = mapped_column(String(150))
    agent_ntn: Mapped[str | None] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(String(200))
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    tax_deducted: Mapped[Decimal] = mapped_column(Numeric(18, 2))


class FetchedWithholding(Base):
    """Withholding tax rows fetched for a taxpayer's tax year (copied, so later changes in the source never alter them)."""
    __tablename__ = "fetched_withholdings"

    fetched_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tax_year_workspaces.workspace_id", ondelete="CASCADE"), index=True)
    section: Mapped[str] = mapped_column(String(20))
    withholding_agent: Mapped[str] = mapped_column(String(150))
    agent_ntn: Mapped[str | None] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(String(200))
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    tax_deducted: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    source: Mapped[str] = mapped_column(String(40), default="FBR withholding data (demo)")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

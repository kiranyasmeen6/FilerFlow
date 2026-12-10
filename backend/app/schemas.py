"""Request and response bodies (Pydantic)."""
import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .models import (
    AccountStatus, IntegrityStatus, LedgerStatus, ProcessingStatus, RecordVerification,
    UserRole, VerificationStatus, WorkspaceStatus,
)

CNIC_RE = re.compile(r"^\d{5}-\d{7}-\d$")
NTN_RE = re.compile(r"^\d{7}(-\d)?$")


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------ auth
class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    role: Literal["TAXPAYER", "CONSULTANT"] = "TAXPAYER"
    cnic: str | None = None  # optional at sign-up; can be added later on the profile page

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
            raise ValueError("Password must contain at least one letter and one number")
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password is too long")
        return v

    @field_validator("cnic")
    @classmethod
    def valid_cnic(cls, v: str | None) -> str | None:
        if v in (None, ""):
            return None
        v = normalize_cnic(v)
        if not CNIC_RE.match(v):
            raise ValueError("CNIC must be 13 digits, e.g. 35202-1234567-1")
        return v


def normalize_cnic(v: str) -> str:
    digits = re.sub(r"\D", "", v)
    if len(digits) == 13:
        return f"{digits[:5]}-{digits[5:12]}-{digits[12]}"
    return v.strip()


class LoginIn(BaseModel):
    login: str = Field(min_length=3, description="Email or username")
    password: str


class UserOut(ORM):
    user_id: uuid.UUID
    email: str
    username: str
    full_name: str
    role: UserRole
    account_status: AccountStatus
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ForgotPasswordOut(BaseModel):
    message: str
    email_sent: bool = False
    demo_reset_link: str | None = None  # only in demo mode (no email server configured)


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=8, max_length=72)


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=72)


# ------------------------------------------------------------------ profiles
TAXPAYER_CATEGORIES = ["Salaried individual", "Business individual", "Salaried and business", "Other individual"]


class TaxpayerProfileIn(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    taxpayer_category: str | None = None
    taxpayer_identification_number: str | None = None  # CNIC (13 digits) or NTN (7 digits)
    contact_information: str | None = Field(default=None, max_length=100)
    address: str | None = Field(default=None, max_length=500)

    @field_validator("taxpayer_category")
    @classmethod
    def valid_category(cls, v):
        if v and v not in TAXPAYER_CATEGORIES:
            raise ValueError(f"Category must be one of: {', '.join(TAXPAYER_CATEGORIES)}")
        return v or None

    @field_validator("taxpayer_identification_number")
    @classmethod
    def valid_tin(cls, v):
        if not v:
            return None
        v = normalize_cnic(v)
        if not (CNIC_RE.match(v) or NTN_RE.match(v)):
            raise ValueError("Enter a 13-digit CNIC (35202-1234567-1) or a 7-digit NTN (1234567-8)")
        return v


class TaxpayerProfileOut(ORM):
    taxpayer_id: uuid.UUID
    taxpayer_category: str | None
    taxpayer_identification_number: str | None
    contact_information: str | None
    address: str | None
    updated_at: datetime


class ConsultantProfileIn(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    professional_information: str | None = Field(default=None, max_length=2000)


class ConsultantProfileOut(ORM):
    consultant_id: uuid.UUID
    professional_information: str | None
    verification_status: VerificationStatus
    verification_date: datetime | None


class MeOut(BaseModel):
    user: UserOut
    taxpayer_profile: TaxpayerProfileOut | None = None
    consultant_profile: ConsultantProfileOut | None = None
    taxpayer_categories: list[str] = TAXPAYER_CATEGORIES


# ------------------------------------------------------------------ workspaces
class WorkspaceIn(BaseModel):
    tax_year: int


class WorkspaceOut(ORM):
    workspace_id: uuid.UUID
    tax_year: int
    workspace_status: WorkspaceStatus
    created_at: datetime
    label: str = ""
    period_start: date | None = None
    period_end: date | None = None
    document_count: int = 0
    awaiting_review_count: int = 0
    reviewed_count: int = 0
    latest_return: dict | None = None  # {return_id, version_number, return_status, balance_payable, unreconciled_amount}


class TaxYearOption(BaseModel):
    tax_year: int
    label: str
    is_current: bool
    has_workspace: bool


# ------------------------------------------------------------------ documents
class LedgerOut(ORM):
    ledger_entry_id: uuid.UUID
    document_hash: str
    hash_algorithm: str
    blockchain_network: str
    transaction_hash: str | None
    recorded_at: datetime | None
    ledger_status: LedgerStatus


class IntegrityOut(ORM):
    integrity_check_id: uuid.UUID
    calculated_hash: str | None
    verification_status: IntegrityStatus
    checked_at: datetime
    failure_reason: str | None


class RecordOut(ORM):
    record_id: uuid.UUID
    document_id: uuid.UUID
    record_date: date | None
    description: str | None
    amount: Decimal
    currency: str
    extracted_data: dict | None
    extraction_confidence: Decimal | None
    verification_status: RecordVerification
    updated_at: datetime


class DocumentOut(ORM):
    document_id: uuid.UUID
    workspace_id: uuid.UUID
    document_name: str
    document_type: str
    mime_type: str
    file_size: int
    original_file_hash: str
    processing_status: ProcessingStatus
    uploaded_at: datetime
    updated_at: datetime
    record_count: int = 0


class DocumentDetailOut(DocumentOut):
    extraction_summary: dict | None
    records: list[RecordOut]
    ledger_entries: list[LedgerOut]
    integrity_checks: list[IntegrityOut]


class RecordUpdateIn(BaseModel):
    record_date: date | None = None
    description: str | None = Field(default=None, max_length=500)
    amount: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=2)
    verification_status: RecordVerification | None = None


class RecordCreateIn(BaseModel):
    record_date: date | None = None
    description: str = Field(min_length=1, max_length=500)
    amount: Decimal = Field(ge=0, max_digits=18, decimal_places=2)


# ------------------------------------------------------------------ admin
class AdminUserOut(UserOut):
    consultant_verification: VerificationStatus | None = None
    professional_information: str | None = None


class AdminStatusIn(BaseModel):
    account_status: AccountStatus


class AdminVerifyIn(BaseModel):
    verification_status: Literal["VERIFIED", "REJECTED"]

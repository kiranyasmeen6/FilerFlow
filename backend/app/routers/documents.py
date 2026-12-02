import uuid
from pathlib import PurePath

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import log_event
from ..config import get_settings
from ..crypto import DecryptionError, decrypt_bytes, encrypt_bytes, sha256_hex
from ..database import get_db
from ..filetypes import ACCEPT_HINT, ALLOWED, detect_kind
from ..models import (
    DocumentLedgerEntry, ExtractedFinancialRecord, FinancialDocument, IntegrityCheck, IntegrityStatus,
    ProcessingStatus, RecordVerification, User, UserRole, WorkspaceStatus,
)
from ..ocr.pipeline import DOCUMENT_TYPES, process_document
from ..schemas import DocumentDetailOut, DocumentOut, IntegrityOut, RecordCreateIn, RecordOut, RecordUpdateIn
from ..security import require_roles
from ..storage import StorageError, get_storage
from .workspaces import get_owned_workspace

router = APIRouter(prefix="/api", tags=["Documents"])
taxpayer_only = require_roles(UserRole.TAXPAYER)
settings = get_settings()


def doc_out(d: FinancialDocument) -> DocumentOut:
    out = DocumentOut.model_validate(d)
    out.record_count = sum(r.verification_status != RecordVerification.REJECTED for r in d.records)
    return out


def get_owned_document(db: Session, user: User, document_id: uuid.UUID) -> FinancialDocument:
    doc = db.get(FinancialDocument, document_id)
    if doc is None:
        raise HTTPException(404, "Document not found.")
    get_owned_workspace(db, user, doc.workspace_id)  # raises 404 if not the owner
    return doc


def get_owned_record(db: Session, user: User, record_id: uuid.UUID) -> ExtractedFinancialRecord:
    rec = db.get(ExtractedFinancialRecord, record_id)
    if rec is None:
        raise HTTPException(404, "Record not found.")
    get_owned_document(db, user, rec.document_id)
    return rec


def load_original(doc: FinancialDocument) -> bytes:
    blob = get_storage().download(doc.storage_path)
    return decrypt_bytes(blob, doc.document_id.bytes)


@router.get("/document-types")
def document_types():
    return {"types": DOCUMENT_TYPES, "accept": ACCEPT_HINT, "max_upload_mb": settings.max_upload_mb}


@router.get("/workspaces/{workspace_id}/documents", response_model=list[DocumentOut])
def list_documents(workspace_id: uuid.UUID, user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    ws = get_owned_workspace(db, user, workspace_id)
    docs = db.scalars(select(FinancialDocument).where(FinancialDocument.workspace_id == ws.workspace_id)
                      .order_by(FinancialDocument.uploaded_at.desc())).all()
    return [doc_out(d) for d in docs]


@router.post("/workspaces/{workspace_id}/documents", response_model=DocumentOut, status_code=201)
async def upload_document(
    workspace_id: uuid.UUID,
    background: BackgroundTasks,
    file: UploadFile = File(...),
    document_type: str = Form("AUTO"),
    user: User = Depends(taxpayer_only),
    db: Session = Depends(get_db),
):
    ws = get_owned_workspace(db, user, workspace_id)
    if ws.workspace_status != WorkspaceStatus.OPEN:
        raise HTTPException(400, "This workspace is archived.")
    if document_type not in DOCUMENT_TYPES:
        raise HTTPException(400, "Unknown document type.")

    # 1. Validate size and real file type (UC-13)
    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) == 0:
        raise HTTPException(400, "The file is empty.")
    if len(data) > max_bytes:
        raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB.")
    name = PurePath(file.filename or "document").name[:255]
    kind = detect_kind(data, name)
    if kind is None:
        raise HTTPException(415, f"This file type is not supported. Please upload {ACCEPT_HINT}.")

    # 2. SHA-256 fingerprint of the ORIGINAL bytes (UC-65)
    file_hash = sha256_hex(data)
    duplicate = db.scalar(select(FinancialDocument).where(
        FinancialDocument.workspace_id == ws.workspace_id, FinancialDocument.original_file_hash == file_hash))
    if duplicate:
        raise HTTPException(409, f"This exact file is already uploaded as '{duplicate.document_name}'.")

    # 3. Encrypt with AES-256-GCM and store (UC-63, UC-64)
    doc_id = uuid.uuid4()
    storage_path = f"{ws.taxpayer_id}/{ws.tax_year}/{doc_id}.enc"
    try:
        get_storage().upload(storage_path, encrypt_bytes(data, doc_id.bytes))
    except StorageError as e:
        raise HTTPException(502, f"Could not store the file securely: {e}")

    doc = FinancialDocument(
        document_id=doc_id, workspace_id=ws.workspace_id, uploaded_by=user.user_id, document_name=name,
        document_type=document_type, storage_path=storage_path, mime_type=ALLOWED[kind], file_size=len(data),
        original_file_hash=file_hash, processing_status=ProcessingStatus.UPLOADED,
    )
    db.add(doc)
    # 4. Ledger entry: fingerprint is queued; blockchain recording is added in a later milestone (UC-66)
    db.add(DocumentLedgerEntry(document_id=doc_id, document_hash=file_hash))
    log_event(db, user.user_id, "DOCUMENT_UPLOADED", "FinancialDocument", doc_id,
              f"Uploaded {name} ({len(data)} bytes, SHA-256 {file_hash[:12]}...)")
    db.commit()
    db.refresh(doc)

    # 5. Start extraction in the background so the upload does not block the UI (UC-14)
    background.add_task(process_document, doc_id, data)
    return doc_out(doc)


@router.get("/documents/{document_id}", response_model=DocumentDetailOut)
def document_detail(document_id: uuid.UUID, user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    doc = get_owned_document(db, user, document_id)
    out = DocumentDetailOut.model_validate(doc)
    out.record_count = len(doc.records)
    return out


@router.get("/documents/{document_id}/file")
def document_file(document_id: uuid.UUID, user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    doc = get_owned_document(db, user, document_id)
    try:
        data = load_original(doc)
    except (StorageError, DecryptionError) as e:
        raise HTTPException(502, f"Could not open the stored file: {e}")
    log_event(db, user.user_id, "DOCUMENT_VIEWED", "FinancialDocument", doc.document_id, "Viewed original file")
    db.commit()
    safe_name = doc.document_name.encode("ascii", "ignore").decode().replace('"', "")
    return Response(content=data, media_type=doc.mime_type, headers={
        "Content-Disposition": f'inline; filename="{safe_name}"', "Cache-Control": "no-store"})


@router.post("/documents/{document_id}/reprocess", response_model=DocumentOut)
def reprocess(document_id: uuid.UUID, background: BackgroundTasks, document_type: str | None = None,
              user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    doc = get_owned_document(db, user, document_id)
    if doc.processing_status == ProcessingStatus.PROCESSING:
        raise HTTPException(409, "This document is already being read.")
    if document_type:
        if document_type not in DOCUMENT_TYPES:
            raise HTTPException(400, "Unknown document type.")
        doc.document_type = document_type
    doc.processing_status = ProcessingStatus.PROCESSING
    log_event(db, user.user_id, "EXTRACTION_RETRY", "FinancialDocument", doc.document_id, "Extraction re-run")
    db.commit()
    background.add_task(process_document, doc.document_id, None)
    return doc_out(doc)


@router.post("/documents/{document_id}/verify-integrity", response_model=IntegrityOut)
def verify_integrity(document_id: uuid.UUID, user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    """Download, decrypt, recompute SHA-256 and compare with the stored and ledger fingerprints."""
    doc = get_owned_document(db, user, document_id)
    ledger = doc.ledger_entries[0] if doc.ledger_entries else None
    check = IntegrityCheck(document_id=doc.document_id, ledger_entry_id=ledger.ledger_entry_id if ledger else None)
    try:
        calculated = sha256_hex(load_original(doc))
        check.calculated_hash = calculated
        expected = {doc.original_file_hash} | ({ledger.document_hash} if ledger else set())
        if expected == {calculated}:
            check.verification_status = IntegrityStatus.MATCH
        else:
            check.verification_status = IntegrityStatus.MISMATCH
            check.failure_reason = "The file's fingerprint does not match the fingerprint recorded at upload."
    except DecryptionError as e:
        check.verification_status = IntegrityStatus.MISMATCH
        check.failure_reason = str(e)
    except StorageError as e:
        check.verification_status = IntegrityStatus.ERROR
        check.failure_reason = str(e)
    db.add(check)
    log_event(db, user.user_id, "INTEGRITY_CHECKED", "FinancialDocument", doc.document_id,
              f"Integrity check: {check.verification_status.value}")
    db.commit()
    db.refresh(check)
    return check


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: uuid.UUID, user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    doc = get_owned_document(db, user, document_id)
    try:
        get_storage().delete(doc.storage_path)
    except StorageError:
        pass  # the database row is still removed; storage clean-up can be retried by an admin
    log_event(db, user.user_id, "DOCUMENT_DELETED", "FinancialDocument", doc.document_id,
              f"Deleted {doc.document_name}")
    db.delete(doc)
    db.commit()


# ------------------------------------------------------------------ extracted records (FR-2.5)
def _refresh_review_state(doc: FinancialDocument):
    if doc.processing_status not in (ProcessingStatus.AWAITING_REVIEW, ProcessingStatus.REVIEWED):
        return
    pending = any(r.verification_status == RecordVerification.UNVERIFIED for r in doc.records)
    doc.processing_status = ProcessingStatus.AWAITING_REVIEW if pending else ProcessingStatus.REVIEWED


@router.patch("/records/{record_id}", response_model=RecordOut)
def update_record(record_id: uuid.UUID, data: RecordUpdateIn, user: User = Depends(taxpayer_only),
                  db: Session = Depends(get_db)):
    rec = get_owned_record(db, user, record_id)
    changes = data.model_dump(exclude_unset=True)
    edited = any(k in changes for k in ("record_date", "description", "amount"))
    for k, v in changes.items():
        if k == "amount" and v is None:
            continue
        setattr(rec, k, v)
    if edited:
        rec.extracted_data = {**(rec.extracted_data or {}), "edited_by_user": True}
        if "verification_status" not in changes:
            rec.verification_status = RecordVerification.VERIFIED
    _refresh_review_state(rec.document)
    log_event(db, user.user_id, "RECORD_UPDATED", "ExtractedFinancialRecord", rec.record_id,
              f"Record updated: {', '.join(changes)}")
    db.commit()
    db.refresh(rec)
    return rec


@router.post("/documents/{document_id}/records", response_model=RecordOut, status_code=201)
def add_record(document_id: uuid.UUID, data: RecordCreateIn, user: User = Depends(taxpayer_only),
               db: Session = Depends(get_db)):
    doc = get_owned_document(db, user, document_id)
    rec = ExtractedFinancialRecord(
        document_id=doc.document_id, workspace_id=doc.workspace_id, record_date=data.record_date,
        description=data.description, amount=data.amount, extraction_confidence=1,
        extracted_data={"source": "manual_entry"}, verification_status=RecordVerification.VERIFIED,
    )
    db.add(rec)
    doc.records.append(rec)
    if doc.processing_status == ProcessingStatus.FAILED:
        doc.processing_status = ProcessingStatus.AWAITING_REVIEW
    _refresh_review_state(doc)
    log_event(db, user.user_id, "RECORD_ADDED", "FinancialDocument", doc.document_id, "Manual record added")
    db.commit()
    db.refresh(rec)
    return rec


@router.post("/documents/{document_id}/confirm-all", response_model=DocumentOut)
def confirm_all(document_id: uuid.UUID, user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    doc = get_owned_document(db, user, document_id)
    if doc.processing_status not in (ProcessingStatus.AWAITING_REVIEW, ProcessingStatus.REVIEWED):
        raise HTTPException(400, "This document is not ready for review yet.")
    for r in doc.records:
        if r.verification_status == RecordVerification.UNVERIFIED:
            r.verification_status = RecordVerification.VERIFIED
    doc.processing_status = ProcessingStatus.REVIEWED
    log_event(db, user.user_id, "DOCUMENT_REVIEWED", "FinancialDocument", doc.document_id,
              "All extracted values confirmed by taxpayer")
    db.commit()
    return doc_out(doc)

"""Background extraction job (Algorithm 6.1, steps after storage).

UPLOADED -> PROCESSING -> AWAITING_REVIEW   (records saved, taxpayer must review)
                       -> FAILED            (file unreadable or records could not be saved)
"""
import logging
import uuid
from decimal import Decimal

from sqlalchemy import delete

from ..audit import log_event
from ..config import get_settings
from ..crypto import decrypt_bytes
from ..database import SessionLocal
from ..models import ExtractedFinancialRecord, FinancialDocument, ProcessingStatus, RecordVerification
from ..storage import get_storage
from .parsers import detect_type, parse
from .reader import ExtractionError, extract_text

log = logging.getLogger("filerflow.ocr")

DOCUMENT_TYPES = {
    "AUTO": "Let FilerFlow detect it",
    "SALARY_SLIP": "Salary slip / salary certificate",
    "BANK_STATEMENT": "Bank statement (any bank)",
    "TAX_CERTIFICATE": "Withholding tax certificate",
    "RECEIPT_BILL": "Receipt, invoice or utility bill",
    "OTHER": "Other financial document",
}


def process_document(document_id: uuid.UUID, original: bytes | None = None):
    db = SessionLocal()
    try:
        doc = db.get(FinancialDocument, document_id)
        if doc is None:
            return
        doc.processing_status = ProcessingStatus.PROCESSING
        db.commit()
        try:
            if original is None:
                original = decrypt_bytes(get_storage().download(doc.storage_path), doc.document_id.bytes)
            read = extract_text(original, doc.mime_type)
            detected, scores = detect_type(read.text)
            chosen = doc.document_type if doc.document_type != "AUTO" else detected
            result = parse(chosen, read.lines, read.rows)
        except ExtractionError as e:
            _fail(db, doc, str(e))
            return
        except Exception as e:  # unexpected: keep the message for the user and the log
            log.exception("Extraction failed for %s", document_id)
            _fail(db, doc, f"The document could not be read ({e.__class__.__name__}). You can retry or add values manually.")
            return

        try:
            # re-runs replace earlier automatic values but keep anything the user typed in manually
            db.execute(delete(ExtractedFinancialRecord).where(
                ExtractedFinancialRecord.document_id == doc.document_id,
                ExtractedFinancialRecord.extracted_data["source"].astext.is_distinct_from("manual_entry")))
            currency = result.fields.get("currency") or "PKR"
            threshold = get_settings().auto_accept_confidence
            unsure = 0
            for r in result.records:
                conf = round(min(1.0, read.confidence * r.confidence), 4)
                ok = conf >= threshold
                unsure += not ok
                db.add(ExtractedFinancialRecord(
                    document_id=doc.document_id, workspace_id=doc.workspace_id, record_date=r.record_date,
                    description=r.description, amount=r.amount, currency=currency,
                    extracted_data={"source": "extraction", "document_type": chosen, "auto_verified": ok, **r.data},
                    extraction_confidence=Decimal(str(conf)),
                    verification_status=RecordVerification.VERIFIED if ok else RecordVerification.UNVERIFIED,
                ))
            # automatic check: confident values that pass the document's own sums need no human check
            problems = list(result.warnings)
            if unsure:
                problems.append(f"{unsure} value(s) were hard to read.")
            auto_ok = bool(result.records) and not problems
            if doc.document_type == "AUTO":
                doc.document_type = chosen
            doc.extraction_summary = {
                "detected_type": detected,
                "used_type": chosen,
                "auto_detected": chosen == detected,
                "type_scores": scores,
                "method": read.method,
                "pages": read.pages,
                "ocr_confidence": round(read.confidence, 4),
                "fields": {k: v for k, v in result.fields.items() if v not in (None, "")},
                "warnings": result.warnings,
                "record_count": len(result.records),
                "text_excerpt": read.text[:20000],
                "auto_check": {"passed": auto_ok, "problems": problems, "threshold": threshold},
            }
            # values are used for the return either way; AWAITING_REVIEW only means "worth a look"
            doc.processing_status = ProcessingStatus.REVIEWED if auto_ok else ProcessingStatus.AWAITING_REVIEW
            log_event(db, None, "EXTRACTION_COMPLETED", "FinancialDocument", doc.document_id,
                      f"{len(result.records)} values extracted ({read.method}, type {chosen}); automatic check "
                      f"{'passed' if auto_ok else 'found: ' + '; '.join(problems)[:300]}")
            db.commit()
        except Exception as e:
            db.rollback()
            log.exception("Saving records failed for %s", document_id)
            _fail(db, db.get(FinancialDocument, document_id), f"Extracted values could not be saved ({e.__class__.__name__}).")
    finally:
        db.close()


def _fail(db, doc: FinancialDocument, message: str):
    doc.processing_status = ProcessingStatus.FAILED
    doc.extraction_summary = {**(doc.extraction_summary or {}), "error": message}
    log_event(db, None, "EXTRACTION_FAILED", "FinancialDocument", doc.document_id, message[:500])
    db.commit()

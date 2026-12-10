"""Fill the return automatically from the taxpayer's documents.

Automatic mode (decision 14): the taxpayer only uploads. Every value FilerFlow read is used unless the taxpayer
marked it "Not needed" (REJECTED) or the document belongs to another tax year. Values the reader was unsure about
are still used, and the document is listed so the taxpayer can look at it if they want to.
Every value keeps the list of documents it came from, so it can be traced.
"""
import re
from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (
    FetchedWithholding, FinancialDocument, PreparedTaxReturn, ProcessingStatus, RecordVerification, TaxYearWorkspace,
)
from ..ocr.parsers import find_date
from ..taxyear import tax_year_period
from .engine import ZERO, money

SALARY_MAP = {
    "basic_salary": "basic_salary", "house_rent_allowance": "house_rent_allowance",
    "medical_allowance": "medical_allowance", "conveyance_allowance": "conveyance_allowance",
    "utility_allowance": "other_allowances", "special_allowance": "other_allowances",
    "bonus": "bonus", "overtime": "bonus", "income_tax": "tax_salary_149",
}
COMPONENTS = ["basic_salary", "house_rent_allowance", "medical_allowance", "conveyance_allowance",
              "utility_allowance", "special_allowance", "bonus", "overtime"]

# withholding certificate section -> return field
SECTION_MAP = [
    (r"^149", "tax_salary_149"), (r"^151", "bank_profit_tax_deducted"), (r"^236", None),  # mobile / SIM tax: not used for now (owner's decision 10 Dec 2026)
    (r"^235", "tax_electricity_235"), (r"^234", "tax_vehicle_234"),
]
POWER = re.compile(r"electric|lesco|iesco|kesc|k-electric|fesco|gepco|mepco|pesco|hesco|sepco|qesco|wapda", re.I)
USABLE = (ProcessingStatus.AWAITING_REVIEW, ProcessingStatus.REVIEWED)


MAX_BALANCE = Decimal(1_000_000_000)  # Rs 100 crore: more than this in one personal account is treated as a misread


def _used(r) -> bool:
    return r.verification_status != RecordVerification.REJECTED


def _period_end(text: str | None) -> date | None:
    """Last date in a text like '01 Jul 2024 to 30 Jun 2025'."""
    if not text:
        return None
    parts = re.split(r"\s+(?:to|till|until)\s+", text)
    return find_date(parts[-1])[0]


def build_prefill(db: Session, ws: TaxYearWorkspace) -> dict:
    start, end = tax_year_period(ws.tax_year)
    in_year = lambda d: d is None or start <= d <= end  # noqa: E731
    values: dict[str, Decimal] = defaultdict(lambda: ZERO)
    sources: dict[str, list[dict]] = defaultdict(list)
    notes: list[str] = []
    text: dict = {}
    unsure: list[dict] = []
    other_year: list[str] = []

    def add(key, amount, doc, what):
        if not amount:
            return
        values[key] += amount
        sources[key].append({"document_id": str(doc.document_id), "document_name": doc.document_name,
                             "amount": str(amount), "what": what})

    docs = db.scalars(select(FinancialDocument).where(FinancialDocument.workspace_id == ws.workspace_id)
                      .order_by(FinancialDocument.uploaded_at)).all()
    ready = [d for d in docs if d.processing_status in USABLE]
    reading = [d.document_name for d in docs if d.processing_status in (ProcessingStatus.UPLOADED, ProcessingStatus.PROCESSING)]
    failed = [d.document_name for d in docs if d.processing_status == ProcessingStatus.FAILED]

    # ---------------- tax deducted against the CNIC (IRIS-style lookup, demo data). Wins over documents.
    cert_149 = cert_151 = False
    skipped_mobile: list[str] = []
    fbr_targets: set[str] = set()
    fbr_salary = []  # 149 rows: the employer's statement also shows the salary paid
    for w in db.scalars(select(FetchedWithholding).where(FetchedWithholding.workspace_id == ws.workspace_id)).all():
        target = next((f for rx, f in SECTION_MAP if re.search(rx, w.section)), "tax_other_adjustable")
        if target is None:
            continue
        values[target] += w.tax_deducted
        sources[target].append({"document_id": None, "document_name": f"FBR data on your CNIC (demo): {w.withholding_agent}",
                                "amount": str(w.tax_deducted), "what": f"u/s {w.section}"})
        fbr_targets.add(target)
        if target == "tax_salary_149":
            fbr_salary.append(w)
        if target == "bank_profit_tax_deducted":
            values["bank_profit"] += w.amount_paid
            sources["bank_profit"].append({"document_id": None, "document_name": f"FBR data on your CNIC (demo): {w.withholding_agent}",
                                           "amount": str(w.amount_paid), "what": "profit paid"})
    cert_149 = "tax_salary_149" in fbr_targets
    cert_151 = "bank_profit_tax_deducted" in fbr_targets
    if fbr_targets:
        notes.append("Tax deducted was filled in from the FBR data on your CNIC (demo). Certificates for the same "
                     "taxes were not added again.")

    # ---------------- tax certificates (an annual 149 certificate wins over salary slips)
    for d in ready:
        if d.document_type != "TAX_CERTIFICATE":
            continue
        section = ((d.extraction_summary or {}).get("fields") or {}).get("section") or ""
        target = next((f for rx, f in SECTION_MAP if re.search(rx, section)), "tax_other_adjustable")
        if target is None:
            skipped_mobile.append(d.document_name)
            continue
        if target in fbr_targets:
            continue
        for r in filter(_used, d.records):
            field = (r.extracted_data or {}).get("field")
            if field == "tax_deducted":
                add(target, r.amount, d, f"Tax certificate u/s {section or '?'}")
                cert_149 = cert_149 or target == "tax_salary_149"
                cert_151 = cert_151 or target == "bank_profit_tax_deducted"
            elif field == "taxable_amount" and target == "bank_profit_tax_deducted":
                add("bank_profit", r.amount, d, "Profit shown on bank tax certificate")

    # ---------------- salary: annual certificates first, otherwise monthly slips made yearly
    certificates, slips = [], []
    for d in ready:
        if d.document_type != "SALARY_SLIP" or not any(map(_used, d.records)):
            continue
        f = (d.extraction_summary or {}).get("fields") or {}
        if "certificate" in (f.get("covers") or "").lower():
            ty = str(f.get("tax_year") or "")
            if ty.isdigit() and int(ty) != ws.tax_year:
                other_year.append(f"{d.document_name} (Tax Year {ty})")
                continue
            certificates.append(d)
        else:
            month = next((r.record_date for r in d.records if r.record_date), None)
            if not in_year(month):
                other_year.append(f"{d.document_name} ({month:%B %Y})")
                continue
            slips.append((d, month))
    salary_docs = certificates or [d for d, _m in slips]
    months = set() if certificates else {(m.year, m.month) for _d, m in slips if m}
    if not certificates and slips and not months:
        months = {(0, i) for i in range(len(slips))}  # slips without a readable month: one month each
    factor = Decimal(12) / Decimal(len(months)) if months and len(months) < 12 else Decimal(1)
    for d in salary_docs:
        f = (d.extraction_summary or {}).get("fields") or {}
        if f.get("employer"):
            text.setdefault("employer_name", f["employer"])
        if f.get("ntn"):
            text.setdefault("employer_ntn", f["ntn"])
        by: dict[str, Decimal] = defaultdict(lambda: ZERO)
        for r in filter(_used, d.records):
            if (r.extracted_data or {}).get("field"):
                by[r.extracted_data["field"]] += r.amount
        comp_total = sum((by[k] for k in COMPONENTS), ZERO)
        items = []
        for fld, amount in by.items():
            target = SALARY_MAP.get(fld)
            if target and not (target == "tax_salary_149" and cert_149):
                items.append((target, amount, fld.replace("_", " ")))
        gross = by.get("gross_salary")
        if gross and gross - comp_total > 1:  # part of gross salary not itemised (or not read) on the slip
            items.append(("basic_salary" if comp_total == 0 else "other_allowances", gross - comp_total,
                          "rest of gross salary"))
        for target, amount, what in items:
            yearly = (amount * factor).quantize(Decimal("1"))
            add(target, yearly, d, what + (f" x {factor:.3g} months" if factor != 1 else ""))
    if factor != 1:
        named = sorted(date(y, m, 1).strftime("%b %Y") for y, m in months if y)
        notes.append(f"Your salary slips cover {len(months)} month(s){' (' + ', '.join(named) + ')' if named else ''}. "
                     f"FilerFlow assumed the same salary for all 12 months. For exact figures upload all slips or "
                     f"your yearly salary certificate.")
    if salary_docs:
        text["months_covered"] = 12
    elif fbr_salary:
        # No salary slip or certificate uploaded: use the salary the employer reported to FBR (u/s 149).
        for w in fbr_salary:
            text.setdefault("employer_name", w.withholding_agent)
            if w.agent_ntn:
                text.setdefault("employer_ntn", w.agent_ntn)
            if w.amount_paid:
                values["basic_salary"] += w.amount_paid
                sources["basic_salary"].append({"document_id": None, "document_name": f"FBR data on your CNIC (demo): {w.withholding_agent}",
                                                "amount": str(w.amount_paid), "what": "salary paid (u/s 149)"})
        text["months_covered"] = 12
        notes.append("No salary slip or certificate was uploaded, so the salary your employer reported to FBR (demo data) "
                     "was used as one total. Upload your salary certificate to split it into basic pay and allowances.")

    # ---------------- bank statements and electricity bills
    # cash at bank: one closing balance per account (the latest statement), never added twice for one account
    balances: dict[str, tuple] = {}
    for d in ready:
        fields = (d.extraction_summary or {}).get("fields") or {}
        if d.document_type == "BANK_STATEMENT":
            dated = [r.record_date for r in d.records if r.record_date]
            stmt_end = _period_end(fields.get("statement_period"))
            if (stmt_end and not in_year(stmt_end)) or (dated and not any(map(in_year, dated))):
                other_year.append(f"{d.document_name} ({fields.get('statement_period') or 'dates outside the year'})")
                continue
            for r in filter(_used, d.records):
                if not in_year(r.record_date):
                    continue
                data = r.extracted_data or {}
                tags = data.get("tags") or []
                desc = (r.description or "").lower()
                if "profit_on_savings" in tags and data.get("direction") == "CREDIT":
                    if not cert_151:  # the bank's tax certificate already gives the yearly profit
                        add("bank_profit", r.amount, d, "Profit credited (bank statement)")
                elif "tax_withheld" in tags and data.get("direction") == "DEBIT":
                    if re.search(r"151|profit|interest", desc):
                        if not cert_151:
                            add("bank_profit_tax_deducted", r.amount, d, "Tax on profit (bank statement)")
                    else:
                        add("tax_other_adjustable", r.amount, d, "Tax deducted by bank")
                elif "zakat" in tags and data.get("direction") == "DEBIT":
                    add("zakat_paid", r.amount, d, "Zakat deducted (bank statement)")
            # A balance that is impossible for a person (e.g. an account number read as an amount) is never used.
            candidates = []
            if fields.get("closing_balance"):
                candidates.append((money(fields["closing_balance"]), "Closing balance"))
            if fields.get("opening_balance") and fields.get("total_credits") is not None:
                candidates.append((money(fields["opening_balance"]) + money(fields.get("total_credits"))
                                   - money(fields.get("total_debits")), "Opening balance + money in - money out"))
            sane = [(b_, h) for b_, h in candidates if ZERO <= b_ <= MAX_BALANCE]
            bal, how = sane[0] if sane else (None, "")
            if candidates and not sane:
                notes.append(f"The balance read from {d.document_name} ({candidates[0][0]:,.0f}) is not realistic, so it "
                             f"was not used. It is probably an account number read as an amount. Open the document and "
                             f"type the closing balance, or enter it under Personal Assets (7030).")
            if bal is not None:
                account = (fields.get("iban") or fields.get("account_number") or
                           f"{fields.get('bank_name')}|{fields.get('account_title')}|{d.document_id}")
                last = stmt_end or max(dated, default=None) or date.min
                if account not in balances or last >= balances[account][0]:
                    balances[account] = (last, bal, d, how)
        elif d.document_type == "RECEIPT_BILL" and POWER.search(fields.get("issued_by") or ""):
            bill_date = find_date(fields.get("date") or "")[0] if fields.get("date") else None
            if not in_year(bill_date):
                other_year.append(d.document_name)
                continue
            for r in filter(_used, d.records):
                f = (r.extracted_data or {}).get("field")
                if f == "income_tax" and "tax_electricity_235" not in fbr_targets:
                    add("tax_electricity_235", r.amount, d, "Income tax on electricity bill")
                elif f == "total":
                    add("exp_electricity", r.amount, d, "Electricity bill")

    for _last, bal, d, how in balances.values():
        add("asset_cash_bank", bal, d, how)

    # documents whose values FilerFlow was unsure about (used anyway; the taxpayer may look at them)
    skipped = {x.split(" (")[0] for x in other_year}
    for d in ready:
        if d.processing_status == ProcessingStatus.AWAITING_REVIEW and d.document_name not in skipped:
            s = d.extraction_summary or {}
            unsure.append({"document_id": str(d.document_id), "document_name": d.document_name,
                           "problems": (s.get("auto_check") or {}).get("problems") or s.get("warnings") or []})

    if other_year:
        notes.append(f"Not used because they are not for Tax Year {ws.tax_year} ({start:%d %b %Y} to {end:%d %b %Y}): "
                     + "; ".join(other_year) + ". Upload them in the tax year they belong to.")
    if reading:
        notes.append(f"Still reading {len(reading)} document(s). Their values are added when reading finishes.")
    if failed:
        notes.append("Could not read: " + ", ".join(failed) + ". Press 'Read again' on the document, or type the values in.")
    if not docs:
        notes.append("No documents uploaded yet. Upload your salary slip or certificate and bank statement.")
    if skipped_mobile:
        notes.append("Mobile phone / SIM tax is not included in this version, so these were not used: "
                     + ", ".join(skipped_mobile) + ".")

    # previous year's closing net assets (opening for this year)
    prev_ws = db.scalar(select(TaxYearWorkspace).where(TaxYearWorkspace.taxpayer_id == ws.taxpayer_id,
                                                       TaxYearWorkspace.tax_year == ws.tax_year - 1))
    if prev_ws:
        prev = db.scalar(select(PreparedTaxReturn).where(PreparedTaxReturn.workspace_id == prev_ws.workspace_id)
                         .order_by(PreparedTaxReturn.version_number.desc()))
        if prev and (prev.computation.get("summary") or {}).get("net_assets") is not None:
            na = prev.computation["summary"]["net_assets"]
            values["previous_net_assets"] = money(na)
            sources["previous_net_assets"] = [{"document_id": None, "document_name": f"Tax Year {ws.tax_year - 1} return v{prev.version_number}",
                                               "amount": na, "what": "Net assets at end of last year"}]

    out: dict = {k: str(v) for k, v in values.items()}
    out.update(text)
    return {"values": out, "sources": dict(sources), "notes": notes, "unsure_documents": unsure,
            "documents_used": len(ready) - len(skipped)}

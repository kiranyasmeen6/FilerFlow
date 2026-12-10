"""M4/M5 (salaried scope): return values, deterministic tax calculation, wealth reconciliation and the
IRIS Return 114(1) view. Every calculation saves a new PreparedTaxReturn version (never overwritten)."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..audit import log_event
from ..database import get_db
from ..models import (
    FbrWithholdingDemo, FetchedWithholding, PreparedTaxReturn, ProcessingStatus, ReturnDraft, ReturnStatus, RuleSetStatus, TaxRuleSet, TaxYearWorkspace,
    User, UserRole, WorkspaceStatus,
)
from ..security import get_current_user, require_roles
from ..taxyear import tax_year_label, tax_year_period
from ..tax.engine import FIELD_TYPES, SECTIONS, calculate, clean_inputs, empty_inputs
from ..tax.prefill import build_prefill
from .workspaces import get_owned_workspace

router = APIRouter(prefix="/api", tags=["Tax return (salaried)"])
taxpayer_only = require_roles(UserRole.TAXPAYER)


def active_rules(db: Session, tax_year: int) -> TaxRuleSet:
    rs = db.scalar(select(TaxRuleSet).where(TaxRuleSet.tax_year == tax_year, TaxRuleSet.taxpayer_category == "SALARIED",
                                            TaxRuleSet.status == RuleSetStatus.APPROVED)
                   .order_by(TaxRuleSet.version.desc()))
    if rs is None:
        raise HTTPException(400, f"Tax rules for Tax Year {tax_year} have not been entered and approved yet. "
                                 "The administrator adds them once the Finance Act for that year is published.")
    return rs


def rules_out(rs: TaxRuleSet) -> dict:
    return {"rule_set_id": str(rs.rule_set_id), "tax_year": rs.tax_year, "category": rs.taxpayer_category,
            "version": rs.version, "status": rs.status.value, "effective_from": rs.effective_from.isoformat(),
            "effective_to": rs.effective_to.isoformat(), "source_reference": rs.source_reference, "rules": rs.rules}


def extra_checks(db: Session, user: User, ws: TaxYearWorkspace) -> list[dict]:
    checks = []
    tp = user.taxpayer_profile
    if not tp.taxpayer_identification_number:
        checks.append({"level": "error", "code": "NO_CNIC", "message": "Your CNIC / NTN is missing. Add it on My Profile."})
    if tp.taxpayer_category and tp.taxpayer_category != "Salaried individual":
        checks.append({"level": "warning", "code": "CATEGORY",
                       "message": f"Your profile says '{tp.taxpayer_category}'. This version prepares returns for salaried individuals only."})
    reading = sum(d.processing_status in (ProcessingStatus.UPLOADED, ProcessingStatus.PROCESSING) for d in ws.documents)
    if reading:
        checks.append({"level": "warning", "code": "STILL_READING",
                       "message": f"{reading} document(s) are still being read. Prepare the form again when they finish."})
    return checks


def current_inputs(db: Session, ws: TaxYearWorkspace, prefill: dict) -> tuple[dict, list[str]]:
    """Values from the documents, except fields the taxpayer typed in themselves (those always win)."""
    draft = db.get(ReturnDraft, ws.workspace_id)
    base = {**empty_inputs(), **prefill["values"]}
    # answers to the questions asked before the form (loans, gifts, household expenses...) come next
    for k, v in (((draft.inputs or {}).get("_q") or {}).get("values") or {}).items() if draft else []:
        if k in FIELD_TYPES:
            base[k] = v
    manual = [k for k in ((draft.inputs or {}).get("_manual") or []) if k in FIELD_TYPES] if draft else []
    for k in manual:
        if k in draft.inputs:
            base[k] = draft.inputs[k]
    return clean_inputs(base), manual


def split_body(body: dict) -> tuple[dict, list[str]]:
    manual = [k for k in (body.get("_manual") or []) if k in FIELD_TYPES]
    return clean_inputs(body), manual


def store_draft(db: Session, ws: TaxYearWorkspace, data: dict, manual: list[str]):
    draft = db.get(ReturnDraft, ws.workspace_id)
    payload = {**data, "_manual": manual}
    if draft and (draft.inputs or {}).get("_q"):
        payload["_q"] = draft.inputs["_q"]  # keep the answers to the questions
    if draft:
        draft.inputs = payload
    else:
        db.add(ReturnDraft(workspace_id=ws.workspace_id, inputs=payload))


def create_version(db: Session, user: User, ws: TaxYearWorkspace, data: dict, how: str,
                   notes: list[str] | None = None) -> PreparedTaxReturn:
    if ws.workspace_status != WorkspaceStatus.OPEN:
        raise HTTPException(400, "This tax year is archived.")
    rs = active_rules(db, ws.tax_year)
    checks = extra_checks(db, user, ws) + [{"level": "info", "code": "DOCUMENTS", "message": n} for n in (notes or [])]
    result = calculate(data, rs.rules, ws.tax_year, checks)
    last = db.scalar(select(func.max(PreparedTaxReturn.version_number)).where(PreparedTaxReturn.workspace_id == ws.workspace_id)) or 0
    s = result["summary"]
    r = PreparedTaxReturn(
        workspace_id=ws.workspace_id, version_number=last + 1,
        return_status=ReturnStatus.VALIDATED if result["ready"] else ReturnStatus.DRAFT,
        rule_set_id=rs.rule_set_id, inputs=data, computation=result,
        taxable_income=s["taxable_income"], tax_chargeable=s["tax_chargeable"], tax_paid=s["tax_paid"],
        balance_payable=s["balance"], unreconciled_amount=s["unreconciled"], created_by=user.user_id)
    db.add(r)
    db.flush()
    log_event(db, user.user_id, "RETURN_CALCULATED", "PreparedTaxReturn", r.return_id,
              f"Tax Year {ws.tax_year} return v{r.version_number} ({r.return_status.value}, {how}) with rules v{rs.version}; "
              f"tax chargeable {s['tax_chargeable']}, unreconciled {s['unreconciled']}")
    db.commit()
    db.refresh(r)
    return r


def return_summary(r: PreparedTaxReturn) -> dict:
    return {"return_id": str(r.return_id), "version_number": r.version_number, "return_status": r.return_status.value,
            "form_type": r.form_type, "taxable_income": str(r.taxable_income), "tax_chargeable": str(r.tax_chargeable),
            "tax_paid": str(r.tax_paid), "balance_payable": str(r.balance_payable),
            "unreconciled_amount": str(r.unreconciled_amount), "created_at": r.created_at.isoformat(),
            "rule_set_version": r.rule_set.version if r.rule_set else None}


@router.get("/workspaces/{workspace_id}/return")
def get_return_workspace(workspace_id: uuid.UUID, user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    """Everything the Tax Return page needs: field definitions, saved values (or suggestions), rules, versions."""
    ws = get_owned_workspace(db, user, workspace_id)
    prefill = build_prefill(db, ws)
    draft = db.get(ReturnDraft, ws.workspace_id)
    inputs, manual = current_inputs(db, ws, prefill)
    try:
        rules = rules_out(active_rules(db, ws.tax_year))
    except HTTPException as e:
        rules = None
        prefill["notes"].insert(0, e.detail)
    versions = db.scalars(select(PreparedTaxReturn).where(PreparedTaxReturn.workspace_id == ws.workspace_id)
                          .order_by(PreparedTaxReturn.version_number.desc())).all()
    start, end = tax_year_period(ws.tax_year)
    return {
        "workspace": {"workspace_id": str(ws.workspace_id), "tax_year": ws.tax_year, "label": tax_year_label(ws.tax_year),
                      "period_start": start.isoformat(), "period_end": end.isoformat()},
        "sections": [{"id": s["id"], "group": s.get("group"), "title": s["title"], "intro": s["intro"],
                      "fields": [{"key": k, "label": l, "help": h, "code": c, "type": t} for k, l, h, c, t in s["fields"]]}
                     for s in SECTIONS],
        "inputs": inputs, "manual": manual, "draft_saved": draft is not None, "draft_updated_at": draft.updated_at.isoformat() if draft else None,
        "prefill": prefill, "rules": rules, "versions": [return_summary(v) for v in versions],
    }


# ---------------------------------------------------------------- questions asked before the form
QUESTION_FIELDS = {
    "previous_net_assets", "inflow_loan_received", "liability_loans", "outflow_loan_repaid", "inflow_gifts",
    "inflow_inheritance", "inflow_foreign_remittance", "outflow_gifts", "exp_family_contribution", "exp_other",
    "auto_balance_expenses", "asset_cash_hand", "asset_precious", "asset_vehicle", "asset_property", "asset_other",
    "asset_investment", "inflow_asset_sale", "asset_others_name", "zakat_paid",
}


def questions_out(db: Session, ws: TaxYearWorkspace) -> dict:
    draft = db.get(ReturnDraft, ws.workspace_id)
    q = ((draft.inputs or {}).get("_q") if draft else None) or {}
    prefill = build_prefill(db, ws)
    return {"answered": bool(q.get("answered_at")), "answered_at": q.get("answered_at"), "answers": q.get("answers") or {},
            "values": q.get("values") or {},
            "suggested": {"previous_net_assets": str(prefill["values"].get("previous_net_assets") or "")}}


@router.get("/workspaces/{workspace_id}/return/questions")
def get_questions(workspace_id: uuid.UUID, user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    return questions_out(db, get_owned_workspace(db, user, workspace_id))


@router.put("/workspaces/{workspace_id}/return/questions")
def save_questions(workspace_id: uuid.UUID, body: dict = Body(...), user: User = Depends(taxpayer_only),
                   db: Session = Depends(get_db)):
    """Save the taxpayer's answers about things documents cannot show (loans, gifts, household spending, assets)."""
    ws = get_owned_workspace(db, user, workspace_id)
    raw = {k: v for k, v in (body.get("values") or {}).items() if k in QUESTION_FIELDS}
    cleaned = clean_inputs(raw)
    values = {k: cleaned[k] for k in raw}
    answers = {str(k)[:40]: str(v)[:10] for k, v in (body.get("answers") or {}).items()}
    draft = db.get(ReturnDraft, ws.workspace_id)
    q = {"answers": answers, "values": values, "answered_at": datetime.now(timezone.utc).isoformat()}
    if draft:
        inputs = dict(draft.inputs or {})
        inputs["_manual"] = [k for k in (inputs.get("_manual") or []) if k not in values]  # a new answer wins
        inputs["_q"] = q
        draft.inputs = inputs
    else:
        db.add(ReturnDraft(workspace_id=ws.workspace_id, inputs={"_manual": [], "_q": q}))
    log_event(db, user.user_id, "RETURN_QUESTIONS_ANSWERED", "TaxYearWorkspace", ws.workspace_id,
              f"Answered the questions for Tax Year {ws.tax_year} ({len(values)} value(s))")
    db.commit()
    return questions_out(db, ws)


@router.put("/workspaces/{workspace_id}/return/draft")
def save_draft(workspace_id: uuid.UUID, inputs: dict = Body(...), user: User = Depends(taxpayer_only),
               db: Session = Depends(get_db)):
    ws = get_owned_workspace(db, user, workspace_id)
    data, manual = split_body(inputs)
    store_draft(db, ws, data, manual)
    db.commit()
    return {"saved": True, "inputs": data, "manual": manual}


@router.post("/workspaces/{workspace_id}/return/preview")
def preview(workspace_id: uuid.UUID, inputs: dict = Body(...), user: User = Depends(taxpayer_only),
            db: Session = Depends(get_db)):
    """Calculate without saving (live preview while the taxpayer types)."""
    ws = get_owned_workspace(db, user, workspace_id)
    rs = active_rules(db, ws.tax_year)
    result = calculate(inputs, rs.rules, ws.tax_year, extra_checks(db, user, ws))
    result["rule_set"] = {"version": rs.version, "source_reference": rs.source_reference}
    return result


@router.post("/workspaces/{workspace_id}/return/calculate", status_code=201)
def calculate_return(workspace_id: uuid.UUID, inputs: dict = Body(...), user: User = Depends(taxpayer_only),
                     db: Session = Depends(get_db)):
    """Save the values and create a new, numbered version of the prepared return."""
    ws = get_owned_workspace(db, user, workspace_id)
    data, manual = split_body(inputs)
    store_draft(db, ws, data, manual)
    notes = build_prefill(db, ws)["notes"]
    return return_summary(create_version(db, user, ws, data, "edited by taxpayer", notes))


def fetched_out(rows) -> list[dict]:
    return [{"section": r.section, "withholding_agent": r.withholding_agent, "agent_ntn": r.agent_ntn,
             "description": r.description, "amount_paid": str(r.amount_paid), "tax_deducted": str(r.tax_deducted),
             "source": r.source, "fetched_at": r.fetched_at.isoformat()} for r in rows]


def fetch_withholding(db: Session, user: User, ws: TaxYearWorkspace) -> list[FetchedWithholding]:
    """IRIS-style: get the tax deducted against the taxpayer's CNIC (from the demo FBR table)."""
    cnic = (user.taxpayer_profile.taxpayer_identification_number or "").strip()
    if not cnic:
        raise HTTPException(400, "Add your CNIC on My Profile first. Tax deducted is looked up by CNIC.")
    db.execute(delete(FetchedWithholding).where(FetchedWithholding.workspace_id == ws.workspace_id))
    digits = "".join(ch for ch in cnic if ch.isdigit())  # match "3220291675902" and "32202-9167590-2" alike
    rows = db.scalars(select(FbrWithholdingDemo).where(
        func.replace(FbrWithholdingDemo.cnic, "-", "") == digits,
        FbrWithholdingDemo.tax_year == ws.tax_year)).all()
    out = []
    for r in rows:
        f = FetchedWithholding(workspace_id=ws.workspace_id, section=r.section, withholding_agent=r.withholding_agent,
                               agent_ntn=r.agent_ntn, description=r.description, amount_paid=r.amount_paid,
                               tax_deducted=r.tax_deducted)
        db.add(f)
        out.append(f)
    log_event(db, user.user_id, "WITHHOLDING_FETCHED", "TaxYearWorkspace", ws.workspace_id,
              f"Fetched {len(out)} withholding record(s) for Tax Year {ws.tax_year} by CNIC (demo FBR data)")
    db.commit()
    return out


@router.get("/workspaces/{workspace_id}/withholding")
def list_withholding(workspace_id: uuid.UUID, user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    ws = get_owned_workspace(db, user, workspace_id)
    rows = db.scalars(select(FetchedWithholding).where(FetchedWithholding.workspace_id == ws.workspace_id)
                      .order_by(FetchedWithholding.section)).all()
    return {"cnic": user.taxpayer_profile.taxpayer_identification_number, "demo": True, "rows": fetched_out(rows)}


@router.post("/workspaces/{workspace_id}/withholding/fetch")
def fetch_withholding_api(workspace_id: uuid.UUID, user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    ws = get_owned_workspace(db, user, workspace_id)
    rows = fetch_withholding(db, user, ws)
    return {"cnic": user.taxpayer_profile.taxpayer_identification_number, "demo": True, "rows": fetched_out(rows),
            "message": f"{len(rows)} record(s) of tax deducted found for your CNIC in Tax Year {ws.tax_year}." if rows else
                       f"No tax deducted was found for your CNIC in Tax Year {ws.tax_year} in the demo FBR data."}


@router.post("/workspaces/{workspace_id}/return/auto", status_code=201)
def auto_return(workspace_id: uuid.UUID, user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    """One click: fill everything from the uploaded documents (keeping values the taxpayer typed) and prepare Form 114(1)."""
    ws = get_owned_workspace(db, user, workspace_id)
    # FilerFlow cannot reach FBR, so tax deducted comes only from the certificates the taxpayer uploads.
    # Clear rows left by the earlier demo lookup so they are never used.
    db.execute(delete(FetchedWithholding).where(FetchedWithholding.workspace_id == ws.workspace_id))
    db.commit()
    prefill = build_prefill(db, ws)
    if not prefill["values"].get("employer_name") and not any(
            prefill["values"].get(k) for k in ("basic_salary", "other_allowances", "house_rent_allowance")):
        draft = db.get(ReturnDraft, ws.workspace_id)
        if not draft or not (draft.inputs or {}).get("_manual"):
            raise HTTPException(400, "No salary was found in the documents for this tax year yet. "
                                     + " ".join(prefill["notes"]) )
    data, _manual = current_inputs(db, ws, prefill)
    out = return_summary(create_version(db, user, ws, data, "prepared automatically", prefill["notes"]))
    out["notes"] = prefill["notes"]
    return out


@router.get("/returns/{return_id}")
def get_return(return_id: uuid.UUID, user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    r = db.get(PreparedTaxReturn, return_id)
    if r is None:
        raise HTTPException(404, "Return not found.")
    ws = get_owned_workspace(db, user, r.workspace_id)
    tp = user.taxpayer_profile
    start, end = tax_year_period(ws.tax_year)
    latest = db.scalar(select(func.max(PreparedTaxReturn.version_number)).where(PreparedTaxReturn.workspace_id == ws.workspace_id))
    return {
        **return_summary(r), "is_latest": r.version_number == latest,
        "workspace_id": str(ws.workspace_id), "tax_year": ws.tax_year,
        "period_start": start.isoformat(), "period_end": end.isoformat(),
        "taxpayer": {"name": user.full_name, "cnic": tp.taxpayer_identification_number, "address": tp.address,
                     "contact": tp.contact_information, "email": user.email, "category": tp.taxpayer_category},
        "rule_set": rules_out(r.rule_set), "computation": r.computation,
    }


@router.get("/tax-rules")
def list_rules(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Approved tax rule sets (all logged-in users may read the official slabs)."""
    q = select(TaxRuleSet).order_by(TaxRuleSet.tax_year, TaxRuleSet.version)
    if user.role != UserRole.ADMIN:
        q = q.where(TaxRuleSet.status == RuleSetStatus.APPROVED)
    return [rules_out(rs) for rs in db.scalars(q).all()]

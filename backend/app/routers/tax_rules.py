"""M4 Deterministic Tax Rules: the Admin enters each year's tax rules, a second person checks and approves them.

Lifecycle of a TaxRuleSet (one per tax year + taxpayer category + version):
    DRAFT      the Admin types the slabs and rates from the Finance Act and saves as often as needed
    SUBMITTED  the rules passed every check and wait for a second person (another Admin or a verified consultant)
    APPROVED   the checker compared them with the official table; the engine uses the newest approved version
    RETIRED    a newer version was approved; returns already calculated keep pointing at this version
Approved rules are never edited: a correction is a new version. Every step is in the audit log.
"""
import uuid
from datetime import date

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..audit import log_event
from ..config import get_settings
from ..consultant_models import ConsultantVerification
from ..consultant_verification import badge_active
from ..database import get_db
from ..models import PreparedTaxReturn, RuleSetStatus, TaxRuleSet, User, UserRole, utcnow
from ..security import get_current_user, require_roles
from ..tax import rules_check
from ..taxyear import tax_year_period

router = APIRouter(prefix="/api/tax-rules", tags=["Tax rules (M4)"])
admin_only = require_roles(UserRole.ADMIN)
settings = get_settings()


# ------------------------------------------------------------------ helpers
def is_verified_consultant(db: Session, user: User) -> bool:
    p = user.consultant_profile
    return (user.role == UserRole.CONSULTANT and p is not None
            and badge_active(p, db.get(ConsultantVerification, p.consultant_id)))


def can_check(db: Session, user: User) -> bool:
    return user.role == UserRole.ADMIN or is_verified_consultant(db, user)


def checker_only(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    if not can_check(db, user):
        raise HTTPException(403, "Only an administrator or a verified tax consultant can check tax rules.")
    return user


def name_of(db: Session, user_id) -> str | None:
    if not user_id:
        return None
    u = db.get(User, user_id)
    return u.full_name if u else None


def current_approved(db: Session, tax_year: int, category: str) -> TaxRuleSet | None:
    return db.scalar(select(TaxRuleSet).where(TaxRuleSet.tax_year == tax_year, TaxRuleSet.taxpayer_category == category,
                                              TaxRuleSet.status == RuleSetStatus.APPROVED)
                     .order_by(TaxRuleSet.version.desc()))


def get_rule_set(db: Session, rule_set_id: uuid.UUID) -> TaxRuleSet:
    rs = db.get(TaxRuleSet, rule_set_id)
    if rs is None:
        raise HTTPException(404, "Tax rule set not found.")
    return rs


def returns_using(db: Session, rs: TaxRuleSet) -> int:
    return db.scalar(select(func.count()).select_from(PreparedTaxReturn)
                     .where(PreparedTaxReturn.rule_set_id == rs.rule_set_id)) or 0


def rule_set_out(db: Session, rs: TaxRuleSet, detail: bool = False) -> dict:
    out = {
        "rule_set_id": str(rs.rule_set_id), "tax_year": rs.tax_year, "category": rs.taxpayer_category,
        "category_label": rules_check.CATEGORIES.get(rs.taxpayer_category, rs.taxpayer_category),
        "version": rs.version, "status": rs.status.value,
        "effective_from": rs.effective_from.isoformat(), "effective_to": rs.effective_to.isoformat(),
        "source_reference": rs.source_reference, "rules": rs.rules,
        "change_note": rs.change_note, "checker_note": rs.checker_note,
        "created_at": rs.created_at.isoformat() if rs.created_at else None,
        "created_by": name_of(db, rs.created_by) or ("FilerFlow (official rules loaded at start-up)" if rs.created_by is None else None),
        "updated_at": rs.updated_at.isoformat() if rs.updated_at else None,
        "submitted_at": rs.submitted_at.isoformat() if rs.submitted_at else None,
        "submitted_by": name_of(db, rs.submitted_by),
        "approved_at": rs.approved_at.isoformat() if rs.approved_at else None,
        "approved_by": name_of(db, rs.approved_by),
        "retired_at": rs.retired_at.isoformat() if rs.retired_at else None,
        "entered_by_ids": [str(x) for x in {rs.created_by, rs.submitted_by} if x],
    }
    if detail:
        out["returns_using"] = returns_using(db, rs)
    return out


def check_report(db: Session, rs: TaxRuleSet, rules: dict | None = None) -> dict:
    """Validation + sample results compared with the rules taxpayers use now."""
    rules = rules if rules is not None else rs.rules
    errors, warnings = rules_check.validate(rules)
    if not (rs.source_reference or "").strip() or len(rs.source_reference.strip()) < 10:
        errors.append("Write where the rules come from (for example 'Finance Act 2026, First Schedule, Part I, Division I').")
    live = current_approved(db, rs.tax_year, rs.taxpayer_category)
    if live and live.rule_set_id == rs.rule_set_id:
        live = None
    base = live
    base_label = f"Tax Year {live.tax_year} version {live.version} (in use now)" if live else None
    if base is None:  # a brand-new year: compare with last year's rules so big jumps stand out
        base = current_approved(db, rs.tax_year - 1, rs.taxpayer_category)
        base_label = f"Tax Year {base.tax_year} version {base.version} (last year)" if base else None
    if live and live.rules == rules:
        warnings.append(f"These rules are exactly the same as version {live.version} that taxpayers use now. "
                        f"Only approve a new version if something in the Finance Act changed.")
    samples = rules_check.compare(rules, base.rules if base else None, rs.tax_year) if not errors else []
    for s in samples:
        if s["current_tax"] not in (None, "0") and s["difference"] is not None:
            change = abs(int(s["difference"])) / max(1, int(s["current_tax"]))
            if change > 0.5:
                warnings.append(f"Tax on an income of Rs {s['income']:,} changes by more than half "
                                f"({int(s['current_tax']):,} to {int(s['tax']):,}). Check that this is really in the Finance Act.")
                break
    return {"errors": errors, "warnings": warnings, "ok": not errors, "samples": samples, "compared_with": base_label}


def require_status(rs: TaxRuleSet, *allowed: RuleSetStatus, action: str):
    if rs.status not in allowed:
        raise HTTPException(409, f"This rule set is {rs.status.value}, so you cannot {action} it. "
                                 f"Approved rules are never changed: start a new version instead.")


# ------------------------------------------------------------------ read
@router.get("")
def list_rule_sets(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Admin and verified consultants see every version (with drafts for the Admin); everyone else sees approved ones."""
    q = select(TaxRuleSet).order_by(TaxRuleSet.tax_year.desc(), TaxRuleSet.version.desc())
    if user.role == UserRole.ADMIN:
        pass
    elif can_check(db, user):
        q = q.where(TaxRuleSet.status != RuleSetStatus.DRAFT)
    else:
        q = q.where(TaxRuleSet.status == RuleSetStatus.APPROVED)
    return [rule_set_out(db, rs) for rs in db.scalars(q).all()]


@router.get("/options")
def options(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """What the screens need: categories, tax years that can get a new rule set, who may approve."""
    years = sorted({y for (y,) in db.execute(select(TaxRuleSet.tax_year).distinct()).all()})
    nxt = max(years + [settings.min_tax_year - 1]) + 1
    return {
        "categories": [{"value": k, "label": v} for k, v in rules_check.CATEGORIES.items()],
        "years": sorted(set(years + [nxt, max(settings.min_tax_year, date.today().year + 1)])),
        "min_tax_year": settings.min_tax_year,
        "can_edit": user.role == UserRole.ADMIN,
        "can_check": can_check(db, user),
        "needs_second_person": settings.rules_need_second_person,
        "waiting": db.scalar(select(func.count()).select_from(TaxRuleSet)
                             .where(TaxRuleSet.status == RuleSetStatus.SUBMITTED)) or 0,
    }


@router.get("/{rule_set_id}")
def get_one(rule_set_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rs = get_rule_set(db, rule_set_id)
    if rs.status == RuleSetStatus.DRAFT and user.role != UserRole.ADMIN:
        raise HTTPException(404, "Tax rule set not found.")
    if rs.status == RuleSetStatus.SUBMITTED and not can_check(db, user):
        raise HTTPException(404, "Tax rule set not found.")
    out = rule_set_out(db, rs, detail=True)
    if can_check(db, user):
        out["check"] = check_report(db, rs)
    return out


# ------------------------------------------------------------------ Admin: enter rules
class NewRuleSetIn(BaseModel):
    tax_year: int = Field(ge=2000, le=2100)
    category: str = "SALARIED"


@router.post("", status_code=201)
def start_rule_set(data: NewRuleSetIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Start a new DRAFT version, copied from the newest rules of this year (or last year) so only changes are typed."""
    if data.category not in rules_check.CATEGORIES:
        raise HTTPException(400, "This taxpayer category is not supported by the tax engine yet.")
    if data.tax_year < settings.min_tax_year:
        raise HTTPException(400, f"FilerFlow supports Tax Year {settings.min_tax_year} and later.")
    open_draft = db.scalar(select(TaxRuleSet).where(
        TaxRuleSet.tax_year == data.tax_year, TaxRuleSet.taxpayer_category == data.category,
        TaxRuleSet.status.in_([RuleSetStatus.DRAFT, RuleSetStatus.SUBMITTED])))
    if open_draft:
        raise HTTPException(409, f"Tax Year {data.tax_year} already has version {open_draft.version} "
                                 f"({open_draft.status.value}). Finish or delete it first.")
    base = (db.scalar(select(TaxRuleSet).where(TaxRuleSet.tax_year == data.tax_year,
                                               TaxRuleSet.taxpayer_category == data.category)
                      .order_by(TaxRuleSet.version.desc()))
            or current_approved(db, data.tax_year - 1, data.category))
    version = (db.scalar(select(func.max(TaxRuleSet.version)).where(
        TaxRuleSet.tax_year == data.tax_year, TaxRuleSet.taxpayer_category == data.category)) or 0) + 1
    start, end = tax_year_period(data.tax_year)
    rules = dict(base.rules) if base else {
        "category": data.category, "slabs": [{"from": 0, "to": None, "fixed": 0, "rate": "0"}], "surcharge": None,
        "medical_allowance_exempt_pct_of_basic": "0.10", "profit_on_debt_final_rate": "0.20",
        "salaried_rates_min_salary_share": "0.75"}
    copied = (f"Copied from Tax Year {base.tax_year} version {base.version}. " if base else "")
    rs = TaxRuleSet(tax_year=data.tax_year, taxpayer_category=data.category, version=version,
                    status=RuleSetStatus.DRAFT, effective_from=start, effective_to=end, rules=rules,
                    source_reference="" if not base or base.tax_year != data.tax_year else base.source_reference,
                    change_note=copied + "Type the changes from the Finance Act, then press 'Check my rules'.",
                    created_by=admin.user_id, updated_at=utcnow())
    db.add(rs)
    db.flush()
    log_event(db, admin.user_id, "TAX_RULES_DRAFT_CREATED", "tax_rule_set", rs.rule_set_id,
              f"Tax Year {rs.tax_year} {rs.taxpayer_category} rules version {rs.version} started. {copied}")
    db.commit()
    return rule_set_out(db, rs, detail=True) | {"check": check_report(db, rs)}


class RuleSetUpdateIn(BaseModel):
    rules: dict
    source_reference: str = Field(default="", max_length=500)
    change_note: str = Field(default="", max_length=1000)
    effective_from: date | None = None
    effective_to: date | None = None


def apply_update(rs: TaxRuleSet, data: RuleSetUpdateIn) -> list[str]:
    rules, errors = rules_check.normalise(data.rules, rs.taxpayer_category)
    start, end = tax_year_period(rs.tax_year)
    ef, et = data.effective_from or start, data.effective_to or end
    if ef > et:
        errors.append("'Effective from' must be before 'effective to'.")
    if not (start <= ef <= end and start <= et <= end):
        errors.append(f"Effective dates must be inside Tax Year {rs.tax_year} ({start:%d %b %Y} to {end:%d %b %Y}).")
    if not errors:
        rs.rules, rs.effective_from, rs.effective_to = rules, ef, et
    rs.source_reference = data.source_reference.strip()
    rs.change_note = data.change_note.strip()
    rs.updated_at = utcnow()
    return errors


@router.post("/{rule_set_id}/check")
def check_unsaved(rule_set_id: uuid.UUID, data: RuleSetUpdateIn | None = Body(None),
                  user: User = Depends(checker_only), db: Session = Depends(get_db)):
    """'Check my rules': validate the values on the screen (not saved) or the saved values, with sample results."""
    rs = get_rule_set(db, rule_set_id)
    if data is None:
        return check_report(db, rs)
    rules, errors = rules_check.normalise(data.rules, rs.taxpayer_category)
    if errors:
        return {"errors": errors, "warnings": [], "ok": False, "samples": [], "compared_with": None, "rules": rules}
    tmp = TaxRuleSet(tax_year=rs.tax_year, taxpayer_category=rs.taxpayer_category, version=rs.version,
                     rules=rules, source_reference=data.source_reference, rule_set_id=rs.rule_set_id)
    return check_report(db, tmp, rules) | {"rules": rules}


@router.put("/{rule_set_id}")
def save_draft(rule_set_id: uuid.UUID, data: RuleSetUpdateIn, admin: User = Depends(admin_only),
               db: Session = Depends(get_db)):
    rs = get_rule_set(db, rule_set_id)
    require_status(rs, RuleSetStatus.DRAFT, action="edit")
    errors = apply_update(rs, data)
    if errors:
        db.rollback()
        raise HTTPException(400, " ".join(errors))
    log_event(db, admin.user_id, "TAX_RULES_EDITED", "tax_rule_set", rs.rule_set_id,
              f"Tax Year {rs.tax_year} rules version {rs.version} saved as draft.")
    db.commit()
    return rule_set_out(db, rs, detail=True) | {"check": check_report(db, rs)}


@router.post("/{rule_set_id}/submit")
def submit(rule_set_id: uuid.UUID, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    rs = get_rule_set(db, rule_set_id)
    require_status(rs, RuleSetStatus.DRAFT, action="send")
    rep = check_report(db, rs)
    if not rep["ok"]:
        raise HTTPException(400, "Fix these first: " + " ".join(rep["errors"]))
    rs.status, rs.submitted_by, rs.submitted_at, rs.checker_note = RuleSetStatus.SUBMITTED, admin.user_id, utcnow(), None
    log_event(db, admin.user_id, "TAX_RULES_SUBMITTED", "tax_rule_set", rs.rule_set_id,
              f"Tax Year {rs.tax_year} rules version {rs.version} sent for checking.")
    db.commit()
    return rule_set_out(db, rs, detail=True) | {"check": rep}


class DecisionIn(BaseModel):
    note: str = Field(default="", max_length=1000)
    confirm: bool = False  # "I compared every slab and rate with the official source"


@router.post("/{rule_set_id}/approve")
def approve(rule_set_id: uuid.UUID, data: DecisionIn, user: User = Depends(checker_only), db: Session = Depends(get_db)):
    rs = get_rule_set(db, rule_set_id)
    require_status(rs, RuleSetStatus.SUBMITTED, action="approve")
    if settings.rules_need_second_person and user.user_id in (rs.created_by, rs.submitted_by):
        raise HTTPException(403, "You entered these rules, so a different person must check and approve them "
                                 "(another administrator or a verified tax consultant).")
    if not data.confirm:
        raise HTTPException(400, "Tick the box to confirm you compared every slab and rate with the official source.")
    rep = check_report(db, rs)
    if not rep["ok"]:
        raise HTTPException(400, "These rules no longer pass the checks: " + " ".join(rep["errors"]))
    now = utcnow()
    # the version taxpayers used until now is retired (returns calculated with it keep pointing at it)
    db.execute(update(TaxRuleSet).where(TaxRuleSet.tax_year == rs.tax_year,
                                        TaxRuleSet.taxpayer_category == rs.taxpayer_category,
                                        TaxRuleSet.status == RuleSetStatus.APPROVED,
                                        TaxRuleSet.rule_set_id != rs.rule_set_id)
               .values(status=RuleSetStatus.RETIRED, retired_at=now))
    rs.status, rs.approved_by, rs.approved_at = RuleSetStatus.APPROVED, user.user_id, now
    rs.checker_note = data.note.strip() or None
    log_event(db, user.user_id, "TAX_RULES_APPROVED", "tax_rule_set", rs.rule_set_id,
              f"Tax Year {rs.tax_year} rules version {rs.version} approved by {user.full_name} ({user.role.value}). "
              f"New tax calculations for this year use it from now on.")
    db.commit()
    return rule_set_out(db, rs, detail=True)


@router.post("/{rule_set_id}/send-back")
def send_back(rule_set_id: uuid.UUID, data: DecisionIn, user: User = Depends(checker_only), db: Session = Depends(get_db)):
    rs = get_rule_set(db, rule_set_id)
    require_status(rs, RuleSetStatus.SUBMITTED, action="send back")
    if len(data.note.strip()) < 5:
        raise HTTPException(400, "Write what is wrong, so the administrator knows what to fix.")
    rs.status, rs.checker_note = RuleSetStatus.DRAFT, data.note.strip()
    log_event(db, user.user_id, "TAX_RULES_SENT_BACK", "tax_rule_set", rs.rule_set_id,
              f"Tax Year {rs.tax_year} rules version {rs.version} sent back by {user.full_name}: {rs.checker_note}")
    db.commit()
    return rule_set_out(db, rs, detail=True)


@router.delete("/{rule_set_id}", status_code=204)
def delete_draft(rule_set_id: uuid.UUID, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    rs = get_rule_set(db, rule_set_id)
    require_status(rs, RuleSetStatus.DRAFT, action="delete")
    log_event(db, admin.user_id, "TAX_RULES_DRAFT_DELETED", "tax_rule_set", rs.rule_set_id,
              f"Draft Tax Year {rs.tax_year} rules version {rs.version} deleted.")
    db.delete(rs)
    db.commit()

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import log_event
from ..database import get_db
from ..models import PreparedTaxReturn, ProcessingStatus, TaxYearWorkspace, User, UserRole
from ..schemas import TaxYearOption, WorkspaceIn, WorkspaceOut
from ..security import require_roles
from ..taxyear import allowed_tax_years, current_tax_year, tax_year_label, tax_year_period

router = APIRouter(prefix="/api/workspaces", tags=["Tax-year workspaces"])
taxpayer_only = require_roles(UserRole.TAXPAYER)


def to_out(ws: TaxYearWorkspace, db: Session | None = None) -> WorkspaceOut:
    start, end = tax_year_period(ws.tax_year)
    out = WorkspaceOut.model_validate(ws)
    out.label, out.period_start, out.period_end = tax_year_label(ws.tax_year), start, end
    out.document_count = len(ws.documents)
    out.awaiting_review_count = sum(d.processing_status == ProcessingStatus.AWAITING_REVIEW for d in ws.documents)
    out.reviewed_count = sum(d.processing_status == ProcessingStatus.REVIEWED for d in ws.documents)
    if db is not None:
        r = db.scalar(select(PreparedTaxReturn).where(PreparedTaxReturn.workspace_id == ws.workspace_id)
                      .order_by(PreparedTaxReturn.version_number.desc()))
        if r:
            out.latest_return = {"return_id": str(r.return_id), "version_number": r.version_number,
                                 "return_status": r.return_status.value, "balance_payable": str(r.balance_payable),
                                 "tax_chargeable": str(r.tax_chargeable), "unreconciled_amount": str(r.unreconciled_amount),
                                 "created_at": r.created_at.isoformat()}
    return out


def get_owned_workspace(db: Session, user: User, workspace_id: uuid.UUID) -> TaxYearWorkspace:
    ws = db.get(TaxYearWorkspace, workspace_id)
    if ws is None or user.taxpayer_profile is None or ws.taxpayer_id != user.taxpayer_profile.taxpayer_id:
        raise HTTPException(404, "Tax year workspace not found.")
    return ws


@router.get("/tax-years", response_model=list[TaxYearOption])
def tax_year_options(user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    existing = {w.tax_year for w in user.taxpayer_profile.workspaces}
    cur = current_tax_year()
    return [TaxYearOption(tax_year=y, label=tax_year_label(y), is_current=(y == cur), has_workspace=y in existing)
            for y in allowed_tax_years()]


@router.get("", response_model=list[WorkspaceOut])
def list_workspaces(user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(TaxYearWorkspace)
                      .where(TaxYearWorkspace.taxpayer_id == user.taxpayer_profile.taxpayer_id)
                      .order_by(TaxYearWorkspace.tax_year.desc())).all()
    return [to_out(w, db) for w in rows]


@router.post("", response_model=WorkspaceOut, status_code=201)
def create_workspace(data: WorkspaceIn, user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    if data.tax_year not in allowed_tax_years():
        raise HTTPException(400, f"Tax year {data.tax_year} is not supported yet.")
    tp = user.taxpayer_profile
    if any(w.tax_year == data.tax_year for w in tp.workspaces):
        raise HTTPException(409, f"You already have a workspace for tax year {data.tax_year}.")
    ws = TaxYearWorkspace(taxpayer_id=tp.taxpayer_id, tax_year=data.tax_year)
    db.add(ws)
    db.flush()
    log_event(db, user.user_id, "WORKSPACE_CREATED", "TaxYearWorkspace", ws.workspace_id,
              f"Created workspace for tax year {data.tax_year}")
    db.commit()
    db.refresh(ws)
    return to_out(ws)


@router.get("/{workspace_id}", response_model=WorkspaceOut)
def get_workspace(workspace_id: uuid.UUID, user: User = Depends(taxpayer_only), db: Session = Depends(get_db)):
    return to_out(get_owned_workspace(db, user, workspace_id), db)

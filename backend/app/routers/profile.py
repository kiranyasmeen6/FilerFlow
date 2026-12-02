from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..audit import log_event
from ..database import get_db
from ..models import User, UserRole
from ..schemas import ConsultantProfileIn, MeOut, TaxpayerProfileIn
from ..security import get_current_user

router = APIRouter(prefix="/api/me", tags=["Profile"])


@router.get("", response_model=MeOut)
def me(user: User = Depends(get_current_user)):
    return MeOut(user=user, taxpayer_profile=user.taxpayer_profile, consultant_profile=user.consultant_profile)


@router.put("/taxpayer-profile", response_model=MeOut)
def update_taxpayer_profile(data: TaxpayerProfileIn, user: User = Depends(get_current_user),
                            db: Session = Depends(get_db)):
    if user.role != UserRole.TAXPAYER or user.taxpayer_profile is None:
        raise HTTPException(403, "Only taxpayers have a taxpayer profile.")
    p = user.taxpayer_profile
    if data.full_name:
        user.full_name = " ".join(data.full_name.split())
    p.taxpayer_category = data.taxpayer_category
    p.taxpayer_identification_number = data.taxpayer_identification_number
    p.contact_information = data.contact_information
    p.address = data.address
    log_event(db, user.user_id, "PROFILE_UPDATED", "TaxpayerProfile", p.taxpayer_id, "Taxpayer profile updated")
    db.commit()
    return MeOut(user=user, taxpayer_profile=p)


@router.put("/consultant-profile", response_model=MeOut)
def update_consultant_profile(data: ConsultantProfileIn, user: User = Depends(get_current_user),
                              db: Session = Depends(get_db)):
    if user.role != UserRole.CONSULTANT or user.consultant_profile is None:
        raise HTTPException(403, "Only consultants have a consultant profile.")
    p = user.consultant_profile
    if data.full_name:
        user.full_name = " ".join(data.full_name.split())
    p.professional_information = data.professional_information
    log_event(db, user.user_id, "PROFILE_UPDATED", "ConsultantProfile", p.consultant_id, "Consultant profile updated")
    db.commit()
    return MeOut(user=user, consultant_profile=p)

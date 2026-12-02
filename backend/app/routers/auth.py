import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..audit import log_event
from ..database import get_db
from ..models import AccountStatus, ConsultantProfile, TaxpayerProfile, User, UserRole
from ..schemas import ChangePasswordIn, LoginIn, RegisterIn, TokenOut, UserOut
from ..security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def make_username(db: Session, email: str) -> str:
    base = re.sub(r"[^a-z0-9_.]", "", email.split("@")[0].lower())[:40] or "user"
    candidate, n = base, 1
    while db.scalar(select(User).where(User.username == candidate)):
        n += 1
        candidate = f"{base}{n}"
    return candidate


@router.post("/register", response_model=TokenOut, status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise HTTPException(409, "An account with this email already exists. Please log in.")
    user = User(
        email=email, username=make_username(db, email), full_name=data.full_name,
        password_hash=hash_password(data.password), role=UserRole(data.role),
    )
    db.add(user)
    db.flush()
    if user.role == UserRole.TAXPAYER:
        db.add(TaxpayerProfile(user_id=user.user_id, taxpayer_identification_number=data.cnic))
    else:
        db.add(ConsultantProfile(user_id=user.user_id))
    log_event(db, user.user_id, "USER_REGISTERED", "User", user.user_id, f"Registered as {user.role.value}")
    db.commit()
    token, expires = create_access_token(user)
    return TokenOut(access_token=token, expires_in=expires, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    login_id = data.login.strip().lower()
    user = db.scalar(select(User).where(or_(func.lower(User.email) == login_id, User.username == login_id)))
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Email/username or password is incorrect.")
    if user.account_status != AccountStatus.ACTIVE:
        raise HTTPException(403, "This account has been suspended. Please contact support.")
    log_event(db, user.user_id, "USER_LOGIN", "User", user.user_id, "Logged in")
    db.commit()
    token, expires = create_access_token(user)
    return TokenOut(access_token=token, expires_in=expires, user=UserOut.model_validate(user))


@router.post("/logout", status_code=204)
def logout(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # JWTs are stateless: the browser deletes its token. We record the event for the audit trail.
    log_event(db, user.user_id, "USER_LOGOUT", "User", user.user_id, "Logged out")
    db.commit()


@router.post("/change-password", status_code=204)
def change_password(data: ChangePasswordIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect.")
    RegisterIn.strong_password(data.new_password)
    user.password_hash = hash_password(data.new_password)
    log_event(db, user.user_id, "PASSWORD_CHANGED", "User", user.user_id, "Password changed")
    db.commit()

import hashlib
import logging
import re
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..audit import log_event
from ..database import get_db
from ..config import get_settings
from ..emailer import email_configured, send_email
from ..models import AccountStatus, ConsultantProfile, PasswordResetToken, TaxpayerProfile, User, UserRole, utcnow
from ..schemas import (
    ChangePasswordIn, ForgotPasswordIn, ForgotPasswordOut, LoginIn, RegisterIn, ResetPasswordIn, TokenOut, UserOut,
)
from ..security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
log = logging.getLogger("filerflow.auth")


def check_password_strength(pw: str):
    try:
        RegisterIn.strong_password(pw)
    except ValueError as e:
        raise HTTPException(400, str(e))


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
    check_password_strength(data.new_password)
    user.password_hash = hash_password(data.new_password)
    log_event(db, user.user_id, "PASSWORD_CHANGED", "User", user.user_id, "Password changed")
    db.commit()


# ------------------------------------------------------------------ forgot / reset password (FR-1.5)
GENERIC_RESET_MESSAGE = "If an account exists for this email, a password reset link has been sent. It is valid for {m} minutes."


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@router.post("/forgot-password", response_model=ForgotPasswordOut)
def forgot_password(data: ForgotPasswordIn, db: Session = Depends(get_db)):
    s = get_settings()
    out = ForgotPasswordOut(message=GENERIC_RESET_MESSAGE.format(m=s.password_reset_minutes))
    user = db.scalar(select(User).where(func.lower(User.email) == data.email.lower()))
    if not user or user.account_status != AccountStatus.ACTIVE:
        return out  # same answer either way, so nobody can test which emails are registered

    # only the newest link works
    for old in db.scalars(select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.user_id, PasswordResetToken.used_at.is_(None))):
        old.used_at = utcnow()
    token = secrets.token_urlsafe(32)
    db.add(PasswordResetToken(user_id=user.user_id, token_hash=_hash_token(token),
                              expires_at=utcnow() + timedelta(minutes=s.password_reset_minutes)))
    log_event(db, user.user_id, "PASSWORD_RESET_REQUESTED", "User", user.user_id, "Password reset link created")
    db.commit()

    link = f"{s.frontend_url.rstrip('/')}/reset-password?token={token}"
    if email_configured():
        try:
            send_email(user.email, "Reset your FilerFlow password",
                       f"Assalam o Alaikum {user.full_name},\n\nWe received a request to reset your FilerFlow password.\n"
                       f"Open this link within {s.password_reset_minutes} minutes to choose a new password:\n\n{link}\n\n"
                       "If you did not ask for this, you can ignore this email; your password stays the same.\n\nFilerFlow")
            out.email_sent = True
        except Exception as e:  # email failed: fall back to demo behaviour so the user is not stuck
            log.error("Could not send reset email: %s", e)
    if not out.email_sent:
        log.warning("PASSWORD RESET LINK for %s (demo mode, no email server): %s", user.email, link)
        if s.show_reset_link_in_app:
            out.demo_reset_link = link
    return out


@router.post("/reset-password", status_code=204)
def reset_password(data: ResetPasswordIn, db: Session = Depends(get_db)):
    rec = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == _hash_token(data.token)))
    if rec is None or rec.used_at is not None or rec.expires_at < utcnow():
        raise HTTPException(400, "This reset link is invalid or has expired. Please ask for a new one.")
    check_password_strength(data.new_password)
    user = db.get(User, rec.user_id)
    user.password_hash = hash_password(data.new_password)
    rec.used_at = utcnow()
    log_event(db, user.user_id, "PASSWORD_RESET", "User", user.user_id, "Password reset with emailed link")
    db.commit()

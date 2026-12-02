"""Create (or reset) an Admin account. Admins cannot register from the website.

    python scripts/create_admin.py admin@filerflow.local "Admin Name" "StrongPass123"
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.models import AccountStatus, User, UserRole  # noqa: E402
from app.routers.auth import make_username  # noqa: E402
from app.security import hash_password  # noqa: E402

if len(sys.argv) != 4:
    print(__doc__)
    sys.exit(1)
email, name, password = sys.argv[1].lower(), sys.argv[2], sys.argv[3]
Base.metadata.create_all(bind=engine)
db = SessionLocal()
user = db.scalar(select(User).where(User.email == email))
if user:
    user.password_hash, user.role, user.account_status = hash_password(password), UserRole.ADMIN, AccountStatus.ACTIVE
    print(f"Updated existing user {email} to ADMIN")
else:
    db.add(User(email=email, username=make_username(db, email), full_name=name,
                password_hash=hash_password(password), role=UserRole.ADMIN))
    print(f"Created admin {email}")
db.commit()

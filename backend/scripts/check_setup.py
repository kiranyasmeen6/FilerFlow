"""Check that everything FilerFlow needs is working. Run from the backend folder:

    python scripts/check_setup.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ok = True


def step(name, fn):
    global ok
    try:
        detail = fn()
        print(f"  [OK]   {name}" + (f": {detail}" if detail else ""))
    except Exception as e:
        ok = False
        print(f"  [FAIL] {name}: {e}")


print("FilerFlow setup check\n")
from app.config import get_settings  # noqa: E402

s = get_settings()


def env():
    if not Path(".env").exists():
        raise RuntimeError("backend/.env not found. Copy .env.example to .env and fill it in.")
    if s.jwt_secret in ("", "change-me"):
        raise RuntimeError("JWT_SECRET is not set. Run python scripts/generate_keys.py")


def key():
    from app.crypto import _key, decrypt_bytes, encrypt_bytes
    _key()
    assert decrypt_bytes(encrypt_bytes(b"test", b"x"), b"x") == b"test"
    return "AES-256-GCM round trip works"


def db():
    from sqlalchemy import text
    from app.database import engine
    with engine.connect() as c:
        return c.execute(text("select version()")).scalar().split(",")[0]


def storage():
    from app.storage import get_storage
    st = get_storage()
    st.ensure_ready()
    st.upload("_setup_check/test.bin", b"hello")
    assert st.download("_setup_check/test.bin") == b"hello"
    st.delete("_setup_check/test.bin")
    return f"{s.storage_backend} upload/download/delete works"


def tesseract():
    from app.ocr.reader import tesseract_version
    v = tesseract_version()
    if not v:
        raise RuntimeError("Tesseract not found. Install it and/or set TESSERACT_CMD in .env")
    return v


step(".env file", env)
step("Encryption key", key)
step("PostgreSQL database", db)
step("Document storage", storage)
step("Tesseract OCR", tesseract)
print("\nAll good! Start the API with:  uvicorn app.main:app --reload" if ok else "\nFix the [FAIL] items above, then run this again.")
sys.exit(0 if ok else 1)

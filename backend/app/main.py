import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text, update

from . import models  # noqa: F401  (registers tables)
from .config import get_settings
from .crypto import _key
from .database import Base, SessionLocal, engine
from .models import FinancialDocument, ProcessingStatus
from .ocr.reader import tesseract_version
from .routers import admin, auth, documents, profile, workspaces
from .storage import get_storage

settings = get_settings()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("filerflow")


@asynccontextmanager
async def lifespan(app: FastAPI):
    _key()  # fail fast if the encryption key is missing or wrong
    Base.metadata.create_all(bind=engine)  # creates tables on first run
    with SessionLocal() as db:  # jobs interrupted by a restart can be retried by the user
        db.execute(update(FinancialDocument)
                   .where(FinancialDocument.processing_status.in_([ProcessingStatus.PROCESSING, ProcessingStatus.UPLOADED]))
                   .values(processing_status=ProcessingStatus.FAILED,
                           extraction_summary={"error": "Reading was interrupted because the server restarted. Press Retry."}))
        db.commit()
    try:
        get_storage().ensure_ready()
        log.info("Storage ready (%s)", settings.storage_backend)
    except Exception as e:
        log.error("Storage is NOT ready: %s", e)
    v = tesseract_version()
    log.info("Tesseract OCR: %s", v or "NOT FOUND - scanned documents and photos cannot be read")
    yield


app = FastAPI(title=settings.app_name, version="0.3.0", lifespan=lifespan,
              description="FilerFlow 30% milestone API: accounts, tax-year workspaces, encrypted document vault, OCR.")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


for r in (auth.router, profile.router, workspaces.router, documents.router, admin.router):
    app.include_router(r)


@app.get("/api/health", tags=["Health"])
def health():
    db_ok = True
    try:
        with engine.connect() as c:
            c.execute(text("select 1"))
    except Exception:
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "database": db_ok,
            "storage_backend": settings.storage_backend, "tesseract": tesseract_version()}

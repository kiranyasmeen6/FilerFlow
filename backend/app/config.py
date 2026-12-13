"""Application settings, loaded from environment variables or the .env file."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "FilerFlow API"
    # PostgreSQL connection string, e.g. postgresql+psycopg2://user:pass@localhost:5432/filerflow
    database_url: str = "postgresql+psycopg2://filerflow:filerflow@localhost:5432/filerflow"

    # JWT
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60

    # AES-256 key for document encryption: base64 of 32 random bytes (scripts/generate_keys.py)
    file_encryption_key: str = ""

    # Storage: "supabase" (Supabase Storage) or "local" (encrypted files in ./storage_local)
    storage_backend: str = "supabase"
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_bucket: str = "filerflow-documents"
    local_storage_dir: str = "storage_local"

    # Uploads
    max_upload_mb: int = 10

    # OCR: full path to tesseract.exe on Windows if it is not on PATH
    tesseract_cmd: str = ""
    ocr_max_pdf_pages: int = 20

    # Automatic checking: values read with at least this confidence are accepted without the taxpayer
    # pressing 'Correct'. Lower ones are still used, and the document is listed as 'worth a look'.
    auto_accept_confidence: float = 0.6

    # M4 tax rules: a rule set typed in by one Admin must be approved by a different person (another Admin or a
    # verified tax consultant). Set to false only for a one-person demo, so the same Admin can approve.
    rules_need_second_person: bool = True

    # Tax years
    min_tax_year: int = 2026

    # Password reset ("Forgot password?")
    frontend_url: str = "http://localhost:5173"
    password_reset_minutes: int = 30
    # Email for reset links. Leave SMTP_HOST empty for demo mode (link shown on screen + printed in the terminal).
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    # Show the reset link on screen when email is not configured (local demo only; set false when deployed)
    show_reset_link_in_app: bool = True

    # Comma-separated list of allowed frontend origins (CORS)
    cors_origins: str = "http://localhost:5173,https://localhost:5173,http://127.0.0.1:5173"


@lru_cache
def get_settings() -> Settings:
    return Settings()

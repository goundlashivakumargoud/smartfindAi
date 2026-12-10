"""
Configuration settings for SmartFind AI backend.
Loads environment variables from .env if present and defines safe defaults.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Resolve project directories
BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent

# Load .env from project root or backend directory
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BACKEND_DIR / ".env")


class Config:
    BACKEND_DIR = BACKEND_DIR
    SECRET_KEY = os.getenv("SECRET_KEY", "smartfind-dev-secret-change-in-production")
    HOST = os.getenv("FLASK_HOST", "127.0.0.1")
    PORT = int(os.getenv("FLASK_PORT", "5000"))
    DEBUG = os.getenv("FLASK_DEBUG", "true").lower() == "true"

    # Detect Vercel serverless environment (where only /tmp is writable)
    IS_VERCEL = os.getenv("VERCEL") == "1" or os.getenv("VERCEL_ENV") is not None

    # Database and file uploads
    BUNDLED_UPLOAD_FOLDER = str(BACKEND_DIR / "uploads")
    DATABASE_PATH = os.getenv(
        "DATABASE_PATH",
        "/tmp/smartfind.db" if IS_VERCEL else str(BACKEND_DIR / "database" / "smartfind.db"),
    )
    # PostgreSQL in production (DATABASE_URL=postgresql://...) or local SQLite fallback
    _raw_db_url = os.getenv("DATABASE_URL", "").strip()
    if _raw_db_url.startswith("postgres://"):
        _raw_db_url = _raw_db_url.replace("postgres://", "postgresql://", 1)
    DATABASE_URL = _raw_db_url or f"sqlite:///{DATABASE_PATH}"

    UPLOAD_FOLDER = os.getenv(
        "UPLOAD_FOLDER",
        "/tmp/smartfind_uploads" if IS_VERCEL else BUNDLED_UPLOAD_FOLDER,
    )
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "5"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024

    # Optional Gemini Vision API
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    # Optional SMTP email alerts (if omitted, email alerts are logged locally in email_logs)
    SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER = os.getenv("SMTP_USER", "").strip()
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "").strip()
    SMTP_FROM = os.getenv("SMTP_FROM", "noreply@smartfind.edu").strip()

    # College email domain policy (comma-separated suffixes; empty allows all domains with notice)
    ALLOWED_COLLEGE_DOMAINS = [
        d.strip().lower()
        for d in os.getenv("ALLOWED_COLLEGE_DOMAINS", ".edu,.ac.in,.edu.in").split(",")
        if d.strip()
    ]

    # Token lifetime in seconds (7 days)
    TOKEN_EXPIRY_SECONDS = 7 * 24 * 60 * 60

    # Rate limiting (disable only if explicitly set to false)
    RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"

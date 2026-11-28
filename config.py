import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=False)


def normalize_database_url(value):
    if not value:
        return f"sqlite:///{BASE_DIR / 'instance' / 'sindcon.db'}"
    if value.startswith("postgres://"):
        return value.replace("postgres://", "postgresql+psycopg://", 1)
    if value.startswith("postgresql://"):
        return value.replace("postgresql://", "postgresql+psycopg://", 1)
    return value


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
    SQLALCHEMY_DATABASE_URI = normalize_database_url(os.getenv("DATABASE_URL"))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", str(BASE_DIR / "instance" / "uploads"))
    DOCUMENTS_STORAGE_FOLDER = os.getenv("DOCUMENTS_STORAGE_FOLDER", str(BASE_DIR / "instance" / "documentos"))
    DOCUMENTS_THUMBNAIL_FOLDER = os.getenv("DOCUMENTS_THUMBNAIL_FOLDER", str(BASE_DIR / "instance" / "documentos_thumbs"))
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", 10 * 1024 * 1024))
    PURCHASE_SCRAPER_TIMEOUT = float(os.getenv("PURCHASE_SCRAPER_TIMEOUT", 8))
    PURCHASE_SCRAPER_CACHE_TTL_SECONDS = int(os.getenv("PURCHASE_SCRAPER_CACHE_TTL_SECONDS", 900))
    PURCHASE_SCRAPER_FAILURE_TTL_SECONDS = int(os.getenv("PURCHASE_SCRAPER_FAILURE_TTL_SECONDS", 120))
    PURCHASE_SCRAPER_MIN_INTERVAL_SECONDS = float(os.getenv("PURCHASE_SCRAPER_MIN_INTERVAL_SECONDS", 2))
    # "warn" preserva a compatibilidade com a busca antiga; "block" aplica robots.txt estritamente.
    PURCHASE_SCRAPER_ROBOTS_MODE = os.getenv("PURCHASE_SCRAPER_ROBOTS_MODE", "warn").strip().lower()
    APP_TIMEZONE = os.getenv("APP_TIMEZONE", "America/Sao_Paulo")
    GUEST_CHECKIN_DB_PATH = os.getenv("GUEST_CHECKIN_DB_PATH", str(BASE_DIR / "instance" / "guest_checkin" / "db.json"))
    GUEST_CHECKIN_ADMIN_PASSWORD = os.getenv("GUEST_CHECKIN_ADMIN_PASSWORD", os.getenv("ADMIN_PASSWORD", "admin123"))
    GUEST_CHECKIN_AUTH_TOKEN = os.getenv("GUEST_CHECKIN_AUTH_TOKEN", os.getenv("AUTH_TOKEN", "local-dev-token"))
    CHECKIN_PUBLIC_BASE_URL = os.getenv("CHECKIN_PUBLIC_BASE_URL", "")
    GUEST_CHECKIN_REGISTRATION_URL = os.getenv("GUEST_CHECKIN_REGISTRATION_URL", "http://127.0.0.1:5000/terceiros/convidados/cadastro")
    GUEST_CHECKIN_GATE_URL = os.getenv("GUEST_CHECKIN_GATE_URL", "http://127.0.0.1:5000/terceiros/convidados/cadastro")
    FORCE_HTTPS = os.getenv("FORCE_HTTPS", "1" if os.getenv("FLASK_ENV") == "production" else "0") == "1"
    FACIAL_DATA_KEY = os.getenv("FACIAL_DATA_KEY", "")
    BACKUP_DATABASE_URL = os.getenv("BACKUP_DATABASE_URL", "")
    BACKUP_RETENTION_DAYS = int(os.getenv("BACKUP_RETENTION_DAYS", 7))
    API_TITLE = "SindCON API"
    API_VERSION = "v1"
    OPENAPI_VERSION = "3.0.3"
    OPENAPI_URL_PREFIX = "/api"
    OPENAPI_SWAGGER_UI_PATH = "/docs"
    OPENAPI_SWAGGER_UI_URL = "https://cdn.jsdelivr.net/npm/swagger-ui-dist/"

class TestConfig(BaseConfig):
    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


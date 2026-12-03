import os
import secrets

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")
DATA_DIR = os.path.join(BASE_DIR, "data")
BACKUP_DIR = os.path.join(BASE_DIR, "backups")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")

DB_PATH = os.path.join(DATA_DIR, "brilliant_school.db")
SCHEMA_PATH = os.path.join(BACKEND_DIR, "schema.sql")
SECRET_KEY_PATH = os.path.join(DATA_DIR, ".secret_key")

SCHOOL_INFO = {
    "name": "Brilliant Public School",
    "short_name": "BPS",
    "motto": "Excellence in Knowledge, Character & Leadership",
    "address": "120 Knowledge Avenue, Academic District",
    "phone": "+1 (555) 234-8900",
    "email": "info@brilliantpublicschool.edu",
    "website": "www.brilliantpublicschool.edu",
    "academic_year": "2026-2027",
}

ROLES = (
    "super_admin",
    "school_admin",
    "teacher",
    "student",
    "parent",
    "accountant",
)

ROLE_LABELS = {
    "super_admin": "Super Admin",
    "school_admin": "School Admin",
    "teacher": "Teacher",
    "student": "Student",
    "parent": "Parent",
    "accountant": "Accountant",
}

SESSION_COOKIE_NAME = "bps_session"
SESSION_TTL_SECONDS = 60 * 60 * 24  # 24 hours
DEFAULT_PORT = int(os.environ.get("BPS_PORT", "8080"))
DEFAULT_HOST = os.environ.get("BPS_HOST", "127.0.0.1")


def ensure_directories() -> None:
    """Create required runtime directories if they do not exist."""
    for path in (DATA_DIR, BACKUP_DIR, UPLOAD_DIR):
        os.makedirs(path, exist_ok=True)


def get_secret_key() -> str:
    """Load or generate a persistent cryptographic secret key."""
    ensure_directories()
    env_key = os.environ.get("BPS_SECRET_KEY")
    if env_key:
        return env_key
    if os.path.exists(SECRET_KEY_PATH):
        with open(SECRET_KEY_PATH, "r", encoding="utf-8") as fh:
            key = fh.read().strip()
            if len(key) >= 32:
                return key
    key = secrets.token_hex(32)
    with open(SECRET_KEY_PATH, "w", encoding="utf-8") as fh:
        fh.write(key)
    return key


def calculate_grade(percentage: float, is_absent: bool = False) -> str:
    """Calculate standard academic letter grade from percentage."""
    if is_absent:
        return "AB"
    if percentage >= 90:
        return "A+"
    if percentage >= 80:
        return "A"
    if percentage >= 70:
        return "B+"
    if percentage >= 60:
        return "B"
    if percentage >= 50:
        return "C"
    if percentage >= 33:
        return "D"
    return "F"

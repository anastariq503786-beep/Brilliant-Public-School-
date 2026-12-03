import re
from datetime import datetime
from typing import Any, Dict, Iterable, Optional


class ValidationError(Exception):
    """Raised when input payload fails validation."""

    def __init__(self, message: str, field: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.field = field


def clean_str(value: Any, max_len: int = 500) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if len(text) > max_len:
        return text[:max_len]
    return text


def require_fields(data: Dict[str, Any], fields: Iterable[str]) -> None:
    for field in fields:
        val = data.get(field)
        if val is None or (isinstance(val, str) and not val.strip()):
            label = field.replace("_", " ").title()
            raise ValidationError(f"{label} is required.", field=field)


def validate_date(value: Any, field: str = "date") -> str:
    text = clean_str(value, 20)
    try:
        datetime.strptime(text, "%Y-%m-%d")
        return text
    except ValueError:
        raise ValidationError(f"Invalid {field.replace('_', ' ')} format. Expected YYYY-MM-DD.", field=field)


def validate_email(value: Any, field: str = "email", required: bool = False) -> Optional[str]:
    text = clean_str(value, 150)
    if not text:
        if required:
            raise ValidationError("Email address is required.", field=field)
        return None
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", text):
        raise ValidationError("Please provide a valid email address.", field=field)
    return text


def validate_phone(value: Any, field: str = "phone", required: bool = True) -> Optional[str]:
    text = clean_str(value, 30)
    if not text:
        if required:
            raise ValidationError(f"{field.replace('_', ' ').title()} is required.", field=field)
        return None
    digits = re.sub(r"[^0-9]", "", text)
    if len(digits) < 7:
        raise ValidationError(f"{field.replace('_', ' ').title()} must contain at least 7 digits.", field=field)
    return text


def validate_float(value: Any, field: str = "amount", min_val: float = 0.0, max_val: Optional[float] = None) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field.replace('_', ' ').title()} must be a valid number.", field=field)
    if num < min_val:
        raise ValidationError(f"{field.replace('_', ' ').title()} cannot be less than {min_val}.", field=field)
    if max_val is not None and num > max_val:
        raise ValidationError(f"{field.replace('_', ' ').title()} cannot exceed {max_val}.", field=field)
    return round(num, 2)


def validate_int(value: Any, field: str = "value", min_val: int = 1, max_val: Optional[int] = None) -> int:
    try:
        num = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field.replace('_', ' ').title()} must be an integer.", field=field)
    if num < min_val:
        raise ValidationError(f"{field.replace('_', ' ').title()} must be at least {min_val}.", field=field)
    if max_val is not None and num > max_val:
        raise ValidationError(f"{field.replace('_', ' ').title()} cannot exceed {max_val}.", field=field)
    return num

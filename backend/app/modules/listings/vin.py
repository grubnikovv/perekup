import re

from app.core.security import pii_hmac

_VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")
_CYR_TO_LAT = str.maketrans("АВЕКМНОРСТУХ", "ABEKMHOPCTYX")


def normalize_vin(raw: str | None) -> str | None:
    """17 chars, Latin, no I/O/Q. Cyrillic look-alikes typed by people are converted."""
    if not raw:
        return None
    v = re.sub(r"[\s\-]", "", raw.upper().translate(_CYR_TO_LAT))
    return v if _VIN_RE.match(v) else None


def normalize_frame(raw: str | None) -> str | None:
    """Japanese/right-hand-drive body number, e.g. "NZE141-6123456"."""
    if not raw:
        return None
    v = re.sub(r"\s", "", raw.upper().translate(_CYR_TO_LAT))
    return v if re.match(r"^[A-Z0-9]{2,8}-?\d{5,8}$", v) else None


def mask(identifier: str) -> str:
    return identifier[:5] + "*" * (len(identifier) - 9) + identifier[-4:] if len(identifier) > 9 else identifier


def identifier_hash(kind: str, value: str) -> str:
    return pii_hmac(f"{kind}:{value}")

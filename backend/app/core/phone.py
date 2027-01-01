"""Indian mobile number normalization and validation helpers."""
import re


def normalize_mobile(raw: str | None) -> str:
    """Normalizes +91 / 0 / spaced / hyphenated Indian mobile numbers to canonical 10 digits.

    Returns empty string if input is empty.
    """
    if not raw:
        return ""
    digits = re.sub(r"\D+", "", raw)
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits


def is_valid_indian_mobile(raw: str | None) -> bool:
    norm = normalize_mobile(raw)
    return len(norm) == 10 and norm[0] in ("6", "7", "8", "9")

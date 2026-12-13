from datetime import date


class WarrantyError(Exception):
    """A problem the user can fix. The message is shown on screen."""


def require(value, label):
    """Return the stripped value, or raise if it is empty."""
    value = (value or "").strip()
    if not value:
        raise WarrantyError(f"{label} cannot be empty.")
    return value


def parse_purchase_date(text):
    """Accept a valid ISO date that is not in the future."""
    text = (text or "").strip()
    if not text:
        raise WarrantyError("Purchase date cannot be empty.")

    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        raise WarrantyError("Invalid date. Use YYYY-MM-DD format.")

    if parsed > date.today():
        raise WarrantyError("Purchase date cannot be in the future.")
    return parsed


def parse_positive_integer(text, label):
    """Accept a whole number greater than zero."""
    try:
        number = int((text or "").strip())
    except ValueError:
        raise WarrantyError(f"{label} must be a whole number.")

    if number <= 0:
        raise WarrantyError(f"{label} must be greater than zero.")
    return number


def pretty_date(iso_text):
    """Turn 2026-12-07 into 07 Dec 2026 for display."""
    try:
        return date.fromisoformat(iso_text).strftime("%d %b %Y")
    except (TypeError, ValueError):
        return iso_text or "-"
    """Turn 2026-12-07 into 07 Dec 2026 for display."""
    try:
        return date.fromisoformat(iso_text).strftime("%d %b %Y")
    except (TypeError, ValueError):
        return iso_text or "-"

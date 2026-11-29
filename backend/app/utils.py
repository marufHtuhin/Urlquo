"""Shared helpers: short-code generation, URL validation, UA parsing."""
from __future__ import annotations

import re
import secrets
import string
from urllib.parse import urlparse

ALIAS_RE = re.compile(r"^[a-zA-Z0-9-_]{3,30}$")
_CODE_ALPHABET = string.ascii_letters + string.digits


def generate_code(length: int = 6) -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(length))


def is_valid_alias(alias: str) -> bool:
    return bool(ALIAS_RE.match(alias))


def is_valid_url(url: str) -> bool:
    if not url or len(url) > 2048:
        return False
    try:
        parsed = urlparse(url)
    except Exception:
        return False
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def parse_user_agent(ua: str | None) -> dict[str, str]:
    """Simple UA parsing. Country is always 'Unknown' (no geo DB available)."""
    ua = ua or ""
    low = ua.lower()

    if "ipad" in low or ("tablet" in low and "mobile" not in low):
        device = "Tablet"
    elif "mobile" in low or "iphone" in low or "android" in low and "mobile" in low:
        device = "Mobile"
    elif "android" in low:
        # Android without 'mobile' is usually a tablet
        device = "Tablet"
    else:
        device = "Desktop"

    if "edg" in low:
        browser = "Edge"
    elif "chrome" in low and "chromium" not in low:
        browser = "Chrome"
    elif "firefox" in low:
        browser = "Firefox"
    elif "safari" in low and "chrome" not in low:
        browser = "Safari"
    else:
        browser = "Other"

    if "windows" in low:
        os_name = "Windows"
    elif "iphone" in low or "ipad" in low or "ios" in low:
        os_name = "iOS"
    elif "mac os" in low or "macintosh" in low:
        os_name = "macOS"
    elif "android" in low:
        os_name = "Android"
    elif "linux" in low:
        os_name = "Linux"
    else:
        os_name = "Other"

    return {"device": device, "browser": browser, "os": os_name, "country": "Unknown"}

"""Ephemeral Netscape cookie files supplied by the browser extension."""

import os
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from .config import DATA_DIR


COOKIE_DIR = DATA_DIR / "extension-cookies"


def create_cookie_file(url: str, cookies: list[dict]) -> Path | None:
    """Write cookies for one page to a private file accepted by yt-dlp."""
    if not cookies:
        return None
    if len(cookies) > 500:
        raise ValueError("Too many page cookies.")
    host = (urlparse(url).hostname or "").lower()
    if not host:
        raise ValueError("Invalid page URL.")
    lines = ["# Netscape HTTP Cookie File", "# Temporary MediaDock extension session"]
    total = 0
    for cookie in cookies:
        domain = str(cookie.get("domain") or "").lower().lstrip(".")
        name = str(cookie.get("name") or "")
        value = str(cookie.get("value") or "")
        path = str(cookie.get("path") or "/")
        if not domain or not (host == domain or host.endswith("." + domain)):
            raise ValueError("Cookie domain does not match the page.")
        if not name or not path.startswith("/") or any("\t" in field or "\r" in field or "\n" in field
                                                       for field in (domain, name, value, path)):
            raise ValueError("Invalid page cookie.")
        total += sum(len(field) for field in (domain, name, value, path))
        if total > 256_000:
            raise ValueError("Page cookies are too large.")
        dotted = str(cookie.get("domain") or "").startswith(".")
        domain_field = ("." if dotted else "") + domain
        if cookie.get("http_only"):
            domain_field = "#HttpOnly_" + domain_field
        expiry = cookie.get("expiration_date")
        try:
            expires = max(0, int(expiry)) if expiry is not None else 0
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Invalid cookie expiry.") from exc
        lines.append("\t".join((domain_field, "TRUE" if dotted else "FALSE", path,
                                "TRUE" if cookie.get("secure") else "FALSE", str(expires), name, value)))
    COOKIE_DIR.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        COOKIE_DIR.chmod(0o700)
    descriptor, name = tempfile.mkstemp(prefix="session-", suffix=".txt", dir=COOKIE_DIR)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as output:
            output.write("\n".join(lines) + "\n")
        if os.name != "nt":
            Path(name).chmod(0o600)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise
    return Path(name)

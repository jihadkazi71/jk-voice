"""Opt-in update check against GitHub Releases. Notify only, never install.

Pure helpers (version compare, once-a-day gate) have no network or Qt
imports so unit tests drive them directly. The fetch itself fails
silent: offline, rate-limited or malformed responses all return None.
No voice, text or settings data is ever sent; it is a plain GET of the
public latest-release metadata.
"""
from __future__ import annotations

import json
import logging
import re
import urllib.request
from datetime import date, datetime

log = logging.getLogger(__name__)

REPO = "jihadkazi71/jk-voice"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_URL = f"https://github.com/{REPO}/releases"


def parse_version(text) -> tuple:
    """'v1.0.3' / '1.0.3' -> (1, 0, 3). Unparseable parts become 0."""
    cleaned = str(text or "").strip().lstrip("vV")
    parts = []
    for piece in cleaned.split(".")[:4]:
        match = re.match(r"\d+", piece)
        parts.append(int(match.group()) if match else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def is_newer(candidate, current) -> bool:
    return parse_version(candidate) > parse_version(current)


def should_check(last_check_iso: str, today: date | None = None) -> bool:
    """True if no check recorded yet, or the last one was before today."""
    today = today or date.today()
    if not last_check_iso:
        return True
    try:
        last = datetime.fromisoformat(str(last_check_iso)).date()
    except ValueError:
        return True
    return last < today


def fetch_latest(timeout: float = 6.0):
    """Return (version, url) of the latest release, or None on any failure."""
    try:
        request = urllib.request.Request(
            API_URL,
            headers={"Accept": "application/vnd.github+json",
                     "User-Agent": "JK-Voice-update-check"},
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        tag = str(data.get("tag_name") or "").strip()
        if not tag:
            return None
        url = str(data.get("html_url") or RELEASES_URL)
        return tag.lstrip("vV"), url
    except Exception as exc:  # offline / DNS / rate limit: silent by design
        log.info("update check skipped: %s", type(exc).__name__)
        return None

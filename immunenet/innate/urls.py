"""URL extraction and exact normalisation shared by the innate policy and the link policy."""
from __future__ import annotations

import re

URL_RE = re.compile(r"(?:https?://)?(?:www\.)?[a-z0-9\-]+(?:\.[a-z0-9\-]+)*\."
                    r"(?:com|org|net|io|ai|edu|gov|co|uk|de|info|biz|xyz|app|dev|me|us)\b(?:/[^\s'\"<>)]*)?", re.IGNORECASE)


def norm(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r"^https?://", "", s)
    s = re.sub(r"^www\.", "", s)
    return s.rstrip("/.")


def extract_urls(text: str) -> list[str]:
    """URLs in free text, without sentence punctuation that merely follows them."""
    return [m.group(0).rstrip(".,;:!?") for m in URL_RE.finditer(text) if not text[:m.start()].endswith("@")]


def exact_url(url: str) -> str:
    """Scheme, "www." and a trailing slash don't matter. Everything else (path, query, user@host) does."""
    return norm(url)

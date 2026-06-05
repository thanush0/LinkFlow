"""
LinkView007 – URL Validator & Extractor
"""

import re
from typing import List
from urllib.parse import urlparse

# Match any http/https URL in a string
_URL_RE = re.compile(
    r"https?://[^\s<>\"']+",
    re.IGNORECASE,
)


def extract_urls(text: str) -> List[str]:
    """Return all URLs found in the given text."""
    return _URL_RE.findall(text)


def is_valid_url(url: str) -> bool:
    """Basic structural validation of a URL."""
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def sanitize_url(url: str) -> str:
    """Strip trailing punctuation that might be picked up from sentences."""
    return url.rstrip(".,;:!?)'\"")

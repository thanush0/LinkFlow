"""
YouTube / yt-dlp helper utilities.
Shared option building for metadata extraction and downloads.
"""

from __future__ import annotations

import re
from typing import Any, Dict

from config import config

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def build_ytdlp_options(*, download: bool) -> Dict[str, Any]:
    """Build yt-dlp options with optional cookie support."""
    opts: Dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
    }
    if download:
        opts.update(
            {
                "format": "bestvideo+bestaudio/best",
                "merge_output_format": "mp4",
                "retries": 3,
                "fragment_retries": 3,
                "ignoreerrors": False,
            }
        )
    else:
        opts["skip_download"] = True

    _apply_cookie_options(opts)
    return opts


def _apply_cookie_options(opts: Dict[str, Any]) -> None:
    """Inject cookies from browser or file when configured."""
    if config.YOUTUBE_COOKIES_FILE.strip():
        opts["cookiefile"] = config.YOUTUBE_COOKIES_FILE.strip()
    elif config.YOUTUBE_COOKIES_FROM_BROWSER.strip():
        opts["cookiesfrombrowser"] = config.YOUTUBE_COOKIES_FROM_BROWSER.strip()


def sanitize_yt_dlp_error(message: str) -> str:
    """Remove ANSI color codes from yt-dlp errors."""
    return _ANSI_RE.sub("", message).strip()


def youtube_cookie_help_message() -> str:
    """User-facing setup hint for YouTube bot-check failures."""
    return (
        "YouTube is asking for browser cookies. Set one of these and restart the bot:\n"
        "- `YOUTUBE_COOKIES_FROM_BROWSER=edge` (or `chrome`)\n"
        "- `YOUTUBE_COOKIES_FILE=C:\\path\\to\\cookies.txt`"
    )

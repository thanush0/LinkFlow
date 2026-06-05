"""
YouTube Provider
Handles public YouTube video links.
Uses yt-dlp to extract metadata and a downloadable media URL when available.
For full-quality downloads, the downloader can fall back to yt-dlp-based
local downloading using the original YouTube URL.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Optional
from urllib.parse import urlparse

from models import VideoInfo
from providers import BaseProvider, ProviderError
from services.youtube_support import (
    build_ytdlp_options,
    sanitize_yt_dlp_error,
    youtube_cookie_help_message,
)

logger = logging.getLogger(__name__)

_YT_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}


class YouTubeProvider(BaseProvider):
    name = "YouTube"

    def can_handle(self, url: str) -> bool:
        parsed = urlparse(url)
        host = parsed.netloc.lower().split(":", 1)[0]
        return host in _YT_HOSTS or host.endswith(".youtube.com") or host.endswith(".youtu.be")

    async def extract(self, url: str) -> VideoInfo:
        info = await asyncio.to_thread(self._extract_sync, url)
        return info

    def _extract_sync(self, url: str) -> VideoInfo:
        try:
            from yt_dlp import YoutubeDL  # type: ignore
        except ImportError:
            raise ProviderError("yt-dlp is not installed. Add yt-dlp to requirements.txt.")

        ydl_opts = build_ytdlp_options(download=False)

        try:
            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
        except ProviderError:
            raise
        except Exception as exc:
            message = sanitize_yt_dlp_error(str(exc))
            logger.error("YouTube extraction failed: %s", message)
            if "sign in to confirm you're not a bot" in message.lower():
                raise ProviderError(
                    "Could not extract YouTube video info: "
                    f"{message}\n{youtube_cookie_help_message()}"
                )
            raise ProviderError(f"Could not extract YouTube video info: {message}")

        formats = info.get("formats") or []
        selected = self._select_format(formats)
        if not selected:
            raise ProviderError("YouTube did not expose a downloadable format.")

        title = info.get("title") or info.get("id") or "youtube_video"
        filename = self._build_filename(title, selected.get("ext") or "mp4")
        size_bytes = self._safe_int(
            selected.get("filesize")
            or selected.get("filesize_approx")
            or info.get("filesize")
            or info.get("filesize_approx")
        )

        return VideoInfo(
            title=title,
            filename=filename,
            size=self._format_size(size_bytes),
            size_bytes=size_bytes,
            direct_url=selected.get("url") or info.get("webpage_url") or url,
            provider=self.name,
            thumbnail=info.get("thumbnail"),
            mime_type=selected.get("mime_type"),
            url=url,
        )

    @staticmethod
    def _select_format(formats: list[dict]) -> dict | None:
        candidates = [
            fmt
            for fmt in formats
            if fmt.get("url")
            and fmt.get("vcodec") not in (None, "none")
            and fmt.get("acodec") not in (None, "none")
        ]
        if not candidates:
            candidates = [fmt for fmt in formats if fmt.get("url")]
        if not candidates:
            return None

        def sort_key(fmt: dict) -> tuple:
            return (
                1 if fmt.get("ext") == "mp4" else 0,
                int(fmt.get("height") or 0),
                int(fmt.get("tbr") or 0),
                int(fmt.get("filesize") or fmt.get("filesize_approx") or 0),
            )

        return max(candidates, key=sort_key)

    @staticmethod
    def _build_filename(title: str, ext: str) -> str:
        safe_title = re.sub(r'[\\/:*?"<>|]+', "_", title).strip(" .")
        return f"{safe_title or 'youtube_video'}.{ext}"

    @staticmethod
    def _safe_int(value: object) -> Optional[int]:
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

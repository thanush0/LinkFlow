"""
LinkView007 – Data Models
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class VideoInfo:
    """Normalised video / file info returned by every provider."""
    title: str
    filename: str
    size: str                  # human-readable, e.g. "120 MB"
    direct_url: str
    provider: str
    thumbnail: Optional[str] = None
    mime_type: Optional[str] = None
    size_bytes: Optional[int] = None
    url: Optional[str] = None  # original URL

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "filename": self.filename,
            "size": self.size,
            "direct_url": self.direct_url,
            "provider": self.provider,
            "thumbnail": self.thumbnail,
            "mime_type": self.mime_type,
            "size_bytes": self.size_bytes,
            "url": self.url,
        }


@dataclass
class DownloadResult:
    """Result of a file download operation."""
    success: bool
    file_path: Optional[str] = None
    error: Optional[str] = None
    file_id: Optional[str] = None   # Telegram file_id if uploaded

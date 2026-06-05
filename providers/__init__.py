"""
LinkView007 – Provider Registry
Defines BaseProvider and auto-discovers all provider implementations.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import List, Optional

import aiohttp

from models import VideoInfo

logger = logging.getLogger(__name__)


class ProviderError(Exception):
    """Raised when a provider cannot extract the requested URL."""


class BaseProvider(ABC):
    """Abstract base class every provider must implement."""

    name: str = "Unknown"

    @abstractmethod
    def can_handle(self, url: str) -> bool:
        """Return True if this provider recognises the URL."""

    @abstractmethod
    async def extract(self, url: str) -> VideoInfo:
        """Extract and return VideoInfo for the given URL."""

    # ── Shared helpers ────────────────────────────────────────────────────────

    @staticmethod
    def _format_size(size_bytes: Optional[int]) -> str:
        if not size_bytes:
            return "Unknown"
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if size_bytes < 1024:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024
        return f"{size_bytes:.1f} PB"

    async def _get_text(self, url: str, **kwargs) -> str:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                timeout=aiohttp.ClientTimeout(total=20),
                headers={"User-Agent": "Mozilla/5.0 (compatible; LinkView007/1.0)"},
                **kwargs,
            ) as resp:
                resp.raise_for_status()
                return await resp.text()

    async def _get_json(self, url: str, **kwargs) -> dict:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                timeout=aiohttp.ClientTimeout(total=20),
                headers={"User-Agent": "Mozilla/5.0 (compatible; LinkView007/1.0)"},
                **kwargs,
            ) as resp:
                resp.raise_for_status()
                return await resp.json(content_type=None)


# ── Provider registry ─────────────────────────────────────────────────────────

def _load_providers() -> List[BaseProvider]:
    """Import and instantiate all providers."""
    from providers.google_drive import GoogleDriveProvider
    from providers.dropbox import DropboxProvider
    from providers.onedrive import OneDriveProvider
    from providers.mediafire import MediaFireProvider
    from providers.mega import MegaProvider
    from providers.youtube import YouTubeProvider
    from providers.terabox import TeraBoxProvider
    from providers.pcloud import PCloudProvider
    from providers.sendgb import SendGBProvider
    from providers.wetransfer import WeTransferProvider
    from providers.diskwala import DiskwalaProvider

    return [
        GoogleDriveProvider(),
        DropboxProvider(),
        OneDriveProvider(),
        MediaFireProvider(),
        MegaProvider(),
        YouTubeProvider(),
        TeraBoxProvider(),
        PCloudProvider(),
        SendGBProvider(),
        WeTransferProvider(),
        DiskwalaProvider(),
    ]


_providers: List[BaseProvider] = []


def get_providers() -> List[BaseProvider]:
    global _providers
    if not _providers:
        _providers = _load_providers()
    return _providers


def find_provider(url: str) -> Optional[BaseProvider]:
    """Return the first provider that can handle the URL, or None."""
    for provider in get_providers():
        if provider.can_handle(url):
            logger.debug("Provider matched: %s for %s", provider.name, url)
            return provider
    return None

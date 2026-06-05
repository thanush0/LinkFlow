"""
LinkView007 – Extractor Service
Orchestrates provider detection and extraction.
"""

import logging
from typing import Optional

from providers import find_provider, ProviderError
from models import VideoInfo
from database import db

logger = logging.getLogger(__name__)


class ExtractorService:
    """Wraps provider detection + extraction with caching."""

    async def extract(self, url: str, user_id: int) -> Optional[VideoInfo]:
        """
        Extract video info for a URL.
        Returns VideoInfo or raises ProviderError / ValueError.
        """
        # Check cache first
        cached = await db.get_cached_video(url)
        if cached:
            logger.info("Cache hit for %s", url)
            await db.log_request(user_id, url, cached.get("provider"), "cache_hit")
            return VideoInfo(
                title=cached.get("title", ""),
                filename=cached.get("filename", ""),
                size=cached.get("size", "Unknown"),
                direct_url=cached.get("direct_url", ""),
                provider=cached.get("provider", ""),
                thumbnail=cached.get("thumbnail"),
                url=url,
                # Re-attach file_id so downloader can reuse it
            )

        provider = find_provider(url)
        if not provider:
            logger.debug("No provider matched URL: %s", url)
            raise ValueError(
                "No provider supports this URL.\n"
                "Supported: Google Drive, Dropbox, OneDrive, MediaFire, "
                "MEGA, YouTube, TeraBox, pCloud, SendGB, WeTransfer, DiskWala."
            )

        logger.debug("Provider matched for URL %s: %s", url, provider.name)
        try:
            info = await provider.extract(url)
        except ProviderError:
            raise
        except Exception as exc:
            logger.error("Extraction error [%s]: %s", provider.name, exc)
            raise ProviderError(f"Unexpected error during extraction: {exc}")

        # Save to cache
        await db.save_video({
            "url": url,
            "provider": info.provider,
            "title": info.title,
            "filename": info.filename,
            "size": info.size,
            "direct_url": info.direct_url,
            "thumbnail": info.thumbnail,
            "telegram_file_id": None,
        })
        await db.log_request(user_id, url, info.provider, "success")

        return info


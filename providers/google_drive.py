"""
Google Drive Provider
Handles publicly shared Google Drive file/folder links.
Only processes files shared with "Anyone with the link" permission.
Uses the public export/download API – no authentication required for public files.
"""

import re
import logging
from typing import Optional

import aiohttp

from providers import BaseProvider, ProviderError
from models import VideoInfo

logger = logging.getLogger(__name__)

# Matches drive.google.com/file/d/<ID>/... and /open?id=<ID> variants
_FILE_RE = re.compile(
    r"drive\.google\.com/(?:file/d/|open\?id=|uc\?.*?id=)([A-Za-z0-9_-]{20,})"
)


class GoogleDriveProvider(BaseProvider):
    name = "Google Drive"

    def can_handle(self, url: str) -> bool:
        return bool(_FILE_RE.search(url))

    async def extract(self, url: str) -> VideoInfo:
        file_id = self._extract_id(url)
        if not file_id:
            raise ProviderError("Could not extract Google Drive file ID.")

        # Public metadata endpoint (no key needed for public files)
        meta_url = f"https://drive.google.com/uc?id={file_id}&export=download"
        direct_url = meta_url  # will follow redirects on download

        # Fetch the confirmation page to get filename & size
        title, filename, size_bytes = await self._fetch_metadata(file_id)

        return VideoInfo(
            title=title,
            filename=filename,
            size=self._format_size(size_bytes),
            size_bytes=size_bytes,
            direct_url=direct_url,
            provider=self.name,
            url=url,
        )

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _extract_id(self, url: str) -> Optional[str]:
        m = _FILE_RE.search(url)
        return m.group(1) if m else None

    async def _fetch_metadata(self, file_id: str):
        """
        Hit the drive download page to read the filename from the
        Content-Disposition header of the HEAD response.
        Falls back gracefully if the file is not publicly accessible.
        """
        download_url = f"https://drive.google.com/uc?id={file_id}&export=download"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.head(
                    download_url,
                    allow_redirects=True,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as resp:
                    if resp.status == 200:
                        cd = resp.headers.get("Content-Disposition", "")
                        size_bytes = int(resp.headers.get("Content-Length", 0)) or None
                        filename = self._parse_filename(cd) or f"gdrive_{file_id}"
                        title = filename.rsplit(".", 1)[0]
                        return title, filename, size_bytes
                    elif resp.status in (401, 403):
                        raise ProviderError(
                            "This Google Drive file is not publicly accessible. "
                            "Please set sharing to 'Anyone with the link'."
                        )
        except ProviderError:
            raise
        except Exception as exc:
            logger.warning("Google Drive metadata fetch failed: %s", exc)

        return f"gdrive_{file_id}", f"gdrive_{file_id}", None

    @staticmethod
    def _parse_filename(cd: str) -> Optional[str]:
        """Extract filename from Content-Disposition header."""
        m = re.search(r'filename\*=UTF-8\'\'(.+)', cd)
        if m:
            from urllib.parse import unquote
            return unquote(m.group(1))
        m = re.search(r'filename="?([^";]+)"?', cd)
        return m.group(1).strip() if m else None

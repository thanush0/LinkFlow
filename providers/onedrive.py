"""
OneDrive / SharePoint Provider
Handles public OneDrive share links.
Converts share URLs to direct download links using Microsoft's documented
API: https://learn.microsoft.com/en-us/onedrive/developer/rest-api/api/shares_get
"""

import re
import base64
import logging

import aiohttp

from providers import BaseProvider, ProviderError
from models import VideoInfo

logger = logging.getLogger(__name__)

_OD_RE = re.compile(
    r"(?:onedrive\.live\.com|1drv\.ms|sharepoint\.com)"
)


class OneDriveProvider(BaseProvider):
    name = "OneDrive"

    def can_handle(self, url: str) -> bool:
        return bool(_OD_RE.search(url))

    async def extract(self, url: str) -> VideoInfo:
        # Resolve short-links first (1drv.ms)
        resolved = await self._resolve_url(url)
        direct_url = self._make_download_url(resolved)

        title, filename, size_bytes = await self._fetch_metadata(direct_url, resolved)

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

    async def _resolve_url(self, url: str) -> str:
        """Follow redirects to get the canonical OneDrive URL."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.head(url, allow_redirects=True,
                                        timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    return str(resp.url)
        except Exception:
            return url

    @staticmethod
    def _make_download_url(share_url: str) -> str:
        """
        Convert a OneDrive share URL to a direct download URL.
        Official method: base64-encode the URL and use the /shares endpoint.
        https://learn.microsoft.com/en-us/onedrive/developer/rest-api/api/shares_get
        """
        encoded = base64.b64encode(share_url.encode()).decode().rstrip("=")
        encoded = encoded.replace("+", "-").replace("/", "_")
        share_token = f"u!{encoded}"
        return f"https://api.onedrive.com/v1.0/shares/{share_token}/root/content"

    async def _fetch_metadata(self, direct_url: str, original_url: str):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.head(
                    direct_url, allow_redirects=True,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as resp:
                    if resp.status in (401, 403):
                        raise ProviderError(
                            "This OneDrive file requires sign-in or is not publicly shared."
                        )
                    cd = resp.headers.get("Content-Disposition", "")
                    size_bytes = int(resp.headers.get("Content-Length", 0)) or None
                    filename = self._parse_filename(cd, original_url)
                    title = filename.rsplit(".", 1)[0]
                    return title, filename, size_bytes
        except ProviderError:
            raise
        except Exception as exc:
            logger.warning("OneDrive metadata fetch failed: %s", exc)
            return "OneDrive File", "onedrive_file", None

    @staticmethod
    def _parse_filename(cd: str, fallback_url: str) -> str:
        m = re.search(r'filename\*=UTF-8\'\'(.+)', cd)
        if m:
            from urllib.parse import unquote
            return unquote(m.group(1))
        m = re.search(r'filename="?([^";]+)"?', cd)
        if m:
            return m.group(1).strip()
        return fallback_url.split("/")[-1].split("?")[0] or "onedrive_file"

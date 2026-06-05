"""
Dropbox Provider
Handles publicly shared Dropbox links.
Converts share links to direct download URLs using Dropbox's documented
URL convention (replace ?dl=0 with ?dl=1).
No authentication required for public links.
"""

import re
import logging
from urllib.parse import urlparse, urlencode, parse_qs, urlunparse

import aiohttp

from providers import BaseProvider, ProviderError
from models import VideoInfo

logger = logging.getLogger(__name__)

_DROPBOX_RE = re.compile(r"(?:www\.)?dropbox\.com/(?:s|sh|scl)/")


class DropboxProvider(BaseProvider):
    name = "Dropbox"

    def can_handle(self, url: str) -> bool:
        return bool(_DROPBOX_RE.search(url))

    async def extract(self, url: str) -> VideoInfo:
        direct_url = self._make_direct_url(url)

        title, filename, size_bytes = await self._fetch_metadata(direct_url)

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

    @staticmethod
    def _make_direct_url(url: str) -> str:
        """
        Convert a Dropbox share link to a direct download link.
        Official documented approach: set dl=1.
        """
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        qs["dl"] = ["1"]
        qs.pop("rlkey", None)   # keep rlkey if present for folder links
        new_query = "&".join(f"{k}={v[0]}" for k, v in qs.items())
        return urlunparse(parsed._replace(query=new_query))

    async def _fetch_metadata(self, direct_url: str):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.head(
                    direct_url,
                    allow_redirects=True,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as resp:
                    if resp.status in (401, 403):
                        raise ProviderError(
                            "This Dropbox file is not publicly accessible. "
                            "Please set link to 'Anyone with the link'."
                        )
                    cd = resp.headers.get("Content-Disposition", "")
                    size_bytes = int(resp.headers.get("Content-Length", 0)) or None
                    filename = self._parse_filename(cd, direct_url)
                    title = filename.rsplit(".", 1)[0]
                    return title, filename, size_bytes
        except ProviderError:
            raise
        except Exception as exc:
            logger.warning("Dropbox metadata fetch failed: %s", exc)
            filename = direct_url.split("/")[-1].split("?")[0] or "dropbox_file"
            return filename.rsplit(".", 1)[0], filename, None

    @staticmethod
    def _parse_filename(cd: str, fallback_url: str) -> str:
        m = re.search(r'filename\*=UTF-8\'\'(.+)', cd)
        if m:
            from urllib.parse import unquote
            return unquote(m.group(1))
        m = re.search(r'filename="?([^";]+)"?', cd)
        if m:
            return m.group(1).strip()
        return fallback_url.split("/")[-1].split("?")[0] or "dropbox_file"

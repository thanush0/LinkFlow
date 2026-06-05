"""
pCloud Provider
Handles public pCloud share links.
Uses the official pCloud public API to retrieve file metadata and direct links.
https://docs.pcloud.com/methods/public_links/
"""

import re
import logging

import aiohttp

from providers import BaseProvider, ProviderError
from models import VideoInfo

logger = logging.getLogger(__name__)

_PC_RE = re.compile(r"(?:p?cloud\.link|pcloud\.com/publink/show\?code=)")


class PCloudProvider(BaseProvider):
    name = "pCloud"

    def can_handle(self, url: str) -> bool:
        return bool(_PC_RE.search(url))

    async def extract(self, url: str) -> VideoInfo:
        code = self._extract_code(url)
        if not code:
            raise ProviderError("Could not extract pCloud share code.")

        # Official API endpoint
        api_url = f"https://api.pcloud.com/getpublinklinkmetadata?code={code}"
        try:
            data = await self._get_json(api_url)
        except Exception as exc:
            raise ProviderError(f"pCloud API request failed: {exc}")

        if data.get("result") != 0:
            raise ProviderError(
                f"pCloud returned error {data.get('result')}: {data.get('error', 'Unknown')}. "
                "The link may be private or expired."
            )

        metadata = data.get("metadata", {})
        filename = metadata.get("name", "pcloud_file")
        size_bytes = metadata.get("size")
        title = filename.rsplit(".", 1)[0]

        # Build download link using the file code
        file_code = data.get("code", code)
        direct_url = f"https://api.pcloud.com/getpublinkdownload?code={file_code}"

        # Resolve actual download URL
        try:
            dl_data = await self._get_json(direct_url)
            hosts = dl_data.get("hosts", [])
            path = dl_data.get("path", "")
            if hosts and path:
                direct_url = f"https://{hosts[0]}{path}"
        except Exception as exc:
            logger.warning("pCloud direct URL resolution failed: %s", exc)

        return VideoInfo(
            title=title,
            filename=filename,
            size=self._format_size(size_bytes),
            size_bytes=size_bytes,
            direct_url=direct_url,
            provider=self.name,
            url=url,
        )

    @staticmethod
    def _extract_code(url: str) -> str | None:
        # Query-param: publink/show?code=<code>  (try this first — most specific)
        m = re.search(r"[?&]code=([A-Za-z0-9]+)", url)
        if m:
            return m.group(1)
        # Path-based: pcloud.link/<code>  (code is the last path segment, no slash after)
        m = re.search(r"p?cloud\.link/([A-Za-z0-9]+)$", url.split("?")[0])
        return m.group(1) if m else None

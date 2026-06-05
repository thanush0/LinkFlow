"""
MediaFire Provider
Handles public MediaFire file links.
Scrapes the public download page to extract the direct download URL.
Only processes publicly accessible files (no account-locked files).
"""

import re
import logging

import aiohttp
from bs4 import BeautifulSoup

from providers import BaseProvider, ProviderError
from models import VideoInfo

logger = logging.getLogger(__name__)

_MF_RE = re.compile(r"mediafire\.com/(?:file|download)/")


class MediaFireProvider(BaseProvider):
    name = "MediaFire"

    def can_handle(self, url: str) -> bool:
        return bool(_MF_RE.search(url))

    async def extract(self, url: str) -> VideoInfo:
        # Normalize URL
        if not url.startswith("http"):
            url = "https://" + url

        html = await self._get_text(url)
        soup = BeautifulSoup(html, "html.parser")

        direct_url = self._find_download_url(soup)
        if not direct_url:
            raise ProviderError(
                "Could not find MediaFire download link. "
                "The file may be private, deleted, or flagged."
            )

        filename = self._find_filename(soup) or "mediafire_file"
        size_str = self._find_size(soup) or "Unknown"
        title = filename.rsplit(".", 1)[0]

        return VideoInfo(
            title=title,
            filename=filename,
            size=size_str,
            direct_url=direct_url,
            provider=self.name,
            url=url,
        )

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _find_download_url(soup: BeautifulSoup) -> str | None:
        # Primary: <a id="downloadButton"> or class containing "download"
        for attr in [{"id": "downloadButton"}, {"id": "download_link"}]:
            tag = soup.find("a", attr)
            if tag and tag.get("href"):
                return tag["href"]

        # Fallback: any <a> whose href points to download.mediafire.com
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "download" in href and "mediafire.com" in href:
                return href
        return None

    @staticmethod
    def _find_filename(soup: BeautifulSoup) -> str | None:
        tag = soup.find("div", class_="filename")
        if tag:
            return tag.get_text(strip=True)
        tag = soup.find("div", {"id": "file_detail"})
        if tag:
            h = tag.find("h3")
            if h:
                return h.get_text(strip=True)
        return None

    @staticmethod
    def _find_size(soup: BeautifulSoup) -> str | None:
        tag = soup.find("ul", class_="details")
        if tag:
            for li in tag.find_all("li"):
                text = li.get_text(strip=True)
                if re.search(r"\d+\s*(B|KB|MB|GB)", text, re.I):
                    return text
        return None

"""
DiskWala Provider
Handles public DiskWala file share links.
Scrapes the public share page to extract the direct download URL.
Only processes files that are publicly accessible without authentication.
"""

import re
import logging

from bs4 import BeautifulSoup

from providers import BaseProvider, ProviderError
from models import VideoInfo

logger = logging.getLogger(__name__)

_DW_RE = re.compile(r"diskwala\.com/(?:file|share|d)/[A-Za-z0-9_-]+")


class DiskwalaProvider(BaseProvider):
    name = "DiskWala"

    def can_handle(self, url: str) -> bool:
        return bool(_DW_RE.search(url))

    async def extract(self, url: str) -> VideoInfo:
        if not url.startswith("http"):
            url = "https://" + url

        html = await self._get_text(url)
        soup = BeautifulSoup(html, "html.parser")

        direct_url = self._find_download_url(soup)
        if not direct_url:
            raise ProviderError(
                "Could not find DiskWala download link. "
                "The file may be private or deleted."
            )

        filename = self._find_filename(soup) or "diskwala_file"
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

    @staticmethod
    def _find_download_url(soup: BeautifulSoup) -> str | None:
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if re.search(r"download|dl=1", href, re.I) and href.startswith("http"):
                return href
        # Fallback: button with data-url attribute
        btn = soup.find(attrs={"data-url": True})
        if btn:
            return btn["data-url"]
        return None

    @staticmethod
    def _find_filename(soup: BeautifulSoup) -> str | None:
        for tag in soup.find_all(["h1", "h2", "h3", "span", "p"],
                                  class_=re.compile(r"file.?name|title", re.I)):
            text = tag.get_text(strip=True)
            if text:
                return text
        return None

    @staticmethod
    def _find_size(soup: BeautifulSoup) -> str | None:
        tag = soup.find(string=re.compile(r"\d+\s*(B|KB|MB|GB)", re.I))
        return tag.strip() if tag else None

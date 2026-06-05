"""
SendGB Provider
Handles public SendGB file share links.
Scrapes the public download page to extract the direct download link.
"""

import re
import logging

from bs4 import BeautifulSoup

from providers import BaseProvider, ProviderError
from models import VideoInfo

logger = logging.getLogger(__name__)

_SGB_RE = re.compile(r"sendgb\.com/(?:up/)?[A-Za-z0-9]+")


class SendGBProvider(BaseProvider):
    name = "SendGB"

    def can_handle(self, url: str) -> bool:
        return bool(_SGB_RE.search(url))

    async def extract(self, url: str) -> VideoInfo:
        if not url.startswith("http"):
            url = "https://" + url

        html = await self._get_text(url)
        soup = BeautifulSoup(html, "html.parser")

        direct_url = self._find_download_url(soup)
        if not direct_url:
            raise ProviderError(
                "Could not find SendGB download link. "
                "The file may have expired or been removed."
            )

        filename = self._find_filename(soup) or "sendgb_file"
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
    def _find_download_url(soup: BeautifulSoup):
        # SendGB uses a <a class="download-btn"> or similar
        for selector in [
            {"class": re.compile(r"download")},
            {"id": re.compile(r"download")},
        ]:
            tag = soup.find("a", selector)
            if tag and tag.get("href"):
                href = tag["href"]
                if href.startswith("http"):
                    return href
        return None

    @staticmethod
    def _find_filename(soup: BeautifulSoup):
        tag = soup.find(["h1", "h2", "h3", "span"], class_=re.compile(r"file.?name", re.I))
        return tag.get_text(strip=True) if tag else None

    @staticmethod
    def _find_size(soup: BeautifulSoup):
        tag = soup.find(string=re.compile(r"\d+\s*(B|KB|MB|GB)", re.I))
        return tag.strip() if tag else None

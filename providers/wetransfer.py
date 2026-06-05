"""
WeTransfer Provider
Handles public WeTransfer download links.
Uses WeTransfer's public API to retrieve download info.
Only processes transfers that are publicly accessible (no password).
"""

import re
import logging

import aiohttp

from providers import BaseProvider, ProviderError
from models import VideoInfo

logger = logging.getLogger(__name__)

_WT_RE = re.compile(r"wetransfer\.com/downloads/[A-Za-z0-9]+")


class WeTransferProvider(BaseProvider):
    name = "WeTransfer"

    def can_handle(self, url: str) -> bool:
        return bool(_WT_RE.search(url))

    async def extract(self, url: str) -> VideoInfo:
        transfer_id, security_hash = self._parse_url(url)
        if not transfer_id:
            raise ProviderError("Could not parse WeTransfer URL.")

        api_url = f"https://wetransfer.com/api/v4/transfers/{transfer_id}/download"
        payload = {"security_hash": security_hash, "intent": "entire_transfer"}

        try:
            async with aiohttp.ClientSession() as session:
                # First GET the transfer page to obtain CSRF token
                async with session.get(
                    url, timeout=aiohttp.ClientTimeout(total=15)
                ) as resp:
                    csrf = resp.cookies.get("_csrf_token")
                    csrf_val = csrf.value if csrf else ""

                headers = {
                    "Content-Type": "application/json",
                    "X-CSRF-Token": csrf_val,
                    "Referer": url,
                }
                async with session.post(
                    api_url,
                    json=payload,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as resp:
                    if resp.status == 403:
                        raise ProviderError(
                            "This WeTransfer transfer is password-protected or expired."
                        )
                    data = await resp.json(content_type=None)
        except ProviderError:
            raise
        except Exception as exc:
            logger.error("WeTransfer API error: %s", exc)
            raise ProviderError(f"WeTransfer request failed: {exc}")

        direct_url = data.get("direct_link") or data.get("url")
        if not direct_url:
            raise ProviderError("WeTransfer did not return a download URL.")

        # Extract name/size from transfer info if available
        items = data.get("items", [{}])
        first = items[0] if items else {}
        filename = first.get("name", "wetransfer_file")
        size_bytes = first.get("size")
        title = filename.rsplit(".", 1)[0]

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
    def _parse_url(url: str):
        # https://wetransfer.com/downloads/<transfer_id>/<security_hash>
        m = re.search(r"/downloads/([A-Za-z0-9]+)/([A-Za-z0-9]+)", url)
        if m:
            return m.group(1), m.group(2)
        m = re.search(r"/downloads/([A-Za-z0-9]+)", url)
        return (m.group(1), "") if m else (None, None)

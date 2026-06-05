"""
TeraBox Provider
Handles public TeraBox share links.
Uses the documented Open Platform share API when an access token is configured.
"""

from __future__ import annotations

import json
import logging
import re
from urllib.parse import parse_qs, unquote, urlparse

import aiohttp

from config import config
from models import VideoInfo
from providers import BaseProvider, ProviderError

logger = logging.getLogger(__name__)

_TB_HOST_SUFFIXES = (
    "terabox.com",
    "terabox.app",
    "1024terabox.com",
    "1024tera.com",
    "freeterabox.com",
    "4funbox.com",
    "mirrorbox.com",
    "nephobox.com",
)


class TeraBoxProvider(BaseProvider):
    name = "TeraBox"

    def can_handle(self, url: str) -> bool:
        parsed = urlparse(url)
        host = parsed.netloc.lower().split(":", 1)[0]
        if not any(host == suffix or host.endswith(f".{suffix}") for suffix in _TB_HOST_SUFFIXES):
            return False

        path = parsed.path.lower()
        query = parsed.query.lower()
        matched = (
            "/s/" in path
            or "surl=" in query
            or "/share/" in path
            or "/wap/share/" in path
        )
        if matched:
            logger.debug("TeraBox URL matched: host=%s path=%s query=%s", host, parsed.path, parsed.query)
        return matched

    async def extract(self, url: str) -> VideoInfo:
        share_id = self._extract_share_id(url)
        if not share_id:
            raise ProviderError("Could not extract TeraBox share ID.")

        logger.debug("TeraBox extract started: url=%s share_id=%s", url, share_id)

        if config.XAPIVERSE_KEY.strip():
            logger.debug("TeraBox using XapiVerse fallback backend.")
            try:
                return await self._extract_via_xapiverse(url)
            except ProviderError as exc:
                logger.debug("XapiVerse backend failed: %s", exc)
                if not config.TERABOX_ACCESS_TOKEN.strip():
                    raise ProviderError(
                        f"XapiVerse backend failed: {exc}"
                    )
                # Fall back to the official API path below only if configured.

        access_token = config.TERABOX_ACCESS_TOKEN.strip()
        if not access_token:
            raise ProviderError(
                "TeraBox requires either XAPIVERSE_KEY or TERABOX_ACCESS_TOKEN. "
                "Set one of them in your environment and restart the bot."
            )

        async with aiohttp.ClientSession() as session:
            last_error: ProviderError | None = None
            for candidate in self._share_id_candidates(share_id):
                logger.debug("TeraBox trying share candidate: %s", candidate)
                for api_base in self._api_bases():
                    logger.debug("TeraBox requesting API base: %s", api_base)
                    data = await self._fetch_share_info(
                        session=session,
                        api_base=api_base,
                        access_token=access_token,
                        shorturl=candidate,
                    )

                    errno = data.get("errno", 0)
                    logger.debug("TeraBox response: api_base=%s candidate=%s errno=%s keys=%s",
                                 api_base, candidate, errno, sorted(data.keys()))
                    if errno == 0:
                        return self._build_video_info(url, data)

                    if self._is_verification_error(errno, data):
                        raise ProviderError(
                            "TeraBox requested verification (CAPTCHA). "
                            "The share link cannot be resolved without passing TeraBox verification."
                        )

                    last_error = self._build_error(data)

            if last_error:
                raise last_error

        raise ProviderError("TeraBox returned an unexpected empty response.")

    async def _fetch_share_info(
        self,
        session: aiohttp.ClientSession,
        api_base: str,
        access_token: str,
        shorturl: str,
    ) -> dict:
        api_url = f"{api_base.rstrip('/')}/openapi/api/shorturlinfo"
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) "
                "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 "
                "Mobile/15E148 Safari/604.1"
            ),
            "Accept": "application/json, text/plain, */*",
            "Referer": "https://www.terabox.com/",
            "Accept-Language": "en-US,en;q=0.9",
        }
        params = {
            "access_tokens": access_token,
            "shorturl": shorturl,
            "root": 1,
        }

        try:
            async with session.get(
                api_url,
                params=params,
                headers=headers,
                proxy=config.PROXY_URL or None,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                text = await resp.text()
                logger.debug("TeraBox HTTP %s from %s", resp.status, resp.url)
                if resp.status == 403:
                    raise ProviderError("TeraBox blocked the request (403 Forbidden).")

                data = self._parse_json(text)
                if not isinstance(data, dict):
                    raise ProviderError("TeraBox returned an unexpected response format.")
                return data
        except ProviderError:
            raise
        except aiohttp.ClientConnectorError:
            raise ProviderError(
                "Could not connect to TeraBox. This is likely due to a regional "
                "ISP block or the server being down."
            )
        except Exception as exc:
            logger.error("TeraBox API error: %s", exc)
            raise ProviderError(f"TeraBox API error: {exc}")

    async def _extract_via_xapiverse(self, url: str) -> VideoInfo:
        api_url = config.XAPIVERSE_TERABOX_URL.strip() or "https://xapiverse.com/api/terabox-pro"
        headers = {
            "Content-Type": "application/json",
            "xAPIverse-Key": config.XAPIVERSE_KEY.strip(),
        }
        payload = {"url": url}

        logger.debug("TeraBox requesting XapiVerse endpoint: %s", api_url)

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    api_url,
                    json=payload,
                    headers=headers,
                    proxy=config.PROXY_URL or None,
                    timeout=aiohttp.ClientTimeout(total=20),
                ) as resp:
                    text = await resp.text()
                    logger.debug("XapiVerse HTTP %s from %s", resp.status, resp.url)
                    if resp.status == 403:
                        raise ProviderError("XapiVerse blocked the request (403 Forbidden).")

                    data = self._parse_json(text)
                    if not isinstance(data, dict):
                        raise ProviderError("XapiVerse returned an unexpected response format.")
        except ProviderError:
            raise
        except aiohttp.ClientConnectorError:
            raise ProviderError("Could not connect to XapiVerse.")
        except Exception as exc:
            logger.error("XapiVerse API error: %s", exc)
            raise ProviderError(f"XapiVerse API error: {exc}")

        status = str(data.get("status", "")).lower()
        if status and status not in {"success", "ok"}:
            raise ProviderError(
                f"XapiVerse returned an error: {data.get('message', data.get('error', 'Unknown error'))}"
            )

        file_list = data.get("list") or []
        if not file_list:
            raise ProviderError("XapiVerse returned no files.")

        file_info = file_list[0]
        filename = file_info.get("name") or file_info.get("server_filename") or "terabox_file"
        size_bytes = self._safe_int(file_info.get("size"))
        direct_url = (
            file_info.get("fast_dlink")
            or file_info.get("dlink")
            or file_info.get("download_url")
            or file_info.get("stream_url")
            or ""
        )
        thumbnail = file_info.get("thumbnail")
        title = filename.rsplit(".", 1)[0]

        logger.debug(
            "XapiVerse file resolved: filename=%s size_bytes=%s has_direct=%s",
            filename,
            size_bytes,
            bool(direct_url),
        )

        if not direct_url:
            raise ProviderError("XapiVerse did not return a download link.")

        return VideoInfo(
            title=title,
            filename=filename,
            size=file_info.get("size_formatted") or self._format_size(size_bytes),
            size_bytes=size_bytes,
            direct_url=direct_url,
            provider=self.name,
            thumbnail=thumbnail,
            url=url,
        )

    def _build_video_info(self, url: str, data: dict) -> VideoInfo:
        file_list = data.get("list") or []
        if not file_list:
            raise ProviderError("TeraBox share contains no files.")

        file_info = file_list[0]
        filename: str = file_info.get("server_filename", "terabox_file")
        size_bytes = self._safe_int(file_info.get("size"))
        dlink = unquote(file_info.get("dlink", "") or "")
        title = filename.rsplit(".", 1)[0]

        logger.debug(
            "TeraBox file resolved: filename=%s size_bytes=%s has_dlink=%s",
            filename,
            size_bytes,
            bool(dlink),
        )

        if not dlink:
            raise ProviderError("Could not obtain TeraBox download link.")

        return VideoInfo(
            title=title,
            filename=filename,
            size=self._format_size(size_bytes),
            size_bytes=size_bytes,
            direct_url=dlink,
            provider=self.name,
            url=url,
        )

    def _build_error(self, data: dict) -> ProviderError:
        errno = data.get("errno", "unknown")
        errmsg = data.get("errmsg") or data.get("show_msg") or "Unknown error"
        return ProviderError(
            f"TeraBox returned an error: {errmsg} (errno={errno}). "
            "The link may be private, expired, or blocked by TeraBox."
        )

    @staticmethod
    def _is_verification_error(errno: object, data: dict) -> bool:
        errmsg = f"{data.get('errmsg', '')} {data.get('show_msg', '')}".lower()
        return errno in {400141, 400210} or "captcha" in errmsg or "verify" in errmsg

    @staticmethod
    def _parse_json(text: str) -> dict | list | str:
        try:
            return json.loads(text)
        except Exception:
            return text

    @staticmethod
    def _safe_int(value: object) -> int | None:
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _api_bases() -> list[str]:
        bases = [config.TERABOX_API_BASE.strip() or "https://www.terabox.com"]
        alternate = "https://www.terabox.app"
        if bases[0].rstrip("/") != alternate:
            bases.append(alternate)
        return bases

    @staticmethod
    def _share_id_candidates(share_id: str) -> list[str]:
        candidates = [share_id]
        if share_id.startswith("1-"):
            candidates.extend([share_id[2:], share_id[1:]])
        elif share_id.startswith("1"):
            candidates.append(share_id[1:])
        elif share_id.startswith("-"):
            candidates.append(share_id[1:])

        seen = set()
        unique_candidates = []
        for candidate in candidates:
            if candidate and candidate not in seen:
                seen.add(candidate)
                unique_candidates.append(candidate)
        return unique_candidates

    @staticmethod
    def _extract_share_id(url: str) -> str | None:
        parsed = urlparse(url)
        query = parse_qs(parsed.query)
        if "surl" in query and query["surl"]:
            return unquote(query["surl"][0])

        match = re.search(r"/s/([^/?#]+)", parsed.path)
        if match:
            return unquote(match.group(1))

        return None

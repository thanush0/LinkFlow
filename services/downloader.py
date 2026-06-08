"""
LinkView007 – Downloader Service
Downloads files and uploads them to Telegram, with caching.
"""

import os
import asyncio
import logging
import tempfile
import shutil
from pathlib import Path
from typing import Optional

import aiohttp
from telegram import Bot, Message
from telegram.error import TelegramError

from config import config
from models import VideoInfo, DownloadResult
from database import db
from services.youtube_support import (
    build_ytdlp_options,
    sanitize_yt_dlp_error,
    youtube_cookie_help_message,
)

logger = logging.getLogger(__name__)

# Ensure temp dir exists
os.makedirs(config.TEMP_DIR, exist_ok=True)


class DownloaderService:
    """Handles downloading files and uploading them to Telegram."""

    def __init__(self, bot: Bot):
        self.bot = bot

    # ── Public API ────────────────────────────────────────────────────────────

    async def send_to_telegram(
        self,
        chat_id: int,
        info: VideoInfo,
        reply_to: int,
        status_message: Optional[Message] = None,
    ) -> DownloadResult:
        """
        Try to send the file to Telegram.
        Strategy:
          1. If cached file_id exists → resend from Telegram servers (instant).
          2. Try remote URL send (no download needed).
          3. Download locally → upload → cache file_id.
        """
        original_url = info.url or info.direct_url

        # 1. Check cache for existing file_id
        cached = await db.get_cached_video(original_url)
        if cached and cached.get("telegram_file_id"):
            logger.info("Reusing cached file_id for %s", original_url)
            try:
                result = await self._send_by_file_id(
                    chat_id, cached["telegram_file_id"], info, reply_to
                )
                if result.success:
                    return result
            except TelegramError as exc:
                logger.warning("Cached file_id send failed: %s — re-downloading", exc)

        # 2. Attempt remote URL send (Telegram fetches directly)
        result = await self._try_remote_send(chat_id, info, reply_to)
        if result.success:
            if result.file_id:
                await db.update_file_id(original_url, result.file_id)
            return result

        # 3. Download locally and upload
        return await self._download_and_upload(chat_id, info, reply_to, status_message)

    # ── Internal strategies ───────────────────────────────────────────────────

    async def _send_by_file_id(
        self, chat_id: int, file_id: str, info: VideoInfo, reply_to: int
    ) -> DownloadResult:
        try:
            msg = await self.bot.send_document(
                chat_id=chat_id,
                document=file_id,
                caption=f"📁 {info.filename} ({info.size})",
                reply_to_message_id=reply_to,
            )
            return DownloadResult(success=True, file_id=file_id)
        except TelegramError as exc:
            return DownloadResult(success=False, error=str(exc))

    async def _try_remote_send(
        self, chat_id: int, info: VideoInfo, reply_to: int
    ) -> DownloadResult:
        """Ask Telegram to fetch the URL directly."""
        try:
            ext = info.filename.lower().rsplit(".", 1)[-1]
            is_video = ext in {"mp4", "mkv", "avi", "mov", "webm", "m4v"}

            if is_video:
                msg = await self.bot.send_video(
                    chat_id=chat_id,
                    video=info.direct_url,
                    caption=f"🎬 {info.filename} ({info.size})",
                    reply_to_message_id=reply_to,
                    read_timeout=60,
                    write_timeout=60,
                )
                fid = msg.video.file_id if msg.video else None
            else:
                msg = await self.bot.send_document(
                    chat_id=chat_id,
                    document=info.direct_url,
                    caption=f"📁 {info.filename} ({info.size})",
                    reply_to_message_id=reply_to,
                    read_timeout=60,
                    write_timeout=60,
                )
                fid = msg.document.file_id if msg.document else None

            logger.info("Remote URL send succeeded for %s", info.filename)
            return DownloadResult(success=True, file_id=fid)

        except TelegramError as exc:
            logger.info("Remote URL send failed (%s) — will download locally", exc)
            return DownloadResult(success=False, error=str(exc))

    async def _download_and_upload(
        self, chat_id: int, info: VideoInfo, reply_to: int, status_message: Optional[Message] = None
    ) -> DownloadResult:
        """Download the file locally then upload to Telegram."""
        max_bytes = config.MAX_FILE_SIZE_MB * 1024 * 1024
        tmp_path: Optional[Path] = None

        try:
            if info.provider == "YouTube":
                return await self._download_youtube_and_upload(chat_id, info, reply_to, max_bytes)

            suffix = "." + info.filename.rsplit(".", 1)[-1] if "." in info.filename else ""
            tmp_fd, tmp_str = tempfile.mkstemp(suffix=suffix, dir=config.TEMP_DIR)
            os.close(tmp_fd)
            tmp_path = Path(tmp_str)

            # Download
            downloaded = await self._download_file(info.direct_url, tmp_path, max_bytes, status_message)
            if not downloaded:
                return DownloadResult(success=False, error="File too large or download failed.")

            # Upload
            ext = info.filename.lower().rsplit(".", 1)[-1]
            is_video = ext in {"mp4", "mkv", "avi", "mov", "webm", "m4v"}
            
            if status_message:
                await status_message.edit_text("📤 Uploading to Telegram...")


            with open(tmp_path, "rb") as f:
                if is_video:
                    msg = await self.bot.send_video(
                        chat_id=chat_id,
                        video=f,
                        filename=info.filename,
                        caption=f"🎬 {info.filename} ({info.size})",
                        reply_to_message_id=reply_to,
                        read_timeout=300,
                        write_timeout=300,
                        connect_timeout=60,
                    )
                    fid = msg.video.file_id if msg.video else None
                else:
                    msg = await self.bot.send_document(
                        chat_id=chat_id,
                        document=f,
                        filename=info.filename,
                        caption=f"📁 {info.filename} ({info.size})",
                        reply_to_message_id=reply_to,
                        read_timeout=300,
                        write_timeout=300,
                        connect_timeout=60,
                    )
                    fid = msg.document.file_id if msg.document else None

            logger.info("Upload succeeded: %s → file_id=%s", info.filename, fid)
            return DownloadResult(success=True, file_id=fid, file_path=str(tmp_path))

        except TelegramError as exc:
            logger.error("Telegram upload error: %s", exc)
            return DownloadResult(success=False, error=f"Telegram upload failed: {exc}")
        except Exception as exc:
            logger.error("Unexpected download/upload error: %s", exc)
            return DownloadResult(success=False, error=str(exc))
        finally:
            if tmp_path and tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass

    async def _download_youtube_and_upload(
        self, chat_id: int, info: VideoInfo, reply_to: int, max_bytes: int
    ) -> DownloadResult:
        """Download a YouTube video via yt-dlp, then upload the resulting file."""
        temp_dir = Path(tempfile.mkdtemp(dir=config.TEMP_DIR))
        downloaded_path: Optional[Path] = None

        try:
            downloaded_path = await asyncio.to_thread(
                self._download_youtube_file,
                info.url or info.direct_url,
                temp_dir,
                max_bytes,
            )
            if not downloaded_path:
                return DownloadResult(success=False, error="Could not download YouTube video.")

            with open(downloaded_path, "rb") as f:
                ext = downloaded_path.suffix.lower().lstrip(".")
                is_video = ext in {"mp4", "mkv", "avi", "mov", "webm", "m4v", "flv", "wmv", "3gp"}

                if is_video:
                    msg = await self.bot.send_video(
                        chat_id=chat_id,
                        video=f,
                        filename=info.filename,
                        caption=f"🎬 {info.filename} ({info.size})",
                        reply_to_message_id=reply_to,
                        read_timeout=300,
                        write_timeout=300,
                        connect_timeout=60,
                    )
                    fid = msg.video.file_id if msg.video else None
                else:
                    msg = await self.bot.send_document(
                        chat_id=chat_id,
                        document=f,
                        filename=info.filename,
                        caption=f"📁 {info.filename} ({info.size})",
                        reply_to_message_id=reply_to,
                        read_timeout=300,
                        write_timeout=300,
                        connect_timeout=60,
                    )
                    fid = msg.document.file_id if msg.document else None

            logger.info("YouTube upload succeeded: %s → file_id=%s", info.filename, fid)
            return DownloadResult(success=True, file_id=fid, file_path=str(downloaded_path))

        except TelegramError as exc:
            logger.error("Telegram upload error: %s", exc)
            return DownloadResult(success=False, error=f"Telegram upload failed: {exc}")
        except Exception as exc:
            logger.error("Unexpected YouTube download/upload error: %s", exc)
            return DownloadResult(success=False, error=str(exc))
        finally:
            try:
                shutil.rmtree(temp_dir, ignore_errors=True)
            except OSError:
                pass

    async def _download_file(
        self, url: str, dest: Path, max_bytes: int, status_message: Optional[Message] = None
    ) -> bool:
        """Stream download to file. Returns False if size limit exceeded."""
        try:
            timeout = aiohttp.ClientTimeout(total=config.DOWNLOAD_TIMEOUT)
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url,
                    timeout=timeout,
                    headers={"User-Agent": "Mozilla/5.0 (compatible; LinkView007/1.0)"},
                    allow_redirects=True,
                ) as resp:
                    resp.raise_for_status()
                    content_length = int(resp.headers.get("Content-Length", 0))
                    if content_length and content_length > max_bytes:
                        logger.warning("File too large: %d bytes", content_length)
                        return False

                    downloaded = 0
                    last_update = 0
                    with open(dest, "wb") as f:
                        async for chunk in resp.content.iter_chunked(1024 * 1024):
                            downloaded += len(chunk)
                            if downloaded > max_bytes:
                                logger.warning("Download exceeded size limit mid-stream")
                                return False
                            f.write(chunk)
                            
                            if status_message and content_length > 0:
                                percentage = int((downloaded / content_length) * 100)
                                if percentage - last_update >= 10:
                                    await status_message.edit_text(f"⬇ Downloading... {percentage}%")
                                    last_update = percentage

            logger.info("Downloaded %d bytes to %s", downloaded, dest)
            return True
        except Exception as exc:
            logger.error("Download error for %s: %s", url, exc)
            return False

    def _download_youtube_file(
        self, url: str, temp_dir: Path, max_bytes: int
    ) -> Optional[Path]:
        try:
            from yt_dlp import YoutubeDL  # type: ignore
        except ImportError:
            raise TelegramError("yt-dlp is not installed. Add yt-dlp to requirements.txt.")

        ydl_opts = build_ytdlp_options(download=True)
        ydl_opts["outtmpl"] = str(temp_dir / "%(title).80s-%(id)s.%(ext)s")

        try:
            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                if not info:
                    return None
        except Exception as exc:
            message = sanitize_yt_dlp_error(str(exc))
            logger.error("YouTube download failed: %s", message)
            if "sign in to confirm you're not a bot" in message.lower():
                raise TelegramError(
                    "YouTube requires browser cookies. "
                    f"{youtube_cookie_help_message()}"
                )
            raise

        candidates = [
            path
            for path in temp_dir.iterdir()
            if path.is_file() and not path.name.endswith((".part", ".ytdl"))
        ]
        if not candidates:
            return None

        latest = max(candidates, key=lambda path: path.stat().st_mtime)
        if latest.stat().st_size > max_bytes:
            logger.warning("YouTube file too large: %d bytes", latest.stat().st_size)
            return None
        return latest

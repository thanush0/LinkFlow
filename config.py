"""
LinkView007 - Configuration
Reads all settings from environment variables with safe defaults.
"""

import os
from typing import List

from dotenv import load_dotenv

load_dotenv()


class Config:
    # Telegram
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
    ADMIN_IDS: List[int] = [
        int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()
    ]
    WEBHOOK_URL: str = os.getenv("WEBHOOK_URL", "")
    WEBHOOK_PATH: str = os.getenv("WEBHOOK_PATH", "/webhook")
    WEBHOOK_SECRET: str = os.getenv("WEBHOOK_SECRET", "")

    # FastAPI
    API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
    API_PORT: int = int(os.getenv("API_PORT", "8000"))

    # SQLite
    DATABASE_PATH: str = os.getenv("DATABASE_PATH", "data/linkview007.db")

    # Cache
    CACHE_TTL_HOURS: int = int(os.getenv("CACHE_TTL_HOURS", "24"))

    # Rate limiting
    RATE_LIMIT_REQUESTS: int = int(os.getenv("RATE_LIMIT_REQUESTS", "5"))

    # Downloads
    TEMP_DIR: str = os.getenv("TEMP_DIR", "/tmp/linkview007")
    MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "2000"))
    DOWNLOAD_TIMEOUT: int = int(os.getenv("DOWNLOAD_TIMEOUT", "300"))

    # Proxy
    PROXY_URL: str = os.getenv("PROXY_URL", "")

    # TeraBox Open Platform
    TERABOX_ACCESS_TOKEN: str = os.getenv("TERABOX_ACCESS_TOKEN", "")
    TERABOX_API_BASE: str = os.getenv("TERABOX_API_BASE", "https://www.terabox.com")
    XAPIVERSE_KEY: str = os.getenv("XAPIVERSE_KEY", "")
    XAPIVERSE_TERABOX_URL: str = os.getenv(
        "XAPIVERSE_TERABOX_URL", "https://xapiverse.com/api/terabox"
    )

    # YouTube / yt-dlp auth
    # Use either a browser spec like "chrome" / "edge" or a cookies file path.
    YOUTUBE_COOKIES_FROM_BROWSER: str = os.getenv("YOUTUBE_COOKIES_FROM_BROWSER", "")
    YOUTUBE_COOKIES_FILE: str = os.getenv("YOUTUBE_COOKIES_FILE", "")
    # PO token + visitor_data for bot-check bypass (no cookies needed).
    # Generate via: https://github.com/iv-org/youtube-po-token-generator
    YOUTUBE_PO_TOKEN: str = os.getenv("YOUTUBE_PO_TOKEN", "")
    YOUTUBE_VISITOR_DATA: str = os.getenv("YOUTUBE_VISITOR_DATA", "")

    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: str = os.getenv("LOG_FILE", "logs/bot.log")

    # Misc
    BOT_USERNAME: str = os.getenv("BOT_USERNAME", "LinkView007Bot")

    def validate(self) -> None:
        """Raise if critical env vars are missing."""
        if not self.BOT_TOKEN:
            raise EnvironmentError("BOT_TOKEN environment variable is required.")


config = Config()
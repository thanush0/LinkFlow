"""
LinkView007 Database Layer
Async SQLite wrapper for caching and analytics.
"""

import asyncio
import aiosqlite
import logging
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any

from config import config

logger = logging.getLogger(__name__)


class Database:
    """Async SQLite database manager."""

    def __init__(self, db_path: str = config.DATABASE_PATH):
        self.db_path = db_path
        self._db: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        """Open connection and ensure schema is initialised."""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(self.db_path)
        self._db.row_factory = aiosqlite.Row
        await self._db.execute("PRAGMA journal_mode=WAL")
        await self._db.execute("PRAGMA foreign_keys=ON")
        await self._create_tables()
        logger.info("Database connected: %s", self.db_path)

    async def close(self) -> None:
        if self._db:
            await self._db.close()
            logger.info("Database connection closed.")

    # ── Schema ────────────────────────────────────────────────────────────────

    async def _create_tables(self) -> None:
        await self._db.executescript("""
            CREATE TABLE IF NOT EXISTS videos (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                url           TEXT    NOT NULL UNIQUE,
                provider      TEXT    NOT NULL,
                title         TEXT,
                filename      TEXT,
                size          TEXT,
                direct_url    TEXT,
                thumbnail     TEXT,
                telegram_file_id TEXT,
                created_at    TEXT    NOT NULL DEFAULT (datetime('now')),
                accessed_at   TEXT    NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS users (
                user_id    INTEGER PRIMARY KEY,
                username   TEXT,
                first_name TEXT,
                last_name  TEXT,
                requests   INTEGER NOT NULL DEFAULT 0,
                created_at TEXT    NOT NULL DEFAULT (datetime('now')),
                last_seen  TEXT    NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS rate_limits (
                user_id    INTEGER NOT NULL,
                window_start TEXT  NOT NULL,
                request_count INTEGER NOT NULL DEFAULT 1,
                PRIMARY KEY (user_id, window_start)
            );

            CREATE TABLE IF NOT EXISTS request_log (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER NOT NULL,
                url        TEXT    NOT NULL,
                provider   TEXT,
                status     TEXT    NOT NULL,
                error_msg  TEXT,
                created_at TEXT    NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_videos_url      ON videos(url);
            CREATE INDEX IF NOT EXISTS idx_request_log_uid ON request_log(user_id);
        """)
        await self._db.commit()

    # ── Video cache ───────────────────────────────────────────────────────────

    async def get_cached_video(self, url: str) -> Optional[Dict[str, Any]]:
        """Return cached video info if fresh enough."""
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=config.CACHE_TTL_HOURS)).isoformat()
        async with self._db.execute(
            "SELECT * FROM videos WHERE url = ? AND created_at > ?",
            (url, cutoff),
        ) as cur:
            row = await cur.fetchone()
            if row:
                # Touch accessed_at
                await self._db.execute(
                    "UPDATE videos SET accessed_at = datetime('now') WHERE url = ?", (url,)
                )
                await self._db.commit()
                return dict(row)
        return None

    async def save_video(self, data: Dict[str, Any]) -> None:
        """Insert or replace video cache entry."""
        await self._db.execute(
            """INSERT INTO videos
                   (url, provider, title, filename, size, direct_url, thumbnail, telegram_file_id)
               VALUES (:url, :provider, :title, :filename, :size, :direct_url, :thumbnail, :telegram_file_id)
               ON CONFLICT(url) DO UPDATE SET
                   provider=excluded.provider,
                   title=excluded.title,
                   filename=excluded.filename,
                   size=excluded.size,
                   direct_url=excluded.direct_url,
                   thumbnail=excluded.thumbnail,
                   telegram_file_id=excluded.telegram_file_id,
                   created_at=datetime('now'),
                   accessed_at=datetime('now')
            """,
            {
                "url": data.get("url", ""),
                "provider": data.get("provider", ""),
                "title": data.get("title", ""),
                "filename": data.get("filename", ""),
                "size": data.get("size", ""),
                "direct_url": data.get("direct_url", ""),
                "thumbnail": data.get("thumbnail", ""),
                "telegram_file_id": data.get("telegram_file_id"),
            },
        )
        await self._db.commit()

    async def update_file_id(self, url: str, file_id: str) -> None:
        """Store Telegram file_id for re-use."""
        await self._db.execute(
            "UPDATE videos SET telegram_file_id = ? WHERE url = ?", (file_id, url)
        )
        await self._db.commit()

    # ── Users ─────────────────────────────────────────────────────────────────

    async def upsert_user(self, user_id: int, username: str, first_name: str, last_name: str) -> None:
        await self._db.execute(
            """INSERT INTO users (user_id, username, first_name, last_name, requests, last_seen)
               VALUES (?, ?, ?, ?, 1, datetime('now'))
               ON CONFLICT(user_id) DO UPDATE SET
                   username=excluded.username,
                   first_name=excluded.first_name,
                   last_name=excluded.last_name,
                   requests=requests + 1,
                   last_seen=datetime('now')
            """,
            (user_id, username, first_name, last_name),
        )
        await self._db.commit()

    async def get_user_stats(self) -> Dict[str, Any]:
        async with self._db.execute("SELECT COUNT(*) as total FROM users") as cur:
            total = (await cur.fetchone())["total"]
        async with self._db.execute(
            "SELECT COUNT(*) as active FROM users WHERE last_seen > datetime('now', '-1 day')"
        ) as cur:
            active = (await cur.fetchone())["active"]
        return {"total_users": total, "active_24h": active}

    async def get_all_user_ids(self):
        async with self._db.execute("SELECT user_id FROM users") as cur:
            rows = await cur.fetchall()
        return [r["user_id"] for r in rows]

    # ── Rate limiting ─────────────────────────────────────────────────────────

    async def check_rate_limit(self, user_id: int) -> bool:
        """Return True if the user is within limits, False if exceeded."""
        window = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")  # 1-minute window
        async with self._db.execute(
            "SELECT request_count FROM rate_limits WHERE user_id = ? AND window_start = ?",
            (user_id, window),
        ) as cur:
            row = await cur.fetchone()

        if row is None:
            await self._db.execute(
                "INSERT INTO rate_limits (user_id, window_start, request_count) VALUES (?, ?, 1)",
                (user_id, window),
            )
            await self._db.commit()
            return True

        if row["request_count"] >= config.RATE_LIMIT_REQUESTS:
            return False

        await self._db.execute(
            "UPDATE rate_limits SET request_count = request_count + 1 WHERE user_id = ? AND window_start = ?",
            (user_id, window),
        )
        await self._db.commit()
        return True

    # ── Request logging ───────────────────────────────────────────────────────

    async def log_request(self, user_id: int, url: str, provider: Optional[str],
                          status: str, error_msg: Optional[str] = None) -> None:
        await self._db.execute(
            """INSERT INTO request_log (user_id, url, provider, status, error_msg)
               VALUES (?, ?, ?, ?, ?)""",
            (user_id, url, provider, status, error_msg),
        )
        await self._db.commit()

    # ── Stats ─────────────────────────────────────────────────────────────────

    async def get_full_stats(self) -> Dict[str, Any]:
        user_stats = await self.get_user_stats()
        async with self._db.execute("SELECT COUNT(*) as total FROM videos") as cur:
            cached_videos = (await cur.fetchone())["total"]
        async with self._db.execute("SELECT COUNT(*) as total FROM request_log") as cur:
            total_requests = (await cur.fetchone())["total"]
        async with self._db.execute(
            "SELECT COUNT(*) as ok FROM request_log WHERE status='success'"
        ) as cur:
            successful = (await cur.fetchone())["ok"]
        return {
            **user_stats,
            "cached_videos": cached_videos,
            "total_requests": total_requests,
            "successful_requests": successful,
        }

    async def clear_old_cache(self) -> int:
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=config.CACHE_TTL_HOURS * 2)).isoformat()
        async with self._db.execute(
            "DELETE FROM videos WHERE accessed_at < ?", (cutoff,)
        ) as cur:
            deleted = cur.rowcount
        await self._db.commit()
        return deleted


# Global instance
db = Database()

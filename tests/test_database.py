"""
LinkView007 – Database Unit Tests
Tests the async SQLite database layer using a temporary in-memory database.
"""

import asyncio
import pytest
import pytest_asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def test_db(tmp_path):
    """Provide a fresh Database instance backed by a temp file."""
    # Patch config to use temp path
    import config as cfg_module
    original = cfg_module.config.DATABASE_PATH
    cfg_module.config.DATABASE_PATH = str(tmp_path / "test.db")

    from database import Database
    db = Database(cfg_module.config.DATABASE_PATH)
    await db.connect()
    yield db
    await db.close()

    cfg_module.config.DATABASE_PATH = original


@pytest.mark.asyncio
async def test_upsert_and_get_user(test_db):
    await test_db.upsert_user(1001, "testuser", "Test", "User")
    stats = await test_db.get_user_stats()
    assert stats["total_users"] == 1


@pytest.mark.asyncio
async def test_save_and_get_cached_video(test_db):
    data = {
        "url": "https://drive.google.com/file/d/abc123",
        "provider": "Google Drive",
        "title": "Test Video",
        "filename": "test_video.mp4",
        "size": "120 MB",
        "direct_url": "https://example.com/direct",
        "thumbnail": None,
        "telegram_file_id": None,
    }
    await test_db.save_video(data)
    cached = await test_db.get_cached_video("https://drive.google.com/file/d/abc123")
    assert cached is not None
    assert cached["title"] == "Test Video"
    assert cached["provider"] == "Google Drive"


@pytest.mark.asyncio
async def test_cache_miss_returns_none(test_db):
    result = await test_db.get_cached_video("https://notcached.example.com/file")
    assert result is None


@pytest.mark.asyncio
async def test_update_file_id(test_db):
    data = {
        "url": "https://dropbox.com/s/abc/file.mp4",
        "provider": "Dropbox",
        "title": "File",
        "filename": "file.mp4",
        "size": "50 MB",
        "direct_url": "https://example.com/dl",
        "thumbnail": None,
        "telegram_file_id": None,
    }
    await test_db.save_video(data)
    await test_db.update_file_id("https://dropbox.com/s/abc/file.mp4", "TELEGRAM_FILE_ID_XYZ")

    cached = await test_db.get_cached_video("https://dropbox.com/s/abc/file.mp4")
    assert cached["telegram_file_id"] == "TELEGRAM_FILE_ID_XYZ"


@pytest.mark.asyncio
async def test_rate_limit_allows_within_limit(test_db):
    for _ in range(5):
        result = await test_db.check_rate_limit(9999)
        assert result is True


@pytest.mark.asyncio
async def test_log_request(test_db):
    await test_db.log_request(1001, "https://example.com", "Google Drive", "success")
    stats = await test_db.get_full_stats()
    assert stats["total_requests"] >= 1


@pytest.mark.asyncio
async def test_full_stats(test_db):
    await test_db.upsert_user(2001, "user2", "User", "Two")
    stats = await test_db.get_full_stats()
    assert "total_users" in stats
    assert "cached_videos" in stats
    assert "total_requests" in stats
    assert "successful_requests" in stats


@pytest.mark.asyncio
async def test_clear_old_cache(test_db):
    # No entries to delete by default
    deleted = await test_db.clear_old_cache()
    assert isinstance(deleted, int)

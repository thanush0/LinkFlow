"""
LinkView007 – Provider Unit Tests
Tests can_handle() URL matching for every provider.
No network calls are made here.
"""

import pytest
import sys
import os
import asyncio
from unittest.mock import AsyncMock, patch

# Allow imports from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from providers.google_drive import GoogleDriveProvider
from providers.dropbox import DropboxProvider
from providers.onedrive import OneDriveProvider
from providers.mediafire import MediaFireProvider
from providers.mega import MegaProvider
from providers.youtube import YouTubeProvider
from providers.terabox import TeraBoxProvider
from providers.pcloud import PCloudProvider
from providers.sendgb import SendGBProvider
from providers.wetransfer import WeTransferProvider
from providers.diskwala import DiskwalaProvider


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def google_drive(): return GoogleDriveProvider()
@pytest.fixture
def dropbox(): return DropboxProvider()
@pytest.fixture
def onedrive(): return OneDriveProvider()
@pytest.fixture
def mediafire(): return MediaFireProvider()
@pytest.fixture
def mega(): return MegaProvider()
@pytest.fixture
def youtube(): return YouTubeProvider()
@pytest.fixture
def terabox(): return TeraBoxProvider()
@pytest.fixture
def pcloud(): return PCloudProvider()
@pytest.fixture
def sendgb(): return SendGBProvider()
@pytest.fixture
def wetransfer(): return WeTransferProvider()
@pytest.fixture
def diskwala(): return DiskwalaProvider()


# ── Google Drive ──────────────────────────────────────────────────────────────

class TestGoogleDriveProvider:
    VALID = [
        "https://drive.google.com/file/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms/view",
        "https://drive.google.com/open?id=1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms",
        "https://drive.google.com/uc?id=1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms&export=download",
    ]
    INVALID = [
        "https://docs.google.com/document/d/abc123",
        "https://google.com",
        "https://dropbox.com/s/abc",
    ]

    def test_can_handle_valid(self, google_drive):
        for url in self.VALID:
            assert google_drive.can_handle(url), f"Should handle: {url}"

    def test_can_handle_invalid(self, google_drive):
        for url in self.INVALID:
            assert not google_drive.can_handle(url), f"Should NOT handle: {url}"

    def test_extract_id(self, google_drive):
        url = "https://drive.google.com/file/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms/view"
        assert google_drive._extract_id(url) == "1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms"


# ── Dropbox ───────────────────────────────────────────────────────────────────

class TestDropboxProvider:
    VALID = [
        "https://www.dropbox.com/s/abc123def456/file.mp4?dl=0",
        "https://dropbox.com/sh/abc123/AABcde/video.mkv",
        "https://www.dropbox.com/scl/fi/abc/file.mp4?rlkey=xyz",
    ]
    INVALID = [
        "https://google.com",
        "https://drive.google.com/file/d/abc",
    ]

    def test_can_handle_valid(self, dropbox):
        for url in self.VALID:
            assert dropbox.can_handle(url)

    def test_can_handle_invalid(self, dropbox):
        for url in self.INVALID:
            assert not dropbox.can_handle(url)

    def test_make_direct_url(self, dropbox):
        url = "https://www.dropbox.com/s/abc/file.mp4?dl=0"
        direct = dropbox._make_direct_url(url)
        assert "dl=1" in direct


# ── OneDrive ──────────────────────────────────────────────────────────────────

class TestOneDriveProvider:
    VALID = [
        "https://onedrive.live.com/?authkey=abc&id=123",
        "https://1drv.ms/v/s!AjkH",
        "https://mycompany.sharepoint.com/:v:/r/abc",
    ]
    INVALID = ["https://google.com", "https://dropbox.com/s/abc"]

    def test_can_handle_valid(self, onedrive):
        for url in self.VALID:
            assert onedrive.can_handle(url)

    def test_can_handle_invalid(self, onedrive):
        for url in self.INVALID:
            assert not onedrive.can_handle(url)


# ── MediaFire ─────────────────────────────────────────────────────────────────

class TestMediaFireProvider:
    VALID = [
        "https://www.mediafire.com/file/abc123/video.mp4/file",
        "https://mediafire.com/download/abc123",
    ]
    INVALID = ["https://google.com", "https://mega.nz/file/abc"]

    def test_can_handle_valid(self, mediafire):
        for url in self.VALID:
            assert mediafire.can_handle(url)

    def test_can_handle_invalid(self, mediafire):
        for url in self.INVALID:
            assert not mediafire.can_handle(url)


# ── MEGA ──────────────────────────────────────────────────────────────────────

class TestMegaProvider:
    VALID = [
        "https://mega.nz/file/AbCdEfGh#secretkey",
        "https://mega.nz/#!AbCdEfGh!secretkey",
        "https://mega.co.nz/file/AbCdEfGh#secretkey",
    ]
    INVALID = ["https://google.com", "https://mediafire.com/file/abc"]

    def test_can_handle_valid(self, mega):
        for url in self.VALID:
            assert mega.can_handle(url)

    def test_can_handle_invalid(self, mega):
        for url in self.INVALID:
            assert not mega.can_handle(url)


# -- YouTube -------------------------------------------------------------------

class TestYouTubeProvider:
    VALID = [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ",
        "https://m.youtube.com/shorts/dQw4w9WgXcQ",
    ]
    INVALID = [
        "https://google.com",
        "https://drive.google.com/file/d/abc",
    ]

    def test_can_handle_valid(self, youtube):
        for url in self.VALID:
            assert youtube.can_handle(url)

    def test_can_handle_invalid(self, youtube):
        for url in self.INVALID:
            assert not youtube.can_handle(url)

    def test_select_format_prefers_mp4_progressive(self, youtube):
        formats = [
            {"url": "https://example.com/v.webm", "ext": "webm", "vcodec": "avc1", "acodec": "opus", "height": 720, "tbr": 1000},
            {"url": "https://example.com/v.mp4", "ext": "mp4", "vcodec": "avc1", "acodec": "mp4a", "height": 720, "tbr": 1100},
        ]
        selected = youtube._select_format(formats)
        assert selected["url"] == "https://example.com/v.mp4"

    def test_cookie_options_use_browser_source(self, monkeypatch):
        from config import config
        from services.youtube_support import build_ytdlp_options

        monkeypatch.setattr(config, "YOUTUBE_COOKIES_FROM_BROWSER", "edge")
        monkeypatch.setattr(config, "YOUTUBE_COOKIES_FILE", "")

        opts = build_ytdlp_options(download=False)
        assert opts["cookiesfrombrowser"] == "edge"
# ── TeraBox ───────────────────────────────────────────────────────────────────

class TestTeraBoxProvider:
    VALID = [
        "https://www.terabox.com/s/1AbCdEfGhIjKlMn",
        "https://dm.terabox.com/s/1-AbCdEfGhIjKlMn",
        "https://1024terabox.com/s/15_KALSVpVNAhebpFTYz8PQ",
        "https://1024tera.com/s/xyz123",
        "https://freeterabox.com/wap/share/filelist?surl=1-AbCdEfGhIjKlMn",
    ]
    INVALID = ["https://google.com", "https://dropbox.com/s/abc"]

    def test_can_handle_valid(self, terabox):
        for url in self.VALID:
            assert terabox.can_handle(url)

    def test_can_handle_invalid(self, terabox):
        for url in self.INVALID:
            assert not terabox.can_handle(url)

    def test_extract_share_id(self, terabox):
        url = "https://www.terabox.com/s/1AbCdEfGhIjKlMn"
        assert terabox._extract_share_id(url) == "1AbCdEfGhIjKlMn"

    def test_extract_share_id_from_query(self, terabox):
        url = "https://www.terabox.com/wap/share/filelist?surl=1-AbCdEfGhIjKlMn"
        assert terabox._extract_share_id(url) == "1-AbCdEfGhIjKlMn"

    def test_xapiverse_response_parsing(self, terabox):
        from config import config

        original_key = config.XAPIVERSE_KEY
        original_url = config.XAPIVERSE_TERABOX_URL
        config.XAPIVERSE_KEY = "test-key"
        config.XAPIVERSE_TERABOX_URL = "https://xapiverse.com/api/terabox-pro"

        class DummyResponse:
            status = 200
            url = "https://xapiverse.com/api/terabox-pro"

            async def text(self):
                return (
                    '{"status":"success","list":[{"name":"video.mp4","size":1234,'
                    '"size_formatted":"1.21 KB","fast_dlink":"https://example.com/dl"}]}'
                )

        class DummyContext:
            async def __aenter__(self):
                return DummyResponse()

            async def __aexit__(self, exc_type, exc, tb):
                return False

        class DummySession:
            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

            def post(self, *args, **kwargs):
                return DummyContext()

        try:
            with patch("providers.terabox.aiohttp.ClientSession", return_value=DummySession()):
                info = asyncio.run(
                    terabox._extract_via_xapiverse("https://1024terabox.com/s/123abcxyz")
                )
            assert info.filename == "video.mp4"
            assert info.direct_url == "https://example.com/dl"
            assert info.provider == "TeraBox"
        finally:
            config.XAPIVERSE_KEY = original_key
            config.XAPIVERSE_TERABOX_URL = original_url


# ── pCloud ────────────────────────────────────────────────────────────────────

class TestPCloudProvider:
    VALID = [
        "https://u.pcloud.link/publink/show?code=XZaBcDeFgH",
        "https://pcloud.com/publink/show?code=XZaBcDeFgH",
    ]
    INVALID = ["https://google.com", "https://mega.nz/file/abc"]

    def test_can_handle_valid(self, pcloud):
        for url in self.VALID:
            assert pcloud.can_handle(url)

    def test_extract_code(self, pcloud):
        url = "https://u.pcloud.link/publink/show?code=XZaBcDeFgH"
        assert pcloud._extract_code(url) == "XZaBcDeFgH"


# ── SendGB ────────────────────────────────────────────────────────────────────

class TestSendGBProvider:
    VALID = [
        "https://www.sendgb.com/up/AbCdEfGh123",
        "https://sendgb.com/AbCdEfGh123",
    ]
    INVALID = ["https://google.com", "https://wetransfer.com/downloads/abc"]

    def test_can_handle_valid(self, sendgb):
        for url in self.VALID:
            assert sendgb.can_handle(url)


# ── WeTransfer ────────────────────────────────────────────────────────────────

class TestWeTransferProvider:
    VALID = [
        "https://wetransfer.com/downloads/abc123def456/789012",
        "https://wetransfer.com/downloads/abc123def456",
    ]
    INVALID = ["https://google.com", "https://sendgb.com/up/abc"]

    def test_can_handle_valid(self, wetransfer):
        for url in self.VALID:
            assert wetransfer.can_handle(url)

    def test_parse_url(self, wetransfer):
        url = "https://wetransfer.com/downloads/abc123/def456"
        tid, sh = wetransfer._parse_url(url)
        assert tid == "abc123"
        assert sh == "def456"


# ── DiskWala ──────────────────────────────────────────────────────────────────

class TestDiskwalaProvider:
    VALID = [
        "https://diskwala.com/file/AbCdEfGh",
        "https://diskwala.com/share/xyz123",
    ]
    INVALID = ["https://google.com", "https://mega.nz/file/abc"]

    def test_can_handle_valid(self, diskwala):
        for url in self.VALID:
            assert diskwala.can_handle(url)

    def test_can_handle_invalid(self, diskwala):
        for url in self.INVALID:
            assert not diskwala.can_handle(url)


# ── URL validator ─────────────────────────────────────────────────────────────

class TestUrlValidator:
    def test_extract_urls(self):
        from utils.url_validator import extract_urls
        text = "Check this: https://drive.google.com/file/d/abc123/view and https://mega.nz/file/xyz"
        urls = extract_urls(text)
        assert len(urls) == 2

    def test_sanitize_url(self):
        from utils.url_validator import sanitize_url
        assert sanitize_url("https://example.com/file.mp4.") == "https://example.com/file.mp4"

    def test_is_valid_url(self):
        from utils.url_validator import is_valid_url
        assert is_valid_url("https://example.com")
        assert not is_valid_url("not a url")
        assert not is_valid_url("ftp://example.com")


# ── Provider registry ─────────────────────────────────────────────────────────

class TestProviderRegistry:
    def test_find_provider_google_drive(self):
        from providers import find_provider
        p = find_provider("https://drive.google.com/file/d/abc123XYZabc123XYZabc/view")
        assert p is not None
        assert p.name == "Google Drive"

    def test_find_provider_none(self):
        from providers import find_provider
        p = find_provider("https://example.com/random/page")
        assert p is None

    def test_find_provider_dropbox(self):
        from providers import find_provider
        p = find_provider("https://www.dropbox.com/s/abc123/file.mp4?dl=0")
        assert p is not None
        assert p.name == "Dropbox"




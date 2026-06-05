"""
LinkView007 – Utils Unit Tests
"""

import sys
import os
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestUrlValidator:
    def test_extract_single_url(self):
        from utils.url_validator import extract_urls
        urls = extract_urls("https://drive.google.com/file/d/abc123/view")
        assert urls == ["https://drive.google.com/file/d/abc123/view"]

    def test_extract_multiple_urls(self):
        from utils.url_validator import extract_urls
        text = "First: https://example.com/a and second: https://example.com/b"
        urls = extract_urls(text)
        assert len(urls) == 2

    def test_extract_no_url(self):
        from utils.url_validator import extract_urls
        assert extract_urls("hello world") == []

    def test_sanitize_trailing_dot(self):
        from utils.url_validator import sanitize_url
        assert sanitize_url("https://example.com/file.mp4.") == "https://example.com/file.mp4"

    def test_sanitize_trailing_comma(self):
        from utils.url_validator import sanitize_url
        assert sanitize_url("https://example.com/file,") == "https://example.com/file"

    def test_is_valid_url_https(self):
        from utils.url_validator import is_valid_url
        assert is_valid_url("https://drive.google.com/file/d/abc")

    def test_is_valid_url_http(self):
        from utils.url_validator import is_valid_url
        assert is_valid_url("http://example.com/file")

    def test_is_valid_url_rejects_ftp(self):
        from utils.url_validator import is_valid_url
        assert not is_valid_url("ftp://example.com/file")

    def test_is_valid_url_rejects_plain_text(self):
        from utils.url_validator import is_valid_url
        assert not is_valid_url("just some text")


class TestFormatters:
    def test_format_video_card_contains_filename(self):
        from utils.formatters import format_video_card
        from models import VideoInfo
        info = VideoInfo(
            title="My Video",
            filename="my_video.mp4",
            size="120 MB",
            direct_url="https://example.com/direct",
            provider="Google Drive",
        )
        card = format_video_card(info)
        assert "my\\_video\\.mp4" in card or "my_video.mp4" in card

    def test_format_video_card_contains_provider(self):
        from utils.formatters import format_video_card
        from models import VideoInfo
        info = VideoInfo(
            title="File",
            filename="file.zip",
            size="50 MB",
            direct_url="https://example.com/direct",
            provider="Dropbox",
        )
        card = format_video_card(info)
        assert "Dropbox" in card


class TestBaseProviderFormatSize:
    """Test the shared _format_size helper via a concrete provider."""

    def _get_provider(self):
        from providers.dropbox import DropboxProvider
        return DropboxProvider()

    def test_format_bytes(self):
        p = self._get_provider()
        assert "B" in p._format_size(512)

    def test_format_kb(self):
        p = self._get_provider()
        assert "KB" in p._format_size(2048)

    def test_format_mb(self):
        p = self._get_provider()
        assert "MB" in p._format_size(120 * 1024 * 1024)

    def test_format_none(self):
        p = self._get_provider()
        assert p._format_size(None) == "Unknown"

    def test_format_zero(self):
        p = self._get_provider()
        assert p._format_size(0) == "Unknown"

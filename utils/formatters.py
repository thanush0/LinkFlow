"""
LinkView007 – Message Formatters
"""

from models import VideoInfo


def format_video_card(info: VideoInfo) -> str:
    """Return the file info card shown to users."""
    icon = "🎬" if _is_video(info.filename) else "📁"
    lines = [
        f"{icon} *File Found*",
        f"",
        f"📄 *Name:* `{_escape(info.filename)}`",
        f"📦 *Size:* {_escape(info.size)}",
        f"🌐 *Provider:* {_escape(info.provider)}",
    ]
    if info.title and info.title != info.filename.rsplit(".", 1)[0]:
        lines.insert(1, f"🏷 *Title:* {_escape(info.title)}")
    return "\n".join(lines)


def _is_video(filename: str) -> bool:
    return filename.lower().rsplit(".", 1)[-1] in {
        "mp4", "mkv", "avi", "mov", "webm", "flv", "wmv", "m4v", "3gp",
    }


def _escape(text: str) -> str:
    """Escape MarkdownV2 special characters."""
    for ch in r"\_*[]()~`>#+-=|{}.!":
        text = text.replace(ch, f"\\{ch}")
    return text

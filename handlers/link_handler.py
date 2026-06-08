"""
LinkView007 - Link Handler
Handles incoming messages containing file-sharing URLs.
"""

import logging
import uuid
from typing import Optional

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, Message
from telegram.constants import ChatAction, ParseMode
from telegram.ext import ContextTypes

from database import db
from models import VideoInfo
from providers import ProviderError
from services.downloader import DownloaderService
from services.extractor import ExtractorService
from utils.formatters import format_video_card
from utils.url_validator import extract_urls, is_valid_url, sanitize_url

logger = logging.getLogger(__name__)
extractor = ExtractorService()

_CALLBACK_PAYLOADS_KEY = "callback_payloads"
_CALLBACK_PAYLOAD_LIMIT = 500


async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Process a user message that might contain a supported URL."""
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return

    text = message.text or message.caption or ""
    urls = [sanitize_url(u) for u in extract_urls(text) if is_valid_url(sanitize_url(u))]

    if not urls:
        await message.reply_text(
            "Please send a direct file-sharing link from a supported provider.",
            parse_mode=ParseMode.HTML,
        )
        return

    allowed = await db.check_rate_limit(user.id)
    if not allowed:
        await message.reply_text(
            "â³ You're sending too many requests. Please wait a minute and try again."
        )
        return

    await db.upsert_user(
        user.id,
        user.username or "",
        user.first_name or "",
        user.last_name or "",
    )

    url = urls[0]
    status_msg: Optional[Message] = await message.reply_text("ðŸ” Analysing linkâ€¦")

    try:
        await context.bot.send_chat_action(message.chat_id, ChatAction.TYPING)
        info = await extractor.extract(url, user.id)
        keyboard = _build_keyboard(context, url, info)
        card = format_video_card(info)

        if status_msg:
            await status_msg.edit_text(card, parse_mode=ParseMode.MARKDOWN_V2, reply_markup=keyboard)
        else:
            await message.reply_text(card, parse_mode=ParseMode.MARKDOWN_V2, reply_markup=keyboard)

    except (ValueError, ProviderError) as exc:
        err_text = f"âŒ {exc}"
        await db.log_request(user.id, url, None, "error", str(exc))
        if status_msg:
            await status_msg.edit_text(err_text)
        else:
            await message.reply_text(err_text)

    except Exception as exc:
        logger.exception("Unhandled error in handle_link: %s", exc)
        await db.log_request(user.id, url, None, "error", str(exc))
        if status_msg:
            await status_msg.edit_text("âŒ An unexpected error occurred. Please try again later.")
        else:
            await message.reply_text("âŒ An unexpected error occurred. Please try again later.")


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle InlineKeyboard button presses."""
    query = update.callback_query
    if not query:
        return
    await query.answer()

    data = query.data or ""
    user = update.effective_user
    chat_id = query.message.chat_id
    reply_to = query.message.message_id

    if ":" not in data:
        return

    action, token = data.split(":", 1)
    payload = _pop_callback_payload(context, token)
    if not payload:
        await query.message.reply_text("âŒ This button expired. Please send the link again.")
        return

    url = payload["url"]

    if action == "direct_link":
        await query.message.reply_text(
            f"ðŸ”— *Direct Link:*\n`{payload['direct_url']}`",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    if action not in ("watch", "download"):
        return

    status = await query.message.reply_text("â¬‡ï¸ Preparing fileâ€¦")
    try:
        info = await extractor.extract(url, user.id)
        downloader = DownloaderService(context.bot)

        await context.bot.send_chat_action(chat_id, ChatAction.UPLOAD_DOCUMENT)
        result = await downloader.send_to_telegram(chat_id, info, reply_to, status_message=status)

        if result.success:
            if result.file_id:
                await db.update_file_id(url, result.file_id)
            await status.delete()
        else:
            await status.edit_text(f"❌ Could not send file: {result.error}")



    except (ValueError, ProviderError) as exc:
        await status.edit_text(f"âŒ {exc}")
    except Exception as exc:
        logger.exception("Callback error: %s", exc)
        await status.edit_text("âŒ Unexpected error. Please try again.")


def _build_keyboard(context: ContextTypes.DEFAULT_TYPE, url: str, info: VideoInfo) -> InlineKeyboardMarkup:
    """Build the file action keyboard."""
    token_watch = _store_callback_payload(
        context,
        {"action": "watch", "url": url, "direct_url": info.direct_url},
    )
    token_download = _store_callback_payload(
        context,
        {"action": "download", "url": url, "direct_url": info.direct_url},
    )
    token_direct = _store_callback_payload(
        context,
        {"action": "direct_link", "url": url, "direct_url": info.direct_url},
    )

    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("▶ Watch", callback_data=f"watch:{token_watch}"),
                InlineKeyboardButton("⬇ Download", callback_data=f"download:{token_download}"),
            ],
            [
                InlineKeyboardButton("🔗 Direct Link", callback_data=f"direct_link:{token_direct}"),
            ],
        ]
    )


def _store_callback_payload(context: ContextTypes.DEFAULT_TYPE, payload: dict) -> str:
    """Store a short-lived callback payload and return a compact token."""
    store = context.application.bot_data.setdefault(_CALLBACK_PAYLOADS_KEY, {})
    token = uuid.uuid4().hex[:12]
    store[token] = payload

    if len(store) > _CALLBACK_PAYLOAD_LIMIT:
        for oldest in list(store.keys())[: len(store) - _CALLBACK_PAYLOAD_LIMIT]:
            store.pop(oldest, None)

    return token


def _pop_callback_payload(context: ContextTypes.DEFAULT_TYPE, token: str) -> dict | None:
    store = context.application.bot_data.get(_CALLBACK_PAYLOADS_KEY, {})
    return store.pop(token, None)

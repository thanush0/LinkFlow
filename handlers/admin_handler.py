"""
LinkView007 – Admin Handlers
Admin-only commands: /stats, /users, /cache, /health, /broadcast.
Only users whose ID is in config.ADMIN_IDS may use these.
"""

import logging
import asyncio
from typing import List

from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from config import config
from database import db

logger = logging.getLogger(__name__)


# ── Decorator ─────────────────────────────────────────────────────────────────

def admin_only(func):
    """Reject non-admin callers with a silent warning."""
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        if not user or user.id not in config.ADMIN_IDS:
            await update.message.reply_text("⛔ Unauthorised.")
            logger.warning("Unauthorised admin command attempt by user_id=%s", user.id if user else "?")
            return
        return await func(update, context)
    return wrapper


# ── /stats ────────────────────────────────────────────────────────────────────

@admin_only
async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show bot-wide statistics."""
    stats = await db.get_full_stats()
    text = (
        "📊 *Bot Statistics*\n\n"
        f"👥 Total users: `{stats['total_users']}`\n"
        f"🟢 Active \\(24h\\): `{stats['active_24h']}`\n"
        f"📦 Cached videos: `{stats['cached_videos']}`\n"
        f"📨 Total requests: `{stats['total_requests']}`\n"
        f"✅ Successful: `{stats['successful_requests']}`\n"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN_V2)


# ── /users ────────────────────────────────────────────────────────────────────

@admin_only
async def cmd_users(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show top users by request count."""
    async with db._db.execute(
        "SELECT user_id, username, first_name, requests, last_seen "
        "FROM users ORDER BY requests DESC LIMIT 20"
    ) as cur:
        rows = await cur.fetchall()

    if not rows:
        await update.message.reply_text("No users yet.")
        return

    lines = ["👥 *Top Users*\n"]
    for i, row in enumerate(rows, 1):
        uname = f"@{row['username']}" if row["username"] else row["first_name"] or str(row["user_id"])
        lines.append(f"{i}\\. {_esc(uname)} — `{row['requests']}` requests")
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN_V2)


# ── /cache ────────────────────────────────────────────────────────────────────

@admin_only
async def cmd_cache(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Clear expired cache entries."""
    deleted = await db.clear_old_cache()
    await update.message.reply_text(
        f"🗑 Cache cleaned\\. Removed `{deleted}` expired entries\\.",
        parse_mode=ParseMode.MARKDOWN_V2,
    )


# ── /health ───────────────────────────────────────────────────────────────────

@admin_only
async def cmd_health(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Perform a quick health check."""
    import sys, platform
    py_ver = sys.version.split()[0]
    plat = platform.system()

    # DB ping
    try:
        await db.get_full_stats()
        db_status = "✅ OK"
    except Exception as exc:
        db_status = f"❌ {exc}"

    text = (
        "🩺 *Health Check*\n\n"
        f"🐍 Python: `{_esc(py_ver)}`\n"
        f"🖥 Platform: `{_esc(plat)}`\n"
        f"🗄 Database: {db_status}\n"
        f"🤖 Bot: ✅ Running\n"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN_V2)


# ── /broadcast ────────────────────────────────────────────────────────────────

@admin_only
async def cmd_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Broadcast a message to all users.
    Usage: /broadcast Your message here
    """
    if not context.args:
        await update.message.reply_text(
            "Usage: `/broadcast Your message here`",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    broadcast_text = " ".join(context.args)
    user_ids: List[int] = await db.get_all_user_ids()

    if not user_ids:
        await update.message.reply_text("No users to broadcast to.")
        return

    status_msg = await update.message.reply_text(
        f"📢 Broadcasting to {len(user_ids)} users…"
    )

    sent = failed = 0
    for uid in user_ids:
        try:
            await context.bot.send_message(chat_id=uid, text=broadcast_text)
            sent += 1
        except Exception as exc:
            logger.warning("Broadcast failed for user %s: %s", uid, exc)
            failed += 1
        await asyncio.sleep(0.05)   # avoid hitting flood limits

    await status_msg.edit_text(
        f"📢 Broadcast complete\\.\n✅ Sent: `{sent}`\n❌ Failed: `{failed}`",
        parse_mode=ParseMode.MARKDOWN_V2,
    )


# ── Helper ────────────────────────────────────────────────────────────────────

def _esc(text: str) -> str:
    for ch in r"\_*[]()~`>#+-=|{}.!":
        text = text.replace(ch, f"\\{ch}")
    return text

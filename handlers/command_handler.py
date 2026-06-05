"""
LinkView007 – Command Handlers
Handles /start, /help, /cancel user commands.
"""

import logging

from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

logger = logging.getLogger(__name__)

HELP_TEXT = """
🤖 *LinkView007 — File Link Bot*

Send me any supported file\\-sharing link and I'll let you:
▶ *Watch* the video directly in Telegram
⬇ *Download* the file
🔗 Get a *direct download link*

*Supported Providers:*
• Google Drive
• Dropbox
• OneDrive
• MediaFire
• MEGA
• YouTube
• TeraBox
• pCloud
• SendGB
• WeTransfer
• DiskWala

*How to use:*
Just paste a link in the chat\\. That's it\\!

*Commands:*
/start — Welcome message
/help — Show this help
/cancel — Cancel current operation
"""


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    name = user.first_name if user else "there"
    await update.message.reply_text(
        f"👋 Hi *{name}*\\!\n\n"
        "I can extract and send you files from Google Drive, Dropbox, "
        "MEGA, MediaFire, YouTube, pCloud, OneDrive, TeraBox, WeTransfer, SendGB, and DiskWala\\.\n\n"
        "Just send me a link to get started\\!\n\n"
        "Type /help for more info\\.",
        parse_mode=ParseMode.MARKDOWN_V2,
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HELP_TEXT, parse_mode=ParseMode.MARKDOWN_V2)


async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("✅ Operation cancelled.")





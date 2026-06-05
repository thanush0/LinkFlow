"""
LinkView007 – Bot Initialisation
Builds the Application, registers all handlers, and exposes
start_polling() / start_webhook() for use by main.py.
"""

import logging

from telegram import Update, BotCommand
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)

from config import config
from database import db
from utils.logger import setup_logging

from handlers.command_handler import cmd_start, cmd_help, cmd_cancel
from handlers.admin_handler import (
    cmd_stats, cmd_users, cmd_cache, cmd_health, cmd_broadcast,
)
from handlers.link_handler import handle_link, handle_callback

setup_logging()
logger = logging.getLogger(__name__)


def build_application() -> Application:
    """Construct and configure the PTB Application."""
    config.validate()

    app = (
        ApplicationBuilder()
        .token(config.BOT_TOKEN)
        .build()
    )

    # ── User commands ──────────────────────────────────────────────────────
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("cancel", cmd_cancel))

    # ── Admin commands ─────────────────────────────────────────────────────
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(CommandHandler("users", cmd_users))
    app.add_handler(CommandHandler("cache", cmd_cache))
    app.add_handler(CommandHandler("health", cmd_health))
    app.add_handler(CommandHandler("broadcast", cmd_broadcast))

    # ── URL messages ───────────────────────────────────────────────────────
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link))

    # ── Inline button callbacks ────────────────────────────────────────────
    app.add_handler(CallbackQueryHandler(handle_callback))

    # ── Post-init: set bot commands menu ──────────────────────────────────
    app.post_init = _set_bot_commands

    return app


async def _set_bot_commands(application: Application) -> None:
    """Register commands visible in the Telegram menu."""
    await application.bot.set_my_commands([
        BotCommand("start", "Welcome & introduction"),
        BotCommand("help", "How to use the bot"),
        BotCommand("cancel", "Cancel current operation"),
    ])
    logger.info("Bot commands registered.")


async def start_polling() -> None:
    """Run the bot in long-polling mode (development / simple deployment)."""
    app = build_application()
    logger.info("Starting bot in polling mode…")

    await db.connect()
    async with app:
        await app.initialize()
        await app.start()
        await app.updater.start_polling(drop_pending_updates=True)

        # Block until Ctrl-C
        import asyncio
        stop_event = asyncio.Event()
        try:
            await stop_event.wait()
        except (KeyboardInterrupt, SystemExit):
            pass
        finally:
            await app.updater.stop()
            await app.stop()
            await app.shutdown()
            await db.close()


def get_application() -> Application:
    """Return a configured Application (used by FastAPI webhook integration)."""
    return build_application()

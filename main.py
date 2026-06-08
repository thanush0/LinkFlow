"""
LinkView007 – FastAPI Entry Point
Runs the FastAPI web server.  Supports two modes:
  • Webhook mode  (WEBHOOK_URL set): Telegram pushes updates via HTTPS POST.
  • Polling mode  (no WEBHOOK_URL):  Bot polls Telegram directly (simpler).

Start with:
    python main.py
or (production):
    uvicorn main:app --host 0.0.0.0 --port 8000
"""

import asyncio
import logging
import json
import os
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request, Response, HTTPException, Depends
from fastapi.responses import JSONResponse
from telegram import Update

from config import config
from database import db
from utils.logger import setup_logging
from bot import get_application

setup_logging()
logger = logging.getLogger(__name__)

# PTB's polling updater logs NetworkError at ERROR level for every transient
# connection blip (httpx.ReadError, timeouts, etc.) even though it retries
# automatically.  Downgrade those to DEBUG so the log stays clean.
import logging as _logging


class _PollingNetworkFilter(_logging.Filter):
    """Suppress noisy but harmless polling NetworkError entries."""

    _NOISE = ("httpx.ReadError", "httpx.ConnectError", "httpx.TimeoutException")

    def filter(self, record: _logging.LogRecord) -> bool:
        if record.levelno == _logging.ERROR and record.name == "telegram.ext.Updater":
            msg = record.getMessage()
            if any(noise in msg for noise in self._NOISE):
                record.levelno = _logging.DEBUG
                record.levelname = "DEBUG"
        return True


_logging.getLogger("telegram.ext.Updater").addFilter(_PollingNetworkFilter())

_ptb_app = None   # PTB Application singleton


# ── Lifecycle ─────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    global _ptb_app
    # --- Startup ---
    config.validate()
    await db.connect()
    logger.info("Database connected.")

    _ptb_app = get_application()
    await _ptb_app.initialize()

    if config.WEBHOOK_URL:
        webhook_url = f"{config.WEBHOOK_URL.rstrip('/')}{config.WEBHOOK_PATH}"
        await _ptb_app.bot.set_webhook(
            url=webhook_url,
            secret_token=config.WEBHOOK_SECRET or None,
            drop_pending_updates=True,
        )
        logger.info("Webhook set to %s", webhook_url)
    else:
        # Start polling in background
        await _ptb_app.updater.start_polling(drop_pending_updates=True)
        logger.info("Bot started in polling mode.")

    await _ptb_app.start()
    logger.info("LinkView007 started.")

    yield

    # --- Shutdown ---
    if _ptb_app:
        if config.WEBHOOK_URL:
            await _ptb_app.bot.delete_webhook()
        else:
            await _ptb_app.updater.stop()
        await _ptb_app.stop()
        await _ptb_app.shutdown()
    await db.close()
    logger.info("LinkView007 stopped.")


# ── FastAPI app ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="LinkView007",
    description="Telegram bot API for file-link extraction.",
    version="1.0.0",
    docs_url="/docs" if os.getenv("ENV") != "production" else None,
    lifespan=lifespan,
)


# ── Webhook endpoint ──────────────────────────────────────────────────────────

@app.post(config.WEBHOOK_PATH)
async def telegram_webhook(request: Request) -> Response:
    """Receive updates from Telegram."""
    # Optional secret-token validation
    if config.WEBHOOK_SECRET:
        token = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if token != config.WEBHOOK_SECRET:
            raise HTTPException(status_code=403, detail="Invalid secret token.")

    body = await request.body()
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON.")

    update = Update.de_json(data, _ptb_app.bot)
    await _ptb_app.process_update(update)
    return Response(status_code=200)


# ── Health / admin REST endpoints ─────────────────────────────────────────────

@app.get("/health")
async def health() -> JSONResponse:
    return JSONResponse({"status": "ok", "bot": config.BOT_USERNAME})


@app.get("/api/stats")
async def api_stats(request: Request) -> JSONResponse:
    _require_admin_header(request)
    stats = await db.get_full_stats()
    return JSONResponse(stats)


@app.delete("/api/cache")
async def api_clear_cache(request: Request) -> JSONResponse:
    _require_admin_header(request)
    deleted = await db.clear_old_cache()
    return JSONResponse({"deleted": deleted})


# ── Helper ────────────────────────────────────────────────────────────────────

def _require_admin_header(request: Request) -> None:
    """Very simple shared-secret check for REST admin endpoints."""
    secret = config.WEBHOOK_SECRET
    if secret:
        provided = request.headers.get("X-Admin-Token", "")
        if provided != secret:
            raise HTTPException(status_code=403, detail="Forbidden.")


# ── Dev runner ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=config.API_HOST,
        port=config.API_PORT,
        reload=False,
        log_level=config.LOG_LEVEL.lower(),
    )
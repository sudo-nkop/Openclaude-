"""Entry point — starts all enabled channels concurrently."""
from __future__ import annotations

import asyncio
import sys

from .core.agent import Agent
from .core.config import settings


async def _run() -> None:
    if not settings.gemini_api_key:
        print("ERROR: GEMINI_API_KEY is not set. Copy .env.example to .env and fill it in.")
        sys.exit(1)

    agent = Agent()
    tasks: list[asyncio.Task] = []

    if settings.telegram_enabled:
        if not settings.telegram_bot_token:
            print("WARN: TELEGRAM_ENABLED=true but TELEGRAM_BOT_TOKEN is missing — skipping.")
        else:
            from .channels.telegram_bot import TelegramChannel
            tasks.append(asyncio.create_task(TelegramChannel(agent).start(), name="telegram"))
            print(f"[Telegram] Started (model={settings.gemini_model})")

    if settings.discord_enabled:
        if not settings.discord_bot_token:
            print("WARN: DISCORD_ENABLED=true but DISCORD_BOT_TOKEN is missing — skipping.")
        else:
            from .channels.discord_bot import DiscordChannel
            tasks.append(asyncio.create_task(DiscordChannel(agent).start(), name="discord"))
            print(f"[Discord] Starting… (model={settings.gemini_model})")

    if settings.whatsapp_enabled:
        if not (settings.twilio_account_sid and settings.twilio_auth_token):
            print("WARN: WHATSAPP_ENABLED=true but Twilio credentials are missing — skipping.")
        else:
            from .channels.whatsapp import WhatsAppChannel
            tasks.append(asyncio.create_task(WhatsAppChannel(agent).start(), name="whatsapp"))
            print(f"[WhatsApp] Webhook listening on :{settings.whatsapp_webhook_port} (model={settings.gemini_model})")

    if not tasks:
        print(
            "No channels are enabled. Set TELEGRAM_ENABLED=true, DISCORD_ENABLED=true, "
            "or WHATSAPP_ENABLED=true in your .env file."
        )
        sys.exit(1)

    try:
        await asyncio.gather(*tasks)
    except asyncio.CancelledError:
        pass


def cli() -> None:
    try:
        asyncio.run(_run())
    except KeyboardInterrupt:
        print("\nShutting down.")

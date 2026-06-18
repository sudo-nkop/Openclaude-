"""Telegram channel adapter."""
from __future__ import annotations

import asyncio
import os
from pathlib import Path

from telegram import Update, Document, PhotoSize
from telegram.constants import ChatAction, ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from ..core.agent import Agent
from ..core.config import settings
from .base import BaseChannel

MAX_MSG = 4096  # Telegram text limit


def _split(text: str, limit: int = MAX_MSG) -> list[str]:
    parts = []
    while text:
        parts.append(text[:limit])
        text = text[limit:]
    return parts


class TelegramChannel(BaseChannel):
    def __init__(self, agent: Agent) -> None:
        self._agent = agent
        self._app = Application.builder().token(settings.telegram_bot_token).build()
        self._app.add_handler(CommandHandler("start", self._cmd_start))
        self._app.add_handler(CommandHandler("reset", self._cmd_reset))
        self._app.add_handler(CommandHandler("help", self._cmd_help))
        self._app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self._on_text))
        self._app.add_handler(MessageHandler(filters.Document.ALL | filters.PHOTO, self._on_file))

    async def _cmd_start(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await update.message.reply_text(
            "👋 Hi! I'm **OpenClaude** — an AI coding assistant powered by Gemini.\n\n"
            "Send me code, questions, or files and I'll help you build things.\n"
            "Use /reset to start a fresh conversation.",
            parse_mode=ParseMode.MARKDOWN,
        )

    async def _cmd_help(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await update.message.reply_text(
            "*Commands*\n"
            "/start — welcome message\n"
            "/reset — clear conversation history\n"
            "/help — this message\n\n"
            "Send any text or attach files (code, docs, images) and I'll analyse them.",
            parse_mode=ParseMode.MARKDOWN,
        )

    async def _cmd_reset(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        uid = str(update.effective_user.id)
        self._agent.reset("telegram", uid)
        await update.message.reply_text("Conversation cleared. Fresh start!")

    async def _on_text(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        uid = str(update.effective_user.id)
        text = update.message.text or ""
        await update.message.chat.send_action(ChatAction.TYPING)
        response = await self._agent.handle("telegram", uid, text)
        await self._send_response(update, response)

    async def _on_file(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        uid = str(update.effective_user.id)
        workspace = settings.workspaces_dir / "telegram" / uid
        workspace.mkdir(parents=True, exist_ok=True)
        caption = update.message.caption or "Analyse this file."

        saved: list[Path] = []

        if update.message.document:
            doc: Document = update.message.document
            tg_file = await ctx.bot.get_file(doc.file_id)
            dest = workspace / (doc.file_name or "attachment")
            await tg_file.download_to_drive(str(dest))
            saved.append(dest)

        elif update.message.photo:
            photo: PhotoSize = update.message.photo[-1]  # largest
            tg_file = await ctx.bot.get_file(photo.file_id)
            dest = workspace / f"{photo.file_id}.jpg"
            await tg_file.download_to_drive(str(dest))
            saved.append(dest)

        await update.message.chat.send_action(ChatAction.TYPING)
        response = await self._agent.handle("telegram", uid, caption, attachment_paths=saved)
        await self._send_response(update, response)

    async def _send_response(self, update: Update, response) -> None:
        for chunk in _split(response.text or "(no response)"):
            await update.message.reply_text(chunk)

        for fpath in response.new_files:
            if fpath.exists():
                with open(fpath, "rb") as f:
                    await update.message.reply_document(document=f, filename=fpath.name)

    async def start(self) -> None:
        await self._app.initialize()
        await self._app.start()
        await self._app.updater.start_polling(drop_pending_updates=True)
        # Keep running until cancelled
        await asyncio.Event().wait()

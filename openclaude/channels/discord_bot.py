"""Discord channel adapter."""
from __future__ import annotations

import asyncio
import io
from pathlib import Path

import discord
from discord.ext import commands

from ..core.agent import Agent
from ..core.config import settings
from .base import BaseChannel

MAX_MSG = 1900  # leave headroom under Discord's 2000-char limit


def _split(text: str, limit: int = MAX_MSG) -> list[str]:
    parts = []
    while text:
        parts.append(text[:limit])
        text = text[limit:]
    return parts


class OpenClaudeBot(commands.Bot):
    def __init__(self, agent: Agent) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents)
        self._agent = agent

    async def on_ready(self) -> None:
        print(f"[Discord] Logged in as {self.user} (id={self.user.id})")

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot:
            return
        await self.process_commands(message)
        if message.content.startswith(self.command_prefix):
            return

        uid = str(message.author.id)
        channel_name = f"discord-{message.guild.id if message.guild else 'dm'}"
        workspace = settings.workspaces_dir / "discord" / uid
        workspace.mkdir(parents=True, exist_ok=True)

        saved: list[Path] = []
        for att in message.attachments:
            dest = workspace / att.filename
            data = await att.read()
            dest.write_bytes(data)
            saved.append(dest)

        text = message.content or ("Analyse the attached file(s)." if saved else "")
        if not text:
            return

        async with message.channel.typing():
            response = await self._agent.handle("discord", uid, text, attachment_paths=saved or None)

        for chunk in _split(response.text or "(no response)"):
            await message.channel.send(chunk)

        for fpath in response.new_files:
            if fpath.exists():
                await message.channel.send(
                    f"📄 `{fpath.name}`",
                    file=discord.File(str(fpath), filename=fpath.name),
                )

    @commands.command(name="reset")
    async def cmd_reset(self, ctx: commands.Context) -> None:
        self._agent.reset("discord", str(ctx.author.id))
        await ctx.send("Conversation cleared. Fresh start!")

    @commands.command(name="help_oc")
    async def cmd_help(self, ctx: commands.Context) -> None:
        await ctx.send(
            "**OpenClaude** — AI coding assistant powered by Gemini\n"
            "`!reset` — clear conversation history\n"
            "`!help_oc` — this message\n\n"
            "Just send a message or attach files to get started."
        )


class DiscordChannel(BaseChannel):
    def __init__(self, agent: Agent) -> None:
        self._bot = OpenClaudeBot(agent)

    async def start(self) -> None:
        await self._bot.start(settings.discord_bot_token)

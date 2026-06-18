"""WhatsApp channel adapter via Twilio + FastAPI webhook."""
from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, Form, Request, Response
from twilio.rest import Client as TwilioClient

from ..core.agent import Agent
from ..core.config import settings
from .base import BaseChannel


class WhatsAppChannel(BaseChannel):
    def __init__(self, agent: Agent) -> None:
        self._agent = agent
        self._twilio = TwilioClient(settings.twilio_account_sid, settings.twilio_auth_token)
        self._app = FastAPI(title="OpenClaude WhatsApp Webhook")
        self._app.add_api_route("/webhook", self._webhook, methods=["POST"])

    async def _send(self, to: str, body: str, media_url: str | None = None) -> None:
        kwargs = dict(from_=settings.twilio_whatsapp_from, to=to, body=body)
        if media_url:
            kwargs["media_url"] = [media_url]
        await asyncio.to_thread(self._twilio.messages.create, **kwargs)

    async def _webhook(
        self,
        request: Request,
        From: str = Form(...),
        Body: str = Form(""),
        NumMedia: str = Form("0"),
        **kwargs,
    ) -> Response:
        form = await request.form()
        uid = From.replace("whatsapp:", "").replace("+", "")
        workspace = settings.workspaces_dir / "whatsapp" / uid
        workspace.mkdir(parents=True, exist_ok=True)

        saved: list[Path] = []
        num_media = int(NumMedia)
        async with httpx.AsyncClient() as client:
            for i in range(num_media):
                media_url = form.get(f"MediaUrl{i}", "")
                content_type = form.get(f"MediaContentType{i}", "application/octet-stream")
                ext = content_type.split("/")[-1].split(";")[0]
                if media_url:
                    r = await client.get(
                        media_url,
                        auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                    )
                    dest = workspace / f"media_{i}.{ext}"
                    dest.write_bytes(r.content)
                    saved.append(dest)

        text = Body or ("Analyse the attached file(s)." if saved else "")
        if not text:
            return Response(content="", media_type="text/xml")

        response = await self._agent.handle("whatsapp", uid, text, attachment_paths=saved or None)

        reply = response.text or "(no response)"
        # Split to fit WhatsApp's ~1600 char limit
        chunks = [reply[i : i + 1500] for i in range(0, len(reply), 1500)]
        for chunk in chunks:
            await self._send(From, chunk)

        # Note: sending files back over WhatsApp requires a publicly accessible URL.
        # If you have a public server, host files and send the URL.
        if response.new_files:
            names = ", ".join(f.name for f in response.new_files)
            await self._send(From, f"Files created/modified in your workspace: {names}")

        return Response(content="", media_type="text/xml")

    async def start(self) -> None:
        config = uvicorn.Config(
            self._app,
            host="0.0.0.0",
            port=settings.whatsapp_webhook_port,
            log_level="info",
        )
        server = uvicorn.Server(config)
        await server.serve()

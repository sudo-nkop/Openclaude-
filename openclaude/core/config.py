from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    # Telegram
    telegram_enabled: bool = False
    telegram_bot_token: str = ""

    # Discord
    discord_enabled: bool = False
    discord_bot_token: str = ""

    # WhatsApp / Twilio
    whatsapp_enabled: bool = False
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_whatsapp_from: str = "whatsapp:+14155238886"
    whatsapp_webhook_port: int = 8080

    # Agent
    workspaces_dir: Path = Path("./workspaces")
    allow_shell_autorun: bool = False
    shell_timeout: int = 30
    max_tool_iterations: int = 10


settings = Settings()

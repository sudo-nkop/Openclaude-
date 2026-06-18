# OpenClaude

An AI coding assistant powered by **Google Gemini**, accessible from **Telegram**, **Discord**, and **WhatsApp**. Think Claude Code, but remote-first and open.

## Features

- Full agentic loop with tool use (read/write files, run shell commands, search code)
- Per-user sandboxed workspaces
- Send and receive files through any supported channel
- Configurable Gemini model (flash, pro, etc.)
- Shell command confirmation gate for safety

---

## Quick Start

### 1. Clone & install

```bash
git clone https://github.com/sudo-nkop/openclaude-.git
cd openclaude-
pip install -e .
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env with your API keys
```

### 3. Run

```bash
openclaude
```

---

## Getting API Keys

### Gemini API Key
1. Go to [Google AI Studio](https://aistudio.google.com/app/apikey)
2. Create an API key
3. Set `GEMINI_API_KEY=your_key` in `.env`

### Telegram Bot
1. Message [@BotFather](https://t.me/BotFather) on Telegram
2. `/newbot` → follow prompts → copy the token
3. Set `TELEGRAM_ENABLED=true` and `TELEGRAM_BOT_TOKEN=your_token` in `.env`

### Discord Bot
1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. New Application → Bot → Reset Token → copy token
3. Under OAuth2 → URL Generator: select `bot` scope + `Send Messages`, `Read Message History`, `Attach Files` permissions
4. Invite the bot to your server via the generated URL
5. Enable **Message Content Intent** under Bot → Privileged Gateway Intents
6. Set `DISCORD_ENABLED=true` and `DISCORD_BOT_TOKEN=your_token` in `.env`

### WhatsApp (via Twilio)
1. Sign up at [twilio.com](https://www.twilio.com)
2. Go to Messaging → Try it out → Send a WhatsApp message (sandbox)
3. Note your Account SID and Auth Token from the Console Dashboard
4. Set `WHATSAPP_ENABLED=true` and fill in the Twilio env vars in `.env`
5. Point Twilio's webhook to `http://your-server:8080/webhook`
   - For local testing use [ngrok](https://ngrok.com): `ngrok http 8080`

---

## Channel Usage

### Telegram
| Action | How |
|--------|-----|
| Ask a question | Send any text |
| Upload a file | Attach document/photo + optional caption |
| Get modified files back | Agent sends them automatically |
| Reset conversation | `/reset` |

### Discord
| Action | How |
|--------|-----|
| Ask a question | Send any message in a channel the bot can see |
| Upload a file | Attach file to your message |
| Reset conversation | `!reset` |

### WhatsApp
| Action | How |
|--------|-----|
| Ask a question | Send any message to the Twilio number |
| Upload a file | Send media message |
| Reset conversation | Send "reset" (feature coming soon) |

---

## Agent Tools

The AI has access to these tools in your workspace:

| Tool | Description |
|------|-------------|
| `read_file` | Read any file in your workspace |
| `write_file` | Create or overwrite a file |
| `list_files` | List all files in the workspace |
| `delete_file` | Delete a file |
| `search_code` | Grep for patterns across files |
| `run_shell` | Run shell commands (requires confirmation by default) |

---

## Configuration Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `GEMINI_API_KEY` | — | **Required.** Your Gemini API key |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Model to use |
| `TELEGRAM_ENABLED` | `false` | Enable Telegram channel |
| `TELEGRAM_BOT_TOKEN` | — | Bot token from BotFather |
| `DISCORD_ENABLED` | `false` | Enable Discord channel |
| `DISCORD_BOT_TOKEN` | — | Bot token from Discord Dev Portal |
| `WHATSAPP_ENABLED` | `false` | Enable WhatsApp channel |
| `TWILIO_ACCOUNT_SID` | — | Twilio Account SID |
| `TWILIO_AUTH_TOKEN` | — | Twilio Auth Token |
| `TWILIO_WHATSAPP_FROM` | `whatsapp:+14155238886` | Twilio sandbox number |
| `WHATSAPP_WEBHOOK_PORT` | `8080` | Port for WhatsApp webhook server |
| `WORKSPACES_DIR` | `./workspaces` | Root directory for user workspaces |
| `ALLOW_SHELL_AUTORUN` | `false` | Skip confirmation for shell commands |
| `SHELL_TIMEOUT` | `30` | Seconds before shell command times out |
| `MAX_TOOL_ITERATIONS` | `10` | Max agent tool loop iterations per message |

---

## Architecture

```
openclaude/
├── core/
│   ├── agent.py        # Gemini agentic loop with function calling
│   ├── tools.py        # File I/O, shell, grep tools
│   ├── session.py      # Per-user conversation history
│   └── config.py       # Settings via env vars
├── channels/
│   ├── base.py         # Abstract channel interface
│   ├── telegram_bot.py # Telegram adapter (python-telegram-bot)
│   ├── discord_bot.py  # Discord adapter (discord.py)
│   └── whatsapp.py     # WhatsApp adapter (Twilio + FastAPI)
└── main.py             # Starts all enabled channels concurrently
```

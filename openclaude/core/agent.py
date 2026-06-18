"""Gemini-powered agentic loop."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from pathlib import Path
from typing import AsyncIterator

import google.generativeai as genai
from google.generativeai import protos

from .config import settings
from .session import Session, SessionStore
from .tools import WorkspaceTools

# ── Gemini tool declarations ───────────────────────────────────────────────────

_TOOL_DECLARATIONS = genai.protos.Tool(
    function_declarations=[
        protos.FunctionDeclaration(
            name="read_file",
            description="Read the contents of a file in the workspace.",
            parameters=protos.Schema(
                type=protos.Type.OBJECT,
                properties={"path": protos.Schema(type=protos.Type.STRING, description="Relative path to the file")},
                required=["path"],
            ),
        ),
        protos.FunctionDeclaration(
            name="write_file",
            description="Write or overwrite a file in the workspace.",
            parameters=protos.Schema(
                type=protos.Type.OBJECT,
                properties={
                    "path": protos.Schema(type=protos.Type.STRING, description="Relative path to the file"),
                    "content": protos.Schema(type=protos.Type.STRING, description="Full file content to write"),
                },
                required=["path", "content"],
            ),
        ),
        protos.FunctionDeclaration(
            name="list_files",
            description="List all files in the workspace or a subdirectory.",
            parameters=protos.Schema(
                type=protos.Type.OBJECT,
                properties={"directory": protos.Schema(type=protos.Type.STRING, description="Subdirectory (default '.')")},
            ),
        ),
        protos.FunctionDeclaration(
            name="delete_file",
            description="Delete a file from the workspace.",
            parameters=protos.Schema(
                type=protos.Type.OBJECT,
                properties={"path": protos.Schema(type=protos.Type.STRING, description="Relative path to the file")},
                required=["path"],
            ),
        ),
        protos.FunctionDeclaration(
            name="search_code",
            description="Search for a pattern (regex) across files using grep.",
            parameters=protos.Schema(
                type=protos.Type.OBJECT,
                properties={
                    "pattern": protos.Schema(type=protos.Type.STRING, description="Regex pattern"),
                    "directory": protos.Schema(type=protos.Type.STRING, description="Directory to search (default '.')"),
                },
                required=["pattern"],
            ),
        ),
        protos.FunctionDeclaration(
            name="run_shell",
            description="Run a shell command inside the workspace directory.",
            parameters=protos.Schema(
                type=protos.Type.OBJECT,
                properties={"command": protos.Schema(type=protos.Type.STRING, description="Shell command to execute")},
                required=["command"],
            ),
        ),
    ]
)

_SYSTEM_PROMPT = """You are OpenClaude, an expert AI coding assistant — like Claude Code but running on Gemini.
You have a personal workspace for each user where you can read/write files, search code, and run shell commands.
Workspace path: {workspace}

Guidelines:
- Be concise. Use tools to do real work, not just describe it.
- When writing code, always write_file so the user gets the actual file.
- For shell commands that install packages or run builds, use run_shell.
- After completing tasks, briefly summarise what you did.
- If you create or modify files the user might want to download, mention them by name.
"""


@dataclass
class AgentResponse:
    text: str
    new_files: list[Path] = field(default_factory=list)
    awaiting_confirmation: str | None = None  # shell command needing user OK


class Agent:
    def __init__(self) -> None:
        genai.configure(api_key=settings.gemini_api_key)
        self._model = genai.GenerativeModel(
            model_name=settings.gemini_model,
            tools=[_TOOL_DECLARATIONS],
        )
        self._sessions = SessionStore()

    def _workspace(self, channel: str, user_id: str) -> Path:
        p = settings.workspaces_dir / channel / user_id
        p.mkdir(parents=True, exist_ok=True)
        return p

    def _session_key(self, channel: str, user_id: str) -> str:
        return f"{channel}:{user_id}"

    def reset(self, channel: str, user_id: str) -> None:
        self._sessions.clear(self._session_key(channel, user_id))

    async def handle(
        self,
        channel: str,
        user_id: str,
        message: str,
        attachment_paths: list[Path] | None = None,
    ) -> AgentResponse:
        key = self._session_key(channel, user_id)
        session = self._sessions.get(key)
        workspace = self._workspace(channel, user_id)
        tools = WorkspaceTools(
            workspace,
            allow_shell_autorun=settings.allow_shell_autorun,
            shell_timeout=settings.shell_timeout,
        )

        # Handle shell confirmation flow
        if session.pending_shell_command:
            cmd = session.pending_shell_command
            session.pending_shell_command = None
            if message.strip().lower() in ("yes", "y", "ok", "run", "go"):
                result = await asyncio.to_thread(tools.run_shell, cmd)
                return AgentResponse(text=f"```\n{result}\n```", new_files=tools.new_files)
            else:
                return AgentResponse(text="Shell command cancelled.")

        # Mention any uploaded attachments
        if attachment_paths:
            names = ", ".join(p.name for p in attachment_paths)
            message = f"{message}\n\n[Attached files saved to workspace: {names}]"

        system = _SYSTEM_PROMPT.format(workspace=workspace)
        session.history.append({"role": "user", "parts": [message]})

        # Build Gemini chat
        chat = self._model.start_chat(history=session.history[:-1])

        iterations = 0
        current_message = message

        while iterations < settings.max_tool_iterations:
            iterations += 1
            response = await asyncio.to_thread(
                chat.send_message,
                current_message if iterations == 1 else None,
                generation_config=genai.GenerationConfig(
                    system_instruction=system,
                ),
            )

            # Check for function calls
            fn_calls = []
            for part in response.parts:
                if hasattr(part, "function_call") and part.function_call.name:
                    fn_calls.append(part.function_call)

            if not fn_calls:
                # Final text response
                final_text = response.text or ""
                session.history.append({"role": "model", "parts": [final_text]})
                return AgentResponse(text=final_text, new_files=tools.new_files)

            # Execute tool calls
            tool_results = []
            for fc in fn_calls:
                name = fc.name
                args = dict(fc.args)

                # Shell confirmation gate
                if name == "run_shell" and not settings.allow_shell_autorun:
                    session.pending_shell_command = args.get("command", "")
                    session.history.append({"role": "model", "parts": [f"[wants to run: {args.get('command')}]"]})
                    return AgentResponse(
                        text=f"The agent wants to run this shell command:\n```\n{args.get('command')}\n```\nReply **yes** to confirm or **no** to cancel.",
                        awaiting_confirmation=args.get("command"),
                    )

                result = await asyncio.to_thread(tools.call, name, args)
                tool_results.append(
                    protos.Part(
                        function_response=protos.FunctionResponse(
                            name=name,
                            response={"result": result},
                        )
                    )
                )

            # Feed results back into chat
            current_message = protos.Content(role="tool", parts=tool_results)

        return AgentResponse(
            text="Reached maximum tool iterations. The task may be incomplete.",
            new_files=tools.new_files,
        )

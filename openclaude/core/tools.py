"""Agent tools: file I/O, shell execution, code search."""
from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path


class WorkspaceTools:
    """All tools operate inside a per-user workspace directory."""

    def __init__(self, workspace: Path, allow_shell_autorun: bool = False, shell_timeout: int = 30):
        self.workspace = workspace
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.allow_shell_autorun = allow_shell_autorun
        self.shell_timeout = shell_timeout
        # Tracks files written this turn so the caller can offer to send them
        self.new_files: list[Path] = []

    def _safe_path(self, relative: str) -> Path:
        """Resolve a relative path and ensure it stays inside the workspace."""
        p = (self.workspace / relative).resolve()
        if not str(p).startswith(str(self.workspace.resolve())):
            raise ValueError(f"Path '{relative}' escapes the workspace.")
        return p

    # ── file tools ─────────────────────────────────────────────────────────────

    def read_file(self, path: str) -> str:
        try:
            return self._safe_path(path).read_text(errors="replace")
        except FileNotFoundError:
            return f"ERROR: File '{path}' not found."
        except Exception as e:
            return f"ERROR: {e}"

    def write_file(self, path: str, content: str) -> str:
        try:
            p = self._safe_path(path)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
            self.new_files.append(p)
            return f"Written {len(content)} bytes to '{path}'."
        except Exception as e:
            return f"ERROR: {e}"

    def list_files(self, directory: str = ".") -> str:
        try:
            p = self._safe_path(directory)
            entries = sorted(p.rglob("*"))
            lines = [str(e.relative_to(self.workspace)) for e in entries if e.is_file()]
            return "\n".join(lines) if lines else "(empty)"
        except Exception as e:
            return f"ERROR: {e}"

    def delete_file(self, path: str) -> str:
        try:
            self._safe_path(path).unlink()
            return f"Deleted '{path}'."
        except FileNotFoundError:
            return f"ERROR: File '{path}' not found."
        except Exception as e:
            return f"ERROR: {e}"

    def search_code(self, pattern: str, directory: str = ".") -> str:
        try:
            p = self._safe_path(directory)
            result = subprocess.run(
                ["grep", "-rn", "--include=*", pattern, str(p)],
                capture_output=True, text=True, timeout=self.shell_timeout,
            )
            output = result.stdout or result.stderr
            return output[:4000] if output else "No matches found."
        except Exception as e:
            return f"ERROR: {e}"

    # ── shell tool ─────────────────────────────────────────────────────────────

    def run_shell(self, command: str) -> str:
        try:
            result = subprocess.run(
                command, shell=True, capture_output=True, text=True,
                cwd=str(self.workspace), timeout=self.shell_timeout,
            )
            out = (result.stdout + result.stderr).strip()
            return out[:4000] if out else "(no output)"
        except subprocess.TimeoutExpired:
            return f"ERROR: Command timed out after {self.shell_timeout}s."
        except Exception as e:
            return f"ERROR: {e}"

    # ── dispatch ───────────────────────────────────────────────────────────────

    def call(self, name: str, args: dict) -> str:
        dispatch = {
            "read_file": lambda: self.read_file(args["path"]),
            "write_file": lambda: self.write_file(args["path"], args["content"]),
            "list_files": lambda: self.list_files(args.get("directory", ".")),
            "delete_file": lambda: self.delete_file(args["path"]),
            "search_code": lambda: self.search_code(args["pattern"], args.get("directory", ".")),
            "run_shell": lambda: self.run_shell(args["command"]),
        }
        fn = dispatch.get(name)
        if fn is None:
            return f"ERROR: Unknown tool '{name}'."
        return fn()

# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Pedirle a Claude que transforme un texto: el campo `ai` de las abreviaturas.

Dos maneras de llamarlo, según `[ai] backend`: la orden `claude` (Claude Code, con la
sesión de quien la usa, sin clave), que es la de siempre, o la API de Anthropic con su
biblioteca de Python (`anthropic`), que necesita una clave. El texto sale del equipo solo
al pulsar Enter, nunca mientras se escribe.
"""

import os
import subprocess
from pathlib import Path
from py_abbr_host import host_cmd, which

BACKENDS = ("claude-code", "api")
API_MODEL = "claude-opus-5-5"  # el de la API cuando [ai] model está vacío
AI_DEFAULTS = {
    "backend": "claude-code",
    "model": "",  # empty: the backend's own default
    "timeout": 60.0,
    "command": "claude",
    "effort": "",  # only for the API: low, medium, high, xhigh, max
}
TIMEOUT_RANGE = (5.0, 600.0)
EFFORTS = ("", "low", "medium", "high", "xhigh", "max")
# lo que el modelo recibe siempre, antes de la instrucción de cada abreviatura
SYSTEM = ("You transform text as the instruction says. Answer with the resulting text "
          "only: no preamble, no comments, no quotation marks around it.")

# los valores de [ai], que Config pone al leer el archivo
SETTINGS = dict(AI_DEFAULTS)
AI_ICON = "tools-wizard"  # en las notificaciones y en la lista


class AIError(Exception):
    """Something the person can fix: no command, no key, a refusal, a timeout."""


def ai_settings(table: dict) -> dict:
    """The [ai] table with every value checked; wrong ones are the default."""
    out = dict(AI_DEFAULTS)
    if not isinstance(table, dict):
        return out
    backend = str(table.get("backend", "")).strip().lower()
    if backend in BACKENDS:
        out["backend"] = backend
    for key in ("model", "command"):
        if isinstance(table.get(key), str):
            out[key] = table[key].strip()
    out["command"] = out["command"] or AI_DEFAULTS["command"]
    effort = str(table.get("effort", "")).strip().lower()
    out["effort"] = effort if effort in EFFORTS else ""
    timeout = table.get("timeout")
    if isinstance(timeout, (int, float)) and not isinstance(timeout, bool):
        out["timeout"] = min(max(float(timeout), TIMEOUT_RANGE[0]), TIMEOUT_RANGE[1])
    return out


def message(prompt: str, text: str) -> str:
    """The instruction, then the text between tags (so it is never read as orders)."""
    return f"{prompt.strip()}\n\n<text>\n{text}\n</text>"


def ask_claude_code(prompt: str, text: str, settings: dict, run=subprocess.run) -> str:
    """Through the `claude` command: no tools, no session kept, no settings read."""
    command = settings["command"]
    if which(command) is None:
        raise AIError(f"The command “{command}” was not found. Install Claude Code, or "
                      "set [ai] backend = \"api\".")
    args = [command, "-p", "--tools", "", "--no-session-persistence", "--strict-mcp-config",
            "--setting-sources", "", "--system-prompt", SYSTEM]
    if settings["model"]:
        args += ["--model", settings["model"]]
    try:
        # desde la carpeta personal: que no lea el CLAUDE.md de otra carpeta
        res = run(host_cmd(args, watch=True), input=message(prompt, text), capture_output=True, text=True,
                  timeout=settings["timeout"], cwd=Path.home())
    except subprocess.TimeoutExpired:
        raise AIError(f"No answer in {settings['timeout']:.0f} s.") from None
    if res.returncode != 0:
        # el último renglón suele decir qué pasó (sin sesión, sin conexión…)
        lines = (res.stderr or res.stdout).strip().splitlines()
        raise AIError(lines[-1] if lines else f"claude exited with {res.returncode}")
    return res.stdout.strip("\n")


def ask_api(prompt: str, text: str, settings: dict, client=None) -> str:
    """Through the Anthropic API: the key from ANTHROPIC_API_KEY or `ant auth login`."""
    try:
        import anthropic
    except ImportError:
        raise AIError("The Python library “anthropic” is not installed "
                      "(sudo dnf install python3-anthropic).") from None
    if client is None:
        client = anthropic.Anthropic(timeout=settings["timeout"], max_retries=1)
    model = settings["model"] or API_MODEL
    extra = {}
    if settings["effort"]:
        extra["output_config"] = {"effort": settings["effort"]}
    try:
        # if a safety check declines, the API tries another model by itself
        response = client.beta.messages.create(
            model=model, max_tokens=16000, system=SYSTEM,
            messages=[{"role": "user", "content": message(prompt, text)}],
            betas=["server-side-fallback-2026-07-01"],
            extra_body={"fallbacks": "default"}, **extra)
    except anthropic.AuthenticationError:
        raise AIError("No valid API key: set ANTHROPIC_API_KEY, or run “ant auth login”.") \
            from None
    except anthropic.APITimeoutError:
        raise AIError(f"No answer in {settings['timeout']:.0f} s.") from None
    except anthropic.APIStatusError as e:
        raise AIError(f"{e.status_code}: {e.message}") from None
    except anthropic.APIConnectionError:
        raise AIError("No connection to the Anthropic API.") from None
    if response.stop_reason == "refusal":
        details = getattr(response, "stop_details", None)
        raise AIError("Claude declined: " + (getattr(details, "explanation", "") or "no reason given"))
    return "".join(b.text for b in response.content if b.type == "text").strip("\n")


def ask(prompt: str, text: str, settings: dict | None = None) -> str:
    """Claude's answer to prompt about text; AIError if there is none."""
    settings = settings or SETTINGS
    if os.environ.get("PY_ABBR_NO_AI"):  # tests: never a real request
        raise AIError("Asking Claude is off (PY_ABBR_NO_AI).")
    if not text.strip():
        raise AIError("There is no text to send: write some, or copy some first.")
    if settings["backend"] == "api":
        return ask_api(prompt, text, settings)
    return ask_claude_code(prompt, text, settings)


def ai_filter(text: str, prompt: str, *, timeout: float = 0) -> str:
    """The filter ai(instruction); it runs only on Enter (like sh)."""
    return ask(prompt, text)

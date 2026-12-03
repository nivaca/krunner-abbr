# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Dónde corre py-abbr (RPM, código fuente, Flatpak o AppImage) y cómo llamar desde ahí a
los programas del sistema.

Dentro de Flatpak, wl-copy, ydotool, kdialog, xdg-open y los demás no están en el
sandbox: se corren en el sistema con `flatpak-spawn --host`. Fuera de Flatpak, host_cmd
devuelve la orden tal cual y which es shutil.which.
"""

import functools
import os
import shutil
import subprocess
from pathlib import Path

# /.flatpak-info solo existe dentro del sandbox
IN_FLATPAK = Path("/.flatpak-info").is_file()
FLATPAK_ID = os.environ.get("FLATPAK_ID", "io.github.nivaca.AbbrApp")
# the runtime of an AppImage sets APPIMAGE to the file's path
APPIMAGE = os.environ.get("APPIMAGE", "")


def host_cmd(cmd: list[str], env: dict | None = None, watch: bool = False) -> list[str]:
    """cmd, to be run on the host: inside Flatpak, through flatpak-spawn --host.

    env is the environment the caller gives subprocess; only what differs from ours goes
    to the host (the host has its own). With watch, the host command ends with ours
    (a timeout kills flatpak-spawn, and so also what it started)."""
    if not IN_FLATPAK:
        return list(cmd)
    # solo las variables nuevas o cambiadas (ABBR_ARG, ABBR_ASK1…)
    extra = [f"--env={k}={v}" for k, v in (env or {}).items() if os.environ.get(k) != v]
    return ["flatpak-spawn", "--host", *(["--watch-bus"] if watch else []), *extra, *cmd]


def shell_cmd(command: str, env: dict | None = None, watch: bool = True) -> list[str]:
    """A shell command line as a list, for subprocess without shell=True, on the host."""
    return host_cmd(["sh", "-c", command], env, watch)


@functools.cache
def _host_which(name: str) -> str | None:
    # command -v en el sistema; la respuesta se guarda mientras dure el proceso
    try:
        r = subprocess.run(["flatpak-spawn", "--host", "sh", "-c", 'command -v -- "$1"', "sh", name],
                           capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return r.stdout.strip() or None


def which(name: str) -> str | None:
    """Where the program name is on the host (shutil.which outside Flatpak)."""
    return _host_which(name) if IN_FLATPAK else shutil.which(name)


def self_command() -> list[str] | None:
    """The command that starts this installed program ("py-abbr"), for .desktop files and
    shortcuts; None when it runs from a folder of source code."""
    if IN_FLATPAK:
        return ["flatpak", "run", FLATPAK_ID]
    if APPIMAGE:
        return [APPIMAGE]
    return None

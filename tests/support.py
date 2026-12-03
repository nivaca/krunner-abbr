# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Lo común de las pruebas: una configuración de prueba y un escritorio de mentira.

Se importa antes que los módulos del programa. Pone XDG_CONFIG_HOME, XDG_STATE_HOME,
XDG_CACHE_HOME y XDG_DATA_HOME en una carpeta temporal, con una copia de la configuración de ejemplo, así
que ninguna prueba toca la del usuario. desktop() reemplaza el portapapeles, el pegado y
las notificaciones en todos los módulos que los importan.
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

WORK = Path(tempfile.mkdtemp(prefix="py-abbr-test-"))
for name in ("XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
    os.environ[name] = str(WORK / name.lower())
(WORK / "xdg_config_home" / "py-abbr").mkdir(parents=True)
# la carpeta de la sesión, propia y cerrada como la de verdad (Qt quiere 0700)
os.environ["XDG_RUNTIME_DIR"] = str(WORK / "xdg_runtime_dir")
(WORK / "xdg_runtime_dir").mkdir(mode=0o700)
CONFIG = WORK / "xdg_config_home" / "py-abbr" / "abbreviations.toml"
shutil.copy(ROOT / "abbreviations.toml", CONFIG)
# siempre fuera de pantalla: con QT_QPA_PLATFORM=wayland del escritorio, las ventanas de
# las pruebas se abrirían de verdad (y cargarían guiones en KWin)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["LANGUAGE"] = "en"  # the tests read the English texts (test_i18n sets Spanish)
os.environ.pop("XDG_ACTIVATION_TOKEN", None)
os.environ["PY_ABBR_NO_PLASMA"] = "1"  # never the real shortcuts of the session
os.environ["PY_ABBR_NO_AI"] = "1"  # nunca una petición de verdad a Claude
# como desde el código fuente, también dentro del Flatpak o con el Python de la AppImage
# (test_host prueba esos dos casos a propósito)
os.environ.pop("APPIMAGE", None)
import py_abbr_host  # noqa: E402

py_abbr_host.IN_FLATPAK = False

# los módulos que importan algo de py_abbr_desktop con "from … import"
USERS = ("py_abbr_desktop", "py_abbr_template", "py_abbr_match",
         "py_abbr_engine", "py_abbr_help", "py_abbr_window")


class Desktop:
    """What the program did to the desktop, instead of doing it."""

    def __init__(self, clipboard: str = ""):
        self.clipboard = clipboard
        self.history: list[str] = []
        self.reads = 0
        self.copied: list[tuple[str, str | None]] = []
        self.pasted: list[tuple[str, int]] = []
        self.notes: list[tuple] = []
        self.opened: list[str] = []

    def get_clipboard(self) -> str:
        self.reads += 1
        return self.clipboard

    def get_clipboard_history(self) -> list[str]:
        return [self.clipboard, *self.history] if self.clipboard else list(self.history)

    def get_clipboard_entry(self, pos: int) -> str:
        entries = self.get_clipboard_history()
        return entries[pos - 1] if 0 < pos <= len(entries) else ""

    def set_clipboard(self, text: str, html_text: str | None = None) -> None:
        self.copied.append((text, html_text))

    def paste_clipboard(self, combo: str = "ctrl+v", back: int = 0) -> None:
        self.pasted.append((combo, back))

    def notify(self, *args) -> None:
        self.notes.append(args)

    def open_url(self, target: str) -> None:
        self.opened.append(target.strip())


def desktop(clipboard: str = "") -> Desktop:
    """Put a new Desktop in every module that uses the real one, and return it."""
    import importlib

    fake = Desktop(clipboard)
    for modname in USERS:
        try:
            mod = importlib.import_module(modname)
        except ImportError:  # the window needs Qt
            continue
        for name in ("get_clipboard", "get_clipboard_history", "get_clipboard_entry",
                     "set_clipboard", "paste_clipboard", "notify", "open_url"):
            if hasattr(mod, name):
                setattr(mod, name, getattr(fake, name))
    return fake


def has_qt() -> bool:
    import importlib

    try:
        importlib.import_module("py_abbr_qt")
        return True
    except ImportError:
        return False


def config():
    """A fresh Config of the test configuration, loaded."""
    from py_abbr_config import CONFIG_FILE, Config

    cfg = Config(CONFIG_FILE)
    cfg.reload_if_changed()
    return cfg


def has_module(name: str) -> bool:
    """Whether a Python module can be imported (anthropic is optional)."""
    import importlib.util

    return importlib.util.find_spec(name) is not None


class env:
    """Environment variables changed for a with block, then put back."""

    def __init__(self, **values):
        self.values, self.saved = values, {}

    def __enter__(self):
        for name, value in self.values.items():
            self.saved[name] = os.environ.get(name)
            os.environ[name] = value
        return self

    def __exit__(self, *exc):
        for name, value in self.saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

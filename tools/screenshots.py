#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Hace las capturas del README y de los manuales, en inglés y en español:

    uv run python tools/screenshots.py [-o FOLDER] [--lang en|es]

Escribe docs/img/NAME_LANG.png: la ventana con lo que se escribe en ella (abreviaturas,
filtros, emojis, caracteres, el historial del portapapeles), el formulario de las
preguntas, la bienvenida y cada pestaña del diálogo de configuración. Todo se dibuja sin
pantalla, con los ejemplos que vienen con el programa y una configuración propia en una
carpeta temporal: nunca lee ni escribe la del usuario, ni toca su portapapeles.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "img"
LANGS = ("en", "es")

# lo que se escribe en la ventana para cada captura: (nombre, texto)
TYPED = [
    ("window", "date"),
    ("filters", "title the name of the rose"),
    ("calc", "calc 2*(3+4)/7"),
    ("emoji", "emoji star"),
    ("char", "char macron a"),
    ("clipboard", "clip"),
    ("groups", "#lookup"),
]

# el historial de muestra (lo más nuevo al final), con el programa de donde vino
HISTORY = {
    "en": [("https://github.com/nivaca/py-abbr", "firefox"),
           ("uv run py_abbr_app.py", "konsole"),
           ("Dear Ana,\n\nThank you for the draft. I will read it this week.", "thunderbird"),
           ("ISBN 978-0-19-953556-9", "okular"),
           ("The meeting is on Thursday at 10:00.", "kate")],
    "es": [("https://github.com/nivaca/py-abbr", "firefox"),
           ("uv run py_abbr_app.py", "konsole"),
           ("Querida Ana:\n\nGracias por el borrador. Lo leeré esta semana.", "thunderbird"),
           ("ISBN 978-0-19-953556-9", "okular"),
           ("La reunión es el jueves a las 10:00.", "kate")],
}

# las pestañas del diálogo de configuración, por su posición
TABS = ["general", "abbreviations", "window", "look", "keys", "clipboard", "krunner"]


def settle(app, seconds: float = 0.6) -> None:
    """Let Qt draw (and the delayed work of the window run)."""
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


def prepare(lang: str, work: Path) -> None:
    """A configuration of its own: the bundled examples, in lang, before any import."""
    for name in ("XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
        os.environ[name] = str(work / name.lower())
    runtime = work / "runtime"
    runtime.mkdir(mode=0o700)
    os.environ["XDG_RUNTIME_DIR"] = str(runtime)
    folder = work / "xdg_config_home" / "py-abbr"
    folder.mkdir(parents=True)
    text = (ROOT / "abbreviations.toml").read_text()
    text = text.replace('language = "auto"', f'language = "{lang}"', 1)
    (folder / "abbreviations.toml").write_text(text)
    # sin pantalla, sin Plasma, sin Claude, y con el idioma pedido para Qt también
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["PY_ABBR_NO_PLASMA"] = "1"
    os.environ["PY_ABBR_NO_AI"] = "1"
    os.environ["LANGUAGE"] = lang
    os.environ.pop("XDG_ACTIVATION_TOKEN", None)
    # a home that names no one, for the paths that are shown (~/.config/py-abbr)
    os.environ["HOME"] = "/home/user"
    sys.path.insert(0, str(ROOT))


class Desktop:
    """The clipboard and the paste, without touching the real ones."""

    def __init__(self, clipboard: str):
        self.clipboard = clipboard

    def get_clipboard(self) -> str:
        return self.clipboard

    def nothing(self, *args, **kw) -> None:
        return None


def fake_desktop(clipboard: str) -> None:
    import importlib

    fake = Desktop(clipboard)
    for modname in ("py_abbr_desktop", "py_abbr_template", "py_abbr_match",
                    "py_abbr_engine", "py_abbr_help", "py_abbr_window"):
        mod = importlib.import_module(modname)
        if hasattr(mod, "get_clipboard"):
            mod.get_clipboard = fake.get_clipboard
        for name in ("set_clipboard", "paste_clipboard", "notify", "open_url"):
            if hasattr(mod, name):
                setattr(mod, name, fake.nothing)


def shoot(lang: str, out: Path) -> list[Path]:
    work = Path(tempfile.mkdtemp(prefix="py-abbr-shots-"))
    try:
        prepare(lang, work)
        return shoot_all(lang, out)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def save(widget, path: Path, made: list[Path]) -> None:
    widget.grab().save(str(path))
    made.append(path)
    print(f"  {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}")


def shoot_all(lang: str, out: Path) -> list[Path]:
    from dbus.mainloop.glib import DBusGMainLoop

    DBusGMainLoop(set_as_default=True)
    from py_abbr_qt.QtGui import QIcon
    from py_abbr_qt.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    app.setApplicationName("py-abbr")
    # los iconos de Breeze, como en Plasma (sin pantalla Qt no sabe el tema)
    QIcon.setThemeSearchPaths([str(Path.home() / ".local/share/icons"), "/usr/share/icons",
                               *QIcon.themeSearchPaths()])
    QIcon.setThemeName("breeze")
    QIcon.setFallbackThemeName("hicolor")
    import py_abbr_window as W
    from py_abbr_clipboard import History
    from py_abbr_config import CONFIG_FILE, Usage
    from py_abbr_engine import Engine
    from py_abbr_i18n import install_qt_translations

    W.AppConfig(CONFIG_FILE).reload_if_changed()  # el idioma, para los textos de Qt
    install_qt_translations(app)
    fake_desktop("the name of the rose" if lang == "en" else "el nombre de la rosa")

    # el historial de muestra, con unos segundos entre cada entrada
    history = History()
    for text, program in HISTORY[lang]:
        history.add_text(text, app=program)
        time.sleep(0.01)

    usage = Usage()
    # unas abreviaturas ya usadas, para que lo reciente tenga algo
    for key in ("isod", "sig", "mail"):
        usage.record(key)
    engine = Engine(W.AppConfig(CONFIG_FILE), usage, "test.Abbr", "/screenshots")
    engine.cfg.reload_if_changed()
    window = W.Launcher(engine)
    made: list[Path] = []

    for name, typed in TYPED:
        if lang == "es" and name == "filters":
            typed = "title el nombre de la rosa"
        window.popup(text=typed)
        window.timer.stop()
        window.refresh()
        settle(app, 1.2)  # las órdenes y los emojis llegan un poco después
        window.refresh()
        window.fit()
        settle(app)
        save(window, out / f"{name}_{lang}.png", made)
    window.hide()

    # el formulario de las preguntas (la carta), dibujado y cerrado solo
    from py_abbr_form import run_form
    from py_abbr_qt.QtCore import QTimer

    def grab_modal(name: str):
        def go():
            dialog = QApplication.activeModalWidget()
            settle(app, 0.3)
            if dialog is not None:
                save(dialog, out / f"{name}_{lang}.png", made)
                dialog.reject()
        return go

    QTimer.singleShot(400, grab_modal("form"))
    prompts = [("ask", "Name" if lang == "en" else "Nombre", ""),
               ("asktext", "Message" if lang == "en" else "Mensaje", "")]
    try:
        run_form(prompts, "py-abbr: letter")
    except Exception as e:  # la forma de las preguntas cambió: se dice y se sigue
        print(f"  (no form: {e})")

    # la bienvenida
    from py_abbr_welcome import WelcomeDialog

    welcome = WelcomeDialog()
    welcome.resize(620, welcome.sizeHint().height())
    welcome.show()
    settle(app)
    save(welcome, out / f"welcome_{lang}.png", made)
    welcome.close()

    # cada pestaña de la configuración
    from py_abbr_settings import SettingsDialog

    dialog = SettingsDialog()
    dialog.resize(980, 680)
    dialog.show()
    for index, name in enumerate(TABS):
        dialog.tabs.setCurrentIndex(index)
        settle(app, 0.4)
        save(dialog, out / f"settings_{name}_{lang}.png", made)
    dialog.close()
    return made


def main() -> None:
    ap = argparse.ArgumentParser(description="The screenshots of the README and the manuals.")
    ap.add_argument("-o", "--output", type=Path, default=OUT, help="folder (docs/img)")
    ap.add_argument("--lang", choices=LANGS, help="only this language")
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.lang:
        shoot(args.lang, args.output.resolve())
        return
    # cada idioma en un proceso propio: el idioma y las cachés empiezan de cero
    for lang in LANGS:
        print(f"== {lang}")
        subprocess.run([sys.executable, __file__, "--lang", lang, "-o", str(args.output)],
                       check=True)


if __name__ == "__main__":
    main()

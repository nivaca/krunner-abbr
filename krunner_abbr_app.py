#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""La aplicación independiente: una ventanita de búsqueda que no necesita KRunner.

Hay una sola instancia. Esta orden es lo que corre la combinación de teclas, así que
primero mira, solo con D-Bus, si la aplicación ya corre: entonces le pide que muestre o
esconda la ventana y termina, sin cargar Qt ni el motor. Si no corre, la arranca
(krunner_abbr_window).
"""

import argparse
import os
import sys
from pathlib import Path

if sys.version_info < (3, 14):
    sys.exit("krunner-abbr needs Python 3.14 or later.")

# el texto de --help va en inglés, como la interfaz
HELP = """Abbreviations without KRunner: a small search window that expands your
abbreviations, with the same configuration as the KRunner runner.

Give the command "krunner-abbr app" a global shortcut in your desktop settings:
the first time it starts the app, after that it shows or hides its window.
Type an abbreviation (no keyword needed), |filters, "case …" or "clip …".
Enter copies the result; Shift+Enter (or |paste at the end) also pastes it."""

APP_SERVICE = "io.github.nivaca.AbbrApp"
APP_PATH = "/app"
APP_ID = APP_SERVICE  # the Wayland app id, and the name of the .desktop file
# arrancar con la sesión: un .desktop en la carpeta autostart (XDG), en Plasma y en GNOME
AUTOSTART = (Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
             / "autostart" / f"{APP_ID}.desktop")


def autostart_enabled() -> bool:
    return AUTOSTART.is_file()


def set_autostart(on: bool) -> None:
    """Start the app with the session, hidden (only the tray icon), or stop doing so."""
    if not on:
        AUTOSTART.unlink(missing_ok=True)
        return
    # el mismo Python y el mismo archivo que corren ahora: sirve con el RPM y sin él
    # (sin resolver los enlaces: ~/Dropbox sigue siendo ~/Dropbox)
    exec_line = " ".join(f'"{a}"' if " " in a else a
                         for a in (sys.executable, os.path.abspath(__file__), "--hidden"))
    AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
    AUTOSTART.write_text(f"""[Desktop Entry]
Type=Application
Name=Abbreviations
Comment=Expand abbreviations and copy or paste them, without KRunner
Icon=edit-paste
Exec={exec_line}
Terminal=false
X-GNOME-Autostart-enabled=true
""")


def call_running(method: str, *args, bus=None) -> bool:
    """Call method on the running instance; False if there is none."""
    import dbus

    try:
        obj = (bus or dbus.SessionBus()).get_object(APP_SERVICE, APP_PATH, introspect=False)
        obj.get_dbus_method(method, APP_SERVICE)(*args)
        return True
    except dbus.DBusException:
        return False


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="krunner-abbr app", description=HELP,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hidden", action="store_true",
                    help="start in the background (for autostart): only the tray icon")
    ap.add_argument("--show", action="store_true",
                    help="always show the window, also when it is open (no toggle)")
    ap.add_argument("--quit", action="store_true", help="quit the running app")
    args = ap.parse_args(argv)
    token = os.environ.pop("XDG_ACTIVATION_TOKEN", "")

    import dbus

    # una conexión aparte, sin bucle de GLib: si la aplicación arranca aquí, la suya
    # tiene que crearse después de DBusGMainLoop
    bus = dbus.SessionBus(private=True)
    try:
        if args.quit:
            if not call_running("Quit", bus=bus):
                print("the app is not running", file=sys.stderr)
            return
        if bus.name_has_owner(APP_SERVICE):
            if not args.hidden:
                call_running("Show" if args.show else "Toggle", token, bus=bus)
            return
    finally:
        bus.close()

    import locale

    import krunner_abbr_window

    locale.setlocale(locale.LC_ALL, "")
    krunner_abbr_window.run(args.hidden, args.show, token)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()

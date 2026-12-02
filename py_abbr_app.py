#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""La aplicación independiente: una ventanita de búsqueda que no necesita KRunner.

Hay una sola instancia. Esta orden es lo que corre la combinación de teclas, así que
primero mira, solo con D-Bus, si la aplicación ya corre: entonces le pide que muestre o
esconda la ventana y termina, sin cargar Qt ni el motor. Si no corre, la arranca
(py_abbr_window).
"""

import argparse
import os
import sys
from pathlib import Path

if sys.version_info < (3, 14):
    sys.exit("py-abbr needs Python 3.14 or later.")

# el texto de --help va en inglés, como la interfaz
HELP = """Abbreviations without KRunner: a small search window that expands your
abbreviations, with the same configuration as the KRunner runner.

Give the command "py-abbr app" a global shortcut in your desktop settings:
the first time it starts the app, after that it shows or hides its window.
Type an abbreviation (no keyword needed), |filters, "case …" or "clip …".
Enter copies the result; Ctrl+Enter (or |paste at the end) also pastes it.
With --no-tray it runs this time on its own, beside the installed one, and ends
with its window."""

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
Name=py-abbr
GenericName=Abbreviation expander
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
    ap = argparse.ArgumentParser(prog="py-abbr app", description=HELP,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hidden", action="store_true",
                    help="start in the background (for autostart): only the tray icon")
    ap.add_argument("--show", action="store_true",
                    help="always show the window, also when it is open (no toggle)")
    ap.add_argument("--no-tray", action="store_true",
                    help="this time a program of its own, beside the one that may be running: "
                         "no tray icon, and it ends with its window (to try a version from "
                         "the source without closing the installed one)")
    ap.add_argument("--clip", action="store_true",
                    help="open the window on the clipboard history (a shortcut such as "
                         "Meta+V)")
    ap.add_argument("--quit", action="store_true", help="quit the running app")
    klipper = ap.add_mutually_exclusive_group()
    klipper.add_argument("--replace-klipper", action="store_true",
                         help="use py-abbr's clipboard history instead of Klipper: turn "
                              "Klipper off in the system tray, give Meta+V to --clip, and "
                              "start the window with the session")
    klipper.add_argument("--use-klipper", action="store_true",
                         help="undo --replace-klipper: Klipper and its Meta+V again")
    args = ap.parse_args(argv)
    if args.replace_klipper or args.use_klipper:
        import py_abbr_klipper

        sys.exit(py_abbr_klipper.main(replace=args.replace_klipper))
    if args.hidden and args.no_tray:
        print("py-abbr app: --hidden and --no-tray can't go together", file=sys.stderr)
        sys.exit(2)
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
        # --no-tray no le pasa nada al que corre: es otro programa
        if bus.name_has_owner(APP_SERVICE) and not args.no_tray:
            if args.clip:
                call_running("ShowClip", token, bus=bus)
            elif not args.hidden:
                call_running("Show" if args.show else "Toggle", token, bus=bus)
            return
    finally:
        bus.close()

    import locale

    import py_abbr_window

    locale.setlocale(locale.LC_ALL, "")
    py_abbr_window.run(args.hidden, args.show, token, no_tray=args.no_tray, clip=args.clip)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()

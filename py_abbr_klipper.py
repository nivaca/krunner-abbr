# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Cambia Klipper por el historial de py-abbr en Plasma, o vuelve a Klipper.

`py-abbr app --replace-klipper` hace en la sesión del usuario lo que el README explica a
mano (un RPM no puede: no corre en la sesión de nadie):

1. quita el Portapapeles de la bandeja del sistema (con el guion de Plasma, por D-Bus);
2. le quita Meta+V a Klipper y se lo da a `py-abbr app --clip` (por kglobalaccel), salvo
   que otro atajo ya lo tenga;
3. pone `history = "own"` en [clipboard] y arranca la ventana con la sesión.

`--use-klipper` lo deshace. Fuera de Plasma solo hace el paso 3. Klipper corre dentro de
plasmashell y se va del todo al volver a entrar en la sesión.
"""

import os
import re
import sys
from pathlib import Path

from py_abbr_config import CONFIG_FILE, STATE_DIR

CLIPBOARD_APPLET = "org.kde.plasma.clipboard"  # Klipper's entry of the system tray
APPLICATIONS = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) \
    / "applications"
CLIP_DESKTOP = APPLICATIONS / "io.github.nivaca.AbbrClip.desktop"
# action ids of kglobalaccel: component, action, their friendly names
KLIPPER_ACTION = ["plasmashell", "show-on-mouse-pos", "plasmashell",
                  "Show Clipboard Items at Mouse Position"]
OWN_ACTION = [CLIP_DESKTOP.name, "_launch", "py-abbr clipboard history",
              "py-abbr clipboard history"]
META_V = 0x10000000 | 0x56  # Qt::META | Qt::Key_V, as kglobalaccel keeps it

# El guion de Plasma: la lista de entradas de cada bandeja, con o sin el Portapapeles
TRAY_JS = """
var changed = 0;
panels().forEach(function (panel) {
  panel.widgets("org.kde.plasma.systemtray").forEach(function (tray) {
    tray.currentConfigGroup = ["General"];
    var items = tray.readConfig("extraItems", []).filter(function (i) { return i; });
    var has = items.indexOf("%(applet)s") >= 0;
    if (%(enable)s && !has) items.push("%(applet)s");
    else if (!%(enable)s && has) items.splice(items.indexOf("%(applet)s"), 1);
    else return;
    tray.writeConfig("extraItems", items);
    tray.reloadConfig();
    changed++;
  });
});
print(changed);
"""


def tray_script(enable: bool) -> str:
    return TRAY_JS % {"applet": CLIPBOARD_APPLET, "enable": "true" if enable else "false"}


def exec_line() -> str:
    """The command that opens the history: the same Python and folder as now (as the
    autostart entry), so it serves with the RPM and from the source."""
    app = Path(__file__).with_name("py_abbr_app.py")
    return " ".join(f'"{a}"' if " " in a else a for a in (sys.executable, str(app), "--clip"))


def write_clip_desktop() -> None:
    """The .desktop file that kglobalaccel starts on Meta+V (a "command" shortcut)."""
    CLIP_DESKTOP.parent.mkdir(parents=True, exist_ok=True)
    CLIP_DESKTOP.write_text(f"""[Desktop Entry]
Type=Application
Name=py-abbr clipboard history
Icon=edit-paste
Exec={exec_line()}
NoDisplay=true
StartupNotify=false
X-KDE-GlobalAccel-CommandShortcut=true
""")


def opens_history(component: str) -> bool:
    """Whether the shortcut component (a .desktop file) already runs `py-abbr app --clip`
    (one made by hand in System Settings, say)."""
    if not component.endswith(".desktop"):
        return False
    for folder in (APPLICATIONS, Path("/usr/share/applications")):
        path = folder / component
        if path.exists():
            text = path.read_text(errors="replace")
            return "--clip" in text and ("py-abbr" in text or "py_abbr_app" in text)
    return False


def set_history(value: str, path: Path | None = None) -> None:
    """Write history = value under [clipboard], keeping the rest of the file as it is."""
    path = path or CONFIG_FILE
    text = path.read_text() if path.exists() else ""
    line = f'history = "{value}"'
    section = re.search(r"^\[clipboard\][^\n]*\n(.*?)(?=^\[|\Z)", text, re.M | re.S)
    if section is None:
        text = text.rstrip("\n") + f"\n\n[clipboard]\n{line}\n"
    else:
        body = section[1]
        if re.search(r"^history\s*=", body, re.M):
            body = re.sub(r'^history\s*=\s*"[^"\n]*"', line, body, count=1, flags=re.M)
        else:
            body = line + "\n" + body
        text = text[:section.start(1)] + body + text[section.end(1):]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


class Plasma:
    """The two D-Bus services of Plasma used here (bus is a dbus.SessionBus)."""

    def __init__(self, bus):
        import dbus

        self.dbus = dbus
        self.bus = bus

    def running(self) -> bool:
        return bool(self.bus.name_has_owner("org.kde.plasmashell")
                    and self.bus.name_has_owner("org.kde.kglobalaccel"))

    def evaluate(self, script: str) -> str:
        shell = self.bus.get_object("org.kde.plasmashell", "/PlasmaShell")
        return str(shell.evaluateScript(script, dbus_interface="org.kde.PlasmaShell"))

    def accel(self, method: str, *args):
        obj = self.bus.get_object("org.kde.kglobalaccel", "/kglobalaccel")
        return getattr(obj, method)(*args, dbus_interface="org.kde.KGlobalAccel")

    def keys(self, *keys: int):
        """A list of key sequences, as setForeignShortcutKeys takes it (a(ai))."""
        d = self.dbus
        # cada combinación son cuatro teclas seguidas (QKeySequence); aquí, una sola
        return d.Array([d.Struct((d.Array([k, 0, 0, 0], signature="i"),), signature="ai")
                        for k in keys], signature="(ai)")

    def owners(self, key: int) -> list[str]:
        """The components that have key now (kglobalaccel's getGlobalShortcutsByKey)."""
        return [f"{str(s[2])}/{str(s[0])}" for s in self.accel("getGlobalShortcutsByKey", key)]


def replace_klipper(plasma: "Plasma | None", autostart) -> list[str]:
    """Do the four steps; what was done, a line each (also what couldn't be)."""
    done = []
    set_history("own")
    done.append('[clipboard] history = "own": py-abbr keeps the clipboard history')
    autostart(True)
    done.append("the window starts with the session (it keeps the history)")
    if plasma is None or not plasma.running():
        done.append("no Plasma session: Klipper and Meta+V were left as they are")
        return done
    changed = plasma.evaluate(tray_script(False)).strip()
    done.append("the Clipboard (Klipper) is off in the system tray" if changed not in ("", "0")
                else "the Clipboard was already off in the system tray")
    # Meta+V: Klipper lo suelta; py-abbr lo toma si nadie más lo tiene
    plasma.accel("setForeignShortcutKeys", KLIPPER_ACTION, plasma.keys())
    write_clip_desktop()
    plasma.accel("doRegister", OWN_ACTION)
    others = [o for o in plasma.owners(META_V)
              if not o.startswith(CLIP_DESKTOP.name + "/")]
    if not others:
        plasma.accel("setForeignShortcutKeys", OWN_ACTION, plasma.keys(META_V))
        done.append("Meta+V opens the clipboard history")
    elif all(opens_history(o.split("/")[0]) for o in others):
        done.append(f"Meta+V already opens the clipboard history ({', '.join(others)})")
    else:
        done.append(f"Meta+V is taken by {', '.join(others)}: give a key to \"py-abbr "
                    "clipboard history\" in System Settings, Shortcuts")
    done.append("log out and in again for Klipper to stop entirely")
    return done


def use_klipper(plasma: "Plasma | None") -> list[str]:
    """Undo replace_klipper: Klipper in the tray and on Meta+V again."""
    done = []
    set_history("klipper")
    done.append('[clipboard] history = "klipper": clip lists Klipper\'s history')
    if plasma is None or not plasma.running():
        done.append("no Plasma session: nothing else to change")
        return done
    changed = plasma.evaluate(tray_script(True)).strip()
    done.append("the Clipboard (Klipper) is on in the system tray" if changed not in ("", "0")
                else "the Clipboard was already on in the system tray")
    if CLIP_DESKTOP.exists():
        plasma.accel("setForeignShortcutKeys", OWN_ACTION, plasma.keys())
        plasma.accel("unRegister", OWN_ACTION)
        CLIP_DESKTOP.unlink()
    if not plasma.owners(META_V):
        plasma.accel("setForeignShortcutKeys", KLIPPER_ACTION, plasma.keys(META_V))
        done.append("Meta+V shows Klipper's history again")
    done.append("log out and in again if Klipper doesn't come back at once")
    return done


HINT_SHOWN = STATE_DIR / "klipper-hint-shown"  # the notice below, only once


def klipper_hint(bus, notify, marker: Path = HINT_SHOWN) -> bool:
    """Once: if Klipper keeps the clipboard too, say how to let py-abbr replace it (the
    RPM can't ask, as install.sh does). Whether it said so."""
    if marker.exists() or not bus.name_has_owner("org.kde.klipper"):
        return False
    notify("Klipper keeps the clipboard too",
           "To let py-abbr's history replace it (and open it with Meta+V), run: "
           "py-abbr app --replace-klipper", "edit-paste")
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.touch()
    return True


def main(replace: bool) -> int:
    """For py-abbr app --replace-klipper and --use-klipper."""
    import dbus

    from py_abbr_app import set_autostart

    try:
        plasma = Plasma(dbus.SessionBus())
    except dbus.DBusException:
        plasma = None
    try:
        lines = replace_klipper(plasma, set_autostart) if replace else use_klipper(plasma)
    except dbus.DBusException as e:
        print(f"py-abbr app: Plasma refused a change: {e.get_dbus_message()}", file=sys.stderr)
        return 1
    for line in lines:
        print("- " + line)
    return 0

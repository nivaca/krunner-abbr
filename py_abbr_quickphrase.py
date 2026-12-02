# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Las abreviaturas en la Frase rápida (Quick Phrase) de fcitx5.

Con `quick_phrase = true` en [settings], py-abbr escribe sus abreviaturas fijas en
~/.local/share/fcitx5/data/quickphrase.d/py-abbr.mb y le pide a fcitx5 que lo lea otra
vez. Así, en cualquier programa que escriba con fcitx5 (procesadores de texto, editores,
terminales), la tecla de la Frase rápida (Super+` o Super+; de entrada) y el nombre de la
abreviatura la escriben, sin portapapeles. Solo van las fijas: lo que cambia (fechas,
portapapeles, órdenes, preguntas) quedaría viejo en un archivo.

El formato lo lee fcitx5 en src/modules/quickphrase/quickphraseprovider.cpp (load) y
src/lib/fcitx-utils/stringutils.cpp (unescapeForValue): una línea por frase, el nombre,
espacio, y la frase, entre comillas y con escapes si tiene espacios o saltos de línea.
"""

import os
import sys
import tempfile
from pathlib import Path

from py_abbr_template import PLACEHOLDER_RE, expand, split_cursor, with_includes

DATA_HOME = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
QP_FILE = DATA_HOME / "fcitx5" / "data" / "quickphrase.d" / "py-abbr.mb"
# los escapes que fcitx5 entiende (escapeForValue)
ESCAPES = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\f": "\\f", "\r": "\\r", "\t": "\\t",
           "\v": "\\v"}
NEEDS_QUOTES = set('\f\r\t\v "\\\n')


def is_fixed(abbr: dict) -> bool:
    """Whether the text is always the same: no placeholders but {abbr:…} of fixed ones,
    and nothing to open."""
    if abbr.get("action") == "open" or abbr.get("lazy"):
        return False
    return all(m["name"] == "abbr" for m in PLACEHOLDER_RE.finditer(with_includes(abbr["text"])))


def escape(text: str) -> str:
    """text as fcitx5 reads a value: quoted and escaped when it has spaces and the like."""
    if not NEEDS_QUOTES & set(text):
        return text
    return '"' + "".join(ESCAPES.get(c, c) for c in text) + '"'


def phrases(cfg) -> list[tuple[str, str]]:
    """(name, text) of every fixed abbreviation and of its aliases, sorted."""
    out = []
    names: dict[str, list[str]] = {}
    for alias, key in cfg.aliases.items():
        names.setdefault(key, []).append(alias)
    for key, abbr in cfg.abbrs.items():
        if not is_fixed(abbr):
            continue
        try:
            text = split_cursor(expand(abbr["text"]))[0]
        except Exception:  # an error in the template: left out
            continue
        if not text.strip():
            continue
        # fcitx5 distingue mayúsculas y py-abbr no: GPL también como gpl
        found = [abbr["key"], *names.get(key, [])]
        for name in dict.fromkeys(found + [n.lower() for n in found]):
            if name and not any(c.isspace() for c in name):  # the name ends at a space
                out.append((name, text))
    return sorted(out)


def mb_text(cfg) -> str:
    return "".join(f"{name} {escape(text)}\n" for name, text in phrases(cfg))


def reload_fcitx() -> bool:
    """Ask fcitx5 to read the phrases again; False if it isn't running."""
    if os.environ.get("PY_ABBR_NO_PLASMA"):  # (las pruebas: nunca el fcitx5 de verdad)
        return False
    try:
        import dbus

        bus = dbus.SessionBus()
        if not bus.name_has_owner("org.fcitx.Fcitx5"):
            return False
        controller = bus.get_object("org.fcitx.Fcitx5", "/controller", introspect=False)
        controller.ReloadAddonConfig("quickphrase",
                                     dbus_interface="org.fcitx.Fcitx.Controller1")
        return True
    except Exception as e:
        print(f"fcitx5 not reloaded: {e}", file=sys.stderr)
        return False


def sync(cfg, path: Path | None = None, reload=reload_fcitx) -> bool:
    """Write the file (or remove it, with quick_phrase off) when it changed, and tell
    fcitx5; whether something changed."""
    path = path or QP_FILE
    if getattr(cfg, "quick_phrase", False) and not cfg.error:
        text = mb_text(cfg)
        try:
            if path.exists() and path.read_text() == text:
                return False
            path.parent.mkdir(parents=True, exist_ok=True)
            # un nombre propio: el diálogo y la ventana pueden escribirlo a la vez; y
            # fcitx5 nunca lee medio archivo
            fd, tmp = tempfile.mkstemp(prefix=".py-abbr-", suffix=".tmp", dir=path.parent)
            try:
                with os.fdopen(fd, "w") as f:
                    f.write(text)
                os.chmod(tmp, 0o644)
                os.replace(tmp, path)
            except BaseException:
                Path(tmp).unlink(missing_ok=True)
                raise
        except OSError as e:
            print(f"quick phrases not written: {e}", file=sys.stderr)
            return False
    elif path.exists():
        path.unlink(missing_ok=True)
    else:
        return False
    reload()
    return True

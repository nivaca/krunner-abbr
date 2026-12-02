# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Las abreviaturas en la Frase rápida (Quick Phrase) de fcitx5.

Con `quick_phrase = true` en [settings], py-abbr escribe sus abreviaturas fijas en
~/.local/share/fcitx5/data/quickphrase.d/py-abbr.mb y le pide a fcitx5 que lo lea otra
vez. Así, en cualquier programa que escriba con fcitx5 (procesadores de texto, editores,
terminales), la tecla de la Frase rápida (Super+` o Super+; de entrada) y el nombre de la
abreviatura la escriben, sin portapapeles. Esas funcionan aunque py-abbr no corra.

Las demás (fechas, portapapeles, órdenes, preguntas) las da un complemento de Lua para
fcitx5 (fcitx5-lua), que py-abbr instala junto al archivo: mientras se escribe en la Frase
rápida, le pregunta a la ventana de py-abbr por D-Bus (QuickPhrase) qué ofrecer. Las que
se calculan ya, fcitx5 las escribe; las que hay que correr (órdenes, preguntas, abrir),
al elegirlas no escriben nada: el complemento le pide a py-abbr que las corra
(QuickPhraseRun), y py-abbr pega el resultado. El texto escrito para una abreviatura con
argumento va tras dos puntos: `tr:hello`.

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
# el complemento de Lua: fcitx5 busca lua/NOMBRE/Library, NOMBRE el del .conf
ADDON_NAME = "pyabbr"
ADDON_CONF = DATA_HOME / "fcitx5" / "addon" / f"{ADDON_NAME}.conf"
ADDON_LUA = DATA_HOME / "fcitx5" / "lua" / ADDON_NAME / "main.lua"
LUA_SOURCE = Path(__file__).resolve().with_name("py_abbr_fcitx.lua")
# lo instalado de fcitx5-lua (el cargador de complementos de Lua)
LUA_LOADER = ("/usr/share/fcitx5/addon/luaaddonloader.conf",
              "/usr/local/share/fcitx5/addon/luaaddonloader.conf")
ARG_SEP = ":"  # en la Frase rápida el espacio elige: "tr:hello" es "tr hello"
MARK = "\u2063"  # invisible: lo que lleva py-abbr:N entre dos de estos se corre, no se escribe
LIVE_MAX = 15  # entries offered at a time
ADDON_CONF_TEXT = """[Addon]
Name=py-abbr
Comment=py-abbr's abbreviations in Quick Phrase
Category=Module
Type=Lua
OnDemand=False
Configurable=False
Library=main.lua

[Addon/Dependencies]
0=luaaddonloader
1=quickphrase
"""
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


def write_if_changed(path: Path, text: str) -> bool:
    """Write text to path unless it has it already; whether it wrote."""
    if path.exists() and path.read_text() == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    # un nombre propio: el diálogo y la ventana pueden escribirlo a la vez; y fcitx5
    # nunca lee medio archivo
    fd, tmp = tempfile.mkstemp(prefix=".py-abbr-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return True


def lua_available() -> bool:
    """Whether fcitx5-lua is installed (without it the add-on would not load)."""
    return any(os.path.exists(p) for p in LUA_LOADER)


def sync(cfg, path: Path | None = None, reload=reload_fcitx,
         addon: tuple[Path, Path] | None = None) -> bool:
    """Write the file and the Lua add-on (or remove them, with quick_phrase off) when
    they changed, and tell fcitx5; whether something changed."""
    path = path or QP_FILE
    conf, lua = addon or (ADDON_CONF, ADDON_LUA)
    files = {path: mb_text(cfg) if not cfg.error else None, conf: ADDON_CONF_TEXT,
             lua: LUA_SOURCE.read_text()}
    changed = False
    if getattr(cfg, "quick_phrase", False):
        for target, text in files.items():
            if text is None:  # a broken configuration: the last good file stays
                continue
            try:
                changed |= write_if_changed(target, text)
            except OSError as e:
                print(f"quick phrases not written: {e}", file=sys.stderr)
    else:
        for target in files:
            if target.exists():
                target.unlink(missing_ok=True)
                changed = True
    if changed:
        reload()
    return changed


def addon_loaded() -> bool:
    """Whether fcitx5 runs py-abbr's add-on (a new one is loaded only on restart)."""
    if os.environ.get("PY_ABBR_NO_PLASMA"):
        return False
    try:
        import dbus

        controller = dbus.SessionBus().get_object("org.fcitx.Fcitx5", "/controller",
                                                  introspect=False)
        addons = controller.GetAddons(dbus_interface="org.fcitx.Fcitx.Controller1")
        return any(str(a[0]) == ADDON_NAME and bool(a[5]) for a in addons)
    except Exception:
        return False


# ---------------------------------------------------------------- live (Lua add-on)


class Live:
    """What the Lua add-on asks the running app: the entries for what was typed, and
    which of them to run."""

    def __init__(self, engine):
        self.engine = engine
        self.pending: dict[str, str] = {}  # token -> match id, of the last answer

    def phrases(self, typed: str) -> list[tuple[str, str]]:
        """(what fcitx5 commits, what its list shows) for typed. What has to run first
        commits a mark; run(token) does it then."""
        from py_abbr_filters import one_line
        from py_abbr_match import BUILTIN_ID
        from py_abbr_template import is_lazy

        typed = typed.strip()
        if not typed:
            return []
        name, sep, arg = typed.partition(ARG_SEP)
        query = f"{self.engine.cfg.prefix} {name} {arg}".rstrip() if sep else \
            f"{self.engine.cfg.prefix} {typed}"
        results = sorted(self.engine.match(query), key=lambda r: (-r.category, -r.relevance))
        out, self.pending = [], {}
        for r in results:
            if not r.id or r.id.startswith(BUILTIN_ID):
                continue
            key, _, rest = r.id.partition("\x1f")
            abbr = self.engine.cfg.abbrs.get(key.lower())
            # las fijas ya están en el archivo (y funcionan sin py-abbr)
            if abbr is not None and is_fixed(abbr) and rest.strip("\x1f") == "":
                continue
            text = self.engine.shown.get(r.id)
            if text is not None:
                text = split_cursor(text)[0]
                if text:
                    label = one_line(text, 60)
                    out.append((text, f"{label}  ({abbr['key']})" if abbr else label))
            elif abbr is not None and (is_lazy(abbr) or abbr.get("action") == "open"):
                token = str(len(self.pending) + 1)
                self.pending[token] = r.id
                about = abbr.get("description") or one_line(abbr.get("ai") or abbr["text"], 50)
                out.append((f"{MARK}py-abbr:{token}{MARK}", f"{about}  ({abbr['key']}) ▸"))
            if len(out) >= LIVE_MAX:
                break
        return out

    def answer(self, typed: str) -> str:
        """phrases() as one string for the add-on: fields split by \\x1f, entries by
        \\x1e (busctl gives it as JSON; Lua reads that easily)."""
        try:
            # (D-Bus no deja pasar un byte NUL: se muestra como ␀)
            return "\x1e".join(f"{c}\x1f{d}" for c, d in self.phrases(typed)
                                ).replace("\x00", "\u2400")
        except Exception as e:  # nunca deja a fcitx5 sin respuesta
            print(f"quick phrase: {e}", file=sys.stderr)
            return ""

    def run(self, token: str) -> bool:
        """Run (and paste) the entry the add-on chose; False if it is not known."""
        from py_abbr_match import PASTE_ID

        match_id = self.pending.get(str(token))
        if match_id is None:
            return False
        self.engine.run(PASTE_ID + match_id)
        return True

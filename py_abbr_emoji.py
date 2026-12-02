# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Buscar un emoji por su nombre o sus palabras clave: `emoji star` da ⭐ y 🌟.

Los nombres y las palabras clave son los de CLDR (Unicode), que Fedora instala en
/usr/share/unicode/cldr con el paquete cldr-emoji-annotation; se leen allí al buscar por
primera vez, sin copiarlos. Se busca en inglés y en el idioma de la interfaz, y en los
idiomas de `emoji_languages`. Sin esos archivos, quedan los nombres Unicode (en inglés) de
los caracteres de los bloques de emojis, que vienen con Python.
"""

import os
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

MAX_RESULTS = 30
SKIN_TONES = {chr(c) for c in range(0x1F3FB, 0x1F400)}  # los cinco tonos de piel
# las palabras que piden tonos de piel (sin ellas, solo la variante amarilla)
SKIN_WORDS = {"skin", "tone", "piel", "tono", "light", "dark", "medium", "claro", "oscuro",
              "medio"}
VS16 = "️"  # pide el dibujo de emoji, no el de texto (❤ → ❤️)
# los bloques de emojis, para cuando no hay datos de CLDR
EMOJI_BLOCKS = [(0x1F300, 0x1FAFF), (0x2600, 0x27BF), (0x1F000, 0x1F2FF)]
# The emoji below U+1F000 (Emoji=Yes of Unicode's emoji-data.txt, without the digits, # and
# *): CLDR also names other symbols (⋆, →), which are not emoji and are left to `char`.
BMP_EMOJI = frozenset(c for a, b in (
    (0xA9, 0xA9), (0xAE, 0xAE), (0x203C, 0x203C), (0x2049, 0x2049), (0x2122, 0x2122),
    (0x2139, 0x2139), (0x2194, 0x2199), (0x21A9, 0x21AA), (0x231A, 0x231B), (0x2328, 0x2328),
    (0x23CF, 0x23CF), (0x23E9, 0x23F3), (0x23F8, 0x23FA), (0x24C2, 0x24C2), (0x25AA, 0x25AB),
    (0x25B6, 0x25B6), (0x25C0, 0x25C0), (0x25FB, 0x25FE), (0x2600, 0x2604), (0x260E, 0x260E),
    (0x2611, 0x2611), (0x2614, 0x2615), (0x2618, 0x2618), (0x261D, 0x261D), (0x2620, 0x2620),
    (0x2622, 0x2623), (0x2626, 0x2626), (0x262A, 0x262A), (0x262E, 0x262F), (0x2638, 0x263A),
    (0x2640, 0x2640), (0x2642, 0x2642), (0x2648, 0x2653), (0x265F, 0x2660), (0x2663, 0x2663),
    (0x2665, 0x2666), (0x2668, 0x2668), (0x267B, 0x267B), (0x267E, 0x267F), (0x2692, 0x2697),
    (0x2699, 0x2699), (0x269B, 0x269C), (0x26A0, 0x26A1), (0x26A7, 0x26A7), (0x26AA, 0x26AB),
    (0x26B0, 0x26B1), (0x26BD, 0x26BE), (0x26C4, 0x26C5), (0x26C8, 0x26C8), (0x26CE, 0x26CF),
    (0x26D1, 0x26D1), (0x26D3, 0x26D4), (0x26E9, 0x26EA), (0x26F0, 0x26F5), (0x26F7, 0x26FA),
    (0x26FD, 0x26FD), (0x2702, 0x2702), (0x2705, 0x2705), (0x2708, 0x270D), (0x270F, 0x270F),
    (0x2712, 0x2712), (0x2714, 0x2714), (0x2716, 0x2716), (0x271D, 0x271D), (0x2721, 0x2721),
    (0x2728, 0x2728), (0x2733, 0x2734), (0x2744, 0x2744), (0x2747, 0x2747), (0x274C, 0x274C),
    (0x274E, 0x274E), (0x2753, 0x2755), (0x2757, 0x2757), (0x2763, 0x2764), (0x2795, 0x2797),
    (0x27A1, 0x27A1), (0x27B0, 0x27B0), (0x27BF, 0x27BF), (0x2934, 0x2935), (0x2B05, 0x2B07),
    (0x2B1B, 0x2B1C), (0x2B50, 0x2B50), (0x2B55, 0x2B55), (0x3030, 0x3030), (0x303D, 0x303D),
    (0x3297, 0x3297), (0x3299, 0x3299)) for c in range(a, b + 1))


# The emoji from U+1F000 that are drawn as text unless U+FE0F follows (Emoji_Presentation=No
# of emoji-data.txt): 🌬, 🏳, 🕊…
TEXT_DEFAULT = frozenset(
    "🅰🅱🅾🅿🈂🈷🌡🌤🌥🌦🌧🌨🌩🌪🌫🌬🌶🍽🎖🎗🎙🎚🎛🎞🎟🏋🏌🏍🏎🏔🏕🏖🏗🏘🏙🏚🏛🏜🏝🏞🏟🏳🏵🏷🐿👁📽"
    "🕉🕊🕯🕰🕳🕴🕵🕶🕷🕸🕹🖇🖊🖋🖌🖍🖐🖥🖨🖱🖲🖼🗂🗃🗄🗑🗒🗓🗜🗝🗞🗡🗣🗨🗯🗳🗺🛋🛍🛎🛏🛠🛡🛢🛣🛤🛥🛩🛰🛳")


def is_emoji(cp: str) -> bool:
    """Whether a CLDR entry is an emoji: a sequence, one from U+1F000, or one of BMP_EMOJI."""
    return len(cp) > 1 or ord(cp) >= 0x1F000 or ord(cp) in BMP_EMOJI


def data_dirs() -> list[Path]:
    """Where CLDR may be: the XDG data folders (/usr/share first)."""
    dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    return [Path(d) / "unicode" / "cldr" / "common" for d in dirs.split(":") if d]


def fold(text: str) -> str:
    """Lowercase without accents: «corazón» is found by «corazon»."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def shown(cp: str) -> str:
    """The emoji as it is copied: each symbol drawn as text by default gets U+FE0F, the
    emoji form (❤ → ❤️, 🏄‍♂ → 🏄‍♂️), as CLDR writes them without it."""
    out = []
    for i, ch in enumerate(cp):
        out.append(ch)
        after = cp[i + 1:i + 2]
        if (ord(ch) in BMP_EMOJI or ch in TEXT_DEFAULT) and after not in (VS16, "\u20e3"):
            out.append(VS16)
    return "".join(out)


class Entry:
    __slots__ = ("emoji", "names", "keywords", "order", "tone", "words")

    def __init__(self, emoji: str, order: int):
        self.emoji = emoji
        self.names: dict[str, str] = {}  # language -> name
        self.keywords: dict[str, list[str]] = {}  # language -> keywords
        self.order = order  # the order of CLDR: faces first, flags last
        self.tone = any(c in SKIN_TONES for c in emoji)
        # por idioma, ya sin tildes: (nombre, sus palabras, palabras de las claves)
        self.words: dict[str, tuple[str, list[str], list[str]]] = {}

    def prepare(self) -> None:
        for lang, name in self.names.items():
            name = fold(name)
            keys = [w for k in self.keywords.get(lang, []) for w in fold(k).split()]
            self.words[lang] = (name, name.replace(":", " ").replace("-", " ").split(), keys)


_cache: dict[tuple[str, ...], list[Entry]] = {}


def read_language(entries: dict[str, Entry], lang: str) -> bool:
    """Add the names and keywords of lang (es_CO: also es) to entries; whether any file
    was there."""
    found = False
    for folder in data_dirs():
        for kind in ("annotations", "annotationsDerived"):
            path = folder / kind / f"{lang}.xml"
            if not path.exists():
                continue
            found = True
            try:
                root = ET.parse(path).getroot()
            except (ET.ParseError, OSError):
                continue
            for node in root.iter("annotation"):
                cp, text = node.get("cp"), (node.text or "").strip()
                if not cp or not text or text == "↑↑↑":  # ↑↑↑: "the same as the parent"
                    continue
                entry = entries.get(cp)
                if entry is None:
                    entry = entries[cp] = Entry(cp, len(entries))
                if node.get("type") == "tts":
                    entry.names.setdefault(lang, text)
                else:
                    entry.keywords.setdefault(lang, [k.strip() for k in text.split("|")])
        if found:
            break  # la primera carpeta que lo tiene
    return found


def from_python() -> list[Entry]:
    """Without CLDR: the characters of the emoji blocks, with their Unicode names."""
    out = []
    for start, end in EMOJI_BLOCKS:
        for code in range(start, end + 1):
            name = unicodedata.name(chr(code), "")
            if name and unicodedata.category(chr(code)) == "So":
                entry = Entry(chr(code), len(out))
                entry.names["en"] = name.lower()
                out.append(entry)
    return out


def entries(languages: tuple[str, ...]) -> list[Entry]:
    """Every emoji with its names and keywords in languages (read once)."""
    if languages not in _cache:
        table: dict[str, Entry] = {}
        any_file = False
        for lang in languages:
            any_file |= read_language(table, lang)
            if "_" in lang:  # es_CO: también es
                any_file |= read_language(table, lang.split("_")[0])
        # solo los que tienen nombre (los demás son letras sueltas con palabras clave)
        found = [e for e in table.values() if e.names and is_emoji(e.emoji)]
        found = found if any_file and found else from_python()
        for entry in found:
            entry.prepare()
        _cache[languages] = found
    return _cache[languages]


def languages_for(ui_language: str = "", extra: list[str] | tuple[str, ...] = ()) -> tuple[str, ...]:
    """English, the language of the interface, and the extra ones, once each."""
    out = ["en"]
    for lang in (ui_language, *extra):
        lang = (lang or "").strip().replace("-", "_")
        if lang and lang not in out:
            out.append(lang)
    return tuple(out)


def search(text: str, languages: tuple[str, ...] = ("en",),
           limit: int = MAX_RESULTS) -> list[Entry]:
    """The emoji whose name or keywords, in any of languages, have every word of text
    (each word the start of one of theirs). Names before keywords, whole words and short
    names first; skin tones only when a word asks for them."""
    words = [w for w in fold(text).replace(":", " ").split() if w]
    if not words:
        return []
    # «smile» también es el comienzo de «smiling»: sin la e final, desde cuatro letras
    stems = [w[:-1] if len(w) >= 4 and w.endswith("e") else w for w in words]
    tones = any(w in SKIN_WORDS for w in words)
    found = []
    for entry in entries(languages):
        if entry.tone and not tones:
            continue
        best = None
        for name, name_words, key_words in entry.words.values():
            pool = name_words + key_words
            if not all(any(p.startswith(w) for p in pool) for w in stems):
                continue
            in_name = all(any(p.startswith(w) for p in name_words) for w in stems)
            whole = sum(w in name_words for w in words)
            rank = (name != " ".join(words), not in_name, -whole, len(name), entry.order)
            best = rank if best is None else min(best, rank)
        if best is not None:
            found.append((best, entry))
    found.sort(key=lambda f: f[0])
    return [e for _, e in found[:limit]]


def label(entry: Entry, ui_language: str = "en") -> tuple[str, str]:
    """The name to show, in the language of the interface if CLDR has it (else in
    English), and the keywords of that language."""
    for lang in (ui_language.replace("-", "_"), ui_language.split("_")[0], "en"):
        if lang in entry.names:
            return entry.names[lang], ", ".join(entry.keywords.get(lang, []))
    return next(iter(entry.names.values()), ""), ""

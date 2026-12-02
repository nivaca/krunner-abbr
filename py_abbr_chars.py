# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Buscar un carácter por su nombre Unicode: `char alpha` da α, `char e acute` da é.

Los nombres son los de Unicode (en inglés), tomados de unicodedata, que viene con Python:
nada que descargar. Cada palabra escrita tiene que estar en el nombre; primero salen los
nombres en que las palabras están enteras y los más cortos. También vale escribir el
código (`U+00E9`, `0xe9`) o pegar el carácter mismo, para ver cómo se llama.
"""

import re
import sys
import unicodedata

MAX_RESULTS = 30
# lo que no se puede copiar ni ver: controles, sustitutos, uso privado, sin asignar
SKIP_CATEGORIES = {"Cc", "Cs", "Co", "Cn"}
CODE = re.compile(r"(?:u\+|0x|\\u|\\x)?([0-9a-f]{2,6})", re.I)

_names: list[tuple[str, str]] | None = None  # (NAME, char), built on the first search


def names() -> list[tuple[str, str]]:
    """Every named character, once (about 0.2 s the first time)."""
    global _names
    if _names is None:
        out = []
        for code in range(0x20, sys.maxunicode + 1):
            ch = chr(code)
            if unicodedata.category(ch) in SKIP_CATEGORIES:
                continue
            name = unicodedata.name(ch, "")
            if name:
                out.append((name, ch))
        _names = out
    return _names


def code_point(ch: str) -> str:
    return f"U+{ord(ch):04X}"


def describe(ch: str) -> str:
    """"U+00E9 · LATIN SMALL LETTER E WITH ACUTE"."""
    return f"{code_point(ch)} · {unicodedata.name(ch, '?')}"


def by_code(text: str) -> str | None:
    """The character of a code typed as U+00E9, 0xe9 or \\u00e9 (not bare digits)."""
    m = CODE.fullmatch(text.strip())
    if not m or not re.match(r"(?i)u\+|0x|\\[ux]", text.strip()):
        return None
    code = int(m.group(1), 16)
    if code > sys.maxunicode:
        return None
    ch = chr(code)
    return None if unicodedata.category(ch) in SKIP_CATEGORIES else ch


def search(text: str, limit: int = MAX_RESULTS) -> list[str]:
    """The characters whose name has every word of text; whole words and short names
    first. A code (U+…) or one or two pasted characters give themselves."""
    text = text.strip()
    if not text:
        return []
    ch = by_code(text)
    if ch is not None:
        return [ch]
    # pegado el carácter mismo (o pocos): se muestran con su nombre
    if len(text) <= 3 and all(not c.isascii() for c in text if not c.isspace()):
        return [c for c in dict.fromkeys(text) if not c.isspace()]
    words = text.upper().replace("-", " ").split()
    found = []
    for name, ch in names():
        if all(w in name for w in words):
            parts = name.replace("-", " ").split()
            whole = sum(w in parts for w in words)
            exact = name == " ".join(words)
            found.append((not exact, -whole, len(name), name, ch))
    found.sort()
    return [ch for *_, ch in found[:limit]]

# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Matching KRunner queries: abbreviations, built-in commands, case picker, filters."""

import os
import re
import subprocess
import sys
from pathlib import Path

from py_abbr_config import DEFAULT_PREFIX, Config, as_list
from py_abbr_desktop import get_clipboard, notify
from py_abbr_filters import (FILTERS, _cap, apply_filters, deaccent,
                                  parse_filter_chain)
from py_abbr_i18n import tr
from py_abbr_template import uses_arg
from py_abbr_host import host_cmd


SETTINGS_APP = Path(__file__).resolve().with_name("py_abbr_settings.py")

SETTINGS_WORD = "settings"  # "<keyword> settings" opens the settings dialog
# built-in commands: word -> (title, subtext, icon); match ids are "\x1e" + word
BUILTINS = {
    SETTINGS_WORD: ("py-abbr Settings", "Open the settings dialog", "configure"),
    "help": ("py-abbr Help", "Open the reference: placeholders, filters, quote styles",
             "help-contents"),
    "list": ("py-abbr List", "Open a table of every abbreviation and its expansion",
             "view-list-details"),
}
# other words that run a built-in command
BUILTIN_ALIASES = {"?": "help"}
BUILTIN_ID = "\x1e"
CASE_WORD = "case"  # "<keyword> case [text]" lists every case style of the text or clipboard
CASE_ID = "\x1d"  # case-picker match ids are "\x1d" + filter + "\x1f" + typed text
CASE_FILTERS = [
    "upper", "lower", "title", "sentence", "capitalize", "swapcase", "alternating",
    "snake", "kebab", "camel", "pascal", "constant", "dot", "train", "ada", "cobol",
    "path", "flat", "space", "start",
]
CLIP_WORD = "clip"  # "<keyword> clip [search]" lists Klipper's history
CLIP_ID = "\x1b"  # clipboard-history match ids are "\x1b" + position
CLIP_MAX = 30  # history entries listed
CHAR_WORD = "char"  # "<keyword> char name" finds characters by their Unicode name
CHAR_ID = "\x19"  # character match ids are "\x19" + the character
EMOJI_WORD = "emoji"  # "<keyword> emoji star" finds emoji by their names and keywords
PASTE_ID = "\x1a"  # prefix of the match ids whose result Enter pastes
PASTE_WORD = "paste"  # "|paste" at the end of a query, or in a filter chain
FILTER_ID = "\x1c"  # filter-chain match ids are "\x1c" + chain + "\x1f" + typed text
FILTER_ICON = "view-filter"

# KRunner match categories (Plasma 6 QueryMatch::CategoryRelevance)
HIGHEST = 100
LOW = 30
HIGH = 70  # the keyword alone: abbreviations whose `when` matches the clipboard
LOWEST = 0  # matched by description or keywords
TYPO_MIN_CHARS = 4  # typed names this long also find names one typo away
FUZZY_MIN_CHARS = 3  # with fuzzy, typed names this long find names with the letters in order
LAZY_TIMEOUT = 20.0  # seconds for abbreviations computed only when Enter is pressed


# ---------------------------------------------------------------- matching


def strip_trigger(query: str, trigger: str) -> str | None:
    """Return query without the trigger keyword, or None if it doesn't start with it."""
    head, rest = query[:len(trigger)], query[len(trigger):]
    if head.lower() != trigger.lower():
        return None
    # a word keyword ("ex") needs a space after it; a symbol (";") does not
    if trigger[-1].isalnum() and rest and not rest[0].isspace():
        return None
    return rest.lstrip()


def builtin_matches(cfg: Config, query: str) -> list[tuple[str, int]]:
    """(word, category) for each built-in command (settings, help, list) matching query."""
    # without a configured keyword, "ex settings" etc. still work
    rest = strip_trigger(query.strip(), cfg.prefix or DEFAULT_PREFIX)
    if rest is None:
        return []
    rest = rest.lower()
    if rest in BUILTIN_ALIASES:
        return [(BUILTIN_ALIASES[rest], HIGHEST)]
    matches = []
    for word in BUILTINS:
        if rest == word:
            matches.append((word, HIGHEST))
        elif not rest and cfg.prefix:
            matches.append((word, HIGH))  # listed along with all abbreviations
        elif cfg.min_prefix_chars and len(rest) >= cfg.min_prefix_chars and word.startswith(rest):
            matches.append((word, LOW))
    return matches


def split_paste(cfg: Config, query: str) -> tuple[str, bool]:
    """(query without a final "|paste", whether it had one).

    "<keyword> |paste" alone stays as it is: it is the filter chain that pastes the clipboard.
    """
    stripped = query.rstrip()
    if not stripped.lower().endswith("|" + PASTE_WORD):
        return query, False
    rest = stripped[:-len(PASTE_WORD) - 1]
    if strip_trigger(rest.strip(), cfg.prefix or DEFAULT_PREFIX) == "":
        return query, False
    return rest, True


def chain_pastes(chain: str) -> bool:
    try:
        return any(name == PASTE_WORD for name, _ in parse_filter_chain(chain))
    except ValueError:
        return False


def word_query(cfg: Config, query: str, word: str) -> str | None:
    """The text after "<keyword> word", or None if query doesn't start with them."""
    rest = strip_trigger(query.strip(), cfg.prefix or DEFAULT_PREFIX)
    if rest is None:
        return None
    first, _, text = rest.partition(" ")
    return text.strip() if first.lower() == word else None


def case_query(cfg: Config, query: str) -> str | None:
    """The text after "<keyword> case", or None if query isn't a case-picker query."""
    return word_query(cfg, query, CASE_WORD)


def chain_query(cfg: Config, query: str) -> tuple[str, str] | None:
    """(chain, text) for "<keyword> |f1|f2(a, b) text", or None if query isn't one."""
    rest = strip_trigger(query.strip(), cfg.prefix or DEFAULT_PREFIX)
    if not rest or not rest.startswith("|"):
        return None
    depth, quoted = 0, False
    for i, c in enumerate(rest):  # the chain ends at the first space outside ( ) and quotes
        if c == '"':
            quoted = not quoted
        elif not quoted and c == "(":
            depth += 1
        elif not quoted and c == ")":
            depth -= 1
        elif c.isspace() and not quoted and depth <= 0:
            return rest[:i], rest[i:].strip()
    return rest, ""


def complete_chain(chain: str) -> list[str]:
    """chain itself if it parses, else the chains its last, partly typed filter could become.

    Raises ValueError if neither works.
    """
    try:
        parse_filter_chain(chain)
        return [chain]
    except ValueError as e:
        error = e
    m = re.search(r"\|([a-z][a-z0-9_]*)?$", chain)
    if m:
        head, partial = chain[:m.start()], m[1] or ""
        try:
            parse_filter_chain(head)
        except ValueError:
            raise error from None
        names = [n for n, (_, lo, _, _) in FILTERS.items() if n.startswith(partial) and lo == 0]
        if names:
            return [f"{head}|{n}" for n in names]
    raise error


def run_chain(chain: str, text: str) -> str:
    return apply_filters(text, parse_filter_chain(chain), LAZY_TIMEOUT)


def case_variants(text: str) -> list[tuple[str, str]]:
    """(filter, result) for each case style of text, dropping duplicate results."""
    seen, out = set(), []
    for name in CASE_FILTERS:
        result = FILTERS[name][0](text)
        if result.strip() and result not in seen:
            seen.add(result)
            out.append((name, result))
    return out


def run_builtin(cfg: Config, word: str) -> None:
    if word == SETTINGS_WORD:
        open_settings()
        return
    import py_abbr_help

    try:
        path = py_abbr_help.write_page(word, cfg)
    except Exception as e:
        notify(tr("Could not build the {} page").format(word), str(e), "dialog-error")
        return
    subprocess.Popen(host_cmd(["xdg-open", str(path)]), start_new_session=True)


NEW_TEXT_MAX = 100_000  # characters of a new abbreviation passed to the settings dialog


def open_settings(key: str = "", new_text: str | None = None) -> None:
    """Open the settings dialog, on abbreviation key if given.

    With new_text, the dialog makes a new abbreviation called key with that text (or
    shows key, if it exists already). The text goes in the environment, not in the
    command line, where other users could read it.
    """
    args, env = [key] if key else [], None
    if new_text is not None:
        args = ["--new", key]
        env = {**os.environ, "PY_ABBR_NEW_TEXT": new_text[:NEW_TEXT_MAX]}
    subprocess.Popen([sys.executable, str(SETTINGS_APP), *args], start_new_session=True,
                     env=env)


def clipboard_matches(abbr: dict, clipboard: str) -> bool:
    """Whether abbr's `when` regex matches the clipboard."""
    try:
        return bool(abbr.get("when")) and re.search(abbr["when"], clipboard) is not None
    except re.error:
        return False


def names_of(abbr: dict) -> list[str]:
    """The lowercase name of abbr and its aliases."""
    return [abbr["key"].lower()] + [a.lower() for a in as_list(abbr.get("aliases"))]


def one_edit_apart(a: str, b: str) -> bool:
    """Whether b is a with one letter changed, added or removed, or two neighbours swapped."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1
                                  and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    short, long = sorted((a, b), key=len)
    i = next((i for i, (x, y) in enumerate(zip(short, long)) if x != y), len(short))
    return short[i:] == long[i + 1:]


def prefix_typos(typed: str, name: str, limit: int) -> int | None:
    """The fewest typos that make typed the start of name ("signf" and "signoff": 1);
    None if more than limit. A typo is a letter changed, added or removed, or two
    neighbours swapped ("sgino": 1). For names being typed: a typo is found before the
    word is complete."""
    if not typed or not name:
        return None
    # distancias de edición de typed[:i] contra cada comienzo de name; con dos filas
    # anteriores, para contar como una sola el cambio de dos letras vecinas
    before, row = None, list(range(len(name) + 1))
    for i, ch in enumerate(typed, 1):
        new = [i]
        for j, other in enumerate(name, 1):
            cost = min(row[j] + 1, new[j - 1] + 1, row[j - 1] + (ch != other))
            if before is not None and j > 1 and ch == name[j - 2] and typed[i - 2] == other:
                cost = min(cost, before[j - 2] + 1)
            new.append(cost)
        if min(new) > limit:  # ya no puede bajar
            return None
        before, row = row, new
    best = min(row)
    return best if best <= limit else None


def typo_limit(typed: str) -> int:
    """How many typos a name being typed may have: one in four letters (none below 4)."""
    return len(typed) // 4


def fuzzy_gap(typed: str, name: str) -> int | None:
    """How spread the letters of typed are in name, when they are all there in order
    and the first ones agree ("isd" in "isod": 1); None if not. Smaller is closer."""
    if not typed or not name or typed[0] != name[0] or len(typed) > len(name):
        return None
    # cada letra, en la primera posición libre después de la anterior
    pos, gap = 0, 0
    for ch in typed:
        found = name.find(ch, pos)
        if found < 0:
            return None
        gap += found - pos
        pos = found + 1
    return gap


def fuzzy_match(typed: str, abbr: dict) -> int | None:
    """The smallest gap of typed in the names of abbr (see fuzzy_gap)."""
    gaps = [g for g in (fuzzy_gap(typed, n) for n in names_of(abbr)) if g is not None]
    return min(gaps) if gaps else None


def fits_program(abbr: dict, apps: list[str] | None) -> bool | None:
    """For an abbreviation with `apps`: True in one of them, False in another program;
    None when it has no `apps`, or the program is not known (then it is offered)."""
    wanted = [a.lower() for a in as_list(abbr.get("apps"))]
    if not wanted or not apps:
        return None
    return any(a in apps for a in wanted)


def keyword_alone(cfg: Config, query: str) -> bool:
    """True if query is only the keyword: the list of every abbreviation."""
    return bool(cfg.prefix) and strip_trigger(query.strip(), cfg.prefix) == ""


def find_matches(cfg: Config, query: str, clipboard: str | None = None,
                 apps: list[str] | None = None) -> list[tuple[dict, str, int]]:
    """Return (abbr, arg, category) for every abbreviation matching query.

    clipboard, if given, is used for `when` instead of reading the clipboard again.
    apps are the ids of the program where one writes (None: not known); abbreviations
    with `apps` are offered only there.
    """
    found = _find_matches(cfg, query, clipboard, apps)
    return [m for m in found if fits_program(m[0], apps) is not False]


def _find_matches(cfg: Config, query: str, clipboard: str | None,
                  apps: list[str] | None) -> list[tuple[dict, str, int]]:
    query = query.strip()
    if cfg.prefix:
        query = strip_trigger(query, cfg.prefix)
        if query is None:
            return []
        if not query:  # just the keyword: list everything, clipboard suggestions first
            if clipboard is None:
                clipboard = get_clipboard() if any(a.get("when") for a in cfg.abbrs.values()) else ""
            # arriba: las que piden lo copiado, y las de este programa
            return [(abbr, "", HIGH if clipboard_matches(abbr, clipboard)
                     or fits_program(abbr, apps) else LOW)
                    for _, abbr in sorted(cfg.abbrs.items())]
    if not query:
        return []
    key, _, arg = query.partition(" ")
    key, arg = key.lower(), arg.strip()

    matches = []
    exact = cfg.abbrs.get(key) or cfg.abbrs.get(cfg.aliases.get(key, ""))
    if exact and (not arg or uses_arg(exact["text"])):
        matches.append((exact, arg, HIGHEST))
    if not arg and cfg.min_prefix_chars and len(key) >= cfg.min_prefix_chars:
        for k, abbr in sorted(cfg.abbrs.items()):
            if abbr is not exact and any(n.startswith(key) for n in names_of(abbr)):
                matches.append((abbr, "", LOW))
        # then names one typo away: "ex sgi" finds sig; 4+ letters
        if len(key) >= TYPO_MIN_CHARS:
            for k, abbr in sorted(cfg.abbrs.items()):
                listed = any(a is abbr for a, _, _ in matches)
                if not listed and any(one_edit_apart(key, n) for n in names_of(abbr)):
                    matches.append((abbr, "", LOWEST))
            # and names whose start has a typo, while they are being typed: "ex signf"
            # finds signoff (one typo in four letters)
            limit = typo_limit(key)
            listed = {id(a) for a, _, _ in matches}
            near = sorted((d, k, abbr) for k, abbr in cfg.abbrs.items() if id(abbr) not in listed
                          and (d := min((t for n in names_of(abbr)
                                         if (t := prefix_typos(key, n, limit)) is not None),
                                        default=None)) is not None)
            matches += [(abbr, "", LOWEST) for _, _, abbr in near]
        # then names with the letters in order: "ex mcrns" finds macrons (the closest first)
        if cfg.fuzzy and len(key) >= FUZZY_MIN_CHARS:
            listed = {id(a) for a, _, _ in matches}
            near = sorted((gap, k, abbr) for k, abbr in cfg.abbrs.items()
                          if id(abbr) not in listed
                          and (gap := fuzzy_match(key, abbr)) is not None)
            matches += [(abbr, "", LOWEST) for _, _, abbr in near]
    # then words in descriptions and keywords ("ex fecha" finds isod), and last in the
    # text itself ("ex regards" finds sig); with several words, all of them, in any order
    words = [deaccent(w) for w in query.split()]
    if cfg.min_prefix_chars and sum(len(w) for w in words) >= max(3, cfg.min_prefix_chars):
        listed = {id(a) for a, _, _ in matches}
        for where in (about_text, plain_text):
            for k, abbr in sorted(cfg.abbrs.items()):
                if id(abbr) not in listed and has_words(where(abbr), words):
                    matches.append((abbr, "", LOWEST))
                    listed.add(id(abbr))
    return matches


def about_text(abbr: dict) -> str:
    """The names, the description and the keywords: what an abbreviation is about."""
    return " ".join([*names_of(abbr), abbr.get("description", ""),
                     *as_list(abbr.get("keywords"))])


def plain_text(abbr: dict) -> str:
    """The text of an abbreviation without its {…} (what it writes, more or less)."""
    return re.sub(r"\{[^{}]*\}", " ", abbr.get("text", ""))


def has_words(text: str, words: list[str]) -> bool:
    """Whether each word starts a word of text (no case, no accents)."""
    text = deaccent(text)
    return all(re.search(rf"(?<!\w){re.escape(w)}", text, re.I) for w in words)


def fallback_matches(cfg: Config, query: str) -> list[tuple[dict, str, int]]:
    """When nothing matches: the abbreviations with fallback = true, each with all that
    was typed as its text ("ex lucidus" → rae with "lucidus"). Only those that take a
    text: an argument, {input}, a command, or ai."""
    typed = strip_trigger(query.strip(), cfg.prefix) if cfg.prefix else query.strip()
    typed = (typed or "").strip()
    if not typed:
        return []
    return [(abbr, typed, LOWEST) for _, abbr in sorted(cfg.abbrs.items())
            if abbr.get("fallback") and (uses_arg(abbr["text"]) or abbr.get("ai"))]


def closeness(typed: str, abbr: dict) -> float:
    """How much of a name the typed letters are, when it starts with them: "isod" is
    all of isod (1.0) and most of isodt (0.8). 0 when no name starts with them. Among
    names found alike, the closer one goes first."""
    typed = typed.lower()
    if not typed:
        return 0.0
    return max((len(typed) / len(n) for n in names_of(abbr) if n.startswith(typed)),
               default=0.0)


def typed_key(cfg: Config, query: str) -> str:
    """The abbreviation as typed (with its case), without the keyword."""
    rest = strip_trigger(query.strip(), cfg.prefix) if cfg.prefix else query.strip()
    return (rest or "").split(" ", 1)[0]


def match_reason(cfg: Config, abbr: dict, query: str) -> str:
    """Why abbr matches query when its own name doesn't explain it: an alias, a typo,
    a keyword or the description. "" otherwise."""
    key = typed_key(cfg, query).lower()
    if not key or abbr["key"].lower().startswith(key):
        return ""
    for alias in as_list(abbr.get("aliases")):
        if alias.lower().startswith(key):
            return tr("via alias {}").format(alias)
    if any(one_edit_apart(key, n) for n in names_of(abbr)) or (
            len(key) >= TYPO_MIN_CHARS
            and any(prefix_typos(key, n, typo_limit(key)) is not None for n in names_of(abbr))):
        return tr("similar to “{}”").format(key)
    if cfg.fuzzy and fuzzy_match(key, abbr) is not None:
        return tr("the letters of “{}”").format(key)
    word = re.compile(rf"\b{re.escape(deaccent(key))}", re.I)
    for keyword in as_list(abbr.get("keywords")):
        if word.search(deaccent(keyword)):
            return tr("keyword “{}”").format(keyword)
    if not has_words(abbr.get("description", ""), [deaccent(key)]) and \
            has_words(plain_text(abbr), [deaccent(key)]):
        return tr("in the text")
    return tr("found in the description")


def case_style(typed: str) -> str:
    """"upper" for SIG, "title" for Sig, "" for sig."""
    letters = [c for c in typed if c.isalpha()]
    if len(letters) > 1 and all(c.isupper() for c in letters):
        return "upper"
    return "title" if letters and letters[0].isupper() else ""


def apply_case(text: str, style: str) -> str:
    return text.upper() if style == "upper" else _cap(text) if style == "title" else text


def case_icon(name: str) -> str:
    return "format-text-capitalize" if CASE_FILTERS.index(name) < 7 else "format-text-code"

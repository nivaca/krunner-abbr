#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Settings dialog for py-abbr: trigger keyword, matching options and abbreviations.

Writes ~/.config/py-abbr/abbreviations.toml, which the runner reloads on the
next keystroke in KRunner.
"""

import json
import locale
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path
from collections import Counter

from py_abbr_qt.QtCore import Qt, QTimer
from py_abbr_qt.QtGui import QAction, QFont, QIcon, QKeySequence, QPalette
from py_abbr_qt.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
    QFontComboBox,
    QFormLayout, QGroupBox, QHBoxLayout, QInputDialog, QKeySequenceEdit, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox,
    QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QSplitter, QStyle, QStyledItemDelegate,
    QStyleOptionViewItem, QTabWidget, QToolButton, QVBoxLayout, QWidget,
)

from py_abbr_config import (
    CLIPBOARD_DEFAULTS, COLOR_SCHEMES, CONFIG_FILE, DEFAULT_PREFIX, EXAMPLE_CONFIG,
    DENSITIES, MAX_AGE_DAYS, MAX_ITEMS_RANGE, OPACITY_RANGE, PASTE_DELAY_RANGE, PREVIEW_FONTS,
    PREVIEW_LINES_RANGE, RECENT_RANGE, ROWS_RANGE, SETTINGS_TAB_FILE, STATE_DIR, Added, DIALOG_FILE, Usage, clipboard_settings,
    WIDTH_RANGE, WINDOW_DEFAULTS, WINDOW_KEYS, as_list, migrate_old_folders, toml_key, toml_str, window_settings,
)
from py_abbr_filters import FILTERS, deaccent, markdown_to_html, one_line
from py_abbr_match import LAZY_TIMEOUT
from py_abbr_ai import AI_DEFAULTS, TIMEOUT_RANGE, ai_settings, ask
from py_abbr_template import ABBR_TEXTS, ask_prompts, asks_ai, CMD_TIMEOUT, expand, needs_input
from py_abbr_app import autostart_enabled, set_autostart
from py_abbr_form import apply_config_look, run_form
from py_abbr_i18n import LANGUAGE_NAMES, LANGUAGES, tr, translate_widgets
from py_abbr_themes import THEME_NAMES, apply_theme
from py_abbr_host import host_cmd

KEY_RE = re.compile(r"^\S+$")
# the actions of the window that have a key, as the tab Keys names them
KEY_LABELS = {"key_copy": "Copy the result", "key_paste": "Copy, close and paste",
              "key_plain": "Paste as plain text",
              "key_keep": "Copy and keep the window", "key_template": "Copy the template",
              "key_edit": "Edit the abbreviation", "key_new": "New abbreviation",
              "key_settings": "Open the settings", "key_pin": "Pin (history)",
              "key_delete": "Delete (history)"}
# list items: the index in SettingsDialog.entries (None on a group header), and the group
ENTRY_ROLE = Qt.ItemDataRole.UserRole + 1
GROUP_ROLE = Qt.ItemDataRole.UserRole + 2


def entry_problems(e: dict, key_counts: Counter) -> dict[str, str]:
    """What stops e from being saved, by field (key, text, when); key_counts counts the
    lowercase names of all abbreviations, to find the ones defined twice."""
    problems = {}
    key = e["key"]
    if not key:
        problems["key"] = tr("An abbreviation has no name.")
    elif not KEY_RE.match(key):
        problems["key"] = tr("“{}” contains spaces; abbreviations must be one word.").format(key)
    elif key_counts[key.lower()] > 1:
        problems["key"] = tr("“{}” is defined twice (names are case-insensitive).").format(key)
    if not e["text"] and not e.get("ai"):
        problems["text"] = tr("“{}” has an empty expansion.").format(key)
    try:
        re.compile(e.get("when") or "")
    except re.error as ex:
        problems["when"] = tr("“{}”: the “Suggest when” pattern is not valid: {}").format(key, ex)
    return problems

# (label, text inserted at the cursor)
PLACEHOLDERS = [
    ("Date (ISO)", "{date}"),
    ("Time", "{time}"),
    ("Date and time (ISO)", "{now}"),
    ("Custom date format", "{date:%d/%m/%Y}"),
    ("Tomorrow", "{date+1d}"),
    ("Date in Spanish", "{date@es:%A %d de %B de %Y}"),
    ("Next month", "{date+1mo}"),
    (None, None),
    ("Typed argument", "{arg}"),
    ("Typed argument with default", "{arg:default}"),
    (None, None),
    ("Clipboard contents", "{clipboard}"),
    ("Previous clipboard entry", "{clipboard:2}"),
    ("Typed argument, else clipboard", "{input}"),
    ("Ask for input (dialog)", "{ask:Label}"),
    ("Ask for multi-line text (dialog)", "{asktext:Label}"),
    ("Choose from a list (dialog)", "{choose:Label=one, two, three}"),
    ("Optional section (checkbox)", "{opt:Label}text{/opt}"),
    ("Pick a date (dialog)", "{askdate:Label|datefmt(%d/%m/%Y)}"),
    ("Selected text", "{selection}"),
    ("First / second typed word", "{arg1} {arg2}"),
    ("Random choice", "{random:one, two, three}"),
    ("Calculation", "{calc:2*(3+4)}"),
    ("Cursor position after pasting", "{cursor}"),
    ("Another abbreviation", "{abbr:name}"),
    ("Random UUID", "{uuid}"),
    ("Environment variable", "{env:USER}"),
    ("Shell command output", "{cmd:echo hello}"),
    (None, None),
    ("Literal {", "{{"),
    ("Literal }", "}}"),
]


# ---------------------------------------------------------------- TOML I/O


def load_config(path) -> tuple[dict, list[dict]]:
    data = tomllib.loads(path.read_text())
    settings = data.get("settings", {})
    settings["paste_keys"] = data.get("paste_keys", {})
    settings["window"] = window_settings(data.get("window", {}), settings)
    settings["clipboard"] = clipboard_settings(data.get("clipboard", {}))
    settings["ai"] = ai_settings(data.get("ai", {}))
    settings.pop("tray_icon", None)  # ahora está en [window]
    entries = []
    for key, val in data.get("abbr", {}).items():
        if isinstance(val, str):
            val = {"text": val}
        entries.append({
            "key": key,
            "text": val.get("text", ""),
            "description": val.get("description", ""),
            "icon": val.get("icon", ""),
            "lazy": bool(val.get("lazy", False)),
            "keywords": " ".join(as_list(val.get("keywords"))),
            "format": val.get("format", ""),
            "aliases": " ".join(as_list(val.get("aliases"))),
            "group": val.get("group", ""),
            "action": val.get("action", ""),
            "when": val.get("when", ""),
            "apps": " ".join(as_list(val.get("apps"))),
            "propagate_case": bool(val.get("propagate_case", False)),
            "ai": val.get("ai", ""),
            "fallback": bool(val.get("fallback", False)),
        })
    return settings, entries


toml_str, toml_key = toml_str, toml_key


def doc_header() -> list[str]:
    """Leading comment block of the bundled example config (placeholder reference)."""
    lines = []
    try:
        for line in EXAMPLE_CONFIG.read_text().splitlines():
            if not line.startswith("#"):
                break
            lines.append(line)
    except OSError:
        pass
    return lines


def dump_config(settings: dict, entries: list[dict]) -> str:
    out = doc_header() + [
        "# Written by py_abbr_settings.py; comments below this header are not preserved.",
        "",
        "[settings]",
        f"prefix = {toml_str(settings['prefix'])}",
        f"min_prefix_chars = {settings['min_prefix_chars']}",
        f"cmd_timeout = {settings['cmd_timeout']}",
        f"notify = {'true' if settings['notify'] else 'false'}",
        f"rank_by_use = {'true' if settings.get('rank_by_use', True) else 'false'}",
        f"fuzzy = {'true' if settings.get('fuzzy', True) else 'false'}",
        f"restore_clipboard = {'true' if settings.get('restore_clipboard', True) else 'false'}",
        f"quick_phrase = {'true' if settings.get('quick_phrase', False) else 'false'}",
        f"language = {toml_str(settings.get('language', 'auto'))}",
        "emoji_languages = [" + ", ".join(toml_str(x) for x in settings.get("emoji_languages", [])) + "]",
        "disabled_groups = [" + ", ".join(toml_str(g) for g in settings.get("disabled_groups", [])) + "]",
    ]
    window = settings.get("window") or WINDOW_DEFAULTS
    out += ["", "[window]"]
    for key, default in WINDOW_DEFAULTS.items():
        value = window.get(key, default)
        if isinstance(default, bool):
            out.append(f"{key} = {'true' if value else 'false'}")
        elif isinstance(default, str):
            out.append(f"{key} = {toml_str(value)}")
        else:
            out.append(f"{key} = {value}")
    clipboard = settings.get("clipboard") or CLIPBOARD_DEFAULTS
    out += ["", "[clipboard]"]
    for key, default in CLIPBOARD_DEFAULTS.items():
        value = clipboard.get(key, default)
        if isinstance(default, bool):
            out.append(f"{key} = {'true' if value else 'false'}")
        elif isinstance(default, str):
            out.append(f"{key} = {toml_str(value)}")
        elif isinstance(default, list):
            out.append(f"{key} = [" + ", ".join(toml_str(v) for v in value) + "]")
        else:
            out.append(f"{key} = {value}")
    ai = settings.get("ai") or AI_DEFAULTS
    out += ["", "[ai]"]
    for key, default in AI_DEFAULTS.items():
        value = ai.get(key, default)
        out.append(f"{key} = {toml_str(value) if isinstance(default, str) else value}")
    if settings.get("paste_keys"):
        out += ["", "[paste_keys]"]
        out += [f"{toml_key(app)} = {toml_str(keys)}" for app, keys in settings["paste_keys"].items()]
    out += ["", "[abbr]"]
    # plain key = value pairs must precede sub-tables in TOML
    simple = [e for e in entries if not has_extras(e)]
    tables = [e for e in entries if has_extras(e)]
    for e in simple + tables:
        out += entry_toml(e)
    return "\n".join(out) + "\n"


EXTRAS = ("description", "icon", "lazy", "keywords", "format", "aliases", "group", "action",
          "when", "apps", "propagate_case", "ai", "fallback")


def has_extras(e: dict) -> bool:
    """Whether the abbreviation needs a table of its own, not only key = text."""
    return any(e.get(f) for f in EXTRAS)


def entry_toml(e: dict) -> list[str]:
    """The lines of one abbreviation, under [abbr] (a table, when it has more than text)."""
    if not has_extras(e):
        return [f"{toml_key(e['key'])} = {toml_str(e['text'])}"]
    out = ["", f"[abbr.{toml_key(e['key'])}]"]
    if e.get("ai"):  # la instrucción para Claude; text es lo que se manda, si no es {input}
        out.append(f"ai = {toml_str(e['ai'])}")
    if e["text"] or not e.get("ai"):
        out.append(f"text = {toml_str(e['text'])}")
    if e.get("description"):
        out.append(f"description = {toml_str(e['description'])}")
    if e.get("icon"):
        out.append(f"icon = {toml_str(e['icon'])}")
    if e.get("lazy"):
        out.append("lazy = true")
    if e.get("fallback"):
        out.append("fallback = true")
    if e.get("keywords"):
        out.append(f"keywords = {toml_str(e['keywords'])}")
    if e.get("format"):
        out.append(f"format = {toml_str(e['format'])}")
    if e.get("aliases"):
        out.append("aliases = [" + ", ".join(toml_str(a) for a in as_list(e["aliases"])) + "]")
    for name in ("group", "action", "when"):
        if e.get(name):
            out.append(f"{name} = {toml_str(e[name])}")
    if e.get("apps"):
        out.append("apps = [" + ", ".join(toml_str(a) for a in as_list(e["apps"])) + "]")
    if e.get("propagate_case"):
        out.append("propagate_case = true")
    return out


# ---------------------------------------------------------------- dialog


# the orders of the list of abbreviations (the menu beside the filter)
SORTS = (("group", "By group"), ("file", "As in the file"), ("name", "By name"),
         ("added", "Newest first"), ("used", "Most used"), ("last", "Last used"))


def entry_order(entries: list[dict], sort: str):
    """A key for sorting the indexes of entries: by name, date added, use or file."""
    if sort == "name":
        return lambda i: (deaccent(entries[i]["key"]).lower(), i)
    if sort == "added":
        dates = Added().load() or {}
        now = time.time()
        # sin fecha conocida (0): las de antes; sin registrar aún: nuevas, de ahora
        return lambda i: (-dates.get(entries[i]["key"].lower(), now), i)
    if sort in ("used", "last"):
        data = Usage().load()
        field = "count" if sort == "used" else "last"
        return lambda i: (-data.get(entries[i]["key"].lower(), {}).get(field, 0), i)
    return lambda i: i  # in the file, and within each group


def load_dialog_state() -> dict:
    try:
        return dict(json.loads(DIALOG_FILE.read_text()))
    except (OSError, ValueError, TypeError):
        return {}


def save_dialog_state(**values) -> None:
    state = load_dialog_state()
    state.update(values)
    try:
        DIALOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        DIALOG_FILE.write_text(json.dumps(state, indent=1))
    except OSError as e:
        print(f"cannot save the dialog state: {e}", file=sys.stderr)


BACKUPS_DIR = STATE_DIR / "backups"
BACKUPS_KEPT = 20


def back_up(path: Path, folder: Path | None = None, kept: int = BACKUPS_KEPT) -> Path | None:
    """A dated copy of path in folder (when it differs from the newest one there); only
    the newest kept stay. The copy, or None if none was needed."""
    folder = folder or BACKUPS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    copies = backups(folder)
    if copies and copies[0].read_bytes() == path.read_bytes():
        return None
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = folder / f"{path.stem}-{stamp}.toml"
    n = 1
    while target.exists():  # dos guardados en el mismo segundo
        target = folder / f"{path.stem}-{stamp}-{n}.toml"
        n += 1
    shutil.copy2(path, target)
    for old in backups(folder)[kept:]:
        old.unlink(missing_ok=True)
    return target


def backups(folder: Path | None = None) -> list[Path]:
    """The dated copies, the newest first."""
    folder = folder or BACKUPS_DIR
    return sorted(folder.glob("abbreviations-*.toml"), key=lambda p: p.stat().st_mtime_ns,
                  reverse=True) if folder.is_dir() else []


def scrolled(page: QWidget) -> QScrollArea:
    """A tab that scrolls when it is taller than the dialog.

    Without it, Qt shrinks the rows to fit, and the wrapped hints lose their last lines.
    """
    area = QScrollArea(widgetResizable=True)
    area.setFrameShape(QScrollArea.Shape.NoFrame)
    holder = QWidget()
    layout = QVBoxLayout(holder)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(page)
    layout.addStretch(1)  # el sobrante va abajo, no entre las filas
    area.setWidget(holder)  # widgetResizable: the page takes the width of the tab
    return area


def expanding(label: QLabel) -> QLabel:
    """Let a word-wrapped label take the whole width of a form row.

    Breeze's form layouts only widen fields that ask for it; a wrapped label left at its
    narrow size hint gets too little height, and its text runs into the next row.
    """
    policy = label.sizePolicy()  # keeps heightForWidth, which wrapping needs
    policy.setHorizontalPolicy(QSizePolicy.Policy.Expanding)
    label.setSizePolicy(policy)
    return label


class EntryDelegate(QStyledItemDelegate):
    """List row: the abbreviation, then its description (Qt.ItemDataRole.UserRole) in muted text; or a
    group header, in bold muted text."""

    GAP = 12

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        if index.data(ENTRY_ROLE) is None:  # a group header
            painter.save()
            font = QFont(opt.font)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(opt.palette.color(QPalette.ColorGroup.Active, QPalette.ColorRole.PlaceholderText))
            painter.drawText(opt.rect.adjusted(4, 0, -4, 0), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft,
                             opt.text)
            painter.restore()
            return
        key, desc = opt.text, index.data(Qt.ItemDataRole.UserRole) or ""
        opt.text = ""
        style = opt.widget.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
        rect = style.subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, opt.widget).adjusted(2, 0, -4, 0)

        # align descriptions in a column after the widest key (capped at 45% of the row)
        fm = opt.fontMetrics
        model = index.model()
        widest = max((fm.horizontalAdvance(model.index(r, 0).data() or "")
                      for r in range(model.rowCount())
                      if model.index(r, 0).data(ENTRY_ROLE) is not None), default=0)
        key_width = min(widest, int(rect.width() * 0.45))

        selected = bool(opt.state & QStyle.StateFlag.State_Selected)
        group = QPalette.ColorGroup.Active if opt.state & QStyle.StateFlag.State_Active else QPalette.ColorGroup.Inactive
        painter.save()
        painter.setPen(opt.palette.color(group, QPalette.ColorRole.HighlightedText if selected else QPalette.ColorRole.Text))
        key_rect = rect.adjusted(0, 0, -(rect.width() - key_width), 0)
        painter.drawText(key_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         fm.elidedText(key, Qt.TextElideMode.ElideRight, key_rect.width()))
        if desc:
            desc_rect = rect.adjusted(key_width + self.GAP, 0, 0, 0)
            muted = QPalette.ColorRole.HighlightedText if selected else QPalette.ColorRole.PlaceholderText
            painter.setPen(opt.palette.color(group, muted))
            painter.drawText(desc_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                             fm.elidedText(desc, Qt.TextElideMode.ElideRight, desc_rect.width()))
        painter.restore()



ABBR_TAB = 1  # the tab of the abbreviations


def last_tab(count: int) -> int:
    """The tab used last since the program started (0, General, if none)."""
    try:
        index = int(SETTINGS_TAB_FILE.read_text().strip())
    except (OSError, ValueError):
        return 0
    return index if 0 <= index < count else 0


def remember_tab(index: int) -> None:
    try:
        SETTINGS_TAB_FILE.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_TAB_FILE.write_text(str(index))
    except OSError:  # no importa: la próxima vez abre en General
        pass


class SettingsDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("py-abbr Settings")
        self.setWindowIcon(QIcon.fromTheme("edit-paste"))
        self.resize(940, 600)
        self.path = CONFIG_FILE
        self.entries: list[dict] = []
        self.removed: list[tuple[int, dict]] = []  # (index, entry), for Undo
        self.warnings: dict[QLineEdit, QAction] = {}  # the warning icon in each field
        self.dirty = False
        self.loading = False
        # los atajos globales: un campo para la ventana (False) y otro para el historial
        self.shortcut_fields: dict[bool, tuple] = {}
        self.loaded_keys: dict[bool, int] = {}
        self.plasma = None

        tabs = QTabWidget()
        # las pestañas de opciones se desplazan; la de abreviaturas tiene su propia lista
        tabs.addTab(scrolled(self._build_general_tab()), QIcon.fromTheme("configure"), "General")
        tabs.addTab(self._build_abbr_tab(), QIcon.fromTheme("format-text-code"), "Abbreviations")
        tabs.addTab(scrolled(self._build_window_tab()),
                    QIcon.fromTheme("preferences-desktop-theme"), "Window")
        tabs.addTab(scrolled(self._build_look_tab()),
                    QIcon.fromTheme("preferences-desktop-theme"), "Look")
        tabs.addTab(scrolled(self._build_keys_tab()),
                    QIcon.fromTheme("preferences-desktop-keyboard"), "Keys")
        tabs.addTab(scrolled(self._build_clipboard_tab()), QIcon.fromTheme("edit-paste"),
                    "Clipboard")
        # al final: lo que solo vale para KRunner
        tabs.addTab(scrolled(self._build_krunner_tab()), QIcon.fromTheme("krunner"), "KRunner")

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Apply | QDialogButtonBox.StandardButton.Cancel
        )
        open_btn = self.buttons.addButton("Open Config File", QDialogButtonBox.ButtonRole.ResetRole)
        open_btn.setIcon(QIcon.fromTheme("document-open"))
        open_btn.clicked.connect(self.open_file)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.buttons.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(self.save)

        # la última pestaña usada desde que arrancó el programa
        self.tabs = tabs
        tabs.setCurrentIndex(last_tab(tabs.count()))
        tabs.currentChanged.connect(remember_tab)

        layout = QVBoxLayout(self)
        layout.addWidget(tabs)
        layout.addWidget(self.buttons)

        self.preview_timer = QTimer(self, singleShot=True, interval=300)
        self.preview_timer.timeout.connect(self.update_preview)

        translate_widgets(self)  # what was built in English, in the language in use
        self.load()

    # ---- UI construction

    def _build_general_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)

        self.language_combo = QComboBox()
        for name in LANGUAGES:
            self.language_combo.addItem(LANGUAGE_NAMES[name], name)
        self.language_combo.currentIndexChanged.connect(self._general_changed)
        form.addRow("Language:", self.language_combo)
        self._tip(form,
            "The language of the window, of this dialog, of the results and of the "
            "notifications. The help and list pages are in English.")

        self.min_prefix_spin = QSpinBox(minimum=0, maximum=20)
        self.min_prefix_spin.setSpecialValueText("Off (exact matches only)")
        self.min_prefix_spin.setSuffix(" characters")
        self.min_prefix_spin.valueChanged.connect(self._general_changed)
        form.addRow("Suggest partial matches after:", self.min_prefix_spin)
        self._tip(form,
            "Also offer abbreviations that start with what you typed (e.g. <code>tm</code> "
            "suggests <code>tmrw</code>), ranked below exact matches.")

        self.timeout_spin = QDoubleSpinBox(minimum=0.1, maximum=30, singleStep=0.5, decimals=1)
        self.timeout_spin.setSuffix(" s")
        self.timeout_spin.valueChanged.connect(self._general_changed)
        form.addRow("Shell command timeout:", self.timeout_spin)
        self._tip(form,
            "Maximum run time for <code>{cmd:…}</code> placeholders. Commands run on "
            "every keystroke that matches, so keep them fast.")

        # Claude: con qué se le pregunta (el campo «Ask Claude» de cada abreviatura)
        self.ai_loaded = dict(AI_DEFAULTS)  # command and effort have no editor: kept
        self.ai_backend_combo = QComboBox()
        self.ai_backend_combo.addItem("The claude command (Claude Code)", "claude-code")
        self.ai_backend_combo.addItem("The Anthropic API (needs a key)", "api")
        self.ai_backend_combo.currentIndexChanged.connect(self._general_changed)
        form.addRow("Ask Claude with:", self.ai_backend_combo)
        self.ai_model_edit = QLineEdit(placeholderText="default")
        self.ai_model_edit.textChanged.connect(self._general_changed)
        form.addRow("Model:", self.ai_model_edit)
        self.ai_timeout_spin = QDoubleSpinBox(minimum=TIMEOUT_RANGE[0], maximum=TIMEOUT_RANGE[1],
                                              singleStep=10, decimals=0)
        self.ai_timeout_spin.setSuffix(" s")
        self.ai_timeout_spin.valueChanged.connect(self._general_changed)
        form.addRow("Wait for Claude:", self.ai_timeout_spin)
        self._tip(form,
            "The claude command uses your Claude Code account, with no key. The API needs "
            "<code>ANTHROPIC_API_KEY</code> or <code>ant auth login</code>, and each "
            "request is paid. Text is sent only when you press Enter.", rows=3)

        self.notify_check = QCheckBox("Show a notification after copying")
        self.notify_check.toggled.connect(self._general_changed)
        form.addRow("Notifications:", self.notify_check)
        self._tip(form,
            "Abbreviations computed on Enter, and errors, always notify, since their "
            "result isn't shown in KRunner or in the window.")

        self.rank_check = QCheckBox("Rank abbreviations you use often and recently higher")
        self.rank_check.toggled.connect(self._general_changed)
        form.addRow("Ranking:", self.rank_check)
        self.fuzzy_check = QCheckBox("Also find names with the letters in order (mcrns: macrons)")
        self.fuzzy_check.toggled.connect(self._general_changed)
        form.addRow("Fuzzy:", self.fuzzy_check)
        self.restore_check = QCheckBox("After pasting, put back what was on the clipboard")
        self.restore_check.toggled.connect(self._general_changed)
        form.addRow("Pasting:", self.restore_check)
        # fcitx5: la tecla de la Frase rápida y el nombre escriben la abreviatura
        self.quick_phrase_check = QCheckBox("Offer the fixed abbreviations in fcitx5's "
                                            "Quick Phrase")
        self.quick_phrase_check.toggled.connect(self._general_changed)
        form.addRow("fcitx5:", self.quick_phrase_check)
        self._tip(form,
            "Where you write with fcitx5, its Quick Phrase key (Super+` or Super+;) and "
            "the name write the abbreviation. The fixed ones are in a file; the others "
            "(dates, clipboard, commands) need fcitx5-lua and the window app running. "
            "Typed text goes after a colon: <code>tr:hello</code>.")
        self.disabled_groups_edit = QLineEdit(placeholderText="e.g. LaTeX, Symbols")
        self.disabled_groups_edit.textChanged.connect(self._general_changed)
        form.addRow("Disabled groups:", self.disabled_groups_edit)
        self._tip(form,
            "Abbreviations in these groups (comma-separated) are not offered in KRunner "
            "nor in the window; other abbreviations can still include them with "
            "<code>{abbr:name}</code>.")
        # los idiomas en que también se buscan los emojis (además del inglés y la interfaz)
        self.emoji_languages_edit = QLineEdit(placeholderText="e.g. es, fr")
        self.emoji_languages_edit.textChanged.connect(self._general_changed)
        form.addRow("Emoji languages:", self.emoji_languages_edit)
        self._tip(form,
            "<code>emoji star</code> searches the names and keywords of the emoji in English "
            "and in the language of the interface; these languages (comma-separated codes, "
            "like es or fr) too. The names come from Unicode (CLDR).")
        # en una fila: las copias automáticas, y guardar o cargar un archivo propio
        row = QHBoxLayout()
        restore = QPushButton(QIcon.fromTheme("document-revert"), "Restore…")
        restore.clicked.connect(self.restore_backup)
        export = QPushButton(QIcon.fromTheme("document-save-as"), "Save to a File…")
        export.clicked.connect(lambda: self.export_config())
        load = QPushButton(QIcon.fromTheme("document-open"), "Load from a File…")
        load.clicked.connect(lambda: self.import_config())
        for button in (restore, export, load):
            row.addWidget(button)
        form.addRow("Backups:", row)
        self._tip(form,
            "Restore: every save keeps a dated copy of the file (the last 20); restoring one "
            "loads it here. Save to a File: the settings and the abbreviations, as they are "
            "here now, in a file of your choice (to keep, or for another computer). Load from "
            "a File asks whether to take everything, only the settings or only the "
            "abbreviations. What is loaded is written only when you save; the global "
            "shortcuts and the autostart are not in the files.")
        return w

    def _build_krunner_tab(self) -> QWidget:
        """What concerns only KRunner: the trigger keyword."""
        w = QWidget()
        form = QFormLayout(w)
        self.prefix_edit = QLineEdit(placeholderText="(none — react to any input)")
        self.prefix_edit.textChanged.connect(self._general_changed)
        form.addRow("Trigger keyword:", self.prefix_edit)
        self._tip(form,
            "Only for KRunner: handle the queries that start with this keyword, e.g. "
            "<code>ex isod</code>. A word keyword must be followed by a space; a "
            "symbol such as <code>;</code> need not be. The keyword alone lists all "
            "abbreviations, and <code>ex settings</code> opens this dialog. Leave "
            "empty to match abbreviations directly. The window without KRunner needs "
            "no keyword.")
        self.trigger_example = QLabel()
        form.addRow("", self.trigger_example)
        return w

    def _build_clipboard_tab(self) -> QWidget:
        """py-abbr's clipboard history ([clipboard] in the file)."""
        w = QWidget()
        form = QFormLayout(w)
        self.history_combo = QComboBox()
        self.history_combo.addItem("py-abbr's own", "own")
        self.history_combo.addItem("Klipper's (Plasma)", "klipper")
        form.addRow("History:", self.history_combo)
        form.addRow("Shortcut:", self._shortcut_field(clip=True))
        self._tip(form,
            "With py-abbr's own history, the window (which must be running: start it with "
            "the session) keeps what you copy, and <code>clip …</code> lists it in the "
            "window and in KRunner. Turn Klipper off then (in the system tray settings), so "
            "that only one program keeps the clipboard.")
        self.clip_items_spin = QSpinBox(minimum=MAX_ITEMS_RANGE[0], maximum=MAX_ITEMS_RANGE[1],
                                        singleStep=50, suffix=" entries")
        form.addRow("Keep:", self.clip_items_spin)
        self.clip_size_spin = QDoubleSpinBox(minimum=0.1, maximum=100, singleStep=1,
                                             decimals=1, suffix=" MB")
        form.addRow("At most:", self.clip_size_spin)
        self._tip(form,
            "The pinned entries are always kept. Bigger copies are not kept.")
        self.clip_images_check = QCheckBox("Keep pictures too")
        form.addRow("Pictures:", self.clip_images_check)
        self.clip_keep_check = QCheckBox("Put the last entry back when the clipboard empties")
        form.addRow("Contents:", self.clip_keep_check)
        self._tip(form,
            "When the program that copied something closes, the clipboard empties; with "
            "this, py-abbr puts back what you copied last.")
        self.clip_primary_check = QCheckBox("Keep also what is only selected")
        form.addRow("Selection:", self.clip_primary_check)
        self.clip_sync_check = QCheckBox("Selection and clipboard in step: what is selected "
                                         "is copied, and what is copied is selected")
        form.addRow("", self.clip_sync_check)
        self.clip_exclude_edit = QLineEdit(placeholderText="e.g. org.keepassxc.KeePassXC")
        form.addRow("Not from:", self.clip_exclude_edit)
        self._tip(form,
            "Programs (their window class or desktop file name, comma-separated) whose "
            "copies are not kept. What a password manager marks as secret is never kept.")
        self.clip_ignore_edit = QPlainTextEdit(placeholderText=r"e.g. ^\d{6}$ (one per line)")
        self.clip_ignore_edit.setFixedHeight(self.fontMetrics().lineSpacing() * 3 + 12)
        form.addRow("Not if it matches:", self.clip_ignore_edit)
        self._tip(form,
            "Regular expressions, one per line: a copied text that matches one of them is "
            "not kept (one-time codes, card numbers).")
        self.clip_age_spin = QSpinBox(minimum=0, maximum=MAX_AGE_DAYS, suffix=" days",
                                      specialValueText="Never")
        form.addRow("Forget after:", self.clip_age_spin)
        clear = QPushButton(QIcon.fromTheme("edit-clear-history"), "Clear History")
        clear.clicked.connect(self.clear_history)
        form.addRow("", clear)
        for widget in (self.clip_images_check, self.clip_keep_check, self.clip_primary_check,
                       self.clip_sync_check):
            widget.toggled.connect(self._general_changed)
        for spin in (self.clip_items_spin, self.clip_size_spin, self.clip_age_spin):
            spin.valueChanged.connect(self._general_changed)
        self.clip_ignore_edit.textChanged.connect(self._general_changed)
        self.history_combo.currentIndexChanged.connect(self._general_changed)
        self.clip_exclude_edit.textChanged.connect(self._general_changed)
        return w

    def _load_clipboard(self, clipboard: dict) -> None:
        self.history_combo.setCurrentIndex(0 if clipboard["history"] == "own" else 1)
        self.clip_items_spin.setValue(clipboard["max_items"])
        self.clip_size_spin.setValue(clipboard["max_size_mb"])
        self.clip_images_check.setChecked(clipboard["images"])
        self.clip_keep_check.setChecked(clipboard["keep_contents"])
        self.clip_primary_check.setChecked(clipboard["primary"])
        self.clip_sync_check.setChecked(clipboard["sync_selection"])
        self.clip_exclude_edit.setText(", ".join(clipboard["exclude"]))
        self.clip_ignore_edit.setPlainText("\n".join(clipboard["ignore"]))
        self.clip_age_spin.setValue(clipboard["max_age_days"])

    def ai_settings(self) -> dict:
        """[ai] as edited here (command and effort as they were in the file)."""
        return ai_settings({**self.ai_loaded,
                            "backend": self.ai_backend_combo.currentData(),
                            "model": self.ai_model_edit.text().strip(),
                            "timeout": self.ai_timeout_spin.value()})

    def _clipboard_settings(self) -> dict:
        return clipboard_settings({
            "history": self.history_combo.currentData(),
            "max_items": self.clip_items_spin.value(),
            "max_size_mb": round(self.clip_size_spin.value(), 1),
            "images": self.clip_images_check.isChecked(),
            "keep_contents": self.clip_keep_check.isChecked(),
            "primary": self.clip_primary_check.isChecked(),
            "sync_selection": self.clip_sync_check.isChecked(),
            "exclude": [p.strip() for p in self.clip_exclude_edit.text().split(",")
                        if p.strip()],
            "ignore": [p for p in self.clip_ignore_edit.toPlainText().splitlines() if p.strip()],
            "max_age_days": self.clip_age_spin.value(),
        })

    def _sync_quick_phrase(self) -> None:
        """fcitx5's Quick Phrase, also when the window app is not running."""
        from py_abbr_config import Config
        from py_abbr_i18n import language, set_language
        from py_abbr_quickphrase import sync

        shown = language()  # leer la configuración cambia el idioma: el del diálogo queda
        try:
            cfg = Config(self.path)
            cfg.reload_if_changed()
            sync(cfg)
        except Exception as e:  # nunca impide guardar
            print(f"quick phrases: {e}", file=sys.stderr)
        finally:
            set_language(shown)

    def restore_backup(self) -> None:
        """Choose a dated copy and load it into the dialog (not saved yet)."""
        copies = backups()
        if not copies:
            QMessageBox.information(self, tr("Restore a Backup"), tr("There are no backups yet."))
            return
        labels = []
        for path in copies:
            try:
                count = len(load_config(path)[1])
            except (OSError, tomllib.TOMLDecodeError):
                count = 0
            when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(path.stat().st_mtime))
            labels.append(tr("{} ({} abbreviations)").format(when, count))
        label, ok = QInputDialog.getItem(self, tr("Restore a Backup"),
                                         tr("Load the file as it was on:"), labels, 0, False)
        if not ok:
            return
        self.load(copies[labels.index(label)])
        self.set_dirty(True)  # se escribe solo al guardar

    def export_config(self, path: str | Path | None = None) -> Path | None:
        """Write the settings and abbreviations shown now to a file; the file, or None."""
        if path is None:
            default = Path.home() / f"py-abbr-{time.strftime('%Y-%m-%d')}.toml"
            path, _ = QFileDialog.getSaveFileName(self, tr("Save to a File"), str(default),
                                                  tr("TOML files (*.toml)"))
            if not path:
                return None
        path = Path(path)
        text = dump_config(self.current_settings(), self.entries)
        tomllib.loads(text)  # que se pueda volver a leer
        try:
            path.write_text(text)
        except OSError as e:
            QMessageBox.warning(self, tr("Save to a File"), str(e))
            return None
        return path

    def import_config(self, path: str | Path | None = None, part: str | None = None) -> bool:
        """Load a saved file into the dialog: "all", "settings" or "abbreviations" (asked
        when None). Nothing is written until Save; whether something was loaded."""
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, tr("Load from a File"), str(Path.home()),
                                                  tr("TOML files (*.toml)"))
            if not path:
                return False
        path = Path(path)
        try:
            settings, entries = load_config(path)
        except (OSError, tomllib.TOMLDecodeError) as e:
            QMessageBox.critical(self, tr("Cannot read configuration"), f"{path}\n\n{e}")
            return False
        if part is None:
            box = QMessageBox(QMessageBox.Icon.Question, tr("Load from a File"),
                              tr("What should be taken from {}? ({} abbreviations)")
                              .format(path.name, len(entries)), parent=self)
            buttons = {box.addButton(tr("Everything"), QMessageBox.ButtonRole.AcceptRole): "all",
                       box.addButton(tr("Only the Settings"), QMessageBox.ButtonRole.AcceptRole):
                           "settings",
                       box.addButton(tr("Only the Abbreviations"),
                                     QMessageBox.ButtonRole.AcceptRole): "abbreviations"}
            box.addButton(QMessageBox.StandardButton.Cancel)
            box.exec()
            part = buttons.get(box.clickedButton())
            if part is None:
                return False
        # se arma el archivo que resulta, y el diálogo lo carga como una copia de seguridad
        if part == "settings":
            settings, entries = settings, self.entries
        elif part == "abbreviations":
            settings = self.current_settings()
        mixed = Path(tempfile.mkdtemp(prefix="py-abbr-")) / "abbreviations.toml"
        mixed.write_text(dump_config(settings, entries))
        try:
            self.load(mixed)
        finally:
            shutil.rmtree(mixed.parent, ignore_errors=True)
        self.set_dirty(True)
        return True

    def clear_history(self) -> None:
        """Delete py-abbr's clipboard history, but the pinned entries (asked first)."""
        from py_abbr_clipboard import History

        if QMessageBox.question(self, tr("Clear History"),
                                tr("Delete the clipboard history? The pinned entries stay.")
                                ) != QMessageBox.StandardButton.Yes:
            return
        History().clear(keep_pinned=True)

    def _build_keys_tab(self) -> QWidget:
        """The keys of the window ([window] key_… in the file)."""
        w = QWidget()
        form = QFormLayout(w)
        form.addRow(self._hint(
            "The keys of the window without KRunner. Click a field and press the new "
            "combination; the small button that appears at its end clears it, and an empty "
            "field is the usual key. Esc always closes the window, and the arrows move in "
            "the list."
        ))
        self.key_edits = {}
        for name, label in KEY_LABELS.items():
            edit = QKeySequenceEdit()
            if hasattr(edit, "setMaximumSequenceLength"):  # Qt 6.5: one combination
                edit.setMaximumSequenceLength(1)
            if hasattr(edit, "setClearButtonEnabled"):
                edit.setClearButtonEnabled(True)
            edit.keySequenceChanged.connect(self._general_changed)
            self.key_edits[name] = edit
            form.addRow(f"{tr(label)}:", edit)
        reset = QPushButton(QIcon.fromTheme("edit-undo"), "Usual Keys")
        reset.clicked.connect(lambda: [self.key_edits[n].setKeySequence(
            QKeySequence(WINDOW_DEFAULTS[n])) for n in WINDOW_KEYS])
        form.addRow("", reset)
        return w

    def key_problem(self) -> str:
        """Two actions with the same key, said in words; "" if there are none."""
        seen = {}
        for name, edit in self.key_edits.items():
            text = edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText) \
                or WINDOW_DEFAULTS[name]
            if text.lower() in seen:
                return tr("“{}” and “{}” have the same key, {}.").format(
                    tr(KEY_LABELS[seen[text.lower()]]), tr(KEY_LABELS[name]), text)
            seen[text.lower()] = name
        return ""

    def _build_look_tab(self) -> QWidget:
        """How the window looks: font, colors, the list and the frame ([window] too)."""
        w = QWidget()
        form = QFormLayout(w)
        self.system_font_check = QCheckBox("The font of the system")
        self.font_combo = QFontComboBox()
        self.font_size_spin = QDoubleSpinBox(minimum=0, maximum=72, singleStep=1, decimals=1)
        self.font_size_spin.setSpecialValueText("System size")
        self.font_size_spin.setSuffix(" pt")
        # sin fuente propia, la lista de fuentes no sirve
        self.system_font_check.toggled.connect(lambda on: self.font_combo.setEnabled(not on))
        row = QHBoxLayout()
        row.addWidget(self.system_font_check)
        row.addWidget(self.font_combo, 1)
        row.addWidget(self.font_size_spin)
        form.addRow("Font:", row)

        self.scheme_combo = QComboBox()
        for scheme in COLOR_SCHEMES:
            if scheme == "doom-one":  # una raya antes de los de Doom Emacs
                self.scheme_combo.insertSeparator(self.scheme_combo.count())
            self.scheme_combo.addItem(THEME_NAMES[scheme], scheme)
        self.scheme_combo.setMaxVisibleItems(len(COLOR_SCHEMES) + 1)  # all, without scrolling
        form.addRow("Colors:", self.scheme_combo)
        self._tip(form,
            "The theme of the window, of this dialog and of the questions; the rest of the "
            "desktop stays as it is. Breeze and Breeze Dark are the colors of KDE; the ones "
            "called Doom are themes of Doom Emacs.")

        self.density_combo = QComboBox()
        for value, text in (("compact", "Compact: one line per result"),
                            ("normal", "Normal: two lines"),
                            ("roomy", "Roomy: two lines, more space")):
            self.density_combo.addItem(text, value)
        form.addRow("List:", self.density_combo)
        self.numbers_check = QCheckBox("The numbers of Alt+1…9")
        self.icons_check = QCheckBox("The icons")
        self.alternate_check = QCheckBox("Every other row shaded")
        row = QHBoxLayout()
        for check in (self.numbers_check, self.icons_check, self.alternate_check):
            row.addWidget(check)
        row.addStretch(1)
        form.addRow("Show:", row)
        self.hints_check = QCheckBox("The line of keys at the bottom")
        form.addRow("", self.hints_check)
        self.headers_check = QCheckBox("The name of each group above its abbreviations")
        form.addRow("", self.headers_check)

        self.preview_lines_spin = QSpinBox(minimum=PREVIEW_LINES_RANGE[0],
                                           maximum=PREVIEW_LINES_RANGE[1], suffix=" lines")
        self.preview_font_combo = QComboBox()
        self.preview_font_combo.addItem("Monospace", "mono")
        self.preview_font_combo.addItem("The font of the window", "window")
        row = QHBoxLayout()
        row.addWidget(self.preview_lines_spin)
        row.addWidget(self.preview_font_combo, 1)
        form.addRow("Preview:", row)
        self._tip(form, "The font is for plain text; formatted text (Markdown, "
                                   "HTML) uses the font of the window.")

        self.opacity_spin = QSpinBox(minimum=OPACITY_RANGE[0], maximum=OPACITY_RANGE[1],
                                     singleStep=5, suffix=" %")
        form.addRow("Opacity:", self.opacity_spin)
        self.round_check = QCheckBox("Round corners")
        self.border_check = QCheckBox("A thin border")
        self.shadow_check = QCheckBox("A shadow")
        row = QHBoxLayout()
        row.addWidget(self.round_check)
        row.addWidget(self.border_check)
        row.addWidget(self.shadow_check)
        row.addStretch(1)
        form.addRow("Frame:", row)
        self.animate_check = QCheckBox("Fade in when it opens, and out when it closes")
        form.addRow("Animation:", self.animate_check)

        for check in (self.system_font_check, self.numbers_check, self.icons_check,
                      self.alternate_check, self.hints_check, self.headers_check,
                      self.round_check, self.shadow_check, self.animate_check,
                      self.border_check):
            check.toggled.connect(self._general_changed)
        for spin in (self.font_size_spin, self.preview_lines_spin, self.opacity_spin):
            spin.valueChanged.connect(self._general_changed)
        for combo in (self.scheme_combo, self.density_combo, self.preview_font_combo):
            combo.currentIndexChanged.connect(self._general_changed)
        self.font_combo.currentFontChanged.connect(self._general_changed)
        return w

    def _shortcut_field(self, clip: bool) -> QWidget:
        """A global key for the window or the history; in Plasma, set when saving."""
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        edit = QKeySequenceEdit()
        if hasattr(edit, "setMaximumSequenceLength"):  # Qt 6.5
            edit.setMaximumSequenceLength(1)
        edit.keySequenceChanged.connect(self._general_changed)
        clear = QPushButton(QIcon.fromTheme("edit-clear"), "Clear")
        clear.clicked.connect(edit.clear)
        row.addWidget(edit, 1)
        row.addWidget(clear)
        layout.addLayout(row)
        note = self._hint(
            "Outside Plasma, give the command <code>py-abbr app --clip</code> a shortcut in "
            "the keyboard settings of your desktop." if clip else
            "Outside Plasma, give the command <code>py-abbr app</code> a shortcut in the "
            "keyboard settings of your desktop.")
        layout.addWidget(note)
        # la tecla leída al abrir, para cambiarla solo si cambió
        self.shortcut_fields[clip] = (edit, clear, note)
        return box

    def _load_shortcuts(self) -> None:
        """The keys set now in Plasma; without Plasma the fields are off, with a note."""
        from py_abbr_klipper import session_plasma, shortcut_of

        self.plasma = session_plasma()
        for clip, (edit, clear, note) in self.shortcut_fields.items():
            key = 0
            if self.plasma is not None:
                try:
                    key = shortcut_of(self.plasma, clip)
                except Exception:  # kglobalaccel sin responder: como sin Plasma
                    self.plasma = None
            edit.setKeySequence(QKeySequence(key) if key else QKeySequence())
            self.loaded_keys[clip] = key
            for widget in (edit, clear):
                widget.setEnabled(self.plasma is not None)
            note.setVisible(self.plasma is None)

    def _save_shortcuts(self) -> None:
        """Set the keys that changed; tell which program has a key already."""
        from py_abbr_klipper import set_shortcut

        if self.plasma is None:
            return
        for clip, (edit, _, _) in self.shortcut_fields.items():
            sequence = edit.keySequence()
            key = sequence[0].toCombined() if sequence.count() else 0
            if key == self.loaded_keys.get(clip):
                continue
            try:
                others = set_shortcut(self.plasma, clip, key)
            except Exception as e:
                QMessageBox.warning(self, tr("Shortcut"), str(e))
                continue
            if others:
                QMessageBox.warning(self, tr("Shortcut"), tr(
                    "{} is already used by {}. Choose another key, or free it in System "
                    "Settings, Shortcuts.").format(sequence.toString(
                        QKeySequence.SequenceFormat.NativeText), ", ".join(others)))
                continue
            self.loaded_keys[clip] = key

    def _build_window_tab(self) -> QWidget:
        """The options of the window without KRunner ([window] in the file)."""
        w = QWidget()
        form = QFormLayout(w)
        form.addRow(self._hint(
            "These options are only for the window without KRunner. It opens with the "
            "command <code>py-abbr app</code> (or <code>py_abbr_app.py</code> in "
            "the folder of the program), and the same command hides it again. The window "
            "takes the changes at once, when you save."
        ))
        form.addRow("Shortcut:", self._shortcut_field(clip=False))

        self.width_spin = QSpinBox(minimum=WIDTH_RANGE[0], maximum=WIDTH_RANGE[1],
                                   singleStep=20, suffix=" px")
        form.addRow("Width:", self.width_spin)
        self.rows_spin = QSpinBox(minimum=ROWS_RANGE[0], maximum=ROWS_RANGE[1],
                                  suffix=" results")
        form.addRow("Height of the list:", self.rows_spin)
        self.preview_check = QCheckBox("Show the whole result under the list")
        form.addRow("Preview:", self.preview_check)
        self.center_check = QCheckBox("In the middle of the screen (if not: centred in its "
                                      "upper part)")
        form.addRow("Position:", self.center_check)
        self.paste_delay_spin = QDoubleSpinBox(minimum=PASTE_DELAY_RANGE[0],
                                               maximum=PASTE_DELAY_RANGE[1], singleStep=0.1,
                                               decimals=1, suffix=" s")
        form.addRow("Paste after:", self.paste_delay_spin)
        self._tip(form,
            "When a key pastes, the window closes first, and the paste comes after this "
            "time, so the window where you were has the focus again. Make it longer if "
            "the paste goes nowhere.")
        self.blur_check = QCheckBox("Close it when another window gets the focus")
        form.addRow("Focus:", self.blur_check)
        self.recent_check = QCheckBox("Show the last abbreviations used when it opens")
        self.recent_spin = QSpinBox(minimum=RECENT_RANGE[0], maximum=RECENT_RANGE[1])
        self.recent_check.toggled.connect(self.recent_spin.setEnabled)
        recent_row = QHBoxLayout()
        recent_row.addWidget(self.recent_check)
        recent_row.addWidget(QLabel("How many:"))
        recent_row.addWidget(self.recent_spin)
        recent_row.addStretch(1)
        form.addRow("Recent:", recent_row)

        self.tray_check = QCheckBox("Show its icon in the system tray")
        form.addRow("Tray:", self.tray_check)
        self.autostart_check = QCheckBox("Start it with the session, hidden in the tray")
        form.addRow("Start:", self.autostart_check)
        self._tip(form,
            "Without the tray icon, the shortcut is the only way to open the window. "
            "The start with the session works from the next login.")

        # cualquier cambio marca el diálogo como modificado
        for check in (self.preview_check, self.blur_check,
                      self.tray_check, self.autostart_check, self.center_check,
                      self.recent_check):
            check.toggled.connect(self._general_changed)
        for spin in (self.width_spin, self.rows_spin, self.recent_spin,
                     self.paste_delay_spin):
            spin.valueChanged.connect(self._general_changed)
        return w

    def _load_window(self, window: dict) -> None:
        self.system_font_check.setChecked(not window["font"])
        self.font_combo.setEnabled(bool(window["font"]))
        if window["font"]:
            self.font_combo.setCurrentFont(QFont(window["font"]))
        self.font_size_spin.setValue(window["font_size"])
        self.scheme_combo.setCurrentIndex(self.scheme_combo.findData(window["color_scheme"]))
        self.width_spin.setValue(window["width"])
        self.rows_spin.setValue(window["rows"])
        self.preview_check.setChecked(window["preview"])
        self.blur_check.setChecked(window["hide_on_blur"])
        self.tray_check.setChecked(window["tray_icon"])
        self.autostart_check.setChecked(autostart_enabled())
        self.center_check.setChecked(window["center"])
        self.recent_check.setChecked(window["recent"])
        self.recent_spin.setValue(window["recent_count"])
        self.recent_spin.setEnabled(window["recent"])
        self.paste_delay_spin.setValue(window["paste_delay"])
        self.density_combo.setCurrentIndex(DENSITIES.index(window["density"]))
        self.numbers_check.setChecked(window["numbers"])
        self.icons_check.setChecked(window["icons"])
        self.alternate_check.setChecked(window["alternate_rows"])
        self.headers_check.setChecked(window["group_headers"])
        self.hints_check.setChecked(window["key_hints"])
        self.preview_lines_spin.setValue(window["preview_lines"])
        self.preview_font_combo.setCurrentIndex(PREVIEW_FONTS.index(window["preview_font"]))
        self.opacity_spin.setValue(window["opacity"])
        self.round_check.setChecked(window["corners"] == "round")
        self.shadow_check.setChecked(window["shadow"])
        self.animate_check.setChecked(window["animate"])
        self.border_check.setChecked(window["border"])
        for name, edit in self.key_edits.items():
            edit.setKeySequence(QKeySequence(window[name]))

    def _window_settings(self) -> dict:
        return {
            "font": "" if self.system_font_check.isChecked()
            else self.font_combo.currentFont().family(),
            "font_size": round(self.font_size_spin.value(), 1),
            "color_scheme": self.scheme_combo.currentData(),
            "width": self.width_spin.value(),
            "rows": self.rows_spin.value(),
            "preview": self.preview_check.isChecked(),
            "hide_on_blur": self.blur_check.isChecked(),
            "tray_icon": self.tray_check.isChecked(),
            "center": self.center_check.isChecked(),
            "recent": self.recent_check.isChecked(),
            "recent_count": self.recent_spin.value(),
            "paste_delay": round(self.paste_delay_spin.value(), 1),
            "density": self.density_combo.currentData(),
            "numbers": self.numbers_check.isChecked(),
            "icons": self.icons_check.isChecked(),
            "alternate_rows": self.alternate_check.isChecked(),
            "group_headers": self.headers_check.isChecked(),
            "key_hints": self.hints_check.isChecked(),
            "preview_lines": self.preview_lines_spin.value(),
            "preview_font": self.preview_font_combo.currentData(),
            "opacity": self.opacity_spin.value(),
            "corners": "round" if self.round_check.isChecked() else "square",
            "shadow": self.shadow_check.isChecked(),
            "animate": self.animate_check.isChecked(),
            "border": self.border_check.isChecked(),
            # an empty field is the usual key
            **{name: edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
               or WINDOW_DEFAULTS[name] for name, edit in self.key_edits.items()},
        }

    def _build_abbr_tab(self) -> QWidget:
        # left: filter + list + add/remove
        self.filter_edit = QLineEdit(placeholderText="Filter…", clearButtonEnabled=True)
        self.filter_edit.textChanged.connect(self.apply_filter)
        self.list = QListWidget()
        self.list.setItemDelegate(EntryDelegate(self.list))
        self.list.currentRowChanged.connect(self.show_entry)
        # clic derecho: duplicar, quitar, proponer para los ejemplos
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.entry_menu)

        add_btn = QPushButton(QIcon.fromTheme("list-add"), "Add")
        add_btn.clicked.connect(self.add_entry)
        dup_btn = QPushButton(QIcon.fromTheme("edit-copy"), "Duplicate")
        dup_btn.clicked.connect(self.duplicate_entry)
        self.remove_btn = QPushButton(QIcon.fromTheme("list-remove"), "Remove")
        self.remove_btn.clicked.connect(self.remove_entry)
        self.undo_btn = QPushButton(QIcon.fromTheme("edit-undo"), "Undo")
        self.undo_btn.clicked.connect(self.undo_remove)
        del_action = QAction(self.list, shortcut=QKeySequence.StandardKey.Delete,
                             shortcutContext=Qt.ShortcutContext.WidgetShortcut)
        del_action.triggered.connect(self.remove_entry)
        self.list.addAction(del_action)
        # only in the list: in the fields, Ctrl+Z undoes typing
        undo_action = QAction(self.list, shortcut=QKeySequence.StandardKey.Undo,
                              shortcutContext=Qt.ShortcutContext.WidgetShortcut)
        undo_action.triggered.connect(self.undo_remove)
        self.list.addAction(undo_action)

        btns = QHBoxLayout()
        for b in (add_btn, dup_btn, self.remove_btn, self.undo_btn):
            btns.addWidget(b)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        # el orden de la lista: solo la vista, el archivo guarda el suyo
        self.sort_combo = QComboBox()
        for name, label in SORTS:
            self.sort_combo.addItem(label, name)
        self.sort_combo.setToolTip("The order of the list (the file keeps its own)")
        index = self.sort_combo.findData(load_dialog_state().get("sort", "group"))
        self.sort_combo.setCurrentIndex(max(0, index))
        self.sort_combo.currentIndexChanged.connect(self.sort_changed)
        top = QHBoxLayout()
        top.addWidget(self.filter_edit, 1)
        top.addWidget(self.sort_combo)
        lv.addLayout(top)
        lv.addWidget(self.list)
        lv.addLayout(btns)

        # right: editor
        self.key_edit = QLineEdit()
        self.desc_edit = QLineEdit(placeholderText="optional, shown under the result")
        self.keywords_edit = QLineEdit(placeholderText="optional words that also find it, e.g. fecha hoy")
        self.aliases_edit = QLineEdit(placeholderText="optional other names, e.g. fh hoy")
        self.group_edit = QLineEdit(placeholderText="optional, e.g. LaTeX; shown as KRunner's category")
        self.ai_edit = QLineEdit(placeholderText="optional, e.g. Reformulate this better in English")
        self.ai_edit.setToolTip(tr(
            "An instruction for Claude. On Enter, the expansion (empty: the text written "
            "after the abbreviation, or else the clipboard) goes to Claude with it, and "
            "Claude's answer is pasted or copied. Nothing is sent while you type."))
        self.action_combo = QComboBox()
        self.action_combo.addItem("Copy (or paste) the expansion", "")
        self.action_combo.addItem("Open it (a link, file or folder)", "open")
        self.when_edit = QLineEdit(placeholderText=r"optional regex, e.g. ^https?:// or 10\.\d{4,}/")
        self.apps_edit = QLineEdit(placeholderText="optional programs, e.g. kate org.kde.kile")
        self.when_edit.setToolTip("When the clipboard matches, typing just the keyword lists "
                                  "this abbreviation first.")
        self.case_check = QCheckBox("Match the case typed: Sig → Capitalized, SIG → UPPERCASE")
        self.format_combo = QComboBox()
        for label, value in (("Plain text", ""), ("Markdown → formatted text", "markdown"),
                             ("HTML → formatted text", "html")):
            self.format_combo.addItem(label, value)
        self.format_combo.setToolTip(
            "Formatted abbreviations are copied as rich text (bold, italics, links, lists) "
            "for mail, office and web editors; terminals get the plain text when pasting.")
        self.icon_edit = QLineEdit(placeholderText="edit-paste")
        self.icon_preview = QLabel()
        icon_row = QHBoxLayout()
        icon_row.addWidget(self.icon_edit)
        icon_row.addWidget(self.icon_preview)

        self.text_edit = QPlainTextEdit()
        self.text_edit.setTabChangesFocus(True)
        insert_btn = QToolButton(text="Insert Placeholder", icon=QIcon.fromTheme("insert-text"))
        insert_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        insert_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(insert_btn)
        for label, snippet in PLACEHOLDERS:
            if label is None:
                menu.addSeparator()
            else:
                menu.addAction(f"{label}\t{snippet}", lambda s=snippet: self.insert_placeholder(s))
        menu.addSeparator()
        filters = menu.addMenu("Filters")
        filters.setToolTipsVisible(True)
        for name, (_, min_args, _, desc) in FILTERS.items():
            # for required arguments, insert the call shown in the description, e.g. "replace(old, new)"
            call = re.search(rf"\b{name}\([^)]*\)", desc) if min_args else None
            snippet = "|" + (call[0] if call else name)
            filters.addAction(f"{desc}\t{snippet}", lambda s=snippet: self.insert_filter(s))
        insert_btn.setMenu(menu)

        self.arg_edit = QLineEdit(placeholderText="text typed after the abbreviation")
        self.preview = QPlainTextEdit(readOnly=True)
        self.preview.setMaximumHeight(90)

        self.editor = QGroupBox("Abbreviation")
        form = QFormLayout(self.editor)
        form.addRow("Abbreviation:", self.key_edit)
        # what would stop saving, shown while editing instead of only on Save
        self.problem_label = expanding(QLabel(wordWrap=True))
        self.problem_label.setStyleSheet("color: palette(link-visited);")
        form.addRow("", self.problem_label)
        form.addRow("Description:", self.desc_edit)
        form.addRow("Keywords:", self.keywords_edit)
        form.addRow("Aliases:", self.aliases_edit)
        form.addRow("Group:", self.group_edit)
        form.addRow("Icon:", icon_row)
        self.lazy_check = QCheckBox("Compute only when Enter is pressed")
        self.lazy_check.setToolTip(tr(
            "For slow or networked commands: KRunner shows the description instead of a "
            "live preview, and the result is copied (with a notification) when you press "
            "Enter. Commands may then run for up to {} s.").format(f"{LAZY_TIMEOUT:.0f}"))
        form.addRow("", self.lazy_check)
        # de reserva: se ofrece con lo escrito cuando nada coincide
        self.fallback_check = QCheckBox("Offer it when nothing matches, with what was typed")
        self.fallback_check.setToolTip(tr(
            "When a search finds nothing, this abbreviation is offered with all that was "
            "typed as its text (its argument or {input}): a web search, a dictionary, "
            "Claude. Only for abbreviations that take a text."))
        form.addRow("", self.fallback_check)
        form.addRow("Format:", self.format_combo)
        form.addRow("Enter:", self.action_combo)
        form.addRow("Ask Claude:", self.ai_edit)
        form.addRow("Suggest when:", self.when_edit)
        form.addRow("Only in:", self.apps_edit)
        form.addRow("", self.case_check)
        text_label = QWidget()
        tl = QVBoxLayout(text_label)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(QLabel("Expansion:"))
        tl.addWidget(insert_btn)
        tl.addStretch()
        form.addRow(text_label, self.text_edit)
        form.addRow("Test argument:", self.arg_edit)
        self.run_now_btn = QPushButton(QIcon.fromTheme("system-run"), "Run Now")
        self.run_now_btn.clicked.connect(lambda: self.update_preview(force=True))
        preview_label = QWidget()
        pl = QVBoxLayout(preview_label)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.addWidget(QLabel("Preview:"))
        pl.addWidget(self.run_now_btn)
        pl.addStretch()
        form.addRow(preview_label, self.preview)

        self.key_edit.textChanged.connect(self._entry_changed)
        self.desc_edit.textChanged.connect(self._entry_changed)
        self.icon_edit.textChanged.connect(self._entry_changed)
        self.lazy_check.toggled.connect(self._entry_changed)
        self.fallback_check.toggled.connect(self._entry_changed)
        self.keywords_edit.textChanged.connect(self._entry_changed)
        for w in (self.aliases_edit, self.group_edit, self.when_edit, self.apps_edit):
            w.textChanged.connect(self._entry_changed)
        self.action_combo.currentIndexChanged.connect(self._entry_changed)
        self.case_check.toggled.connect(self._entry_changed)
        self.format_combo.currentIndexChanged.connect(self._entry_changed)
        self.text_edit.textChanged.connect(self._entry_changed)
        self.ai_edit.textChanged.connect(self._entry_changed)
        self.arg_edit.textChanged.connect(lambda: self.preview_timer.start())
        self.group_edit.editingFinished.connect(self._group_edited)

        splitter = QSplitter()
        splitter.addWidget(left)
        splitter.addWidget(self.editor)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([340, 520])
        return splitter

    @staticmethod
    def _tip(form: QFormLayout, html: str, rows: int = 1) -> None:
        """The explanation of the last rows of form, as a tip shown when the mouse is over
        their label or their field (it was a text under them, and took too much room)."""
        widgets = []
        for row in range(max(0, form.rowCount() - rows), form.rowCount()):
            for role in (QFormLayout.ItemRole.LabelRole, QFormLayout.ItemRole.FieldRole):
                item = form.itemAt(row, role)
                if item is None:
                    continue
                if item.widget() is not None:
                    widgets.append(item.widget())
                    widgets += item.widget().findChildren(QWidget)
                elif item.layout() is not None:  # a row of several widgets
                    layout = item.layout()
                    for i in range(layout.count()):
                        if (child := layout.itemAt(i).widget()) is not None:
                            widgets.append(child)
        # traducida ya aquí: <qt> hace que Qt la parta en renglones
        text = tr(html)
        for widget in widgets:
            old = widget.toolTip()
            widget.setToolTip("<qt>" + (tr(old) + "<br><br>" if old else "") + text + "</qt>")

    @staticmethod
    def _hint(html: str) -> QLabel:
        label = QLabel(html, wordWrap=True)
        label.setEnabled(False)  # renders in the theme's dimmed text colour
        return expanding(label)

    # ---- load / save

    def load(self, src: Path | None = None):
        """Read the configuration (or src: a backup) into the dialog."""
        src = src or (self.path if self.path.exists() else EXAMPLE_CONFIG)
        try:
            settings, self.entries = load_config(src)
        except (OSError, tomllib.TOMLDecodeError) as e:
            QMessageBox.critical(self, tr("Cannot read configuration"), f"{src}\n\n{e}")
            settings, self.entries = {}, []
        self.paste_keys = settings.get("paste_keys", {})  # no editor: kept as loaded
        self.loading = True
        self.prefix_edit.setText(settings.get("prefix", DEFAULT_PREFIX))
        self.saved_prefix = self.prefix_edit.text()
        self.min_prefix_spin.setValue(int(settings.get("min_prefix_chars", 2)))
        self.timeout_spin.setValue(float(settings.get("cmd_timeout", CMD_TIMEOUT)))
        self.ai_loaded = settings.get("ai") or ai_settings({})
        self.ai_backend_combo.setCurrentIndex(max(0, self.ai_backend_combo.findData(
            self.ai_loaded["backend"])))
        self.ai_model_edit.setText(self.ai_loaded["model"])
        self.ai_timeout_spin.setValue(self.ai_loaded["timeout"])
        self.notify_check.setChecked(bool(settings.get("notify", True)))
        self.rank_check.setChecked(bool(settings.get("rank_by_use", True)))
        self.fuzzy_check.setChecked(bool(settings.get("fuzzy", True)))
        self.restore_check.setChecked(bool(settings.get("restore_clipboard", True)))
        self.quick_phrase_check.setChecked(bool(settings.get("quick_phrase", False)))
        language = settings.get("language", "auto")
        self.language_combo.setCurrentIndex(LANGUAGES.index(language)
                                            if language in LANGUAGES else 0)
        self._load_window(settings.get("window") or window_settings({}))
        self._load_clipboard(settings.get("clipboard") or clipboard_settings({}))
        self._load_shortcuts()
        self.disabled_groups_edit.setText(", ".join(as_list(settings.get("disabled_groups", []))))
        self.emoji_languages_edit.setText(", ".join(as_list(settings.get("emoji_languages", []))))
        self.loading = False
        self.removed.clear()
        self._update_undo()
        self.rebuild_list(None)  # selects the first abbreviation
        self._update_general()
        self.set_dirty(src != self.path)  # loaded from the example: not saved yet

    def validate(self) -> str | None:
        counts = self.key_counts()
        for e in self.entries:
            if problems := entry_problems(e, counts):
                return self._fail(e, next(iter(problems.values())))
        return self.prefix_problem() or self.key_problem() or None

    def select_key(self, key: str) -> None:
        """Show abbreviation key (case-insensitive), if it exists."""
        self.tabs.setCurrentIndex(ABBR_TAB)
        for e in self.entries:
            if e["key"].lower() == key.lower():
                self.filter_edit.clear()
                self.list.setCurrentItem(self.entry_item(e))
                return

    def _fail(self, e: dict, msg: str) -> str:
        self.filter_edit.clear()
        self.list.setCurrentItem(self.entry_item(e))
        return msg

    def current_settings(self) -> dict:
        """Everything but the abbreviations, as the dialog has it now."""
        return {
            "prefix": self.prefix_edit.text().strip(),
            "min_prefix_chars": self.min_prefix_spin.value(),
            "cmd_timeout": round(self.timeout_spin.value(), 1),
            "notify": self.notify_check.isChecked(),
            "rank_by_use": self.rank_check.isChecked(),
            "fuzzy": self.fuzzy_check.isChecked(),
            "restore_clipboard": self.restore_check.isChecked(),
            "quick_phrase": self.quick_phrase_check.isChecked(),
            "language": self.language_combo.currentData(),
            "window": self._window_settings(),
            "clipboard": self._clipboard_settings(),
            "ai": self.ai_settings(),
            "disabled_groups": [g.strip() for g in self.disabled_groups_edit.text().split(",")
                                if g.strip()],
            "emoji_languages": [x.strip() for x in self.emoji_languages_edit.text().split(",")
                                if x.strip()],
            "paste_keys": self.paste_keys,
        }

    def save(self) -> bool:
        error = self.validate()
        if error:
            QMessageBox.warning(self, tr("Cannot save"), error)
            return False
        settings = self.current_settings()
        text = dump_config(settings, self.entries)
        tomllib.loads(text)  # never write a file the runner can't read
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            shutil.copy2(self.path, self.path.with_suffix(".toml.bak"))
            back_up(self.path)  # y una copia con fecha, de las últimas BACKUPS_KEPT
        tmp = self.path.with_suffix(".toml.tmp")
        tmp.write_text(text)
        os.replace(tmp, self.path)
        self._save_shortcuts()  # not in the file either: Plasma keeps them
        Added().note(e["key"] for e in self.entries if e["key"].strip())
        self._sync_quick_phrase()
        try:  # not in the file: a .desktop in the autostart folder
            if self.autostart_check.isChecked() != autostart_enabled():
                set_autostart(self.autostart_check.isChecked())
        except OSError as e:
            QMessageBox.warning(self, tr("Start with the session"), str(e))
        self.set_dirty(False)
        # el diálogo toma también el tema elegido
        apply_theme(QApplication.instance(), settings["window"]["color_scheme"])
        if settings["prefix"] != self.saved_prefix:
            # KRunner asks the runner which queries it wants (the keyword) only when it
            # starts: restart it, it comes back by itself the next time it's opened
            self.saved_prefix = settings["prefix"]
            try:
                subprocess.Popen(host_cmd(["kquitapp6", "krunner"]), stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
            except OSError:
                pass
        return True

    def accept(self):
        if not self.dirty or self.save():
            super().accept()

    def reject(self):
        if self.dirty:
            answer = QMessageBox.question(
                self, tr("Unsaved changes"), tr("Save your changes before closing?"),
                QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            )
            if answer == QMessageBox.StandardButton.Cancel:
                return
            if answer == QMessageBox.StandardButton.Save and not self.save():
                return
        super().reject()

    def open_file(self):
        if self.dirty and QMessageBox.question(
            self, tr("Unsaved changes"), tr("Save changes first so the file is up to date?")
        ) == QMessageBox.StandardButton.Yes:
            if not self.save():
                return
        subprocess.Popen(host_cmd(["xdg-open", str(self.path)]), start_new_session=True)

    def set_dirty(self, dirty: bool):
        self.dirty = dirty
        self.buttons.button(QDialogButtonBox.StandardButton.Apply).setEnabled(dirty)
        self.setWindowTitle(("* " if dirty else "") + tr("py-abbr Settings"))

    # ---- general tab

    def _general_changed(self):
        if not self.loading:
            self.set_dirty(True)
        self._update_general()

    def _update_general(self):
        self._update_trigger_example()
        self._set_warning(self.prefix_edit, self.prefix_problem())

    def prefix_problem(self) -> str:
        if any(c.isspace() for c in self.prefix_edit.text().strip()):
            return tr("The trigger keyword cannot contain spaces.")
        return ""

    def _update_trigger_example(self):
        prefix = self.prefix_edit.text().strip()
        key = self.entries[0]["key"] if self.entries else "isod"
        sep = " " if prefix[-1:].isalnum() else ""
        self.trigger_example.setText(
            tr("In KRunner, type: <b><code>{}</code></b>").format(f"{prefix}{sep}{key}"))

    # ---- abbreviation list

    def sort_changed(self) -> None:
        save_dialog_state(sort=self.sort_combo.currentData())
        self.rebuild_list(self.current())

    def rebuild_list(self, select: dict | None):
        """Fill the list from self.entries and show select (else the first one shown).

        By group (the default), when some abbreviations have one, they are listed under
        headers, with the ones without a group last; within a group, and in the other
        orders that are not by group, as the menu beside the filter says.
        """
        groups = [e.get("group", "").strip() for e in self.entries]
        sort = self.sort_combo.currentData() if hasattr(self, "sort_combo") else "group"
        order = sorted(range(len(self.entries)), key=entry_order(self.entries, sort))
        grouped = sort == "group" and any(groups)
        if grouped:
            order.sort(key=lambda i: (not groups[i], groups[i].lower()))
        counts = Counter(groups)
        self.list.blockSignals(True)
        self.list.clear()
        header = None
        for i in order:
            if grouped and groups[i] != header:
                header = groups[i]
                item = QListWidgetItem(f"{header or tr('No group')}  ({counts[header]})")
                item.setFlags(Qt.ItemFlag.NoItemFlags)
                item.setData(GROUP_ROLE, header)
                self.list.addItem(item)
            item = QListWidgetItem()
            item.setData(ENTRY_ROLE, i)
            item.setData(GROUP_ROLE, groups[i])
            self.list.addItem(item)
        self.refresh_items()
        self.apply_filter(self.filter_edit.text())
        target = self.entry_item(select) if select is not None else None
        if target is None or target.isHidden():
            target = next((item for item, _ in self.entry_items() if not item.isHidden()), None)
        self.list.setCurrentItem(target)
        self.list.blockSignals(False)
        self.show_entry()

    def entry_items(self):
        """(item, entry) for each abbreviation in the list, in the order shown."""
        for row in range(self.list.count()):
            item = self.list.item(row)
            if (i := item.data(ENTRY_ROLE)) is not None:
                yield item, self.entries[i]

    def entry_item(self, e: dict) -> QListWidgetItem | None:
        return next((item for item, x in self.entry_items() if x is e), None)

    def key_counts(self) -> Counter:
        return Counter(e["key"].lower() for e in self.entries)

    def refresh_items(self):
        """Names, icons and descriptions in the list; a warning icon on the ones with problems."""
        counts = self.key_counts()
        for item, e in self.entry_items():
            problems = entry_problems(e, counts)
            item.setText(e["key"] or tr("(unnamed)"))
            item.setIcon(QIcon.fromTheme("dialog-warning" if problems else e["icon"] or "edit-paste"))
            item.setData(Qt.ItemDataRole.UserRole, e["description"])
            item.setToolTip("\n".join(problems.values()) or e["description"]
                            or one_line(e["text"], 80))

    def _set_warning(self, edit: QLineEdit, problem: str):
        """Show a warning icon at the end of edit, with problem as its tooltip ("" hides it)."""
        if edit not in self.warnings:
            self.warnings[edit] = edit.addAction(QIcon.fromTheme("dialog-warning"),
                                                 QLineEdit.ActionPosition.TrailingPosition)
        self.warnings[edit].setVisible(bool(problem))
        self.warnings[edit].setToolTip(problem)

    def show_problems(self):
        e = self.current()
        problems = entry_problems(e, self.key_counts()) if e else {}
        self._set_warning(self.key_edit, problems.get("key", ""))
        self._set_warning(self.when_edit, problems.get("when", ""))
        self.problem_label.setText("\n".join(problems.values()))
        self.problem_label.setVisible(bool(problems))

    def current(self) -> dict | None:
        item = self.list.currentItem()
        i = item.data(ENTRY_ROLE) if item is not None else None
        return self.entries[i] if i is not None else None

    def show_entry(self, *_):
        e = self.current()
        self.editor.setEnabled(e is not None)
        self.remove_btn.setEnabled(e is not None)
        self.loading = True
        self.key_edit.setText(e["key"] if e else "")
        self.desc_edit.setText(e["description"] if e else "")
        self.icon_edit.setText(e["icon"] if e else "")
        self.lazy_check.setChecked(bool(e and e["lazy"]))
        self.fallback_check.setChecked(bool(e and e.get("fallback")))
        self.keywords_edit.setText(e.get("keywords", "") if e else "")
        self.aliases_edit.setText(e.get("aliases", "") if e else "")
        self.group_edit.setText(e.get("group", "") if e else "")
        self.when_edit.setText(e.get("when", "") if e else "")
        self.apps_edit.setText(e.get("apps", "") if e else "")
        self.action_combo.setCurrentIndex(max(0, self.action_combo.findData(e.get("action", "") if e else "")))
        self.case_check.setChecked(bool(e and e.get("propagate_case")))
        self.format_combo.setCurrentIndex(max(0, self.format_combo.findData(e.get("format", "") if e else "")))
        self.text_edit.setPlainText(e["text"] if e else "")
        self.ai_edit.setText(e.get("ai", "") if e else "")
        self.loading = False
        self._update_icon_preview()
        self.show_problems()
        self.update_preview()

    def _entry_changed(self):
        if self.loading or (e := self.current()) is None:
            return
        e["key"] = self.key_edit.text().strip()
        e["description"] = self.desc_edit.text()
        e["icon"] = self.icon_edit.text().strip()
        e["lazy"] = self.lazy_check.isChecked()
        e["fallback"] = self.fallback_check.isChecked()
        e["keywords"] = self.keywords_edit.text().strip()
        e["aliases"] = self.aliases_edit.text().strip()
        e["group"] = self.group_edit.text().strip()
        e["when"] = self.when_edit.text().strip()
        e["apps"] = self.apps_edit.text().strip()
        e["action"] = self.action_combo.currentData()
        e["propagate_case"] = self.case_check.isChecked()
        e["format"] = self.format_combo.currentData()
        e["text"] = self.text_edit.toPlainText()
        e["ai"] = self.ai_edit.text().strip()
        self.refresh_items()  # all of them: a changed name can make or end a duplicate
        self.show_problems()
        self._update_icon_preview()
        self._update_trigger_example()
        self.set_dirty(True)
        self.preview_timer.start()

    def _update_icon_preview(self):
        self.icon_preview.setPixmap(
            QIcon.fromTheme(self.icon_edit.text().strip() or "edit-paste").pixmap(22, 22)
        )

    def _group_edited(self):
        """Move the abbreviation under its new group header, once the group is typed."""
        e, item = self.current(), self.list.currentItem()
        if e is not None and e.get("group", "") != item.data(GROUP_ROLE):
            self.rebuild_list(e)

    def _insert_row(self, e: dict):
        self.filter_edit.clear()
        self.entries.append(e)
        self.rebuild_list(e)
        self.set_dirty(True)
        self.key_edit.setFocus()
        self.key_edit.selectAll()

    def add_entry(self):
        existing = {e["key"].lower() for e in self.entries}
        n = 1
        while f"new{n}" in existing:
            n += 1
        self._insert_row({"key": f"new{n}", "text": "", "description": "", "icon": "", "lazy": False,
                          "keywords": "", "format": "", "aliases": "", "group": "", "action": "",
                          "when": "", "apps": "", "propagate_case": False, "ai": ""})

    def new_entry(self, name: str, text: str) -> None:
        """A new abbreviation called name with text; if name exists, show that one."""
        name = name.strip()
        self.tabs.setCurrentIndex(ABBR_TAB)
        if name and any(e["key"].lower() == name.lower() for e in self.entries):
            self.select_key(name)
            return
        self.add_entry()
        if name and KEY_RE.match(name):
            self.key_edit.setText(name)
        self.text_edit.setPlainText(text)
        self.text_edit.setFocus()

    def entry_menu(self, pos) -> None:
        """The menu of an abbreviation in the list (right click)."""
        item = self.list.itemAt(pos)
        if item is None:
            return
        self.list.setCurrentItem(item)
        menu = QMenu(self)
        actions = [(menu.addAction(QIcon.fromTheme("edit-copy"), tr("Duplicate")),
                    self.duplicate_entry),
                   (menu.addAction(QIcon.fromTheme("list-remove"), tr("Remove")),
                    self.remove_entry),
                   (menu.addAction(QIcon.fromTheme("mail-send"),
                                   tr("Suggest for the Examples…")), self.suggest_entry)]
        chosen = self.menu_exec(menu, self.list.viewport().mapToGlobal(pos))
        for action, do in actions:
            if chosen is action:
                do()

    def menu_exec(self, menu: QMenu, where):
        """Open menu and wait (a method of its own, so tests can answer)."""
        return menu.exec(where)

    def suggest_entry(self) -> None:
        """Offer the abbreviation for py-abbr's examples, as a new issue on GitHub."""
        from py_abbr_suggest import suggest

        if (e := self.current()) is None or not e["key"].strip():
            return
        toml = "\n".join(entry_toml(e)).strip()
        # una sola línea va bajo [abbr]; una tabla [abbr.nombre] ya lo dice
        suggest(e["key"], toml if has_extras(e) else f"[abbr]\n{toml}", self)

    def duplicate_entry(self):
        if e := self.current():
            self._insert_row({**e, "key": e["key"] + "2"})

    def remove_entry(self):
        if (e := self.current()) is None:
            return
        # then show the next one in the list, or the previous one at the end
        shown = [x for item, x in self.entry_items() if not item.isHidden()]
        pos = next(n for n, x in enumerate(shown) if x is e)
        neighbour = (shown[pos + 1:] or shown[pos - 1:pos] or [None])[0]
        i = next(n for n, x in enumerate(self.entries) if x is e)
        self.removed.append((i, e))
        del self.entries[i]
        self.rebuild_list(neighbour)
        self._update_undo()
        self.set_dirty(True)

    def undo_remove(self):
        """Put back the abbreviation removed last, where it was."""
        if not self.removed:
            return
        i, e = self.removed.pop()
        self.entries.insert(min(i, len(self.entries)), e)
        if self.filter_edit.text():
            self.filter_edit.clear()  # it might not match the filter
        self.rebuild_list(e)
        self._update_undo()
        self.set_dirty(True)
        self.list.setFocus()

    def _update_undo(self):
        self.undo_btn.setEnabled(bool(self.removed))
        self.undo_btn.setToolTip(
            tr("Bring back “{}” (Ctrl+Z in the list)").format(self.removed[-1][1]["key"])
            if self.removed else tr("Nothing removed to bring back"))

    def apply_filter(self, text: str):
        text = text.lower()
        shown_groups = set()
        for item, e in self.entry_items():
            hit = not text or any(text in e.get(f, "").lower() for f in ("key", "description", "keywords", "aliases", "group", "text"))
            item.setHidden(not hit)
            if hit:
                shown_groups.add(item.data(GROUP_ROLE))
        for row in range(self.list.count()):  # headers of groups with nothing shown
            item = self.list.item(row)
            if item.data(ENTRY_ROLE) is None:
                item.setHidden(item.data(GROUP_ROLE) not in shown_groups)

    # ---- editor helpers

    def insert_placeholder(self, snippet: str):
        self.text_edit.insertPlainText(snippet)
        self.text_edit.setFocus()

    def insert_filter(self, snippet: str):
        """Insert |filter; right after a placeholder, put it inside the closing brace."""
        cursor = self.text_edit.textCursor()
        before = self.text_edit.toPlainText()[:cursor.position()]
        if before.endswith("}") and not before.endswith("}}"):
            cursor.movePosition(cursor.MoveOperation.Left)
            self.text_edit.setTextCursor(cursor)
        self.insert_placeholder(snippet)

    def ask(self, e: dict) -> dict | None:
        """All prompts of e in one form, as for the runner; None if cancelled."""
        prompts = ask_prompts(e["text"])
        values = run_form(prompts, f"py-abbr · {e['key']}", self)
        return None if values is None else {(n, l): v for (n, l, _), v in zip(prompts, values)}

    def update_preview(self, force: bool = False):
        e = self.current()
        ABBR_TEXTS.clear()  # for {abbr:key}, as edited here
        ABBR_TEXTS.update({x["key"].lower(): x["text"] for x in self.entries})
        asks = bool(e and needs_input(e["text"]))
        claude = bool(e and (e.get("ai") or asks_ai(e["text"])))
        lazy = bool(e and e["lazy"]) or asks or claude
        self.run_now_btn.setVisible(lazy)
        if e is None:
            self.preview.setPlainText("")
            return
        if lazy and not force:
            self.preview.setStyleSheet("")
            self.preview.setPlainText(
                tr("Asks for input when Enter is pressed. Click Run Now to test it." if asks else
                   "Asks Claude when Enter is pressed. Click Run Now to send it and see the "
                   "answer." if claude else
                   "Computed when Enter is pressed. Click Run Now to test it."))
            return
        answers = self.ask(e) if asks else None
        if asks and answers is None:
            return  # cancelled
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            timeout = LAZY_TIMEOUT if lazy else self.timeout_spin.value()
            result = expand(e["text"] or "{input}", self.arg_edit.text().strip(), timeout,
                            answers=answers)
            if e.get("ai"):  # sends it now: Run Now was pressed
                result = ask(e["ai"], result, self.ai_settings())
            if e.get("format") == "markdown":
                result += "\n\n" + tr("— copied as HTML —") + "\n" + markdown_to_html(result)
            self.preview.setStyleSheet("")
        except Exception as ex:
            result = tr("Error: {}").format(ex)
            self.preview.setStyleSheet("color: palette(link-visited);")
        finally:
            QApplication.restoreOverrideCursor()
        self.preview.setPlainText(result)


def main():
    locale.setlocale(locale.LC_ALL, "")  # locale-aware sorting in previews
    migrate_old_folders()  # la configuración de krunner-abbr, con su nombre nuevo
    app = QApplication(sys.argv)
    app.setApplicationName("py-abbr-settings")
    apply_config_look(app)  # the theme and the language of the configuration
    dlg = SettingsDialog()
    if sys.argv[1:2] == ["--new"]:  # "--new NAME": a new abbreviation (Ctrl+N in the window)
        dlg.new_entry(sys.argv[2] if len(sys.argv) > 2 else "",
                      os.environ.get("PY_ABBR_NEW_TEXT", ""))
    elif len(sys.argv) > 1:  # "py_abbr_settings.py KEY" opens on that abbreviation
        dlg.select_key(sys.argv[1])
    dlg.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

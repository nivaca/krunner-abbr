# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""La ventana de la aplicación sin KRunner: búsqueda, resultados, vista previa y bandeja.

py_abbr_app la importa solo cuando hay que arrancar la aplicación; si ya corre, la
orden se resuelve antes, por D-Bus, sin cargar Qt ni el motor.
"""

import html
import os
import signal
import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
import sys

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop, threads_init
from gi.repository import GLib

from py_abbr_app import (APP_ID, APP_PATH, APP_SERVICE, autostart_broken, call_running,
                         set_autostart)
from py_abbr_clipboard import Watcher, describe
from py_abbr_config import (CONFIG_FILE, DEFAULT_PREFIX, HISTORY_KEYS, WINDOW_DEFAULTS,
                            SETTINGS_TAB_FILE, WINDOW_KEYS, Config, Searches, Usage,
                            ensure_config)
from py_abbr_desktop import notify, set_clipboard, set_clipboard_image
from py_abbr_engine import Engine, Result, kwin_script, kwin_unload
from py_abbr_filters import deaccent, markdown_to_html, one_line
from py_abbr_i18n import install_qt_translations, language, tr
from py_abbr_match import (BUILTIN_ID, CASE_ID, CASE_WORD, CHAR_ID, CHAR_WORD, CLIP_ID,
                           EMOJI_WORD,
                           CLIP_WORD, FILTER_ID,
                           PASTE_ID, open_settings, run_builtin)
from py_abbr_qt.QtCore import (QEasingCurve, QEvent, QFileSystemWatcher, QItemSelectionModel,
                                    QKeyCombination, QMimeData, QVariantAnimation,
                                    QPointF, QRect, QRectF, QSize, Qt, QTimer, QUrl)
from py_abbr_qt.QtGui import (QColor, QDrag, QFont, QFontDatabase, QFontMetrics,
                                   QGuiApplication, QIcon, QImage, QKeySequence, QPainter,
                                   QPalette, QPen, QPixmap)
from py_abbr_qt.QtWidgets import (QApplication, QFrame, QGraphicsOpacityEffect, QLabel,
                                       QLineEdit, QListWidget,
                                       QListWidgetItem, QMenu, QStyle, QStyledItemDelegate,
                                       QStyleOptionViewItem, QSystemTrayIcon, QTextEdit,
                                       QVBoxLayout, QWidget)
from py_abbr_template import split_cursor, uses_arg
from py_abbr_themes import apply_theme
from py_abbr_welcome import first_start, show_welcome

KEYWORD = DEFAULT_PREFIX  # internal: the window adds it before what is typed
# lo que hace cada tecla configurable, para la línea de teclas bajo la lista
KEY_WORDS = {"key_copy": "copies", "key_paste": "pastes", "key_plain": "pastes plain",
             "key_keep": "copies and stays",
             "key_template": "template", "key_edit": "edit", "key_new": "new",
             "key_settings": "settings", "key_pin": "pin", "key_delete": "delete"}
# the actions of the menu of a result (right click), with the key that does the same
MENU_ACTIONS = (("key_copy", "Copy", "edit-copy"),
                ("key_keep", "Copy and keep the window open", "edit-copy"),
                ("key_paste", "Copy, close and paste", "edit-paste"),
                ("key_plain", "Paste as plain text", "edit-paste"),
                ("key_template", "Copy the template", "text-x-generic"),
                ("key_edit", "Edit the abbreviation", "document-edit"),
                ("key_pin", "Pin or unpin", "pin"),
                ("key_delete", "Delete from the history", "edit-delete"))
NUMBERED = 9  # Alt+1 … Alt+9 copy the first nine results
FLASH_MS = 1500  # how long the line of keys says what was copied
MODIFIER_KEYS = {Qt.Key.Key_Shift, Qt.Key.Key_Control, Qt.Key.Key_Alt, Qt.Key.Key_Meta,
                 Qt.Key.Key_AltGr, Qt.Key.Key_unknown}
PLACE_SCRIPT = "py-abbr-place"  # the KWin script that places the window on Wayland
PLACE_WATCH = "py-abbr-place-watch"  # the one that stays, placing it when it appears
PAGE = 8  # rows that Page Up and Page Down move
TYPING_DELAY = 30  # ms: se busca un poco después de la última tecla, no en cada una
SHADOW = 14  # px around the window for its shadow (transparent, painted by the window)
FADE_MS = 150  # the fade in and out, at Plasma's usual speed
FADE_RISE = 8  # px that the window rises into place while it fades in


def animation_factor() -> float:
    """Plasma's speed of animations (kdeglobals, [KDE] AnimationDurationFactor): 1 is
    the usual one, 0 means none. 1 outside Plasma, or when it can't be read."""
    path = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "kdeglobals"
    try:
        text = path.read_text(errors="replace")
    except OSError:
        return 1.0
    section = ""
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            section = line
        elif section == "[KDE]" and line.startswith("AnimationDurationFactor="):
            try:
                return max(0.0, float(line.split("=", 1)[1]))
            except ValueError:
                return 1.0
    return 1.0
DEFAULT_GROUP = "py-abbr"
# ids that are only hints ("copy some text first"): Enter does nothing with them
EMPTY_ID = "\x1eempty"  # the line that says nothing matches
HINT_IDS = {CASE_ID, CLIP_ID, FILTER_ID, CHAR_ID, EMPTY_ID}
ROW_ROLE = Qt.ItemDataRole.UserRole  # el número del resultado en Launcher.results
TRAY_RECENT = 10  # entries of the history in the tray menu
GROUP_MARK = "#"  # "#lat foo": search only the groups whose name starts with "lat"


class AppConfig(Config):
    """The user's configuration with a fixed keyword.

    The window has nothing to strip, so it always types KEYWORD itself: this way the
    matching rules (and "settings", "help", the full list) stay the same as in KRunner,
    whatever keyword KRunner uses.
    """

    def reload_if_changed(self) -> None:
        super().reload_if_changed()
        self.prefix = KEYWORD


def query_for(typed: str) -> str:
    """What the engine gets for the text typed in the window."""
    typed = typed.strip()
    return f"{KEYWORD} {typed}" if typed else KEYWORD


def plain_title(result: Result) -> str:
    """The title as plain text: for KRunner, long ones are a bit of HTML with <br>."""
    glyph = result.props.get("glyph")
    if glyph and result.title.startswith(glyph):  # el emoji ya es el icono: solo el nombre
        return result.title[len(glyph):].strip()
    if not result.props.get("multiline"):
        return result.title
    # las líneas van seguidas, separadas por ⏎
    return html.unescape(result.title.replace("<br>", " ⏎ "))


GLYPH_PX = 64  # the side of the picture of an emoji, scaled down to the row


def draw_glyph(text: str, family: str = "") -> QPixmap | None:
    """text drawn as large as fits in a square; None if nothing was drawn (a Qt that
    cannot draw the colour emoji font, like the one of PyQt6 from pip)."""
    image = QImage(GLYPH_PX, GLYPH_PX, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    font = QFont(family) if family else QFont()
    font.setPixelSize(int(GLYPH_PX * 0.8))
    # más pequeño si no cabe a lo ancho (las dos letras de una bandera)
    width = QFontMetrics(font).horizontalAdvance(text)
    if width > GLYPH_PX:
        font.setPixelSize(max(8, int(font.pixelSize() * GLYPH_PX / width)))
    painter.setFont(font)
    painter.setPen(QGuiApplication.palette().color(QPalette.ColorRole.Text))
    painter.drawText(image.rect(), Qt.AlignmentFlag.AlignCenter, text)
    painter.end()
    # ¿algo dibujado? basta con mirar una cuadrícula de puntos
    step = 4
    for y in range(0, GLYPH_PX, step):
        for x in range(0, GLYPH_PX, step):
            if image.pixelColor(x, y).alpha():
                return QPixmap.fromImage(image)
    return None


def glyph_icon(text: str) -> QIcon:
    """An icon with an emoji drawn in it: in colour, or else in its text form (black
    and white, from a font such as Noto Emoji); an empty icon if neither can be drawn."""
    plain = "".join(ch for ch in text if ch != "\ufe0f")
    base = plain[:1]  # de una secuencia (👍🏽, 🏄‍♂️), el primero
    # una bandera son dos letras regionales: sin color, sus letras (🇨🇴 → CO)
    letters = "".join(chr(ord(ch) - 0x1F1E6 + ord("A")) for ch in plain
                      if 0x1F1E6 <= ord(ch) <= 0x1F1FF)
    candidates = [(text, ""), (plain + "\ufe0e", ""), (base + "\ufe0e", "")]
    if len(letters) == 2:  # antes que la forma de texto, que da una sola letra
        candidates.insert(1, (letters, ""))
    for candidate, family in candidates:
        pixmap = draw_glyph(candidate, family)
        if pixmap is not None:
            return QIcon(pixmap)
    return QIcon()


def details(result: Result, headed: bool = False) -> str:
    """The second line: the subtext, and the group when it is not the usual one (and
    no header above shows it already). For an abbreviation, only its name, why it
    matched and its description: what Enter does is said in the line of keys."""
    props = result.props
    group = props.get("category", "")
    if "name" in props:
        parts = [props.get("note", ""), props["name"], props.get("reason", ""),
                 props.get("about", "")]
    else:
        parts = [props.get("subtext", "")]
    return " · ".join(filter(None, [*parts, "" if headed or group == DEFAULT_GROUP else group]))


def full_details(result: Result) -> str:
    """Everything said of a result, for the tip of its row."""
    return "\n".join(filter(None, [plain_title(result), result.props.get("subtext", "")]))


# lo que hace Enter según la abreviatura (las que se calculan al pulsarlo, o abren)
ENTER_WORDS = {"prompt": "asks, then copies", "open": "opens", "ai": "asks Claude",
               "run": "runs and copies"}


def group_of(result: Result) -> str:
    return result.props.get("category", "")


def group_label(group: str) -> str:
    """The header of a group; the abbreviations without one are under "General"."""
    return tr("General") if group == DEFAULT_GROUP else group


def group_query(typed: str) -> tuple[str, str] | None:
    """("lat", "foo") for "#lat foo"; None when the text doesn't start with #."""
    typed = typed.strip()
    if not typed.startswith(GROUP_MARK):
        return None
    head, _, rest = typed[len(GROUP_MARK):].partition(" ")
    return deaccent(head).lower(), rest.strip()


def in_group(result: Result, wanted: str) -> bool:
    """Whether the group of result starts with wanted (no case, accents or spaces)."""
    names = {group_of(result), group_label(group_of(result))}
    return any(deaccent(n).lower().replace(" ", "").startswith(wanted) for n in names)


def by_group(results: list[Result]) -> list[Result]:
    """The results together by group, each group where its best result was."""
    order: dict[str, int] = {}
    for result in results:
        order.setdefault(group_of(result), len(order))
    return sorted(results, key=lambda r: order[group_of(r)])  # estable: dentro, igual


def headers_for(results: list[Result], always: bool = False) -> dict[int, str]:
    """{row: header} for the first row of each group; nothing when all are in one group
    (unless always)."""
    if not always and len({group_of(r) for r in results}) < 2:
        return {}
    headers, last = {}, None
    for row, result in enumerate(results):
        if group_of(result) != last:
            headers[row] = group_label(last := group_of(result))
    return headers


def row_height(font_height: int, density: str = "normal") -> int:
    """The height of a row: one line (compact) or two, with more room (roomy)."""
    if density == "compact":
        return font_height + 10
    return font_height * 2 + (24 if density == "roomy" else 14)


def key_text(text: str) -> str:
    """One key combination in Qt's portable text ("Ctrl+Return"); "" if Qt can't read it."""
    sequence = QKeySequence(text)
    if sequence.isEmpty() or sequence.count() != 1:
        return ""
    return sequence.toString(QKeySequence.SequenceFormat.PortableText)


def event_text(event) -> str:
    """The key combination of a key press, as key_text writes it ("" for a modifier)."""
    key = Qt.Key(event.key())
    if key in MODIFIER_KEYS:
        return ""
    if key == Qt.Key.Key_Enter:  # la Intro del teclado numérico es la misma
        key = Qt.Key.Key_Return
    modifiers = Qt.KeyboardModifier.NoModifier
    for flag in (Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.ControlModifier,
                 Qt.KeyboardModifier.AltModifier, Qt.KeyboardModifier.MetaModifier):
        if event.modifiers() & flag:
            modifiers |= flag
    return QKeySequence(QKeyCombination(modifiers, key)).toString(
        QKeySequence.SequenceFormat.PortableText)


def key_label(text: str) -> str:
    """How a key is written for people: Enter, not Return (Intro, in Spanish)."""
    # (PortableText: the native text is Qt's translation, "Retorno" in Spanish)
    label = QKeySequence(text).toString(QKeySequence.SequenceFormat.PortableText) \
        .replace("Return", "Enter")
    return label.replace("Enter", "Intro") if language() == "es" else label


def place_js(app_id: str, center: bool, full_height: int, watch: bool = False,
             opacity: int = 100) -> str:
    """A KWin script that centres the window horizontally on its screen, and vertically
    in the middle (center) or in the upper fifth; full_height is its height with results.

    With watch, the script stays loaded and places the window as soon as KWin takes it
    (windowAdded), before it is drawn: so it doesn't appear somewhere else first and
    jump. (On Wayland each show is a new window for KWin.) opacity is in percent: Qt
    can't set it on Wayland, KWin can."""
    return f"""const app = "{app_id.lower()}";
function ours(w) {{
    return [w.resourceClass, w.desktopFileName]
        .map(s => (s || "").toLowerCase()).includes(app);
}}
function place(w) {{
    const area = workspace.clientArea(KWin.PlacementArea, w);
    const g = w.frameGeometry;
    const full = Math.max(g.height, {full_height});
    const y = {"true" if center else "false"} ? area.y + (area.height - full) / 2
                                              : area.y + area.height / 5;
    w.frameGeometry = {{x: Math.round(area.x + (area.width - g.width) / 2),
                        y: Math.round(Math.max(area.y, y)), width: g.width, height: g.height}};
    w.opacity = {opacity / 100};
}}
for (const w of workspace.windowList()) {{
    if (ours(w)) place(w);
}}
""" + ("""workspace.windowAdded.connect(w => { if (ours(w)) place(w); });
""" if watch else "")


def glyph(size: int, color: QColor) -> QPixmap:
    """The icon of the app: a key with "ab" and three dots, what it expands to.

    It is drawn in color (the text color of the theme), like the monochrome icons of
    the tray, and not taken from the theme: edit-paste looked like a clipboard manager.
    """
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    s = size / 22  # drawn on a grid of 22, the size of the tray icons
    painter.setPen(QPen(color, 1.6 * s))
    painter.drawRoundedRect(QRectF(1.5 * s, 2.5 * s, 19 * s, 17 * s), 3 * s, 3 * s)
    font = QFont()
    font.setBold(True)
    font.setPixelSize(max(6, round(9 * s)))
    painter.setFont(font)
    painter.drawText(QRectF(1.5 * s, 2.6 * s, 19 * s, 10.4 * s), Qt.AlignmentFlag.AlignCenter,
                     "ab")
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    for i in range(3):  # los tres puntos: lo que la abreviatura significa
        painter.drawEllipse(QPointF((7.5 + 3.5 * i) * s, 15.6 * s), s, s)
    painter.end()
    return pixmap


def app_icon() -> QIcon:
    """The glyph at the usual sizes, in the current text color of the theme."""
    color = QGuiApplication.palette().color(QPalette.ColorRole.WindowText)
    icon = QIcon()
    for size in (16, 22, 24, 32, 48, 64):
        icon.addPixmap(glyph(size, color))
    return icon


class Delegate(QStyledItemDelegate):
    """Each result: icon, title on the first line, smaller grey details below."""

    def __init__(self, launcher: "Launcher"):
        super().__init__(launcher.list)
        self.launcher = launcher
        self.icons: dict[str, QIcon] = {}  # QIcon.fromTheme busca en disco: una vez por nombre

    def icon(self, name: str, image: str = "", glyph: str = "") -> QIcon:
        """The icon of a result: a theme icon, the picture itself (the history), or a
        character drawn (an emoji)."""
        key = glyph or image or name
        if key not in self.icons:
            icon = glyph_icon(glyph) if glyph else QIcon()
            self.icons[key] = icon if not icon.isNull() else \
                QIcon(QPixmap(image)) if image else \
                QIcon.fromTheme(name, QIcon.fromTheme("edit-paste"))
        return self.icons[key]

    def header_height(self, option) -> int:
        return QFontMetrics(self.header_font(option.font)).height() + 8

    @staticmethod
    def header_font(font: QFont) -> QFont:
        small = QFont(font)
        small.setPointSizeF(max(6.0, font.pointSizeF() * 0.85))
        small.setBold(True)
        return small

    def sizeHint(self, option, index):
        height = row_height(option.fontMetrics.height(), self.launcher.window_cfg["density"])
        # la primera fila de cada grupo lleva encima su encabezado
        if index.row() in self.launcher.headers:
            height += self.header_height(option)
        # el ancho de la caja, no el de la ventana (que lleva también la sombra)
        return QSize(self.launcher.box.width() - 40, height)

    def paint_header(self, painter, option, text: str) -> int:
        """The name of a group above its first row; returns the height it takes."""
        height = self.header_height(option)
        painter.save()
        painter.setFont(self.header_font(option.font))
        painter.setPen(option.palette.color(QPalette.ColorRole.PlaceholderText))
        band = QRect(option.rect.left() + 8, option.rect.top() + 2,
                     option.rect.width() - 16, height - 4)
        painter.drawText(band, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom, text)
        painter.restore()
        return height

    @staticmethod
    def draw_marked(painter, rect, text: str, needle: str, font: QFont) -> None:
        """text, elided to rect, with the first occurrence of needle in bold."""
        metrics = QFontMetrics(font)
        text = metrics.elidedText(text, Qt.TextElideMode.ElideRight, rect.width())
        left = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        # se busca sin mayúsculas ni tildes, y se marca el mismo trozo del texto
        start = deaccent(text).lower().find(needle) if needle else -1
        if start < 0:
            painter.setFont(font)
            painter.drawText(rect, left, text)
            return
        bold = QFont(font)
        bold.setBold(True)
        x = rect.left()
        for part, part_font in ((text[:start], font), (text[start:start + len(needle)], bold),
                                (text[start + len(needle):], font)):
            painter.setFont(part_font)
            painter.drawText(QRect(x, rect.top(), rect.right() - x, rect.height()), left, part)
            x += QFontMetrics(part_font).horizontalAdvance(part)

    def paint(self, painter, option, index):
        result = self.launcher.result_at(index.row())
        if result is None:
            return super().paint(painter, option, index)
        header = self.launcher.headers.get(index.row())
        if header is not None:  # el encabezado arriba; la fila, debajo
            option = QStyleOptionViewItem(option)
            option.rect = option.rect.adjusted(0, self.paint_header(painter, option, header), 0, 0)
        widget = option.widget
        style = widget.style() if widget else QApplication.style()
        # el fondo (selección, hover) lo pinta el estilo
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.rect = option.rect  # sin la franja del encabezado
        opt.text, opt.icon = "", QIcon()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)

        look = self.launcher.window_cfg
        compact = look["density"] == "compact"
        pad = 8 if look["density"] == "roomy" else 4
        rect = option.rect.adjusted(8, pad, -8, -pad)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        palette = option.palette
        # el número de Alt+1 … Alt+9, a la izquierda (si se quiere)
        number_width = option.fontMetrics.horizontalAdvance("9") + 8 if look["numbers"] else 0
        if look["numbers"] and index.row() < NUMBERED and result.id != EMPTY_ID:
            painter.save()
            painter.setPen(palette.color(QPalette.ColorRole.HighlightedText if selected
                                         else QPalette.ColorRole.PlaceholderText))
            painter.drawText(QRect(rect.left(), rect.top(), number_width, rect.height()),
                             Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                             str(index.row() + 1))
            painter.restore()
        rect = rect.adjusted(number_width, 0, 0, 0)
        text_rect = rect
        if look["icons"]:
            size = rect.height() - 4
            self.icon(result.icon, result.props.get("image", ""),
                      result.props.get("glyph", "")).paint(
                painter, QRect(rect.left(), rect.top() + 2, size, size))
            text_rect = rect.adjusted(size + 10, 0, 0, 0)
        needle = self.launcher.needle()
        title = plain_title(result)
        if result.props.get("kind") in ("prompt", "ai"):  # asks something first: "…"
            title += "…"
        if compact:  # una línea: el título, y los detalles en gris a su derecha
            room = QFontMetrics(option.font).horizontalAdvance(title + "    ")
            room = min(room, text_rect.width() * 3 // 5)
            top = text_rect.adjusted(0, 0, room - text_rect.width(), 0)
            bottom = text_rect.adjusted(room, 0, 0, 0)
        else:
            top = text_rect.adjusted(0, 0, 0, -text_rect.height() // 2)
            bottom = text_rect.adjusted(0, text_rect.height() // 2, 0, 0)

        painter.save()
        painter.setPen(palette.color(QPalette.ColorRole.HighlightedText if selected
                                     else QPalette.ColorRole.PlaceholderText
                                     if result.id == EMPTY_ID or result.props.get("pending")
                                     else QPalette.ColorRole.Text))
        self.draw_marked(painter, top, title, needle, QFont(option.font))
        small = QFont(option.font)
        small.setPointSizeF(max(6.0, option.font.pointSizeF() * 0.85))
        if not selected:  # gris, salvo sobre la selección
            painter.setPen(palette.color(QPalette.ColorRole.PlaceholderText))
        self.draw_marked(painter, bottom, details(result, bool(self.launcher.headers)),
                         needle, small)
        painter.restore()


def mime_of(payload: dict) -> QMimeData:
    """What a drag carries: plain text, and HTML, a link or a picture when there are."""
    mime = QMimeData()
    if payload.get("image"):  # un fichero de imagen: como fichero y como imagen
        mime.setUrls([QUrl.fromLocalFile(payload["image"])])
        mime.setImageData(QImage(payload["image"]))
        return mime
    mime.setText(payload["text"])
    if payload.get("html"):
        mime.setHtml(payload["html"])
    if payload.get("url"):
        url = QUrl.fromUserInput(payload["url"])
        if url.isValid():
            mime.setUrls([url])
    return mime


class ResultList(QListWidget):
    """The list of results; a result can be dragged out to another program."""

    def __init__(self, launcher: "Launcher"):
        super().__init__()
        self.launcher = launcher
        self.setDragEnabled(True)
        self.setDragDropMode(QListWidget.DragDropMode.DragOnly)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)
        # Ctrl+clic y Mayús+clic eligen varias (en el historial se pegan juntas)
        self.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)

    def startDrag(self, actions) -> None:
        # Qt arrastraría el elemento vacío de la lista: se arrastra el resultado
        self.launcher.drag(self.currentRow())


class Launcher(QWidget):
    """The search window: a line, the results, a preview of the selected one."""

    def __init__(self, engine: Engine):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.engine = engine
        self.results: list[Result] = []
        self.headers: dict[int, str] = {}  # row: name of the group that starts there
        self.was_active = False  # para esconderla al perder el foco, no antes
        self.setWindowTitle("py-abbr")
        self.setWindowIcon(app_icon())
        # el fondo lo pinta el marco (box): así las esquinas redondas son de verdad
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.tray: QSystemTrayIcon | None = None
        self.applied: dict | None = None  # the [window] settings in use
        # --no-tray: sin icono, y el programa termina al cerrarse la ventana (cuando acaba
        # lo que estaba pegando o preguntando)
        self.no_tray = False
        self.clip_watcher: Watcher | None = None
        self.idle_timer = QTimer(self, interval=300)
        self.idle_timer.timeout.connect(self.quit_if_done)
        self._build()
        self.apply_settings()

        self.collapse(True)
        self.timer = QTimer(self, singleShot=True, interval=TYPING_DELAY)
        self.pending = False  # keys typed while the timer ran, not searched yet
        self.searches = Searches()  # what was typed before, for Ctrl+Up and Ctrl+Down
        self.browse: tuple[str, list[str], int] | None = None  # (typed, found, position)
        self.from_history = False  # the line is being set from the searches
        # las órdenes ({cmd:…}) corren aparte: la ventana no espera mientras se escribe
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="py-abbr-cmd")
        self.running: dict[tuple[str, str], Future] = {}
        self.cmd_timer = QTimer(self, interval=40)  # mira si terminaron
        self.cmd_timer.timeout.connect(self.commands_done)
        engine.defer = self.run_aside
        self.timer.timeout.connect(self.typing_paused)
        self.line.textChanged.connect(self.typed)
        self.list.currentRowChanged.connect(self.show_preview)
        # el ratón: un clic elige, doble clic copia, el botón del medio pega, el derecho
        # abre el menú del resultado
        self.list.itemDoubleClicked.connect(lambda item: self.activate(item.data(ROW_ROLE)))
        self.list.viewport().installEventFilter(self)
        # Alt+clic y arrastrar mueve la ventana, desde cualquier parte de ella
        self.drag_from = None  # where a move by hand started (when the system can't move it)
        for widget in (self.line, self.preview.viewport(), self.hint, self.box):
            widget.installEventFilter(self)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.result_menu)
        self.line.installEventFilter(self)  # every key of the window goes through it
        self.flash_timer = QTimer(self, singleShot=True, interval=FLASH_MS)
        self.flash_timer.timeout.connect(self.show_keys)

    def _build(self) -> None:
        self.box = box = QFrame(self)
        box.setObjectName("box")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)  # room for the shadow: apply_settings
        outer.addWidget(box)
        layout = QVBoxLayout(box)
        # un poco más de aire adentro
        layout.setContentsMargins(12, 12, 12, 10)
        layout.setSpacing(8)
        # el fundido: se crea al empezar y se quita al terminar (no cuesta mientras se escribe)
        self.fade = QVariantAnimation(self, startValue=0.0, endValue=1.0)
        self.fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.fade.valueChanged.connect(self.set_reveal)
        self.fade.finished.connect(self.fade_finished)
        self.reveal = 1.0  # 0: hidden, 1: fully shown (the shadow and the box follow it)

        self.line = QLineEdit(clearButtonEnabled=True)  # its hint: apply_settings
        # una lupa delante, como en KRunner (si el tema de iconos la tiene)
        lens = QIcon.fromTheme("search", QIcon.fromTheme("edit-find"))
        if not lens.isNull():
            self.line.addAction(lens, QLineEdit.ActionPosition.LeadingPosition)
        layout.addWidget(self.line)

        self.list = ResultList(self)
        self.list.setItemDelegate(Delegate(self))
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # the focus stays in the line
        self.list.setUniformItemSizes(False)  # las filas con encabezado son más altas
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.list)

        self.preview = QTextEdit(readOnly=True)  # rich text for Markdown and HTML
        self.preview.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.preview)

        self.hint = QLabel()  # one line; all the keys (F1) take two
        self.hint.setEnabled(False)  # grey, like a note
        layout.addWidget(self.hint)

    # ------------------------------------------------------------ showing

    def popup(self, token: str = "", text: str = "") -> None:
        """Show the window with text in the line (empty: the usual), and take the focus."""
        if token:  # Wayland: Qt hands it to the compositor when the window appears
            os.environ["XDG_ACTIVATION_TOKEN"] = token
        self.all_keys = False  # each time, the short line of keys
        self.browse = None
        self.line.blockSignals(True)
        self.line.setText(text)
        self.line.blockSignals(False)
        self.timer.stop()
        self.refresh()
        self.was_active = False
        watching = False
        # se abre (o vuelve mientras se iba): con su fundido
        appearing = not self.isVisible() or self.closing()
        if not self.isVisible():
            self.adjustSize()
            self.place()
            # en Wayland la ventana no se ubica sola: lo hace KWin, con un guion que la
            # espera, para que aparezca ya en su sitio
            watching = not self.placed_by_qt() and self.watch_placement()
        self.show()
        if appearing:
            self.fade_in()
        self.raise_()
        self.activateWindow()
        self.line.setFocus()
        if not self.placed_by_qt() and not watching:
            # sin el guion que espera, se la mueve una vez abierta (se ve el salto)
            QTimer.singleShot(60, self.place_with_kwin)

    @property
    def window_cfg(self) -> dict:
        """The [window] settings in use (the delegate reads the look from here)."""
        return self.engine.cfg.window

    def full_height(self) -> int:
        """The height of the window with results: the place is computed for it, so it
        doesn't move when it grows from the search line."""
        layout = self.box.layout()
        parts = [self.line.sizeHint().height(), self.list_max]
        if self.engine.cfg.window["key_hints"]:
            parts.append(self.hint.sizeHint().height())
        if self.engine.cfg.window["preview"]:
            parts.append(self.preview_max)
        margins = layout.contentsMargins()
        return (sum(parts) + layout.spacing() * (len(parts) - 1)
                + margins.top() + margins.bottom() + 2 * getattr(self, "shadow_px", 0))

    def place(self) -> None:
        """Centred horizontally; vertically in the middle, or in the upper fifth (X11)."""
        screen = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        full = self.full_height()
        if self.engine.cfg.window["center"]:
            y = screen.top() + (screen.height() - full) // 2
        else:
            y = screen.top() + screen.height() // 5
        self.move(screen.left() + (screen.width() - self.width()) // 2, max(screen.top(), y))

    @staticmethod
    def placed_by_qt() -> bool:
        return QGuiApplication.platformName() != "wayland"

    def watch_placement(self) -> bool:
        """Load the KWin script that places the window when it appears, if it isn't
        loaded with the same place already; whether it is there."""
        window = self.engine.cfg.window
        key = (window["center"], self.full_height(), window["opacity"])
        if key != getattr(self, "watched", None):
            js = place_js(APP_ID, key[0], key[1], watch=True, opacity=key[2])
            self.watched = key if kwin_script(PLACE_WATCH, js) else None
        return self.watched is not None

    def place_with_kwin(self) -> bool:
        window = self.engine.cfg.window
        return kwin_script(PLACE_SCRIPT, place_js(APP_ID, window["center"], self.full_height(),
                                                  opacity=window["opacity"]))

    def hideEvent(self, event):
        if self.no_tray:
            self.idle_timer.start()
        super().hideEvent(event)

    def quit_if_done(self) -> None:
        """With --no-tray: end the program once the window is closed and nothing is left."""
        if self.isVisible():
            self.idle_timer.stop()
        elif self.engine.idle():
            self.idle_timer.stop()
            self.quit_app()

    def quit_app(self) -> None:  # (a method of its own, so tests can see it)
        QApplication.quit()

    def toggle(self, token: str = "") -> None:
        if self.isVisible() and not self.closing():
            self.close_softly()
        else:
            self.popup(token)

    # ------------------------------------------------------------ the fade

    def fade_ms(self) -> int:
        """How long the fade lasts; 0: none (turned off here, or in Plasma)."""
        if not self.engine.cfg.window["animate"]:
            return 0
        return int(FADE_MS * animation_factor())

    def closing(self) -> bool:
        return self.fade.state() == QVariantAnimation.State.Running and \
            self.fade.direction() == QVariantAnimation.Direction.Backward

    def fade_in(self) -> None:
        ms = self.fade_ms()
        self.fade.stop()
        if not ms:
            self.set_reveal(1.0)
            self.fade_finished()
            return
        self.box.setGraphicsEffect(QGraphicsOpacityEffect(self.box))
        self.fade.setDuration(ms)
        self.fade.setDirection(QVariantAnimation.Direction.Forward)
        self.set_reveal(0.0)
        self.fade.start()

    def close_softly(self) -> None:
        """Esc, the shortcut, a click elsewhere: fade out, then hide. (To paste, the
        window hides at once: the other window has to get the focus back first.)"""
        ms = self.fade_ms()
        if not ms or not self.isVisible():
            self.hide()
            return
        self.fade.stop()
        if not isinstance(self.box.graphicsEffect(), QGraphicsOpacityEffect):
            self.box.setGraphicsEffect(QGraphicsOpacityEffect(self.box))
        self.fade.setDuration(ms * 2 // 3)  # closing is a little quicker
        self.fade.setDirection(QVariantAnimation.Direction.Backward)
        self.fade.start()

    def set_reveal(self, value) -> None:
        """One frame of the fade: the box and its shadow, and the box a little lower."""
        self.reveal = float(value)
        effect = self.box.graphicsEffect()
        if isinstance(effect, QGraphicsOpacityEffect):
            effect.setOpacity(self.reveal)
        m, drop = getattr(self, "shadow_px", 0), round((1 - self.reveal) * FADE_RISE)
        # arriba crece lo que abajo se quita: el tamaño de la ventana no cambia
        self.layout().setContentsMargins(m, m + drop, m, max(0, m - drop))
        self.update()

    def fade_finished(self) -> None:
        if self.fade.direction() == QVariantAnimation.Direction.Backward and self.reveal < 0.5:
            self.hide()
        self.set_reveal(1.0)
        self.box.setGraphicsEffect(None)  # nada que pintar dos veces mientras se escribe

    def hide(self) -> None:
        self.fade.stop()  # hidden at once: no fade left half done
        if self.box.graphicsEffect() is not None:
            self.box.setGraphicsEffect(None)
        self.reveal = 1.0
        super().hide()

    def paintEvent(self, event):
        """The shadow: rings of black, fainter outwards, in the transparent margin."""
        m = getattr(self, "shadow_px", 0)
        if not m:
            return super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        radius = 8 if self.engine.cfg.window["corners"] == "round" else 0
        rect = QRectF(self.box.geometry())
        for i in range(1, m + 1):
            alpha = int(46 * self.reveal * (1 - i / (m + 1)) ** 2)
            painter.setPen(QPen(QColor(0, 0, 0, alpha), 1))
            # la sombra cae un poco hacia abajo, como la de las ventanas de KDE
            ring = rect.adjusted(-i + 0.5, -i + 0.5 + i / 3, i - 0.5, i - 0.5 + i / 3)
            painter.drawRoundedRect(ring, radius + i, radius + i)
        painter.end()

    def changeEvent(self, event):
        # otro tema (claro u oscuro): el icono se dibuja otra vez con su color
        if event.type() == QEvent.Type.PaletteChange:
            self.setWindowIcon(app_icon())
            if self.tray is not None:
                self.tray.setIcon(app_icon())
        # al perder el foco se esconde, como KRunner
        if event.type() == QEvent.Type.ActivationChange:
            if self.isActiveWindow():
                self.was_active = True
            elif (self.was_active and self.isVisible() and not self.closing()
                  and self.engine.cfg.window["hide_on_blur"]):
                self.close_softly()
        super().changeEvent(event)

    # ------------------------------------------------------------ results

    def result_at(self, row: int) -> Result | None:
        return self.results[row] if 0 <= row < len(self.results) else None

    def apply_settings(self) -> None:
        """Font, colors, size and the rest of [window], when they change."""
        window = self.engine.cfg.window
        # (el idioma también: sus textos se ponen aquí)
        if (window, language()) == self.applied:
            return
        self.applied = (dict(window), language())
        self.line.setPlaceholderText(tr("Abbreviation, filter or command (help)"))
        font = QFont(QApplication.font())
        if window["font"]:
            font.setFamily(window["font"])
        if window["font_size"]:
            font.setPointSizeF(window["font_size"])
        self.setFont(font)
        self.list.setFont(font)
        big = QFont(font)  # la línea de búsqueda, un poco más grande
        big.setPointSizeF(font.pointSizeF() * 1.3)
        self.line.setFont(big)
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        mono.setPointSizeF(font.pointSizeF())
        if window["preview_font"] == "window":
            mono = QFont(font)
        self.preview.setFont(mono)
        self.mono = mono  # the preview of plain text; formatted text uses font
        self.prose = QFont(font)
        height = QFontMetrics(font).height()
        # los máximos: la lista y la vista previa se encogen a lo que muestran (fit)
        self.preview_line = QFontMetrics(mono).height()
        self.preview_max = self.preview_line * window["preview_lines"] + 8
        self.row_px = row_height(height, window["density"])
        self.list_max = self.row_px * window["rows"] + 4
        self.preview.setFixedHeight(self.preview_max)
        self.list.setFixedHeight(self.list_max)
        self.list.setAlternatingRowColors(window["alternate_rows"])
        # la opacidad: en X11 la pone Qt; en Wayland, KWin (place_js)
        if self.placed_by_qt():
            self.setWindowOpacity(window["opacity"] / 100)
        # la sombra va en un margen transparente alrededor: el ancho es el de la caja
        self.shadow_px = SHADOW if window["shadow"] else 0
        self.layout().setContentsMargins(*[self.shadow_px] * 4)
        self.setFixedWidth(window["width"] + 2 * self.shadow_px)
        # las teclas: las que Qt no entienda vuelven a las de siempre
        self.keys = {name: key_text(window[name]) or key_text(WINDOW_DEFAULTS[name])
                     for name in WINDOW_KEYS}
        def keys_line(names):
            return (" · ".join(f"{key_label(self.keys[n])} {tr(KEY_WORDS[n])}" for n in names)
                    + f" · Alt+1…{NUMBERED} · Ctrl+↑ " + tr("earlier searches") + " · "
                    + tr("Esc closes") + " · F1 " + tr("fewer keys"))
        # the keys of the history only while the history is listed
        self.keys_hint = keys_line([n for n in WINDOW_KEYS if n not in HISTORY_KEYS])
        self.history_hint = keys_line(["key_copy", "key_paste", "key_keep", *HISTORY_KEYS,
                                       "key_new"])
        self.show_keys()
        self.engine.paste_delay = window["paste_delay"]
        if self.tray is not None:  # the texts of the tray menu, and the key of the settings
            for action, text in self.tray.texts:
                action.setText(tr(text))
            self.tray.settings_action.setText(
                tr("Settings…") + "\t" + key_label(self.keys["key_settings"]))
        # el tema es de toda la aplicación: también el menú de la bandeja
        apply_theme(QApplication.instance(), window["color_scheme"])
        palette = QApplication.palette()
        # un borde fino, porque la ventana no tiene marco, con los colores del tema escritos
        border = (f"1px solid {palette.color(QPalette.ColorRole.Mid).name()}"
                  if window["border"] else "none")
        radius = 8 if window["corners"] == "round" else 0
        self.box.setStyleSheet(
            f"QFrame#box {{ border: {border}; border-radius: {radius}px; "
            f"background: {palette.color(QPalette.ColorRole.Window).name()}; }}")
        # y la paleta a cada widget, después de la hoja: Qt 6.12 no le pasa el cambio de la
        # aplicación a una ventana que ya mostró resultados (Qt 6.11 sí)
        for widget in (self, *self.findChildren(QWidget)):
            widget.setPalette(palette)
        row = self.list.currentRow()
        self.list.reset()  # the rows measure themselves again with the new font
        if row >= 0:  # reset() pierde la fila elegida: Enter no tendría qué copiar
            self.list.setCurrentRow(row)
        # otra vez colapsada o no, con la vista previa o sin ella
        collapsed, self.collapsed = getattr(self, "collapsed", True), None
        self.collapse(collapsed)

    def typed(self, _text: str = "") -> None:
        """A key: the first one is searched at once; the ones that follow quickly wait
        until typing stops for TYPING_DELAY ms, so a fast word is one search."""
        if not self.from_history:  # escribir deja de recorrer las búsquedas
            self.browse = None
        if self.timer.isActive():
            self.pending = True
        else:
            self.pending = False
            self.refresh()
        self.timer.start()

    def run_aside(self, key: tuple[str, str], compute) -> None:
        """Run compute (an expansion with commands) in another thread, once per key."""
        if key in self.running:
            return
        self.running[key] = self.pool.submit(compute)
        self.cmd_timer.start()

    def commands_done(self) -> None:
        """Keep what the commands gave, and search again to show it (same row)."""
        done = [k for k, f in self.running.items() if f.done()]
        for key in done:
            ok, text = self.running.pop(key).result()
            self.engine.cmd_cache[key] = (time.monotonic(), ok, text)
        if not self.running:
            self.cmd_timer.stop()
        # solo si la fila sigue a la vista: si se escribió otra cosa, queda para luego
        shown = {r.id.removeprefix(PASTE_ID) for r in self.results}
        if any(key[0] in shown for key in done) and self.isVisible():
            row = self.list.currentRow()
            self.refresh()
            if 0 <= row < self.list.count():
                self.list.setCurrentRow(row)

    def recall(self, step: int) -> None:
        """Ctrl+Up (step 1): an older search that contains what is typed; Ctrl+Down
        (step -1): a newer one, and at the end what was typed."""
        if self.browse is None:
            typed = self.line.text()
            self.browse = (typed, self.searches.matching(typed), -1)
        typed, found, pos = self.browse
        pos = max(-1, min(len(found) - 1, pos + step))
        self.browse = (typed, found, pos)
        self.from_history = True
        try:
            self.line.setText(found[pos] if pos >= 0 else typed)
        finally:
            self.from_history = False
        self.line.end(False)
        if self.pending:  # se busca ya, sin esperar la pausa del tecleo
            self.timer.stop()
            self.pending = False
            self.refresh()

    def typing_paused(self) -> None:
        if self.pending:
            self.pending = False
            self.refresh()

    def collapse(self, collapsed: bool) -> None:
        """Only the search line (collapsed), or also the results, preview and keys."""
        if collapsed == getattr(self, "collapsed", None):
            return
        self.collapsed = collapsed
        self.list.setVisible(not collapsed)
        self.hint.setVisible(not collapsed and self.engine.cfg.window["key_hints"])
        self.preview.setVisible(not collapsed and self.engine.cfg.window["preview"])
        # la ventana se encoge o crece hacia abajo; la línea queda donde estaba
        self.adjustSize()

    def refresh(self) -> None:
        # como KRunner: sin texto, solo la línea de búsqueda (o las últimas usadas)
        if not self.line.text().strip():
            recent = self.recent_results() if self.engine.cfg.window["recent"] else []
            if not recent:
                self.results = []
                self.list.clear()
                self.preview.clear()
                self.collapse(True)
                return
            self.collapse(False)
            self.fill(recent)
            return
        self.collapse(False)
        groups = group_query(self.line.text())
        try:
            results = self.engine.match(query_for(groups[1] if groups else self.line.text()))
        except Exception as e:  # never leave the window empty without a reason
            results = [Result("", str(e) or type(e).__name__, "dialog-error", 0, 0.0,
                              {"subtext": "error", "actions": []})]
            groups = None
        # como KRunner: primero la categoría, luego la relevancia
        results = sorted(results, key=lambda r: (-r.category, -r.relevance))
        headed = self.engine.cfg.window["group_headers"]
        if groups is not None:
            # "#lat foo": solo las abreviaturas de esos grupos
            wanted, rest = groups
            results = [r for r in results if "\x1f" in r.id and in_group(r, wanted)]
            if not rest:  # todas: por grupo, y "General" al final
                results.sort(key=lambda r: (group_of(r) == DEFAULT_GROUP,
                                            group_of(r).lower(), plain_title(r).lower()))
            self.fill(results, headers_for(results, always=True) if headed else {})
            return
        if headed:
            results = by_group(results)
        self.fill(results, headers_for(results) if headed else {})

    def in_history(self) -> bool:
        """Whether the results are the clipboard history ("clip …")."""
        first = self.line.text().split(maxsplit=1)
        return bool(first) and first[0].lower() == CLIP_WORD

    def show_keys(self) -> None:
        """The few keys that matter for the chosen row; all of them after F1."""
        history = self.in_history()
        self.hint.setWordWrap(getattr(self, "all_keys", False))
        if getattr(self, "all_keys", False):
            self.hint.setText(self.history_hint if history else self.keys_hint)
        else:
            result = self.result_at(self.list.currentRow())
            props = result.props if result else {}
            # Enter: lo que hace con esta fila (pregunta, abre, le pregunta a Claude…)
            enter = tr(ENTER_WORDS.get(props.get("kind", ""), KEY_WORDS["key_copy"]))
            names = ["key_paste", *HISTORY_KEYS] if history else ["key_paste"]
            if "edit" in props.get("actions", []):
                names.append("key_edit")
            self.hint.setText(" · ".join(
                [f"{key_label(self.keys['key_copy'])} {enter}",
                 *(f"{key_label(self.keys[n])} {tr(KEY_WORDS[n])}" for n in names),
                 "F1 " + tr("all keys")]))
        self.fit()

    def recent_results(self) -> list[Result]:
        """The abbreviations used last (recent_count of them), the most recent first."""
        usage = self.engine.usage.load()
        keys = [k for k, _ in sorted(usage.items(), key=lambda kv: -kv[1].get("last", 0))
                if k in self.engine.cfg.abbrs][:self.engine.cfg.window["recent_count"]]
        if not keys:
            return []
        # la lista entera las expande todas; de ahí se toman las recientes, en su orden
        by_key = {r.id.split("\x1f", 1)[0].lower(): r for r in self.engine.match(KEYWORD)
                  if "\x1f" in r.id}
        return [by_key[k] for k in keys if k in by_key]

    def fill(self, results: list[Result], headers: dict[int, str] | None = None) -> None:
        if not results and self.line.text().strip():
            # nada: una línea gris dice por qué, y qué probar
            results = [Result(EMPTY_ID, tr("No abbreviation matches"), "edit-find", 0, 0.0,
                              {"subtext": tr("Fewer letters, Tab to complete, # for the "
                                             "groups, or help for everything")})]
        self.results = results
        self.headers = headers or {}
        if not self.flash_timer.isActive():
            self.show_keys()
        self.list.setUpdatesEnabled(False)  # one repaint, not one per row
        self.list.clear()
        for row, result in enumerate(self.results):
            item = QListWidgetItem()
            item.setData(ROW_ROLE, row)
            item.setToolTip(full_details(result))
            if result.id == EMPTY_ID:  # una línea gris que no se elige
                item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.list.addItem(item)
        self.list.setUpdatesEnabled(True)
        if self.results and self.results[0].id != EMPTY_ID:
            self.list.setCurrentRow(0)
        else:
            self.preview.clear()
            self.show_keys()
        self.fit()

    def fit(self) -> None:
        """The list as tall as its rows (at most [window] rows), the preview as its text
        (at most preview_lines); the window grows or shrinks downwards."""
        if getattr(self, "collapsed", True) or not hasattr(self, "list_max"):
            return
        rows = sum(self.list.sizeHintForRow(i) for i in range(self.list.count()))
        self.list.setFixedHeight(min((rows or self.row_px) + 4, self.list_max))
        if self.result_at(self.list.currentRow()) and \
                self.result_at(self.list.currentRow()).props.get("image"):
            height = self.preview_max  # a picture: all the room
        else:
            doc = self.preview.document()
            doc.setTextWidth(self.preview.viewport().width() or self.width() - 30)
            height = min(max(int(doc.size().height()), self.preview_line) + 8,
                         self.preview_max)
        self.preview.setFixedHeight(height)
        self.preview.setVisible(self.engine.cfg.window["preview"]
                                and not self.preview.document().isEmpty())
        if self.isVisible():
            # los layouts se ponen al día antes: si no, adjustSize mide lo de antes
            self.box.layout().activate()
            self.layout().activate()
            self.adjustSize()

    def show_preview(self, row: int) -> None:
        """The preview of the chosen row, and the keys that go with it."""
        self.set_preview(row)
        if self.flash_timer.isActive():  # what was copied stays said a moment
            self.fit()
        else:
            self.show_keys()

    def set_preview(self, row: int) -> None:
        result = self.result_at(row)
        if result is None or result.id == EMPTY_ID:
            self.preview.clear()
            return
        bare = result.id.removeprefix(PASTE_ID)
        text = self.engine.shown.get(bare)
        abbr = self.engine.cfg.abbrs.get(bare.split("\x1f", 1)[0].lower()) \
            if "\x1f" in bare else None
        if result.props.get("image"):  # a picture of the history
            height = max(20, self.preview_max - 16)
            self.preview.setHtml(f'<img src="file://{html.escape(result.props["image"])}" '
                                 f'height="{height}">')
            return
        if text is not None:
            text = split_cursor(text)[0]
            fmt = (abbr or {}).get("format", "")
            # Markdown y HTML se ven como se pegarán, con formato
            if fmt in ("markdown", "html"):
                self.preview.document().setDefaultFont(self.prose)
                self.preview.setHtml(markdown_to_html(text) if fmt == "markdown" else text)
            else:
                self.preview.document().setDefaultFont(self.mono)
                self.preview.setPlainText(text)
            return
        self.preview.document().setDefaultFont(self.mono)
        # sin expansión (las que preguntan o tardan): se muestra la plantilla
        if abbr:
            self.preview.setPlainText(tr("Template:") + "\n" + abbr["text"])
        else:
            self.preview.setPlainText(result.props.get("subtext", result.title))

    def activate(self, row: int | None = None, paste: bool = False, action: str = "",
                 keep: bool = False, plain: bool = False) -> None:
        """Run a result (the selected one if row is None), after hiding the window
        (with keep, the window stays open and the line of keys says what was copied).
        Several entries of the history chosen go together, one a line."""
        if row is None and not action and self.together(paste, keep):
            return
        result = self.result_at(self.list.currentRow() if row is None else row)
        if result is None:
            return
        bare = result.id.removeprefix(PASTE_ID)
        if not bare or bare in HINT_IDS:
            return  # a hint: the window stays
        if action and action not in result.props.get("actions", []):
            return
        match_id = result.id
        if paste and not match_id.startswith(PASTE_ID):
            match_id = PASTE_ID + match_id
        if not action:  # lo escrito, para Ctrl+Up la próxima vez
            self.searches.add(self.line.text())
        if not keep:
            self.hide()  # the previous window gets the focus back before pasting
        try:
            self.engine.run(match_id, action, plain=plain)
        except Exception as e:
            notify(tr("py-abbr failed"), str(e), "dialog-error")
            return
        if keep:
            self.flash(tr("Copied: {}").format(plain_title(result)))

    def quick_phrase(self):
        """What answers fcitx5's add-on (made the first time it asks)."""
        from py_abbr_quickphrase import Live

        if getattr(self, "live", None) is None:
            self.live = Live(self.engine)
        return self.live

    def chosen_rows(self) -> list[int]:
        """The rows chosen (Shift+arrows, Ctrl+click), in the order of the list."""
        return sorted(self.list.row(item) for item in self.list.selectedItems())

    def together(self, paste: bool, keep: bool) -> bool:
        """Copy (or paste) the texts of several chosen entries of the history, one a
        line; False when there are not several."""
        rows = self.chosen_rows()
        if not self.in_history() or len(rows) < 2:
            return False
        texts = [t for t in (self.history_text(r) for r in rows) if t is not None]
        if not texts:
            return False
        if not keep:
            self.hide()
        self.engine.deliver({"key": "clipboard history", "icon": "edit-paste"},
                            "\n".join(texts), paste)
        if keep:
            self.flash(tr("Copied {} entries").format(len(texts)))
        return True

    def edit_entry(self, row: int | None = None) -> None:
        """Alt+E in the history: change the text of an entry, or its note."""
        from py_abbr_entry import edit_entry

        row = self.list.currentRow() if row is None else row
        result = self.result_at(row)
        item = self.engine.history_item(result.id) if result is not None else None
        if item is None:
            return
        typed = self.line.text()
        self.hide()  # el diálogo, solo; después la ventana vuelve al mismo historial
        if edit_entry(self.engine.history, item):
            self.engine.shown.clear()
        self.popup("", typed)

    def drag(self, row: int) -> bool:
        """Drag result row (to a document, a browser, a file manager); whether it was
        dropped somewhere. Like a copy, it counts as a use of the abbreviation."""
        result = self.result_at(row)
        if result is None:
            return False
        payload = self.engine.drag_payload(result.id)
        if payload is None:  # nothing yet (computed on Enter) or a hint
            self.flash(tr("This result can't be dragged: press Enter"))
            return False
        drag = QDrag(self.list)
        drag.setMimeData(mime_of(payload))
        icon = self.list.itemDelegate().icon(result.icon, payload.get("image", ""),
                                             result.props.get("glyph", ""))
        drag.setPixmap(icon.pixmap(32, 32))
        dropped = drag.exec(Qt.DropAction.CopyAction) == Qt.DropAction.CopyAction
        if dropped and payload.get("key"):
            self.engine.usage.record(payload["key"])
        return dropped

    def flash(self, text: str) -> None:
        """Say text in the line of keys for a moment."""
        self.hint.setText(QFontMetrics(self.hint.font()).elidedText(
            text, Qt.TextElideMode.ElideRight, self.hint.width() or self.width()))
        self.flash_timer.start()

    def needle(self) -> str:
        """What is marked in bold in the results: the first word typed (not filters)."""
        words = self.line.text().split()
        if words and words[0].startswith(GROUP_MARK):  # "#lat foo": se busca foo
            words = words[1:]
        # las órdenes (case, clip) no son lo buscado: sus resultados no las llevan
        if not words or words[0].startswith("|") or words[0].lower() in (CASE_WORD, CLIP_WORD,
                                                                          CHAR_WORD, EMOJI_WORD):
            return ""
        return deaccent(words[0]).lower()

    def complete(self) -> None:
        """Tab: the name of the chosen abbreviation, filter or command in the line."""
        result = self.result_at(self.list.currentRow())
        if result is None:
            return
        bare = result.id.removeprefix(PASTE_ID)
        text = self.line.text()
        if bare.startswith(FILTER_ID) and "\x1f" in bare:
            chain, _, typed = bare[1:].partition("\x1f")
            new = f"{chain} {typed}".rstrip() + " "
        elif bare.startswith(BUILTIN_ID):
            new = bare[1:]
        elif "\x1f" in bare and not bare.startswith((CASE_ID, CLIP_ID, CHAR_ID)):
            key = bare.split("\x1f", 1)[0]
            rest = text.split(maxsplit=1)[1] if len(text.split(maxsplit=1)) > 1 else ""
            abbr = self.engine.cfg.abbrs.get(key.lower(), {})
            new = f"{key} {rest}" if rest else key + (" " if uses_arg(abbr.get("text", "")) else "")
        else:
            return
        self.line.setText(new)
        self.line.setCursorPosition(len(new))

    def new_abbreviation(self) -> None:
        """Ctrl+N: the settings dialog with a new abbreviation, named as the word typed,
        and with the clipboard as its text; in the history, with the chosen entry."""
        if self.in_history():
            text = self.history_text(self.list.currentRow())
            if text is None:
                self.flash(tr("Only a text can be an abbreviation"))
                return
            self.hide()
            # el texto copiado es literal: sus llaves no son marcadores
            open_settings("", new_text=text.replace("{", "{{").replace("}", "}}"))
            return
        words = self.line.text().split()
        name = words[0] if words and not words[0].startswith("|") else ""
        text = self.engine.clipboard()
        self.hide()
        open_settings(name, new_text=text)

    def history_text(self, row: int) -> str | None:
        """The text of the history entry in row (py-abbr's or Klipper's); None if it is
        a picture or a hint."""
        result = self.result_at(row)
        if result is None:
            return None
        item = self.engine.history_item(result.id)
        if item is not None:
            return item["text"] if item["kind"] == "text" else None
        text = self.engine.shown.get(result.id.removeprefix(PASTE_ID))
        return text or None

    def history_action(self, name: str, row: int | None = None) -> None:
        """Pin, unpin or delete an entry of the clipboard history."""
        row = self.list.currentRow() if row is None else row
        result = self.result_at(row)
        if result is None:
            return
        if name == "key_pin":
            done = self.engine.history_item(result.id) is not None
            if done:
                pinned = self.engine.pin(result.id)
                self.flash(tr("Pinned") if pinned else tr("Unpinned"))
        else:
            done = self.engine.forget(result.id)
        if done:  # the list again, on the same place
            self.refresh()
            self.list.setCurrentRow(min(row, len(self.results) - 1))

    def result_menu(self, pos) -> None:
        """The menu of a result (right click): its actions, with their keys."""
        item = self.list.itemAt(pos)
        if item is None:
            return
        row = item.data(ROW_ROLE)
        self.list.setCurrentRow(row)
        result = self.result_at(row)
        menu = QMenu(self)
        for name, text, icon in MENU_ACTIONS:
            action = menu.addAction(QIcon.fromTheme(icon),
                                    f"{tr(text)}\t{key_label(self.keys[name])}")
            word = name.removeprefix("key_")
            if word == "edit" and self.engine.history_item(result.id) is not None:
                action.setText(f"{tr('Edit the entry')}\t{key_label(self.keys[name])}")
            elif word in ("template", "edit"):
                action.setEnabled(word in result.props.get("actions", []))
            if name in HISTORY_KEYS:  # only the entries of py-abbr's history
                action.setEnabled(self.engine.history_item(result.id) is not None)
            action.setData(name)
        chosen = self.menu_exec(menu, self.list.viewport().mapToGlobal(pos))
        if chosen is not None:
            self.do(chosen.data(), row)

    def menu_exec(self, menu: QMenu, where):
        """Open menu and wait for the choice (a method of its own, so tests can answer)."""
        return menu.exec(where)

    def do(self, name: str, row: int | None = None) -> None:
        """The action of a key of the window, on row (the chosen result if None)."""
        if name == "key_copy":
            self.activate(row)
        elif name == "key_paste":
            self.activate(row, paste=True)
        elif name == "key_plain":
            self.activate(row, paste=True, plain=True)
        elif name == "key_edit" and self.in_history():
            self.edit_entry(row)
        elif name == "key_keep":
            self.activate(row, keep=True)
        elif name == "key_settings":
            self.open_settings()
        elif name == "key_new":
            self.new_abbreviation()
        elif name in ("key_pin", "key_delete"):
            self.history_action(name, row)
        else:
            self.activate(row, action=name.removeprefix("key_"))

    def pause_history(self, minutes: float = 0) -> bool:
        """Keep nothing in the history for minutes (0: until resumed); False without
        py-abbr's history."""
        if self.clip_watcher is None:
            return False
        self.clip_watcher.pause(minutes)
        if minutes > 0:  # el aviso de la bandeja se quita solo al terminar
            QTimer.singleShot(int(minutes * 60_000) + 100, self.show_paused)
        self.show_paused()
        return True

    def resume_history(self) -> bool:
        if self.clip_watcher is None:
            return False
        self.clip_watcher.resume()
        self.show_paused()
        return True

    def show_paused(self) -> None:
        """The tooltip of the tray says when the history is paused."""
        paused = self.clip_watcher is not None and self.clip_watcher.paused()
        if self.tray is not None:
            self.tray.setToolTip("py-abbr" + (" · " + tr("history paused") if paused else ""))

    def welcome(self) -> None:
        """The first steps (a modal dialog); then the window, to try them."""
        self.hide()
        show_welcome()
        self.popup()

    def open_settings(self) -> None:
        """Close the window and open the settings dialog (Ctrl+,)."""
        self.hide()
        open_settings()

    def start_move(self) -> bool:
        """Ask the window system to move the window with the mouse (X11 and Wayland);
        False where it can't."""
        handle = self.windowHandle()
        return bool(handle is not None and handle.startSystemMove())

    def moving(self, event) -> bool:
        """Alt+click and drag moves the window; True if event was part of that."""
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress:
            alt = event.modifiers() & Qt.KeyboardModifier.AltModifier
            if event.button() != Qt.MouseButton.LeftButton or not alt:
                return False
            # el sistema mueve la ventana; si no puede, la mueve el programa
            self.drag_from = None if self.start_move() else (
                event.globalPosition().toPoint() - self.pos())
            return True
        if kind == QEvent.Type.MouseMove and self.drag_from is not None:
            self.move(event.globalPosition().toPoint() - self.drag_from)
            return True
        if kind == QEvent.Type.MouseButtonRelease and self.drag_from is not None:
            self.drag_from = None
            return True
        return False

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove,
                            QEvent.Type.MouseButtonRelease) and self.moving(event):
            return True
        # el botón del medio sobre un resultado lo pega
        if obj is self.list.viewport() and event.type() == QEvent.Type.MouseButtonRelease:
            if event.button() == Qt.MouseButton.MiddleButton:
                item = self.list.itemAt(event.position().toPoint())
                if item is not None:
                    self.activate(item.data(ROW_ROLE), paste=True)
                    return True
            return super().eventFilter(obj, event)
        if obj is not self.line or event.type() != QEvent.Type.KeyPress:
            return super().eventFilter(obj, event)
        key, K = event.key(), Qt.Key
        action = {text: name for name, text in self.keys.items()}.get(event_text(event))
        # con texto elegido en la línea, la tecla de copiar y seguir copia ese texto
        if action == "key_keep" and self.line.hasSelectedText():
            return super().eventFilter(obj, event)
        if action is not None:
            if self.timer.isActive():  # the last keys are not searched yet
                self.timer.stop()
                self.refresh()
            self.do(action)
            return True
        alt = event.modifiers() == Qt.KeyboardModifier.AltModifier
        first = K.Key_1.value  # (PyQt6 and PySide6 give the key as a number)
        if alt and first <= int(key) <= first + NUMBERED - 1:  # Alt+1 … Alt+9: that result
            if self.timer.isActive():
                self.timer.stop()
                self.refresh()
            if int(key) - first < len(self.results):
                self.activate(int(key) - first)
            return True
        if key == K.Key_Tab and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            self.complete()
            return True  # Tab never takes the focus out of the line
        if key == K.Key_Escape:
            self.close_softly()
            return True
        if key == K.Key_F1:  # todas las teclas, o solo las de la fila
            self.all_keys = not getattr(self, "all_keys", False)
            self.flash_timer.stop()
            self.show_keys()
            return True
        ctrl = event.modifiers() == Qt.KeyboardModifier.ControlModifier
        if ctrl and key in (K.Key_Up, K.Key_Down):  # las búsquedas de antes
            self.recall(1 if key == K.Key_Up else -1)
            return True
        moves = {K.Key_Down: 1, K.Key_Up: -1, K.Key_PageDown: PAGE, K.Key_PageUp: -PAGE}
        if key in moves and self.results:
            row = max(0, min(len(self.results) - 1, self.list.currentRow() + moves[key]))
            # Shift+flechas en el historial: se eligen varias entradas
            if event.modifiers() == Qt.KeyboardModifier.ShiftModifier and self.in_history():
                self.list.setCurrentRow(row, QItemSelectionModel.SelectionFlag.Select)
            else:
                self.list.setCurrentRow(row)
            return True
        return super().eventFilter(obj, event)


def sync_tray(window: Launcher) -> None:
    """Apply [window] again, and show or remove the tray icon as tray_icon says."""
    window.engine.cfg.reload_if_changed()
    window.apply_settings()
    wanted = (window.engine.cfg.window["tray_icon"] and not window.no_tray
              and QSystemTrayIcon.isSystemTrayAvailable())
    if wanted and window.tray is None:
        window.tray = make_tray(window)
    elif not wanted and window.tray is not None:
        window.tray.hide()
        window.tray.deleteLater()
        window.tray = None


def sync_watcher(window: Launcher) -> None:
    """Watch the clipboard while [clipboard] history is "own" (not with --no-tray: the
    resident one does it); start again when what it watches changes."""
    settings = window.engine.cfg.clipboard
    wanted = settings["history"] == "own" and not window.no_tray
    key = (wanted, settings["primary"], settings["sync_selection"])
    if key == getattr(window, "watching", None):
        return
    window.watching = key
    watcher = getattr(window, "clip_watcher", None)
    if watcher is not None:
        watcher.stop()
        window.clip_watcher = None
    if not wanted:
        return

    def set_entry(item):  # keep the contents: the newest entry back on the clipboard
        if item["kind"] == "image":
            set_clipboard_image(window.engine.history.image_path(item), item["mime"])
        else:
            set_clipboard(item["text"])

    window.clip_watcher = Watcher(window.engine.history, lambda: window.engine.cfg.clipboard,
                                  window.engine.active_window, set_entry)
    window.clip_watcher.start()
    try:  # una vez: si Klipper también guarda el portapapeles, cómo cambiarlo
        import dbus

        from py_abbr_klipper import klipper_hint
        klipper_hint(dbus.SessionBus(), lambda t, b, i: notify(tr(t), tr(b), i))
    except Exception:
        pass


def note_added(window: Launcher) -> None:
    """The date of the abbreviations that appeared (also by hand), for the dialog's order."""
    from py_abbr_config import Added

    cfg = window.engine.cfg
    cfg.reload_if_changed()
    if not cfg.error:
        Added().note(a["key"] for a in (cfg.abbrs | cfg.disabled).values())


def sync_quick_phrase(window: Launcher) -> None:
    """py-abbr in fcitx5's Quick Phrase, as quick_phrase says; once, what is missing for
    the abbreviations that change (fcitx5-lua, or a restart of fcitx5)."""
    from py_abbr_quickphrase import addon_loaded, lua_available, sync

    window.engine.cfg.reload_if_changed()
    sync(window.engine.cfg)
    if not window.engine.cfg.quick_phrase or getattr(window, "quick_phrase_told", False):
        return
    window.quick_phrase_told = True
    if not lua_available():
        notify(tr("fcitx5's Quick Phrase"),
               tr("The fixed abbreviations are there. For the others (dates, clipboard, "
                  "commands), install fcitx5-lua and restart fcitx5."), "dialog-information")
    elif not addon_loaded():
        notify(tr("fcitx5's Quick Phrase"),
               tr("Restart fcitx5 once (log out and in, or run fcitx5 -rd), so it loads "
                  "py-abbr's add-on: then all the abbreviations are there."),
               "dialog-information")


def watch_config(window: Launcher) -> QFileSystemWatcher:
    """Follow the configuration file, so the settings dialog acts at once."""
    watcher = QFileSystemWatcher(window)
    path = str(window.engine.cfg.path)

    def changed(_=None):
        # el diálogo guarda con os.replace: el archivo es otro, hay que vigilarlo de nuevo
        if path not in watcher.files() and os.path.exists(path):
            watcher.addPath(path)
        sync_tray(window)
        sync_watcher(window)
        sync_quick_phrase(window)
        note_added(window)

    watcher.addPath(path)
    watcher.addPath(os.path.dirname(path))  # para ver el archivo nuevo
    watcher.fileChanged.connect(changed)
    watcher.directoryChanged.connect(changed)
    return watcher


def make_tray(window: Launcher) -> QSystemTrayIcon:
    """The tray icon with its menu."""
    cfg = window.engine.cfg
    tray = QSystemTrayIcon(app_icon())
    tray.setToolTip("py-abbr")
    menu = QMenu()
    tray.texts = []  # (action, English text), to translate them again
    for icon, text, slot in (
        ("edit-find", "Open", lambda: window.popup()),
        (None, None, None),
        ("configure", "Settings…", window.open_settings),
        ("help-hint", "First Steps…", window.welcome),
        ("help-contents", "Help", lambda: run_builtin(cfg, "help")),
        ("view-list-details", "py-abbr List", lambda: run_builtin(cfg, "list")),
        (None, None, None),
        ("media-playback-start", "Resume History", window.resume_history),
        (None, None, None),
        ("application-exit", "Quit", QApplication.quit),
    ):
        if text is None:
            menu.addSeparator()
            continue
        action = menu.addAction(QIcon.fromTheme(icon), tr(text))
        action.triggered.connect(lambda _=False, s=slot: s())
        if icon == "configure":  # su tecla cambia con la configuración
            tray.settings_action = action
            action.setText(tr(text) + "\t" + key_label(window.keys["key_settings"]))
        else:
            tray.texts.append((action, text))
        if icon == "media-playback-start":
            tray.resume_action = action
    # pausar el historial: un submenú, antes de «Reanudar»
    pause = QMenu(tr("Pause History"), menu)
    pause.setIcon(QIcon.fromTheme("media-playback-pause"))
    tray.texts.append((pause.menuAction(), "Pause History"))
    for text, minutes in (("For 5 Minutes", 5), ("For an Hour", 60),
                          ("Until I Resume It", 0)):
        action = pause.addAction(tr(text))
        action.triggered.connect(lambda _=False, m=minutes: window.pause_history(m))
        tray.texts.append((action, text))
    menu.insertMenu(tray.resume_action, pause)
    tray.pause_menu = pause
    # las últimas copias: un clic copia otra vez
    recent = QMenu(tr("Recent Copies"), menu)
    recent.setIcon(QIcon.fromTheme("edit-paste"))
    tray.texts.append((recent.menuAction(), "Recent Copies"))
    menu.insertMenu(pause.menuAction(), recent)
    tray.recent_menu = recent

    def update_history_entries():  # solo con el historial propio en marcha
        watching = window.clip_watcher is not None
        paused = watching and window.clip_watcher.paused()
        pause.menuAction().setVisible(watching and not paused)
        tray.resume_action.setVisible(paused)
        recent.clear()
        items = window.engine.history.items(limit=TRAY_RECENT) if watching else []
        for item in items:
            label = one_line(describe(item), 60).replace("&", "&&")  # & would be a key
            icon = "image-x-generic" if item["kind"] == "image" else (
                "pin" if item["pinned"] else "edit-paste")
            action = recent.addAction(QIcon.fromTheme(icon), label)
            action.triggered.connect(
                lambda _=False, i=item["id"]: window.engine.run(f"{CLIP_ID}h{i}"))
        recent.menuAction().setVisible(bool(items))
        window.show_paused()
    menu.aboutToShow.connect(update_history_entries)
    update_history_entries()
    tray.setContextMenu(menu)
    # un clic en el icono abre o cierra la ventana
    tray.activated.connect(lambda reason: window.toggle()
                           if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
    tray.menu = menu  # keep a reference: Qt does not own it
    tray.show()
    return tray


class AppBus(dbus.service.Object):
    """The D-Bus side: other "py-abbr app" calls, and KWin's window report."""

    def __init__(self, bus_name, window: Launcher):
        super().__init__(bus_name, APP_PATH)
        self.window = window

    @dbus.service.method(APP_SERVICE, in_signature="s")
    def Show(self, token: str):
        self.window.popup(str(token))

    @dbus.service.method(APP_SERVICE, in_signature="s")
    def ShowClip(self, token: str):
        """The window on the clipboard history (py-abbr app --clip)."""
        self.window.popup(str(token), CLIP_WORD + " ")

    @dbus.service.method(APP_SERVICE, in_signature="d", out_signature="b")
    def PauseHistory(self, minutes: float):
        return self.window.pause_history(float(minutes))

    @dbus.service.method(APP_SERVICE, out_signature="b")
    def ResumeHistory(self):
        return self.window.resume_history()

    @dbus.service.method(APP_SERVICE)
    def Welcome(self):
        QTimer.singleShot(0, self.window.welcome)  # D-Bus answers before the dialog

    @dbus.service.method(APP_SERVICE, in_signature="s")
    def Toggle(self, token: str):
        self.window.toggle(str(token))

    @dbus.service.method(APP_SERVICE)
    def Quit(self):
        QApplication.quit()

    @dbus.service.method(APP_SERVICE, in_signature="s", out_signature="s")
    def QuickPhrase(self, typed: str):
        """fcitx5's add-on asks what to offer for what was typed in Quick Phrase."""
        return self.window.quick_phrase().answer(str(typed))

    @dbus.service.method(APP_SERVICE, in_signature="s", out_signature="b")
    def QuickPhraseRun(self, token: str):
        """fcitx5's add-on: the entry chosen has to run (a command, a prompt)."""
        return self.window.quick_phrase().run(str(token))

    @dbus.service.method(APP_SERVICE, in_signature="s")
    def ReportFocus(self, ids: str):
        """The focus script: the window that took the focus, "class|desktop"."""
        self.window.engine.report_focus(str(ids))

    @dbus.service.method(APP_SERVICE, in_signature="s")
    def ReportWindow(self, ids: str):
        """Called back by the KWin script with "resourceClass|desktopFileName"."""
        self.window.engine.report_window(str(ids))


def quit_on_signals(app) -> None:
    """Ctrl+C in the terminal, or pkill (SIGTERM): quit as from the tray, so the
    clipboard watchers stop and the KWin script goes. Qt's loop runs GLib's, which
    answers the signal at once (Python alone would wait for some Python code to run)."""
    for sig in (signal.SIGINT, signal.SIGTERM):
        GLib.unix_signal_add(GLib.PRIORITY_HIGH, sig, lambda: app.quit() or False)


def run(hidden: bool, show: bool, token: str, no_tray: bool = False,
        clip: bool = False, welcome: bool = False) -> None:
    """Start the app: own the D-Bus name, build the window, run Qt's loop.

    With no_tray, a program of its own, beside one that may be running: a D-Bus name of
    its own (for KWin's answer), no tray icon, and it ends with its window.
    """
    threads_init()  # pasting talks to the portal from a thread
    DBusGMainLoop(set_as_default=True)  # Qt's event loop on Linux runs GLib's
    service = f"{APP_SERVICE}.p{os.getpid()}" if no_tray else APP_SERVICE
    try:
        name = dbus.service.BusName(service, dbus.SessionBus(), do_not_queue=True)
    except dbus.exceptions.NameExistsException:
        # otro arrancó al mismo tiempo: se le pasa la orden a ese
        if not hidden:
            call_running("Show" if show else "Toggle", token)
        return

    ensure_config()
    # una sesión nueva del programa: el diálogo de configuración abre otra vez en General
    SETTINGS_TAB_FILE.unlink(missing_ok=True)
    # un arranque con la sesión que ya no sirve (el de krunner-abbr, o uno con un
    # Python que se borró) se escribe de nuevo
    if autostart_broken():
        set_autostart(True)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("py-abbr")
    app.setDesktopFileName(APP_ID)
    app.setQuitOnLastWindowClosed(False)  # it lives on, hidden
    AppConfig(CONFIG_FILE).reload_if_changed()  # the language, for Qt's own texts
    install_qt_translations(app)
    QGuiApplication.setWindowIcon(app_icon())

    engine = Engine(AppConfig(CONFIG_FILE), Usage(), service, APP_PATH, iface=APP_SERVICE)
    window = Launcher(engine)
    window.no_tray = no_tray
    sync_tray(window)  # the tray icon, if the settings want it
    sync_watcher(window)  # the clipboard history, if the settings want it
    sync_quick_phrase(window)  # fcitx5's Quick Phrase, if the settings want it
    note_added(window)  # the first time, the abbreviations there now: date unknown
    window.watcher = watch_config(window)
    # al salir, los wl-paste que miran el portapapeles se van también
    app.aboutToQuit.connect(lambda: window.clip_watcher and window.clip_watcher.stop())
    # y el guion de KWin que esperaba la ventana (otro py-abbr lo carga de nuevo)
    if not no_tray:
        app.aboutToQuit.connect(lambda: kwin_unload(PLACE_WATCH))
    # el guion que dice el programa enfocado (si alguna abreviatura tiene `apps`)
    app.aboutToQuit.connect(lambda: engine.focus_script and kwin_unload(engine.focus_script))
    AppBus(name, window)
    quit_on_signals(app)
    engine.cfg.reload_if_changed()
    engine.watch_focus()  # now, while the program where one writes still has the focus
    # the first time (or with --welcome), the guide first, then the window
    if welcome or (not hidden and first_start()):
        QTimer.singleShot(0, window.welcome)
    # escondida, se abre con la combinación de teclas (o con el icono, si lo hay)
    elif not hidden:
        window.popup(token, CLIP_WORD + " " if clip else "")
    sys.exit(app.exec())

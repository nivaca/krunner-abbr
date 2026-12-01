# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""La ventana de la aplicación sin KRunner: búsqueda, resultados, vista previa y bandeja.

py_abbr_app la importa solo cuando hay que arrancar la aplicación; si ya corre, la
orden se resuelve antes, por D-Bus, sin cargar Qt ni el motor.
"""

import html
import os
import sys

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop, threads_init

from py_abbr_app import (APP_ID, APP_PATH, APP_SERVICE, AUTOSTART, autostart_enabled,
                         call_running, set_autostart)
from py_abbr_config import CONFIG_FILE, DEFAULT_PREFIX, Config, Usage, ensure_config
from py_abbr_desktop import notify
from py_abbr_engine import Engine, Result
from py_abbr_match import CASE_ID, CLIP_ID, FILTER_ID, PASTE_ID, open_settings, run_builtin
from py_abbr_qt.QtCore import (QEvent, QFileSystemWatcher, QPointF, QRect, QRectF, QSize, Qt,
                                    QTimer)
from py_abbr_qt.QtGui import (QColor, QFont, QFontDatabase, QFontMetrics, QGuiApplication,
                                   QIcon, QKeySequence, QPainter, QPalette, QPen, QPixmap,
                                   QShortcut)
from py_abbr_qt.QtWidgets import (QApplication, QFrame, QLabel, QLineEdit, QListWidget,
                                       QListWidgetItem, QMenu, QPlainTextEdit, QStyle,
                                       QStyledItemDelegate, QStyleOptionViewItem,
                                       QSystemTrayIcon, QVBoxLayout, QWidget)
from py_abbr_template import split_cursor

KEYWORD = DEFAULT_PREFIX  # internal: the window adds it before what is typed
HINT = ("Enter copies · Shift+Enter pastes · Alt+T template · Alt+E edit · "
        "Ctrl+, settings · Esc closes")
SETTINGS_KEYS = "Ctrl+,"  # como en muchos programas: abre la configuración
PAGE = 8  # rows that Page Up and Page Down move
TYPING_DELAY = 30  # ms: se busca un poco después de la última tecla, no en cada una
DEFAULT_GROUP = "py-abbr"
# ids that are only hints ("copy some text first"): Enter does nothing with them
HINT_IDS = {CASE_ID, CLIP_ID, FILTER_ID}
ROW_ROLE = Qt.ItemDataRole.UserRole  # el número del resultado en Launcher.results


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
    if not result.props.get("multiline"):
        return result.title
    # las líneas van seguidas, separadas por ⏎
    return html.unescape(result.title.replace("<br>", " ⏎ "))


def details(result: Result) -> str:
    """The second line: the subtext, and the group when it is not the usual one."""
    group = result.props.get("category", "")
    return " · ".join(filter(None, [result.props.get("subtext", ""),
                                    "" if group == DEFAULT_GROUP else group]))


def row_height(font_height: int) -> int:
    return font_height * 2 + 14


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

    def icon(self, name: str) -> QIcon:
        if name not in self.icons:
            self.icons[name] = QIcon.fromTheme(name, QIcon.fromTheme("edit-paste"))
        return self.icons[name]

    def sizeHint(self, option, index):
        return QSize(self.launcher.width() - 40, row_height(option.fontMetrics.height()))

    def paint(self, painter, option, index):
        result = self.launcher.result_at(index.row())
        if result is None:
            return super().paint(painter, option, index)
        widget = option.widget
        style = widget.style() if widget else QApplication.style()
        # el fondo (selección, hover) lo pinta el estilo
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text, opt.icon = "", QIcon()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)

        rect = option.rect.adjusted(8, 4, -8, -4)
        size = rect.height() - 4
        self.icon(result.icon).paint(painter, QRect(rect.left(), rect.top() + 2, size, size))
        text_rect = rect.adjusted(size + 10, 0, 0, 0)
        top = text_rect.adjusted(0, 0, 0, -text_rect.height() // 2)
        bottom = text_rect.adjusted(0, text_rect.height() // 2, 0, 0)
        left = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        palette = option.palette

        painter.save()
        painter.setPen(palette.color(QPalette.ColorRole.HighlightedText if selected
                                     else QPalette.ColorRole.Text))
        painter.drawText(top, left, option.fontMetrics.elidedText(
            plain_title(result), Qt.TextElideMode.ElideRight, text_rect.width()))
        small = QFont(option.font)
        small.setPointSizeF(max(6.0, option.font.pointSizeF() * 0.85))
        painter.setFont(small)
        if not selected:  # gris, salvo sobre la selección
            painter.setPen(palette.color(QPalette.ColorRole.PlaceholderText))
        painter.drawText(bottom, left, QFontMetrics(small).elidedText(
            details(result), Qt.TextElideMode.ElideRight, text_rect.width()))
        painter.restore()


class Launcher(QWidget):
    """The search window: a line, the results, a preview of the selected one."""

    def __init__(self, engine: Engine):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.engine = engine
        self.results: list[Result] = []
        self.was_active = False  # para esconderla al perder el foco, no antes
        self.setWindowTitle("py-abbr")
        self.setWindowIcon(app_icon())
        self.tray: QSystemTrayIcon | None = None
        self.applied: dict | None = None  # the [window] settings in use
        self._build()
        self.apply_settings()

        self.collapse(True)
        self.timer = QTimer(self, singleShot=True, interval=TYPING_DELAY)
        self.timer.timeout.connect(self.refresh)
        self.line.textChanged.connect(lambda _: self.timer.start())
        self.list.currentRowChanged.connect(self.show_preview)
        self.list.itemClicked.connect(lambda item: self.activate(item.data(ROW_ROLE)))
        self.line.installEventFilter(self)
        for keys, action in (("Alt+T", "template"), ("Alt+E", "edit")):
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.activated.connect(lambda a=action: self.activate(action=a))
        settings = QShortcut(QKeySequence(SETTINGS_KEYS), self)
        settings.activated.connect(self.open_settings)

    def _build(self) -> None:
        self.box = box = QFrame(self)
        box.setObjectName("box")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(box)
        layout = QVBoxLayout(box)

        self.line = QLineEdit(placeholderText="Abbreviation, |filters, case …, clip …, "
                                              "settings, help", clearButtonEnabled=True)
        layout.addWidget(self.line)

        self.list = QListWidget()
        self.list.setItemDelegate(Delegate(self))
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # the focus stays in the line
        self.list.setUniformItemSizes(True)
        layout.addWidget(self.list)

        self.preview = QPlainTextEdit(readOnly=True)
        self.preview.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.preview)

        self.hint = QLabel(HINT)
        self.hint.setEnabled(False)  # grey, like a note
        layout.addWidget(self.hint)

    # ------------------------------------------------------------ showing

    def popup(self, token: str = "") -> None:
        """Show the window empty, with the full list, and take the focus."""
        if token:  # Wayland: Qt hands it to the compositor when the window appears
            os.environ["XDG_ACTIVATION_TOKEN"] = token
        self.line.blockSignals(True)
        self.line.clear()
        self.line.blockSignals(False)
        self.timer.stop()
        self.refresh()
        self.was_active = False
        if not self.isVisible():
            screen = QGuiApplication.primaryScreen().availableGeometry()
            self.adjustSize()
            # X11 lo respeta; en Wayland decide el compositor
            self.move(screen.center().x() - self.width() // 2,
                      screen.top() + screen.height() // 5)
        self.show()
        self.raise_()
        self.activateWindow()
        self.line.setFocus()

    def toggle(self, token: str = "") -> None:
        if self.isVisible():
            self.hide()
        else:
            self.popup(token)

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
            elif (self.was_active and self.isVisible()
                  and self.engine.cfg.window["hide_on_blur"]):
                self.hide()
        super().changeEvent(event)

    # ------------------------------------------------------------ results

    def result_at(self, row: int) -> Result | None:
        return self.results[row] if 0 <= row < len(self.results) else None

    def apply_settings(self) -> None:
        """Font, colors, size and the rest of [window], when they change."""
        window = self.engine.cfg.window
        if window == self.applied:
            return
        self.applied = dict(window)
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
        self.preview.setFont(mono)
        height = QFontMetrics(font).height()
        self.preview.setFixedHeight(QFontMetrics(mono).height() * 6)
        self.list.setFixedHeight(row_height(height) * window["rows"] + 4)
        self.setFixedWidth(window["width"])
        palette = scheme_palette(window["color_scheme"])
        # un borde fino, porque la ventana no tiene marco; con los colores de la paleta
        # escritos, porque palette(…) en la hoja de estilo lee la de la aplicación.
        # Primero la hoja: al cambiarla, Qt 6.12 repone la paleta de los widgets de dentro
        self.box.setStyleSheet(
            f"QFrame#box {{ border: 1px solid {palette.color(QPalette.ColorRole.Mid).name()}; "
            f"border-radius: 6px; background: {palette.color(QPalette.ColorRole.Window).name()}; }}")
        for widget in (self, *self.findChildren(QWidget)):
            widget.setPalette(palette)
        self.list.reset()  # the rows measure themselves again with the new font
        # otra vez colapsada o no, con la vista previa o sin ella
        collapsed, self.collapsed = getattr(self, "collapsed", True), None
        self.collapse(collapsed)

    def collapse(self, collapsed: bool) -> None:
        """Only the search line (collapsed), or also the results, preview and keys."""
        if collapsed == getattr(self, "collapsed", None):
            return
        self.collapsed = collapsed
        self.list.setVisible(not collapsed)
        self.hint.setVisible(not collapsed)
        self.preview.setVisible(not collapsed and self.engine.cfg.window["preview"])
        # la ventana se encoge o crece hacia abajo; la línea queda donde estaba
        self.adjustSize()

    def refresh(self) -> None:
        # como KRunner: sin texto, solo la línea de búsqueda
        if not self.line.text().strip():
            self.results = []
            self.list.clear()
            self.preview.clear()
            self.collapse(True)
            return
        self.collapse(False)
        try:
            results = self.engine.match(query_for(self.line.text()))
        except Exception as e:  # never leave the window empty without a reason
            results = [Result("", str(e) or type(e).__name__, "dialog-error", 0, 0.0,
                              {"subtext": "error", "actions": []})]
        # como KRunner: primero la categoría, luego la relevancia
        self.results = sorted(results, key=lambda r: (-r.category, -r.relevance))
        self.list.setUpdatesEnabled(False)  # one repaint, not one per row
        self.list.clear()
        for row, result in enumerate(self.results):
            item = QListWidgetItem()
            item.setData(ROW_ROLE, row)
            item.setToolTip(plain_title(result))
            self.list.addItem(item)
        self.list.setUpdatesEnabled(True)
        if self.results:
            self.list.setCurrentRow(0)
        else:
            self.preview.setPlainText("No abbreviation matches.")

    def show_preview(self, row: int) -> None:
        result = self.result_at(row)
        if result is None:
            self.preview.clear()
            return
        bare = result.id.removeprefix(PASTE_ID)
        text = self.engine.shown.get(bare)
        if text is not None:
            self.preview.setPlainText(split_cursor(text)[0])
            return
        # sin expansión (las que preguntan o tardan): se muestra la plantilla
        abbr = self.engine.cfg.abbrs.get(bare.split("\x1f", 1)[0].lower())
        if abbr and "\x1f" in bare:
            self.preview.setPlainText(f"Template:\n{abbr['text']}")
        else:
            self.preview.setPlainText(result.props.get("subtext", result.title))

    def activate(self, row: int | None = None, paste: bool = False, action: str = "") -> None:
        """Run a result (the selected one if row is None), after hiding the window."""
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
        self.hide()  # the previous window gets the focus back before pasting
        try:
            self.engine.run(match_id, action)
        except Exception as e:
            notify("py-abbr failed", str(e), "dialog-error")

    def open_settings(self) -> None:
        """Close the window and open the settings dialog (Ctrl+,)."""
        self.hide()
        open_settings()

    def eventFilter(self, obj, event):
        if obj is not self.line or event.type() != QEvent.Type.KeyPress:
            return super().eventFilter(obj, event)
        key, K = event.key(), Qt.Key
        if key in (K.Key_Return, K.Key_Enter):
            if self.timer.isActive():  # the last keys are not searched yet
                self.timer.stop()
                self.refresh()
            self.activate(paste=bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))
            return True
        if key == K.Key_Escape:
            self.hide()
            return True
        moves = {K.Key_Down: 1, K.Key_Up: -1, K.Key_PageDown: PAGE, K.Key_PageUp: -PAGE}
        if key in moves and self.results:
            row = self.list.currentRow() + moves[key]
            self.list.setCurrentRow(max(0, min(len(self.results) - 1, row)))
            return True
        return super().eventFilter(obj, event)


# colores propios para "light" y "dark": pedirle el esquema a Qt (setColorScheme) es solo un
# deseo, que el tema de la plataforma puede no atender
SCHEMES = {
    "dark": {"Window": "#26292d", "WindowText": "#ececec", "Base": "#1e2124",
             "AlternateBase": "#2b2f33", "Text": "#ececec", "Button": "#30343a",
             "ButtonText": "#ececec", "Highlight": "#3b78c4", "HighlightedText": "#ffffff",
             "PlaceholderText": "#9aa1a8", "Mid": "#4a4f55", "ToolTipBase": "#30343a",
             "ToolTipText": "#ececec", "disabled": "#7a8087"},
    "light": {"Window": "#f2f3f4", "WindowText": "#202326", "Base": "#ffffff",
              "AlternateBase": "#f6f7f8", "Text": "#202326", "Button": "#f8f9fa",
              "ButtonText": "#202326", "Highlight": "#3b78c4", "HighlightedText": "#ffffff",
              "PlaceholderText": "#6b737b", "Mid": "#c4c9ce", "ToolTipBase": "#ffffe0",
              "ToolTipText": "#202326", "disabled": "#9ea4aa"},
}


def scheme_palette(scheme: str) -> QPalette:
    """The palette of the window: the application's, or a light or dark one of its own."""
    palette = QPalette(QApplication.palette())
    colors = SCHEMES.get(scheme)
    if colors is None:  # "system"
        return palette
    for name, color in colors.items():
        if name != "disabled":
            palette.setColor(getattr(QPalette.ColorRole, name), QColor(color))
    # el texto apagado (la línea de teclas, por ejemplo)
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text,
                 QPalette.ColorRole.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(colors["disabled"]))
    return palette


def sync_tray(window: Launcher) -> None:
    """Apply [window] again, and show or remove the tray icon as tray_icon says."""
    window.engine.cfg.reload_if_changed()
    window.apply_settings()
    wanted = window.engine.cfg.window["tray_icon"] and QSystemTrayIcon.isSystemTrayAvailable()
    if wanted and window.tray is None:
        window.tray = make_tray(window)
    elif not wanted and window.tray is not None:
        window.tray.hide()
        window.tray.deleteLater()
        window.tray = None


def watch_config(window: Launcher) -> QFileSystemWatcher:
    """Follow the configuration file, so the settings dialog acts at once."""
    watcher = QFileSystemWatcher(window)
    path = str(window.engine.cfg.path)

    def changed(_=None):
        # el diálogo guarda con os.replace: el archivo es otro, hay que vigilarlo de nuevo
        if path not in watcher.files() and os.path.exists(path):
            watcher.addPath(path)
        sync_tray(window)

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
    for icon, text, slot in (
        ("edit-find", "Open", lambda: window.popup()),
        (None, None, None),
        ("configure", f"Settings…\t{SETTINGS_KEYS}", window.open_settings),
        ("help-contents", "Help", lambda: run_builtin(cfg, "help")),
        ("view-list-details", "py-abbr List", lambda: run_builtin(cfg, "list")),
        (None, None, None),
        ("application-exit", "Quit", QApplication.quit),
    ):
        if text is None:
            menu.addSeparator()
        else:
            menu.addAction(QIcon.fromTheme(icon), text).triggered.connect(lambda _=False, s=slot: s())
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
    def Toggle(self, token: str):
        self.window.toggle(str(token))

    @dbus.service.method(APP_SERVICE)
    def Quit(self):
        QApplication.quit()

    @dbus.service.method(APP_SERVICE, in_signature="s")
    def ReportWindow(self, ids: str):
        """Called back by the KWin script with "resourceClass|desktopFileName"."""
        self.window.engine.report_window(str(ids))


def run(hidden: bool, show: bool, token: str) -> None:
    """Start the app: own the D-Bus name, build the window, run Qt's loop."""
    threads_init()  # pasting talks to the portal from a thread
    DBusGMainLoop(set_as_default=True)  # Qt's event loop on Linux runs GLib's
    try:
        name = dbus.service.BusName(APP_SERVICE, dbus.SessionBus(), do_not_queue=True)
    except dbus.exceptions.NameExistsException:
        # otro arrancó al mismo tiempo: se le pasa la orden a ese
        if not hidden:
            call_running("Show" if show else "Toggle", token)
        return

    ensure_config()
    # un arranque con la sesión hecho por krunner-abbr apunta al archivo de antes
    if autostart_enabled() and "krunner_abbr" in AUTOSTART.read_text():
        set_autostart(True)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("py-abbr")
    app.setDesktopFileName(APP_ID)
    app.setQuitOnLastWindowClosed(False)  # it lives on, hidden
    QGuiApplication.setWindowIcon(app_icon())

    engine = Engine(AppConfig(CONFIG_FILE), Usage(), APP_SERVICE, APP_PATH)
    window = Launcher(engine)
    sync_tray(window)  # the tray icon, if the settings want it
    window.watcher = watch_config(window)
    AppBus(name, window)
    # escondida, se abre con la combinación de teclas (o con el icono, si lo hay)
    if not hidden:
        window.popup(token)
    sys.exit(app.exec())

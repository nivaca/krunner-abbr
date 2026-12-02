# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""El idioma de la interfaz: inglés (el de las fuentes) o español.

tr() traduce un texto inglés al idioma elegido; si no hay traducción, lo deja como está.
El idioma sale de [settings] language: "auto" (el del sistema: español si LANGUAGE,
LC_ALL, LC_MESSAGES o LANG empiezan por "es"), "en" o "es". Lo fija la configuración cada
vez que se lee (set_language), así que el runner, la ventana y el diálogo lo siguen.

Las ventanas se traducen después de armadas (translate_widgets): cada etiqueta, botón,
pestaña, campo y menú cuyo texto está en ES. Los textos que se arman con datos (avisos,
mensajes, resultados) llaman a tr() con su plantilla y luego se completan con format().
Las páginas de ayuda y de la lista, el README y la línea de comandos siguen en inglés.
"""

import os

LANGUAGES = ("auto", "en", "es")
LANGUAGE_NAMES = {"auto": "Automatic (as the system)", "en": "English", "es": "Español"}
_language = "en"


def system_language() -> str:
    """"es" if the environment asks for Spanish, else "en"."""
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(name, "")
        if value:
            return "es" if value.lower().startswith("es") else "en"
    return "en"


def set_language(name: str) -> str:
    """Use the language name ("auto", "en" or "es"); returns the one in use."""
    global _language
    _language = system_language() if name not in ("en", "es") else name
    return _language


def language() -> str:
    return _language


def tr(text: str) -> str:
    """text in the language in use (the English text when there is no translation).

    In a menu item "Text\tshortcut" only the part before the tab is translated.
    """
    if _language != "es":
        return text
    if "\t" in text:
        head, _, tail = text.partition("\t")
        return ES.get(head, head) + "\t" + tail
    return ES.get(text, text)


def translate_widgets(root) -> None:
    """Translate every text of root and its children that ES knows (Spanish only)."""
    if _language != "es":
        return
    from py_abbr_qt.QtWidgets import (QAbstractButton, QAbstractSpinBox, QComboBox, QGroupBox,
                                      QLabel, QLineEdit, QMenu, QPlainTextEdit, QTabWidget,
                                      QWidget)

    def each(widget):
        # cada clase guarda su texto en otro sitio
        if widget.toolTip():
            widget.setToolTip(tr(widget.toolTip()))
        if isinstance(widget, QLabel):
            widget.setText(tr(widget.text()))
        elif isinstance(widget, QAbstractButton):
            widget.setText(tr(widget.text()))
        elif isinstance(widget, (QLineEdit, QPlainTextEdit)):
            widget.setPlaceholderText(tr(widget.placeholderText()))
        elif isinstance(widget, QGroupBox):
            widget.setTitle(tr(widget.title()))
        elif isinstance(widget, QTabWidget):
            for i in range(widget.count()):
                widget.setTabText(i, tr(widget.tabText(i)))
        elif isinstance(widget, QComboBox):
            for i in range(widget.count()):
                widget.setItemText(i, tr(widget.itemText(i)))
        elif isinstance(widget, QMenu):
            for action in widget.actions():
                action.setText(tr(action.text()))
        if isinstance(widget, QAbstractSpinBox):
            if hasattr(widget, "setSuffix"):
                widget.setSuffix(tr(widget.suffix()))
            widget.setSpecialValueText(tr(widget.specialValueText()))
        # solo QPushButton y QToolButton tienen menú
        menu = getattr(widget, "menu", None)
        if isinstance(widget, QAbstractButton) and callable(menu) and menu() is not None:
            each(menu())

    if isinstance(root, QWidget):
        root.setWindowTitle(tr(root.windowTitle()))
        each(root)
        for child in root.findChildren(QWidget):
            each(child)


def install_qt_translations(app) -> None:
    """Qt's own texts (OK, Cancel, Yes…) in Spanish, if its translations are installed."""
    if _language != "es":
        return
    from py_abbr_qt.QtCore import QLibraryInfo, QLocale, QTranslator

    translator = QTranslator(app)
    folders = [QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath),
               "/usr/share/qt6/translations"]
    for folder in folders:
        if translator.load(QLocale(QLocale.Language.Spanish), "qtbase", "_", folder):
            app.installTranslator(translator)
            app.qt_translator = translator  # keep it alive
            return


# ------------------------------------------------------------------ Spanish
ES = {
    # ---- the window
    "copies": "copia", "pastes": "pega", "copies and stays": "copia y sigue",
    "template": "plantilla", "edit": "editar", "new": "nueva", "settings": "configuración",
    "Esc closes": "Esc cierra",
    "Copy": "Copiar", "Copy and keep the window open": "Copiar y dejar la ventana abierta",
    "Copy, close and paste": "Copiar, cerrar y pegar", "Copy the template": "Copiar la plantilla",
    "Edit the abbreviation": "Editar la abreviatura",
    "Copied: {}": "Copiado: {}",
    "No abbreviation matches.": "Ninguna abreviatura coincide.",
    "No abbreviation matches": "Ninguna abreviatura coincide",
    "in the text": "en el texto",
    "Running…": "Ejecutando…",
    "earlier searches": "búsquedas anteriores",
    "nothing else matches": "nada más coincide",
    "Offer it when nothing matches, with what was typed":
        "Ofrecerla cuando nada coincide, con lo escrito",
    "When a search finds nothing, this abbreviation is offered with all that was typed as its "
    "text (its argument or {input}): a web search, a dictionary, Claude. Only for "
    "abbreviations that take a text.":
        "Cuando una búsqueda no encuentra nada, se ofrece esta abreviatura con todo lo escrito "
        "como su texto (su argumento o {input}): una búsqueda en la web, un diccionario, "
        "Claude. Solo para abreviaturas que toman un texto.",
    "true: offered when nothing matches, with all that was typed as its text (its argument "
    "or {input}). For a web search, a dictionary, Claude.":
        "true: se ofrece cuando nada coincide, con todo lo escrito como su texto (su "
        "argumento o {input}). Para una búsqueda en la web, un diccionario, Claude.",
    "A soft shadow around the window, and a fade when it opens and closes.":
        "Una sombra suave alrededor de la ventana, y un fundido al abrirse y al cerrarse.",
    "A shadow": "Una sombra", "Animation:": "Animación:",
    "Fade in when it opens, and out when it closes":
        "Aparecer y desaparecer con un fundido",
    "Abbreviation, filter or command (help)": "Abreviatura, filtro u orden (help)",
    "Fewer letters, Tab to complete, # for the groups, or help for everything":
        "Menos letras, Tab para completar, # para los grupos, o help para verlo todo",
    "asks, then copies": "pregunta y copia", "opens": "abre", "asks Claude": "le pregunta a Claude",
    "runs and copies": "ejecuta y copia", "all keys": "todas las teclas",
    "fewer keys": "menos teclas",
    "Template:": "Plantilla:",
    "py-abbr failed": "py-abbr falló",
    "Open": "Abrir", "Settings…": "Configuración…", "Help": "Ayuda",
    "py-abbr List": "Lista de py-abbr", "Quit": "Salir",
    # ---- results (KRunner and the window)
    "py-abbr Settings": "Configuración de py-abbr",
    "Open the settings dialog": "Abrir el diálogo de configuración",
    "py-abbr Help": "Ayuda de py-abbr",
    "Open the reference: placeholders, filters, quote styles":
        "Abrir la referencia: marcadores, filtros, estilos de comillas",
    "Open a table of every abbreviation and its expansion":
        "Abrir una tabla con cada abreviatura y su expansión",
    "Could not build the {} page": "No se pudo hacer la página {}",
    "press Enter, then fill in the prompt": "Intro, y luego responder la pregunta",
    "press Enter to open": "Intro para abrir",
    "press Enter to run and copy": "Intro para calcular y copiar",
    "last: {}": "la última vez: {}",
    "matches the clipboard": "coincide con el portapapeles",
    "copy to clipboard": "copiar al portapapeles",
    "open": "abrir",
    "Enter opens it": "Intro lo abre",
    "abbreviation error": "error en la abreviatura",
    "Enter pastes": "Intro pega",
    "Type some text after “case”, or copy some first":
        "Escriba un texto después de «case», o copie uno antes",
    "every case style of the text": "el texto en cada estilo de mayúsculas",
    "Change case": "Mayúsculas y minúsculas",
    "from clipboard": "del portapapeles",
    "|filter|filter(args) [text]; without text, the clipboard":
        "|filtro|filtro(args) [texto]; sin texto, el portapapeles",
    "Filters": "Filtros",
    "Type some text after the filters, or copy some first":
        "Escriba un texto después de los filtros, o copie uno antes",
    "Press Enter to run the shell command": "Intro para correr la orden de la terminal",
    "(empty)": "(vacío)",
    "current clipboard": "portapapeles actual",
    "{} lines": "{} líneas",
    "Clipboard history": "Historial del portapapeles",
    "pinned": "fijada", "selection": "selección",
    "pin": "fijar", "delete": "borrar", "Pin or unpin": "Fijar o soltar",
    "Delete from the history": "Borrar del historial",
    "Pinned": "Fijada", "Unpinned": "Suelta",
    # Clipboard tab
    "Clipboard": "Portapapeles", "History:": "Historial:", "py-abbr's own": "El de py-abbr",
    "Klipper's (Plasma)": "El de Klipper (Plasma)",
    "With py-abbr's own history, the window (which must be running: start it with the "
    "session) keeps what you copy, and <code>clip …</code> lists it in the window and in "
    "KRunner. Turn Klipper off then (in the system tray settings), so that only one program "
    "keeps the clipboard.":
        "Con el historial de py-abbr, la ventana (que debe estar corriendo: iníciela con la "
        "sesión) guarda lo que se copia, y <code>clip …</code> lo lista en la ventana y en "
        "KRunner. Desactive entonces Klipper (en la configuración de la bandeja), para que un "
        "solo programa guarde el portapapeles.",
    "Keep:": "Guardar:", " entries": " entradas", "At most:": "Como máximo:",
    "The pinned entries are always kept. Bigger copies are not kept.":
        "Las entradas fijadas se guardan siempre. Lo copiado más grande no se guarda.",
    "Keep pictures too": "Guardar también imágenes", "Pictures:": "Imágenes:",
    "Put the last entry back when the clipboard empties":
        "Devolver la última entrada cuando el portapapeles se vacía",
    "Contents:": "Contenido:",
    "When the program that copied something closes, the clipboard empties; with this, "
    "py-abbr puts back what you copied last.":
        "Cuando se cierra el programa que copió algo, el portapapeles se vacía; con esto, "
        "py-abbr devuelve lo último que se copió.",
    "Keep also what is only selected": "Guardar también lo que solo se selecciona",
    "Selection:": "Selección:", "Not from:": "Menos de:",
    "e.g. org.keepassxc.KeePassXC": "p. ej. org.keepassxc.KeePassXC",
    "Programs (their window class or desktop file name, comma-separated) whose copies are "
    "not kept. What a password manager marks as secret is never kept.":
        "Programas (su clase de ventana o el nombre de su archivo .desktop, separados por "
        "comas) cuyas copias no se guardan. Lo que un gestor de contraseñas marca como "
        "secreto no se guarda nunca.",
    "Clear History": "Vaciar el historial",
    "Delete the clipboard history? The pinned entries stay.":
        "¿Borrar el historial del portapapeles? Las entradas fijadas se quedan.",
    "Pin (history)": "Fijar (historial)", "Delete (history)": "Borrar (historial)",
    "the letters of “{}”": "las letras de «{}»", "Fuzzy:": "Aproximada:",
    "Also find names with the letters in order (mcrns: macrons)":
        "Encontrar también nombres con las letras en orden (mcrns: macrons)",
    # Look tab
    "Look": "Apariencia", "List:": "Lista:", "Show:": "Mostrar:", "Frame:": "Marco:",
    "Opacity:": "Opacidad:", " lines": " líneas", "Monospace": "Monoespaciada",
    "Compact: one line per result": "Compacta: una línea por resultado",
    "Normal: two lines": "Normal: dos líneas",
    "Roomy: two lines, more space": "Holgada: dos líneas, con más espacio",
    "The numbers of Alt+1…9": "Los números de Alt+1…9", "The icons": "Los iconos",
    "Every other row shaded": "Filas alternas sombreadas",
    " days": " días", "Never": "Nunca", "Forget after:": "Olvidar tras:",
    "After pasting, put back what was on the clipboard":
        "Después de pegar, devolver lo que había en el portapapeles",
    "Pasting:": "Al pegar:", "Not if it matches:": "No si coincide con:", "Only in:": "Solo en:",
    "Regular expressions, one per line: a copied text that matches one of them is not kept "
    "(one-time codes, card numbers).":
        "Expresiones regulares, una por línea: un texto copiado que coincida con alguna no se "
        "guarda (códigos de un solo uso, números de tarjeta).",
    "optional programs, e.g. kate org.kde.kile": "programas opcionales, p. ej. kate org.kde.kile",
    "Shortcut:": "Atajo:", "Shortcut": "Atajo", "Clear": "Borrar",
    "This result can't be dragged: press Enter":
        "Este resultado no se puede arrastrar: pulse Intro",
    "Pause History": "Pausar el historial", "Resume History": "Reanudar el historial",
    "For 5 Minutes": "Durante 5 minutos", "For an Hour": "Durante una hora",
    "Until I Resume It": "Hasta que lo reanude", "history paused": "historial en pausa",
    "Only a text can be an abbreviation": "Solo un texto puede ser una abreviatura",
    "#{} in the history": "n.º {} del historial",
    "copied just now": "copiado hace un momento", "copied {} min ago": "copiado hace {} min",
    "copied {} h ago": "copiado hace {} h", "copied yesterday": "copiado ayer",
    "copied {} days ago": "copiado hace {} días", "{} in {}": "{} en {}",
    "Recent Copies": "Copias recientes", "Characters": "Caracteres",
    "How many:": "Cuántas:",
    "By group": "Por grupo", "As in the file": "Como en el archivo", "By name": "Por nombre",
    "Newest first": "Las más nuevas primero", "Most used": "Las más usadas",
    "Last used": "Usadas por última vez",
    "The order of the list (the file keeps its own)":
        "El orden de la lista (el archivo guarda el suyo)",
    "Suggest for the Examples…": "Proponer para los ejemplos…",
    "Suggest for the Examples": "Proponer para los ejemplos",
    "This abbreviation can go to the examples that py-abbr brings, for everyone. Your "
    "browser will open a new issue on GitHub with the text below; nothing is sent until "
    "you submit it there. Remove anything personal first.":
        "Esta abreviatura puede ir a los ejemplos que trae py-abbr, para todos. El navegador "
        "abrirá una incidencia nueva en GitHub con el texto de abajo; nada se envía hasta "
        "que usted la mande allí. Quite antes lo que sea personal.",
    "Open on GitHub": "Abrir en GitHub", "Is this personal? {}": "¿Es personal? {}",
    "an email address": "una dirección de correo",
    "a phone number or a long number": "un teléfono o un número largo",
    "Offer the fixed abbreviations in fcitx5's Quick Phrase":
        "Ofrecer las abreviaturas fijas en la Frase rápida de fcitx5",
    "Where you write with fcitx5, its Quick Phrase key (Super+` or Super+;) and the name "
    "write the abbreviation. The fixed ones are in a file; the others (dates, clipboard, "
    "commands) need fcitx5-lua and the window app running. Typed text goes after a colon: "
    "<code>tr:hello</code>.":
        "Donde se escriba con fcitx5, la tecla de la Frase rápida (Super+` o Super+;) y el "
        "nombre escriben la abreviatura. Las fijas van en un archivo; las demás (fechas, "
        "portapapeles, órdenes) piden fcitx5-lua y la ventana en marcha. El texto escrito "
        "va tras dos puntos: <code>tr:hello</code>.",
    "fcitx5's Quick Phrase": "La Frase rápida de fcitx5",
    "The fixed abbreviations are there. For the others (dates, clipboard, commands), "
    "install fcitx5-lua and restart fcitx5.":
        "Las abreviaturas fijas ya están. Para las demás (fechas, portapapeles, órdenes), "
        "instale fcitx5-lua y reinicie fcitx5.",
    "Restart fcitx5 once (log out and in, or run fcitx5 -rd), so it loads py-abbr's "
    "add-on: then all the abbreviations are there.":
        "Reinicie fcitx5 una vez (salga de la sesión y vuelva a entrar, o corra fcitx5 -rd) "
        "para que cargue el complemento de py-abbr: entonces estarán todas las "
        "abreviaturas.",
    "Type the name of a character after “char”: alpha, e acute, em dash…":
        "Escriba el nombre de un carácter después de «char», en inglés: alpha, e acute, "
        "em dash…",
    "No character has that name": "Ningún carácter tiene ese nombre",
    "Emoji": "Emojis",
    "Type a word after “emoji”: star, heart, smile, flag…":
        "Escriba una palabra después de «emoji»: estrella, corazón, sonrisa, bandera…",
    "No emoji has that name": "Ningún emoji tiene ese nombre",
    "names and keywords of Unicode (CLDR)": "nombres y palabras clave de Unicode (CLDR)",
    "Emoji languages:": "Idiomas de los emojis:",
    "<code>emoji star</code> searches the names and keywords of the emoji in English and in "
    "the language of the interface; these languages (comma-separated codes, like es or fr) "
    "too. The names come from Unicode (CLDR).":
        "<code>emoji star</code> busca en los nombres y las palabras clave de los emojis en "
        "inglés y en el idioma de la interfaz; también en estos idiomas (códigos separados "
        "por comas, como es o fr). Los nombres vienen de Unicode (CLDR).",
    "e.g. es, fr": "p. ej. es, fr",
    "Unicode names, in English; or a code: U+00E9":
        "Los nombres de Unicode, en inglés; o un código: U+00E9",
    "Selection and clipboard in step: what is selected is copied, and what is copied is "
    "selected": "Selección y portapapeles a la par: lo seleccionado se copia, y lo copiado "
    "queda seleccionado",
    "Backups:": "Copias:",
    "Save to a File…": "Guardar en un archivo…", "Load from a File…": "Cargar de un archivo…",
    "Save to a File": "Guardar en un archivo", "Load from a File": "Cargar de un archivo",
    "TOML files (*.toml)": "Archivos TOML (*.toml)",
    "Restore…": "Restaurar…",
    "Restore: every save keeps a dated copy of the file (the last 20); restoring one loads it "
    "here. Save to a File: the settings and the abbreviations, as they are here now, in a file "
    "of your choice (to keep, or for another computer). Load from a File asks whether to take "
    "everything, only the settings or only the abbreviations. What is loaded is written only "
    "when you save; the global shortcuts and the autostart are not in the files.":
        "Restaurar: cada vez que se guarda queda una copia del archivo con fecha (las últimas "
        "20); al restaurar una, se carga aquí. Guardar en un archivo: los ajustes y las "
        "abreviaturas, tal como están aquí ahora, en el archivo que elija (para conservarlo, o "
        "para otro equipo). Cargar de un archivo pregunta si tomar todo, solo los ajustes o "
        "solo las abreviaturas. Lo que se carga se escribe solo al guardar; los atajos globales "
        "y el arranque con la sesión no van en los archivos.",
    "What should be taken from {}? ({} abbreviations)":
        "¿Qué se toma de {}? ({} abreviaturas)",
    "Everything": "Todo", "Only the Settings": "Solo los ajustes",
    "Only the Abbreviations": "Solo las abreviaturas",
    "Every save keeps a dated copy of the file (the last 20). Restoring one loads it here; "
    "it is written only when you save.":
        "Cada guardado deja una copia del archivo con su fecha (las últimas 20). Restaurar "
        "una la carga aquí; se escribe solo al guardar.",
    "Restore a Backup": "Restaurar una copia de seguridad",
    "There are no backups yet.": "Todavía no hay copias de seguridad.",
    "{} ({} abbreviations)": "{} ({} abreviaturas)",
    "Load the file as it was on:": "Cargar el archivo como estaba el:",
    "pastes plain": "pega sin formato", "Paste as plain text": "Pegar sin formato",
    "Edit the entry": "Editar la entrada", "Edit the Entry": "Editar la entrada",
    "Copied {} entries": "Copiadas {} entradas", "Text:": "Texto:", "Note:": "Nota:",
    "a note, also found by clip": "una nota, que clip también encuentra",
    # first steps
    "Welcome to py-abbr": "Bienvenido a py-abbr", "First Steps…": "Primeros pasos…",
    "<p>py-abbr expands abbreviations. In its window, write the name of one (try "
    "<code>isod</code>, today's date) and press Enter: the result is copied. Ctrl+Enter "
    "pastes it where you were writing.</p><p>Write <code>help</code> in the window for "
    "everything else. Three things to set now, if you want:</p>":
        "<p>py-abbr expande abreviaturas. En su ventana, escriba el nombre de una (pruebe "
        "<code>isod</code>, la fecha de hoy) y pulse Intro: el resultado queda copiado. "
        "Ctrl+Intro lo pega donde estaba escribiendo.</p><p>Escriba <code>help</code> en "
        "la ventana para todo lo demás. Tres cosas que puede dejar listas ya:</p>",
    "Press the keys that will open the window.": "Pulse las teclas que abrirán la ventana.",
    "Start py-abbr with the session": "Arrancar py-abbr con la sesión",
    "Keep the clipboard history in py-abbr, in place of Klipper (Meta+V opens it)":
        "Guardar el historial del portapapeles en py-abbr, en lugar de Klipper (Meta+V lo "
        "abre)",
    "Clipboard:": "Portapapeles:", "Done": "Hecho", "Skip": "Omitir",
    "{} is already used by {}. Choose another key, or free it in System Settings, Shortcuts.":
        "{} ya lo usa {}. Elija otra tecla, o libérela en Preferencias del sistema, Atajos.",
    "The name of each group above its abbreviations":
        "El nombre de cada grupo encima de sus abreviaturas",
    "The line of keys at the bottom": "La línea de teclas de abajo",
    "The font of the window": "La fuente de la ventana",
    "The font is for plain text; formatted text (Markdown, HTML) uses the font of the "
    "window.": "La fuente es para el texto simple; el texto con formato (Markdown, HTML) "
               "usa la de la ventana.",
    "Round corners": "Esquinas redondeadas", "A thin border": "Un borde fino",
    "Klipper keeps the clipboard too": "Klipper también guarda el portapapeles",
    "To let py-abbr's history replace it (and open it with Meta+V), run: "
    "py-abbr app --replace-klipper":
        "Para que el historial de py-abbr lo reemplace (y se abra con Meta+V), ejecute: "
        "py-abbr app --replace-klipper",
    "No clipboard history matches": "Nada del historial coincide",
    "The clipboard history is empty": "El historial del portapapeles está vacío",
    "via alias {}": "por el alias {}",
    "similar to “{}”": "parecida a «{}»",
    "keyword “{}”": "palabra «{}»",
    "found in the description": "hallada en la descripción",
    "Copy the template instead of the expansion": "Copiar la plantilla en vez de la expansión",
    "Edit this abbreviation": "Editar esta abreviatura",
    # notifications
    "Copied “{}”": "Copiado «{}»",
    "Pasted “{}”": "Pegado «{}»",
    "Copied the template of “{}”": "Copiada la plantilla de «{}»",
    "“{}” failed": "«{}» falló",
    "Copied, but could not paste": "Copiado, pero no se pudo pegar",
    "“{}” produced no output": "«{}» no dio ningún resultado",
    "Nothing was copied.": "No se copió nada.",
    # ---- themes
    "As the system": "Como el sistema", "Solarized Light": "Solarized claro",
    "Solarized Dark": "Solarized oscuro", "Sepia": "Sepia", "High contrast": "Alto contraste",
    # ---- the settings dialog: tabs and buttons
    "General": "General", "Abbreviations": "Abreviaturas", "Window": "Ventana",
    "Keys": "Teclas", "Open Config File": "Abrir el archivo de configuración",
    "Add": "Añadir", "Duplicate": "Duplicar", "Remove": "Quitar", "Undo": "Deshacer",
    "Insert Placeholder": "Insertar marcador", "Run Now": "Probar ahora",
    "Usual Keys": "Teclas de siempre",
    # General
    "Language:": "Idioma:",
    "Automatic (as the system)": "Automático (como el sistema)",
    "The language of the window, of this dialog, of the results and of the notifications. "
    "The help and list pages are in English.":
        "El idioma de la ventana, de este diálogo, de los resultados y de las notificaciones. "
        "Las páginas de ayuda y de la lista están en inglés.",
    "Off (exact matches only)": "No (solo nombres exactos)",
    " characters": " letras",
    "Suggest partial matches after:": "Sugerir coincidencias parciales desde:",
    "Also offer abbreviations that start with what you typed (e.g. <code>tm</code> suggests "
    "<code>tmrw</code>), ranked below exact matches.":
        "Ofrecer también las abreviaturas que empiezan por lo escrito (por ejemplo, "
        "<code>tm</code> sugiere <code>tmrw</code>), después de las exactas.",
    "Shell command timeout:": "Tiempo de las órdenes de la terminal:",
    "Maximum run time for <code>{cmd:…}</code> placeholders. Commands run on every keystroke "
    "that matches, so keep them fast.":
        "Tiempo máximo de los marcadores <code>{cmd:…}</code>. Las órdenes corren con cada "
        "tecla que coincide, así que conviene que sean rápidas.",
    "Show a notification after copying": "Mostrar una notificación después de copiar",
    "Notifications:": "Notificaciones:",
    "Abbreviations computed on Enter, and errors, always notify, since their result isn't "
    "shown in KRunner or in the window.":
        "Las abreviaturas que se calculan con Intro, y los errores, avisan siempre, porque su "
        "resultado no se ve en KRunner ni en la ventana.",
    "Rank abbreviations you use often and recently higher":
        "Poner primero las abreviaturas usadas a menudo y hace poco",
    "Ranking:": "Orden:",
    "e.g. LaTeX, Symbols": "p. ej. LaTeX, Símbolos",
    "Disabled groups:": "Grupos desactivados:",
    "Abbreviations in these groups (comma-separated) are not offered in KRunner nor in the "
    "window; other abbreviations can still include them with <code>{abbr:name}</code>.":
        "Las abreviaturas de estos grupos (separados por comas) no se ofrecen en KRunner ni "
        "en la ventana; otras abreviaturas pueden incluirlas con <code>{abbr:nombre}</code>.",
    # KRunner
    "(none — react to any input)": "(ninguna: responder a todo lo escrito)",
    "Trigger keyword:": "Palabra clave:",
    "Only for KRunner: handle the queries that start with this keyword, e.g. <code>ex "
    "isod</code>. A word keyword must be followed by a space; a symbol such as "
    "<code>;</code> need not be. The keyword alone lists all abbreviations, and <code>ex "
    "settings</code> opens this dialog. Leave empty to match abbreviations directly. The "
    "window without KRunner needs no keyword.":
        "Solo para KRunner: atender lo que empieza con esta palabra, p. ej. <code>ex "
        "isod</code>. Una palabra va seguida de un espacio; un signo como <code>;</code> no. "
        "La palabra sola lista todas las abreviaturas, y <code>ex settings</code> abre este "
        "diálogo. Vacía, las abreviaturas se buscan directamente. La ventana sin KRunner no "
        "necesita palabra clave.",
    "In KRunner, type: <b><code>{}</code></b>": "En KRunner, escriba: <b><code>{}</code></b>",
    "The trigger keyword cannot contain spaces.": "La palabra clave no puede tener espacios.",
    # Keys
    "The keys of the window without KRunner. Click a field and press the new combination; "
    "the small button that appears at its end clears it, and an empty field is the usual "
    "key. Esc always closes the window, and the arrows move in the list.":
        "Las teclas de la ventana sin KRunner. Haga clic en un campo y pulse la combinación "
        "nueva; el botoncito que aparece al final la borra, y un campo vacío es la tecla de "
        "siempre. Esc siempre cierra la ventana, y las flechas se mueven en la lista.",
    "Copy the result": "Copiar el resultado",
    "Copy and keep the window": "Copiar y dejar la ventana",
    "New abbreviation": "Abreviatura nueva",
    "Open the settings": "Abrir la configuración",
    "“{}” and “{}” have the same key, {}.": "«{}» y «{}» tienen la misma tecla, {}.",
    # Window
    "These options are only for the window without KRunner. It opens with the command "
    "<code>py-abbr app</code> (or <code>py_abbr_app.py</code> in the folder of the "
    "program), and the same command hides it again. The window takes the changes at once, "
    "when you save.":
        "Estas opciones son solo para la ventana sin KRunner. Se abre con la orden "
        "<code>py-abbr app</code> (o <code>py_abbr_app.py</code> en la carpeta del "
        "programa), y la misma orden la vuelve a esconder. La ventana toma los cambios al "
        "instante, al guardar.",
    "Outside Plasma, give the command <code>py-abbr app</code> a shortcut in the keyboard "
    "settings of your desktop.":
        "Fuera de Plasma, asigne un atajo a la orden <code>py-abbr app</code> en la "
        "configuración del teclado del escritorio.",
    "Outside Plasma, give the command <code>py-abbr app --clip</code> a shortcut in the "
    "keyboard settings of your desktop.":
        "Fuera de Plasma, asigne un atajo a la orden <code>py-abbr app --clip</code> en la "
        "configuración del teclado del escritorio.",
    "The font of the system": "La letra del sistema",
    "System size": "Tamaño del sistema",
    "Font:": "Letra:",
    "Colors:": "Colores:",
    "The theme of the window, of this dialog and of the questions; the rest of the desktop "
    "stays as it is. Breeze and Breeze Dark are the colors of KDE; the ones called Doom are "
    "themes of Doom Emacs.":
        "El tema de la ventana, de este diálogo y de las preguntas; el resto del escritorio "
        "queda como está. Breeze y Breeze Dark son los colores de KDE; los que se llaman Doom "
        "son temas de Doom Emacs.",
    "Width:": "Ancho:", " results": " resultados", "Height of the list:": "Alto de la lista:",
    "Show the whole result under the list": "Mostrar el resultado entero debajo de la lista",
    "Preview:": "Vista previa:",
    "In the middle of the screen (if not: centred in its upper part)":
        "En el medio de la pantalla (si no: centrada en la parte de arriba)",
    "Position:": "Posición:",
    "Paste after:": "Pegar al cabo de:",
    "When a key pastes, the window closes first, and the paste comes after this time, so "
    "the window where you were has the focus again. Make it longer if the paste goes "
    "nowhere.":
        "Cuando una tecla pega, primero se cierra la ventana, y se pega al cabo de este "
        "tiempo, para que la ventana donde estaba vuelva a tener el foco. Alárguelo si lo "
        "pegado no llega.",
    "Close it when another window gets the focus":
        "Cerrarla cuando otra ventana toma el foco",
    "Focus:": "Foco:",
    "Show the last abbreviations used when it opens":
        "Mostrar las últimas abreviaturas usadas al abrirla",
    "Recent:": "Recientes:",
    "Show its icon in the system tray": "Mostrar su icono en la bandeja del sistema",
    "Tray:": "Bandeja:",
    "Start it with the session, hidden in the tray":
        "Iniciarla con la sesión, escondida en la bandeja",
    "Start:": "Inicio:",
    "Without the tray icon, the shortcut is the only way to open the window. The start with "
    "the session works from the next login.":
        "Sin el icono de la bandeja, el atajo es la única manera de abrir la ventana. El "
        "inicio con la sesión vale desde el próximo ingreso.",
    "Start with the session": "Iniciar con la sesión",
    # Abbreviations tab
    "Filter…": "Filtrar…",
    "optional, shown under the result": "opcional, se ve debajo del resultado",
    "optional words that also find it, e.g. fecha hoy":
        "palabras opcionales que también la encuentran, p. ej. fecha hoy",
    "optional other names, e.g. fh hoy": "otros nombres opcionales, p. ej. fh hoy",
    "optional, e.g. LaTeX; shown as KRunner's category":
        "opcional, p. ej. LaTeX; se ve como categoría en KRunner",
    "Copy (or paste) the expansion": "Copiar (o pegar) la expansión",
    "Open it (a link, file or folder)": "Abrirla (un enlace, archivo o carpeta)",
    "optional regex, e.g. ^https?:// or 10\\.\\d{4,}/":
        "expresión regular opcional, p. ej. ^https?:// o 10\\.\\d{4,}/",
    "When the clipboard matches, typing just the keyword lists this abbreviation first.":
        "Si el portapapeles coincide, la palabra clave sola pone primero esta abreviatura.",
    "Match the case typed: Sig → Capitalized, SIG → UPPERCASE":
        "Seguir las mayúsculas escritas: Sig → Inicial mayúscula, SIG → MAYÚSCULAS",
    "Plain text": "Texto simple", "Markdown → formatted text": "Markdown → texto con formato",
    "HTML → formatted text": "HTML → texto con formato",
    "Formatted abbreviations are copied as rich text (bold, italics, links, lists) for mail, "
    "office and web editors; terminals get the plain text when pasting.":
        "Las abreviaturas con formato se copian como texto enriquecido (negrita, cursiva, "
        "enlaces, listas) para el correo, la ofimática y los editores web; las terminales "
        "reciben el texto simple al pegar.",
    "text typed after the abbreviation": "texto escrito después de la abreviatura",
    "Abbreviation": "Abreviatura", "Abbreviation:": "Abreviatura:",
    "Description:": "Descripción:", "Keywords:": "Palabras:", "Aliases:": "Alias:",
    "Group:": "Grupo:", "Icon:": "Icono:",
    "Compute only when Enter is pressed": "Calcular solo al pulsar Intro",
    "For slow or networked commands: KRunner shows the description instead of a live "
    "preview, and the result is copied (with a notification) when you press Enter. Commands "
    "may then run for up to {} s.":
        "Para órdenes lentas o de red: KRunner muestra la descripción en vez de una vista "
        "previa, y el resultado se copia (con una notificación) al pulsar Intro. Las órdenes "
        "pueden tardar entonces hasta {} s.",
    "Format:": "Formato:", "Enter:": "Intro:", "Suggest when:": "Sugerir cuando:",
    "Expansion:": "Expansión:", "Test argument:": "Argumento de prueba:",
    "No group": "Sin grupo", "(unnamed)": "(sin nombre)",
    "Bring back “{}” (Ctrl+Z in the list)": "Recuperar «{}» (Ctrl+Z en la lista)",
    "Nothing removed to bring back": "Nada quitado que recuperar",
    "Asks for input when Enter is pressed. Click Run Now to test it.":
        "Pregunta al pulsar Intro. Haga clic en Probar ahora para verlo.",
    "Computed when Enter is pressed. Click Run Now to test it.":
        "Se calcula al pulsar Intro. Haga clic en Probar ahora para verlo.",
    "— copied as HTML —": "— se copia como HTML —",
    "Error: {}": "Error: {}",
    # placeholder menu
    "Date (ISO)": "Fecha (ISO)", "Time": "Hora", "Date and time (ISO)": "Fecha y hora (ISO)",
    "Custom date format": "Fecha con otro formato", "Tomorrow": "Mañana",
    "Date in Spanish": "Fecha en español", "Next month": "El mes que viene",
    "Typed argument": "Argumento escrito", "Typed argument with default":
        "Argumento escrito, con valor por omisión",
    "Clipboard contents": "Contenido del portapapeles",
    "Previous clipboard entry": "Entrada anterior del portapapeles",
    "Typed argument, else clipboard": "Argumento escrito, si no el portapapeles",
    "Ask for input (dialog)": "Preguntar un texto (diálogo)",
    "Ask for multi-line text (dialog)": "Preguntar un texto de varias líneas (diálogo)",
    "Choose from a list (dialog)": "Elegir de una lista (diálogo)",
    "Optional section (checkbox)": "Parte opcional (casilla)",
    "Pick a date (dialog)": "Elegir una fecha (diálogo)", "Selected text": "Texto elegido",
    "First / second typed word": "Primera / segunda palabra escrita",
    "Random choice": "Elección al azar", "Calculation": "Cálculo",
    "Cursor position after pasting": "Posición del cursor después de pegar",
    "Another abbreviation": "Otra abreviatura", "Random UUID": "UUID al azar",
    "Environment variable": "Variable de entorno",
    "Shell command output": "Salida de una orden de la terminal",
    "Literal {": "{ literal", "Literal }": "} literal",
    # problems and messages
    "An abbreviation has no name.": "Una abreviatura no tiene nombre.",
    "“{}” contains spaces; abbreviations must be one word.":
        "«{}» tiene espacios; las abreviaturas deben ser una sola palabra.",
    "“{}” is defined twice (names are case-insensitive).":
        "«{}» está dos veces (los nombres no distinguen mayúsculas).",
    "“{}” has an empty expansion.": "«{}» tiene la expansión vacía.",
    "“{}”: the “Suggest when” pattern is not valid: {}":
        "«{}»: la expresión de «Sugerir cuando» no es válida: {}",
    "Cannot read configuration": "No se puede leer la configuración",
    "Cannot save": "No se puede guardar",
    "Unsaved changes": "Cambios sin guardar",
    "Save your changes before closing?": "¿Guardar los cambios antes de cerrar?",
    "Save changes first so the file is up to date?":
        "¿Guardar antes los cambios para que el archivo esté al día?",
    # ---- filters, as the results describe them
    "UPPERCASE": "MAYÚSCULAS", "lowercase": "minúsculas",
    "English Title Case": "Título en Inglés (Title Case)",
    "Spanish title: Cien años de soledad": "Título en español: Cien años de soledad",
    "Sentence case": "Como en una oración", "sWAP cASE": "iNVERTIR mAYÚSCULAS",
    "Capitalize Every Word": "Cada Palabra Con Mayúscula",
    "aLtErNaTiNg cAsE": "mAyÚsCuLaS aLtErNaDaS", "rAnDOm CasE": "mAyÚscUlas Al AZaR",
    "join lines with a space, or join(sep)": "unir las líneas con un espacio, o join(sep)",
    "rejoin words hyphenated across lines": "unir las palabras partidas con guion",
    "collapse runs of spaces": "reducir los espacios seguidos",
    "trim surrounding whitespace": "quitar los espacios de los extremos",
    "replace(old, new)": "replace(viejo, nuevo)",
    "regex substitution: sub(pattern, repl)": "sustitución con expresión regular: sub(patrón, reemplazo)",
    "remove diacritics: café → cafe": "quitar las tildes: café → cafe",
    "url-slug": "texto-para-url",
    "identifier → lowercase words": "identificador → palabras en minúscula",
    "identifier → Start Case, keeping acronyms: parseHTTP → Parse HTTP":
        "identificador → Palabras Con Mayúscula, con las siglas: parseHTTP → Parse HTTP",
    "sort lines: natural order (2 < 10), ignoring case and accents; sort(reverse)":
        "ordenar las líneas: orden natural (2 < 10), sin mayúsculas ni tildes; sort(reverse)",
    'sort a one-line list: sortitems(", ") or sortitems(";", reverse)':
        'ordenar una lista en una línea: sortitems(", ") o sortitems(";", reverse)',
    "drop duplicate lines": "quitar las líneas repetidas",
    "reverse the order of lines": "invertir el orden de las líneas",
    "shuffle lines": "barajar las líneas", "number lines: 1. 2. 3.": "numerar las líneas: 1. 2. 3.",
    "percent-encode": "codificar para URL", "percent-decode": "decodificar de URL",
    "base64-encode": "codificar en base64", "base64-decode": "decodificar de base64",
    "UTF-16 code units → text: \\uD83D\\uDE00 or D83D DE00 → 😀":
        "unidades UTF-16 → texto: \\uD83D\\uDE00 o D83D DE00 → 😀",
    "number → Roman numeral: 2026 → MMXXVI": "número → número romano: 2026 → MMXXVI",
    "Roman numeral → number: xiv → 14": "número romano → número: xiv → 14",
    "remove macrons and breves: ā ă → a": "quitar macrones y breves: ā ă → a",
    "Latin ligatures: æ œ → ae oe": "ligaduras latinas: æ œ → ae oe",
    "normalize Latin: æ → ae, ā ă ë → a a e, v → u, j → i":
        "normalizar el latín: æ → ae, ā ă ë → a a e, v → u, j → i",
    "Latin orthography: v → u": "ortografía latina: v → u",
    "Latin orthography: j → i": "ortografía latina: j → i",
    "escape LaTeX special characters: & % $ # _ { } ~ ^ \\":
        "escapar los caracteres especiales de LaTeX: & % $ # _ { } ~ ^ \\",
    "convert quote styles: quotes(from, to)": "cambiar el estilo de comillas: quotes(de, a)",
    "straight → typographic quotes and apostrophes":
        "rectas → comillas y apóstrofos tipográficos",
    "typographic quotes and guillemets → straight": "comillas tipográficas y angulares → rectas",
    "word, character and line counts": "cuenta de palabras, caracteres y líneas",
    "calculate: 2*(3+4) → 14; round(x, n), abs(x)": "calcular: 2*(3+4) → 14; round(x, n), abs(x)",
    "reformat an ISO date: datefmt(%A %d de %B, es)":
        "dar otro formato a una fecha ISO: datefmt(%A %d de %B, es)",
    "word count": "cuenta de palabras", "character count": "cuenta de caracteres",
    "discard the value, e.g. an {ask} used only by a later {cmd}":
        "descartar el valor, p. ej. un {ask} que solo usa un {cmd} posterior",
    "paste the result into the previous window (KRunner only)":
        "pegar el resultado en la ventana anterior (solo KRunner)",
    "pipe through a shell command: sh(sort -u)": "pasar por una orden de la terminal: sh(sort -u)",
    # preguntarle a Claude (el campo ai y el filtro ai)
    "ask Claude: ai(Reformulate this in better English)":
        "preguntarle a Claude: ai(Reescribe esto en mejor español)",
    "Ask Claude:": "Preguntarle a Claude:",
    "optional, e.g. Reformulate this better in English":
        "opcional, p. ej. Reescribe esto en mejor español",
    "An instruction for Claude. On Enter, the expansion (empty: the text written after the "
    "abbreviation, or else the clipboard) goes to Claude with it, and Claude's answer is "
    "pasted or copied. Nothing is sent while you type.":
        "Una instrucción para Claude. Con Intro, la expansión (si está vacía, el texto "
        "escrito después de la abreviatura, o si no el portapapeles) va a Claude con ella, y "
        "la respuesta se pega o se copia. Mientras se escribe no se manda nada.",
    "Ask Claude with:": "Preguntarle a Claude con:",
    "The claude command (Claude Code)": "La orden claude (Claude Code)",
    "The Anthropic API (needs a key)": "La API de Anthropic (necesita una clave)",
    "Model:": "Modelo:",
    "default": "el predeterminado",
    "Wait for Claude:": "Esperar a Claude:",
    "The claude command uses your Claude Code account, with no key. The API needs "
    "<code>ANTHROPIC_API_KEY</code> or <code>ant auth login</code>, and each request is "
    "paid. Text is sent only when you press Enter.":
        "La orden claude usa su cuenta de Claude Code, sin clave. La API necesita "
        "<code>ANTHROPIC_API_KEY</code> o <code>ant auth login</code>, y cada petición se "
        "paga. El texto se manda solo al pulsar Intro.",
    "Asks Claude when Enter is pressed. Click Run Now to send it and see the answer.":
        "Le pregunta a Claude al pulsar Intro. Haga clic en Probar ahora para mandarlo y "
        "ver la respuesta.",
    "Press Enter to ask Claude": "Intro para preguntarle a Claude",
    "press Enter to ask Claude": "Intro para preguntarle a Claude",
    "Asking Claude…": "Preguntándole a Claude…",
}

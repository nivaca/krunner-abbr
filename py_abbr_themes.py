# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Los temas de color de las ventanas: el del sistema, Breeze, Breeze Dark, Nord y otros.

Cada tema es una paleta entera de Qt, con todos los papeles: así el estilo del escritorio
(Breeze, Fusion…) no completa nada con los colores del tema contrario. Breeze y Breeze Dark
son los esquemas de color de KDE (BreezeLight.colors y BreezeDark.colors, LGPL-2.0-or-later);
Nord, Solarized, Sepia y el de alto contraste vienen de los temas de py-pdftools. Las
fuentes están en docs/THIRD-PARTY.md.

El nombre del tema va en [window] color_scheme. Lo usan la ventana, el diálogo de
configuración y el formulario de las preguntas. Qt se importa solo dentro de las funciones,
para que la configuración pueda leer THEMES sin Qt.
"""

THEMES = ("system", "breeze", "breeze-dark", "nord", "solarized-light", "solarized-dark",
          "sepia", "contrast")
# los nombres en el diálogo, en este orden
THEME_NAMES = {"system": "As the system", "breeze": "Breeze", "breeze-dark": "Breeze Dark",
               "nord": "Nord", "solarized-light": "Solarized Light",
               "solarized-dark": "Solarized Dark", "sepia": "Sepia",
               "contrast": "High contrast"}
DARK_THEMES = {"breeze-dark", "nord", "solarized-dark", "contrast"}
# light y dark eran los valores de la 4.0 y 4.1: hoy son Breeze y Breeze Dark
OLD_NAMES = {"light": "breeze", "dark": "breeze-dark"}

PALETTES = {
    # Breeze, de KDE: [Colors:Window], [Colors:View], [Colors:Button], [Colors:Selection] y
    # [Colors:Tooltip] de BreezeLight.colors; Light, Mid, Dark y Shadow, sombras del botón
    "breeze": {"Window": "#eff0f1", "WindowText": "#232629", "Base": "#ffffff",
               "AlternateBase": "#f7f7f7", "Text": "#232629", "Button": "#fcfcfc",
               "ButtonText": "#232629", "BrightText": "#ffffff", "Highlight": "#3daee9",
               "HighlightedText": "#ffffff", "ToolTipBase": "#f7f7f7", "ToolTipText": "#232629",
               "Link": "#2980b9", "LinkVisited": "#9b59b6", "PlaceholderText": "#707d8a",
               "Light": "#ffffff", "Midlight": "#f7f7f7", "Mid": "#bcc0c4", "Dark": "#9a9ea2",
               "Shadow": "#6e7175"},
    # Breeze Dark, de BreezeDark.colors
    "breeze-dark": {"Window": "#202326", "WindowText": "#fcfcfc", "Base": "#141618",
                    "AlternateBase": "#1d1f22", "Text": "#fcfcfc", "Button": "#292c30",
                    "ButtonText": "#fcfcfc", "BrightText": "#da4453", "Highlight": "#3daee9",
                    "HighlightedText": "#fcfcfc", "ToolTipBase": "#292c30",
                    "ToolTipText": "#fcfcfc", "Link": "#1d99f3", "LinkVisited": "#9b59b6",
                    "PlaceholderText": "#a1a9b1", "Light": "#3a3e43", "Midlight": "#31353a",
                    "Mid": "#26292d", "Dark": "#101214", "Shadow": "#000000"},
    # Nord: gris azulado oscuro, con el azul y el cian de su paleta (nordtheme.com)
    "nord": {"Window": "#2e3440", "WindowText": "#e5e9f0", "Base": "#272b33",
             "AlternateBase": "#2e3440", "Text": "#e5e9f0", "Button": "#3b4252",
             "ButtonText": "#e5e9f0", "BrightText": "#bf616a", "Highlight": "#4c6a91",
             "HighlightedText": "#eceff4", "ToolTipBase": "#3b4252", "ToolTipText": "#e5e9f0",
             "Link": "#88c0d0", "LinkVisited": "#b48ead", "PlaceholderText": "#7b88a1",
             "Light": "#4c566a", "Midlight": "#434c5e", "Mid": "#3b4252", "Dark": "#1f232b",
             "Shadow": "#000000"},
    # Solarized (ethanschoonover.com/solarized); en el claro, el texto un poco más oscuro que
    # el gris original, que se ve poco sobre su crema
    "solarized-light": {"Window": "#eee8d5", "WindowText": "#3c4f56", "Base": "#fdf6e3",
                        "AlternateBase": "#f5efdc", "Text": "#3c4f56", "Button": "#e6dfcb",
                        "ButtonText": "#3c4f56", "BrightText": "#fdf6e3",
                        "Highlight": "#1f6fa8", "HighlightedText": "#fdf6e3",
                        "ToolTipBase": "#fdf6e3", "ToolTipText": "#3c4f56", "Link": "#1f6fa8",
                        "LinkVisited": "#6c71c4", "PlaceholderText": "#8a9696",
                        "Light": "#fdf6e3", "Midlight": "#f5efdc", "Mid": "#c9c2ad",
                        "Dark": "#a8a290", "Shadow": "#7a7564"},
    "solarized-dark": {"Window": "#073642", "WindowText": "#a7b4b4", "Base": "#002b36",
                       "AlternateBase": "#073642", "Text": "#a7b4b4", "Button": "#0b4352",
                       "ButtonText": "#a7b4b4", "BrightText": "#dc322f", "Highlight": "#1f6fa8",
                       "HighlightedText": "#fdf6e3", "ToolTipBase": "#073642",
                       "ToolTipText": "#a7b4b4", "Link": "#2aa198", "LinkVisited": "#6c71c4",
                       "PlaceholderText": "#657b83", "Light": "#2c5a66", "Midlight": "#1b4a55",
                       "Mid": "#073642", "Dark": "#001e26", "Shadow": "#000000"},
    # Sepia: papel cálido y tinta parda
    "sepia": {"Window": "#f1e7d0", "WindowText": "#3b2f20", "Base": "#fbf4e4",
              "AlternateBase": "#f4ead4", "Text": "#3b2f20", "Button": "#e8dcc0",
              "ButtonText": "#3b2f20", "BrightText": "#ffffff", "Highlight": "#9c6b30",
              "HighlightedText": "#ffffff", "ToolTipBase": "#fbf4e4", "ToolTipText": "#3b2f20",
              "Link": "#8a4b0f", "LinkVisited": "#6b3e75", "PlaceholderText": "#8c7b62",
              "Light": "#fffaf0", "Midlight": "#f4ead4", "Mid": "#c4b496", "Dark": "#a39274",
              "Shadow": "#6f604a"},
    # Alto contraste: blanco sobre negro, lo elegido en amarillo con texto negro
    "contrast": {"Window": "#000000", "WindowText": "#ffffff", "Base": "#000000",
                 "AlternateBase": "#1a1a1a", "Text": "#ffffff", "Button": "#000000",
                 "ButtonText": "#ffffff", "BrightText": "#ffff00", "Highlight": "#ffff00",
                 "HighlightedText": "#000000", "ToolTipBase": "#000000", "ToolTipText": "#ffffff",
                 "Link": "#00ffff", "LinkVisited": "#ff80ff", "PlaceholderText": "#c8c8c8",
                 "Light": "#ffffff", "Midlight": "#c8c8c8", "Mid": "#ffffff", "Dark": "#ffffff",
                 "Shadow": "#ffffff"},
}
# the text of what can't be used
DISABLED = {"breeze": "#a0a6ab", "breeze-dark": "#6e7378", "nord": "#6c7790",
            "solarized-light": "#a8a89c", "solarized-dark": "#4f6a72", "sepia": "#ab9c80",
            "contrast": "#9a9a9a"}
# con alto contraste, cada campo lleva un borde blanco, y el que tiene el foco uno amarillo
CONTRAST_STYLE = (
    "QLineEdit, QComboBox, QAbstractSpinBox, QAbstractItemView, QPlainTextEdit "
    "{ border: 1px solid #ffffff; }"
    "QLineEdit:focus, QComboBox:focus, QAbstractSpinBox:focus, QAbstractItemView:focus, "
    "QPlainTextEdit:focus { border: 2px solid #ffff00; }"
    # con una hoja de estilo, la lista toma estos colores de la selección, no los de la paleta
    "QAbstractItemView, QLineEdit, QPlainTextEdit "
    "{ selection-background-color: #ffff00; selection-color: #000000; }"
)

_SYSTEM = None  # the application's palette before any theme: the one of "system"


def normalize(name: str) -> str:
    """A theme of THEMES for name: old names are translated, unknown ones are "system"."""
    name = OLD_NAMES.get(name, name)
    return name if name in THEMES else "system"


def palette(name: str):
    """The palette of the theme name (not "system"), with every role set."""
    from py_abbr_qt.QtGui import QColor, QPalette

    out = QPalette()
    for role, color in PALETTES[name].items():
        out.setColor(getattr(QPalette.ColorRole, role), QColor(color))
    if hasattr(QPalette.ColorRole, "Accent"):  # Qt 6.6 or later
        out.setColor(QPalette.ColorRole.Accent, QColor(PALETTES[name]["Highlight"]))
    off = QColor(DISABLED[name])
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text,
                 QPalette.ColorRole.ButtonText):
        out.setColor(QPalette.ColorGroup.Disabled, role, off)
    out.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Highlight,
                 QColor(PALETTES[name]["Mid"]))
    return out


def apply_theme(app, name: str) -> str:
    """Give app the theme name (all its windows); returns the theme applied."""
    from py_abbr_qt.QtGui import QPalette

    global _SYSTEM
    if _SYSTEM is None:  # la primera vez: lo que el sistema le dio a la aplicación
        _SYSTEM = QPalette(app.palette())
    name = normalize(name)
    app.setPalette(_SYSTEM if name == "system" else palette(name))
    app.setStyleSheet(CONTRAST_STYLE if name == "contrast" else "")
    return name


def contrast(a: str, b: str) -> float:
    """The contrast ratio of WCAG 2 between two colors #rrggbb (1 to 21)."""
    def luminance(color: str) -> float:
        channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    light, dark = sorted((luminance(a), luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)

# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Los temas de color de las ventanas: el del sistema, Breeze, Breeze Dark, Nord y otros.

Cada tema es una paleta entera de Qt, con todos los papeles: así el estilo del escritorio
(Breeze, Fusion…) no completa nada con los colores del tema contrario. Breeze y Breeze Dark
son los esquemas de color de KDE (BreezeLight.colors y BreezeDark.colors, LGPL-2.0-or-later);
Nord, Solarized, Sepia y el de alto contraste vienen de los temas de py-pdftools, y los
«Doom …», de doom-themes, los temas de Doom Emacs (MIT). Las
fuentes están en docs/THIRD-PARTY.md.

El nombre del tema va en [window] color_scheme. Lo usan la ventana, el diálogo de
configuración y el formulario de las preguntas. Qt se importa solo dentro de las funciones,
para que la configuración pueda leer THEMES sin Qt.
"""

THEMES = ("system", "breeze", "breeze-dark", "nord", "solarized-light", "solarized-dark",
          "sepia", "contrast", "doom-one", "doom-one-light", "doom-vibrant", "doom-dracula",
          "doom-gruvbox", "doom-gruvbox-light", "doom-tokyo-night", "doom-palenight",
          "doom-material", "doom-zenburn", "doom-nord-light", "doom-tomorrow-day",
          "doom-nord-aurora", "doom-ayu-dark", "doom-ayu-mirage", "doom-ayu-light",
          "doom-moonlight")
# los nombres en el diálogo, en este orden
THEME_NAMES = {"system": "As the system", "breeze": "Breeze", "breeze-dark": "Breeze Dark",
               "nord": "Nord", "solarized-light": "Solarized Light",
               "solarized-dark": "Solarized Dark", "sepia": "Sepia",
               "contrast": "High contrast", "doom-one": "Doom One",
               "doom-one-light": "Doom One Light", "doom-vibrant": "Doom Vibrant",
               "doom-dracula": "Doom Dracula", "doom-gruvbox": "Doom Gruvbox",
               "doom-gruvbox-light": "Doom Gruvbox Light",
               "doom-tokyo-night": "Doom Tokyo Night", "doom-palenight": "Doom Palenight",
               "doom-material": "Doom Material", "doom-zenburn": "Doom Zenburn",
               "doom-nord-light": "Doom Nord Light",
               "doom-tomorrow-day": "Doom Tomorrow Day",
               "doom-nord-aurora": "Doom Nord Aurora", "doom-ayu-dark": "Doom Ayu Dark",
               "doom-ayu-mirage": "Doom Ayu Mirage", "doom-ayu-light": "Doom Ayu Light",
               "doom-moonlight": "Doom Moonlight"}
DARK_THEMES = {"breeze-dark", "nord", "solarized-dark", "contrast", "doom-one",
               "doom-vibrant", "doom-dracula", "doom-gruvbox", "doom-tokyo-night",
               "doom-palenight", "doom-material", "doom-zenburn", "doom-nord-aurora",
               "doom-ayu-dark", "doom-ayu-mirage", "doom-moonlight"}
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
    # los de doom-themes (los temas de Doom Emacs, github.com/doomemacs/themes, MIT): sus
    # colores bg, bg-alt, fg, blue, dark-blue, red y magenta, tal cual; los botones, las
    # filas alternas y las sombras son mezclas de bg y fg
    "doom-one": {"Window": "#21242b", "WindowText": "#bbc2cf", "Base": "#282c34",
        "AlternateBase": "#2e323a", "Text": "#bbc2cf", "Button": "#373b44",
        "ButtonText": "#bbc2cf", "BrightText": "#ff6c6b", "Highlight": "#2257a0",
        "HighlightedText": "#ffffff", "ToolTipBase": "#373b44", "ToolTipText": "#bbc2cf",
        "Link": "#51afef", "LinkVisited": "#c678dd", "PlaceholderText": "#797e89",
        "Light": "#4d525b", "Midlight": "#41464e", "Mid": "#373b44", "Dark": "#1a1d22",
        "Shadow": "#000000"},
    "doom-one-light": {"Window": "#f0f0f0", "WindowText": "#383a42", "Base": "#fafafa",
        "AlternateBase": "#f2f2f3", "Text": "#383a42", "Button": "#e7e7e8",
        "ButtonText": "#383a42", "BrightText": "#e45649", "Highlight": "#4078f2",
        "HighlightedText": "#000000", "ToolTipBase": "#e7e7e8", "ToolTipText": "#383a42",
        "Link": "#4078f2", "LinkVisited": "#a626a4", "PlaceholderText": "#8f9095",
        "Light": "#ffffff", "Midlight": "#fcfcfc", "Mid": "#cacacc", "Dark": "#b0b1b4",
        "Shadow": "#8f9095"},
    "doom-vibrant": {"Window": "#2a2e38", "WindowText": "#bbc2cf", "Base": "#242730",
        "AlternateBase": "#2a2d36", "Text": "#bbc2cf", "Button": "#333640",
        "ButtonText": "#bbc2cf", "BrightText": "#ff665c", "Highlight": "#1f5582",
        "HighlightedText": "#ffffff", "ToolTipBase": "#333640", "ToolTipText": "#bbc2cf",
        "Link": "#51afef", "LinkVisited": "#c57bdb", "PlaceholderText": "#777c87",
        "Light": "#4a4e58", "Midlight": "#3e414b", "Mid": "#333640", "Dark": "#17191f",
        "Shadow": "#000000"},
    "doom-dracula": {"Window": "#1e2029", "WindowText": "#f8f8f2", "Base": "#282a36",
        "AlternateBase": "#30323e", "Text": "#f8f8f2", "Button": "#3d3f49",
        "ButtonText": "#f8f8f2", "BrightText": "#ff5555", "Highlight": "#0189cc",
        "HighlightedText": "#000000", "ToolTipBase": "#3d3f49", "ToolTipText": "#f8f8f2",
        "Link": "#61bfff", "LinkVisited": "#ff79c6", "PlaceholderText": "#9a9b9d",
        "Light": "#5c5e65", "Midlight": "#4b4d56", "Mid": "#3d3f49", "Dark": "#1a1b23",
        "Shadow": "#000000"},
    "doom-gruvbox": {"Window": "#1d2021", "WindowText": "#ebdbb2", "Base": "#282828",
        "AlternateBase": "#302f2e", "Text": "#ebdbb2", "Button": "#3c3a36",
        "ButtonText": "#ebdbb2", "BrightText": "#fb4934", "Highlight": "#458588",
        "HighlightedText": "#000000", "ToolTipBase": "#3c3a36", "ToolTipText": "#ebdbb2",
        "Link": "#83a598", "LinkVisited": "#b16286", "PlaceholderText": "#938a74",
        "Light": "#59554a", "Midlight": "#49463f", "Mid": "#3c3a36", "Dark": "#1a1a1a",
        "Shadow": "#000000"},
    "doom-gruvbox-light": {"Window": "#f2e5bc", "WindowText": "#282828", "Base": "#fbf1c7",
        "AlternateBase": "#f3e9c1", "Text": "#282828", "Button": "#e6ddb7",
        "ButtonText": "#282828", "BrightText": "#9d0006", "Highlight": "#076678",
        "HighlightedText": "#ffffff", "ToolTipBase": "#e6ddb7", "ToolTipText": "#282828",
        "Link": "#076678", "LinkVisited": "#b16286", "PlaceholderText": "#878270",
        "Light": "#ffffff", "Midlight": "#fdf8e3", "Mid": "#c6bf9f", "Dark": "#aba58b",
        "Shadow": "#878270"},
    "doom-tokyo-night": {"Window": "#13141c", "WindowText": "#a9b1d6", "Base": "#1a1b26",
        "AlternateBase": "#20212d", "Text": "#a9b1d6", "Button": "#282a38",
        "ButtonText": "#a9b1d6", "BrightText": "#f7768e", "Highlight": "#565f89",
        "HighlightedText": "#ffffff", "ToolTipBase": "#282a38", "ToolTipText": "#a9b1d6",
        "Link": "#7aa2f7", "LinkVisited": "#bb9af7", "PlaceholderText": "#696e87",
        "Light": "#3e4052", "Midlight": "#323444", "Mid": "#282a38", "Dark": "#111219",
        "Shadow": "#000000"},
    "doom-palenight": {"Window": "#242837", "WindowText": "#eeffff", "Base": "#292d3e",
        "AlternateBase": "#313546", "Text": "#eeffff", "Button": "#3d4251",
        "ButtonText": "#eeffff", "BrightText": "#ff5370", "Highlight": "#7986e7",
        "HighlightedText": "#000000", "ToolTipBase": "#3d4251", "ToolTipText": "#eeffff",
        "Link": "#82aaff", "LinkVisited": "#c792ea", "PlaceholderText": "#95a0a8",
        "Light": "#5a626e", "Midlight": "#4a515f", "Mid": "#3d4251", "Dark": "#1b1d28",
        "Shadow": "#000000"},
    "doom-material": {"Window": "#1c262b", "WindowText": "#eeffff", "Base": "#263238",
        "AlternateBase": "#2e3a40", "Text": "#eeffff", "Button": "#3a464c",
        "ButtonText": "#eeffff", "BrightText": "#ff5370", "Highlight": "#7986e7",
        "HighlightedText": "#000000", "ToolTipBase": "#3a464c", "ToolTipText": "#eeffff",
        "Link": "#82aaff", "LinkVisited": "#c792ea", "PlaceholderText": "#94a3a5",
        "Light": "#58656a", "Midlight": "#48555a", "Mid": "#3a464c", "Dark": "#192024",
        "Shadow": "#000000"},
    "doom-zenburn": {"Window": "#383838", "WindowText": "#dcdcdc", "Base": "#3f3f3f",
        "AlternateBase": "#454545", "Text": "#dcdcdc", "Button": "#4f4f4f",
        "ButtonText": "#dcdcdc", "BrightText": "#cc9393", "Highlight": "#2257a0",
        "HighlightedText": "#ffffff", "ToolTipBase": "#4f4f4f", "ToolTipText": "#dcdcdc",
        "Link": "#8cd0d3", "LinkVisited": "#dc8cc3", "PlaceholderText": "#959595",
        "Light": "#666666", "Midlight": "#5a5a5a", "Mid": "#4f4f4f", "Dark": "#292929",
        "Shadow": "#000000"},
    "doom-nord-light": {"Window": "#d8dee9", "WindowText": "#3b4252", "Base": "#e5e9f0",
        "AlternateBase": "#dee2ea", "Text": "#3b4252", "Button": "#d4d8e0",
        "ButtonText": "#3b4252", "BrightText": "#99324b", "Highlight": "#3b6ea8",
        "HighlightedText": "#ffffff", "ToolTipBase": "#d4d8e0", "ToolTipText": "#3b4252",
        "Link": "#3b6ea8", "LinkVisited": "#97365b", "PlaceholderText": "#888d99",
        "Light": "#ffffff", "Midlight": "#f2f4f8", "Mid": "#babfc8", "Dark": "#a4aab4",
        "Shadow": "#888d99"},
    "doom-tomorrow-day": {"Window": "#f2f2f2", "WindowText": "#4d4d4c", "Base": "#ffffff",
        "AlternateBase": "#f8f8f8", "Text": "#4d4d4c", "Button": "#ededed",
        "ButtonText": "#4d4d4c", "BrightText": "#c82829", "Highlight": "#4271ae",
        "HighlightedText": "#ffffff", "ToolTipBase": "#ededed", "ToolTipText": "#4d4d4c",
        "Link": "#4271ae", "LinkVisited": "#c678dd", "PlaceholderText": "#9d9d9d",
        "Light": "#ffffff", "Midlight": "#ffffff", "Mid": "#d2d2d2", "Dark": "#bbbbbb",
        "Shadow": "#9d9d9d"},
    "doom-nord-aurora": {"Window": "#272c36", "WindowText": "#eceff4", "Base": "#2e3440",
        "AlternateBase": "#363b47", "Text": "#eceff4", "Button": "#414752",
        "ButtonText": "#eceff4", "BrightText": "#bf616a", "Highlight": "#5e81ac",
        "HighlightedText": "#000000", "ToolTipBase": "#414752", "ToolTipText": "#eceff4",
        "Link": "#81a1c1", "LinkVisited": "#b48ead", "PlaceholderText": "#969ba3",
        "Light": "#5e636d", "Midlight": "#4e545f", "Mid": "#414752", "Dark": "#1e222a",
        "Shadow": "#000000"},
    "doom-ayu-dark": {"Window": "#0d1017", "WindowText": "#bfbdb6", "Base": "#0d1017",
        "AlternateBase": "#14171d", "Text": "#bfbdb6", "Button": "#1f2127",
        "ButtonText": "#bfbdb6", "BrightText": "#f07178", "Highlight": "#59c2ff",
        "HighlightedText": "#000000", "ToolTipBase": "#1f2127", "ToolTipText": "#bfbdb6",
        "Link": "#59c2ff", "LinkVisited": "#d2a6ff", "PlaceholderText": "#6f6f6e",
        "Light": "#3a3b3f", "Midlight": "#2b2d32", "Mid": "#1f2127", "Dark": "#080a0f",
        "Shadow": "#000000"},
    "doom-ayu-mirage": {"Window": "#1f2430", "WindowText": "#cbccc6", "Base": "#1f2430",
        "AlternateBase": "#262b36", "Text": "#cbccc6", "Button": "#30353f",
        "ButtonText": "#cbccc6", "BrightText": "#f28779", "Highlight": "#73d0ff",
        "HighlightedText": "#000000", "ToolTipBase": "#30353f", "ToolTipText": "#cbccc6",
        "Link": "#73d0ff", "LinkVisited": "#d4bfff", "PlaceholderText": "#7e8082",
        "Light": "#4a4e56", "Midlight": "#3c414a", "Mid": "#30353f", "Dark": "#14171f",
        "Shadow": "#000000"},
    "doom-ayu-light": {"Window": "#fafafa", "WindowText": "#575f66", "Base": "#fafafa",
        "AlternateBase": "#f3f4f4", "Text": "#575f66", "Button": "#eaeaeb",
        "ButtonText": "#575f66", "BrightText": "#f07171", "Highlight": "#399ee6",
        "HighlightedText": "#000000", "ToolTipBase": "#eaeaeb", "ToolTipText": "#575f66",
        "Link": "#399ee6", "LinkVisited": "#a37acc", "PlaceholderText": "#a0a5a9",
        "Light": "#ffffff", "Midlight": "#fcfcfc", "Mid": "#d1d3d5", "Dark": "#bcbfc2",
        "Shadow": "#a0a5a9"},
    "doom-moonlight": {"Window": "#191a2a", "WindowText": "#c8d3f5", "Base": "#212337",
        "AlternateBase": "#282a3f", "Text": "#c8d3f5", "Button": "#32354a",
        "ButtonText": "#c8d3f5", "BrightText": "#ff757f", "Highlight": "#4976eb",
        "HighlightedText": "#000000", "ToolTipBase": "#32354a", "ToolTipText": "#c8d3f5",
        "Link": "#82aaff", "LinkVisited": "#c099ff", "PlaceholderText": "#7d84a0",
        "Light": "#4b4f66", "Midlight": "#3d4157", "Mid": "#32354a", "Dark": "#151724",
        "Shadow": "#000000"},
}
# the text of what can't be used
DISABLED = {"breeze": "#a0a6ab", "breeze-dark": "#6e7378", "nord": "#6c7790",
            "solarized-light": "#a8a89c", "solarized-dark": "#4f6a72", "sepia": "#ab9c80",
            "contrast": "#9a9a9a", "doom-one": "#6a707a", "doom-one-light": "#a3a4a7",
            "doom-vibrant": "#686d78", "doom-dracula": "#86878b", "doom-gruvbox": "#807966",
            "doom-gruvbox-light": "#9c977f", "doom-tokyo-night": "#5a5e75",
            "doom-palenight": "#828c95", "doom-material": "#808e92",
            "doom-zenburn": "#868686", "doom-nord-light": "#989ea9",
            "doom-tomorrow-day": "#afafae", "doom-nord-aurora": "#848891",
            "doom-ayu-dark": "#5d5e5f", "doom-ayu-mirage": "#6c7074",
            "doom-ayu-light": "#b1b4b7", "doom-moonlight": "#6c728c"}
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

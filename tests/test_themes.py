# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Pruebas de los temas de color: que se lean bien, que estén completos y que se apliquen."""

import unittest

import support
import py_abbr_themes as themes
from py_abbr_config import window_settings

QT = support.has_qt()
if QT:
    from py_abbr_qt.QtGui import QPalette
    from py_abbr_qt.QtWidgets import QApplication

    APP = QApplication.instance() or QApplication([])

# Breeze y Breeze Dark llevan el azul de selección de KDE, #3daee9, con texto blanco: menos de
# 4.5 a 1 (unos 2.4). Se deja como en KDE, para que el tema sea el suyo.
KDE_SELECTION = {"breeze", "breeze-dark"}


class Contrast(unittest.TestCase):
    def test_text_is_readable(self):
        for name, colors in themes.PALETTES.items():
            for fg, bg in (("Text", "Base"), ("WindowText", "Window"),
                           ("ButtonText", "Button"), ("ToolTipText", "ToolTipBase")):
                ratio = themes.contrast(colors[fg], colors[bg])
                self.assertGreaterEqual(ratio, 4.5, f"{name}: {fg} on {bg} {ratio:.2f}")

    def test_selection_is_readable(self):
        for name, colors in themes.PALETTES.items():
            ratio = themes.contrast(colors["HighlightedText"], colors["Highlight"])
            if name in KDE_SELECTION:
                self.assertAlmostEqual(ratio, 2.4, delta=0.2)  # as in KDE
            else:
                self.assertGreaterEqual(ratio, 4.5, f"{name}: selection {ratio:.2f}")

    def test_known_ratios(self):
        self.assertAlmostEqual(themes.contrast("#000000", "#ffffff"), 21.0)
        self.assertAlmostEqual(themes.contrast("#777777", "#777777"), 1.0)


class Names(unittest.TestCase):
    def test_every_theme_is_complete(self):
        self.assertEqual(set(themes.PALETTES) | {"system"}, set(themes.THEMES))
        self.assertEqual(set(themes.THEME_NAMES), set(themes.THEMES))
        self.assertEqual(set(themes.DISABLED), set(themes.PALETTES))
        roles = set(themes.PALETTES["breeze"])
        for name, colors in themes.PALETTES.items():
            self.assertEqual(set(colors), roles, name)

    def test_old_and_unknown_names(self):
        self.assertEqual(themes.normalize("light"), "breeze")
        self.assertEqual(themes.normalize("dark"), "breeze-dark")
        self.assertEqual(themes.normalize("pink"), "system")
        self.assertEqual(window_settings({"color_scheme": "dark"})["color_scheme"], "breeze-dark")
        self.assertEqual(window_settings({"color_scheme": "nord"})["color_scheme"], "nord")


@unittest.skipUnless(QT, "no Qt binding")
class Apply(unittest.TestCase):
    def test_apply_and_back_to_the_system(self):
        before = QApplication.palette().color(QPalette.ColorRole.Window).name()
        self.assertEqual(themes.apply_theme(APP, "nord"), "nord")
        self.assertEqual(QApplication.palette().color(QPalette.ColorRole.Window).name(), "#2e3440")
        self.assertEqual(themes.apply_theme(APP, "contrast"), "contrast")
        self.assertIn("#ffff00", APP.styleSheet())
        self.assertEqual(themes.apply_theme(APP, "system"), "system")
        self.assertEqual(QApplication.palette().color(QPalette.ColorRole.Window).name(), before)
        self.assertEqual(APP.styleSheet(), "")

    def test_breeze_is_kde_s(self):
        themes.apply_theme(APP, "breeze-dark")
        try:
            palette = QApplication.palette()
            self.assertEqual(palette.color(QPalette.ColorRole.Window).name(), "#202326")
            self.assertEqual(palette.color(QPalette.ColorRole.Highlight).name(), "#3daee9")
        finally:
            themes.apply_theme(APP, "system")

    def test_doom_themes_keep_their_colors(self):
        # bg, fg, bg-alt y dark-blue de doom-one-theme.el; blue de doom-one-light
        one = themes.PALETTES["doom-one"]
        self.assertEqual((one["Base"], one["Text"], one["Window"], one["Highlight"]),
                         ("#282c34", "#bbc2cf", "#21242b", "#2257a0"))
        self.assertEqual(themes.PALETTES["doom-one-light"]["Highlight"], "#4078f2")
        self.assertIn("doom-one", themes.DARK_THEMES)
        self.assertNotIn("doom-one-light", themes.DARK_THEMES)
        # oscuro o claro según el fondo: Moonlight no lo dice, y doom-vibrant dice light
        self.assertTrue({"doom-moonlight", "doom-vibrant"} <= themes.DARK_THEMES)
        self.assertNotIn("doom-ayu-light", themes.DARK_THEMES)
        self.assertEqual(themes.PALETTES["doom-ayu-mirage"]["Base"], "#1f2430")

    def test_the_menu_of_the_settings(self):
        import py_abbr_settings as settings
        dialog = settings.SettingsDialog()
        combo = dialog.scheme_combo
        names = [combo.itemData(i) for i in range(combo.count()) if combo.itemData(i)]
        self.assertEqual(names, [t for t in themes.THEMES])  # with a separator, not counted
        dialog._load_window(window_settings({"color_scheme": "doom-tokyo-night"}))
        self.assertEqual(combo.currentData(), "doom-tokyo-night")


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Importa Qt de la biblioteca que funcione: PyQt6 primero, si no PySide6.

PySide6 se cae al importarlo si su shiboken6 no es de la misma versión (pasó con un
shiboken6 6.12 de pip en ~/.local encima del 6.11 de Fedora); por eso PySide6 se prueba
en otro proceso, y PyQt6, que no tiene ese problema, va primero. Los demás módulos importan de aquí, como si fuera un paquete:

    from py_abbr_qt.QtWidgets import QDialog

El código usa siempre los nombres completos de las enumeraciones (Qt.AlignmentFlag.AlignLeft,
no Qt.AlignLeft), los únicos que PyQt6 acepta. La variable de entorno PY_ABBR_QT=pyside6
o =pyqt6 fija una de las dos, y =none hace como si no hubiera ninguna (para probar lo que
pasa sin Qt, como en las compilaciones de Copr).
"""

import importlib
import os
import subprocess
import sys

BINDINGS = ("PyQt6", "PySide6")


def works(name: str) -> bool:
    """Si name se importa sin caerse; se prueba en otro proceso, porque PySide6 aborta."""
    try:
        r = subprocess.run([sys.executable, "-c", f"import {name}.QtWidgets"],
                           capture_output=True, timeout=20)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def choose() -> str:
    # KRUNNER_ABBR_QT: su nombre hasta la 3.0.0
    wanted = (os.environ.get("PY_ABBR_QT") or os.environ.get("KRUNNER_ABBR_QT", "")).lower()
    if wanted == "none":
        raise ImportError("no Qt binding: PY_ABBR_QT=none")
    order = [b for b in BINDINGS if b.lower() == wanted] or list(BINDINGS)
    for name in order:
        # la primera se importa sin probar: PyQt6 no aborta, solo da ImportError
        if name == "PyQt6":
            try:
                importlib.import_module("PyQt6.QtWidgets")
                return name
            except ImportError:
                continue
        if works(name):
            return name
    raise ImportError("no working Qt binding: install python3-pyqt6 or python3-pyside6")


BINDING = choose()
QtCore = importlib.import_module(f"{BINDING}.QtCore")
QtGui = importlib.import_module(f"{BINDING}.QtGui")
QtWidgets = importlib.import_module(f"{BINDING}.QtWidgets")
# así funciona "from py_abbr_qt.QtWidgets import …", aunque este no es un paquete
for _name, _module in (("QtCore", QtCore), ("QtGui", QtGui), ("QtWidgets", QtWidgets)):
    sys.modules[f"{__name__}.{_name}"] = _module
# PyQt6 calls them pyqtSignal and pyqtSlot
Signal = getattr(QtCore, "Signal", None) or QtCore.pyqtSignal
Slot = getattr(QtCore, "Slot", None) or QtCore.pyqtSlot

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Nombre de antes (krunner-abbr, hasta la 3.0.0), que sigue sirviendo.

Lo que se registró con este nombre (el servicio D-Bus que deja install.sh, el arranque con
la sesión) sigue funcionando hasta que se corra otra vez install.sh: este archivo solo
corre py_abbr_app.py.
"""

import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
runpy.run_path(os.path.join(HERE, "py_abbr_app.py"), run_name="__main__")

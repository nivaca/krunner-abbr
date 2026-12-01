#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
# Remove the py-abbr KRunner plugin. Keeps your abbreviations unless --purge is given.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
SERVICE=io.github.nivaca.AbbrKRunner
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}/py-abbr"

rm -fv "$DATA/krunner/dbusplugins/krunner-abbr.desktop" \
       "$DATA/dbus-1/services/$SERVICE.service" \
       "$DATA/applications/io.github.nivaca.AbbrApp.desktop" \
       "$DATA/icons/hicolor/scalable/apps/io.github.nivaca.AbbrApp.svg"

if [[ "${1:-}" == "--purge" ]]; then
    rm -rfv "$CONF"
    # the link with the name of before 4.0.0, if the move left one
    [[ -L "${CONF%/*}/krunner-abbr" ]] && rm -fv "${CONF%/*}/krunner-abbr"
else
    echo "Kept $CONF (run with --purge to delete it)"
fi

pkill -f "$HERE/py_abbr.py" || true
pkill -f "$HERE/krunner_abbr.py" || true  # its name until 3.0.0
pkill -f "$HERE/krunner_abbr_app.py" || true
pkill -f "$HERE/py_abbr_app.py" || true
kquitapp6 krunner 2>/dev/null || true
echo "Uninstalled."

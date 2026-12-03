#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
# Install py-abbr as a D-Bus-activated KRunner plugin for the current user.
# With --clean, replace your configuration with the example (a backup is kept).
# In Plasma it asks whether py-abbr's clipboard history should replace Klipper;
# --replace-klipper and --keep-klipper answer without asking.
# The AppImage runs it ("py-abbr.AppImage install") with PY_ABBR_COMMAND, its own path,
# which then goes in the files written here ("PATH runner" for D-Bus, "PATH app" for the
# window), and PY_ABBR_PYTHON, its Python.
set -euo pipefail

CLEAN=false
KLIPPER=ask
for arg in "$@"; do
    case "$arg" in
        --clean) CLEAN=true ;;
        --replace-klipper) KLIPPER=replace ;;
        --keep-klipper) KLIPPER=keep ;;
        *) echo "usage: $0 [--clean] [--replace-klipper | --keep-klipper]" >&2; exit 2 ;;
    esac
done

HERE="$(cd "$(dirname "$0")" && pwd)"
VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$HERE/py_abbr.py")"
SERVICE=io.github.nivaca.AbbrKRunner
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}/py-abbr"
PYTHON="${PY_ABBR_PYTHON:-python3}"
# what the .desktop and D-Bus files run: this folder's scripts, or the AppImage
if [[ -n "${PY_ABBR_COMMAND:-}" ]]; then
    # (without arguments the AppImage opens the window: "runner" is the KRunner service)
    RUNNER_EXEC="\"$PY_ABBR_COMMAND\" runner"
    APP_EXEC="\"$PY_ABBR_COMMAND\" app"
    APP_RUN=("$PY_ABBR_COMMAND" app)
else
    RUNNER_EXEC="/usr/bin/python3 $HERE/py_abbr.py"
    APP_EXEC="/usr/bin/python3 $HERE/py_abbr_app.py"
    APP_RUN=(python3 "$HERE/py_abbr_app.py")
fi

# the folders of krunner-abbr (its name until 3.0.0) get the new name first, as the
# program itself does, so the configuration below is the old one and not a new copy
XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}" "$PYTHON" -c 'import sys
sys.path.insert(0, sys.argv[1])
import py_abbr_config
py_abbr_config.migrate_old_folders()' "$HERE"

mkdir -p "$DATA/krunner/dbusplugins" "$DATA/dbus-1/services" "$CONF"

cat > "$DATA/krunner/dbusplugins/krunner-abbr.desktop" <<EOF
[Desktop Entry]
Name=py-abbr
Comment=Expand abbreviations and copy them to the clipboard
Icon=edit-paste
Type=Service
X-KDE-PluginInfo-Author=Nicolas Vaughan
X-KDE-PluginInfo-Name=krunner-abbr
X-KDE-PluginInfo-Version=$VERSION
X-KDE-PluginInfo-License=GPL-3.0-or-later
X-KDE-PluginInfo-EnabledByDefault=true
X-Plasma-API=DBus2
X-Plasma-API-Minimum-Version=2.0
X-Plasma-DBusRunner-Service=$SERVICE
X-Plasma-DBusRunner-Path=/runner
X-Plasma-Runner-Min-Letter-Count=2
X-Plasma-Runner-Syntaxes=ex :q:,ex :q:|paste,ex |upper :q:,ex case :q:,ex clip :q:,ex settings,ex help
X-Plasma-Runner-Syntax-Descriptions=Expands the abbreviation :q: and copies the result. The keyword alone lists all abbreviations.,Expands :q: and pastes the result in the window where you were.,Applies filters (like |upper or |join) to :q: or to the clipboard.,Shows :q: (or the clipboard) in every case style.,Searches the clipboard history for :q:.,Opens the settings dialog.,Opens the reference: placeholders and filters and quote styles.
EOF

cat > "$DATA/dbus-1/services/$SERVICE.service" <<EOF
[D-BUS Service]
Name=$SERVICE
Exec=$RUNNER_EXEC
EOF

# the window without KRunner ("Abbreviations" in the application menu), with its icon
mkdir -p "$DATA/applications" "$DATA/icons/hicolor/scalable/apps"
cp "$HERE/packaging/io.github.nivaca.AbbrApp.svg" "$DATA/icons/hicolor/scalable/apps/"
cat > "$DATA/applications/io.github.nivaca.AbbrApp.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=py-abbr
GenericName=Abbreviation expander
Comment=Expand abbreviations and copy or paste them, without KRunner
Icon=io.github.nivaca.AbbrApp
Exec=$APP_EXEC
Terminal=false
Categories=Utility;TextTools;
Keywords=abbreviation;snippet;text;expand;clipboard;py-abbr;krunner-abbr;
EOF

# the shortcut scheme (System Settings, Shortcuts, Import lists it), with the commands
# of this folder, since `py-abbr` is only on the PATH with the package
mkdir -p "$DATA/kcmkeys"
sed -e "s|^Exec=py-abbr app|Exec=$APP_EXEC|" \
    "$HERE/packaging/py-abbr.kksrc" > "$DATA/kcmkeys/py-abbr.kksrc"

# never touch an existing configuration: only create it when there is nothing at all
# at that path (-L also catches a dangling symlink, e.g. into a not-yet-synced folder);
# cp -n is a second guard against overwriting
CONFIG="$CONF/abbreviations.toml"
if $CLEAN && [[ -e "$CONFIG" ]]; then
    # back up first; through a symlink (e.g. into Dropbox) the file it points to is replaced
    BACKUP="$CONFIG.bak-$(date +%Y%m%d-%H%M%S)"
    cp -L "$CONFIG" "$BACKUP"
    cat "$HERE/abbreviations.toml" > "$CONFIG"
    echo "Replaced $CONFIG with the example (your old one is in $BACKUP)"
elif $CLEAN && [[ -L "$CONFIG" ]]; then
    echo "Kept $CONFIG: it is a symlink to a file that is not there (not synced yet?)" >&2
elif [[ -e "$CONFIG" || -L "$CONFIG" ]]; then
    echo "Kept your existing $CONFIG"
else
    cp -n "$HERE/abbreviations.toml" "$CONFIG"
    echo "Created $CONFIG from the example"
fi

# restart a running instance so code changes take effect; D-Bus re-activates it on demand
# stop the runner and the window whatever folder they were started from (the project
# folder or a link to it, like ~/dev), also with their names until 3.0.0
# (python3.14 is the AppImage's Python)
pkill -f "python3[.0-9]* .*[/](py|krunner)_abbr\.py$" || true
pkill -f "python3[.0-9]* .*[/](py|krunner)_abbr_app\.py( |$)" || true
kquitapp6 krunner 2>/dev/null || true
# build the usage hint from the configured keyword, using the runner's own rules
IFS=$'\t' read -r EXAMPLE SETTINGS < <("$PYTHON" - "$HERE" <<'EOF' 2>/dev/null || printf "'ex isod'\t'ex settings'\n"
import sys
sys.path.insert(0, sys.argv[1])
from py_abbr_config import CONFIG_FILE, DEFAULT_PREFIX, Config
from py_abbr_match import SETTINGS_WORD

cfg = Config(CONFIG_FILE)
cfg.reload_if_changed()

def with_trigger(trigger, word):
    return trigger + (" " if trigger[-1:].isalnum() else "") + word

key = next(iter(cfg.abbrs.values()), {"key": "isod"})["key"]
print(f"'{with_trigger(cfg.prefix, key)}'\t'{with_trigger(cfg.prefix or DEFAULT_PREFIX, SETTINGS_WORD)}'")
EOF
)
echo "Installed. Open KRunner and type e.g. $EXAMPLE, or $SETTINGS to configure."

# Klipper: solo en Plasma, y preguntando (sin terminal, la respuesta es no)
if [ "$KLIPPER" = ask ] && pgrep -x plasmashell >/dev/null 2>&1; then
    KLIPPER=keep
    if [ -t 0 ]; then
        echo
        echo "py-abbr can keep the clipboard history instead of Klipper: Klipper goes off in"
        echo "the system tray, Meta+V opens py-abbr's history, and the window starts with the"
        echo "session. (Undo it with: $APP_EXEC --use-klipper)"
        read -r -p "Replace Klipper? [y/N] " answer
        case "$answer" in [yY]*) KLIPPER=replace ;; esac
    fi
fi
if [ "$KLIPPER" = replace ]; then
    "${APP_RUN[@]}" --replace-klipper
fi

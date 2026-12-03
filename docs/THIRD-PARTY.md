Open-source software used by py-abbr
====================================

*(Español: [TERCEROS_es.md](TERCEROS_es.md))*

py-abbr is free software, under the GNU General Public License, version 3 or
later (GPL-3.0-or-later). It is built on the open-source software listed here:
the libraries it imports, the programs it runs, and the data it uses.
Licences are given as SPDX identifiers, as each project declares them.

All of these licences allow their use in a program under the GPL 3. PySide6
and Qt are used under the GNU LGPL 3, as libraries loaded at run time; the
LGPL 2.0 of the Breeze colour schemes allows its content to be used under the
GPL. The one exception is Albert, whose licence is not free: from it I took
only ideas, reading its source, and no code.


The libraries py-abbr needs
---------------------------

| Software | Licence | What py-abbr does with it |
|---|---|---|
| [Python](https://www.python.org) 3.14 or later | PSF-2.0 | The whole program |
| [dbus-python](https://gitlab.freedesktop.org/dbus/dbus-python) | MIT | The KRunner service, the single copy of the window, Klipper, the portal, notifications |
| [PyGObject](https://pygobject.gnome.org) (GLib) | LGPL-2.1-or-later | The main loop of the KRunner service, timers and threads of the engine |


Optional libraries
------------------

| Software | Licence | What py-abbr does with it |
|---|---|---|
| [PyQt6](https://www.riverbankcomputing.com/software/pyqt/) (with Qt 6) | GPL-3.0-only | The window, the settings dialog, the form of the questions (tried first) |
| [PySide6](https://pyside.org) and Shiboken6 (with Qt 6) | LGPL-3.0-only (or GPL-2.0-only or GPL-3.0-only) | The same, when PyQt6 is not there |
| [PyYAML](https://pyyaml.org) | MIT | Reading espanso files, for the importer |
| [anthropic](https://github.com/anthropics/anthropic-sdk-python) (Anthropic's Python library) | MIT | Asking Claude through the API (`[ai] backend = "api"`), in `py_abbr_ai.py` |


Programs it runs, when they are there
-------------------------------------

| Program | Licence | What for |
|---|---|---|
| [wl-clipboard](https://github.com/bugaevc/wl-clipboard) | GPL-3.0-or-later | The clipboard on Wayland without Klipper, formatted text, the selection, and `wl-paste --watch` for the clipboard history |
| [xclip](https://github.com/astrand/xclip) | GPL-2.0-or-later | The clipboard on X11 without Klipper |
| [ydotool](https://github.com/ReimuNotMoe/ydotool) | AGPL-3.0-only | Pasting, when the portal does not work |
| [wtype](https://github.com/atx/wtype) | MIT | Pasting, on some Wayland compositors |
| [xdotool](https://github.com/jordansissel/xdotool) | BSD-3-Clause | Pasting on X11 |
| [xprop](https://gitlab.freedesktop.org/xorg/app/xprop) | MIT | The focused window on X11 |
| [kdialog](https://invent.kde.org/utilities/kdialog) | GPL-2.0-or-later | The questions, one by one, without Qt for Python |
| [curl](https://curl.se) | curl | Only some bundled examples (BibTeX for a DOI) |

py-abbr can also run the `claude` command of [Claude Code](https://code.claude.com),
by Anthropic, to ask Claude (the `ai` field, the default way). It is not free software;
py-abbr does not include it nor any part of it, and only calls it as a separate program
when it is installed.


What the AppImage and the Flatpak bring, and what makes them
------------------------------------------------------------

The AppImage and the Flatpak (since 4.8.0) carry some of the software above
inside, and are made with the tools below. The source of everything they carry
is where the links point (PyPI, the projects' own sites, and Ubuntu for its
GLib).

| Software | Licence | Where, and what for |
|---|---|---|
| [Python](https://www.python.org) 3.14 | PSF-2.0 | Inside the AppImage, as built by python-appimage; the Flatpak uses the one of its runtime |
| [python-appimage](https://github.com/niess/python-appimage) (Valentin Niess) | GPL-3.0-or-later | Its Python AppImage, unpacked and used as the base of py-abbr's AppImage by `tools/bundle-appimage.py`; none of its code is in py-abbr |
| [PyQt6](https://www.riverbankcomputing.com/software/pyqt/), PyQt6-sip and the Qt 6 of the PyQt6-Qt6 wheels (Riverbank Computing, The Qt Company) | GPL-3.0-only, BSD-2-Clause, LGPL-3.0-only | Inside both, as wheels of PyPI (the versions of `uv.lock`); Qt as a library loaded at run time |
| [dbus-python](https://gitlab.freedesktop.org/dbus/dbus-python), [PyGObject](https://pygobject.gnome.org), [PyYAML](https://pyyaml.org) | MIT, LGPL-2.1-or-later, MIT | Inside both; dbus-python and PyGObject compiled from their source of PyPI |
| [GLib](https://gitlab.gnome.org/GNOME/glib): `libgirepository-2.0` and the typelibs of GLib, GObject and Gio, from Ubuntu 24.04 | LGPL-2.1-or-later | Inside the AppImage, for PyGObject (the rest of GLib is the one of the system) |
| [Freedesktop SDK](https://freedesktop-sdk.io): the runtime `org.freedesktop.Platform` 26.08 | MIT and the licences of its parts | The base of the Flatpak, installed from Flathub; not inside the `.flatpak` file |
| [appimagetool](https://github.com/AppImage/appimagetool) and its [runtime](https://github.com/AppImage/type2-runtime) (the AppImage project) | MIT | Packs the AppImage; its runtime is the start of the file |
| [Flatpak](https://flatpak.org) and [flatpak-builder](https://github.com/flatpak/flatpak-builder) | LGPL-2.1-or-later | Build the Flatpak; inside it, `flatpak-spawn` runs the programs of the system |
| [meson-python](https://github.com/mesonbuild/meson-python), [pyproject-metadata](https://github.com/pypa/pyproject-metadata), [patchelf](https://github.com/NixOS/patchelf) | MIT, MIT, GPL-3.0-or-later | Only to compile dbus-python and PyGObject; removed from the Flatpak afterwards |
| [Ubuntu](https://ubuntu.com) 24.04 (its container image) | Various free licences | Only the system where dbus-python and PyGObject are compiled for the AppImage |


Data and ideas taken from other projects
----------------------------------------

| Project | Authors | Licence | What was taken |
|---|---|---|---|
| [Breeze](https://invent.kde.org/plasma/breeze) (its colour schemes `BreezeLight.colors` and `BreezeDark.colors`) | KDE: Andrew Lake, Marco Martin, Nate Graham, Noah Davis, Neal Gompa, David Redondo, Thomas Duckworth | LGPL-2.0-or-later | Copied: the colours of the themes Breeze and Breeze Dark (window, view, button, selection and tooltip colours, links), in `py_abbr_themes.py`. The shades for borders (Light, Mid, Dark, Shadow) and the colour of disabled text are mine. |
| [Nord](https://www.nordtheme.com) | Sven Greb (Arctic Ice Studio) and contributors | MIT | The colours of its palette, for the theme Nord, as they are in py-pdftools; the colour of the selection is darker than Nord's, so that its text can be read (4.5 to 1). |
| [Solarized](https://ethanschoonover.com/solarized/) | Ethan Schoonover | MIT | The colours of its palette, for the themes Solarized Light and Solarized Dark, as they are in py-pdftools; the text of the light one is darker than the original grey, which is faint on its cream. |
| [doom-themes](https://github.com/doomemacs/themes) (commit a592029) | Henrik Lissner and contributors | MIT | Copied: the colours of seventeen of its themes (doom-one, doom-one-light, doom-vibrant, doom-dracula, doom-gruvbox, doom-gruvbox-light, doom-tokyo-night, doom-palenight, doom-material, doom-zenburn, doom-nord-light, doom-tomorrow-day, doom-nord-aurora, doom-ayu-dark, doom-ayu-mirage, doom-ayu-light, doom-moonlight): `bg`, `bg-alt`, `fg`, `blue`, `dark-blue`, `red` and `magenta` (or `violet`), read from their `.el` files, in `py_abbr_themes.py`. The buttons, the alternate rows, the shadows and the disabled text are blends of their `bg` and `fg`, made by me. Several of these themes are Doom's versions of other themes (Atom One, Dracula, morhetz's Gruvbox, Tokyo Night, equinusocio's Material, Zenburn, Nord, Tomorrow, Ayu, Moonlight); the colours are taken as doom-themes has them. Its Monokai Pro, a port of a commercial theme, was left out. No code was copied. |
| [Albert](https://github.com/albertlauncher/albert) (commit c703546, v35.2.0) | Manuel Schneider and contributors | Albert license v1.1 (its own; not free: modified versions may not be redistributed, so not compatible with the GPL) | Ideas only, from its source (read, not copied; none of it could be): fallback items offered when nothing matches (`fallbackhandler.h`), typos accepted in the start of a word while it is typed, about one in four letters (`matcher.cpp`), scoring a match by how much of the name the typed letters cover (`matcher.cpp`), recalling earlier searches filtered by what is typed (`inputhistory.cpp`), and computing slow results in other threads, leaving aside those of a query that changed (its asynchronous query handlers). The code in py-abbr for all of them is my own. |
| [CopyQ](https://github.com/hluk/CopyQ) | Lukas Holecek and contributors | GPL-3.0-only | Ideas only, from its source (read, not copied): watching the clipboard on Wayland through the data-control protocol, and through XWayland on GNOME, which lacks it; not keeping what a password manager marks (`x-kde-passwordManagerHint`); and, for the tab Look, the numbers of the rows that can be hidden, the alternating rows, the opacity of the window and the spacing of the list (its theme options `show_number`, `alt_bg`, `transparency`, `item_spacing`). For 4.4.0, from its documentation: dragging an item out of the window to another program, and its tabs, the model of the group headers and of `#group` in the window; pausing the history (its "Disable Clipboard Storing", in its FAQ) and not keeping the copied texts that match (from its README). Also: pasting as plain text (its FAQ), notes on items, and the latest items in the tray menu (its README). |
| [cliphist](https://github.com/sentriz/cliphist) | Senan Kelly and contributors | GPL-3.0-only | Ideas only: watching with `wl-paste --watch`, keeping a copy exactly as it was, merging repeats, the limits of entries and of size, skipping what `wl-paste` reports as sensitive. |
| [GPaste](https://github.com/Keruspe/GPaste) | Marc-Antoine Perennou and contributors | BSD-2-Clause | Ideas only: pinned entries (its favourites) that the limits never drop, pictures, the primary selection. Also its keys that sync the selection and the clipboard (its settings schema). |
| [diodon](https://github.com/diodon-dev/diodon) | Oliver Sauder and contributors | GPL-2.0-or-later | Idea only: putting the last entry back when the clipboard empties (its "keep clipboard content"). Also its clipboard sync between the selection and the clipboard (its manual page). |
| [greenclip](https://github.com/erebe/greenclip) | Romain Gérard | BSD-3-Clause | Ideas only: programs excluded from the history, a size limit, pictures as files. |
| [clipse](https://github.com/savedra1/clipse) | M Savedra and contributors | MIT | Ideas only: pinning, excluded programs, pasting the chosen entry; and its fuzzy filtering, for the fuzzy search of 4.4.0 (from its README). Also its multi-select, for pasting several entries together. |
| [clipcat](https://github.com/xrelkd/clipcat) | xrelkd and contributors | GPL-3.0-only | Idea only: the primary selection kept as one more source. Also its option `synchronize_selection_with_clipboard`, the model of `sync_selection` (from its README). |
| [clipmenu](https://github.com/cdown/clipmenu) | Christopher Down | MIT | Idea only: a plain list of one line per entry, the "compact" density of the window. |
| [espanso](https://espanso.org) | Federico Terzi and contributors | GPL-3.0-only | Its file format, read by the importer (`py_abbr_import.py`), and two ideas, from its README and the names of its interface modules: a search that forgives missing letters, and a welcome screen for the first start (the first steps of 4.4.0); and its app-specific configurations (README), the idea of `apps`. No code of espanso was copied or read. |
| [Beeftext](https://github.com/xmichelo/Beeftext) | Xavier Michelon | MIT | Ideas only, from the texts of its interface: the global shortcut chosen in the program's own preferences, a "Getting Started" for new users, and its option "Restore clipboard after combo substitution", the model of `restore_clipboard`. No code was read. Also its automatic backups of the list, the model of the dated copies of the settings dialog. |
| [Unicode CLDR](https://cldr.unicode.org), its emoji annotations | Unicode, Inc. | Unicode-3.0 | Not copied: read at run time from the system (Fedora's `cldr-emoji-annotation`, `/usr/share/unicode/cldr/common/annotations*/`), the names and keywords of the emoji for `emoji`. |
| [Unicode emoji data](https://www.unicode.org/Public/emoji/latest/) (`emoji-data.txt`) | Unicode, Inc. | Unicode-3.0 | Copied: two lists of code points in `py_abbr_emoji.py`, the emoji below U+1F000 (`Emoji=Yes`) and those from U+1F000 drawn as text by default (`Emoji_Presentation=No`), to tell emoji from other symbols and to add U+FE0F where it is needed. |
| [ibus-typing-booster](https://github.com/mike-fabian/ibus-typing-booster) | Mike FABIAN | GPL-3.0-or-later | Code read, not copied (`engine/itb_emoji.py`): finding characters by their Unicode name with Python's `unicodedata`, and a typed code point giving its character, with surrogates and private-use characters left out. The model of `char`. |
| [fcitx5](https://github.com/fcitx/fcitx5) | CSSlayer (Weng Xuetian) and contributors | LGPL-2.1-or-later | Code read, not copied (version 5.1.23: `src/modules/quickphrase/quickphraseprovider.cpp`, `src/lib/fcitx-utils/stringutils.cpp`, `src/modules/dbus/dbusmodule.cpp`): the format of Quick Phrase's `.mb` files and their escapes, where fcitx5 looks for them, and its D-Bus method `ReloadAddonConfig`. py-abbr only writes a file for it and calls that method. |
| [fcitx5-lua](https://github.com/fcitx/fcitx5-lua) | Weng Xuetian (CSSlayer) | LGPL-2.1-or-later | Code read, not copied (`src/addonloader/luaaddonstate.cpp`, `src/addonloader/base.lua`, `test/addon/testlua.conf`): how a Lua add-on is declared and where fcitx5 looks for it, and its functions `addQuickPhraseHandler` and `addConverter`, which py-abbr's add-on uses. py-abbr's add-on runs inside it when installed. |

The themes Sepia and High contrast, and the design of the themes (whole
palettes, the contrast checked by a test), come from py-pdftools, by the same
author. So does the way the AppImage is made: `tools/bundle-appimage.py`
follows the one of py-pdftools.

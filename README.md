# py-abbr

This is a small program for Linux for expanding abbreviations. You write an
abbreviation, for example `isod`, and press Enter. The expansion (in this case today's
date, `2026-10-28`) goes to the clipboard, and if you want it can also be pasted
directly in the window where you were working.

You can use it in two ways, with the same abbreviations:

- in **its own small window**, that opens with a shortcut, in Plasma, GNOME or other
  desktops (see [The window without KRunner](#the-window-without-krunner));
- in **KRunner**, the launcher of KDE Plasma 6, where you write a keyword before the
  abbreviation: `ex isod`.

The idea is simple, but the abbreviations can do quite a lot of things: dates in any
format and language, text from the clipboard, small forms that ask you for some data,
shell commands, conversions of case and of quotes, Latin and Spanish helpers, links
that open in the browser, and more. Everything is in one text file that you can edit by
hand or with a settings dialog.

I wrote it for my own work (mostly LaTeX, Latin and Spanish texts), so many examples
come from there, but it is general.

![The window of py-abbr: "date" written, and the abbreviations that give dates](docs/img/window_en.png)

**The manual.** Everything here is also in the user manual, with pictures of the window
and of each tab of the settings: [docs/MANUAL_en.pdf](docs/MANUAL_en.pdf) (in Spanish,
[docs/MANUAL_es.pdf](docs/MANUAL_es.pdf)).

**A new name.** Until the version 3.0.0 it was called krunner-abbr, because at the
beginning it was only a plugin for KRunner. Since 4.0.0 it is py-abbr. Nothing changes
for you: the first time it starts, your configuration moves by itself from
`~/.config/krunner-abbr` to `~/.config/py-abbr` (a link with the old name stays there),
the RPM py-abbr replaces krunner-abbr when you update, and in KRunner everything is as
before. The old addresses of the repositories take you to the new ones. If you installed
it with `install.sh`, run it again from the folder (the old registration still works
until then).


## Contents

- [Requirements](#requirements)
- [Installing, updating and removing](#installing-updating-and-removing)
- [Fedora package](#fedora-package)
- [AppImage and Flatpak](#appimage-and-flatpak)
- [First steps](#first-steps)
- [Built-in commands](#built-in-commands)
- [Copying and pasting](#copying-and-pasting)
- [The window without KRunner](#the-window-without-krunner)
- [Clipboard history](#clipboard-history)
- [Writing abbreviations with fcitx5](#writing-abbreviations-with-fcitx5)
- [The configuration file](#the-configuration-file)
- [Placeholders](#placeholders)
- [Prompts and the form](#prompts-and-the-form)
- [Filters](#filters)
- [Asking Claude](#asking-claude)
- [Quote styles](#quote-styles)
- [Formatted text](#formatted-text)
- [Finding and ordering abbreviations](#finding-and-ordering-abbreviations)
- [The bundled examples](#the-bundled-examples)
- [The settings dialog](#the-settings-dialog)
- [The help and list pages](#the-help-and-list-pages)
- [Importing from espanso](#importing-from-espanso)
- [Running from the source with uv](#running-from-the-source-with-uv)
- [Command line](#command-line)
- [Where things are saved](#where-things-are-saved)
- [Known limits and problems](#known-limits-and-problems)
- [License](#license)


## Requirements

- For the KRunner plugin: KDE Plasma 6 with KRunner (Wayland or X11). It was developed
  on Fedora with KWin on Wayland. The [window without KRunner](#the-window-without-krunner)
  works also in other desktops, like GNOME; there Plasma is not needed.
- Python 3.14 or newer, with `dbus-python` and PyGObject (`python3-dbus` and
  `python3-gobject` on Fedora). Normally they are installed already with Plasma. The
  [AppImage and the Flatpak](#appimage-and-flatpak) bring them inside, with Qt.
- Klipper (the Plasma clipboard), or else `wl-clipboard` (`wl-copy`, `wl-paste`) or
  `xclip`.

Optional things, only for some functions:

| What | For what |
|---|---|
| PyQt6 (`python3-pyqt6`) or PySide6 (`python3-pyside6`) | The settings dialog, the window without KRunner, and the form that shows all the questions of an abbreviation in one window. Without them, the questions come one by one with `kdialog`. PyQt6 is tried first. PySide6 is tried in a separate process, because it crashes when its `shiboken6` is of another version (for example one installed with pip in `~/.local` over the one of Fedora). With the variable `PY_ABBR_QT=pyside6` you can choose PySide6 (and `PY_ABBR_QT=none` works as if there were no Qt). |
| `kdialog` | Questions when there is no Qt for Python. |
| `ydotool` (with its service) | Pasting, only if the Plasma portal does not work (see below). |
| `wl-clipboard` | Formatted text (HTML) on the clipboard, and `{selection}`. |
| PyYAML (`python3-pyyaml`) | Importing espanso files. |
| `curl` | Only for the bundled examples that download BibTeX. |
| Claude Code (`claude`), or the Anthropic library (`python3-anthropic`) | [Asking Claude](#asking-claude). |


## Installing, updating and removing

    ./install.sh

The script does this:

1. It registers the runner in KRunner (`~/.local/share/krunner/dbusplugins/krunner-abbr.desktop`)
   and in D-Bus (`~/.local/share/dbus-1/services/io.github.nivaca.AbbrKRunner.service`).
   D-Bus starts the runner by itself the first time KRunner needs it, so there is nothing
   to put in autostart.
2. It creates your configuration, `~/.config/py-abbr/abbreviations.toml`, as a copy
   of the example file of the project. If the file exists already, it is never touched,
   also when it is a symbolic link (for example into Dropbox).
3. It stops the running instance and KRunner, so the new code is used from the next
   query.
4. In Plasma, it asks whether py-abbr's [clipboard history](#clipboard-history) should
   replace Klipper (answer it before with `--replace-klipper` or `--keep-klipper`).

The runner works directly from the project folder. If you move the folder, run
`./install.sh` again.

To update, get the new code and run `./install.sh` again. Your configuration stays as it
is. New example abbreviations are not added to it automatically: look in the
`abbreviations.toml` of the project and copy the ones you want.

To start again with the example configuration:

    ./install.sh --clean

This replaces `~/.config/py-abbr/abbreviations.toml` with the example. Before, it
saves your old file next to it, as `abbreviations.toml.bak-` plus the date and time. If the
file is a symbolic link, the file where it points is the one replaced.

To remove it:

    ./uninstall.sh            # removes the plugin, keeps your abbreviations
    ./uninstall.sh --purge    # removes also ~/.config/py-abbr

After changing the code yourself, it is enough to stop the runner; D-Bus starts it
again on the next query:

    pkill -f py_abbr.py


## Fedora package

The easiest is [Copr](https://copr.fedorainfracloud.org/coprs/nivaca/py-abbr/), for
Fedora 44, 45 and Rawhide; `dnf` updates it then with the rest of the system:

    sudo dnf copr enable nivaca/py-abbr
    sudo dnf install py-abbr

If you had krunner-abbr, this package replaces it. You can also make the RPM yourself:

It is possible to make an RPM, for installing it like any other program:

    sudo dnf install rpm-build rpm-sign
    ./build_rpm.py
    sudo rpm --import packaging/RPM-GPG-KEY-py-abbr
    sudo dnf install build/rpm/py-abbr-4.2.0-1.fc45.noarch.rpm

The script takes the version from `__version__` in `py_abbr.py` and the files of the
git folder (also the ones not committed yet), and leaves the packages in `build/rpm/`.
The packages are always signed with my key (the public part is
`packaging/RPM-GPG-KEY-py-abbr`), and the script checks each signature as `dnf`
does, only with this public key. Before building, it runs the tests with `%check`.
Other options:

- `./build_rpm.py --srpm` makes only the source package.
- `./build_rpm.py --release 2` for a second package of the same version.
- `./build_rpm.py --mock fedora-44-x86_64` builds it again in a clean system with `mock`,
  the best test that no dependency is missing.
- `./build_rpm.py --copr nivaca/py-abbr` sends the source package to Copr, which builds
  it for each Fedora of the project (this needs `copr-cli` and its token in
  `~/.config/copr`). `tools/release.py --publish` does it by itself after each release.

The package does not need Plasma, so it can be installed also in GNOME and other desktops
for the window; there the files for KRunner are simply not used. It recommends
`kdialog` only when Plasma is installed.

The package puts the program in `/usr/share/py-abbr`, and a command
`py-abbr` (`py-abbr --list`, `py-abbr settings`…). Your configuration is
created the first time the runner starts, from the example, and only when there is no
file (or link) yet. The files for the package are in the folder `packaging/`.

### Releases

Each release on GitHub has the RPM, a ZIP of the program (unzip it and run
`./install.sh`), the source (`.tar.gz`), an AppImage and a Flatpak (see
[AppImage and Flatpak](#appimage-and-flatpak)), each one with its signature (`.asc`), and
`SHA256SUMS` with its signature too. To check what you downloaded:

    gpg --import RPM-GPG-KEY-py-abbr
    gpg --verify SHA256SUMS.asc SHA256SUMS
    sha256sum --check --ignore-missing SHA256SUMS

The packages of a release are made with `tools/release.py`: it runs the tests (with the
Python of the system, without Qt as on Copr, and in the uv environment of `uv.lock`; this
last one needs the `-devel` packages of the uv section, or `--no-uv`), builds the
signed RPM, the ZIP, the source, the AppImage and the Flatpak, signs them and checks every signature, and keeps the
newest ones in `dist/`. With `--publish` it also publishes it, always in this order: the build on Copr first
(if it fails, nothing else is published), then the signed tag and the release on GitHub,
and last the deposit on Zenodo (`--no-zenodo` leaves it out). `--dry-run` shows the steps
first.

Every release since 4.2.0 is also kept on Zenodo, with the source and the same signed
files: [10.5281/zenodo.24735541](https://doi.org/10.5281/zenodo.24735541) (this DOI
always leads to the newest version).

Note: use the package **or** `install.sh`, not both. If both are installed, the copy of
`install.sh` in your home folder wins; run `./uninstall.sh` before installing the RPM.
The same is true for the AppImage and the Flatpak: install only one of the four.

## AppImage and Flatpak

For other Linux systems than Fedora, each release has also an AppImage and a Flatpak.
Both bring Python 3.14, Qt (PyQt6), dbus-python and PyGObject with them, so nothing must
be installed before. The programs that py-abbr only calls (`wl-clipboard`, `ydotool`,
`kdialog`, `claude`…) are not inside: they are used from the system, as with the RPM.
Your configuration is the same one, `~/.config/py-abbr/abbreviations.toml`, with any
package.

### The AppImage

`py-abbr-VERSION-x86_64.AppImage` runs on systems with glibc 2.39 and GLib 2.80 or newer
(Ubuntu 24.04, Debian 13, Fedora 40 and later). Put it in a folder where it can stay
(for example `~/Applications`), make it executable, and install it:

    chmod +x py-abbr-4.8.0-x86_64.AppImage
    ./py-abbr-4.8.0-x86_64.AppImage install

`install` does the same as `./install.sh` (see above): the runner in KRunner, the window
in the application menu, the scheme of shortcuts and your configuration, but the files
it writes run the AppImage. So if you move the AppImage, or you change it for a newer
version, run `install` again with the new file. Other commands:

    ./py-abbr-4.8.0-x86_64.AppImage app          # the window (also without arguments)
    ./py-abbr-4.8.0-x86_64.AppImage settings     # the settings dialog
    ./py-abbr-4.8.0-x86_64.AppImage --list       # the options of py-abbr, as in "Command line"
    ./py-abbr-4.8.0-x86_64.AppImage uninstall    # removes it; --purge removes also your configuration

The AppImage is made with `tools/bundle-appimage.py`. It needs `podman` or `docker`,
because dbus-python and PyGObject are compiled in an Ubuntu 24.04 container.

### The Flatpak

`py-abbr-VERSION-x86_64.flatpak` is one file, not a repository; it uses the runtime
`org.freedesktop.Platform` 26.08 of [Flathub](https://flathub.org), and Flatpak
installs it from there by itself:

    flatpak install --user py-abbr-4.8.0-x86_64.flatpak

After this, py-abbr is in the application menu, and KRunner finds it (the KRunner
service is called `io.github.nivaca.AbbrApp.KRunner` here, because a Flatpak can only
export names that start with its id). The commands are the same as `py-abbr`, after
`flatpak run io.github.nivaca.AbbrApp`:

    flatpak run io.github.nivaca.AbbrApp app --clip
    flatpak run io.github.nivaca.AbbrApp settings
    flatpak run io.github.nivaca.AbbrApp --list

Note that this Flatpak is **not a sandbox**. py-abbr pastes in other windows, watches
the clipboard, talks with KWin, Klipper and KRunner, and runs your `{cmd:}` commands, so
the Flatpak can see the whole session bus and all the files of the system, and it runs
the programs of the system (`wl-copy`, `ydotool`, `kdialog`, `xdg-open`, `claude`…) with
`flatpak-spawn --host`. With a real sandbox most of py-abbr would not work. It has no
network: to ask Claude it uses the `claude` command of the system (`[ai] backend =
"api"` needs the `anthropic` library, which is not in the Flatpak). The scheme of
shortcuts of System Settings is not installed; `app --replace-klipper` or the settings
dialog make the shortcuts.

To update it, install the new file the same way. To remove it:

    flatpak uninstall --user io.github.nivaca.AbbrApp

The Flatpak is made with `tools/bundle-flatpak.py` (it needs `flatpak-builder`), from
`packaging/flatpak/io.github.nivaca.AbbrApp.yml`, with the versions of `uv.lock`.

## First steps

Open KRunner (Alt+Space or Alt+F2) and write:

- `ex` alone: the list of all your abbreviations, with their result.
- `ex isod`: one abbreviation. Press Enter and the result is on the clipboard.
- `ex is`: after 2 letters (you can change this number), also the abbreviations that
  start with them are suggested, below the exact one.
- `ex fecha`: from 3 letters, words in the descriptions and in the keywords of the
  abbreviations are found too, a bit lower in the list, and last the words of their
  text: `ex regards` finds the abbreviation that writes "Best regards".
- `ex date iso`: with several words, the abbreviations that have all of them, in any
  order, in the name, the description, the keywords or the text.
- `ex upper hello world`: the text after the abbreviation is its *argument*. Many
  abbreviations use it, and when you don't write anything they take the clipboard.

The keyword `ex` can be changed (in the settings, `prefix`). It can be a word, like
`ex`, or a symbol, like `;`. A word needs a space after it (`ex isod`), a symbol does
not (`;isod`). With an empty keyword, the abbreviations match directly, without
anything before them. The names are not case-sensitive: `ex ISOD` is the same as
`ex isod`. When you change the keyword in the settings dialog, KRunner is restarted
(it asks for the keyword only when it starts); it comes back the next time you open it.

Results with several lines, or long ones, are shown in KRunner on up to five lines,
so you see the letter or the BibTeX entry before copying it. A result that is a web
address can be dragged with the mouse to the browser or to a document. In KRunner,
`?` shows the help of all plugins; the syntax of this one is there too.

Enter copies the result. To paste it also, write `|paste` at the end: `ex isod|paste`
(see [Copying and pasting](#copying-and-pasting)).

Every result has some buttons (with the mouse, or with Tab and the arrow keys):

- **Copy the template**: copies the abbreviation without expanding it, for example
  `{date}`. Useful when you want to reuse it somewhere.
- **Edit this abbreviation**: opens the settings dialog with this abbreviation selected.

After each copy a small desktop notification shows what was copied. You can turn this
off with `notify = false`. The abbreviations that are computed only on Enter, and the
errors, always show a notification, because you don't see their result in KRunner.


## Built-in commands

These words work always, also if you have an abbreviation with the same name:

| You write | What happens |
|---|---|
| `ex settings` | Opens the settings dialog. |
| `ex help` or `ex ?` | Opens the help page in the browser. |
| `ex list` | Opens the page with all your abbreviations, their template and their result now. |
| `ex case Some Text` | Shows *Some Text* in every case style: UPPER, lower, Title, Sentence, snake_case, camelCase, Train-Case and others (up to 20; when two styles give the same result, it is shown once). Without text, it uses the clipboard. You choose one and press Enter. |
| `ex emoji word` | Finds emoji by their names and keywords: `ex emoji star` gives ⭐ and 🌟, `ex emoji heart` ❤️ and the other hearts, `ex emoji flag colombia` 🇨🇴. Every word you write must start a word of the name or of the keywords; names first, then keywords (up to 30). It searches in English, in the language of the interface, and in the languages of `emoji_languages` (`["es"]`: `ex emoji estrella`). The variants with a skin tone come only when a word asks for them (`ex emoji thumbs up medium`). Enter copies it. The names are those of Unicode's CLDR, from Fedora's `cldr-emoji-annotation` (recommended by the package); without it, the English Unicode names of the emoji. |
| `ex char name` | Finds characters by their Unicode name, in English: `ex char alpha` gives α, `ex char e acute` gives é, `ex char em dash` gives —. Every word you write must be in the name; whole words and short names come first (up to 30). A code (`ex char U+00E9`) gives that character, and a character pasted after `char` shows its name and code. Enter copies it. |
| `ex clip` | Shows the history of the clipboard (from Klipper), up to 30 entries. `ex clip word` searches in it, without caring about upper case or accents. Enter copies the old entry again. |
| `ex \|filter\|filter text` | Applies any chain of [filters](#filters) to the text, or to the clipboard when there is no text. For example `ex \|unhyphen\|join` cleans text copied from a PDF, and `ex \|replace(" ", "_") a b c` gives `a_b_c`. |

About the filter chains: when the name of the last filter is not complete, KRunner shows
all the filters that start like that, each one with its result, so you can choose. For
example `ex |tr` shows `|train`, and `ex |` alone shows every filter. A chain that
contains `sh(…)` runs only when you press Enter, never while you are writing, so a
command is never executed half written.

If you don't use any keyword (empty `prefix`), these commands still work with `ex`.


![`emoji star` in the window: the emoji with their names and keywords](docs/img/emoji_en.png)

## Copying and pasting

Enter **copies** the result. To **paste** it too, write `|paste` at the end of the query:

    ex isod|paste           the abbreviation
    ex sig Ana|paste        also with an argument
    ex |upper|paste         a filter chain on the clipboard
    ex |upper|paste text    ... or on some text
    ex |paste               the clipboard as it is

The result says "Enter pastes", so you know before pressing Enter. Without `|paste`
nothing is pasted, only copied.

After pasting, the clipboard is as it was before: half a second later, py-abbr puts back
what you had copied (as plain text, or the picture, if it was a picture of its history),
and the pasted abbreviation does not go into the clipboard history. So you can paste an
abbreviation in the middle of copying and pasting other things. `restore_clipboard =
false` in `[settings]` (tab General) leaves the abbreviation on the clipboard, as before
4.4.0. Pasting an entry of the history is different: it stays on the clipboard, because
this is why you chose it.

For pasting, the runner must press Ctrl+V for you in the window that you were using before KRunner. For this it uses the
"remote control" portal of Plasma, so nothing extra is needed. The first time you paste,
Plasma asks if the program can control the keyboard: say yes and choose to remember it.
The permission is saved in `~/.local/state/py-abbr/portal-token`; delete this file
to be asked again.

If the portal does not work (or you said no), the runner tries `ydotool`:

    sudo dnf install ydotool
    sudo systemctl enable --now ydotool

`wtype` works in some compositors, but in KWin it normally does not. On X11, also `xdotool` is used. If
none of them works, the text stays on the clipboard and a notification explains why it
was not pasted.

**Terminals.** Most terminals paste with Ctrl+Shift+V, not Ctrl+V. Before pasting, the
runner asks KWin which window has the focus, and for these programs it uses
Ctrl+Shift+V: Konsole, Yakuake, kitty, Alacritty, foot, WezTerm, Ghostty, GNOME
Terminal and Console, Ptyxis, Tilix, Terminator, xterm, Hyper, cool-retro-term, Contour
and Rio. For other programs you can say which keys to use, in a `[paste_keys]` table:

```toml
[paste_keys]
"org.example.app" = "shift+insert"
```

The name is the window class or the desktop file name of the program (in Plasma you
can see it with the window rules dialog, "Detect window properties"). The possible keys
are `ctrl+v`, `ctrl+shift+v` and `shift+insert`. If KWin does not answer in half a
second, Ctrl+V is used.

**The cursor.** With `{cursor}` in an abbreviation you decide where the cursor ends
after pasting. For example `\emph{{{cursor}}}` pastes `\emph{}` and leaves the cursor
between the braces, ready to write. The runner does this by pressing the Left arrow the
needed number of times. When the text is only copied, `{cursor}` is simply removed.


## The window without KRunner

You can use the abbreviations also without KRunner: `py_abbr_app.py` is a small
search window with the same abbreviations, the same filters and the same configuration
file. It works in Plasma and also in other desktops, for example GNOME. It needs PyQt6
or PySide6 (see [Requirements](#requirements)).

    ./py_abbr_app.py               # from the folder of the program
    py-abbr app                    # with the Fedora package

The first time, this starts the program and shows the window. After that, the same
command shows the window again, or hides it if it is open. So the best is to give the
command a global shortcut:

- **Plasma:** in the settings dialog, tab **Window**, click in the field **Shortcut**,
  press the keys and save. A shortcut that you gave before in System Settings is shown
  there, and moves to py-abbr's own entry when you change it, so that only one opens the
  window. If another program has those keys, nothing changes, and the dialog says which.
- **GNOME:** Settings → Keyboard → Keyboard Shortcuts → Custom Shortcuts, with the
  command `py-abbr app` (or the full path of `py_abbr_app.py`).

The usual keys are **Meta+Alt+Space** for the window and **Meta+V** for the clipboard
history. The first-steps dialog (below) proposes Meta+Alt+Space already. For both at once,
in Plasma, the Fedora package and `install.sh` install a shortcut scheme: System Settings →
Shortcuts → **Import…**, and choose **py-abbr (Meta+Alt+Space, Meta+V)** in the list. It
makes two custom commands, "py-abbr window" and "py-abbr clipboard history", which run
`py-abbr app` and `py-abbr app --clip` (with `install.sh`, the `py_abbr_app.py` of the
folder). The scheme is the file `/usr/share/kcmkeys/py-abbr.kksrc` (with `install.sh`,
`~/.local/share/kcmkeys/py-abbr.kksrc`). Meta+V belongs to Klipper: free it first
(in Shortcuts, Klipper's "Show Clipboard Items at Mouse Position"). Or skip the file for
it: `py-abbr app --replace-klipper` takes Meta+V from Klipper and gives it to the
history by itself.

The very first time (when you never used py-abbr before), a small dialog **First
steps** comes before the window. It offers three things: the shortcut, starting with the
session, and (in Plasma, when Klipper keeps the clipboard) keeping the clipboard history
in py-abbr instead. **Skip** leaves all as it is; it does not come again by itself, but
`py-abbr app --welcome`, or **First Steps…** in the menu of the tray icon, shows it
again.

![The dialog First steps: the shortcut and the start with the session](docs/img/welcome_en.png)

In the window you do not write the keyword: write `isod`, `sig Ana`, `|upper text`,
`case text`, `clip word`, `settings` or `help` directly. Like KRunner, the window is only
the search line while nothing is written, and the results open below it when you start
to write (to see all the abbreviations, write `list`). Under the list you see the whole
result before copying it; for the abbreviations that ask something or run on Enter, you
see the template.

`#` alone lists all the abbreviations by group, each group under its name (the ones
without a group come last, under "General"). `#lat` lists only the groups whose name
starts with "lat", and `#lat sig` searches `sig` only in them. In a normal search, when
the results come from more than one group, they are also together under the name of
their group, as in KRunner (`group_headers = false` in `[window]` turns the names off).

| Key | What it does |
|---|---|
| Enter | Copies the result (as in KRunner, `\|paste` at the end pastes it too). |
| Ctrl+Enter | Copies the result, closes the window and pastes it in the window where you were (half a second later). |
| Ctrl+Shift+Enter | The same as Ctrl+Enter, but pastes plain text, also for an abbreviation with `format = "markdown"` or `"html"`. |
| Ctrl+C | Copies the result and leaves the window open, to copy more than one thing. If you selected text in the search line, it copies that text, as always. |
| Alt+1 … Alt+9 | Copy the result with that number (the first nine have their number at the left). |
| Tab | Completes the name of the chosen abbreviation, filter or command in the search line. |
| Up, Down, Page Up, Page Down | Move in the list. |
| Alt+T | Copies the template of the abbreviation, not the result. |
| Alt+E | Opens the abbreviation in the settings dialog. |
| Ctrl+N | Makes a new abbreviation: the settings dialog opens with it, named as the word you typed and with the text of the clipboard (if the name exists already, it opens that one). |
| Ctrl+, | Opens the settings dialog (also in the menu of the tray icon). |
| Ctrl+Up, Ctrl+Down | Bring back what you typed before (the searches after which you chose a result, the last 100), the older ones with Ctrl+Up. Only those that contain what is in the line: write `ai` and Ctrl+Up finds your earlier `\|ai(…)` chains. Typing stops it. They are kept in `~/.local/state/py-abbr/searches.json`. |
| F1 | Shows all the keys in the line under the results, or again only the few of the chosen result. |
| Esc | Closes the window. It closes also when you click somewhere else. |

Enter, Ctrl+Enter, Ctrl+C, Alt+T, Alt+E, Ctrl+N and Ctrl+, can be changed in the tab
**Keys** of the settings dialog. The line under the results shows the keys of now, but
only the ones for the chosen result, and what Enter does with it ("Enter asks, then
copies", "Enter opens"); F1 shows all of them. Esc, Tab, F1, the arrows, Ctrl+Up and Ctrl+Down and Alt+1 … Alt+9
are fixed.

The window is as tall as what it shows: the list shrinks to its results (up to `rows`),
and the preview to its text (up to `preview_lines`); it grows downwards, so the search
line stays where it was. An abbreviation that asks for something first has "…" after its
title. When nothing matches, a grey line in the list says what to try.

With the mouse: a click chooses a result, a double click copies it, the middle button
pastes it, and the right button opens a menu with all these actions. A result can also
be dragged to another program: to a document, to a mail, to the browser (an abbreviation
with `action = "open"` is dropped as a link), or a picture of the history to the file
manager. Formatted abbreviations are dropped formatted, where the program takes it. The
abbreviations that ask something, or that run on Enter, can't be dragged (they have no
result yet). Alt+click and drag,
anywhere on the window, moves it (the window has no title bar); the next time it opens,
it is again in its usual place. The letters you
typed are in bold in the results, so you see why each one is there. For abbreviations
with `format = "markdown"` or `"html"`, the preview shows the text formatted, as it
will be pasted.

The program stays running in the background, so the window opens fast. If the desktop
has a system tray, there is an icon with a menu (open, settings, help, the list of
abbreviations, quit): a small key with "ab" and three dots, in the color of the text of
your theme. The entry in the application menu has the same key, white with dark letters,
so it can be seen on light and dark menus. In GNOME the tray needs the AppIndicator extension. Without the icon, close
the program with `py_abbr_app.py --quit`.

The settings dialog has a tab **Window** only for this window. There you choose:

- the global shortcut that opens it (in Plasma; see above),
- the font and its size (or the ones of the system),
- the colors: as the system, or a theme: Breeze, Breeze Dark (the colors of KDE), Nord,
  Solarized Light, Solarized Dark, Sepia or High contrast. The theme is for the window,
  the settings dialog and the questions; the rest of the desktop stays as it is,
- the width, and how many results are seen without scrolling,
- where the window opens: centred in the upper part of the screen, like KRunner, or in the
  middle. On X11 the program puts it there itself; on Wayland a program can not do this,
  so in Plasma a small KWin script does it, and in other Wayland desktops the desktop
  decides,
- how long to wait after closing the window before pasting (0.5 seconds; make it longer
  if the paste goes nowhere),
- if the whole result is shown under the list,
- if the window closes when you click in another window,
- if the window shows, when it opens, the last five abbreviations you used (if not, it
  is only the search line until you write),
- the tray icon, and if the window starts with the session (hidden, only in the tray).

The window takes the changes at once when you save; the start with the session works
from the next login. In the file these options are in the table `[window]` (see
[The configuration file](#the-configuration-file)).

Pasting works as explained above. Only one thing is different in other desktops: in
KWin the program asks which window has the focus (for the terminals), and in X11 it
asks with `xprop`; in GNOME on Wayland nobody can tell this, so it always pastes with
Ctrl+V. For a terminal there, use Enter and paste yourself.

The window and KRunner can be used at the same time; both read the same file and count
the uses together.


## Clipboard history

py-abbr keeps its own history of what you copy, so you don't need Klipper (or any other
clipboard manager). It keeps text and pictures, and also, if you want, what you only
select (the primary selection). Write `clip` in the window to see it (or `ex clip` in
KRunner), with a word after it to search: `clip invoice`.

![The clipboard history in the window: each entry with the program where it was copied](docs/img/clipboard_en.png)

For a shortcut like Meta+V, give a global shortcut to this command, that opens the window
directly on the history:

    py-abbr app --clip              # with the Fedora package
    ./py_abbr_app.py --clip         # from the folder

In Plasma the field **Shortcut** of the tab **Clipboard**, in the settings dialog, does
it for you, as the one of the tab Window does for the window.

In the history, Enter copies an entry, Ctrl+Enter pastes it, Ctrl+P pins it (a pinned
entry is never dropped, and comes first), and Shift+Delete deletes it. The right button
has the same actions. Ctrl+N makes a new abbreviation with the text of the entry: the
settings dialog opens with it, and its braces are doubled, so they stay braces and are
not taken as placeholders.

- **Several at once.** Shift+Up and Shift+Down (or Ctrl+click, Shift+click) choose more
  than one entry; Enter copies them together and Ctrl+Enter pastes them, one a line, in
  the order of the list.
- **Edit and notes.** Alt+E opens the entry: change its text, or give it a note. The note
  is shown under the entry and `clip` finds it, so a word in a note works as a tag
  (`clip invoice` finds the entries with "invoice" in the text or in the note). Of a
  picture, only the note can be changed.
- **When and where.** Under each entry: when it was copied last, and from which program
  ("copied 5 min ago in kate"), where the desktop says it (KWin, X11).
- **Only some.** `clip img` lists the pictures, `clip pin` the pinned entries, `clip
  today` what was copied today (also `clip imagen`, `clip fijadas`, `clip hoy`). A
  word after them searches among them: `clip today invoice`.
- **From the tray.** The menu of the tray icon has the last ten copies, under **Recent
  Copies**: a click copies one again.

The history is kept by the window, so the window must be running: start it with the
session (tab Window of the settings). It is saved in
`~/.local/state/py-abbr/clipboard.sqlite3`, and the pictures beside it, in
`clipboard-images/`. Some things are never kept, or only as you say:

- **Passwords.** What a password manager (like KeePassXC) marks as secret is never kept.
- **Programs you exclude**, by their window class (tab Clipboard of the settings).
- **Big copies.** More than 5 MB is not kept (you can change it).
- **Texts you describe**, with regular expressions (tab Clipboard, "Not if it matches",
  one a line; `ignore` in the file): for example `^\d{6}$` for the codes of six digits
  that some sites send, or `(?i)iban` for anything that names an IBAN.
- **Old entries.** With "Forget after" (`max_age_days`), the entries that you did not use
  for so many days are deleted; the pinned ones stay. 0 (the default) keeps them.
- **Anything, for a while.** In the menu of the tray icon, **Pause History** keeps nothing
  for 5 minutes, an hour, or until you choose **Resume History**; the tooltip of the icon
  says it while it is paused. From a script, `py-abbr app --pause-history 10` (minutes;
  without a number, until `py-abbr app --resume-history`).

When the program that copied something closes, the clipboard is empty; py-abbr puts back
what you copied last (you can turn it off).

**How it watches the clipboard.** On Wayland it uses `wl-paste --watch` (from
wl-clipboard), which needs the "data control" protocol of the desktop: KWin and the
wlroots desktops (Sway, Hyprland…) have it. GNOME does not, so there, and on X11, a small
helper watches the clipboard of X11 (on GNOME, through XWayland). The ideas come from
CopyQ, cliphist, GPaste and other clipboard managers: see
[docs/THIRD-PARTY.md](docs/THIRD-PARTY.md).

**Klipper.** In Plasma, Klipper keeps a history too. Two programs that keep the clipboard
can step on each other, so with py-abbr's history turn Klipper off. One command does all
of it (`install.sh` asks to run it; with the RPM, run it once yourself):

    py-abbr app --replace-klipper     # or ./py_abbr_app.py --replace-klipper

It turns the Clipboard off in the system tray, takes Meta+V from Klipper and gives it to
`py-abbr app --clip` (unless another shortcut has Meta+V already: then it tells you),
sets `history = "own"`, and starts the window with the session. Klipper, which runs inside
the Plasma shell, stops entirely at the next login. To go back:

    py-abbr app --use-klipper

By hand, the same is: right click the clipboard icon in the system tray, Configure System
Tray, Entries, and Clipboard: Disabled; then in System Settings, Shortcuts, clear Meta+V of
Clipboard and give it to a new command, `py-abbr app --clip`. If you prefer Klipper,
choose "Klipper's" in the tab Clipboard of the settings (`history = "klipper"`); then
`clip` lists Klipper's history, as before.


## Writing abbreviations with fcitx5

If you write with fcitx5 (the input method), py-abbr can give your abbreviations to its
**Quick Phrase**. Then, in any program that takes fcitx5's input (LibreOffice, editors,
Konsole and other terminals), you press the Quick Phrase key, write the name, and choose
it: fcitx5 writes the text itself, without the clipboard and without pasting.

Without fcitx5, the nearest thing is the window: its global shortcut, the name, and
Ctrl+Enter, which pastes the abbreviation where you were writing.

Turn it on in the settings dialog (tab General, **fcitx5**), or in the file:

```toml
[settings]
quick_phrase = true
```

py-abbr writes then `~/.local/share/fcitx5/data/quickphrase.d/py-abbr.mb` and asks fcitx5
to read it again, each time the abbreviations change (on saving in the settings
dialog, and also when you edit the file by hand while the window app runs). That file
has the abbreviations that are always the same, and they work even when py-abbr is not
running.

For all the others (dates, the clipboard, filters, commands, prompts) py-abbr installs
also a small add-on for fcitx5, in `~/.local/share/fcitx5/addon/pyabbr.conf` and
`~/.local/share/fcitx5/lua/pyabbr/main.lua`. It needs two things:

- the package **fcitx5-lua** (`sudo dnf install fcitx5-lua`), and to restart fcitx5 once
  after installing it, so it loads the add-on (log out and in, or run `fcitx5 -rd`);
  py-abbr tells you with a notification what is missing;
- the window app running (`py-abbr app --hidden`, as it starts with the session), since
  the add-on asks it, over D-Bus, what to offer for what you write.

Then, while you write in Quick Phrase, the list has the same results as the window,
computed at that moment: `isod` gives today's date. What has to run first (a command
marked lazy, an abbreviation with questions, one that opens a page) shows a ▸; choosing
it writes nothing at once: py-abbr runs it, asks you if it must, and pastes the result
where you were writing, as Ctrl+Enter does in the window.

In Quick Phrase the space chooses the first entry, so the text for an abbreviation that
takes one goes after a colon: `tr:hello` is what `tr hello` is in the window.

Turning `quick_phrase` off removes the file and the add-on.

- The key of Quick Phrase is fcitx5's: by default Super+` or Super+;. You can change it
  in fcitx5's settings, under Addons, Quick Phrase.
- fcitx5 lists every name that starts with what you write: `si` shows `sig` and the
  others. Upper case counts there, so a name with capitals goes also in lower case
  (`GPL` and `gpl`).
- In the file go only the abbreviations that are always the same (also one that
  includes another fixed one with `{abbr:…}`), and their aliases; names with spaces
  don't go. The add-on gives the rest.
- fcitx5 waits for py-abbr's answer at each key, at most 0.3 seconds: a `{cmd:…}` that
  is slower than that gives nothing in Quick Phrase (mark it `lazy = true`, then it runs
  when chosen).
- Formatted abbreviations (`format = "markdown"`) are written as they are in the file,
  with the Markdown signs.
- Be careful in a terminal with an abbreviation of several lines: a line break there may
  run the line as a command.

## The configuration file

Everything is in `~/.config/py-abbr/abbreviations.toml`, in [TOML](https://toml.io)
format. The runner reads it again by itself after each change, from the next key you
press in KRunner. You don't need to restart anything. If the file has an error, the
runner keeps the last good version and the error appears in the settings dialog and in
the logs.

The file has these parts: `[settings]`, `[window]` (only for the window without KRunner), `[abbr]` and, if you need it, `[paste_keys]`.

### `[settings]`

```toml
[settings]
prefix = "ex"
min_prefix_chars = 2
cmd_timeout = 2.0
notify = true
rank_by_use = true
restore_clipboard = true
quick_phrase = false
fuzzy = true
language = "auto"
disabled_groups = []
```

| Setting | Default | Meaning |
|---|---|---|
| `prefix` | `"ex"` | The keyword before the abbreviations. A word needs a space after it, a symbol does not. `""` means no keyword. |
| `min_prefix_chars` | `2` | After how many letters the abbreviations that *start* with what you wrote are suggested. `0` means only exact names. Search in descriptions, keywords and texts starts at 3 letters (or this number, if it is bigger). |
| `cmd_timeout` | `2.0` | Seconds that a `{cmd:…}` or `sh(…)` can take while you write. Commands run on every key you press, so they must be fast. In the window a `{cmd:…}` runs aside: the row says "Running…" and fills when it ends, and what it gave is kept 10 seconds while you go on typing; KRunner waits for it. On Enter (for `lazy` abbreviations and prompts) they can take up to 20 seconds. |
| `notify` | `true` | A notification after every copy. |
| `rank_by_use` | `true` | The abbreviations that you use more, and more recently, come first. |
| `restore_clipboard` | `true` | After pasting an abbreviation, what was on the clipboard is put back, and the abbreviation is not kept in the history. See [Copying and pasting](#copying-and-pasting). |
| `quick_phrase` | `false` | The abbreviations without placeholders also in fcitx5's Quick Phrase. See [Writing abbreviations with fcitx5](#writing-abbreviations-with-fcitx5). |
| `fuzzy` | `true` | Also the names that have the letters you wrote, in the same order, with others between them: `mcrns` finds `macrons`. From 3 letters, after all the other matches. |
| `language` | `"auto"` | The language of the interface: `"auto"` (Spanish if your system is in Spanish, if not English), `"en"` or `"es"`. It changes the window, the settings dialog, the results in KRunner and the notifications; the help and list pages and this README are only in English. |
| `emoji_languages` | `[]` | Languages in which `emoji` also searches, as codes: `["es"]`, `["es", "fr"]`. English and the language of the interface are always searched. |
| `disabled_groups` | `[]` | Groups that are not offered in KRunner nor in the window, for example `["LaTeX"]`. |

### `[window]`

Only for the [window without KRunner](#the-window-without-krunner). The settings dialog
writes them in its tabs Window, Look and Keys.

```toml
[window]
font = ""
font_size = 0
color_scheme = "system"
width = 680
rows = 10
preview = true
hide_on_blur = true
tray_icon = true
center = false
paste_delay = 0.5
key_copy = "Return"
key_paste = "Ctrl+Return"
key_plain = "Ctrl+Shift+Return"
key_template = "Alt+T"
key_edit = "Alt+E"
key_settings = "Ctrl+,"
key_keep = "Ctrl+C"
key_new = "Ctrl+N"
key_pin = "Ctrl+P"
key_delete = "Shift+Del"
recent = false
recent_count = 10
density = "normal"
numbers = true
icons = true
alternate_rows = false
group_headers = true
key_hints = true
preview_lines = 6
preview_font = "mono"
opacity = 100
corners = "round"
border = true
shadow = true
animate = true
```

| Setting | Default | Meaning |
|---|---|---|
| `font` | `""` | A font family, for example `"Noto Serif"`. Empty is the font of the system. |
| `font_size` | `0` | The size in points. `0` is the size of the system. The search line is 30% bigger. |
| `color_scheme` | `"system"` | The color theme of the windows: `"system"`, `"breeze"`, `"breeze-dark"`, `"nord"`, `"solarized-light"`, `"solarized-dark"`, `"sepia"`, `"contrast"`, or one of the themes of Doom Emacs (from [doom-themes](https://github.com/doomemacs/themes)): `"doom-one"`, `"doom-one-light"`, `"doom-vibrant"`, `"doom-dracula"`, `"doom-gruvbox"`, `"doom-gruvbox-light"`, `"doom-tokyo-night"`, `"doom-palenight"`, `"doom-material"`, `"doom-zenburn"`, `"doom-nord-light"`, `"doom-tomorrow-day"`, `"doom-nord-aurora"`, `"doom-ayu-dark"`, `"doom-ayu-mirage"`, `"doom-ayu-light"` or `"doom-moonlight"`. The old values `"light"` and `"dark"` are read as Breeze and Breeze Dark. |
| `width` | `680` | Width of the window in pixels, from 400 to 1600. |
| `rows` | `10` | How many results are seen without scrolling, from 3 to 20; with fewer results the list is shorter. |
| `preview` | `true` | The whole result under the list. |
| `hide_on_blur` | `true` | The window closes when another window gets the focus. |
| `tray_icon` | `true` | The icon in the system tray. |
| `center` | `false` | `true`: the window opens in the middle of the screen; `false`: centred in its upper part. |
| `paste_delay` | `0.5` | Seconds between closing the window and pasting, from 0.1 to 5. |
| `recent` | `false` | `true`: when the window opens, it shows the last abbreviations used. |
| `recent_count` | `10` | How many of them (1 to 30). |
| `density` | `"normal"` | `"compact"`: one line per result, the details in grey beside the title; `"normal"`: two lines; `"roomy"`: two lines with more space. |
| `numbers` | `true` | The numbers of Alt+1…9, at the left. |
| `icons` | `true` | The icon of each result. |
| `alternate_rows` | `false` | Every other row shaded. |
| `group_headers` | `true` | The name of the group above its abbreviations, when the results come from more than one group, and always after `#`. |
| `key_hints` | `true` | The line of keys at the bottom of the window. |
| `preview_lines` | `6` | The greatest height of the preview, from 2 to 20 lines; a shorter text takes less. |
| `preview_font` | `"mono"` | The font of plain text in the preview: `"mono"` or `"window"` (the font of the window). Formatted text always uses the font of the window. |
| `opacity` | `100` | The opacity of the window, from 70 to 100 percent (on Wayland, KWin applies it). |
| `corners` | `"round"` | `"round"` or `"square"` corners. |
| `border` | `true` | A thin line around the window. |
| `shadow` | `true` | A soft shadow around the window. |
| `animate` | `true` | The window fades in when it opens and out when it closes, in about 0.15 s. It follows the speed of Plasma's animations, and doesn't move when they are turned off. Closing to paste is always at once. |
| `key_copy`, `key_paste`, `key_plain`, `key_keep`, `key_template`, `key_edit`, `key_new`, `key_settings` | `"Return"`, `"Ctrl+Return"`, `"Ctrl+Shift+Return"`, `"Ctrl+C"`, `"Alt+T"`, `"Alt+E"`, `"Ctrl+N"`, `"Ctrl+,"` | The keys of the window, as Qt writes them (`Return` is Enter). A key that Qt does not understand, or the same key for two actions, falls back to the usual one. |

A wrong value (a word where a number goes, a width of 5000) is not an error: the window
uses the nearest good value, or the default.

### `[clipboard]`

The [clipboard history](#clipboard-history). The settings dialog writes them in its tab
Clipboard.

```toml
[clipboard]
history = "own"
max_items = 200
max_size_mb = 5.0
images = true
keep_contents = true
primary = false
sync_selection = false
exclude = []
ignore = []
max_age_days = 0
```

| Setting | Default | Meaning |
|---|---|---|
| `history` | `"own"` | `"own"`: py-abbr keeps the history (the window must be running). `"klipper"`: Klipper's, as before. |
| `max_items` | `200` | Entries kept, from 10 to 5000. The pinned ones are not counted. |
| `max_size_mb` | `5.0` | Bigger copies are not kept. |
| `images` | `true` | Keep pictures too. |
| `keep_contents` | `true` | Put the last entry back when the clipboard empties. |
| `primary` | `false` | Keep also what is only selected. A selection that grows while you drag is one entry. |
| `sync_selection` | `false` | The selection and the clipboard in step: what you select is copied (a moment after you stop selecting), and what you copy is selected, so the middle button pastes it. What is selected goes into the history as a copy. |
| `exclude` | `[]` | Programs (window class or desktop file name) whose copies are not kept, for example `["org.keepassxc.keepassxc"]`. |
| `ignore` | `[]` | Regular expressions (Python syntax): a copied text that matches one of them is not kept, for example `['^\d{6}$']`. Write them between single quotes, so the backslashes stay. |
| `max_age_days` | `0` | The entries not used for so many days are forgotten (the pinned ones stay). `0`: never. |

### `[ai]`

How py-abbr asks Claude, for the `ai` field and the `ai(…)` filter. The settings dialog
writes them in its tab General (`command` and `effort` only here).

```toml
[ai]
backend = "claude-code"
model = ""
timeout = 60.0
command = "claude"
effort = ""
```

| Setting | Default | Meaning |
|---|---|---|
| `backend` | `"claude-code"` | `"claude-code"`: the `claude` command of Claude Code, with your account; no key. `"api"`: the Anthropic API, with its Python library; it needs a key, and each request is paid. |
| `model` | `""` | Empty: the default of the backend (for the API, `claude-opus-5-5`). For the command also the short names, like `sonnet`. |
| `timeout` | `60.0` | Seconds to wait for the answer, from 5 to 600. |
| `command` | `"claude"` | The `claude` command, with its full path if it is not in the PATH. |
| `effort` | `""` | Only for the API: `"low"`, `"medium"`, `"high"`, `"xhigh"` or `"max"`. Empty: the default of the model. Lower is faster. |

### `[abbr]`

Each abbreviation is either a simple line:

```toml
[abbr]
em = "—"
isod = { text = "{date}", description = "Today's date (ISO)" }
```

or a table with more fields:

```toml
[abbr.logeion]
text = "https://logeion.uchicago.edu/{input|strip|urlencode}"
description = "Look up a Latin or Greek word in Logeion"
icon = "accessories-dictionary"
action = "open"
group = "Lookup"
```

Simple lines must come before the tables, because this is how TOML works. Long texts
can use three quotes, `"""…"""` (with escapes) or `'''…'''` (literal, without escapes;
very practical for LaTeX).

All the fields of an abbreviation:

| Field | Meaning |
|---|---|
| `text` | The template: normal text, with [placeholders](#placeholders) between braces. The only field that is required. |
| `description` | Shown under the result in KRunner, and searched from 3 letters. |
| `icon` | Name of an icon of the theme, for example `edit-paste`, `view-calendar`, `accessories-dictionary`. |
| `lazy` | `true`: the result is computed only when you press Enter, not while you write. For slow things, like downloads. KRunner shows the description instead of the result. |
| `fallback` | `true`: offered when a search finds nothing, with all that was typed as its text (its argument or `{input}`): a web search, a dictionary, Claude. Only for abbreviations that take a text. The example `web` has it. |
| `keywords` | Other words that find this abbreviation: `keywords = "fecha hoy"` or a list. |
| `aliases` | Other names for the same abbreviation: `aliases = ["today", "hoy"]`. A real name of another abbreviation always wins over an alias. |
| `group` | The heading in KRunner and the section in `ex list`. Whole groups can be disabled. |
| `format` | `"markdown"` or `"html"`: copied as formatted text. See [Formatted text](#formatted-text). |
| `action` | `"open"`: Enter opens the result (a web page, a file or a folder) instead of copying it. |
| `when` | A regular expression. When the clipboard matches it, writing only `ex` shows this abbreviation first. |
| `apps` | Programs (window class or desktop file name), like `["kate", "org.kde.kile"]`: the abbreviation is offered only when you write in one of them, and comes first there when you write only `ex`. Only in Plasma, where KWin says which program it is; elsewhere it is offered everywhere. |
| `propagate_case` | `true`: the result follows how you write the name. `ex Sig` gives it Capitalized, `ex SIG` in UPPERCASE. |
| `ai` | An instruction for Claude. When you press Enter, the text goes to Claude with it and the answer is pasted or copied. Without `text`, the text is what you write after the name, or else the clipboard. See [Asking Claude](#asking-claude). |

### `[paste_keys]`

Programs that paste with other keys, see [Copying and pasting](#copying-and-pasting).


## Placeholders

A placeholder is a word between braces that is replaced when the abbreviation expands.
All of them can be followed by [filters](#filters): `{clipboard|upper}`.

### Dates and times

| Placeholder | Result |
|---|---|
| `{date}` | Today, `2026-10-28`. |
| `{time}` | Now, `14:05`. |
| `{now}` | Date and time, `2026-10-28T14:05:09`. |
| `{date:%d/%m/%Y}` | Any format of [strftime](https://strftime.org) after the colon: `28/10/2026`. `%-d` gives the day without zero. |
| `{date+1d}` | With offsets: `s` seconds, `m` minutes, `h` hours, `d` days, `w` weeks, `mo` months, `y` years. They can be combined: `{now+1w-2h:%c}`. |
| `{date@es:%A %d de %B}` | Names of days and months in another language: *miércoles 28 de octubre*, also if your desktop is in English. Any installed locale works (`es`, `es_CO`, `de`, `fr`, `it`…). With offsets: `{date+1d@es:%A}`. |

### Typed text and clipboard

| Placeholder | Result |
|---|---|
| `{arg}` | All the text written after the abbreviation: in `ex gh octocat` it is `octocat`. |
| `{arg:default}` | The same, but with a value when nothing was written. |
| `{arg1}`, `{arg2}`… | Single words of the written text. The last one that is used takes all the rest. With "double quotes" a word can have spaces. `ex cit Cicero Off. 1.3` with `{arg1}, \textit{{{arg2}}} {arg3}` gives `Cicero, \textit{Off.} 1.3`. |
| `{clipboard}` | What is on the clipboard now. |
| `{clipboard:2}` | An older entry of the Klipper history: `2` is the one before the current, `3` the one before that, and so on. |
| `{input}` | The written text if there is some, if not the clipboard. Most transformation examples use this one, so they work in both ways. |
| `{selection}` | The text that is selected (highlighted) on the screen, without copying it before. |

### Prompts (they ask you something when you press Enter)

| Placeholder | Result |
|---|---|
| `{ask:Label}` | A line of text. `{ask:Label=default}` gives a value already written. |
| `{asktext:Label}` | Several lines of text. |
| `{choose:Label=a, b, c}` | A list to choose one option. An option with a comma goes between "double quotes". |
| `{opt:Label}…{/opt}` | A checkbox: when it is ticked the text between the two tags stays, if not it goes away. `{opt:Label=yes}` starts ticked. |
| `{askdate:Label}` | A calendar to pick a date. It gives `2026-10-28`; the filter `datefmt` changes the format. |

More about them in [Prompts and the form](#prompts-and-the-form).

### Other placeholders

| Placeholder | Result |
|---|---|
| `{abbr:name}` | The result of another abbreviation. Like this a signature or a header lives in only one place. If they include each other in a circle, you get an error, not an infinite loop. |
| `{cursor}` | Where the cursor ends after pasting. |
| `{random:a, b, c}` | One of the options, by chance. |
| `{calc:2*(3+4)}` | Arithmetic, see the filter `calc`. |
| `{uuid}` | A random UUID. |
| `{env:USER}` | An environment variable. |
| `{cmd:command}` | What a shell command prints. Inside the command, `$ABBR_ARG` has `{arg}`, `$ABBR_INPUT` has `{input}`, and `$ABBR_ASK1`, `$ABBR_ASK2`… have the answers to the prompts (`$ABBR_ASK` is the first one). |
| `{{` and `}}` | Literal braces. `\emph{{{input}}}` gives `\emph{text}`. |

A placeholder cannot contain `{` or `}` inside it. If you need them in a command, put
the command in a small script and call the script.


## Prompts and the form

When an abbreviation has one or more prompts (`{ask}`, `{asktext}`, `{choose}`, `{opt}`,
`{askdate}`), KRunner does not show the result; it shows the description, and the
questions come when you press Enter. All of them appear together, in one small window
(this needs PyQt6 or PySide6; without them, `kdialog` asks them one after the other). If you
cancel, nothing is copied.

![The form of the bundled `letter`: a name and a message](docs/img/form_en.png)

The same label is asked only once, also when it is used several times. So
`Dear {ask:Name}, … {ask:Name}` asks for the name one time. The prompts inside an
abbreviation included with `{abbr:…}` go in the same form.

The answers can pass through filters (`{ask:Title|titulo}`), and the shell commands
receive them in `$ABBR_ASK1`, `$ABBR_ASK2`… There is a filter `silent` for the case when
you want to ask something only for a command, without writing it in the result.

An example, the bundled `cover`:

```toml
[abbr.cover]
text = """Dear {ask:Name},

please find attached my application for the {ask:Position} position.{opt:Mention CV=yes} My CV is attached as well.{/opt}

{abbr:signoff}"""
```


## Filters

Filters go after a placeholder, with `|`, and they can be chained from left to right:
`{clipboard|unhyphen|join}`, `{date:%Y|roman}`. Some filters take arguments between
parentheses. Arguments with spaces or commas go between double quotes:
`replace(" ", "_")`. Inside `{cmd:…}`, write the shell pipes with spaces (`a | sort`),
so they are not taken as filters.

The same filters work in KRunner without an abbreviation: `ex |upper|join some text`.

**Case of letters**

| Filter | What it does |
|---|---|
| `upper`, `lower` | UPPERCASE, lowercase. |
| `title` | English Title Case, with the usual rules: small words like *of*, *the*, *and* stay in lower case, and words like *iPhone* or *NASA* are not changed. |
| `titulo` | Spanish title: only the first word with capital (*El nombre de la rosa*). Names and acronyms (ONU) stay, but only when the rest of the text is in lower case; in a text Where Every Word Has Capital it is not possible to know which are names. |
| `sentence` | Sentence case: capital at the start and after `.`, `!`, `?`. |
| `capitalize` | Capitalize Every Word, without rules. |
| `swapcase` | Changes upper to lower and the opposite. |
| `alternating`, `randomcase` | aLtErNaTiNg and rAnDOm case. |

**Styles for identifiers.** These split the text in words (also `camelCase` and
`HTTPResponse`), remove accents and join the words again:
`snake` (snake_case), `kebab` (kebab-case), `constant` (CONSTANT_CASE), `dot`
(dot.case), `camel` (camelCase), `pascal` (PascalCase), `train` (Train-Case), `ada`
(Ada_Case), `cobol` (COBOL-CASE), `path` (path/case), `flat` (flatcase), `space`
(*parse http response*) and `start` (*Parse HTTP Response*, the acronyms stay).

**Cleaning text**

| Filter | What it does |
|---|---|
| `join`, `join(sep)` | Joins the lines with a space, or with `sep`. |
| `unhyphen` | Joins again the words cut with a hyphen at the end of a line (typical in PDFs). |
| `squeeze` | Many spaces become one. |
| `strip` | Removes spaces and line breaks at the start and at the end. |
| `replace(old, new)` | Replaces a text by another one. |
| `sub(pattern, repl)` | The same with a regular expression (Python syntax, `\1` for groups). |
| `deaccent` | Removes accents and other diacritics: *café* → *cafe*. |
| `slug` | For URLs and file names: *Café: the Menu!* → *cafe-the-menu*. |

**Lines and lists**

| Filter | What it does |
|---|---|
| `sort`, `sort(reverse)` | Sorts the lines in a natural way (2 before 10), without caring about case or accents. |
| `sortitems(", ")` | Sorts a list in one line: *pear, apple* → *apple, pear*. `sortitems(";", reverse)` for the other order. |
| `uniq` | Removes repeated lines. |
| `reverse` | Inverts the order of the lines. |
| `shuffle` | Mixes the lines. |
| `number` | Numbers the lines that are not empty: 1. 2. 3. |

**Encodings and numbers**

| Filter | What it does |
|---|---|
| `urlencode`, `urldecode` | Percent encoding for URLs. |
| `base64`, `unbase64` | Base64. |
| `utf16` | Turns UTF-16 code units into normal (UTF-8) text: `\uD83D\uDE00` inside a text, or only the units, like `D83D DE00` or `U+00E9`, become 😀 and é. Surrogate pairs are joined; a unit left alone becomes �. |
| `latex` | Escapes the special characters of LaTeX: `& % $ # _ { } ~ ^ \`. |
| `roman`, `unroman` | 2026 ↔ MMXXVI. |
| `calc` | Calculates: `+ - * / // % **`, parentheses, `round(x, n)` and `abs(x)`. A comma is read as decimal point when there is no point (`1,5*2` → `3`). Only arithmetic is accepted, nothing else. |
| `datefmt(format)`, `datefmt(format, language)` | Changes the format of a date written as `2026-10-28` (for example the answer of `{askdate}`): `datefmt(%A %-d de %B, es)`. |

**Latin**

| Filter | What it does |
|---|---|
| `nomacrons` | Removes macrons and breves (*āmīcus* → *amicus*), other accents stay. |
| `noligatures` | *æ œ* → *ae oe*. |
| `latinize` | Everything for searching and comparing texts: ligatures, macrons, breves and diaereses out (*poëta* → *poeta*), v → u and j → i. The opposite (ae → æ) is not offered, because it can't be done well: *poeta*, *aer*. |
| `vtou`, `jtoi` | Only v → u, or only j → i. |

**Quotes**

| Filter | What it does |
|---|---|
| `quotes(from, to)` | Converts one style of quotes into another; see [Quote styles](#quote-styles). |
| `smartquotes` | Straight quotes → typographic ones, also apostrophes. |
| `straightquotes` | Typographic quotes and guillemets → straight ones. |

**Counting and others**

| Filter | What it does |
|---|---|
| `stats` | "12 words · 70 characters · 2 lines". |
| `words`, `chars` | Only the number of words, or of characters. |
| `silent` | Gives nothing. For an `{ask}` that is used only by a later `{cmd}`. |
| `sh(command)` | Passes the text through a shell command, for example `sh(sort -u)`. |
| `ai(instruction)` | Sends the text to Claude with the instruction and gives its answer, for example `ai(Translate into Spanish)`. Only when you press Enter; see [Asking Claude](#asking-claude). |

The help page (`ex help`) has an example for each filter, computed in the moment.


## Asking Claude

An abbreviation can send a text to Claude with an instruction and paste the answer. For
example, to write better English:

```toml
[abbr.rtben]
ai = "Reformulate this better in English. Give only the new text."
description = "Reformulate in better English"
```

Copy the text, write `ex rtben` and press Enter: a notification says that py-abbr is
asking Claude, and some seconds later the answer is pasted (or only copied, like other
abbreviations). With `ex rtben some text`, it sends the written text instead of the
clipboard. In fcitx5 it works as the abbreviations that ask something: choose it in the
Quick Phrase list, and py-abbr pastes the answer.

When the abbreviation has also a `text`, its expansion is what goes to Claude. So
`text = "{selection}"` sends the selected text, without copying it before. And the filter
`ai(…)` does the same inside any template or chain: `ex |ai(Translate into Spanish)` sends
the clipboard, and `{input|ai(Make it shorter)|smartquotes}` continues with other filters
after the answer.

The text leaves your computer only when you press Enter. While you write, KRunner, the
window and fcitx5 show only the description (and "press Enter to ask Claude"), and the
help and list pages never send anything. Don't use it with texts that must not leave your computer.

There are two ways to reach Claude (`[ai] backend`, or the tab General of the settings):

- **The `claude` command** (the default). It is [Claude Code](https://code.claude.com),
  with your account: if `claude` works in a terminal, this works too, with no key. py-abbr
  runs it without tools, without saving the session and without your settings
  (`claude -p --tools "" --no-session-persistence --setting-sources ""`), so it only
  answers. It takes some seconds more to start.
- **The Anthropic API.** It needs the Python library (`sudo dnf install
  python3-anthropic`, or `uv sync --extra ai` from the source) and a key, in
  `ANTHROPIC_API_KEY` or saved with `ant auth login`. Each request is paid, by its
  length. If a safety check of Claude declines the request, the API tries another model by
  itself.

Errors (no `claude` command, no key, no answer in `timeout` seconds, no internet) come as
a notification, and nothing is copied.

## Quote styles

For `quotes(from, to)`. The styles are: `straight` "…", `straight-single` '…',
`double` “…”, `single` ‘…’, `guillemets` «…», `single-guillemets` ‹…›, `french` « … »
(with narrow non-breaking spaces inside), `low` „…“ and `low-single` ‚…‘. You can
also give a pair directly, like `«»`.

With several pairs, all are converted in one pass. This is important for nested quotes:
`quotes(guillemets, double, double, single)` converts «a “b” c» into “a ‘b’ c”
correctly, without converting the new double quotes again.


## Formatted text

With `format = "markdown"`, the abbreviation is copied as formatted text (HTML), so
`**bold**`, `*italics*`, `` `code` ``, `[links](https://…)`, headings with `#` and
lists with `-` or `1.` arrive with their format in programs like Thunderbird,
LibreOffice or the editors in the browser. With `format = "html"` you write the HTML
yourself. When the paste goes into a terminal, the plain text is used.

There is one limit: on Wayland, `wl-copy` offers the HTML to all programs, also to the
ones that want plain text. So, if you paste a formatted abbreviation in a field of
plain text (not a terminal), you will see the HTML tags. Also, `{cursor}` is ignored in
formatted text.


## Finding and ordering abbreviations

- **Names and aliases.** Exact name or alias first, then (after `min_prefix_chars`
  letters) the ones that start like that.
- **Descriptions and keywords.** From 3 letters, the words of the descriptions and the
  `keywords` are searched too, without caring about accents. They come after the names.
- **The text.** Then the words of the text of each abbreviation (without its `{…}`):
  the row says "in the text". A word is found at the start of a word only: `day` does not
  find "today".
- **Typos while you type.** From 4 letters, a name whose start has a typo is found
  before you finish it: `signf` and `sgino` find `signoff` (one typo in four letters; two
  swapped letters are one typo).
- **Closer names first.** Among names found alike, the one that the typed letters cover
  more goes first: `isod` before `isodt`.
- **When nothing matches.** The abbreviations with `fallback = true` are offered, with all
  that you typed as their text: `ex lucidus sidera` offers to search the web for
  "lucidus sidera" (the example `web`). The row says "nothing else matches".
- **Several words.** `date iso` finds the abbreviations that have both words, in any
  order, in the name, the description, the keywords or the text. When the first word is
  an abbreviation that takes an argument, it is still found first, with the rest as its
  argument.
- **Use.** With `rank_by_use = true`, in each of these levels the abbreviations that you
  use more and more recently come first. A use of one month ago counts half as a use of
  today. The counts are in `~/.local/state/py-abbr/usage.json`.
- **Clipboard.** When you write only the keyword, the abbreviations whose `when`
  matches the clipboard come first, with "matches the clipboard" under them. For
  example, with a DOI copied, `ex` shows `bib` and `doi` at the top.
- **Groups.** `group = "LaTeX"` puts the abbreviation under this heading in KRunner and
  in `ex list`. `disabled_groups = ["LaTeX"]` hides the whole group from KRunner; other
  abbreviations can still include them with `{abbr:…}`.
- **Fuzzy.** With `fuzzy = true` (the default), from 3 letters also the names that have
  your letters in the same order, with others between, are found: `ex mcrns` finds
  `macrons`, with "the letters of “mcrns”" under it. The first letter must be the same.
  They come last, the closest first.
- **Programs.** An abbreviation with `apps = ["kate"]` is offered only when you were
  writing in Kate (in KRunner or in the window), and comes first there in the list of
  `ex`. A small KWin script tells py-abbr which program has the focus; it is loaded only
  when some abbreviation has `apps`. To know the name of a program, use the one of
  `[paste_keys]`: its window class or its desktop file name.
- **Case.** With `propagate_case = true`, `ex Sig` gives the result with capital and
  `ex SIG` all in capitals.


## The bundled examples

The example file (`abbreviations.toml` in the project) has around 90 abbreviations. They
are also a good documentation of the syntax. Some of them:

- **Dates:** `isod` (also `today`), `isodt`, `isot`, `ts` (for file names), `tmrw`,
  `yday`, `nweek`, `dmy`, `longd`, `week`, `epoch`, `fecha` (in Spanish), `on next
  friday` (a date in plain English, with `date -d`), `days` (days until a date), `due`
  (date picker).
- **Case and identifiers:** `title`, `lower`, `upper`, `sentence`, `caps`, `swap`,
  `snake`, `kebab`, `camel`, `pascal`, `const`, `slug`.
- **Cleaning:** `join`, `unwrap` (text copied from a PDF), `sort`, `sortr`, `sortu`,
  `sortc`, `numl`, `wc`.
- **Quotes:** `g2d`, `d2g`, `g2s`, `d2s`, `smartq`, `straightq`, `quote`, `guil`.
- **LaTeX and Markdown:** `emph`, `emc` (with the cursor inside), `cite`, `citep` (asks
  for the page), `cit` (`ex cit Cicero Off. 1.3`), `latex`, `mdlink`.
- **Latin:** `annus`, `roman`, `unroman`, `macrons`, `logeion`.
- **Spanish:** `fecha`, `rae`, `guil`.
- **Bibliography:** `bib` (BibTeX for a typed or copied DOI, computed on Enter),
  `askdoi` (asks for the DOI), `doi` (opens the article).
- **Letters and mail:** `letter`, `cover`, `signoff`, `greet`, `sig`, `mdsig`
  (formatted), `mail`.
- **Symbols:** `em`, `en`, `sect`, `para`, `check`, `copy`, `crme`, `reg`, `tm`, `deg`,
  `dag`, `ddag`, `bullet`, `ell`, `times`, `nbsp`, `nnbsp` and more.
- **Others:** `uuid`, `me`, `kernel`, `gh`, `coin`, `calc`.


## The settings dialog

`ex settings`, or `./py_abbr_settings.py` (needs PyQt6 or PySide6). Put the mouse over
an option (its name or its field) to read what it does. It opens on the tab you used
last, as long as the app runs (after a new start, on General); opened on an
abbreviation (Alt+E, Ctrl+N), on the tab of the abbreviations.

![The tab Abbreviations of the settings dialog](docs/img/settings_abbreviations_en.png)

- **General:** the language (English or Spanish), suggestions, command timeout, how to
  ask Claude, notifications, ranking by use, fuzzy search, disabled groups, the languages of the emoji.
- **Abbreviations:** the list on the left (with a filter, and a menu for its order: by
  group, as in the file, by name, newest first, most used, last used; it changes only
  the list, the file keeps its order), and on the right all the
  fields of the selected one, a menu "Insert Placeholder" with all the placeholders and
  filters, a field for testing the argument, and a preview that is updated while you
  write. For the abbreviations that ask something or that are `lazy`, the button
  **Run Now** opens the form and shows the result. The right click on an abbreviation
  of the list duplicates it, removes it, or **suggests it for the examples** (see
  below).
- **Window:** the options of the window without KRunner, with its global shortcut (see
  above).
- **Look:** the font, the colors, and how the list looks.
- **Keys:** the keys of the window.
- **Clipboard:** the clipboard history, and the shortcut that opens it.
- **KRunner:** the trigger keyword, the only option that is only for KRunner.

Saving writes the whole file again and keeps the previous version as
`abbreviations.toml.bak`. It keeps also a dated copy in `~/.local/state/py-abbr/backups/`
(the last 20, and only when the file changed). **Restore…**, in the row Backups of
the tab General, loads one of them in the dialog; it is written only when you save, so you can
look at it first.

**Save to a File…** and **Load from a File…**, in the same row, keep your settings
and abbreviations in a file of your choice: to have a copy apart, or to take them to
another computer. Loading a file asks whether to take everything, only the settings
(your abbreviations stay) or only the abbreviations (your settings stay); as with a
backup, nothing is written until you save. The global shortcuts (they are in Plasma)
and the start with the session are not in the file.

Be careful: the comments that you wrote by hand in the file
are lost when the dialog saves it (the comments at the start, with the reference, are
written again).

### Suggesting an abbreviation for the examples

If you wrote an abbreviation that can be useful for other people, the right click on it,
**Suggest for the Examples…**, proposes it for the examples that py-abbr brings
(`abbreviations.toml`). A small window shows it as TOML, so you can correct it; if
something looks personal (an email address, a long number) it says so. **Open on
GitHub** opens a new issue of py-abbr in your browser, with the text already there.
Nothing is sent by py-abbr: you read it on GitHub and submit it, or close the page. You
need a GitHub account for that, but py-abbr does not ask for it. An abbreviation too
long for the address of the page goes to the clipboard, to paste it in the issue.

The suggestions are taken into the examples with `tools/examples.py`, which uses the
`gh` command:

    python3 tools/examples.py list          # the open suggestions, with what to look at
    python3 tools/examples.py show 12       # one of them, whole
    python3 tools/examples.py add 12 15     # written at the end of abbreviations.toml
    python3 tools/examples.py close 12 15 --commit abc1234   # once published, with thanks

`list` says when a suggestion runs a command, reads a file or a variable, has a web
address, asks Claude, or has a name already in the examples, since what goes in the
examples runs on everyone's computer. `add` refuses a name already there (unless
`--replace`) and anything that is not only abbreviations; it does not commit. A pull
request that changes `abbreviations.toml` is listed too, with the `gh pr checkout` to
look at it.


## The help and list pages

`ex help` and `ex list` open two HTML pages in the browser. They are generated in the
moment from the code and from your configuration, so they are always up to date.

- **Help:** how to use it, all the placeholders (with the result now, when it makes
  sense), all the filters with an example each, the quote styles and the configuration.
- **List:** a summary, a search field (names, descriptions, keywords, aliases, groups
  and templates), buttons for showing only some kinds (take typed text, use the
  clipboard, ask for input, run on Enter, formatted, open links, clipboard
  suggestions, run commands, errors), and a table with the template (with colours and
  links), the result now, an example with typed text, the questions of the form, and
  how many times you used each one. You can sort it by group or by use, and a click on
  a name copies what you must write in KRunner.

When an abbreviation does not work with what you have now on the clipboard (for example
`roman` with a date), the page says it in grey, it is not marked as an error.


## Importing from espanso

[espanso](https://espanso.org) is another program for abbreviations, with many shared
packages. You can bring its files here:

    ./py_abbr.py --import-espanso base.yml            # shows the result
    ./py_abbr.py --import-espanso base.yml --write    # adds it to your configuration

What is converted: triggers (`:date` becomes `date`; with several triggers, the first
one), `replace`, `markdown` and `html`, the cursor `$|$`, forms with their fields, and
the variables `echo`, `date` (with format and offset), `clipboard`, `shell`, `script`,
`choice`, `match` and `form`. What is not converted is skipped, with the reason:
regex triggers, images, the variable `random`, global variables, commands that contain
braces, and names that you have already. With `--write` the old configuration is kept
as `abbreviations.toml.bak`.


## Running from the source with uv

The folder is also a [uv](https://docs.astral.sh/uv/) project, for running and testing the
program without installing it. uv makes its own environment in `.venv`, with all the
libraries (Python 3.14 or later). dbus-python and PyGObject are compiled there, so they
need these packages once:

    sudo dnf install dbus-devel gobject-introspection-devel cairo-gobject-devel

Then, in the folder:

    uv sync                          # makes .venv; --extra espanso adds PyYAML
    uv run py_abbr_app.py            # the window
    uv run py_abbr_settings.py       # the settings dialog
    uv run py_abbr.py --expand ex isod
    uv run tools/test.py             # the tests

The PyQt6 of uv brings its own Qt, so the windows look like Fusion and not like the style
of your desktop. To try it beside the installed one, which may be running, add `--no-tray`:
`uv run py_abbr_app.py --no-tray`.

The pictures of this README and of the manuals are made with `uv run python
tools/screenshots.py`, in English and in Spanish, without a screen and with the bundled
examples (never your own configuration). The manuals are LaTeX files, built with
LuaLaTeX: `cd docs && latexmk MANUAL_en.tex MANUAL_es.tex`.

## Command line

    ./py_abbr.py --list                  # all abbreviations with their result now
    ./py_abbr.py --expand ex gh octocat  # what KRunner shows for "ex gh octocat"
    ./py_abbr.py --page help             # writes the help page and prints its path
    ./py_abbr.py --import-espanso FILE [--write]

With `--expand`, the prompts are asked in the terminal.

The tests run with `python3 tools/test.py`: every test file in a process of its own, all at
the same time. They use a copy of the example configuration and never touch your clipboard.

    ./py_abbr_app.py [--hidden | --show | --clip | --no-tray | --quit]   # the window
    ./py_abbr_app.py --welcome      # the first steps again
    ./py_abbr_app.py --pause-history [MINUTES] | --resume-history   # the clipboard history
    ./py_abbr_app.py --replace-klipper | --use-klipper   # the clipboard history in Plasma

`--no-tray` starts, this time, a program of its own: it does not pass to the one that is
running (so a version from the source can be tried without closing the installed one), it
has no tray icon whatever the settings say, and it ends when its window closes (after the
paste or the question it was doing). It can not go with `--hidden`.


## Where things are saved

| File | What |
|---|---|
| `~/.config/py-abbr/abbreviations.toml` | Your abbreviations and settings. |
| `~/.config/py-abbr/abbreviations.toml.bak` | The previous version, after saving with the dialog or importing. |
| `~/.local/state/py-abbr/clipboard.sqlite3` | The clipboard history (and its pictures in `clipboard-images/`). |
| `~/.local/state/py-abbr/usage.json` | How many times and when you used each abbreviation. |
| `~/.local/share/fcitx5/data/quickphrase.d/py-abbr.mb` | Your fixed abbreviations for fcitx5's Quick Phrase, only with `quick_phrase = true`. |
| `~/.local/state/py-abbr/added.json` | When each abbreviation appeared, for the order "Newest first" of the settings dialog. The ones that were there before 4.5.0 have no date and come last. |
| `~/.local/state/py-abbr/dialog.json` | The order chosen for the list of the settings dialog. |
| `~/.local/state/py-abbr/backups/` | The dated copies of your file, the last 20 (settings dialog, Backups: Restore…). |
| `~/.cache/py-abbr/` | The help and list pages, and a small KWin script for knowing the active window. |
| `~/.local/share/krunner/dbusplugins/krunner-abbr.desktop` | The registration in KRunner. |
| `~/.local/share/dbus-1/services/io.github.nivaca.AbbrKRunner.service` | The registration in D-Bus. |
| `~/.local/share/applications/io.github.nivaca.AbbrApp.desktop` | The window without KRunner, in the application menu. |
| `~/.local/share/icons/hicolor/scalable/apps/io.github.nivaca.AbbrApp.svg` | Its icon in the menu. |


## Known limits and problems

- **Nothing is pasted.** The notification says what failed. If you said no to the
  Plasma question, restart the runner (`pkill -f py_abbr`) to be asked again, or
  install `ydotool` and enable its service.
- **In a terminal, the paste does nothing.** Probably the terminal is not in the list;
  add it in `[paste_keys]` with `ctrl+shift+v`. To see what py-abbr does when it pastes
  (which window it found, which keys it sent and how), start it with `PY_ABBR_DEBUG=1`,
  e.g. `PY_ABBR_DEBUG=1 py-abbr app`: it writes a line for each step in the terminal.
- **HTML tags appear when pasting.** It is the limit of formatted text on Wayland,
  explained above.
- **`{selection}` gives the old text of KRunner.** When KRunner opens, it can select the
  previous search, and then this is the selection. In this case select the text again,
  or in the KRunner settings tell it to not keep the last search.
- **A command is slow.** Commands run on each key you press, with a limit of
  `cmd_timeout` seconds. The window runs them aside and doesn't wait; KRunner does.
  For slow ones (downloads), put `lazy = true`.
- **Changes in the code are not used.** The runner keeps running; stop it with
  `pkill -f py_abbr.py` and it starts again on the next query.
- **The comments in my file disappeared.** The settings dialog writes the file again;
  if you prefer your comments, edit the file by hand.


## License

Copyright (C) 2026 Nicolas Vaughan.

This program is free software: you can redistribute it and/or modify it under the terms
of the GNU General Public License as published by the Free Software Foundation, either
version 3 of the License, or (at your option) any later version.

It is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See
the GNU General Public License for more details. You have a copy in the file
[`LICENSE`](LICENSE); if not, see <https://www.gnu.org/licenses/>.

The software it uses, and the data taken from other free projects (the colors of
Breeze, Nord and Solarized), are listed with their authors and licences in
[docs/THIRD-PARTY.md](docs/THIRD-PARTY.md).

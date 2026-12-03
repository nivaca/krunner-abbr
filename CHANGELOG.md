# Changelog

All notable changes to py-abbr, called krunner-abbr until 3.0.0. The
releases are on [GitHub](https://github.com/nivaca/py-abbr/releases) and,
since 4.2.0, on [Zenodo](https://doi.org/10.5281/zenodo.24735541).

## 4.8.0 — 2026-12-03

- **An AppImage and a Flatpak**, in each release on GitHub, signed like the
  rest. The AppImage brings its own Python 3.14, PyQt6, dbus-python and
  PyGObject; `py-abbr-4.8.0-x86_64.AppImage install` registers it in
  KRunner, in the application menu and in the shortcuts. The Flatpak
  (`flatpak install --user py-abbr-4.8.0-x86_64.flatpak`) uses the runtime
  of Flathub, `org.freedesktop.Platform` 26.08. It is not a real sandbox:
  it sees the session bus and the files of the system, and runs `wl-copy`,
  `ydotool`, `kdialog` and the other programs on the system with
  `flatpak-spawn --host`, so that it can do all that the RPM does. All the
  packages share the configuration in `~/.config/py-abbr`.
- `tools/bundle-appimage.py` and `tools/bundle-flatpak.py` make them, and
  run the tests with the Python of each package; `tools/release.py` makes
  both (`--no-appimage` and `--no-flatpak` leave them out).
- `install.sh` can write the commands of the AppImage in the files it
  makes, instead of the Python of the folder.

## 4.7.1 — 2026-12-02

- **A user manual**, in English and in Spanish (`docs/MANUAL_en.pdf`,
  `docs/MANUAL_es.pdf`): everything the README says, ordered as a manual,
  with pictures of the window and of each tab of the settings, a table of
  the keys and an index. The RPM installs both with its documentation.
- **Pictures** in the README, and `tools/screenshots.py`, that makes them
  in both languages without a screen, from the bundled examples.

## 4.7.0 — 2026-12-02

- **Emoji by name.** `emoji star` lists ⭐, 🌟, 🌠 and the other emoji
  whose name or keywords have the words typed; Enter copies one. The
  names are Unicode's (CLDR, from Fedora's `cldr-emoji-annotation`,
  now recommended by the package), in English, in the language of the
  interface, and in those of the new setting `emoji_languages`
  (`["es"]`: `emoji estrella`); accents don't matter. Skin tones appear
  only when a word asks for them (`emoji thumbs up medium`), and flags
  by their country (`emoji flag colombia`). Ordinary symbols are left
  to `char`. In KRunner too. In the window each row shows its emoji
  large, as its icon; where Qt cannot draw the colour emoji font (the
  PyQt6 installed with pip), it is drawn in black and white, and a flag
  as its country code.

## 4.6.1 — 2026-12-02

- **A wider search.** The words of the text of an abbreviation are
  searched too, after its name, description and keywords (`regards`
  finds the one that writes "Best regards"), and a search of several
  words finds the abbreviations that have all of them, in any order. In
  KRunner too.
- **A softer window.** It fades in when it opens and out when it closes
  (Esc, the shortcut, a click elsewhere), in about 0.15 s, following
  the speed of Plasma's animations; closing to paste is still at once.
  It has a soft shadow, a magnifier in the search line, a shorter hint
  and more room inside. `shadow` and `animate` in `[window]` (the tab
  Look) turn them off.
- **The window shows the last 10 abbreviations used** when it opens
  (`recent_count` is 10 by default now, not 5), and has room for 10
  results without scrolling (`rows`, 10 now, not 8). A `recent_count` or
  `rows` written in your file stays as it is.
- **When nothing matches**, the abbreviations marked `fallback = true`
  are offered with all that you typed as their text. The examples have
  one, `web`, a web search; the form has a check for it.
- **Typos while you type.** From 4 letters, a name whose start has a
  typo is found before you finish it (`signf` and `sgino` find
  `signoff`; one typo in four letters, two swapped letters count as
  one). And among names found alike, the closer one goes first: `isod`
  before `isodt`.
- **Earlier searches.** In the window, Ctrl+Up and Ctrl+Down bring back
  what you typed before choosing a result, only those that contain what
  is in the line. The last 100 are kept in
  `~/.local/state/py-abbr/searches.json`.
- **Commands don't stop the window.** In the window, an abbreviation
  with `{cmd:…}` is computed in another thread: its row says
  "Running…" and fills in when the command ends, and you can go on
  typing. KRunner computes it as before.
- **Three more examples:** `GPL` (the SPDX identifier of the GPL 3 or
  later), `gclone` (`git clone --depth=1` of the address on the
  clipboard) and `c&p` ("commit and push").
- **The usual shortcuts.** The first-steps dialog proposes
  Meta+Alt+Space for the window (Done sets it). The package and
  `install.sh` install a Plasma shortcut scheme, "py-abbr (Meta+Alt+Space,
  Meta+V)", which gives both keys at once: System Settings → Shortcuts →
  Import, and choose it in the list.
- **The settings dialog opens on the tab used last**, while the app
  runs (after a new start, on General), and on the abbreviations when
  it is opened on one (Alt+E, Ctrl+N).
- **Fixes.** Ctrl+C in the terminal, and `pkill`, quit the app
  cleanly (before, Ctrl+C ended with a TypeError about the tray icon).
  `calc` no longer prints a warning of Python when the clipboard has
  text that is not a calculation, such as a command with `\.`.
- **`tools/examples.py`** lists the abbreviations suggested for the
  examples on GitHub ("Suggest for the Examples…"), says what to look at
  in each, adds the chosen ones to `abbreviations.toml`, and closes their
  issues with thanks once published.

## 4.6.0 — 2026-12-02

- **Seventeen more colour themes**, from the themes of Doom Emacs
  (doom-themes): Doom One and One Light, Vibrant, Dracula, Gruvbox and
  Gruvbox Light, Tokyo Night, Palenight, Material, Zenburn, Nord Light
  and Tomorrow Day, Nord Aurora, Ayu Dark, Mirage and Light, and
  Moonlight. Their colours are those of doom-themes; all of them
  pass the same test of contrast as the others. They are in the menu
  Colors of the tab Look, after a line, and in `color_scheme`.
- **The window fits what it shows.** The list is as tall as its results
  (up to `rows`), and the preview as its text (up to `preview_lines`).
- **A shorter line of keys.** It shows the keys of the chosen result, and
  what Enter does with it ("Enter asks, then copies", "Enter opens"); F1
  shows all of them.
- **Quieter rows.** "found in the description" (the bold already shows
  it) and "press Enter, then fill in the prompt" are no longer in every
  row; an abbreviation that asks first has "…" after its title. The tip
  of a row has everything. KRunner shows the same as before.
- **When nothing matches**, a grey line in the list says what to try.
- **The first key is searched at once**; the next ones, as before, when
  typing stops for 30 ms.
- **Save to a File… and Load from a File…**, beside Restore… in the row
  Backups of the tab General of the settings dialog: the settings and
  abbreviations in a file of your choice, and back; loading asks whether
  to take everything, only the settings or only the abbreviations.

## 4.5.0 — 2026-12-02

- **Asking Claude.** An abbreviation with `ai = "an instruction"` sends
  a text to Claude when you press Enter, and pastes or copies the
  answer: `ai = "Reformulate this better in English."`. The text is what
  you write after the name, or else the clipboard (or the expansion of
  `text`, if there is one). The filter `ai(…)` does the same inside
  templates and chains. Nothing is sent while you write. Claude is
  reached with the `claude` command of Claude Code (the default, with
  your account and no key) or with the Anthropic API (`python3-anthropic`
  and a key): `[ai]` in the file, or the tab General of the settings.

- **The order of the list** in the settings dialog: by group, as in the
  file, by name, newest first, most used or last used, in a menu beside
  the filter. It changes only the list; the file keeps its order. For
  "newest first", py-abbr writes now when each abbreviation appeared;
  the ones that were there before have no date and come last.
- **How many recent ones** the window shows when it opens
  (`recent_count` in `[window]`, 5 by default, from 1 to 30).

- **Suggest for the Examples…** In the settings dialog, the right click on
  an abbreviation proposes it for the examples that py-abbr brings: it is
  shown as TOML, to be corrected, with a warning if something looks
  personal, and the browser opens a new issue on GitHub with it. Nothing
  is sent until you submit it there. The right click also duplicates or
  removes the abbreviation.

- **Fixed:** a result with a NUL byte (`|unbase64` of binary data) broke
  the whole answer to KRunner, and would have broken Quick Phrase's. Such
  a byte is shown now as ␀; Enter still copies the text as it is.
- The lines on each paste ("paste: …"), left from a search for a bug,
  are written only with `PY_ABBR_DEBUG=1`.
- The explanations of the options in the settings dialog are now tips,
  shown when the mouse is over an option, instead of texts under each
  one, which took much room (and lost their last lines when a tab was
  taller than the dialog). The tabs scroll when they need it.

## 4.4.0 — 2026-12-02

- **Fuzzy search.** From 3 letters, the names that have the typed letters
  in the same order, with others between them, are found too: `mcrns`
  finds `macrons`. They come after all the other matches, the closest
  first, with "the letters of …" under them. `fuzzy = false` in
  `[settings]` (or the tab General) turns it off.
- **Groups in the window.** `#` lists all the abbreviations by group, each
  under its name; `#lat` only the groups that start so, and `#lat sig`
  searches in them. When the results of a search come from more than one
  group, they are together under the name of their group, as in KRunner.
  `group_headers` in `[window]` (tab Look) turns the names off.
- **The global shortcuts in the settings dialog** (Plasma): a field
  Shortcut in the tab Window opens the window, and one in the tab
  Clipboard opens the history. They show the keys set now, also ones set
  by hand in System Settings, which move to py-abbr's own entry when they
  change. Keys that another program has are not taken: the dialog says
  which program it is.
- **First steps:** the first time the window opens, for someone who never
  used py-abbr, a small dialog offers the shortcut, starting with the
  session and (in Plasma, when Klipper runs) replacing Klipper.
  `py-abbr app --welcome` and the tray menu show it again.
- **Drag a result** out of the window, to a document, a mail, the browser
  (as a link, for `action = "open"`) or, for a picture of the history, to
  the file manager. Formatted abbreviations go as formatted text.
- **The clipboard as it was, after pasting.** Half a second after an
  abbreviation is pasted, what was on the clipboard comes back, and the
  abbreviation is not kept in the history. `restore_clipboard = false` in
  `[settings]` (tab General) leaves it as before. Pasting an entry of the
  history still leaves it on the clipboard.
- **Pause the history**, from the menu of the tray icon (5 minutes, an
  hour, or until resumed) or with `py-abbr app --pause-history [MINUTES]`
  and `--resume-history`. The tooltip of the icon says it is paused.
- **Texts not kept, and old entries forgotten:** `ignore` in
  `[clipboard]` (tab Clipboard, "Not if it matches") takes regular
  expressions; a copied text that matches one is not kept. `max_age_days`
  ("Forget after") forgets the entries not used for so many days; the
  pinned ones stay.
- **Ctrl+N on an entry of the history** makes a new abbreviation with its
  text (its braces doubled, so they stay braces).
- **Abbreviations for some programs:** `apps = ["kate"]` offers an
  abbreviation only when one writes in those programs, and puts it first
  there in the list of the keyword alone. In Plasma, a KWin script, loaded
  only when some abbreviation has `apps`, tells which program has the
  focus; elsewhere they are offered everywhere. A field "Only in" in the
  settings.
- **More in the history:** under each entry, when it was copied and from
  which program; `clip img`, `clip pin` and `clip today` list only the
  pictures, the pinned or today's entries; Shift+arrows (or Ctrl+click)
  choose several entries, which Enter copies and Ctrl+Enter pastes
  together, one a line; Alt+E edits an entry, its text or a note, and
  `clip` finds the notes too; the tray menu has the last ten copies.
- **Selection and clipboard in step** (`sync_selection` in `[clipboard]`,
  off by default): what is selected is copied, and what is copied is
  selected.
- **fcitx5's Quick Phrase** (`quick_phrase` in `[settings]`, off by
  default): its key (Super+`) and the name write the abbreviations in any
  program that uses fcitx5, terminals included, without the clipboard.
  The fixed ones go in a file of phrases; for the others a small add-on
  (it needs fcitx5-lua) asks the running app, so dates and the clipboard
  are current, and what has to run first is run and pasted by py-abbr.
  Typed text goes after a colon: `tr:hello`.
- **`char`: characters by name.** `char alpha` gives α, `char e acute`
  é; also `char U+00E9`, and a pasted character shows its name.
- **Ctrl+Shift+Enter pastes as plain text** (`key_plain`), also a
  formatted abbreviation.
- **Dated backups.** Each save of the settings dialog keeps a dated copy
  of the file in `~/.local/state/py-abbr/backups/` (the last 20);
  "Restore a Backup…" in the tab General loads one, to be saved.
- **Fixed:** an abbreviation with an error had no group in the window.
- **Fixed:** with the Clipboard off in Plasma's tray, every reading of the
  clipboard wrote three `ERROR:dbus.proxies:Introspect error … /klipper`
  lines: plasmashell keeps Klipper's name on the bus, but not its object.
  py-abbr no longer inspects the object, and takes Klipper as running only
  when it answers (the notice about Klipper looked only at the name).

The ideas come from clipse, espanso, CopyQ, Beeftext, clipcat, diodon and
GPaste (docs/THIRD-PARTY.md).

## 4.3.0 — 2026-12-01

- **`py-abbr app --replace-klipper`** makes py-abbr's clipboard history
  replace Klipper in Plasma: it turns the Clipboard off in the system
  tray, gives Meta+V to `py-abbr app --clip` (Klipper loses it; another
  shortcut that has it is left alone), sets `history = "own"` and starts
  the window with the session. `--use-klipper` undoes it. `install.sh`
  asks whether to do it (`--replace-klipper` and `--keep-klipper` answer
  before); with the RPM, the window says it once, in a notification, when
  Klipper is also keeping the clipboard.
- **A tab Look** in the settings, with the font and the colors (from the
  tab Window) and new options for the list and the window: the density
  (compact, one line per result; normal; roomy), the numbers of Alt+1…9,
  the icons, alternating rows, the line of keys, the height and the font
  of the preview, the opacity, round or square corners and the border.
  They are `density`, `numbers`, `icons`, `alternate_rows`, `key_hints`,
  `preview_lines`, `preview_font`, `opacity`, `corners` and `border` in
  `[window]`. The ideas come from CopyQ and clipmenu
  (docs/THIRD-PARTY.md).
- **Fixed:** on Wayland, a centred window (or one in the upper part)
  appeared first where KWin put it, on the left, and then jumped to its
  place. Now a KWin script waits for it and places it as soon as KWin
  takes it, before it is drawn.
- **Fixed:** the entry that starts the window with the session could name
  a passing Python (one of uv's temporary builds, when the window had been
  started with `uv run`); once that Python was gone, the window no longer
  started, and nothing kept the clipboard. Now the entry says `py-abbr
  app` with the package, and never a Python in a cache or temporary
  folder; the window writes a broken entry again when it starts.
- Releases are published on GitHub only, no longer on Codeberg, and each
  one is deposited on Zenodo too (`tools/zenodo.py`).

## 4.2.0 — 2026-12-01

- **Color themes**, as in py-pdftools: besides the colors of the system,
  Breeze and Breeze Dark (the colors of KDE), Nord, Solarized Light,
  Solarized Dark, Sepia and High contrast. They are chosen in the tab
  Window of the settings dialog (`color_scheme` in `[window]`), and they
  color the window and its tray menu, the settings dialog and the form of
  the questions. The window changes at once. The old values `light` and
  `dark` are read as Breeze and Breeze Dark.
- **Keys of the window**: Enter copies, and **Ctrl+Enter** copies, closes the
  window and pastes (before it was Shift+Enter). These keys, and those of
  the template, of editing and of the settings, can be changed in a new
  tab Keys of the settings dialog (`key_…` in `[window]`); the line under
  the results shows the keys of now.
- **Paste delay**: how long the window waits after closing before it
  pastes, `paste_delay` in `[window]`, 0.5 seconds by default.
- **Centred window**: `center` in `[window]` opens it in the middle of
  the screen instead of the upper part. On Plasma with Wayland, where a
  program can not place its windows, a small KWin script places it.
- **More in the window**: Alt+1 … Alt+9 copy the result with that
  number; Ctrl+C copies and leaves the window open (with text selected
  in the line, it copies that text); Ctrl+N makes a new abbreviation,
  named as the word typed and with the clipboard as its text; Tab
  completes the name of the chosen abbreviation, filter or command. The
  mouse: a double click copies, the middle button pastes, the right
  button opens a menu of actions. The letters typed are in bold in the
  results; Markdown and HTML abbreviations are previewed formatted; and
  `recent` shows the last five used when the window opens. Alt+click and
  drag moves the window, which has no title bar (the window system moves
  it, also on Wayland).
- **The interface in Spanish**: `language` in `[settings]` (in the tab
  General: automatic, English or Español) changes the window, the tray
  menu, the settings dialog, the form, the results in KRunner and the
  notifications. Automatic is Spanish when the system is in Spanish. The
  help and list pages and the README stay in English. A test checks that
  every text of the settings dialog has its Spanish one.
- **A clipboard history of its own**, so Klipper is not needed: text and
  pictures, and if you want the primary selection. `clip` in the window
  (or `ex clip` in KRunner) lists it, and `py-abbr app --clip` opens the
  window on it (for a shortcut like Meta+V): Enter copies, Ctrl+Enter
  pastes, Ctrl+P pins, Shift+Delete deletes. What a password manager marks
  as secret, and the copies of excluded programs, are never kept; the
  last entry comes back when the clipboard empties. The window keeps it
  while it runs: on Wayland with `wl-paste --watch` (KWin and wlroots
  desktops), on X11 and GNOME with a small helper. A tab Clipboard of the
  settings, and `[clipboard]` in the file; `history = "klipper"` keeps
  Klipper's, as before. The ideas come from CopyQ, cliphist, GPaste,
  diodon, greenclip, clipse and clipcat (docs/THIRD-PARTY.md).
- **`--no-tray`**, as in py-pdftools: `py-abbr app --no-tray` (or
  `py_abbr_app.py --no-tray`) runs this time on its own, beside the copy
  that may be running, with no tray icon, and ends when its window closes
  (once its paste or question is done). It is for trying a version from
  the source without closing the installed one. Not with `--hidden`.
- The options that are only for KRunner (the trigger keyword) are in a
  tab of their own, KRunner, the last one of the settings dialog.
- A test checks that the text of every theme can be read (4.5 to 1);
  Breeze keeps the blue selection of KDE.
- The chosen result stayed unmarked after the settings of the window
  changed, and Enter had nothing to copy.
- **A uv project**: `pyproject.toml` and `uv.lock`, to run the program and
  its tests from the folder with `uv sync` and `uv run` (see the README).
  It is not a Python package; the RPM and the ZIP stay as they are.
  `tools/release.py` runs the tests in its environment too, after
  checking that `uv.lock` still matches (`--no-uv` skips it).
- `docs/THIRD-PARTY.md` and `docs/TERCEROS_es.md`: the software that
  py-abbr uses and the colors taken from Breeze, Nord and Solarized, with
  their authors and licences.

## 4.1.0 — 2026-12-01

- **The program is called py-abbr also on the screen**, not
  "Abbreviations": in the application menu (its description,
  "Abbreviation expander", still finds it), the window, the tray icon,
  the notifications, the settings dialog, the questions, the help and
  list pages ("py-abbr Help", "py-abbr List"), KRunner's list of
  plugins and the group of its results. The settings tab Abbreviations
  keeps its name, because it holds the abbreviations.
- **Ctrl+,** in the window opens the settings dialog (and closes the
  window), as in many programs. The tray menu shows it next to
  Settings.

## 4.0.2 — 2026-12-01

- The entry of the window in the application menu is found also by
  writing "py-abbr" (or the old name, "krunner-abbr"); before, only
  "Abbreviations" and some words like "snippet" found it.

## 4.0.1 — 2026-12-01

- **On Copr.** `sudo dnf copr enable nivaca/py-abbr` and `sudo dnf
  install py-abbr` install it on Fedora 44, 45 and Rawhide.
  `tools/release.py --publish` sends each release there (`--no-copr` to
  skip it).
- The tests of the window failed to load where there is no Qt (as in the
  builds of Copr), instead of being skipped.
- `install.sh` and `uninstall.sh` stop the runner and the window whatever
  folder they were started from: a runner started through a link to the
  folder (like `~/dev`) kept running the old code.

## 4.0.0 — 2026-12-01

- **A new name: py-abbr.** It is no longer only a KRunner plugin, so
  krunner-abbr was a misleading name. The repositories, the package, the
  command (`py-abbr`, `py-abbr app`, `py-abbr settings`), the modules
  (`py_abbr*.py`) and the folders have the new name.
- The configuration and the usage counts move by themselves, the first
  time, from `~/.config/krunner-abbr` and `~/.local/state/krunner-abbr`
  to `~/.config/py-abbr` and `~/.local/state/py-abbr`. A link with the old
  name stays, and a folder that was a link moves as a link. Nothing is
  moved when the new folder is already there.
- The RPM `py-abbr` replaces `krunner-abbr` on update (Obsoletes).
- In KRunner nothing changes: the plugin keeps its name, its keyword and
  its D-Bus service. `krunner_abbr.py` and `krunner_abbr_app.py` remain as
  small launchers of the new files, so what `install.sh` registered
  before keeps working until it is run again. An autostart entry of the
  window made by 3.0.0 is updated by itself.
- The signing key is published as `RPM-GPG-KEY-py-abbr` (the same key).

## 3.0.0 — 2026-12-01

- **A window without KRunner.** `krunner_abbr_app.py` (`krunner-abbr app`
  with the RPM) is a small search window with the same abbreviations,
  filters and configuration, for Plasma and for other desktops. A global
  shortcut on the command shows or hides it; it stays in the background,
  with a tray icon where there is a tray. Shift+Enter pastes. It uses
  PyQt6, or PySide6 when that one works.
- The results and what Enter does are now in one module,
  `krunner_abbr_engine.py`, used by KRunner and by the window. The
  KRunner runner works as before.
- Outside KWin, the window to paste in is found with `xprop` on X11.
- The window is only the search line while nothing is written, as in
  KRunner; the results and the preview open below it when one writes.
- The tray icon is the program's own: a small key with "ab" and three
  dots, drawn in the text color of the theme. The clipboard icon of
  before made it look like a clipboard manager. The entry in the
  application menu uses the same key, as an icon of its own
  (`io.github.nivaca.AbbrApp.svg`), white with dark letters.
- The settings dialog has a tab Window, with the options of the window
  in a new table `[window]` of the file: font and size, colors (as the
  system, light or dark), width, number of visible results, the
  preview, closing on focus loss, the tray icon, and starting with the
  session (hidden in the tray). The window follows the changes at once.
  The hints of the tab General say which options are only for KRunner.
- The RPM no longer requires Plasma (`plasma-workspace`), so it can be
  installed in GNOME and other desktops for the window. It recommends
  PyQt6 or PySide6, and `kdialog` only when Plasma is there.
- The settings dialog and the form use PyQt6 or PySide6, whichever
  works (PyQt6 first). PySide6 crashes when its `shiboken6` is of
  another version (a pip copy in `~/.local` over Fedora's), and then
  the dialog did not open.
- Faster: the clipboard is read once per query, not once for each
  abbreviation that uses it (the full list takes 5 ms instead of 14);
  the shortcut of the window answers in about 35 ms, because the command
  loads only D-Bus when the window is already running.
- The code is reorganized: every module imports what it needs, without
  the old façade in `krunner_abbr.py`, and the window is in a module of
  its own.
- Tests: `tools/test.py` runs them all in parallel (50 tests), also in
  the `%check` of the RPM.
- Signed releases: the RPM is always signed and checked, and
  `tools/release.py` makes the RPM, the ZIP and the source with their
  signatures and `SHA256SUMS`. The package metadata uses
  nicolasvaughan@proton.me.
- `build_rpm.py` copies the newest RPM to `dist/` too, in place of the
  older ones there.
- The compiled `__pycache__` files are no longer in the repository, and
  `dist/` is ignored.

## 2.0.1 — 2026-11-17

- Python 3.14 or later is needed (it was 3.11): the runner, the settings
  dialog and the build scripts stop with a message on an older Python,
  and the RPM requires it.
- A new filter, `utf16`, turns UTF-16 code units into text:
  `\uD83D\uDE00` inside a text, or only the units (`D83D DE00`,
  `U+00E9`), become 😀 and é. Surrogate pairs are joined.
- The release has a zip, `krunner-abbr-2.0.1.zip`, with the whole
  program: unzip it and run `./install.sh` in its folder.

## 2.0 — 2026-10-29

- **Pasting with `|paste`.** Enter copies the result; to paste it too,
  write `|paste` at the end of the query (`ex isod|paste`, `ex |upper|paste
  text`). The result says "Enter pastes" before Enter is pressed. The
  setting `enter_pastes` and the button Copy and paste are gone.
- Pasting goes through the "remote control" portal of Plasma, so nothing
  extra is needed: Plasma asks once for permission, which is kept in
  `~/.local/state/krunner-abbr/portal-token`. `ydotool` is used only if the
  portal does not work; `wtype` is no longer used.
- Results with several lines, or long ones, are shown in KRunner on up to
  five lines, and a result that is a web address can be dragged to the
  browser or to a document.
- KRunner's help (`?`) lists the syntax of this plugin (the runner uses
  the DBus2 API).
- When the keyword is changed in the settings dialog, KRunner is
  restarted, since it asks for the keyword only when it starts.
- The settings dialog marks the problems of an abbreviation and of the
  keyword, and a removed abbreviation can be brought back with undo.
- `./install.sh --clean` replaces the configuration with the example,
  keeping the old file as `abbreviations.toml.bak-` plus the date and
  time.
- `build_zip.py` makes a zip of the program.

## 1.1 — 2026-10-29

- **A Fedora package.** `./build_rpm.py` makes an RPM (also `--srpm`,
  `--release N`, `--mock CHROOT` and `--copr PROJECT`), which puts the
  program in `/usr/share/krunner-abbr` with a command `krunner-abbr`. The
  files for the package are in `packaging/`.
- The program, which was one file, is divided into modules:
  `krunner_abbr_config.py`, `_desktop`, `_filters`, `_match`, `_service`
  and `_template`.

## 1.0 — 2026-10-28

- First version: a plugin for KRunner (KDE Plasma 6) that expands
  abbreviations. Writing the keyword and an abbreviation (`ex isod`) puts
  the expansion on the clipboard, and can also paste it in the window
  where one was working. The abbreviations are kept in one TOML file and
  can give dates in any format and language, text from the clipboard,
  forms that ask for data, shell commands, filters for case and quotes,
  Latin and Spanish helpers, and links.
- A settings dialog (PySide6), help and list pages, an importer of
  espanso files, a command line, and `install.sh` and `uninstall.sh`.
- The default keyword is `ex` (it was `abbr`).
- GPL-3.0-or-later.

How py-abbr was made
====================

py-abbr expands abbreviations. One writes a short name, for example
`isod`, and gets the text it stands for (here, today's date) on the
clipboard, or pasted directly in the window where one was working.
Nicolas Vaughan made it between October and December 2026, first as a
plugin for KRunner, the launcher of KDE Plasma 6, and later also as a
small window of its own that works on other desktops.  Until the
version 3.0.0 it was called krunner-abbr.  It came from a
daily need: I write LaTeX, Latin and Spanish texts, and I was tired of
typing the same dates, signatures, citation commands and quotation marks
by hand.  Here I explain how it was made, in twenty-eight stages.

py-abbr is free software, under the GNU General Public License,
version 3 or later.  It is written in Python, which is under the Python
Software Foundation License, and it uses dbus-python (MIT licence) and
PyGObject (LGPL 2.1 or later) to speak with the desktop.  The windows use
PyQt6 (GPL 3) or PySide6 (LGPL 3), whichever works on the system, and the
import of espanso files uses PyYAML (MIT licence).  To ask Claude it
calls the `claude` command of Claude Code, a separate program of
Anthropic that is not distributed with py-abbr, or Anthropic's Python
library `anthropic` (MIT licence), which is optional.  No code was copied
from other projects.  The colours of two themes are KDE's own, from its
Breeze colour schemes (LGPL 2.0 or later), and those of Nord and
Solarized (MIT) come through py-pdftools; seventeen more are those of
doom-themes, the themes of Doom Emacs (MIT).  The importer reads the file
format of espanso, the text expander of Federico Terzi (GPL 3), but it
only converts the files; nothing of espanso's code was taken or studied
for it.  [THIRD-PARTY.md](THIRD-PARTY.md) lists all of them, with their
authors and licences.

Nicolas Vaughan is Associate Professor of Literature at the School of Arts
and Humanities of the Universidad de los Andes, Bogotá, Colombia.

1. A first version
------------------

The first version was written in two days, on 27 and 28 October 2026.
KRunner can ask external programs for results through D-Bus, so the
program is a small service that answers KRunner's `Match` and `Run`
calls.  KRunner starts it by itself the first time it is needed, thanks
to a D-Bus service file, and it keeps running after that.

All the abbreviations are in one TOML file,
`~/.config/krunner-abbr/abbreviations.toml`.  I chose TOML because it can
be edited by hand without fear and Python reads it with its standard
library.  An abbreviation is a template with placeholders: dates with an
offset and a language (`{date+1d:%A@es}`), the text typed after the name,
the clipboard, questions that open a small form when Enter is pressed,
shell commands, and other abbreviations included in it.  The text of a
placeholder can pass through filters, written as `|upper`, `|title` or
`|quotes(en, es)`, and the filters can also be used alone on the
clipboard (`ex |upper`).  Many filters came from my own work: the Spanish
title case, Roman numerals, long vowels of Latin, and the quotation
marks of each language, which was the most difficult one, because nested
quotes must change in the right order.

Around the runner I made a settings dialog with PySide6, a help page and
a list of all the abbreviations (both are generated from the code and the
configuration, so they never say something old), an importer of espanso
files, a command line for testing abbreviations in the terminal, and the
scripts `install.sh` and `uninstall.sh`.  The keyword was `abbr` at the
beginning; I changed it to `ex`, which is shorter to type.

2. Modules and a Fedora package
-------------------------------

The program was one long file, and on 29 October I divided it into
modules: the configuration, the desktop (clipboard, notifications), the
filters, the matching of a query, the templates and the D-Bus service.
The same day I wrote `build_rpm.py`, which makes an RPM from the files of
the git folder, so the program can be installed like any other package,
with a command `krunner-abbr`.  An RPM cannot write in the home folder,
so the runner creates the configuration from the example the first time
it starts, and only when there is no file (or link) yet.

3. Pasting without extra tools
------------------------------

Copying the result was easy; pasting it in the previous window was not.
On Wayland a program cannot send keys to other windows.  The usual tools
(`ydotool`, `wtype`, `xdotool`) need a service with root, or do not work
in KWin, or reach only the X11 programs.  The solution was the
"remote control" portal of the desktop, which KWin implements: Plasma
asks the user once, and the permission is kept with a token that the
program saves and renews each time.  The other tools stay only as a
fallback.

Then came the terminals, which paste with Ctrl+Shift+V.  To know which
window has the focus, the runner loads a small KWin script that calls the
runner back by D-Bus with the class of the window.  It was not simple: the
`loadScript` method of KWin has two forms, and dbus-python chose the
wrong one until the signature was given explicitly.  Notifications had a
problem of their own: Plasma keeps the "closed" state of a notification
that is replaced, so replacing one that was already closed showed
nothing.  Now a notification replaces the previous one only while it is
still on screen.

In version 2.0 pasting became explicit: Enter copies, and `|paste` at the
end of the query also pastes.  The runner moved to the newer KRunner API
(DBus2), which gives KRunner the keyword, the syntax for its help, and
results of several lines.

4. Small versions
-----------------

Version 2.0.1, on 17 November, asks for Python 3.14 or later, adds the
filter `utf16` (UTF-16 code units such as `😀` become the
characters), and adds a ZIP with the whole program, to install it without
the RPM.  After that the compiled files left the repository, and the
build scripts keep in `dist/` only the newest RPM, ZIP and source.

5. A window without KRunner
---------------------------

In December I wanted the same abbreviations without KRunner, also on
other desktops such as GNOME.  The logic that builds the results and
executes the chosen one was inside the D-Bus service of KRunner, so the
first step was to take it out to a module of its own, the engine, which
knows nothing of KRunner.  The service became a thin layer over it.  To
be sure that nothing changed, I compared the answers of the old and the
new runner for the same queries; they were equal except a random UUID.

The window is a small PyQt6 program: a search line, the results with
their icons, and below them the whole result before copying it.  The
keyword is not needed there.  The window adds it internally, so the
rules for matching stay the same as in KRunner.  Only one copy runs: it
owns a D-Bus name, and running the command again only asks the running
one to show or hide its window.  This command is what the user gives a
global shortcut, because on Wayland a program cannot register one by
itself.

Later I changed two things after using it.  The window showed the full
list as soon as it opened, which was more than needed; now it is only
the search line, as KRunner, and the results open below it when one
writes.  And its tray icon was the clipboard of the theme, so it looked
like a clipboard manager, which it is not; now the program draws its own
icon, a small key with "ab" and three dots, in the text color of the
theme, like the other monochrome icons of the tray; the menu entry has
the same key, white with dark letters, so it is seen on any menu.  The
settings dialog also got a tab for the window, with its own table in the
file: the font, the colors, the size, the preview, closing when another
window gets the focus, the tray icon and the start with the session.
The window follows the file, so a change is seen as soon as it is saved.
For the dark and light colors I gave the window a palette of its own,
because asking Qt for a color scheme is only a wish that the theme of
the desktop can ignore.

Two problems came here.  The engine uses GLib for its timers and
threads, and the window uses Qt; fortunately, on Linux Qt's event loop
runs GLib's one too, so both work together without more code.  The other
problem was bigger: PySide6 stopped starting (it ended with "could not
init enum"), and with it the settings dialog and the form stopped
opening.  At first it seemed a problem of the Fedora package with Python
3.15; later it was clear that a `shiboken6` 6.12 installed with pip in
my home folder was read before the 6.11 of Fedora, and the two versions
do not go together.  I wrote a small module that imports PyQt6 first and
tries PySide6 in a separate process, only if needed, and changed all the
enumerations to their full names, the only ones that PyQt6 accepts.  On
other desktops the program finds the focused window with `xprop` on X11;
on GNOME with Wayland nobody can tell this, so there it always pastes
with Ctrl+V.

6. Faster, and reorganized
--------------------------

Before changing anything, I measured.  A query took less than 15
milliseconds, and most of that time was the clipboard: for the full list
the program asked Klipper 41 times, once for each abbreviation that uses
it.  Now it is read once per query, and the full list takes 5
milliseconds.  The command of the shortcut took 100 milliseconds when
the window was already running, because it loaded Qt and the engine only
to send one D-Bus message; now it loads only D-Bus and takes about 35.

I also used this moment to reorganize the code.  `krunner_abbr.py` was a
façade that imported everything with `*`, and the other modules used its
names as `k.something`; now each module imports what it needs from where
it is defined, and `krunner_abbr.py` is only the command line.  The
results of the engine are a named type instead of tuples read by
position, and the window has its own module.

7. Signed releases
------------------

The version 3.0.0 is the first one with signed packages, as in my other
projects.  `build_rpm.py` always signs the RPM with the project's key and
checks it as `dnf` would, in an RPM database of its own that has only the
public key, `packaging/RPM-GPG-KEY-krunner-abbr`.  `tools/release.py` runs
the tests, builds the RPM, the ZIP and the source, signs each of them
with a detached signature, writes `SHA256SUMS` and signs it, and checks
every signature with only the published key.  With `--publish` it also
makes the signed tag and the releases on GitHub and on Codeberg (there
through its API).  Since 4.0.1 it also sends the source package to Copr,
which builds it for Fedora 44, 45 and Rawhide, so the program installs
and updates with `dnf`.  The first build there failed and taught me
something: Copr has no Qt, and one test of the window used a Qt name in
a default argument, which Python reads even when the test is skipped.
Now the tests also run, before each release, with Qt blocked.

The RPM required Plasma until then.  Now that the window works on other
desktops, this was the only thing that stopped installing it on GNOME,
so I removed it: without KRunner, the two files of the plugin are simply
not used.  The package recommends PyQt6 or PySide6, and `kdialog` only
when Plasma is installed.  I thought about dividing it in two packages,
one for KRunner and one for the window, but one package is simpler, and
the users of the version 2 get the update without any change.

8. A new name
-------------

With the window, the name krunner-abbr said something false: the program
was no longer only a KRunner plugin, and on GNOME it does not touch
KRunner at all.  In version 4.0.0 it became py-abbr.  The repositories
on GitHub and on Codeberg were renamed, not replaced, so the history and
the old releases stay, and the old addresses lead to the new ones.  The
modules, the command, the package and the folders took the new name too.

A rename must not cost anything to the people who already use the
program.  The first time it starts, it moves the configuration and the
usage counts to the folders of the new name, and leaves a link with the
old one; if the old folder was a link (for example into Dropbox), the
link is what moves.  It never moves anything over a folder that already
exists.  The RPM py-abbr replaces krunner-abbr on update.  In KRunner
nothing changes, because the plugin keeps its name, its keyword and its
D-Bus service.  The two old entry files, `krunner_abbr.py` and
`krunner_abbr_app.py`, stay as small launchers of the new ones: the
registrations that `install.sh` left on each computer keep working until
it runs again there.

One thing the rename did not reach at first was the name on the screen.
The menu, the window, the tray and KRunner still said "Abbreviations",
the name of the KRunner plugin since the first version, where a plugin
is named by what it does.  In 4.1.0 the program says py-abbr everywhere
it names itself; the menu entry keeps "Abbreviation expander" as its
description, so a search for "abbreviation" still finds it.

9. Colour themes
----------------

I wanted the same colour themes as in py-pdftools.  The light and dark
palettes the window had were replaced by its themes: whole palettes for
every role of Qt, so the style of the desktop has nothing to fill in with
the colours of the opposite theme.  Breeze and Breeze Dark were added
with the real colours of KDE, read from its colour schemes; Nord,
Solarized, Sepia and High contrast are those of py-pdftools.  A test
checks, as there, that the text of each theme reaches a contrast of 4.5
to 1.  Breeze is the exception for the selection: KDE's blue with white
text gives 2.4, and I left it as in KDE, so that Breeze is Breeze.

The theme is now of the whole application, not only of the window, so
the tray menu, the settings dialog and the form of the questions take it
too.  Qt 6.12 gave two surprises.  A window that had already shown
results did not take a new palette of the application (6.11 did), so the
palette is also given to each widget.  And in High contrast, the
stylesheet that draws the white borders made the list ignore the black
text of the selection, which then had to go in the stylesheet too.

In the same version the window got the keys and the place I wanted.
Enter copies, Ctrl+Enter copies, closes the window and pastes, and these
keys, with those of the template, of editing and of the settings, can be
changed in a tab of their own; they go through the key handler of the
search line, so the line under the results can always show the keys of
now.  The paste waits a time that can be set, half a second by default,
for the window where one was to have the focus again.  The window opens
centred in the upper part of the screen, like KRunner, or in the
middle.  On X11 it moves itself there; on Wayland a program can not place
its own windows, so on Plasma a small KWin script places it, the same
kind of script that already tells which window has the focus.  The only
option that concerns KRunner alone, its keyword, went to the last tab of
the settings dialog.

10. A better window, and Spanish
--------------------------------

Then I made a list of what the window still lacked, and did all of it.
Alt+1 to Alt+9 copy the result with that number, which is written at its
left; Ctrl+C copies and leaves the window open, to gather several things
(with text selected in the line it copies that text, as everywhere);
Ctrl+N opens the settings dialog on a new abbreviation, named as the word
typed, with the clipboard as its text; Tab completes the name of the
chosen abbreviation, filter or command.  The mouse does the same: a
double click copies, the middle button pastes, and the right button
opens a menu of all the actions.  The letters typed are in bold in the
results, so one sees why each is there; abbreviations in Markdown or
HTML are previewed formatted; and the window can open showing the last
five used.  The menu of a result opens through a method of its own,
because a real menu, offscreen, waits for ever, and with PySide6 it can
not be replaced from Python in a test.

The last one was the interface in Spanish.  There is one table of
translations, from the English texts of the program; the settings
dialog is built in English and then translated as a whole, every label,
button, tab and menu whose text is in the table, so the long
explanations split over several lines of code need no change.  The
texts made with data, the messages and the results in KRunner, ask for
their translation one by one.  A test builds the dialog in both
languages and fails if any text stays in English, and another checks
that every entry of the table is a text that the program really has.
One surprise: Qt's own Spanish names the Enter key "Retorno", so the
window writes its keys from Qt's untranslated names, and calls it Intro,
as Spanish keyboards do.

11. A clipboard history
----------------------

Then I wanted py-abbr to keep the clipboard itself, so that Klipper is
not needed and the same history is there on any desktop.  Before
writing anything I read how the free clipboard managers do it: CopyQ,
cliphist, GPaste, diodon, greenclip, clipse, clipcat and wl-clipboard.
On Wayland a program can see the clipboard change only through the
compositor's "data control" protocol, which KWin has; `wl-paste --watch`
uses it, and cliphist is built on nothing else.  GNOME lacks it, and
CopyQ reads the clipboard there through XWayland; py-abbr does the same,
and on X11, with a small helper.  Password managers mark what they copy
as secret, and that is never kept.

The history is a SQLite file beside the usage counts, with the pictures
as files: the resident window keeps it, and KRunner reads it too.  A
copy made again goes back to the top; the pinned entries are never
dropped by the limits; a selection that grows while the mouse drags is
one entry, not twenty.  When the program that copied closes, the
clipboard empties, and py-abbr puts back the last entry; I tried it on
my desktop first, and saw that Klipper does the same at once, so py-abbr
waits a moment and does it only if the clipboard is still empty.  In
the window, `py-abbr app --clip` opens the history directly, for a key
like Meta+V, with its own keys to pin and delete.

12. Zenodo, and GitHub alone
---------------------------

After 4.2.0 I stopped publishing on Codeberg: the releases are on GitHub
alone, and the copy on Codeberg is private.  Instead, each release is now
deposited on Zenodo, which keeps it with a DOI.  The tool for that,
`tools/zenodo.py`, is the one I wrote for py-pdfocr: it gathers the source
of the tag and the files of the release, checks every signature with only
the public key, and uploads them with the README as the description.  4.2.0
was deposited by hand, from the files of its GitHub release; from then on
`tools/release.py` does it after GitHub, as the last step.

13. Replacing Klipper with one command
-------------------------------------

Turning Klipper off by hand took four steps in three places, and I
wanted the installer to do them.  An RPM can't: it installs as root,
outside anybody's session.  So the steps went into a command of the
window, `py-abbr app --replace-klipper`, which `install.sh` offers to
run, and which the window itself suggests once, in a notification,
when it sees Klipper on the bus.  The tray entry is changed with
Plasma's own scripting, through `evaluateScript` on D-Bus, and Meta+V
through kglobalaccel: Klipper's action loses the key, and a small
`.desktop` file that runs `py-abbr app --clip` gets it.  On my desktop
Meta+V was already on such a command, made by hand, so the command
looks at who has the key and leaves alone one that already opens the
history; a key that belongs to something else is not taken.
`--use-klipper` undoes it all.

Checking my own desktop for this, I found that the entry that starts
the window with the session named a Python that no longer existed: one
of uv's temporary builds, from a day when the window ran with `uv run`
and its settings were saved.  At the next login the window would not
have started, and nothing would have kept the clipboard.  Now the
entries that py-abbr writes say `py-abbr app` when it is the package,
and never name a Python inside a cache or a temporary folder; and the
window, when it starts, writes again an entry that no longer works.

14. A window that appears in its place, and a tab Look
----------------------------------------------------

The option to centre the window had a flaw on Wayland that I only saw
in use: the window appeared first where KWin put it, on the left, and a
moment later jumped to the middle, because the script that moved it ran
60 ms after the window was shown.  Now a KWin script stays loaded and
waits for the window: on Wayland each show is a new window for KWin,
and the script places it in the signal that announces it, before it is
drawn.  It is loaded again only when the place changes.  Testing this,
I also found that the tests of the window opened real windows on my
desktop: the test support set Qt's platform to offscreen only when the
variable was empty, and my session sets it to wayland.  Now it always
sets it.

Then I wanted the list to be more compact, and the window to look as I
like it.  CopyQ has the most options of this kind among the clipboard
managers I had read, and clipmenu shows that a list of one line per
entry is enough.  From them came a new tab, Look, with the font and the
colors and ten more options: the density of the list, the numbers, the
icons, alternating rows, the line of keys, the height and the font of
the preview, the opacity, the corners and the border.  Qt can't set the
opacity of a window on Wayland, so there KWin does it, in the same
script that places it; and the round corners are real now, because the
window is transparent and only its frame is painted.

15. Searching, groups, shortcuts and a first start
--------------------------------------------------

After the look, I read the clipboard managers and text expanders in my
folder of other projects again, this time for what they do better than
py-abbr in daily use, and made a list of twenty ideas.  I took five,
the ones about finding things and about the first contact with the
program.

The first is a fuzzy search, from clipse and from espanso's search bar.
py-abbr already found a name with one typo; now, from three letters, it
also finds the names that have the typed letters in order, with others
between them, so `mcrns` finds `macrons`.  The first letter must agree,
because without that rule three letters matched half of the list.  These
come last, the closest first.

The second is the groups.  KRunner shows each group of results under its
name, and the window did not.  A header row in the list would have
moved all the numbers that the keys use (Alt+1 to Alt+9, the arrows,
the menu), so the header is painted in some extra space above the first
row of each group, and the rows keep their numbers.  `#` lists the
abbreviations by group, as CopyQ shows its tabs, and `#lat` narrows
the list to the groups that start so.

The third came from Beeftext, which lets you choose its shortcut in its
own preferences.  py-abbr asked for a trip to System Settings, and my
own shortcuts were on entries I had made there by hand.  Since the
Klipper command already spoke with Plasma's service of global
shortcuts, the settings dialog has now a field for the window and one
for the history.  They read the key wherever it was set, and when it
changes they move it to py-abbr's own entry and take it from the
others that run the same command, so that only one has it.  A key that
another program has is never taken.

The fourth is a small dialog for the first start, as espanso has: the
shortcut, starting with the session and, in Plasma, replacing Klipper.
It appears only for someone who never used py-abbr (there is no file of
uses yet), so the people who update don't see it.  At first it offered
Klipper's replacement only when the configuration did not say "own";
but "own" is the default, so it never offered it, and the right test is
whether Klipper is running.

The fifth is dragging a result out of the window, as CopyQ does: the
text, formatted text for the formatted abbreviations, a link for the
ones that open an address, and the file for a picture of the history.

16. The clipboard after pasting, and a history that can be told what not to keep
---------------------------------------------------------------------------------

From the same list I took next the ideas about the clipboard.  Pasting an
abbreviation used to leave it on the clipboard, and in the history, so
that what I had copied a moment before was gone.  Beeftext has an option
to restore the clipboard after a substitution; py-abbr does it now by
default.  Before pasting it reads what is on the clipboard, and half a
second after pasting it puts it back.  The hard part was the history:
the window keeps it, but KRunner's service pastes too, in another
process.  So the one who pastes leaves a short note in the state folder,
with the digests of what it is pasting and a time of five seconds, and
the watcher of the history skips what the note names.

CopyQ can stop keeping the clipboard for a while, and can ignore texts.
py-abbr can now be paused from the tray menu, for five minutes, an hour
or until resumed, also from a script; and `ignore` takes regular
expressions, for the codes of six digits and similar things.  Old
entries can be forgotten after some days; I found this in none of the
programs I read, but a history that only grows is a risk too.

Ctrl+N on an entry of the history makes it an abbreviation.  The text
copied is literal, so its braces are doubled, or the template would
take them for placeholders.

Last, espanso's configurations for each program gave the field `apps`:
an abbreviation offered only in some programs.  This needs to know the
program where one writes before KRunner or the window takes the focus,
and the check that pasting uses comes too late for that.  So a KWin
script stays loaded and tells py-abbr each window that takes the focus,
except KRunner and py-abbr's own.  It is loaded only when some
abbreviation has `apps`, so nobody else pays for a message on every
change of window.

17. A history to browse and to edit
-----------------------------------

The third round from the list was for the history as a place to look
into, not only to take the last copy from.  Each entry says now when it
was copied and from which program.  For that the watcher asks KWin for
the active window at every copy, and this showed a weakness that was
there before: the engine kept one question at a time, so a second
question before the first answer threw the first away, and its copy
was lost.  Now all who ask while KWin has not answered get the same
answer.  The program is not asked for the selection, which changes at
every move of the mouse.

Entries can have a note (CopyQ has notes on items), which `clip` finds
as it finds the text, so a word in a note is a tag.  The text can be
edited too; when it becomes the text of another entry, the two become
one, with the note and the pin of both.  `clip img`, `clip pin` and
`clip today` list only some entries.  Shift and the arrows choose
several entries, as clipse allows, and they are pasted together, one a
line.  The tray menu has the last ten copies.

Three smaller things came with them.  The selection and the clipboard
can be kept in step, as in clipcat, diodon and GPaste: the text that
comes back from the other side is not sent again, or the two would
copy each other forever, and a selection that is still growing waits
until it stops.  Ctrl+Shift+Enter pastes plain text, also from a
formatted abbreviation, as CopyQ explains how to do.  And the settings
dialog keeps dated copies of the file, the last twenty, as Beeftext
does with its list; one of them can be loaded back into the dialog,
and it is written only when saved.

Last came `char`, which finds a character by its Unicode name: `char
alpha` gives α.  The names come from Python's own `unicodedata`, so
there is nothing to download; I learnt that from reading
ibus-typing-booster's emoji picker, which does the same, and also takes
a code point.  All the names are read once, the first time (about a
tenth of a second), and each search goes through them again, which is
fast enough to do at every key.  Every word typed must be in the name,
and whole words and short names come first, so `alpha` gives the Greek
letter before the Latin alpha and the APL symbol.

18. Abbreviations through fcitx5
--------------------------------

The last item of the list was to expand abbreviations as they are
typed, as espanso does.  On Wayland a program cannot see what is typed
in another one, and there were three ways around that: reading the
keyboard devices, as espanso does, which makes the program a keylogger
and sees keys, not letters (a dead key and an e are not yet an é); a
plugin for KWin, which would break with each version; or the input
method, which receives the real characters and knows when a field is
a password.  I write with fcitx5, and what I wanted was a key that
asks for an abbreviation, not expansion of every word.  fcitx5 has
that already, its Quick Phrase, which reads phrases from files.

So py-abbr writes one of those files, with the abbreviations that are
always the same, and asks fcitx5 over D-Bus to read it again.  I read
fcitx5's source to learn the format: a name, a space, and the text,
quoted and escaped when it has spaces or line breaks.  What changes,
like a date or the clipboard, is left out, because in a file it would
get old.  It works in terminals too, where pasting was always the weak
point, since fcitx5 writes the text as if typed.

But a file was not enough: I wanted every abbreviation there, `isod`
first of all.  fcitx5-lua lets a Lua script offer phrases while one
writes in Quick Phrase, and see every text before fcitx5 writes it.  So
py-abbr installs a small add-on of about a hundred lines, which asks
the running window app over D-Bus (with `busctl`, the one tool at hand
from Lua) what to offer for what was typed, and the app answers with the
same results as its window.  What must run first, such as a command or
a form, is offered with an invisible mark; when the add-on sees that
mark about to be written, it writes nothing and asks py-abbr to run the
abbreviation, which pastes the result.  The space chooses in Quick
Phrase, so typed text goes after a colon.  Two small troubles came on
the way: the settings dialog and the app both rewrote the file at the
same moment, with the same temporary name, and one of them failed;
and `busctl` writes its JSON without spaces, where Python's has them,
so the add-on now reads both.

19. Loose ends, and suggestions
-------------------------------

Version 4.5.0 closed first two things left from before.  Some lines that
described each paste, written while I looked for a bug, were still
printed every time; now they appear only with `PY_ABBR_DEBUG=1`, which
is how they will be useful the next time a terminal does not paste.
And a filter like `|unbase64` can give a NUL byte, which D-Bus does not
allow in a string: one such result made KRunner receive nothing at all.
It is shown now as ␀, while Enter still copies the real text.

Then I wanted a way to receive good abbreviations from other people,
for the examples that the program brings.  Making the pull request
automatically would have meant a GitHub login inside py-abbr, and the
risk of sending, without a last look, text that is personal: most
abbreviations hold a name or an address.  So the settings dialog only
prepares a suggestion.  It shows the abbreviation as TOML, warns about
what looks like an email address or a phone number, and opens a new
issue in the browser with the text already filled in; the person
submits it there, or not.  For that I took out of the function that
writes the whole file the part that writes one abbreviation.

The list of the settings dialog got a menu for its order: by group, as
in the file, by name, by use, and newest first.  The last one needed a
date that nobody kept, so py-abbr writes now when each abbreviation
appears, in the dialog or in the file edited by hand; the ones there
before have no date, and I did not invent one.  And the number of
recent abbreviations that the window shows when it opens, which was
fixed at five, became a setting.

The dialog itself had grown.  Every option had its explanation in grey
under it, and the tab General, with the new options for Claude, became
taller than the window: Qt then shrank its rows, and the explanations
lost their last lines.  The tabs scroll now, and the explanations went
into tips, shown when the mouse is over the name or the field of an
option, so the options stand close together again.

20. Asking Claude
-----------------

Many times what I copy needs more than a filter: an English sentence
that I want better written, a paragraph to make shorter, a line to
translate.  I wanted to do that in the same way as the rest, with a
name and Enter, so an abbreviation can now carry an instruction for
Claude (`ai = "Reformulate this better in English."`).  The text that
goes with it is the one written after the name, or the clipboard, as for
the filters; if the abbreviation has a `text`, its expansion is sent
instead, so `{selection}` works too.  The same is a filter, `ai(…)`, for
templates and chains.

The main rule was that nothing leaves the computer while one writes.
py-abbr computes the results at every key, in KRunner, in the window and
in fcitx5, and a filter that sends the text out at every key would be
slow, would cost money, and would send half-written text.  So these
abbreviations are always computed on Enter, like the ones that ask
something, and the chains with `ai(…)` show only "Press Enter to ask
Claude", as the ones with `sh(…)` already did.  The help and list pages,
which compute their examples, say only that the abbreviation asks
Claude, and so does the command line when it lists them.  The tests run
with the variable `PY_ABBR_NO_AI`, so that no test can send a real
request.

There are two ways to reach Claude, and I kept both.  The default is the
`claude` command, because with it the account that one already uses for
Claude Code is enough: no key, and nothing to pay apart.  py-abbr runs
it in print mode without tools, without saving the session and without
reading any settings or `CLAUDE.md`, from the personal folder, so it
only answers; it took about two seconds in my tries.  The other way is
the API with Anthropic's library, which needs a key and is paid by use,
but does not depend on Claude Code.  Fedora has the library in version
0.87, and uv brings 2.16; the request was checked against a small local
server with both, since the tests themselves only use a stand-in.  In
both ways the instruction comes first and the text after it, between
tags, so that a text that looks like an order is still taken as the
text to change; and a short system prompt asks for the answer alone,
without a preamble.  While Claude answers, a notification says so, and
any error (no command, no key, no answer in time) comes as another one.

21. More colours
----------------

The eight colour themes were few for someone who chooses colours with
care, and in Emacs I use the themes of Doom.  So twelve of them came to
py-abbr: One and One Light, Vibrant, Dracula, the two Gruvbox, Tokyo
Night, Palenight, Material, Zenburn, Nord Light and Tomorrow Day; and
then five more, Nord Aurora, the three Ayu and Moonlight.  Each
Doom theme names its colours (`bg`, `fg`, `blue`, `dark-blue`…), and a
small script read them from the files of doom-themes and put them in
the roles of Qt: the background of the text is `bg`, the window is
`bg-alt`, the selection is `dark-blue` in the dark themes and `blue` in
the light ones; the buttons and the shadows are blends of `bg` and `fg`.
Whether a theme is dark I decided from its background, not from what
the file says: doom-vibrant calls itself light, and Moonlight says
nothing.  All of them reached the contrast of 4.5 to 1 with their own colours,
also in the selection, so nothing had to be changed.  Monokai Pro I left
out, since the original is a commercial theme.  The menu of colours got
a line before them, and it now chooses the theme by its name, not by its
place in the list.

22. A window that fits
---------------------

Then I wanted the window faster and nicer.  I measured it first: a key
took between 1 and 12 ms to search, and the shortcut about 50 ms to
reach the running program, so there was little speed to win.  The one
real wait was mine: every key waited 30 ms for the typing to stop.  Now
the first key is searched at once, and only the keys that follow it
quickly wait.

The rest was the look.  The list kept its full height with one result,
so most of the window was empty; now the list is as tall as its rows and
the preview as its text, both up to their settings, and the window grows
downwards from the search line.  Qt needs its layouts put up to date
before it measures the window again; without that, the window kept the
height of the search before.  The rows repeated "found in the
description" and "press Enter, then fill in the prompt" on almost every
line.  The engine now gives the window the parts of that text apart, so
the window leaves those out (KRunner still shows them), and an
abbreviation that asks first has "…" after its title, as in a menu.  The
line of keys, which took two pale lines, shows only the keys of the
chosen result and what Enter does with it; F1 shows all of them.  When
nothing matches, a grey line in the list says what to try, where before
the list was blank and the reason was in the preview.

Last, the settings got a way out of the computer: two buttons save the
settings and the abbreviations to a file I choose, and load one back.
Loading asks whether to take everything, only the settings or only the
abbreviations, and, as a backup does, it is written only when I save.

23. A softer window
------------------

The window still popped in at once, and had no shadow, as frameless
windows don't get one from KWin.  Both are now drawn by py-abbr itself,
so they are the same on Wayland and X11.  The shadow is a few rings of
faint black in a transparent margin around the box; a blurred shadow
effect of Qt would have been redrawn at every key.  The fade changes the
opacity of the box, and lowers it a few pixels, for 0.15 s, and the
effect is taken away when it ends, so typing costs nothing more.  It
follows the speed of Plasma's animations, and is not there when they
are off.  Esc, the shortcut and a click elsewhere fade the window out;
closing to paste is still at once, because the other window must have
the focus back before the keys of pasting arrive.  The search line got a
magnifier and a shorter hint, and the box a little more room inside.
Both the shadow and the fade can be turned off in the tab Look.

At the same time the window began to show the last ten abbreviations
used when it opens, not five, and to have room for ten results, not
eight, so that the list fills the window.

24. Searching the text
---------------------

The search looked at the names, and from three letters at the
descriptions and the keywords, but only for one word: what came after
a space was the argument of the abbreviation.  I wanted to find an
abbreviation also by what it writes, and by more than one word.  Now
the text is searched last, without its `{…}`, and a search of several
words finds the abbreviations that have all of them, in any order,
somewhere in the name, the description, the keywords or the text.  A
word must be the start of a word, as before: inside words the list
filled with chance matches.  The order stays the same, names first,
then what the abbreviation is about, then what it writes, and the row
says "in the text" when that is the reason.  An abbreviation that takes
an argument is still found first with the rest as its argument.  It
cost nothing to speak of: a key still takes between 2 and 8 ms with a
hundred abbreviations.

25. What Albert taught
----------------------

Albert is a launcher for Linux, and its search had answers to things
py-abbr did badly.  Its licence is its own, and not free (modified
versions may not be given to others), so I read its source for ideas
and copied nothing; the code for each of them here is mine.  I took
five.  When nothing matches, Albert offers "fallback" items made from
what was typed; now an abbreviation can be marked `fallback = true`,
and is offered then with all that was typed as its text, as the web
search `web` in the examples.  Albert accepts typos while a word is
being typed, about one in four letters; py-abbr only knew typos against
a whole name, so `sgino` found nothing until the end.  Now the start of
each name is compared with an edit distance that counts two swapped
letters as one typo.  Albert also scores a match by how much of the
name the typed letters cover, so `isod` goes before `isodt`; that score
now orders the names found alike, after the use.  The window keeps the
last 100 searches after which a result was chosen, and Ctrl+Up brings
them back, only those that contain what is in the line: the arrows
alone already move in the list.

The fifth was the largest.  An abbreviation with `{cmd:…}` ran its
command on every key, and the window waited for it, up to two seconds.
Albert computes its slow results in other threads.  Now the window does
the same: the row says "Running…", the command runs in a pool of two
threads, and when it ends the search is made again, if the row is
still on the screen, with what it gave kept for ten seconds.  KRunner
asks once for each query and waits for the answer, so there the
command still runs at once.  A test with a command that sleeps 0.4
seconds checks that typing doesn't wait for it.

The suggestions for the examples, sent from the settings dialog, arrive
as GitHub issues, and copying each one by hand into `abbreviations.toml`
was slow and easy to get wrong.  `tools/examples.py` now lists them with
`gh`, says what to look at in each (a command, a file, a web address, a
name already taken), since an example runs on the computer of everyone
who keeps it, and adds the chosen ones at the end of the file; it
closes their issues with thanks once they are published.  Three of my
own abbreviations went into the examples at the same time.

The keys I use, Meta+Alt+Space for the window and Meta+V for the
history, are now the proposed ones.  The first-steps dialog fills in
Meta+Alt+Space, and a shortcut scheme for Plasma, `py-abbr.kksrc`,
gives both keys at once.  The package puts it in `/usr/share/kcmkeys/`,
where System Settings looks for its own schemes (KDE's, Windows'), so
it appears by name in the list of Shortcuts → Import; `install.sh` puts
one in `~/.local/share/kcmkeys/`, with the commands of the folder.

26. Emoji
---------

`char` finds a character by its Unicode name, but those names are poor
for emoji: nobody looks for "WHITE MEDIUM STAR".  Unicode keeps better
ones in CLDR, a short name and a few keywords for every emoji, in many
languages, and Fedora installs them in `cldr-emoji-annotation`.  So
`emoji star` reads those files the first time (about 50 ms) and then
searches them in one or two milliseconds: each word typed must start a
word of the name or of the keywords, without regard to accents, and the
names come before the keywords.  It searches English, the language of
the interface, and the languages of a new setting, `emoji_languages`,
where Spanish can go beside an English interface.  The derived
annotations bring the flags and the skin tones, but five tones of every
hand filled the list, so they come only when a word asks for them.
CLDR also names ordinary symbols, like ⋆ or →, which belong to `char`:
a list of the emoji code points of Unicode leaves them out.  And CLDR
writes the emoji without U+FE0F, so some of them (❤, 🏳) were copied
as plain text symbols; the same lists say where it is needed.  A word
like "smile" did not find "smiling", so a final "e" is dropped from
words of four letters or more.  Without CLDR, the English Unicode
names of the emoji blocks, which come with Python, are used instead.

In the window every row had the same icon, a smiley of the theme, so
now the emoji itself is drawn as the icon.  That showed a bigger
problem: on my computer the emoji were not drawn at all, neither there
nor in the titles.  The PyQt6 installed with pip brings its own Qt,
which cannot draw Fedora's colour emoji font (Noto Color Emoji, now in
the COLRv1 format), while it draws the same emoji in their text form
from Noto Emoji.  So the icon is tried in colour first and, when
nothing comes out, in black and white; a sequence that has no text
form gives its first emoji (👍 for 👍🏽), and a flag its two letters.

27. A manual, with pictures
---------------------------

The README had grown to some 1,300 lines, and it had no pictures.  So I
wrote a user manual, in English and in Spanish, as I did for
py-pdftools: LaTeX, built with LuaLaTeX, with the same preamble and an
index made by makeindex.  It follows the program as one meets it:
installing it, the first steps, the window, copying and pasting, the
built-in commands, the clipboard history, and then how abbreviations
are written, the placeholders, the filters and every tab of the
settings, with a table of all the keys at the end.  Each has around 65
pages.  The Spanish one uses the words of the Spanish interface.

The pictures are made by `tools/screenshots.py`, sixteen for each
language: the window with several things written in it, the form, the
first steps and each tab of the settings.  It draws them without a
screen, with the bundled examples in a temporary configuration, a fake
clipboard history and a home folder that names no one, so nothing of
mine appears in them.  Without a screen Qt does not know the icon theme,
so the script gives it Breeze.  The emoji come out in black and white,
for the reason told in the stage before.  The README shows six of the
pictures, and the RPM installs both manuals with its documentation.

28. An AppImage and a Flatpak
-----------------------------

The RPM serves Fedora, and the ZIP needs a Python 3.14 with dbus-python and
PyGObject, which most other systems do not have yet.  So in 4.8.0 every
release has also an AppImage and a Flatpak, signed like the rest.

The AppImage is made as the one of py-pdftools: the relocatable Python of
python-appimage, with the wheels of `uv.lock` installed into it.  PyQt6 has
wheels, but dbus-python and PyGObject have only their source, and they must
be compiled against a GLib that is not too new, or the AppImage would run
only on the newest systems.  `tools/bundle-appimage.py` compiles them in an
Ubuntu 24.04 container, with the AppImage's own Python.  PyGObject 3.58
needs GLib 2.80 and its `libgirepository-2.0`, which not every system
installs, so the AppImage carries that library and the typelibs of GLib,
but not GLib itself: two copies of GLib in one program would have two main
loops, and dbus-python and PyGObject must share one.  The RUNPATH of
PyGObject's module is set to find the library inside the AppImage.  An
AppImage cannot install files, so `install` runs the same `install.sh` of
the ZIP, which now can write the path of the AppImage, instead of a Python
and a folder, into the files for KRunner, D-Bus and the menu.

The Flatpak was the harder decision.  py-abbr pastes into other windows,
watches the clipboard, speaks with KWin, Klipper and kglobalaccel, and runs
`wl-copy`, `ydotool` and `kdialog`; in a sandbox almost none of this
works.  I chose a Flatpak that does not pretend to be a sandbox: it has the
whole session bus and the files of the system, and the programs of the
system are run outside with `flatpak-spawn --host`.  For that the program
got a small module, `py_abbr_host.py`, with two functions that every call
to an outside program now passes through: one that puts `flatpak-spawn
--host` in front of the command when it runs in Flatpak, with the
variables the command needs, and one that looks for a program on the
system and not in the sandbox.  Outside Flatpak both change nothing.  The
runtime is `org.freedesktop.Platform` 26.08, because KDE's runtime still
has Python 3.13.  The sources of the Python packages are written by
`tools/bundle-flatpak.py` from `uv.lock`, with their sha256, so the build
needs no network.

Three problems appeared.  meson-python, needed to compile dbus-python and
PyGObject, is not in the SDK, and it calls `patchelf`, which is not either;
both come as wheels and are removed after the build.  Flatpak exports only
files whose names begin with the id of the application, so in the Flatpak
the KRunner service is `io.github.nivaca.AbbrApp.KRunner` and not
`io.github.nivaca.AbbrKRunner`.  And the tests, run inside the Flatpak and
with the AppImage's Python to check the packages, failed where they
expected a folder of source code and found `flatpak run`: now they always
behave as in the source, and a new test file checks the Flatpak and the
AppImage cases on purpose.


Testing
-------

The program has 256 tests in `tests/`.  They check the filters, the
templates (arguments, clipboard, questions, cursor), the matching of a
query, the engine (results, copying, pasting with the keys of a terminal,
and that the clipboard is read only once), the options of the window
(checked, and applied at once), the colour themes (complete, readable,
applied and undone), the move of the old folders, that the
answers of the
KRunner service can be sent by D-Bus, the window and the settings dialog
and the form (without a screen), the command line and the help pages, and how commands go to the system from a Flatpak.
They use a copy of the example configuration and a fake desktop, so they
never touch the real clipboard.  `tools/test.py` runs them all at the
same time, each file in a process of its own, in about one second, and
the RPM runs them too when it is built.  So do the AppImage and the
Flatpak, each with its own Python and libraries, before they are packed;
then each package is run once more with an empty home folder.

Other things were checked by hand or with small scripts: the old and the
new runner gave the same answers for the same queries, the help pages
were equal before and after the reorganization, the real runner answered
KRunner's queries by D-Bus after each change, the single copy of the
window was tried through D-Bus without a screen, and the scripts
`install.sh` and `uninstall.sh` were run in temporary folders, also as the
AppImage runs them.  The program now has 128 files, around 30,300 lines,
19,200 of them in Python (and the two manuals, 5,500 lines of LaTeX).

Software libre que usa py-abbr
==============================

*(English: [THIRD-PARTY.md](THIRD-PARTY.md))*

py-abbr es software libre, bajo la Licencia Pública General de GNU, versión 3
o posterior (GPL-3.0-or-later). Se apoya en el software libre de esta lista:
las bibliotecas que importa, los programas que ejecuta y los datos que usa. Las
licencias van como identificadores SPDX, tal como las declara cada proyecto.

Todas permiten usarse en un programa bajo la GPL 3. PySide6 y Qt se usan bajo
la LGPL 3 de GNU, como bibliotecas que se cargan al ejecutarse; la LGPL 2.0 de
los esquemas de color de Breeze permite usar su contenido bajo la GPL. La
única excepción es Albert, cuya licencia no es libre: de él se tomaron solo
ideas, leyendo su código fuente, y nada de código.


Las bibliotecas que py-abbr necesita
------------------------------------

| Software | Licencia | Para qué la usa py-abbr |
|---|---|---|
| [Python](https://www.python.org) 3.14 o posterior | PSF-2.0 | Todo el programa |
| [dbus-python](https://gitlab.freedesktop.org/dbus/dbus-python) | MIT | El servicio de KRunner, la copia única de la ventana, Klipper, el portal, las notificaciones |
| [PyGObject](https://pygobject.gnome.org) (GLib) | LGPL-2.1-or-later | El bucle del servicio de KRunner, los temporizadores y los hilos del motor |


Bibliotecas opcionales
----------------------

| Software | Licencia | Para qué la usa py-abbr |
|---|---|---|
| [PyQt6](https://www.riverbankcomputing.com/software/pyqt/) (con Qt 6) | GPL-3.0-only | La ventana, el diálogo de configuración, el formulario de las preguntas (se prueba primero) |
| [PySide6](https://pyside.org) y Shiboken6 (con Qt 6) | LGPL-3.0-only (o GPL-2.0-only o GPL-3.0-only) | Lo mismo, cuando no está PyQt6 |
| [PyYAML](https://pyyaml.org) | MIT | Leer los archivos de espanso, para el importador |
| [anthropic](https://github.com/anthropics/anthropic-sdk-python) (la biblioteca de Python de Anthropic) | MIT | Preguntarle a Claude por la API (`[ai] backend = "api"`), en `py_abbr_ai.py` |


Programas que ejecuta, si están
-------------------------------

| Programa | Licencia | Para qué |
|---|---|---|
| [wl-clipboard](https://github.com/bugaevc/wl-clipboard) | GPL-3.0-or-later | El portapapeles en Wayland sin Klipper, el texto con formato, la selección, y `wl-paste --watch` para el historial del portapapeles |
| [xclip](https://github.com/astrand/xclip) | GPL-2.0-or-later | El portapapeles en X11 sin Klipper |
| [ydotool](https://github.com/ReimuNotMoe/ydotool) | AGPL-3.0-only | Pegar, cuando el portal no funciona |
| [wtype](https://github.com/atx/wtype) | MIT | Pegar, en algunos compositores de Wayland |
| [xdotool](https://github.com/jordansissel/xdotool) | BSD-3-Clause | Pegar en X11 |
| [xprop](https://gitlab.freedesktop.org/xorg/app/xprop) | MIT | La ventana activa en X11 |
| [kdialog](https://invent.kde.org/utilities/kdialog) | GPL-2.0-or-later | Las preguntas, una por una, sin Qt para Python |
| [curl](https://curl.se) | curl | Solo algunos ejemplos incluidos (BibTeX a partir de un DOI) |

py-abbr puede correr además la orden `claude` de [Claude Code](https://code.claude.com),
de Anthropic, para preguntarle a Claude (el campo `ai`, la manera de entrada). No es
software libre; py-abbr no la incluye, ni ninguna parte de ella, y solo la llama como un
programa aparte cuando está instalada.


Lo que traen la AppImage y el Flatpak, y con qué se hacen
---------------------------------------------------------

La AppImage y el Flatpak (desde la 4.8.0) llevan dentro parte del software de
arriba, y se hacen con las herramientas de abajo. El código fuente de todo lo
que llevan está donde apuntan los enlaces (PyPI, los sitios de cada proyecto, y
Ubuntu para su GLib).

| Software | Licencia | Dónde, y para qué |
|---|---|---|
| [Python](https://www.python.org) 3.14 | PSF-2.0 | Dentro de la AppImage, como lo compila python-appimage; el Flatpak usa el de su runtime |
| [python-appimage](https://github.com/niess/python-appimage) (Valentin Niess) | GPL-3.0-or-later | Su AppImage de Python, que `tools/bundle-appimage.py` desempaqueta y usa como base de la de py-abbr; nada de su código está en py-abbr |
| [PyQt6](https://www.riverbankcomputing.com/software/pyqt/), PyQt6-sip y el Qt 6 de las ruedas PyQt6-Qt6 (Riverbank Computing, The Qt Company) | GPL-3.0-only, BSD-2-Clause, LGPL-3.0-only | Dentro de los dos, como ruedas de PyPI (las versiones de `uv.lock`); Qt como biblioteca que se carga al ejecutarse |
| [dbus-python](https://gitlab.freedesktop.org/dbus/dbus-python), [PyGObject](https://pygobject.gnome.org), [PyYAML](https://pyyaml.org) | MIT, LGPL-2.1-or-later, MIT | Dentro de los dos; dbus-python y PyGObject compilados desde su código de PyPI |
| [GLib](https://gitlab.gnome.org/GNOME/glib): `libgirepository-2.0` y los typelib de GLib, GObject y Gio, de Ubuntu 24.04 | LGPL-2.1-or-later | Dentro de la AppImage, para PyGObject (el resto de GLib es el del sistema) |
| [Freedesktop SDK](https://freedesktop-sdk.io): el runtime `org.freedesktop.Platform` 26.08 | MIT y las licencias de sus partes | La base del Flatpak, que se instala de Flathub; no va dentro del archivo `.flatpak` |
| [appimagetool](https://github.com/AppImage/appimagetool) y su [runtime](https://github.com/AppImage/type2-runtime) (el proyecto AppImage) | MIT | Empaqueta la AppImage; su runtime es el comienzo del archivo |
| [Flatpak](https://flatpak.org) y [flatpak-builder](https://github.com/flatpak/flatpak-builder) | LGPL-2.1-or-later | Construyen el Flatpak; dentro de él, `flatpak-spawn` corre los programas del sistema |
| [meson-python](https://github.com/mesonbuild/meson-python), [pyproject-metadata](https://github.com/pypa/pyproject-metadata), [patchelf](https://github.com/NixOS/patchelf) | MIT, MIT, GPL-3.0-or-later | Solo para compilar dbus-python y PyGObject; se quitan del Flatpak después |
| [Ubuntu](https://ubuntu.com) 24.04 (su imagen de contenedor) | Varias licencias libres | Solo el sistema donde se compilan dbus-python y PyGObject para la AppImage |


Datos e ideas tomados de otros proyectos
----------------------------------------

| Proyecto | Autores | Licencia | Qué se tomó |
|---|---|---|---|
| [Breeze](https://invent.kde.org/plasma/breeze) (sus esquemas de color `BreezeLight.colors` y `BreezeDark.colors`) | KDE: Andrew Lake, Marco Martin, Nate Graham, Noah Davis, Neal Gompa, David Redondo, Thomas Duckworth | LGPL-2.0-or-later | Copiados: los colores de los temas Breeze y Breeze Dark (ventana, vista, botón, selección, ayudas emergentes y enlaces), en `py_abbr_themes.py`. Las sombras de los bordes (Light, Mid, Dark, Shadow) y el color del texto desactivado son propios. |
| [Nord](https://www.nordtheme.com) | Sven Greb (Arctic Ice Studio) y colaboradores | MIT | Los colores de su paleta, para el tema Nord, tal como están en py-pdftools; el color de la selección es más oscuro que el de Nord, para que su texto se lea (4,5 a 1). |
| [Solarized](https://ethanschoonover.com/solarized/) | Ethan Schoonover | MIT | Los colores de su paleta, para los temas Solarized Light y Solarized Dark, tal como están en py-pdftools; el texto del claro es más oscuro que el gris original, que se ve poco sobre su crema. |
| [doom-themes](https://github.com/doomemacs/themes) (commit a592029) | Henrik Lissner y colaboradores | MIT | Copiado: los colores de diecisiete de sus temas (doom-one, doom-one-light, doom-vibrant, doom-dracula, doom-gruvbox, doom-gruvbox-light, doom-tokyo-night, doom-palenight, doom-material, doom-zenburn, doom-nord-light, doom-tomorrow-day, doom-nord-aurora, doom-ayu-dark, doom-ayu-mirage, doom-ayu-light, doom-moonlight): `bg`, `bg-alt`, `fg`, `blue`, `dark-blue`, `red` y `magenta` (o `violet`), leídos de sus archivos `.el`, en `py_abbr_themes.py`. Los botones, las filas alternas, las sombras y el texto desactivado son mezclas de su `bg` y su `fg`, hechas aquí. Varios de estos temas son las versiones de Doom de otros (Atom One, Dracula, el Gruvbox de morhetz, Tokyo Night, el Material de equinusocio, Zenburn, Nord, Tomorrow, Ayu, Moonlight); los colores se toman como los tiene doom-themes. Su Monokai Pro, versión de un tema comercial, quedó fuera. No se copió código. |
| [Albert](https://github.com/albertlauncher/albert) (commit c703546, v35.2.0) | Manuel Schneider y colaboradores | Licencia de Albert v1.1 (propia; no es libre: no permite redistribuir versiones modificadas, así que no es compatible con la GPL) | Solo ideas, de su código fuente (leído, no copiado; nada de él podía copiarse): los elementos de reserva que se ofrecen cuando nada coincide (`fallbackhandler.h`), las erratas aceptadas en el comienzo de una palabra mientras se escribe, una cada cuatro letras más o menos (`matcher.cpp`), la puntuación de una coincidencia según cuánto del nombre cubren las letras escritas (`matcher.cpp`), la recuperación de búsquedas anteriores filtradas por lo escrito (`inputhistory.cpp`) y el cálculo de los resultados lentos en otros hilos, dejando de lado los de una consulta que cambió (sus manejadores asíncronos de consultas). El código de py-abbr para todo ello es propio. |
| [CopyQ](https://github.com/hluk/CopyQ) | Lukas Holecek y colaboradores | GPL-3.0-only | Solo ideas, de su código (leído, no copiado): mirar el portapapeles en Wayland con el protocolo «data control», y por XWayland en GNOME, que no lo tiene; no guardar lo que un gestor de contraseñas marca (`x-kde-passwordManagerHint`); y, para la pestaña Apariencia, los números de las filas que se pueden ocultar, las filas alternas, la opacidad de la ventana y el espacio de la lista (sus opciones de tema `show_number`, `alt_bg`, `transparency`, `item_spacing`). Para la 4.4.0, de su documentación: arrastrar un elemento fuera de la ventana a otro programa, y sus pestañas, modelo de los encabezados de grupo y de `#grupo` en la ventana; pausar el historial (su «Disable Clipboard Storing», en sus preguntas frecuentes) y no guardar los textos copiados que coincidan (de su README). También: pegar sin formato (sus preguntas frecuentes), notas en los elementos, y los últimos elementos en el menú de la bandeja (su README). |
| [cliphist](https://github.com/sentriz/cliphist) | Senan Kelly y colaboradores | GPL-3.0-only | Solo ideas: mirar con `wl-paste --watch`, guardar lo copiado tal cual, unir las repeticiones, los límites de entradas y de tamaño, saltarse lo que `wl-paste` señala como sensible. |
| [GPaste](https://github.com/Keruspe/GPaste) | Marc-Antoine Perennou y colaboradores | BSD-2-Clause | Solo ideas: entradas fijadas (sus favoritos) que los límites nunca quitan, imágenes, la selección primaria. También sus teclas que sincronizan la selección y el portapapeles (su esquema de configuración). |
| [diodon](https://github.com/diodon-dev/diodon) | Oliver Sauder y colaboradores | GPL-2.0-or-later | Solo la idea de devolver la última entrada cuando el portapapeles se vacía (su «keep clipboard content»). También su sincronización entre la selección y el portapapeles (su página de manual). |
| [greenclip](https://github.com/erebe/greenclip) | Romain Gérard | BSD-3-Clause | Solo ideas: programas excluidos del historial, un límite de tamaño, las imágenes como archivos. |
| [clipse](https://github.com/savedra1/clipse) | M Savedra y colaboradores | MIT | Solo ideas: fijar, programas excluidos, pegar la entrada elegida; y su filtro aproximado, para la búsqueda aproximada de la 4.4.0 (de su README). También su selección múltiple, para pegar varias entradas juntas. |
| [clipcat](https://github.com/xrelkd/clipcat) | xrelkd y colaboradores | GPL-3.0-only | Solo la idea de guardar la selección primaria como otra fuente. También su opción `synchronize_selection_with_clipboard`, modelo de `sync_selection` (de su README). |
| [clipmenu](https://github.com/cdown/clipmenu) | Christopher Down | MIT | Solo la idea de una lista sencilla, de una línea por entrada: la densidad «compacta» de la ventana. |
| [espanso](https://espanso.org) | Federico Terzi y colaboradores | GPL-3.0-only | Su formato de archivo, que lee el importador (`py_abbr_import.py`), y dos ideas, de su README y de los nombres de sus módulos de interfaz: una búsqueda que perdona letras de menos, y una pantalla de bienvenida para el primer arranque (los primeros pasos de la 4.4.0); y sus configuraciones por aplicación (README), la idea de `apps`. No se copió ni se leyó código de espanso. |
| [Beeftext](https://github.com/xmichelo/Beeftext) | Xavier Michelon | MIT | Solo ideas, de los textos de su interfaz: el atajo global elegido en las preferencias del propio programa, un «Getting Started» para quien empieza, y su opción «Restore clipboard after combo substitution», modelo de `restore_clipboard`. No se leyó código. También sus copias de seguridad automáticas de la lista, modelo de las copias con fecha del diálogo de configuración. |
| [Unicode CLDR](https://cldr.unicode.org), sus anotaciones de emojis | Unicode, Inc. | Unicode-3.0 | No se copia: se lee al ejecutarse, del sistema (`cldr-emoji-annotation` de Fedora, `/usr/share/unicode/cldr/common/annotations*/`), los nombres y las palabras clave de los emojis para `emoji`. |
| [Datos de emojis de Unicode](https://www.unicode.org/Public/emoji/latest/) (`emoji-data.txt`) | Unicode, Inc. | Unicode-3.0 | Copiado: dos listas de puntos de código en `py_abbr_emoji.py`, los emojis por debajo de U+1F000 (`Emoji=Yes`) y los que desde U+1F000 se dibujan como texto si no se pide otra cosa (`Emoji_Presentation=No`), para distinguir los emojis de otros símbolos y añadir U+FE0F donde hace falta. |
| [ibus-typing-booster](https://github.com/mike-fabian/ibus-typing-booster) | Mike FABIAN | GPL-3.0-or-later | Código leído, no copiado (`engine/itb_emoji.py`): buscar caracteres por su nombre Unicode con `unicodedata` de Python, y que un código escrito dé su carácter, dejando fuera los sustitutos y los de uso privado. El modelo de `char`. |
| [fcitx5](https://github.com/fcitx/fcitx5) | CSSlayer (Weng Xuetian) y colaboradores | LGPL-2.1-or-later | Código leído, no copiado (versión 5.1.23: `src/modules/quickphrase/quickphraseprovider.cpp`, `src/lib/fcitx-utils/stringutils.cpp`, `src/modules/dbus/dbusmodule.cpp`): el formato de los archivos `.mb` de la Frase rápida y sus escapes, dónde los busca fcitx5, y su método D-Bus `ReloadAddonConfig`. py-abbr solo escribe un archivo para ella y llama a ese método. |
| [fcitx5-lua](https://github.com/fcitx/fcitx5-lua) | Weng Xuetian (CSSlayer) | LGPL-2.1-or-later | Código leído, no copiado (`src/addonloader/luaaddonstate.cpp`, `src/addonloader/base.lua`, `test/addon/testlua.conf`): cómo se declara un complemento de Lua y dónde lo busca fcitx5, y sus funciones `addQuickPhraseHandler` y `addConverter`, que usa el complemento de py-abbr. El complemento de py-abbr corre dentro de él cuando está instalado. |

Los temas Sepia y Alto contraste, y el diseño de los temas (paletas enteras, el
contraste revisado por una prueba), vienen de py-pdftools, del mismo autor. De
ahí viene también la manera de hacer la AppImage: `tools/bundle-appimage.py`
sigue al de py-pdftools.

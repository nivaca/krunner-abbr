# py-abbr 4.8.0: descripción

## Análisis

py-abbr expande abreviaturas. Se escribe un nombre corto, por ejemplo `isod`, y el programa pone en el portapapeles el texto que le corresponde (en este caso, la fecha de hoy), o lo pega directamente en la ventana donde se estaba trabajando. Funciona de dos maneras: como complemento de KRunner, el lanzador de KDE Plasma 6, donde se escribe la palabra clave y la abreviatura (`ex isod`), y como una ventanita propia, que se abre con una combinación de teclas y sirve también en otros escritorios, como GNOME.

Nació de una necesidad diaria del autor, que escribe textos en LaTeX, en latín y en español y repetía a mano las mismas fechas, firmas, órdenes de citación y comillas. De ahí salieron los requisitos. Las abreviaturas tenían que estar en un solo archivo de texto que se pudiera editar a mano o con un diálogo, y no ser solo texto fijo: fechas en cualquier formato e idioma, el texto escrito después del nombre, el contenido del portapapeles, preguntas que se contestan en un formulario, órdenes de la terminal y otras abreviaturas incluidas. Hacían falta también transformaciones del texto (mayúsculas, título en inglés o en español, números romanos, vocales largas del latín, las comillas de cada idioma) y que estas pudieran aplicarse por sí solas al portapapeles.

Pegar debía funcionar en Wayland sin instalar nada aparte y teniendo en cuenta que las terminales pegan con otras teclas. Con la versión 3.0.0 se sumó otro requisito: usar las mismas abreviaturas sin KRunner, con la misma configuración, y que esa ventana abriera rápido. La 4.4.0 tomó cinco ideas de otros gestores del portapapeles y expansores de texto: encontrar un nombre aunque falten letras, ver los grupos en la ventana, fijar los atajos globales desde el propio programa, guiar el primer arranque y arrastrar un resultado a otro programa. Después vinieron seis más, casi todas para el historial: que pegar una abreviatura no se lleve lo que estaba copiado, pausar el historial, no guardar ciertos textos, olvidar las entradas viejas, convertir una entrada en abreviatura y ofrecer algunas abreviaturas solo en ciertos programas.

Al pegar, el programa guarda lo que había en el portapapeles, deja anotado durante cinco segundos lo que va a pegar (una nota en `~/.local/state/py-abbr` que cualquier proceso de py-abbr lee, porque el servicio de KRunner también pega) para que el historial no lo guarde, y medio segundo después del pegado devuelve lo anterior.

Una tercera tanda hizo del historial algo que se recorre y se edita: cada entrada dice cuándo se copió y de qué programa, admite una nota que `clip` también busca, se puede corregir, y varias se pegan juntas; `clip img`, `clip pin` y `clip today` filtran. Se sumaron la selección y el portapapeles a la par, pegar sin formato y copias con fecha del archivo de configuración. Preguntarle a KWin por la ventana en cada copia sacó a la luz un defecto viejo: el motor guardaba una sola pregunta a la vez y perdía la anterior; ahora la respuesta les llega a todos los que preguntaron. Al final llegó `char`, que busca un carácter por su nombre Unicode (`char alpha` da α), con el `unicodedata` de Python. Y para escribir abreviaturas sin pegar, py-abbr le da las fijas a la Frase rápida de fcitx5, en un archivo que este lee, y las demás mediante un complemento de Lua que le pregunta a la ventana en marcha: su tecla y el nombre las escriben en cualquier programa, también en las terminales.

py-abbr es software libre, bajo la Licencia Pública General de GNU, versión 3 o posterior. Hasta la versión 3.0.0 se llamó krunner-abbr, porque al principio era solo un complemento de KRunner; desde la 4.0.0 se llama py-abbr, y en el primer arranque mueve por sí solo la configuración de las carpetas del nombre viejo a las del nuevo. Lo escribió Nicolas Vaughan, profesor asociado de Literatura de la Facultad de Artes y Humanidades de la Universidad de los Andes (Bogotá, Colombia), entre octubre y diciembre de 2026.

## Diseño

El programa se divide en módulos de Python con tareas separadas. `py_abbr_config` lee la configuración (un archivo TOML) y lleva la cuenta de uso de cada abreviatura, que sirve para ordenar los resultados. `py_abbr_template` expande las plantillas y `py_abbr_filters` contiene los filtros. `py_abbr_match` decide qué abreviaturas, órdenes o filtros corresponden a una consulta, mientras que `py_abbr_desktop` habla con el escritorio: el portapapeles, el pegado y las notificaciones.

Sobre estos está el motor, `py_abbr_engine`, que arma los resultados de una consulta y ejecuta el elegido. No sabe nada de KRunner y lo usan dos interfaces. Una es `py_abbr_krunner`, el servicio D-Bus que KRunner llama; la otra, `py_abbr_window`, la ventana independiente, que se arranca con `py_abbr_app`. Completan el conjunto el diálogo de configuración (`py_abbr_settings`), el formulario de las preguntas (`py_abbr_form`), las páginas de ayuda y de la lista (`py_abbr_help`) y el importador de archivos de espanso (`py_abbr_import`). `py_abbr.py` es solo la línea de comandos.

La decisión principal fue separar el motor de KRunner. Antes de la versión 3.0.0 esa lógica vivía dentro del servicio; al sacarla, la ventana pudo usar exactamente las mismas reglas. Para no duplicar, la ventana añade por dentro la palabra clave antes de lo que se escribe, de modo que la búsqueda se comporta igual que en KRunner aunque el usuario no la escriba.

La ventana es solo la línea de búsqueda mientras no se escribe nada, como KRunner, y los resultados se abren debajo al escribir; la lista y la vista previa toman la altura de lo que muestran, y la línea de teclas da solo las del resultado elegido (F1, todas). Su icono en la bandeja lo dibuja el propio programa, para no confundirlo con un gestor del portapapeles. El diálogo de configuración sirve para las dos interfaces: además de las opciones comunes, tiene una pestaña para la ventana, guardada en una tabla propia, `[window]`, con la fuente, los colores (los del sistema o un tema: Breeze, Nord, Solarized, Sepia, Alto contraste o uno de Doom Emacs), el tamaño, la vista previa, el cierre al perder el foco, el icono de la bandeja y el arranque con la sesión. La ventana aplica los cambios del archivo en cuanto se guardan.

En pantalla el programa se llama py-abbr: en el menú (con la descripción «Abbreviation expander»), la ventana, la bandeja, las notificaciones, el diálogo de configuración y la lista de complementos de KRunner. Intro copia y Ctrl+Intro copia, cierra la ventana y pega, al cabo de un tiempo que se puede fijar (medio segundo); estas teclas y las demás (Ctrl+, abre la configuración) se cambian en la pestaña Keys. La ventana abre arriba, como KRunner, o en el centro; en Plasma con Wayland la ubica un script de KWin. La palabra clave de KRunner está en la última pestaña, KRunner.

### Búsqueda, grupos y atajos

La búsqueda aproximada acepta, desde tres letras, los nombres con esas letras en orden si la primera coincide. Después vienen las palabras de la descripción y de las palabras clave, y al final las del texto; con varias palabras, deben estar todas, en cualquier orden. Los nombres de los grupos no son filas aparte (moverían los números de las teclas): se pintan encima de la primera fila de cada grupo. Los atajos globales no van en el archivo sino en el servicio de atajos de Plasma, donde el diálogo los lee y los cambia. Los primeros pasos aparecen solo para quien nunca usó el programa (sin archivo de usos).

Los datos son simples: el archivo de abreviaturas del usuario, un archivo JSON con la cuenta de uso y el permiso del portal de escritorio para pegar. Hay una sola instancia de la ventana: tiene un nombre en D-Bus, y la orden que se lanza con la combinación de teclas solo le pide que se muestre o se esconda.

Nada sale del equipo sin que el usuario lo mande: para proponer una abreviatura a los ejemplos, `py_abbr_suggest` solo abre en el navegador una incidencia de GitHub ya escrita.

## Implementación

Está escrito en Python 3.14 o posterior, unas 18 300 líneas en total. Usa dbus-python y PyGObject para D-Bus y para el bucle de GLib; PyQt6 o PySide6 para las ventanas; PyYAML para importar de espanso, y `anthropic` para la API de Claude, ambas opcionales. El resto es la biblioteca estándar.

### Pegar en Wayland

En Wayland un programa no puede mandar teclas a otras ventanas. Se usa el portal de control remoto del escritorio, que KWin implementa: Plasma pide permiso una vez y el programa guarda una ficha que renueva cada vez. Para saber si la ventana activa es una terminal (que pega con Ctrl+Mayús+V), el programa carga un pequeño script de KWin que le devuelve la clase de la ventana por D-Bus. En X11 se usa `xprop`; en GNOME con Wayland no hay cómo saberlo y se pega con Ctrl+V. `ydotool`, `wtype` y `xdotool` quedan como respaldo.

### Qt y GLib

El motor usa GLib para sus temporizadores e hilos, y la ventana, Qt, cuyo bucle de eventos corre también el de GLib. PySide6 se cae si su `shiboken6` es de otra versión; por eso `py_abbr_qt` prueba primero PyQt6.

### Temas de color

Los temas son paletas de Qt: el del sistema, Breeze y Breeze Dark (de KDE), Nord, Solarized claro y oscuro, Sepia y Alto contraste, de py-pdftools, y diecisiete de Doom Emacs (doom-themes). Valen para toda la aplicación, y una prueba revisa que el texto de cada uno se lea con un contraste de 4,5 a 1.

### La interfaz en español

La interfaz habla inglés o español (`language` en `[settings]`; si no, el del sistema). `py_abbr_i18n.py` traduce los textos ingleses del programa; el diálogo de configuración se arma en inglés y luego se traduce entero, y los textos hechos con datos (mensajes, resultados de KRunner) piden su traducción uno a uno. Una prueba arma el diálogo en los dos idiomas y falla si algún texto queda en inglés. Las páginas de ayuda y el README siguen en inglés.

### El historial del portapapeles

py-abbr guarda su propio historial del portapapeles (texto e imágenes, y si se quiere la selección primaria), para no depender de Klipper. Lo guarda la ventana residente en una base SQLite, que KRunner también lee. En Wayland mira el portapapeles con `wl-paste --watch`, que usa el protocolo «data control» del compositor (KWin lo tiene); en GNOME, que no lo tiene, y en X11, con un pequeño ayudante por XWayland, como CopyQ. No guarda lo que un gestor de contraseñas marca como secreto ni lo que copian los programas excluidos, y devuelve la última entrada cuando el portapapeles se vacía.

### Reemplazar a Klipper

`py-abbr app --replace-klipper` deja el historial de py-abbr en lugar de Klipper: quita el Portapapeles de la bandeja con el guion de Plasma (`evaluateScript`, por D-Bus), le quita Meta+V a Klipper y se lo da, por kglobalaccel, a un pequeño archivo `.desktop` que abre el historial, salvo que otro atajo ya tenga la tecla. `install.sh` pregunta si hacerlo; con el RPM, que no puede tocar la sesión de nadie, la ventana lo sugiere una vez en una notificación. `--use-klipper` lo deshace.

### La apariencia y la ubicación

La pestaña Apariencia junta la fuente, los colores y diez opciones de la lista y la ventana (la densidad, los números, los iconos, las filas alternas, la vista previa, la opacidad, las esquinas, el borde…), con ideas de CopyQ y de clipmenu. En Wayland la ventana no se ubica sola: un guion de KWin queda cargado, la espera y la pone en su sitio en cuanto KWin la recibe, antes de dibujarla; el mismo guion le da la opacidad, que Qt no puede poner allí.

### Rapidez

La lista entera tardaba 14 ms, casi todo en leer el portapapeles 41 veces; leído una vez por consulta, 5. En la ventana, una `{cmd:…}` corre en otro hilo y la fila dice «Ejecutando…» hasta acabar; KRunner sí la espera. Varias ideas de la búsqueda (las abreviaturas de reserva, las erratas al escribir, el orden por cercanía, las búsquedas de antes con Ctrl+Arriba, ese cálculo aparte) vienen de Albert, cuyo código, que no es libre, se leyó sin copiar nada.

## Validación

Hay 255 pruebas automáticas en `tests/`. Revisan los filtros y las plantillas (argumentos, portapapeles, preguntas, cursor) y la manera en que una consulta encuentra abreviaturas. También comprueban el motor: los resultados, la copia, el pegado con las teclas de una terminal y que el portapapeles se lea una sola vez, además de las opciones de la ventana, que se revisan y se aplican al instante. Verifican además que las respuestas del servicio de KRunner puedan mandarse por D-Bus y ponen a prueba la ventana, el diálogo de configuración y el formulario sin pantalla, la línea de comandos y las páginas de ayuda. Usan una copia de la configuración de ejemplo y un escritorio de mentira, así que nunca tocan el portapapeles real; los atajos se prueban con un Plasma de mentira, nunca con el de la sesión, y la variable `PY_ABBR_NO_AI` impide que una prueba le mande algo de verdad a Claude. La petición a la API se revisó aparte contra un servidor local, con la biblioteca de Fedora (0.87) y con la de uv (2.16). `tools/test.py` corre cada archivo en un proceso propio, todos a la vez, en un segundo más o menos; el RPM las corre también al construirse, y lo mismo hacen la AppImage y el Flatpak, cada uno con su propio Python y sus bibliotecas, antes de empaquetarse. Luego cada paquete corre una vez con una carpeta personal vacía.

Hubo además comprobaciones manuales. En la reorganización de la versión 3.0.0 se compararon las respuestas del runner viejo y del nuevo para las mismas consultas: solo difería un UUID aleatorio. Las páginas de ayuda, generadas con un portapapeles fijo, solo cambiaron en los ejemplos aleatorios. El runner real respondió por D-Bus después de cada cambio, y la instancia única de la ventana se probó por D-Bus sin pantalla. `install.sh` y `uninstall.sh` se corrieron en carpetas temporales, y el ZIP se instaló desde una carpeta aparte.

Los paquetes de una versión se firman y cada firma se comprueba como lo haría quien los descarga: el RPM con `rpmkeys` en una base de datos propia, y lo demás con `gpg` en una carpeta temporal, en ambos casos con solo la clave pública que se publica.

## Plataforma

Funciona en Linux. Como complemento necesita KDE Plasma 6 con KRunner, en Wayland o en X11; la ventana independiente sirve también en otros escritorios, como GNOME. Pide Python 3.14 o posterior, dbus-python y PyGObject, y para las ventanas PyQt6 o PySide6. El portapapeles se maneja con Klipper si está; si no, con `wl-clipboard` o con `xclip`. El icono de la bandeja aparece donde el escritorio la tiene, y en GNOME eso requiere la extensión AppIndicator. La sombra y el fundido de la ventana los pinta el propio programa sobre un fondo transparente, así que piden un compositor (KWin lo es); el fundido sigue la velocidad de las animaciones de Plasma y desaparece cuando estas están apagadas.

El RPM no exige Plasma: sin KRunner, los dos archivos del complemento simplemente no se usan, y la ventana funciona igual. Recomienda PyQt6 o PySide6, `kdialog` solo si Plasma está instalado, y `cldr-emoji-annotation`, los nombres y las palabras clave de los emojis en muchos idiomas que lee `emoji`; sin él, la búsqueda usa los nombres Unicode en inglés que trae Python.

Con fcitx5 como método de entrada, la Frase rápida recibe las abreviaturas (`quick_phrase`): las fijas siempre, las demás si están fcitx5-lua y la ventana en marcha; sin fcitx5, la opción no hace nada.

Algunas cosas solo existen en Plasma, porque dependen de KWin o de sus servicios: los atajos globales que fija el diálogo, el reemplazo de Klipper y el campo `apps`. Para este último, un script de KWin le avisa a py-abbr qué programa toma el foco; se carga solo si alguna abreviatura lo usa, para no mandar un mensaje por D-Bus en cada cambio de ventana a quien no lo necesita. En otros escritorios esas abreviaturas se ofrecen en todas partes.

Para otros sistemas Linux están la AppImage y el Flatpak, que traen Python 3.14, PyQt6, dbus-python y PyGObject. La AppImage pide glibc 2.39 y GLib 2.80 o posteriores (Ubuntu 24.04, Debian 13, Fedora 40); lleva `libgirepository-2.0` y los typelib de GLib, pero usa la GLib del sistema. El Flatpak usa el runtime `org.freedesktop.Platform` 26.08 de Flathub. No es un sandbox: tiene todo el bus de la sesión y los archivos del sistema, y corre los programas del sistema (`wl-copy`, `ydotool`, `kdialog`, `claude`…) con `flatpak-spawn --host`; de eso se encarga el módulo `py_abbr_host.py`, por el que pasa toda llamada a un programa externo. No tiene red, así que allí `[ai] backend = "api"` no sirve. En el Flatpak el servicio de KRunner se llama `io.github.nivaca.AbbrApp.KRunner`, porque Flatpak solo exporta nombres que empiezan por el id de la aplicación.

No funciona en Windows ni en macOS, porque depende de D-Bus y de los portales del escritorio de Linux. No necesita Internet. Solo algunas abreviaturas de ejemplo (las que traen BibTeX a partir de un DOI) se conectan a la red, con `curl`, y las que le preguntan a Claude (campo `ai` o filtro `ai(…)`), que mandan el texto al pulsar Intro, nunca mientras se escribe. Para estas hace falta la orden `claude` de Claude Code, con la cuenta de quien la usa, o la biblioteca `anthropic` (paquete `python3-anthropic`, que el RPM solo sugiere) y una clave de la API, que se paga por uso.

## Ambiente

Se desarrolló en Fedora 45, con KDE Plasma 6 y KWin en Wayland, y Python 3.15. El código está en GitHub (https://github.com/nivaca/py-abbr), y allí mismo se publican las versiones; desde la 4.2.0 cada una se deposita también en Zenodo (https://doi.org/10.5281/zenodo.24735541). Cada una trae el RPM, un ZIP del programa, el código fuente, una AppImage y un Flatpak, cada archivo con su firma (`.asc`), y `SHA256SUMS` con la suya. Las arma y firma `tools/release.py`; la AppImage la hace `tools/bundle-appimage.py` (compila dbus-python y PyGObject en un contenedor de Ubuntu 24.04, con podman o docker) y el Flatpak `tools/bundle-flatpak.py`, con `flatpak-builder` y las versiones de `uv.lock`. El manual del usuario, en inglés y en español (`docs/MANUAL_en.pdf`, `docs/MANUAL_es.pdf`), explica todo con imágenes; esas imágenes, y las del README, las hace `tools/screenshots.py` sin pantalla, con los ejemplos del programa. El RPM instala los dos manuales con su documentación.

Para correrlo desde la carpeta sin instalarlo, la carpeta es también un proyecto de uv (`pyproject.toml`, `uv.lock`): `uv sync` hace un entorno propio con todas las bibliotecas y `uv run py_abbr_app.py` abre la ventana. Hay varias maneras de instalarlo. En Fedora, desde Copr: `sudo dnf copr enable nivaca/py-abbr` y `sudo dnf install py-abbr`. Con el RPM de una versión (`sudo dnf install py-abbr-4.2.0-1.fc45.noarch.rpm`), el programa queda en `/usr/share/py-abbr` con la orden `py-abbr`. Desde la carpeta del programa o desde el ZIP basta `./install.sh`, que registra el complemento en KRunner y la ventana en el menú de aplicaciones. La AppImage se instala con `./py-abbr-4.8.0-x86_64.AppImage install`, que corre ese mismo `install.sh` con la ruta de la AppImage, y el Flatpak con `flatpak install --user py-abbr-4.8.0-x86_64.flatpak`. Conviene usar uno solo de los cuatro. En KRunner se escribe la palabra clave y la abreviatura (`ex isod`); la ventana se abre con `py-abbr app` o con `./py_abbr_app.py`, orden a la que conviene asignarle una combinación de teclas global.

Las abreviaturas que se proponen para los ejemplos llegan como incidencias de GitHub; `tools/examples.py` las lista con la orden `gh`, señala las que corren órdenes, leen archivos o repiten un nombre, añade las elegidas a `abbreviations.toml` y, una vez publicadas, cierra sus incidencias. Los atajos propuestos son Meta+Alt+Espacio para la ventana, que los primeros pasos ya traen puesto, y Meta+V para el historial; el esquema `py-abbr.kksrc`, que el paquete deja en `/usr/share/kcmkeys/` (`install.sh`, en `~/.local/share/kcmkeys/`), los da los dos: Preferencias del sistema lo muestra por su nombre al importar en Atajos.

La configuración está en `~/.config/py-abbr/abbreviations.toml`. Se puede editar a mano o con el diálogo (`ex settings`, o `py-abbr settings`), que guarda además copias con fecha en `~/.local/state/py-abbr/backups/` y puede llevar los ajustes y las abreviaturas a un archivo aparte, y traerlos de vuelta (todo, solo los ajustes o solo las abreviaturas). La cuenta de uso y el permiso del portal quedan en `~/.local/state/py-abbr/`, y las páginas de ayuda en `~/.cache/py-abbr/`. Para escribir al autor: nicolasvaughan@proton.me.

# Guía de Plasma Windows 11

🌐 [English](guide.md) · **Español**

[Portada y vídeo](../README.es.md) · [Instalar](#instalar) · [Atajos](#uso) · [Archivos](#vista-previa-y-selección-en-archivos) · [Bandeja](#bandeja-compacta) · [Energía](#energía-y-batería) · [Volver atrás](#volver-atrás)

Perfil de escritorio para **CachyOS / Arch, KDE Plasma 6.8 y Wayland**. Se probó con Plasma 6.8.4, Qt 6.12.1 y Nautilus 51.2 en una Surface Go 3 LTE. Usa el panel, las tareas, la bandeja, el reloj y el diálogo de sesión de KDE. Inicio y Vista de tareas se instalan como componentes del usuario.

## Cambiar entre claro y oscuro

Las instalaciones nuevas de `base`, `surface-go3` y `huawei-d14` empiezan con **Windows 11 Dark** y el fondo **Bloom** oscuro. Al cambiar a **Windows 11 Light**, Plasma usa automáticamente la imagen clara del mismo fondo.

1. Pulsa **Win+I** y abre **Ajustes rápidos** (*Quick Settings*).
2. Elige **Windows 11 Light** o **Windows 11 Dark** y pulsa **Apply**. KDE también ofrece **Automatic** para cambiar según su ciclo de día y noche. La instalación conserva la preferencia automática anterior.
3. También puedes entrar en **Global Theme** desde esa página. Selecciona una de las dos vistas previas y aplica **Appearance settings**. Deja **Desktop and window layout** desmarcado: Plasma ofrece la distribución de Breeze como alternativa y puede sustituir la barra personalizada.

El tema global coordina colores, iconos, decoración Aurorae, panel, Inicio y aplicaciones compatibles con la preferencia de color del escritorio. Cambiar solo **Colors** puede dejar los marcos de las ventanas en el otro modo. En **Wallpaper**, selecciona **Windows 11 Bloom** o **Windows Modern Sky** y deja **Switch dynamic wallpapers** en **Based on whether the Plasma style is light or dark**.

## Uso

| Teclas | Acción |
|---|---|
| `Win` y escribir | Inicio. Busca «explorador», «configuracion», «recortes», «bloc de notas» o «administrador de tareas». |
| `Win` y escribir `wor`, `exc` o `powerp` | Buscar WordCraft, GridCraft o DeckCraft. Si falta la aplicación, aparece la opción de instalarla desde ArtCraft Launcher. |
| `Win+C` · `Win+V` | Copiar · pegar con [xremap](#copiar-y-pegar-con-xremap), activado por defecto. |
| `Win+E` · `Win+1` · `Win+2` | Abrir Nautilus · activar Archivos · activar el navegador predeterminado. |
| `Win+3` | Abrir la Tienda (Shelly) cuando está integrada y se conservan los atajos numéricos de Plasma. |
| `Win+I` · `Win+R` · `Win+S` | Preferencias del sistema · ejecutar con KRunner · buscar con KRunner. |
| `Win+Tab` · `Alt+Tab` | Vista general · cambiar de ventana. |
| `Win+←/→` · `Win+Z` | Acoplar a un lado · elegir una distribución de ventanas. |
| `Win+↑` · `Win+↓` | Maximizar · restaurar y luego minimizar. En una mitad, las flechas permiten acoplar a una esquina. |
| `Win+Mayús+↓` | Restaurar la ventana. |
| `Win+Mayús+S` · `Win+Mayús+R` | Seleccionar una región para copiarla · grabar una región con Spectacle. |
| `Ctrl+Mayús+Esc` | Procesos en el Monitor del sistema de Plasma. |
| `Alt+F4` | Cerrar la ventana activa con el comportamiento habitual de la aplicación. |
| `Win+D` y luego `Alt+F4` | En el escritorio, mostrar el menú de energía y sesión de KDE. `Esc` cancela. |
| `Ctrl+Alt+Supr` | Acceso de sesión de KDE si se conservan sus atajos de fábrica. |

`Win` es `Meta` en KDE y también se conoce como `Super`. Para fijar o quitar aplicaciones, usa el menú contextual de Inicio o de la barra. El extremo derecho de la barra muestra el escritorio. Los atajos nativos de bloqueo, cambio de salida de vídeo y escritorios se conservan.

### Copiar y pegar con xremap

Los tres perfiles activan `Win+C` y `Win+V` por defecto en el teclado físico. La primera actualización desde una versión anterior también los activa: esas versiones guardaban el mismo estado al omitir xremap y al desactivarlo. Para conservar los atajos de KDE, añade `--no-xremap` a los dos comandos. A partir de esta versión se recuerda la elección. Usa `--xremap` para volver a activarlos.

```sh
./install.sh --profile base --dry-run
./install.sh --profile base --install-deps
./verify.sh
```

**Pegar una captura.** Pulsa `Win+Mayús+S`, selecciona una región y vuelve a Konsole. Pulsa y suelta `Win+V`. La imagen sigue en el portapapeles.

- **Shell local** (Bash, Zsh, Fish, Dash, Ksh, Nushell o `sh`): se inserta la ruta de una copia privada, sin pulsar Intro. Se admiten PNG, JPEG, WebP y GIF de hasta 64 MiB. Los archivos de `$XDG_RUNTIME_DIR/plasma-w11-paste/` tienen permisos `0600` y desaparecen al parar el servicio. Si necesitas conservarlos, cópialos antes de cerrar sesión.
- **Codex, Claude Code y OpenCode:** el programa recibe `Ctrl+V` para adjuntar directamente la imagen. El cliente debe admitir ese atajo en Linux. El perfil no envía el mensaje.
- **Texto y archivos:** tienen prioridad y usan el pegado habitual de la terminal, `Ctrl+Mayús+V`.

En Konsole se consulta el proceso de la pestaña activa. En otras terminales se necesita un único grupo de procesos en primer plano. Si el programa es desconocido, hay ambigüedad, cambia el foco o estás dentro de SSH o tmux, se omite el pegado de la imagen. Los terminales integrados en editores usan los atajos del editor.

**`Ctrl+C` sigue disponible para interrumpir un proceso.** Al pulsar `Win+C`, xremap evita enviar `Ctrl+C` incluso si la aplicación es desconocida. Las [reglas](../desktop/xremap/clipboard.toml) usan la clase de la ventana activa de KWin (`resourceClass`). Solo se traducen estas dos combinaciones exactas:

| Ventana activa | `Win+C` envía | `Win+V` envía |
|---|---|---|
| Konsole, Yakuake, Ghostty y terminales VTE reconocidas como GNOME Terminal, Consola, Ptyxis y Tilix | `Ctrl+Insert` | Pegado según el contenido y el programa |
| kitty, Alacritty, WezTerm y foot | `Ctrl+Mayús+C` | Pegado según el contenido y el programa |
| Nautilus, editores, navegadores y otras ventanas con clase | `Ctrl+Insert` | `Ctrl+V` |
| Sin clase o sin conexión con el puente de Plasma | `Win+C` | `Win+V` |

`Ctrl+Insert` es el atajo alternativo de copia en KDE y Nautilus. Algunas aplicaciones solo admiten `Ctrl+C`. KWin identifica la ventana completa: un terminal integrado en un editor o navegador recibe los atajos de esa ventana. Si has personalizado los atajos de tu terminal, comprueba en particular que `Ctrl+Mayús+C` esté asignado a copiar antes de usarlo con procesos importantes.

Con xremap, el instalador quita únicamente `Win+V` del historial de Klipper. Puedes abrirlo en **Bandeja → Portapapeles**. Para desactivar la integración, ejecuta `./install.sh --profile base --no-xremap` con tu perfil y opciones. Se devuelve `Win+V` a Klipper si lo tenía y sigue libre. Si solo cambia xremap, se conservan el panel y los favoritos.

**Instalación y permisos.** Se necesita systemd, `acl` y xremap con los módulos KDE y Socket. Se comprueba `/usr/bin/xremap` si existe. Si falta, `--install-deps` descarga [xremap full 0.15.21](https://github.com/xremap/xremap/releases/tag/v0.15.21) para `x86_64` o `aarch64`, verifica el tamaño del ZIP y las sumas SHA-256 del ZIP y del ejecutable, y lo instala en `/usr/local/lib/plasma-w11-xremap-0.15.21`. No se modifica la configuración personal de xremap. Si ya está en ejecución otra instancia o hay un conflicto de atajos, el instalador se detiene.

- `plasma-w11-xremap.service` requiere `sudo` para instalarse y retirarse. Lee los teclados físicos y emite eventos a través de `/dev/uinput`. Arranca con el gestor de usuario de la cuenta elegida, incluso si entras por consola. Solo admite una cuenta por equipo. La cuenta temporal del servicio recibe acceso al grupo `input` y un permiso temporal sobre `/dev/uinput`. Tu cuenta conserva sus grupos.
- `plasma-w11-xremap-bridge.service` se inicia en Plasma Wayland con tu usuario y comunica la ventana activa por un socket local restringido. Ambos procesos desactivan el registro de ventanas y la ejecución de comandos desde las reglas. El servicio usa `/etc/plasma-w11-xremap.toml`.
- `plasma-w11-terminal-paste.service` usa `python-pywayland`, `plasma-wayland-protocols`, `pkgconf` y `wl-clipboard`. El perfil reserva `Ctrl+Alt+Mayús+Insert` para comunicar el pegado de la terminal a KWin. El servicio del usuario consulta el portapapeles al pegar y comprueba el foco antes de enviar las teclas. El servicio de teclado no recibe el contenido del portapapeles.

**Prueba con teclado físico en Plasma.** Copia y pega un texto corto en KWrite. En Konsole ejecuta `sleep 60`, selecciona parte del texto visible y pulsa `Win+C`. Repite sin selección: el proceso debe seguir activo en ambos casos. Usa el `Ctrl+C` físico para detenerlo. Comprueba que `Win+V` pega el texto, que al soltar `Win` después de copiar o pegar no se abre Inicio y que `Win` por sí sola sigue abriéndolo. Repite tras volver a iniciar sesión. Para diagnosticar un fallo, consulta `systemctl status plasma-w11-xremap.service` y `systemctl --user status plasma-w11-xremap-bridge.service`.

Si se reinicia el servicio de teclado durante la sesión, se vuelve a crear el directorio del socket. Ejecuta `systemctl --user restart plasma-w11-xremap-bridge.service` para que el puente se conecte de nuevo.

### Vista previa y selección en Archivos

Abre **Archivos** (*Files*) con `Win+E`. Selecciona un archivo y pulsa `Espacio` para verlo con [GNOME Sushi](https://gitlab.gnome.org/GNOME/sushi). Usa `←` y `→` en la cuadrícula o `↑` y `↓` en la lista para pasar a otro archivo. `Espacio` o `Esc` cierran la vista previa. Si hay varios archivos seleccionados, se muestra el primero. Al escribir un nombre o una ruta, la barra espaciadora escribe un espacio.

**Word, Excel y PowerPoint.** La vista previa muestra la última versión guardada del archivo local. Usa los botones del contador o desplázate para cambiar de página. El botón de apertura del visor y el doble clic en Archivos usan la aplicación predeterminada del original. Si falta una asociación, elige el editor en **Abrir con**.

| Archivos | Conversor | Qué se muestra |
|---|---|---|
| `.docx`, `.doc` | `wordcraft-cli` | Páginas del documento. |
| `.xlsx`, `.xls` | `gridcraft-cli` | Hojas visibles del libro en orden de impresión. Una hoja puede ocupar varias páginas. |
| `.pptx`, `.ppt` | `deckcraft-cli` | Una página estática por diapositiva. |

| En la lista o cuadrícula | Acción |
|---|---|
| `Ctrl+A` | Seleccionar todo, tanto en español como en inglés. |
| `Ctrl+clic` | Añadir o quitar un archivo sin cambiar el resto de la selección. |
| `Mayús+clic` o `Mayús+flechas` | Seleccionar un intervalo desde el punto de partida. |
| `Mayús+Inicio` o `Mayús+Fin` | Extender la selección hasta el primer o último elemento. |
| `Ctrl+flechas` | Mover el foco entre archivos sin cambiar la selección. |
| `Ctrl+Espacio` | Marcar o desmarcar el archivo que tiene el foco. |
| `Ctrl+Mayús+clic` o `Ctrl+Mayús+flechas` | Ampliar un intervalo desde un archivo marcado y conservar los demás grupos. |
| `Ctrl+Mayús+A` · `Ctrl+Mayús+I` | Quitar la selección · invertirla. |

**Ejemplo:** para seleccionar el primer archivo y el tercero, haz clic en el primero, mantén `Ctrl`, pulsa dos veces `→` en la cuadrícula y luego `Espacio` antes de soltar `Ctrl`. Pulsa `Ctrl+Espacio` de nuevo para quitar solo el tercero.

Los tres perfiles incluyen `sushi` con `--install-deps`. Si ya usas Nautilus, puedes añadir solo el visor con `sudo pacman -S --needed sushi`. Si Archivos estaba abierto y `Espacio` no responde, espera a que terminen las transferencias y vuelve a abrir la aplicación. El perfil deja los atajos de selección en manos de Nautilus y GTK. `./verify.sh` comprueba la interfaz de Sushi sin abrir documentos y avisa si KDE tiene reservado alguno de los atajos comprobados.

El complemento de Sushi conserva la ruta `~/.local/share/sushi/plugins-1/plasma-w11-wordcraft.js` para poder actualizar y restaurar el visor anterior. Al arrancar comprueba `bwrap`, `prlimit` y cada conversor en `/usr/bin`. Si falta uno, Sushi conserva sus visores habituales para los formatos afectados. `./verify.sh` indica qué conversores están disponibles. Si acabas de instalar uno o de actualizar el complemento, cierra la vista previa y espera unos 15 segundos para que Sushi vuelva a cargar los visores.

Cada conversor se ejecuta en Bubblewrap, sin red y con acceso de solo lectura al documento. Sushi muestra un PDF temporal sin nombre y lo libera al cerrar o cambiar de archivo. La conversión tiene un límite de 15 segundos. Un archivo protegido, dañado o muy grande podría no mostrarse. Las fuentes disponibles y los elementos complejos pueden afectar al diseño. En `.xls` pueden faltar gráficos y parte del formato. Estos seis formatos funcionan sin LibreOffice.

Se probaron texto, PDF, imágenes PNG y los seis formatos de oficina con Nautilus 51.2, Sushi 51.3 y los paquetes de ArtCraft indicados más abajo. Las pruebas incluyeron un libro con dos hojas visibles y una oculta y presentaciones de ocho diapositivas. La compatibilidad con otros formatos depende de los códecs y visores disponibles.

### Bandeja compacta

De izquierda a derecha: **flecha, red Wi-Fi, volumen, batería, hora y fecha, mostrar escritorio**. Plasma muestra los indicadores disponibles en cada equipo. Los avisos de cámara, micrófono y pantalla compartida de KDE pueden aparecer temporalmente junto a la flecha.

Pulsa la flecha para abrir **Estado y notificaciones** (*Status and Notifications*):

- **Arriba** se mantienen Notificaciones, Método de entrada, Clima, Discos y dispositivos, Configuración de pantalla y KDE Connect cuando están disponibles.
- **Debajo de la línea**, en **Más controles y aplicaciones** (*More controls and apps*), aparecen Bluetooth, Brillo y color, Portapapeles y los iconos de aplicaciones como ArtCraft Launcher y Cachy-Update. Las aplicaciones nuevas que usen la bandeja aparecen aquí.

Para cerrar el menú, haz clic fuera, pulsa `Esc` o vuelve a pulsar la flecha. Si quieres dejarlo abierto al cambiar de ventana, activa la chincheta **Mantener abierto**. La bandeja compacta empieza sin fijar, también al actualizar desde una versión anterior. Las siguientes actualizaciones respetan tu elección.

Toca un control o haz clic para abrirlo. Mantén pulsado o haz clic derecho para ver sus acciones. También puedes usar las flechas y `Intro`. Las dos secciones se desplazan juntas. La lista se adapta a los componentes que estén habilitados.

En un perfil ya instalado, `./tray.sh --dry-run` simula la actualización y `./tray.sh` la aplica en la sesión abierta. `./tray.sh --stock` recupera la distribución de Plasma, las preferencias de visibilidad y el estado anterior de la chincheta. Al actualizar el perfil se conserva la bandeja elegida. El indicador ampliado de batería se gestiona por separado.

El componente de usuario `org.plasmaw11.tray` organiza las vistas y reutiliza los controles, menús y colores de la bandeja nativa. Depende de la estructura interna de los paneles horizontales de Plasma 6.8. Si cambia esa estructura y el componente no reconoce las vistas, conserva la distribución de KDE. Comprueba el resultado con `./verify.sh` tras actualizar Plasma.

### Desplazamiento natural

En los tres perfiles, al deslizar dos dedos por el panel táctil el contenido sigue el movimiento de los dedos. KDE guarda **NaturalScroll** como valor predeterminado de los paneles táctiles y el instalador corrige los dispositivos compatibles que lo tenían desactivado. Usa el tipo de dispositivo que comunica KWin y la identidad estable de cada panel. La rueda del ratón, la pantalla táctil y la velocidad de desplazamiento conservan sus ajustes.

`./verify.sh` comprueba el valor guardado y el que aplica KWin. Si se invierte el sentido, conecta el panel táctil y repite el comando de instalación con el mismo perfil y opciones. Si solo cambió el desplazamiento, se corrige en la sesión abierta y se mantienen el panel de Plasma y los favoritos. En la Surface, el dispositivo se llama **Microsoft Surface Keyboard Touchpad**.

### Tienda de aplicaciones

Los tres perfiles usan [Shelly](https://www.seafoam-labs.org/shelly-alpm/) como **Tienda** (*Store*) si está instalado o disponible en los repositorios de `pacman`. La bolsa azul de Windows 11 aparece en Inicio y en el tercer anclaje de la barra, después de Nautilus y del navegador. Busca `Shelly`, `Tienda`, `Store` o `Microsoft Store`. El acceso **Centro de software** del menú contextual de Inicio también abre Shelly.

La tienda ofrece software de Linux. Se usa el lanzador `com.shellyorg.shelly.desktop` del paquete con una personalización local para ambas variantes de PlasmaW11. Conserva las acciones y los enlaces del lanzador. Si aún no existe `~/.config/shelly/settings.json`, se propone la página de recomendaciones, la cuadrícula de paquetes y el modo de color del sistema en las versiones compatibles. Se respetan las preferencias existentes, las confirmaciones de seguridad y las fuentes de paquetes. El perfil no habilita AUR ni Flatpak.

Shelly sustituye a Discover en los favoritos del perfil. CachyOS Package Installer y Discover siguen disponibles si estaban instalados. Para exigir Shelly, añade `--shelly` al instalador. Para omitir o quitar la integración, ejecuta el instalador con tu perfil y `--no-shelly`: se recuperan los dos anclajes de la barra y Discover vuelve a Inicio si existe. El paquete Shelly permanece instalado. Al volver a ejecutar el instalador sin estas opciones, se aplica la detección automática.

### ArtCraft y aplicaciones de oficina

Los tres perfiles incluyen **ArtCraft Launcher**, **WordCraft**, **GridCraft** y **DeckCraft**. Solo el gestor se ancla en la primera fila de Inicio. Úsalo para consultar el catálogo y gestionar aplicaciones y actualizaciones. El instalador del perfil comprueba cada aplicación por separado y respeta las instalaciones existentes, incluidos los accesos locales de ArtCraft.

| Opción de `./install.sh` | Resultado |
|---|---|
| Sin opciones de ArtCraft | Instala el gestor y los tres editores que falten. También se aplica al actualizar perfiles anteriores a esta opción. |
| `--no-artcraft-apps` | Instala solo el gestor. Conserva esta elección al repetir la instalación. |
| `--artcraft-apps` | Vuelve a solicitar los tres editores tras una instalación mínima. |
| `--no-artcraft-launcher` | Omite toda la suite y retira las sugerencias y el anclaje creado por el perfil. |

Usa la opción elegida con `--dry-run` y con `--install-deps`. Ninguna de estas opciones desinstala aplicaciones. Si quieres mantener solo algunos editores, usa `--no-artcraft-apps` y elige los que falten en el gestor.

Busca el editor en **Inicio → Todo** (*All*) o en **KRunner** (`Win+S`). Si falta, la búsqueda predictiva ofrece abrir el catálogo:

| Busca | Si falta la aplicación | Icono | Uso |
|---|---|---|---|
| `wor` → Word | Instalar WordCraft | W azul | Documentos |
| `exc` → Excel | Instalar GridCraft | X verde | Hojas de cálculo |
| `powerp` → PowerPoint | Instalar DeckCraft | P naranja | Presentaciones |

Las sugerencias empiezan con tres letras. Con `pow`, `powe` y `power`, los controles de energía conservan la prioridad. Al escribir `powerp` o `power p`, Inicio da prioridad a DeckCraft, incluso si te detienes en `powerpoin`. Los resultados del centro de software, como LibreOffice, siguen disponibles. KRunner conserva el orden de sus complementos favoritos.

Selecciona la sugerencia para abrir **ArtCraft Launcher**. En el catálogo, pulsa `Ctrl+K`, busca el nombre que indica el resultado y pulsa **Install** si quieres instalarla. Buscar o seleccionar un resultado no instala nada. Si la aplicación ya está instalada desaparece su sugerencia y, si la quitas, vuelve a aparecer.

El complemento de KRunner se activa bajo demanda al escribir el comienzo de uno de los tres nombres, también con `Microsoft` delante o `Power Point` separado. Las sugerencias desaparecen si continúas con otra palabra, una frase o un archivo como `excel.xlsx`. Comprueba los accesos de usuario y de sistema en las rutas XDG locales, sin consultar la red. Se cierra tras 20 segundos de inactividad. El filtro **Aplicaciones** de Inicio se reserva para aplicaciones instaladas.

Los iconos aparecen en Inicio y en la barra al abrir o anclar cada aplicación. Se usan los identificadores `ai.storyteller.wordcraft`, `ai.storyteller.gridcraft` y `ai.storyteller.deckcraft`. Plasma reconoce las nuevas instalaciones sin volver a ejecutar el perfil. Los nombres, las asociaciones de archivos, los ejecutables y el catálogo interno de ArtCraft se conservan. No se crean accesos a aplicaciones ausentes. Para ver los iconos originales, cambia **Iconos** a **Breeze** en Preferencias del sistema.

Los paquetes nativos de Arch incluyen `Word`, `Excel` y `PowerPoint` como términos de búsqueda para KDE. Inicio de Windows Modern también reconoce los nombres parciales en los accesos locales de AppImage creados por ArtCraft. Con AppImage en Kickoff o KRunner, usa el nombre de la aplicación si faltan las palabras clave.

**Paquetes y descargas.** Si falta el gestor, se busca primero en los repositorios configurados. Para las aplicaciones que falten y, en su caso, el gestor, `--install-deps` descarga los paquetes oficiales para `x86_64` o `aarch64`: [ArtCraft Launcher 0.21.2](https://github.com/storytold/craft-launcher/releases/tag/v0.21.2), [WordCraft 0.22.0](https://github.com/storytold/wordcraft/releases/tag/v0.22.0), [GridCraft 0.20.0](https://github.com/storytold/gridcraft/releases/tag/v0.20.0) y [DeckCraft 0.20.0](https://github.com/storytold/deckcraft/releases/tag/v0.20.0). Los cuatro juntos suman unos 271 MB en `x86_64` o 263 MB en `aarch64`.

El instalador comprueba el tamaño y el SHA-256 de cada descarga con los valores de `src/artcraft.py`. Solo entonces pide confirmación para el lote mediante `sudo pacman -U --needed`. Se respeta la política de firmas de `pacman`. El perfil no añade repositorios ni fuerza cambios de versión. Si detecta ejecutables sin un acceso válido, se detiene para que puedas revisar la instalación.

### Google Meet en la MateBook

El perfil `huawei-d14` activa `meetWindow`. En Google Chrome, abre la reunión, elige **Compartir → Ventana** y confirma la ventana en los selectores de Chrome y KDE. KWin la trae al frente y mantiene la llamada a la derecha, encima de las demás ventanas. Si Chrome abre su miniatura, KWin la coloca ahí. Si no aparece, KWin reduce la ventana de la reunión. Cuando dejas de compartir o cambias de pestaña, recupera el tamaño anterior y el ajuste «Mantener encima».

La activación del foco requiere el aviso de Chrome para una **ventana** en español o inglés, una única captura activa de KWin y una ventana de destino identificable. Si hay varias candidatas y la selección sigue siendo ambigua, elige la ventana manualmente. Las pestañas y la pantalla completa quedan fuera de esta automatización. Se probó con Chrome 159, Plasma 6.8.4 en Wayland y Gwenview.

`./install.sh --profile huawei-d14 --install-deps` incluye `pipewire` y conserva los accesos de perfiles de Chrome que ya estén anclados. Chrome se instala por separado. El servicio de usuario `org.local.MeetWindow` consulta `pw-dump` bajo demanda y solo devuelve a KWin el identificador de la aplicación. No registra títulos ni contenido de la reunión. `./verify.sh` comprueba los archivos, la activación de `meet-window` y la respuesta de D-Bus sin iniciar una presentación.

Si ya tienes la misma versión instalada manualmente, el instalador la reconoce al coincidir los cuatro archivos y guarda una copia antes de incorporarla al perfil. Una instalación distinta o incompleta requiere revisión manual. Al [restaurar](#volver-atras) una actualización exclusiva de Meet se recuperan los archivos anteriores y la clave `meet-windowEnabled`, conservando los demás ajustes de KWin y los favoritos.

### Energía y batería

Los tres perfiles (`base`, `surface-go3` y `huawei-d14`) incluyen el indicador ampliado. En portátiles con batería interna, PowerDevil 6.8, UPower y el indicador de KDE activo, el instalador lo habilita automáticamente. En equipos sin batería interna se conserva el indicador de KDE.

Pulsa el icono de batería de la bandeja para abrir **Energía y batería** (*Power & Battery*). Se conservan los perfiles de energía, el porcentaje, el tiempo restante o de carga, los avisos y el control de bloqueo y suspensión de KDE. Las etiquetas y sus ayudas siguen el idioma de Plasma. Las cifras respetan el formato regional: por ejemplo, `2,3 W` en España y `2.3 W` en México. Si cambias el idioma en KDE, vuelve a iniciar sesión para aplicarlo. La traducción viene incluida.

| Español | Inglés | Lectura |
|---|---|---|
| **Capacidad** | **Battery Size** | Energía útil al cargar por completo, en Wh. UPower suma las baterías internas. |
| **Estado de salud de la batería** | **Battery Health** | Capacidad actual de cada batería respecto a la de fábrica, en %. |
| **Descargando** / **Cargando** | **Discharging** / **Charging** | Potencia que sale de las baterías o entra en ellas, en W. Si la carga se detiene, KDE indica el estado junto al porcentaje. |
| **En reposo** | **Idle Power** | Potencia media durante el último periodo de inactividad o bloqueo con el equipo despierto y sin cargador. Se calcula al volver o al comenzar una suspensión, con dos lecturas separadas al menos un minuto. |
| **Consumo en suspensión** | **Deep Sleep** | Potencia media en W durante la última suspensión válida, incluida `s2idle`. Al pasar el puntero se muestran los Wh consumidos y la duración. |
| **Autonomía en espera** | **Standby** | Tiempo estimado en suspensión con la carga que queda y el consumo de **Deep Sleep**. |

Para **Deep Sleep** y **Standby** cuenta una suspensión de al menos cinco minutos sin cargador, con lecturas válidas antes y después. Cerrar la tapa cuenta si el equipo entra en suspensión. El nombre «Deep Sleep» sigue la terminología de Omarchy; incluye la suspensión `s2idle` y no certifica un estado concreto del procesador. El widget usa las señales de suspensión y reanudación de logind y las lecturas de UPower, que pueden tener unos segundos de desfase.

La potencia media es la pérdida de energía (Wh) dividida por el intervalo (horas). La autonomía en espera es la energía restante dividida por el consumo medido al dormir. **—** indica que faltan datos. Cada muestra se reemplaza cuando hay otra válida y caduca a los siete días o si cambia la capacidad plena.

El indicador `org.plasmaw11.battery` conserva la visibilidad y la preferencia de porcentaje de la bandeja del usuario. Las lecturas se actualizan con las señales de UPower, logind y el bloqueo de pantalla. El indicador no solicita suspensiones, bloqueos ni alarmas.

Para actualizar **solo la batería** de un perfil que ya incluye los temas globales, ejecuta `./battery.sh --dry-run`, `./battery.sh` y `./verify.sh`. Para volver al indicador de KDE sin cambiar el resto del escritorio, usa `./battery.sh --stock`. Los archivos de la variante quedan instalados e inactivos. Vuelve a activarla con `./battery.sh`. Al desactivar un indicador, Plasma elimina sus muestras; el respaldo conserva la configuración anterior.

## Instalar

Usa la cuenta de la persona que empleará el equipo, en su sesión gráfica desbloqueada. Se necesita un panel de Plasma con Kickoff, tareas de solo iconos, bandeja y reloj digital; rutas XDG estándar; navegador predeterminado y un perfil de KDE ya inicializado. El instalador se detiene ante varios paneles, una versión de Plasma distinta de 6.8, enlaces en las rutas de destino o conflictos de teclado ajenos al perfil.

Requisitos en Arch: `plasma-desktop`, `plasma-workspace`, `kwin`, `aurorae`, `breeze-icons`, `plasma5support`, `kglobalacceld`, `qt6-tools` (`qdbus6`), `kconfig`, `kservice`, `python`, `python-gobject`, `gdk-pixbuf2`, `librsvg`, `glib2`, `xdg-utils`, `xdg-user-dirs`, `spectacle`, `plasma-systemmonitor`, `systemd` de usuario y `procps-ng`. Comprueba antes que el estado de paquetes sea compatible; el script no actualiza el sistema.

```sh
cd ~/Projects/plasma-windows11
./install.sh --profile surface-go3 --dry-run
./install.sh --profile surface-go3 --install-deps
./verify.sh
```

`--dry-run` comprueba la sesión, el panel y los atajos sin escribir el perfil ni descargar archivos. Si faltan paquetes, termina tras indicarlos. `--install-deps` solicita `sudo` para los paquetes pendientes: `nautilus`, `gvfs-smb`, `sushi`, la [suite ArtCraft](#artcraft-y-aplicaciones-de-oficina), `bubblewrap` y `util-linux` para sus vistas previas y, cuando corresponda, `shelly`. Usa `pacman -S --needed` para los repositorios configurados. Las [dependencias del teclado](#copiar-y-pegar-con-xremap) se incluyen por defecto; `--no-xremap` las omite. El instalador no compila paquetes de AUR. Si Shelly no está instalado ni aparece en esos repositorios, en modo automático se conserva Discover en Inicio si está disponible. Ejecuta los scripts sin `sudo`.

**Fondos.** Bloom es el fondo predeterminado de una instalación nueva. El instalador descarga las variantes clara y oscura de Microsoft (3840 × 2400, unos 3 MB en total) desde [esta revisión](https://github.com/YohakuSama/Windows-11-KDE-Theme/tree/7346ccb71523d27f2166623589d8a82e250d5c6b/native-assets/core/wallpapers/Windows-modern) para uso local. Comprueba ambas por SHA-256 antes de modificar el escritorio y reutiliza las copias verificadas en las instalaciones siguientes. Las vistas previas se generan localmente a partir del fondo y los iconos, sin capturar el escritorio.

- `--wallpaper sky` elige los fondos Sky incluidos en el proyecto y evita la descarga de Bloom.
- `--bloom-dir /ruta/a/carpeta` permite usar las imágenes originales como `light.jpg` y `dark.jpg` sin descargarlas.
- Si ya tienes Sky, se conserva al actualizar. Para cambiar a Bloom, añade `--wallpaper bloom` a los dos comandos. Puedes combinarlo con `--bloom-dir`.

| Perfil | Barra | Particularidades |
|---|---:|---|
| `base` | 46 px lógicos | Base común y aplicaciones que encuentre instaladas. |
| `surface-go3` | 48 px | Añade Cámara Surface si existe, comprueba el teclado virtual y conserva la configuración táctil. |
| `huawei-d14` | 44 px | Probado en la MateBook D14 con CachyOS y Plasma 6.8.4. |

Para la MateBook, copia el directorio del proyecto y cambia `surface-go3` por `huawei-d14` en ambos comandos. No copies las configuraciones, las copias de seguridad, los controladores ni los identificadores de pantalla de otro equipo.

### Variantes y mantenimiento

- Repetir el comando con los mismos archivos y perfil comprueba el estado y evita duplicar paneles, widgets y copias. Un cambio en los valores iniciales del instalador conserva el escritorio y su último respaldo si la verificación es correcta. `--reapply` vuelve a configurar las opciones administradas y respeta el modo claro u oscuro seleccionado en KDE. Sin `--wallpaper` se conserva el fondo elegido en la última instalación.
- Los dos paquetes de `~/.local/share/plasma/look-and-feel/` son `org.plasmaw11.light.desktop` y `org.plasmaw11.dark.desktop`. Se pueden activar también con `plasma-apply-lookandfeel -a org.plasmaw11.dark.desktop` o su equivalente claro. Las vistas previas y los fondos se comparten con las preferencias de KDE. Evita eliminar un tema con sus dependencias desde la galería: las dos variantes comparten componentes.
- Plasma 6.8 puede reactivar la bienvenida de Breeze al cambiar un tema global. Si estaba desactivada, el perfil incluye `plasma-w11-ksplash.path` en la sesión gráfica del usuario. Al aplicar cualquiera de estas variantes con `Theme=None`, una tarea puntual conserva `Engine=none`. No requiere un proceso propio permanente. Si después prefieres otra bienvenida, selecciónala en **Splash Screen** y ejecuta de nuevo el instalador para incorporarla a las dos variantes.
- `./install.sh --profile surface-go3 --native` usa Kickoff con el panel y los atajos del perfil. Para volver a Inicio de Windows Modern, ejecuta el instalador sin `--native`.
- La primera carga de las categorías de Inicio puede tardar unos segundos. Las ediciones de QML de un componente que ya estaba cargado se ven al volver a entrar en Plasma. La instalación nunca cierra la sesión, apaga ni reinicia el equipo.
- Las entradas de aplicación locales conservan las acciones del sistema y añaden términos de búsqueda en español e inglés. Solo cambia el nombre de Shelly. Al actualizar esas aplicaciones, ejecuta de nuevo el instalador para incorporar los cambios de sus archivos `.desktop`. Comprueba primero cualquier edición manual.
- Dolphin continúa disponible. `inode/directory`, el servicio D-Bus `org.freedesktop.FileManager1`, las ubicaciones de Inicio y el primer anclaje apuntan a Nautilus. Las aplicaciones con un explorador integrado o llamadas directas a otro programa pueden abrir sus propios diálogos.
- Los controles de ventana de GTK/libadwaita y algunas aplicaciones los dibuja la propia aplicación. Se conservan el idioma, las fuentes instaladas, el teclado, la configuración de pantalla, la red, los controladores, el arranque y el inicio de sesión. En la bandeja siguen disponibles los módulos de Plasma.

## Soporte remoto

El acceso desatendido permite leer y cambiar los archivos del usuario, usar su terminal y controlar su escritorio. Acordad antes el alcance y cómo revocarlo. La pantalla local sigue visible. La computadora debe estar encendida, conectada y despierta. SSH funciona desde el arranque si hay red, y el escritorio necesita una sesión de Plasma iniciada y la cartera de KDE accesible. Se conservan la suspensión y el bloqueo de pantalla.

1. Usa una red personal de Tailscale con verificación en dos pasos. Conecta ambos equipos con la misma cuenta. Limita los permisos de la red al cliente de soporte y al TCP 2222 del destino. Evita compartir equipos y revisa la caducidad de ambos dispositivos en la consola de Tailscale. Mantén desactivado el servidor **Tailscale SSH**: este módulo usa OpenSSH con una llave adicional. No abras puertos en el router.
2. Instala `tailscale openssh freerdp` en el cliente Linux y `tailscale openssh krdp` en el equipo con Plasma 6.8 Wayland. Activa `tailscaled.service` al arrancar. Para una red nueva ejecuta `sudo tailscale up --accept-dns=false --accept-routes=false --shields-up` en ambos equipos. Inicia sesión en tu navegador. Mantén bloqueada la entrada durante el emparejamiento y revisa los demás servicios.
3. En el cliente genera una llave **nueva** con `ssh-keygen -t ed25519 -a 64 -f ~/.ssh/support_ed25519`. Elige una frase de paso. Lleva **solo** el archivo `.pub` al equipo con Plasma por un medio de confianza. Compara allí la huella de `ssh-keygen -lf` con la del cliente. Mantén fuera del repositorio los archivos de emparejamiento, las direcciones y las credenciales.
4. En una sesión local de Plasma, sin otros servidores SSH o KRDP, sustituye `CLIENTE` por el nombre exacto del equipo de soporte en Tailscale. Estos comandos añaden un socket de systemd y una restricción local a KRDP. Requieren `sudo` para la parte de sistema.

```sh
./remote.sh --peer CLIENTE --key /ruta/support_ed25519.pub --dry-run
./remote.sh --peer CLIENTE --key /ruta/support_ed25519.pub
```

5. Solo después del mensaje de KRDP limitado a `127.0.0.1`, abre **Preferencias del sistema → Seguridad y privacidad → Escritorio remoto**. Crea un usuario `soporte` con contraseña independiente, conserva el certificado generado por KDE, desactiva el uso de la contraseña del sistema y el modo exclusivo. Habilita el servidor e inicio automático. Confirma el permiso de compartir cuando KDE lo solicite. Una vez verificada la política de acceso exclusiva del paso 1, ejecuta `sudo tailscale set --shields-up=false` únicamente en el equipo con Plasma y comprueba `./remote.sh --check`.
6. En el cliente configura un alias SSH como el siguiente antes de reglas generales. Sustituye `IP_PRIVADA` y `USUARIO` por la IPv4 de Tailscale del equipo con Plasma y su usuario de Linux. Comprueba su huella de host con `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` en la pantalla local del equipo con Plasma. Usa `ssh -o StrictHostKeyChecking=ask ayuda` una vez y acepta solo si coincide exactamente.

```sshconfig
Host ayuda
    HostName IP_PRIVADA
    User USUARIO
    Port 2222
    IdentityFile ~/.ssh/support_ed25519
    IdentitiesOnly yes
    StrictHostKeyChecking yes
    PasswordAuthentication no
    ForwardAgent no
```

Usa `ssh ayuda`, `sftp ayuda` o, en una copia del proyecto en el cliente, `./remote.sh --desktop ayuda`. El visor pide la contraseña de `soporte` en la terminal. Para otro nombre usa `--rdp-user NOMBRE`. El túnel comprueba el certificado de KDE por SSH y se cierra con el visor. No comparte el portapapeles ni los discos. Prueba también desde otra red y después de volver a iniciar sesión. Si falla, revisa `tailscale status`, `./remote.sh --check` y la cartera de KDE. Si cambia alguna dirección de Tailscale, revisa y repite el emparejamiento.

**Revocar.** Para cortar el acceso desde el equipo con Plasma, ejecuta `sudo tailscale down`. Para revocar un cliente perdido, retíralo de la consola de Tailscale. Cierra las sesiones existentes y ejecuta `./remote.sh --stock --dry-run` y `./remote.sh --stock` desde la sesión local. Se desactiva KRDP y se retiran la configuración dedicada de SSH, la llave pública autorizada y la restricción de KRDP. Elimina el usuario de soporte en KDE si ya no lo necesitas. Si vuelves a habilitar KRDP sin el módulo, KDE puede escuchar en otras interfaces. Se conservan Tailscale, los paquetes y las llaves de host. El módulo se administra por separado de `./uninstall.sh`.

## Iconos de Archivos

Con el tema `PlasmaW11` activo, instala `nautilus-python` y ejecuta `./icons.sh` en tu sesión. Esta opción usa los SVG del tema para los documentos de Word, Excel y PowerPoint. La extensión da color a los marcadores, los directorios personales, la papelera y los discos internos. Conserva las alertas de marcadores inaccesibles, las acciones de expulsión, las asociaciones, las miniaturas y la vista previa con Espacio.

**Importación local opcional.** Si dispones de los permisos necesarios, puedes usar los iconos de tu propia instalación de Windows 11. Para este paso necesitas `python-pefile` y `python-pillow`. Con Windows ya montado en solo lectura, sustituye `/mnt/Windows` por su raíz:

```sh
./icons.sh --windows /mnt/Windows --dry-run
./icons.sh --windows /mnt/Windows
./icons.sh --check
```

El importador lee recursos de `Windows/SystemResources`, Office16 y Google Drive para escritorio, sin ejecutar programas de Windows. Usa los identificadores comprobados en la MateBook; pueden variar en otras versiones. Si falta un editor, usa su icono de ArtCraft. Si encuentra Drive, usa su logotipo para `~/Google Drive`. Funciona con archivos DOC, DOCX, DOCM, XLS, XLSX, XLSM, PPT, PPTX y PPTM. Los documentos con miniatura propia pueden mostrarla en lugar del icono.

Los PNG se guardan en `~/.local/share/plasma-w11-icons/`. La extensión `~/.local/share/nautilus-python/extensions/plasma-w11-icons.py` los habilita solo dentro de Nautilus. No se distribuyen recursos de Windows, Office ni Drive. Puedes desmontar Windows tras la importación. `./icons.sh` actualiza la extensión conservando la importación. `./icons.sh --check` comprueba los archivos instalados; `./icons.sh --stock` retira el módulo y se detiene si detecta ediciones locales.

Termina las transferencias antes de cerrar Archivos con `nautilus -q`. Vuelve a abrirlo con `Win+E`. Comprueba la barra lateral y ambas vistas después de actualizar Nautilus: la barra depende de los controles internos de la versión 51. `python3 -B tests/icons_gtk.py` prueba la búsqueda de iconos y filas simuladas en GTK 4.

## Selector de archivos

Si «Guardar como» queda oculto tras el documento, la aplicación puede parecer bloqueada. Al volver a esa aplicación, este módulo trae al frente el selector pendiente o su confirmación de sobrescritura. Puedes seguir usando otras aplicaciones. Tú decides si guardas, sobrescribes o cancelas.

**MateBook D14.** `./install.sh --profile huawei-d14 --install-deps` activa `fileDialogs` e incluye `xdg-desktop-portal` y `xdg-desktop-portal-kde`. `./verify.sh` comprueba los archivos, el servicio de usuario, el inicio automático y el script de KWin sin abrir documentos.

Si los cuatro archivos de una instalación manual coinciden, el perfil guarda una copia y conserva el servicio activo. Una instalación parcial o modificada requiere revisión. Cambiar de perfil retira la integración gestionada. [Restaurar](#volver-atras) una actualización exclusiva del selector recupera el estado anterior de los archivos y conserva los favoritos. Si ya existía una instalación manual, volverá a estar disponible al iniciar sesión.

**Otros perfiles.** Para instalarlo por separado, ejecuta `./dialogs.sh` en Plasma Wayland sin sudo. Requiere ambos paquetes del portal, `python-gobject`, `qdbus6` y systemd de usuario. `./dialogs.sh --dry-run` muestra la operación, `./dialogs.sh --check` comprueba el módulo y `./dialogs.sh --stock` retira una instalación independiente.

El servicio de usuario `plasma-w11-file-dialogs.service` carga un script en KWin. D-Bus filtra las llamadas del portal a `OpenFile`, `SaveFile` y `SaveFiles`. El servicio consulta el identificador de la solicitud y los procesos implicados. Descarta el identificador en cinco segundos como máximo y no registra nombres de archivos, títulos ni selecciones.

La regla funciona por solicitud, sin una lista de aplicaciones. Solo actúa si el selector de KDE carece de ventana principal y se puede identificar una única aplicación y ventana solicitante. Los selectores propios de las aplicaciones y los casos ambiguos conservan su comportamiento habitual. En esos casos, `Alt+Tab` permite buscar la ventana pendiente.

## Micrófono para videollamadas

En la MateBook D14 con CachyOS, abre Konsole en la cuenta que usará las llamadas. Este módulo es independiente de los tres perfiles. Requiere Python, systemd de usuario, las rutas XDG habituales y una sesión con `pipewire`, `pipewire-audio` y `wireplumber` funcionando. Mantén `pipewire-pulse` si ya lo usan tus aplicaciones. Con los repositorios de Arch al día, instala solo los dos complementos LADSPA:

```sh
cd ~/Projects/plasma-windows11
sudo pacman -S --needed noise-suppression-for-voice swh-plugins
./audio.sh --list
./audio.sh --dry-run --lang es
./audio.sh --lang es
./audio.sh --check
```

`*` señala la entrada predeterminada si es física. En la primera instalación se usa esa entrada. Si no hay asterisco o quieres el micrófono integrado en lugar de unos auriculares, añade `--source NOMBRE` a la simulación y a la instalación. Copia el nombre exacto de `--list`, por ejemplo `alsa_input.…`. El filtro espera a ese dispositivo si se desconecta. Para cambiarlo, repite `./audio.sh --source NOMBRE`. También puedes elegir el micrófono original de los auriculares directamente en la app. Se conservan los ajustes anteriores al omitir opciones.

En la aplicación de videollamadas selecciona **Voz clara (RNNoise)** como entrada. `--lang en` lo llama **Clear Voice (RNNoise)**. El idioma inicial sigue la sesión. Conserva la salida habitual. Desactiva la supresión de ruido y la ganancia automática de la app si es posible. Con altavoces, conserva la cancelación de eco de la app: este filtro solo procesa el micrófono. Si la app obliga a aplicar otro filtro, compara también con la entrada física.

**Prueba en la Huawei.** Con permiso de la persona que habla, usa el medidor de la aplicación o una llamada de prueba. A la misma distancia y sin cambiar los volúmenes, compara unos segundos de silencio con ventilador, una frase en voz baja y otra fuerte con ambas entradas. Comprueba que bajen los ruidos en las pausas, se entiendan los inicios de palabra y la voz fuerte no distorsione. Si queda baja, prueba `./audio.sh --gain-db 9`; si queda alta, `./audio.sh --gain-db 3` (opciones: 0, 3, 6, 9 y 12). Cambia los ajustes fuera de una llamada. El limitador no repara la distorsión del propio micrófono. Evita amplificar por encima del 100 % después del filtro.

`./audio.sh --check` comprueba los archivos, el inicio automático, el proceso y la conexión a la entrada elegida. Durante la prueba debe indicar `running`; al cerrar todos los consumidores, incluidos los medidores, `idle` o `suspended`. Comprueba los auriculares y repite la verificación tras cerrar y abrir sesión. Si falla, revisa `./audio.sh --list` y `journalctl --user -u plasma-w11-voice.service -n 20`. Para recuperar la conexión tras un fallo del servidor, repite `./audio.sh`.

**Funcionamiento y retirada.** `plasma-w11-voice.service` ejecuta un cliente de PipeWire al iniciar la sesión gráfica. Un enlace pasivo alimenta RNNoise en mono a 48 kHz, sin puerta de voz, seguido del limitador con anticipación de SWH (+6 dB iniciales, techo de −2 dBFS). El script no cambia el dispositivo predeterminado, los volúmenes ni el servidor. La voz se procesa localmente. Vuelve a elegir el micrófono físico en la app y ejecuta `./audio.sh --stock` para detener el servicio y quitar sus tres archivos en `~/.local/share/`: `plasma-windows11/voice.conf`, `systemd/user/plasma-w11-voice.service` y `systemd/user/graphical-session.target.d/plasma-w11-voice.conf`. Se conservan los paquetes. El script se detiene si detecta ediciones locales. `./uninstall.sh` y `./restore.sh` gestionan el escritorio por separado.

**Prueba aislada opcional.** Con `espeak-ng` y los dos complementos, ejecuta `python3 -B tests/audio_pipewire.py`. Usa un servidor temporal, WirePlumber solo con políticas y voz sintética en español. Mide RMS en ruido solo (ruido uniforme y zumbido a 120 Hz), frase con ruido y frase limpia, además del pico con voz fuerte y la CPU del proceso del filtro. Comprueba el reposo y la reconexión sin dispositivos físicos. Los resultados con ruido estacionario en las pausas no miden el ruido residual durante el habla. La acústica, el consumo en la D14 y la calidad de las llamadas requieren una prueba en el equipo.

## Volver atrás

Cada aplicación del instalador guarda los archivos de usuario afectados, su estado de existencia, sumas SHA-256, favoritos globales de aplicaciones, la distribución de Plasma y el inventario de paquetes. Se guardan en `~/.local/state/plasma-windows11/snapshots/`; `active.json` identifica la copia inicial y la última. **Conserva esa carpeta**. El perfil puede tocar archivos compartidos con otras preferencias, como `kwinrc`, `kdeglobals`, `ksplashrc`, los valores de `kdedefaults/`, los marcadores de GTK y `mimeapps.list`. Restaurar recupera la versión completa de esos archivos y de los favoritos globales; primero se conserva otra copia del estado que se va a sustituir.

1. Comprueba la copia desde la sesión abierta: `./uninstall.sh --dry-run`.
2. Guarda el trabajo y cierra la sesión gráfica. Desde la pantalla de acceso, cambia a una consola de texto, por ejemplo con `Ctrl+Alt+F3`, y entra con el mismo usuario.
3. Para volver al estado anterior a toda la instalación:

   ```sh
   cd ~/Projects/plasma-windows11
   ./uninstall.sh
   ```

   `./restore.sh` revierte únicamente la última aplicación del perfil. `./restore.sh --snapshot ID` vuelve a una copia concreta de la cadena activa; usa el nombre de su carpeta como ID y añade `--dry-run` para comprobarla antes. `./restore.sh --original` equivale a `./uninstall.sh`. Si Plasma, KWin, KActivities o KGlobalAccel siguen activos, el script se detiene para evitar que sobrescriban los cambios. Las actualizaciones exclusivas de bandeja, batería, desplazamiento, vista previa de oficina o búsqueda de ArtCraft conservan los favoritos globales. La restauración de la bandeja recupera el archivo completo de distribución de Plasma; para cambiar solo la vista en la sesión abierta, usa `./tray.sh --stock`. En `~/.config/kcminputrc` se restauran solo las claves `NaturalScroll` de los grupos modificados, de modo que se mantienen las demás preferencias de entrada.
4. Sal de la consola y vuelve a la pantalla de acceso. Comprueba el panel, los favoritos y los atajos al entrar.

Si cambia la elección de xremap, la restauración solicita `sudo` para retirar o reactivar el servicio de teclado. Una actualización exclusiva de xremap conserva los favoritos. Al desactivar la función o desinstalar el perfil, se retiran las unidades y las reglas del perfil. El ejecutable queda disponible para restaurar una copia sin descargarlo otra vez.

La restauración conserva el proyecto, las copias y los paquetes instalados, entre ellos Nautilus, GVfs, Sushi, Shelly, ArtCraft Launcher y las aplicaciones elegidas en ArtCraft. Las preferencias de Shelly se conservan si el usuario o la aplicación han modificado el archivo inicial. Se recuperan solo las filas globales de favoritos de aplicaciones de KActivities. El resto de las actividades y el historial permanecen en su base de datos. Si la aplicación del perfil se interrumpe, corrige el problema y repite el comando o utiliza la copia inicial.

## Pruebas y procedencia

```sh
python3 -B -m unittest discover -s tests
node tests/menu.js
node tests/energy.js
node tests/meet.js
```

Las pruebas de Python usan archivos y una base de datos temporales. Incluyen clasificación clara/oscura, contraste de selección, integridad de Bloom, vistas previas, cambio de indicador y restauración de versiones anteriores. Las pruebas de Node evalúan el tamaño y el centrado de Inicio y los cálculos de energía con datos simulados. `./verify.sh` comprueba los dos temas, la variante activa, el fondo adaptable, la sesión, el panel, la batería cuando corresponda, Nautilus, los archivos instalados, KWin y los atajos. Funciona sin descargar archivos. La prueba física con teclado, dedos y rotación se realiza aparte.

Las pruebas de xremap cubren las reglas por aplicación, Klipper, los archivos temporales, el pegado según el programa, la descarga, la actualización y la restauración con servicios simulados. `./verify.sh` comprueba también el ejecutable, las reglas, las unidades, el socket, los scripts de KWin y que KDE haya liberado `Win+V`. En Plasma 6.8.4 Wayland virtual con Konsole se pegó la ruta de una captura de Spectacle en Bash y se adjuntó la imagen en OpenCode 2.6.7 sin enviarla. Para Codex y Claude Code se usaron clientes simulados. Falta la prueba con teclado físico.

Con Sushi 51 en la sesión gráfica, `gjs -m tests/office.js` prueba el complemento sin abrir ventanas. Genera un DOCX, un XLSX y un PPTX según los conversores disponibles, comprueba las páginas y la integridad de los originales, y elimina las muestras. También admite rutas a documentos de prueba como argumentos. Comprueba el rechazo de ubicaciones remotas y que los formatos sin conversor queden libres. El complemento usa la API de extensiones 1 y el módulo PDF interno de Sushi 51: repite la prueba al actualizar Sushi.

En la Surface Go 3 se comprobó el desplazamiento natural del Type Cover antes y después de recargar la configuración de KWin y libinput. Las pruebas con KConfig aislado cubren la reconexión, la distinción entre ratón y panel táctil y la restauración de ajustes por dispositivo.

Las pruebas de la Tienda cubren la detección de Shelly, las búsquedas, el icono, los anclajes, las acciones del lanzador y la reversión con preferencias modificadas. En la Surface se abrió `shelly 3.4.3-1` con `Win+3` y se comprobó la búsqueda «tienda» en inglés.

Las pruebas de ArtCraft cubren las instalaciones completa y mínima, la integridad del lote, el anclaje del gestor y la restauración del visor anterior. Incluyen las ocho combinaciones de editores instalados para ambas arquitecturas, la activación por D-Bus con un gestor simulado y los títulos de categorías al cambiar de búsqueda. En sesiones aisladas se comprobaron los resultados de Milou en inglés y español, las ventanas Wayland de las cuatro aplicaciones y la resolución de iconos con el gestor de tareas de Plasma 6.8.4. En la Surface se probó la actualización con el gestor y WordCraft ya instalados.

La prueba de traducciones comprueba las etiquetas y las ayudas de la batería para `es_ES`, `es_MX`, `es_CO`, `es_PE` y `es_AR`. Cuando están disponibles Qt Quick Test y los módulos de Plasma 6.8, Python también abre el componente QML fuera de pantalla con formatos de España y México. Usa `localedef` en una carpeta temporal y datos simulados, sin conectarse a la sesión ni a la batería real.

Las pruebas de la bandeja comprueban el orden, los cambios de estado, el acceso con teclado, el desplazamiento con muchas aplicaciones, los indicadores de privacidad simulados y la recuperación de las vistas de KDE. Qt Quick Test ejecuta la vista aislada en inglés y español y comprueba el cierre con un clic fuera, la flecha y `Esc`. Para regenerar la traducción: `msgfmt --check-format -o desktop/tray-es.mo desktop/tray-es.po`.

### Componentes

- Los tres SVG `assets/icons/PlasmaW11/apps/ai.storyteller.*.svg` adaptan `ms-word.svg`, `ms-excel.svg` y `ms-powerpoint.svg` de [Win11-icon-theme, yeyushengfan258](https://github.com/yeyushengfan258/Win11-icon-theme/tree/a5b460a407da143b32f19a503d7fcebb3edf2371/src/apps/scalable) ([GPL-3.0](../LICENSE)). Se simplificaron los trazados y degradados y se sustituyeron las sombras rasterizadas por vectores. Las marcas pertenecen a sus titulares. Las aplicaciones son de [ArtCraft](https://getartcraft.com/apps); el proyecto no distribuye Microsoft Office ni los binarios de ArtCraft.
- [Microsoft Store logo dark.svg](https://commons.wikimedia.org/wiki/File:Microsoft_Store_logo_dark.svg) de Microsoft, identificado como `PD-textlogo` en Wikimedia Commons. `assets/store.svg` adapta el dibujo vectorial y sus márgenes a Plasma. Las marcas pertenecen a Microsoft. El acceso abre [Shelly](https://github.com/Seafoam-Labs/Shelly-ALPM), sin afiliación a Microsoft ni acceso a su catálogo comercial.
- [KDE PowerDevil 6.8.4](https://github.com/KDE/powerdevil/tree/v6.8.4/applets/batterymonitor): variante local del indicador de energía con lecturas adicionales. [Cambios, créditos y licencia LGPL-2.0-or-later](../vendor/licenses/powerdevil/README.md). Usa módulos QML privados de Plasma 6.8; verificar la compatibilidad al cambiar de serie.
- [Jeysef / KDE-Windows-Modern 1.3.0](https://github.com/Jeysef/KDE-Windows-Modern/tree/e211171add1422fee8b7c160a74742cad5197c93): esquemas de color, dos fondos, selección de iconos, Aurorae y referencia para el panel. Se ajustaron los colores complementarios para el diálogo de sesión. Véanse [créditos, licencias de iconos y fotografías](../assets/Jeysef.md).
- [YohakuSama / Windows-11-KDE-Theme 2.0.0](https://github.com/YohakuSama/Windows-11-KDE-Theme/tree/7346ccb71523d27f2166623589d8a82e250d5c6b): Inicio, Vista de tareas, traducciones españolas, Snap Keys y Snap Layouts. Paquete Arch de referencia SHA-256: `551c56dd9605cbf179eca1c4f4351c9927a99b847e9ab6d861b1f91d0abb57ee`. Se adaptaron las ubicaciones y el menú contextual a Nautilus y los símbolos a Breeze. [Atribuciones](../vendor/licenses/windows-11-kde-theme/ATTRIBUTION.md) y [licencia](../vendor/licenses/windows-11-kde-theme/LICENSE).
- El [vídeo de la Surface Go 3](media/Surface-Go-3-Plasma-15s.mp4) recrea la interfaz de la primera versión del perfil (`58ad985`). La animación y la música son originales. Se usaron iconos de KDE Breeze y Firefox, las tipografías Manrope y Noto Sans y fotografías de Ace Visuals Co y Mahmoud Ramadan. La vista previa de la portada procede del mismo vídeo.
- Código propio bajo GPL-3.0; se respetan las licencias específicas de los componentes y materiales incluidos. Las imágenes Bloom son de Microsoft y tienen sus propios términos; el repositorio excluye tanto los originales de Bloom como sus vistas previas. Se omiten los instaladores globales, los complementos nativos de terceros y las fuentes. No mezclar esta instalación con otros temas que utilicen los mismos identificadores de widgets o scripts.

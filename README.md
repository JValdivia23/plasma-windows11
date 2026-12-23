# Plasma Windows 11

Perfil de escritorio para **CachyOS / Arch, KDE Plasma 6.8 y Wayland**. Se probó con Plasma 6.8.4, Qt 6.12.1 y Nautilus 51.2 en una Surface Go 3 LTE. Usa el panel, las tareas, la bandeja, el reloj y el diálogo de sesión de KDE. Inicio y Vista de tareas se instalan como componentes del usuario.

## Cambiar entre claro y oscuro

1. Pulsa **Win+I** y abre **Ajustes rápidos** (*Quick Settings*).
2. Elige **Windows 11 Light** o **Windows 11 Dark** y pulsa **Apply**. KDE también ofrece **Automatic** para cambiar según su ciclo de día y noche. La instalación conserva la preferencia automática anterior.
3. También puedes entrar en **Global Theme** desde esa página. Selecciona una de las dos vistas previas y aplica **Appearance settings**. Deja **Desktop and window layout** desmarcado: Plasma ofrece la distribución de Breeze como alternativa y puede sustituir la barra personalizada.

El tema global coordina colores, iconos, decoración Aurorae, panel, Inicio y aplicaciones compatibles con la preferencia de color del escritorio. Cambiar solo **Colors** puede dejar los marcos de las ventanas en el otro modo. En **Wallpaper**, selecciona **Windows 11 Bloom** o **Windows Modern Sky** y deja **Switch dynamic wallpapers** en **Based on whether the Plasma style is light or dark**.

## Uso

| Teclas | Acción |
|---|---|
| `Win` y escribir | Inicio. Busca «explorador», «configuracion», «recortes», «bloc de notas» o «administrador de tareas». |
| `Win+E` · `Win+1` · `Win+2` | Abrir Nautilus · activar Archivos · activar el navegador predeterminado. |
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

`Win` es `Meta` en KDE. Para fijar o quitar aplicaciones, usa el menú contextual de Inicio o de la barra. El extremo derecho de la barra muestra el escritorio. Los atajos nativos de bloqueo, portapapeles, cambio de salida de vídeo y escritorios se conservan.

## Instalar

Usa la cuenta de la persona que empleará el equipo, en su sesión gráfica desbloqueada. Se necesita un panel de Plasma con Kickoff, tareas de solo iconos, bandeja y reloj digital; rutas XDG estándar; navegador predeterminado y un perfil de KDE ya inicializado. El instalador se detiene ante varios paneles, una versión de Plasma distinta de 6.8, enlaces en las rutas de destino o conflictos de teclado ajenos al perfil.

Requisitos en Arch: `plasma-desktop`, `plasma-workspace`, `kwin`, `aurorae`, `breeze-icons`, `plasma5support`, `kglobalacceld`, `qt6-tools` (`qdbus6`), `kconfig`, `kservice`, `python`, `python-gobject`, `gdk-pixbuf2`, `librsvg`, `glib2`, `xdg-utils`, `xdg-user-dirs`, `spectacle`, `plasma-systemmonitor`, `systemd` de usuario y `procps-ng`. Nautilus y `gvfs-smb` se pueden instalar mediante la opción indicada abajo. Comprueba antes que el estado de paquetes sea compatible; el script no actualiza el sistema.

```sh
cd ~/Projects/plasma-windows11
./install.sh --profile surface-go3 --wallpaper bloom --dry-run
./install.sh --profile surface-go3 --wallpaper bloom --install-deps
./verify.sh
```

`--dry-run` comprueba la sesión, el panel y los atajos sin escribir el perfil ni descargar imágenes. Si faltan paquetes, termina tras indicarlos. `--install-deps` solicita `sudo` para `pacman -S --needed` solo si faltan Nautilus o el soporte SMB. Ejecuta los scripts sin `sudo`.

**Fondos.** En una instalación nueva sin `--wallpaper`, se usa `sky`, incluido en el proyecto. `--wallpaper bloom` añade el par original de 3840 × 2400 de Microsoft para uso local. La primera vez descarga unos 3 MB de la revisión indicada en [la referencia](https://github.com/YohakuSama/Windows-11-KDE-Theme/tree/7346ccb71523d27f2166623589d8a82e250d5c6b/native-assets/core/wallpapers/Windows-modern). Para instalar sin conexión, añade `--bloom-dir /ruta/a/carpeta` con esas mismas imágenes como `light.jpg` y `dark.jpg`. Se validan por SHA-256 antes de modificar el escritorio. Si ya están instaladas se reutilizan. Las vistas previas se generan localmente a partir del fondo y los iconos, sin capturar el escritorio.

| Perfil | Barra | Particularidades |
|---|---:|---|
| `base` | 46 px lógicos | Base común y aplicaciones que encuentre instaladas. |
| `surface-go3` | 48 px | Añade Cámara Surface si existe, comprueba el teclado virtual y conserva la configuración táctil. |
| `huawei-d14` | 44 px | Portátil sin ajustes específicos de la Surface. Pendiente de prueba en el equipo físico. |

Para la MateBook, copia el directorio del proyecto y cambia `surface-go3` por `huawei-d14` en ambos comandos. No copies las configuraciones, las copias de seguridad, los controladores ni los identificadores de pantalla de otro equipo.

### Variantes y mantenimiento

- Repetir el comando con los mismos archivos y perfil comprueba el estado y evita duplicar paneles, widgets y copias. `--reapply` vuelve a configurar las opciones administradas y respeta el modo claro u oscuro que esté seleccionado en KDE. Sin `--wallpaper` se conserva el fondo elegido en la última instalación.
- Los dos paquetes de `~/.local/share/plasma/look-and-feel/` son `org.plasmaw11.light.desktop` y `org.plasmaw11.dark.desktop`. Se pueden activar también con `plasma-apply-lookandfeel -a org.plasmaw11.dark.desktop` o su equivalente claro. Las vistas previas y los fondos se comparten con las preferencias de KDE. Evita eliminar un tema con sus dependencias desde la galería: las dos variantes comparten componentes.
- Plasma 6.8 puede reactivar la bienvenida de Breeze al cambiar un tema global. Si estaba desactivada, el perfil incluye `plasma-w11-ksplash.path` en la sesión gráfica del usuario. Al aplicar cualquiera de estas variantes con `Theme=None`, una tarea puntual conserva `Engine=none`. No requiere un proceso propio permanente. Si después prefieres otra bienvenida, selecciónala en **Splash Screen** y ejecuta de nuevo el instalador para incorporarla a las dos variantes.
- `./install.sh --profile surface-go3 --native` usa Kickoff con el panel y los atajos del perfil. Para volver a Inicio de Windows Modern, ejecuta el instalador sin `--native`.
- La primera carga de las categorías de Inicio puede tardar unos segundos. Las ediciones de QML de un componente que ya estaba cargado se ven al volver a entrar en Plasma. La instalación nunca cierra la sesión, apaga ni reinicia el equipo.
- Las entradas de aplicación locales conservan el nombre y las acciones del sistema, y añaden términos de búsqueda en español e inglés. Al actualizar esas aplicaciones, ejecuta de nuevo el instalador para incorporar los cambios de sus archivos `.desktop`. Comprueba primero cualquier edición manual.
- Dolphin continúa disponible. `inode/directory`, el servicio D-Bus `org.freedesktop.FileManager1`, las ubicaciones de Inicio y el primer anclaje apuntan a Nautilus. Las aplicaciones con un explorador integrado o llamadas directas a otro programa pueden abrir sus propios diálogos.
- Los controles de ventana de GTK/libadwaita y algunas aplicaciones los dibuja la propia aplicación. Se conservan el idioma, las fuentes instaladas, los ajustes de entrada y pantalla, la red, los controladores, el arranque y el inicio de sesión. En la bandeja siguen disponibles los módulos de Plasma.

## Volver atrás

Cada aplicación del instalador guarda los archivos de usuario afectados, su estado de existencia, sumas SHA-256, favoritos globales de aplicaciones, la distribución de Plasma y el inventario de paquetes. Se guardan en `~/.local/state/plasma-windows11/snapshots/`; `active.json` identifica la copia inicial y la última. **Conserva esa carpeta**. El perfil puede tocar archivos compartidos con otras preferencias, como `kwinrc`, `kdeglobals`, `ksplashrc`, los valores de `kdedefaults/`, los marcadores de GTK y `mimeapps.list`. Restaurar recupera la versión completa de esos archivos y de los favoritos globales; primero se conserva otra copia del estado que se va a sustituir.

1. Comprueba la copia desde la sesión abierta: `./uninstall.sh --dry-run`.
2. Guarda el trabajo y cierra la sesión gráfica. Desde la pantalla de acceso, cambia a una consola de texto, por ejemplo con `Ctrl+Alt+F3`, y entra con el mismo usuario.
3. Para volver al estado anterior a toda la instalación:

   ```sh
   cd ~/Projects/plasma-windows11
   ./uninstall.sh
   ```

   `./restore.sh` revierte únicamente la última aplicación del perfil. `./restore.sh --snapshot ID` vuelve a una copia concreta de la cadena activa; usa el nombre de su carpeta como ID y añade `--dry-run` para comprobarla antes. `./restore.sh --original` equivale a `./uninstall.sh`. Si Plasma, KWin, KActivities o KGlobalAccel siguen activos, el script se detiene para evitar que sobrescriban los cambios.
4. Sal de la consola y vuelve a la pantalla de acceso. Comprueba el panel, los favoritos y los atajos al entrar.

La restauración conserva el proyecto, las copias y los paquetes instalados, entre ellos Nautilus y GVfs. Recupera solo las filas globales de favoritos de aplicaciones de KActivities. El resto de las actividades y el historial permanecen en su base de datos. Si la aplicación del perfil se interrumpe, corrige el problema y repite el comando o utiliza la copia inicial.

## Pruebas y procedencia

```sh
python3 -B -m unittest discover -s tests
node tests/menu.js
```

Las pruebas de Python usan archivos y una base de datos temporales. Incluyen clasificación clara/oscura, contraste de selección, integridad de Bloom, vistas previas y restauración de versiones anteriores. La prueba opcional con Node evalúa las funciones de tamaño y centrado de Inicio en horizontal, vertical y portátil. `./verify.sh` comprueba los dos temas, la variante activa, el fondo adaptable, la sesión, el panel, Nautilus, los archivos instalados, KWin y los atajos. Funciona sin descargar archivos. La prueba física con teclado, dedos y rotación se realiza aparte.

### Componentes

- [Jeysef / KDE-Windows-Modern 1.3.0](https://github.com/Jeysef/KDE-Windows-Modern/tree/e211171add1422fee8b7c160a74742cad5197c93): esquemas de color, dos fondos, selección de iconos, Aurorae y referencia para el panel. Se ajustaron los colores complementarios para el diálogo de sesión. Véanse [créditos, licencias de iconos y fotografías](assets/Jeysef.md).
- [YohakuSama / Windows-11-KDE-Theme 2.0.0](https://github.com/YohakuSama/Windows-11-KDE-Theme/tree/7346ccb71523d27f2166623589d8a82e250d5c6b): Inicio, Vista de tareas, traducciones españolas, Snap Keys y Snap Layouts. Paquete Arch de referencia SHA-256: `551c56dd9605cbf179eca1c4f4351c9927a99b847e9ab6d861b1f91d0abb57ee`. Se adaptaron las ubicaciones y el menú contextual a Nautilus y los símbolos a Breeze. [Atribuciones](vendor/licenses/windows-11-kde-theme/ATTRIBUTION.md) y [licencia](vendor/licenses/windows-11-kde-theme/LICENSE).
- Código propio bajo GPL-3.0; se respetan las licencias específicas de los componentes y materiales incluidos. Las imágenes Bloom son de Microsoft y tienen sus propios términos; el repositorio excluye tanto los originales como las vistas previas generadas. Se omiten los instaladores globales, los complementos nativos de terceros y las fuentes. No mezclar esta instalación con otros temas que utilicen los mismos identificadores de widgets o scripts.

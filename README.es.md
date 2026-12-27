# Plasma Windows 11

🌐 [English](README.md) · **Español**

Un escritorio inspirado en Windows 11 para **KDE Plasma 6.8 en Wayland**, con perfiles para CachyOS y Arch Linux. Pulsa `Win` para buscar una aplicación, `Win+E` para abrir Nautilus y `Win+Z` para colocar dos ventanas en paralelo.

<p align="center">
  <a href="https://github.com/JValdivia23/plasma-windows11/raw/refs/heads/main/docs/media/Surface-Go-3-Plasma-15s.mp4">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="docs/media/portada.webp">
      <img src="docs/media/demo.webp" width="896" alt="Demostración en una Surface Go 3: Inicio centrado, búsqueda con el teclado táctil, Nautilus, ventanas en paralelo y menú de energía.">
    </picture>
  </a>
  <br>
  <strong><a href="https://github.com/JValdivia23/plasma-windows11/raw/refs/heads/main/docs/media/Surface-Go-3-Plasma-15s.mp4">Descargar el vídeo con sonido</a></strong> · 15 s · 1080p · 60 fps · MP4
</p>

La animación recrea la primera versión para Surface Go 3. La versión actual también incluye la bandeja compacta, los detalles de batería y la búsqueda predictiva de ArtCraft.

[Instalación](#instalación) · [Atajos](#atajos) · [Volver atrás](#volver-atrás) · [Guía completa](docs/guia.md)

## Qué cambia

- **Inicio y barra centrados.** Busca en español o inglés, fija tus aplicaciones y cambia de ventana con la Vista de tareas.
- **Archivos con vista previa.** Selecciona un archivo y pulsa `Espacio` para verlo con Sushi. Puedes leer documentos de Word, hojas de Excel y presentaciones de PowerPoint locales sin conexión. Usa las flechas para recorrer la carpeta y `Esc` para volver. [Formatos y selección con el ratón y el teclado](docs/guia.md#vista-previa-y-selección-en-archivos).
- **Bandeja compacta.** Red, volumen y batería quedan junto al reloj. La flecha abre dos secciones: los controles habituales de KDE arriba y Bluetooth, brillo, portapapeles y aplicaciones en segundo plano debajo.
- **Windows 11 Dark con Bloom.** Los tres perfiles empiezan en modo oscuro. Al pasar a Windows 11 Light, el panel, las ventanas y el fondo Bloom cambian a su variante clara. Las actualizaciones conservan tu elección.
- **Energía y batería.** En portátiles compatibles, consulta capacidad, salud, consumo en vatios y autonomía estimada en espera. [Cómo se calculan las lecturas](docs/guia.md#energía-y-batería).
- **Tienda y ofimática.** Shelly se integra como Tienda cuando está disponible. Los tres perfiles incluyen ArtCraft Launcher, WordCraft, GridCraft y DeckCraft. Escribe `wor`, `exc` o `powerp` en Inicio para abrir cada editor. El gestor queda anclado en la primera fila.

## Instalación

Usa tu sesión gráfica de **Plasma 6.8.x en Wayland**. Necesitas un único panel con Kickoff, tareas de solo iconos, bandeja y reloj digital. Consulta los [paquetes necesarios](docs/guia.md#instalar) antes de empezar.

> [!IMPORTANT]
> El instalador modifica el panel, los favoritos, los atajos y el explorador de archivos predeterminado de tu cuenta. Guarda una copia en `~/.local/state/plasma-windows11/`. Conserva esa carpeta para poder volver atrás.

| Perfil | Equipo | Panel | Validación |
|---|---|---:|---|
| `base` | PC o portátil | 46 px | Simulación |
| `surface-go3` | Microsoft Surface Go 3 con teclado virtual | 48 px | Probado en CachyOS con Plasma 6.8.4 |
| `huawei-d14` | Huawei MateBook D14 con [ventana flotante de Meet](docs/guia.md#google-meet-en-la-matebook) y [recuperación del selector de archivos](docs/guia.md#selector-de-archivos) | 44 px | Probado en CachyOS con Plasma 6.8.4 |

**1. Clona el proyecto y simula la instalación.** Sustituye `base` por tu perfil en ambos pasos. Ejecuta los scripts como usuario, sin `sudo`.

```sh
git clone https://github.com/JValdivia23/plasma-windows11.git ~/Projects/plasma-windows11
cd ~/Projects/plasma-windows11
./install.sh --profile base --dry-run
```

**2. Revisa el resultado, aplica el perfil y compruébalo.** `--install-deps` solicita permiso para instalar los paquetes que falten. Se conservan las aplicaciones de ArtCraft que ya tengas.

```sh
./install.sh --profile base --install-deps
./verify.sh
```

La primera instalación descarga y verifica los dos fondos Bloom (unos 3 MB). Para usar los fondos incluidos sin esa descarga, añade `--wallpaper sky` a los dos comandos. También puedes [usar una copia local de Bloom](docs/guia.md#instalar).

Para instalar solo el gestor de ArtCraft, añade `--no-artcraft-apps` a los dos comandos de instalación. Para omitir toda la suite, usa `--no-artcraft-launcher`. Puedes omitir Shelly con `--no-shelly`. [Descargas, actualizaciones y opciones de ArtCraft](docs/guia.md#artcraft-y-aplicaciones-de-oficina).

El perfil conserva el idioma, el teclado y la escala de pantalla. Activa el desplazamiento natural del panel táctil. Los controladores y el kernel se gestionan por separado.

**Copiar y pegar con `Super` viene activado por defecto.** Haz un recorte con `Win+Mayús+S` y pulsa `Win+V` en Konsole. En el shell se pega una ruta temporal privada. En chats compatibles se solicita adjuntar la imagen. El perfil libera `Win+V` de Klipper y pide `sudo` para el servicio de teclado. Para conservar los atajos de KDE, añade `--no-xremap` a ambos comandos. [Terminales, permisos y restauración](docs/guia.md#copiar-y-pegar-con-xremap).

### Soporte remoto opcional

`./remote.sh` permite ayudar a otra persona, con su permiso, desde un equipo de confianza por Tailscale. Incluye SSH, SFTP y escritorio compartido de KDE mediante un túnel SSH. La instalación habitual del perfil deja todo esto desactivado. [Emparejar equipos, comprobar el acceso y retirarlo](docs/guia.md#soporte-remoto).

### Iconos opcionales para Archivos

`./icons.sh` añade iconos de Word, Excel y PowerPoint y da color a los lugares de la barra lateral de Nautilus. Si tienes Windows 11, puedes importar los iconos de tu instalación para usarlos en ese equipo. [Requisitos, importación y retirada](docs/guia.md#iconos-de-archivos).

### Recuperar ventanas de Abrir y Guardar

El perfil `huawei-d14` vuelve a mostrar el selector de archivos de KDE o la confirmación de sobrescritura pendiente al regresar a la aplicación. En otros equipos puedes activar esta función con `./dialogs.sh`. [Alcance, privacidad y retirada](docs/guia.md#selector-de-archivos).

### Micrófono opcional para videollamadas

En la MateBook D14 con PipeWire y WirePlumber, `./audio.sh` añade **Voz clara (RNNoise)** con reducción de ruido, ganancia y limitador de picos. Se activa al elegirlo en la aplicación de llamadas. El micrófono original y la salida siguen disponibles. Se instala por separado, sin reaplicar el perfil. [Paquetes, prueba y retirada](docs/guia.md#micrófono-para-videollamadas).

## Atajos

| Teclas | Acción |
|---|---|
| `Win` y escribir | Buscar en Inicio |
| `Win+C` · `Win+V` | Copiar · pegar. `Ctrl+C` sigue interrumpiendo procesos en la terminal. |
| `Win+E` | Abrir Archivos con Nautilus |
| `Espacio` en Archivos | Abrir o cerrar la vista previa del archivo seleccionado |
| `Ctrl+clic` · `Mayús+clic` | Alternar archivos sueltos · seleccionar un intervalo |
| `Ctrl+A` · `Mayús+flecha` | Seleccionar todo · ampliar o reducir el intervalo |
| `Ctrl+flecha` y después `Ctrl+Espacio` | Mover el foco sin perder la selección y marcar o desmarcar ese archivo |
| `Win+I` | Abrir Preferencias del sistema |
| `Win+Tab` | Ver las ventanas y los escritorios |
| `Win+Z` | Elegir cómo distribuir las ventanas |
| `Win+Mayús+S` | Capturar una región con Spectacle |
| `Win+D` y después `Alt+F4` | Abrir el menú de energía desde el escritorio. `Esc` lo cierra. |

Con una aplicación activa, `Alt+F4` cierra su ventana. [Ver todos los atajos](docs/guia.md#uso).

## Volver atrás

Los módulos opcionales se retiran por separado: `./icons.sh --stock` para los iconos de Archivos y `./audio.sh --stock` para el micrófono. Usa `./dialogs.sh --stock` solo si instalaste el selector de archivos por separado y el perfil no lo gestiona.

Para recuperar solo la bandeja o el indicador de batería de KDE, usa `./tray.sh --stock` o `./battery.sh --stock` en la sesión abierta. Ejecuta el mismo comando sin `--stock` para volver a activar la variante del perfil.

Para recuperar **todo el escritorio anterior**, comprueba primero la copia con `./uninstall.sh --dry-run`. Guarda tu trabajo, cierra la sesión gráfica y ejecuta `~/Projects/plasma-windows11/uninstall.sh` desde una consola de texto con la misma cuenta. Los paquetes instalados se conservan. [Restaurar una versión concreta](docs/guia.md#volver-atrás).

## Créditos y licencia

El proyecto adapta componentes de [KDE](https://kde.org/), [KDE-Windows-Modern](https://github.com/Jeysef/KDE-Windows-Modern) y [Windows-11-KDE-Theme](https://github.com/YohakuSama/Windows-11-KDE-Theme). El código propio se distribuye bajo [GPL-3.0](LICENSE). Consulta las [pruebas](docs/guia.md#pruebas-y-procedencia) y los [créditos y licencias de cada componente](docs/guia.md#componentes).

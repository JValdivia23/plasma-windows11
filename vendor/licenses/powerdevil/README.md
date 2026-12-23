# Power & Battery

La variante `org.plasmaw11.battery` parte de los siete archivos QML y de `main.xml` del [widget de PowerDevil 6.8.4](https://github.com/KDE/powerdevil/tree/v6.8.4/applets/batterymonitor). Se conservan los créditos de KDE en cada archivo y la [licencia LGPL-2.0-or-later](LGPL-2.0-or-later.txt).

Se modificaron el identificador, los metadatos y el dominio explícito de las traducciones de KDE. Se añadieron las filas de detalle, dos muestras de consumo, un indicador de inicialización y las lecturas de UPower, logind y el bloqueo de pantalla. Los controles de perfiles, avisos, umbrales e inhibiciones siguen usando los componentes de KDE.

Para regenerar la traducción de las filas nuevas desde la raíz del proyecto:

```sh
msgfmt --check -o vendor/locale/es/LC_MESSAGES/plasma_applet_org.plasmaw11.battery.mo vendor/licenses/powerdevil/es.po
```

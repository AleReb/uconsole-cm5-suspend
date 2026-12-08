# Suspensión a RAM para uConsole CM5

Paquete experimental para el **ClockworkPi uConsole con Raspberry Pi Compute Module 5** y las imágenes ARM64 de Rex que usan APT y systemd. Combina Linux **7.3.7 de 4 KiB**, el parche 0021 para los avisos de IRQ al reanudar y TF‑A `bl31-cm5.bin` con la corrección de PSCI para los núcleos secundarios. El paquete prepara un arranque de prueba por `tryboot` y permite seleccionar el kernel más adelante. [Imágenes de Rex](https://images.ak-rex.com/) · [Versión base del kernel](https://github.com/noktoborus/uconsole-gentoo/releases/tag/uconsole-pi-kernel-7.3.7_p20261202-r2) · [Corrección de TF‑A](https://github.com/raspberrypi/arm-trusted-firmware/pull/2)

## Estado

Verificado en un uConsole con **CM5 Rev 1.0**, arranque desde NVMe, EEPROM del 2 de diciembre de 2026 e imagen Debian 13 de Rex. La versión `7.3.7+20261202-6+source` quedó como kernel principal con `--finalize` el 8 de diciembre de 2026. Las 20 comprobaciones pasaron:

- Suspensión `deep` de 20 s con la alarma del RTC, entrada y salida registradas.
- Al reanudar: teclado, Wi-Fi MediaTek, NVMe en lectura y escritura, pantalla, batería y tarjeta de sonido `uConsole`.
- Ningún error nuevo del kernel ni aviso `Unbalanced IRQ`.
- Servicio del botón activo, `clockworkpi-audio-patch.service` omitido y amplificador apagado en silencio.

El despertar por botón tarda hasta 5 s, por el sondeo del RTC. Todavía no se midió el consumo en suspensión de este paquete; el autor de los parches midió cerca de 1 W.

## Botón de encendido

| Pulsación | Acción en las imágenes compatibles |
|---|---|
| Corta, con el equipo encendido | Suspende a RAM en modo `deep`. |
| Corta, con el equipo suspendido | Despierta en el siguiente sondeo del RTC, normalmente en hasta cinco segundos. |
| Larga, a partir de 2,5 segundos | Solicita un apagado ordenado mediante `systemctl poweroff`. Si la pulsación despierta el equipo, espera a que systemd complete su transición de reanudación. |
| Mantenida durante 10 segundos | Corte de energía por hardware. Resérvalo para recuperar un sistema bloqueado. |

**La prueba del foro se hizo en Gentoo.** El autor verificó el kernel de 4 KiB, el despertar del AXP228 mediante sondeos del RTC y la suspensión del NVMe entre sondeos. Su overlay asigna la pulsación corta a la pantalla y la larga a suspender. Este repositorio conserva los parches del kernel y adapta las dos pulsaciones a las imágenes con systemd. El arranque selecciona `deep` en el kernel y el servicio configura `mem` en systemd. El servicio también ignora la pulsación corta que se entrega durante o inmediatamente después de despertar. [Prueba original en Gentoo](https://forum.clockworkpi.com/t/suspend-to-memory-on-cm5/24114) · [Asignación original](https://github.com/noktoborus/uconsole-gentoo/releases/tag/uconsole-pi-kernel-7.3.7_p20261202-r2) · [Configuración de suspensión de systemd](https://manpages.debian.org/trixie/systemd/systemd-sleep.conf.5.en.html)

## Menú de apagado y suspensión por inactividad

Añade una opción **Suspender** al menú de apagado de tu escritorio con el comando `systemctl --check-inhibitors=yes suspend`. La sesión puede comprobar su permiso con `busctl call org.freedesktop.login1 /org/freedesktop/login1 org.freedesktop.login1.Manager CanSuspend`.

En Hyprland, este bloque en `~/.config/hypr/hypridle.conf` suspende la sesión tras 20 minutos sin actividad. `hypridle` respeta los bloqueos de inactividad de las aplicaciones y el comando respeta los bloqueos de suspensión de systemd. [Configuración de hypridle](https://wiki.hypr.land/hypr-ecosystem/user/hypridle/)

```ini
listener {
    timeout = 1200
    on-timeout = systemctl --check-inhibitors=yes suspend
}
```

## Requisitos para probar

- El uConsole ya arranca con el overlay `clockworkpi-uconsole-cm5`. La partición de firmware está montada en `/boot/firmware` o `/boot`. El instalador sigue los archivos `include` y conserva el archivo de parámetros del CM5.
- El sistema usa APT ARM64, Python 3.9 o posterior, `initramfs-tools` y systemd 244 o posterior. El mismo instalador cubre las imágenes de Rex que reúnen estos requisitos, incluidas sus bases Debian 12/13, Ubuntu 24.04 y otras variantes APT como Kali y Parrot. Se probó físicamente el kernel base en Debian 13. Las demás imágenes requieren su propio ensayo de `tryboot`. [Imágenes de uConsole de Rex](https://forum.clockworkpi.com/t/updated-images-for-new-uconsole-screens/21666)
- El bootloader activo anuncia `suspend-to-ram=1`. Puedes comprobarlo con el comando de abajo. Raspberry Pi documenta una reescritura completa para su versión preliminar. Consulta el procedimiento específico de CM5 si tu EEPROM carece del soporte. [Anuncio de Raspberry Pi](https://www.raspberrypi.com/news/suspend-to-ram-comes-to-raspberry-pi-5/)
- SD, eMMC o NVMe con arranque directo del firmware de Raspberry Pi. El instalador admite el modo `tryboot.txt` en la misma partición y detecta configuraciones conocidas con `autoboot.txt`, imágenes de arranque y otros archivos `tryboot.txt` ya en uso. [Arranque de prueba de Raspberry Pi](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#tryboot)
- Para la primera prueba usa una instalación de repuesto y guarda el trabajo. Los controladores DKMS se deben compilar para la nueva versión si tu instalación depende de ellos. El paquete trae los módulos de Linux, incluido `mt7921u` para el Wi‑Fi del MediaTek. Conserva la regla udev que tengas configurada para ese adaptador.

```sh
od -An -tx1 /proc/device-tree/chosen/bootloader/suspend-to-ram
```

El valor esperado es `00 00 00 01`.

## Crear el paquete

En un sistema APT ARM64, instala las herramientas de compilación si te faltan y ejecuta lo siguiente desde el repositorio. La compilación predeterminada verifica las fuentes, aplica los 18 parches de uConsole y el parche 0021, y construye Linux y TF‑A. El `.deb` y su suma quedan en `dist/`.

```sh
sudo apt install build-essential curl patch xz-utils dpkg-dev device-tree-compiler
sudo apt install bc bison flex cpio dwarves kmod libelf-dev libssl-dev lz4 pkg-config rsync zstd
./build.sh
```

`./build.sh --prepare` verifica y aplica la serie sin compilar. `--published` genera una variante de comparación con el binario anterior al parche 0021. `JOBS=2` limita el trabajo simultáneo cuando otras aplicaciones necesitan memoria.

`python3 -m unittest discover -s tests` comprueba el botón, la detección del firmware y el RTC, y las verificaciones del instalador.

### Compilación `7.3.7+20261202-6+source`

Desde las fuentes, con el parche `0021`. Cambios respecto de `-5+source`:

- **Sonido.** `-5+source` añadió `overlay_map.dtb`, y el firmware convirtió el `dtoverlay=audremap,pins_12_13` de la imagen de Rex en `audremap-pi5`. Su tarjeta `RP1-Audio-Out` ocupaba la salida de audio del RP1 y la tarjeta `uConsole` fallaba con `-ENODEV`. El mapa del paquete ahora asigna `audremap` a `none` en el CM5, porque el overlay del uConsole ya enruta el audio.
- **Comprobación previa.** Ignora el `tryboot.txt` y el bloque de `config.txt` que el paquete escribe y que su actualización retira.

En el arranque de prueba de `-5+source` hubo un ciclo `deep` sin el aviso `Unbalanced IRQ`, lo que confirma el parche `0021`. El dispositivo de la GPU se llama `1002000000.gpu` en este kernel y `1002000000.v3d` en el de Rex. Los scripts que lean `gpu_stats` deben buscarlo en `/sys/bus/platform/drivers/v3d/*/gpu_stats`.

```sh
(cd dist && sha256sum -c uconsole-cm5-suspend_7.3.7+20261202-6+source_arm64.deb.sha256)
```

## Comprobación y respaldo previos

Desde el repositorio, ejecuta `./install.sh` para revisar el equipo, el `.deb`, el RTC y la capacidad `suspend-to-ram=1` del EEPROM. El respaldo incluye la partición de firmware, los módulos activos, la configuración de arranque, energía y udev, y los datos del EEPROM. El script compara las copias con el origen y genera `SHA256SUMS`. Usa `--backup-dir /ruta/al/disco-externo` para conservar la copia fuera del disco de arranque. Con privilegios, intenta leer el EEPROM completo. Si el volcado falla y la configuración está disponible, busca la imagen oficial de la misma revisión y la combina con la configuración activa para recuperación manual. [Herramienta de lectura del EEPROM](https://github.com/raspberrypi/utils/tree/master/rpieepromab) · [Recuperación de un Compute Module](https://www.raspberrypi.com/documentation/computers/compute-module.html#flash-compute-module-bootloader-eeprom)

## Instalar y probar

El primer ensayo usa **suspensión manual** y deja desactivado el servicio del botón. `--apply` vuelve a comprobar el equipo, crea el respaldo, instala el paquete y prepara `tryboot`. `--tryboot` es opcional y reinicia una sola vez con el kernel de prueba al terminar; sin esa opción, reinicia tú con `sudo reboot '0 tryboot'`.

La comprobación previa también revisa el audio. En la imagen de Rex, `clockworkpi-audio-patch.service` fuerza el amplificador (GPIO11) con `pinctrl`, mientras que el kernel de prueba lo controla con su driver de audio. El paquete omite ese servicio solo con el kernel de prueba. Si el servicio existe y el paquete no trae esa exclusión, la comprobación se detiene. También avisa si la configuración del firmware fija GPIO11 en una sección que aplica al CM5 y muestra el estado actual del pin. El instalador elige la versión más reciente en `dist/`. `--package RUTA.deb` permite seleccionar otra.

```sh
./install.sh
sudo ./install.sh --apply --tryboot
```

Si solo tienes el `.deb`, instálalo con `sudo apt install ./uconsole-cm5-suspend_7.3.7+20261202-6+source_arm64.deb` y ejecuta `sudo uconsole-suspend-boot stage`. `stage` exige un respaldo válido antes de escribir en la partición de firmware. Genera el initramfs para la máquina y deja el kernel, los DTB, los overlays y TF‑A en el directorio `uconsole-suspend/` de esa partición. El siguiente reinicio normal vuelve a la configuración habitual. Si la prueba se queda bloqueada, reinicia o apaga y vuelve a encender el equipo para recuperar el arranque normal. [Documentación de `tryboot`](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#tryboot)

Después del arranque comprueba `uname -r`, `/sys/power/state` y `/sys/power/mem_sleep`. La compilación con el parche 0021 debe indicar `7.3.7-uconsole-cm5-suspend`, `mem` debe aparecer entre los estados y `[deep]` debe ser el modo seleccionado. Si hay un RTC externo, `grep -H '^rpi-rtc' /sys/class/rtc/rtc*/name` identifica el dispositivo integrado del CM5. El verificador lo selecciona automáticamente. Para la prueba manual, guarda el trabajo y programa un despertar usando su número:

```sh
sudo rtcwake -d /dev/rtc0 -m no -s 45
sudo systemctl suspend
sudo journalctl -k -b --grep='PM: suspend (entry|exit)'
```

Comprueba pantalla, teclado, NVMe, Wi-Fi y audio al volver. Después de validar la suspensión manual, puedes volver al kernel habitual, retirar la preparación con `sudo uconsole-suspend-boot remove` y volver a ejecutar `sudo ./install.sh --apply --buttons` para ensayar la asignación del botón. En ese modo, `systemctl status 'uconsole-suspend-button@*.service'` muestra si el servicio detectó el botón. La suspensión automática por inactividad se puede configurar después de verificar ambos ciclos.

### Dejar el kernel como principal

La instalación termina en el kernel de prueba, después de verificar el equipo. El cierre solo se permite desde un arranque en **modo botón**: el modo manual lleva `uconsole_suspend.manual=1` en su línea de comandos y, fijado como principal, dejaría el botón desactivado.

```sh
sudo uconsole-suspend-boot remove   # si hay preparado un arranque en modo manual
sudo ./install.sh --apply --buttons --tryboot
# Ya en el kernel de prueba:
sudo ./install.sh --finalize
```

`--finalize` revisa la suspensión `deep`, el servicio del botón, que el servicio de audio de Rex esté omitido, el amplificador en reposo, el teclado, el Wi-Fi, el sistema raíz, la pantalla, la batería y la tarjeta de sonido. Después suspende el equipo 20 segundos con una alarma del RTC y repite las comprobaciones al despertar, incluidos los errores nuevos del kernel. Ignora los errores conocidos que aparecen en cada arranque: el Bluetooth MediaTek bloqueado por udev y el reintento de enumeración del UB500. Si todo pasa, añade el bloque de arranque a `config.txt`. El informe queda en `/var/log/uconsole-cm5-suspend/`. `sudo uconsole-suspend-boot verify --no-suspend` revisa lo mismo sin suspender.

El kernel principal usa la copia del archivo de parámetros hecha al preparar la prueba. Si cambias ese archivo después, vuelve a preparar y a verificar.

### Ensayos en Debian 13

En el CM5 Rev 1.0 con arranque NVMe y EEPROM del 2 de diciembre de 2026, el registro confirmó dos ciclos `deep` con alarma RTC de 45 y 15 segundos. Entre la entrada y la salida registradas pasaron 49 y 20 segundos. Se oyó un chasquido en los parlantes durante los sondeos del RTC en ambos ensayos, incluido el segundo con `Speaker Switch` de ALSA apagado. Ambos ciclos registraron `Unbalanced IRQ 172 wake disable` en la reanudación del AXP228. Estos ensayos usaron el kernel publicado, sin el parche `0021` ni las correcciones de audio.

En un tercer ensayo se habilitó temporalmente el servicio del botón durante el mismo arranque de prueba. Una pulsación corta inició `deep` a las 00:32:44 y el registro identificó el AXP228 como causa del despertar antes del vencimiento de la alarma de respaldo. La salida se registró a las 00:32:59. Se repitieron el aviso de IRQ y el chasquido.

El overlay original controla el amplificador de parlantes por GPIO11 del RP1. El sondeo del botón despierta brevemente el RP1 para leer el AXP228. El repositorio original no documenta el chasquido ni cambia el GPIO del amplificador al detectar el botón. [Parche de audio original](https://github.com/noktoborus/uconsole-gentoo/tree/7cb2c5d3fe4c0ea9c1570d5183fbee29bb0751b3/sys-kernel/uconsole-pi-kernel/files/7.3.7/patches) · [Sondeo en Gentoo](https://forum.clockworkpi.com/t/suspend-to-memory-on-cm5/24114)

En Debian seguía activo `clockworkpi-audio-patch.service`, que fuerza GPIO11 a alto con `pinctrl` si no hay audífonos. El pin estaba alto con el PCM cerrado. Detener solo ese servicio bajó GPIO11, eliminó el chasquido en el siguiente ciclo `deep` y mantuvo el audio funcional. Una reproducción por ALSA elevó el pin durante el tono y el kernel volvió a bajarlo al terminar.

### Corrección y comprobaciones

- El `.deb` incluye una condición de systemd que omite `clockworkpi-audio-patch.service` cuando se ejecuta `7.3.7-uconsole-cm5` o `7.3.7-uconsole-cm5-suspend`. En un arranque con el kernel de Rex se aplica la política normal de ese servicio. [Condiciones de unidades systemd](https://manpages.debian.org/trixie/systemd/systemd.unit.5.en.html#ConditionKernelVersion=)
- Si el kernel experimental está en uso, vuelve al arranque normal antes de instalar la actualización. Con varias versiones en `dist/`, selecciona el paquete compilado con `sudo ./install.sh --apply --buttons --tryboot --package dist/uconsole-cm5-suspend_7.3.7+20261202-6+source_arm64.deb`.
- En el siguiente `tryboot`, comprueba que `systemctl is-active clockworkpi-audio-patch.service` devuelva `inactive`. Usa `sudo pinctrl get 11` para comprobar el pin en reposo y durante una reproducción controlada. Repite un ciclo con RTC y uno con el botón antes de configurar la suspensión por inactividad.
- El parche `0021` aborda el aviso `Unbalanced IRQ 172 wake disable`. La IRQ 172 es la línea del AXP228 en GPIO2 del RP1, cuyo controlador no admite interrupciones de despertar. `regmap-irq` ignoraba el error al activar el despertar en esa línea y luego lo desactivaba al reanudar. El parche contabiliza las activaciones que acepta el controlador. El despertar sigue dependiendo del sondeo del RTC. La reaparición del aviso en una compilación con 0021 impide que `--finalize` la deje como principal.
- Antes del parche `0021`, el aviso persistió con el audio corregido. La traza pasa por `axp20x_pek_resume` y `axp20x_ac_power_resume` y apunta a la IRQ del AXP228. Al reportarlo al autor, adjunta la traza de `journalctl -k -b`, identifica la versión del kernel y del EEPROM, y menciona que el equipo reanudó en ambos casos. [Hilo original](https://forum.clockworkpi.com/t/suspend-to-memory-on-cm5/24114)

Para dejar el kernel como principal usa `sudo ./install.sh --finalize` desde el arranque de prueba en modo botón (ver [Dejar el kernel como principal](#dejar-el-kernel-como-principal)). `enable` exige esa verificación. Para volver al kernel habitual y retirar el paquete, ejecuta:

```sh
sudo uconsole-suspend-boot disable
sudo reboot
# Después de arrancar con el kernel habitual:
sudo apt remove uconsole-cm5-suspend
```

Si habilitaste el arranque persistente y necesitas recuperarlo desde otra máquina, monta la partición de firmware y quita el bloque delimitado por `# BEGIN uconsole-cm5-suspend` y `# END uconsole-cm5-suspend` de `config.txt`.

Para actualizar el paquete, vuelve primero al kernel habitual con `sudo uconsole-suspend-boot disable` y un reinicio. Después repite la instalación con `--apply --buttons --tryboot` y cierra con `--finalize`.

## Actualizaciones del sistema

`sudo apt full-upgrade` funciona como siempre:

- `akrex-kernel` actualiza el kernel de Rex en `/boot/firmware`. No toca `/boot/firmware/uconsole-suspend/`, desde donde arranca este kernel. El de Rex queda como respaldo.
- `uconsole-cm5-suspend` es un paquete local: APT no lo actualiza ni lo retira. Las mejoras del kernel de Rex no llegan a este kernel; requiere una compilación nueva.
- El initramfs de este kernel se genera al preparar la prueba y no se regenera con las actualizaciones. Repite la preparación si cambias la configuración de `initramfs-tools` o el cifrado del disco.
- Una actualización pendiente del EEPROM bloquea la suspensión hasta reiniciar.
- Si algo retira el bloque `uconsole-cm5-suspend` de `config.txt`, el equipo arranca con el kernel de Rex.

Los scripts propios que lean rutas fijas de `/sys` pueden necesitar ajustes. La GPU se llama `1002000000.gpu` en este kernel y `1002000000.v3d` en el de Rex; busca `gpu_stats` en `/sys/bus/platform/drivers/v3d/*/gpu_stats`.

## Procedencia de las fuentes

- Linux `rpi-7.3.y` se fija en `ca2a655ab584baa5b7b284ed3b1e0db0a56dc37a`. Los 18 parches y fragmentos vienen de la etiqueta `uconsole-pi-kernel-7.3.7_p20261202-r2`, commit `7cb2c5d3fe4c0ea9c1570d5183fbee29bb0751b3` del repositorio de noktoborus. Los saltos de numeración de los parches están en la publicación original. [Linux fijado](https://github.com/raspberrypi/linux/commit/ca2a655ab584baa5b7b284ed3b1e0db0a56dc37a) · [Serie de parches del kernel](https://github.com/noktoborus/uconsole-gentoo/tree/7cb2c5d3fe4c0ea9c1570d5183fbee29bb0751b3/sys-kernel/uconsole-pi-kernel/files/7.3.7)
- TF‑A se fija en `96922f8b04da6d00f84cc6e92cab1aecdfa5d781` y usa el parche `0002` de la misma etiqueta. Raspberry Pi integró la corrección en su rama `bcm2712`. [Revisión base de TF‑A](https://github.com/raspberrypi/arm-trusted-firmware/commit/96922f8b04da6d00f84cc6e92cab1aecdfa5d781) · [Cambio de PSCI](https://github.com/raspberrypi/arm-trusted-firmware/pull/2)
- Linux, sus parches y los scripts de este repositorio se distribuyen bajo GPL-2.0. TF‑A se distribuye bajo BSD-3-Clause, con las excepciones que especifica su árbol fuente. [Licencia de TF‑A](https://github.com/raspberrypi/arm-trusted-firmware/blob/96922f8b04da6d00f84cc6e92cab1aecdfa5d781/docs/license.rst)

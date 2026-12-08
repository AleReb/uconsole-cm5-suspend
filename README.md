# Suspensión a RAM para uConsole CM5

Paquete experimental para el ClockworkPi uConsole con Raspberry Pi Compute Module 5 y **Debian 13 ARM64**. Combina Linux **7.3.7 de 4 KiB** y TF‑A `bl31-cm5.bin` con la corrección de PSCI para los núcleos secundarios. El paquete prepara un arranque de prueba por `tryboot` y permite seleccionar el kernel más adelante. [Versión del kernel](https://github.com/noktoborus/uconsole-gentoo/releases/tag/uconsole-pi-kernel-7.3.7_p20261202-r2) · [Corrección de TF‑A](https://github.com/raspberrypi/arm-trusted-firmware/pull/2)

## Botón de encendido

| Pulsación | Acción en Debian |
|---|---|
| Corta, con el equipo encendido | Suspende a RAM en modo `deep`. |
| Corta, con el equipo suspendido | Despierta en el siguiente sondeo del RTC, normalmente en hasta cinco segundos. |
| Larga, a partir de 2,5 segundos | Solicita un apagado ordenado mediante `systemctl poweroff`. Si la pulsación despierta el equipo, espera a que systemd complete su transición de reanudación. |
| Mantenida durante 10 segundos | Corte de energía por hardware. Resérvalo para recuperar un sistema bloqueado. |

**La prueba del foro se hizo en Gentoo.** El autor verificó el kernel de 4 KiB, el despertar del AXP228 mediante sondeos del RTC y la suspensión del NVMe entre sondeos. Su overlay asigna la pulsación corta a la pantalla y la larga a suspender. Este repositorio conserva los parches del kernel y adapta las dos pulsaciones para Debian con un overlay y un servicio de systemd. El servicio selecciona `mem` y `deep` en la configuración temporal de systemd e ignora la pulsación corta que se entrega durante o inmediatamente después de despertar. La suspensión y el botón con este paquete todavía requieren una prueba física en Debian. [Prueba original en Gentoo](https://forum.clockworkpi.com/t/suspend-to-memory-on-cm5/24114) · [Asignación original](https://github.com/noktoborus/uconsole-gentoo/releases/tag/uconsole-pi-kernel-7.3.7_p20261202-r2) · [Configuración de suspensión de Debian 13](https://manpages.debian.org/trixie/systemd/systemd-sleep.conf.5.en.html)

## Requisitos para probar

- El uConsole ya arranca con el overlay `clockworkpi-uconsole-cm5`. La partición de firmware está montada en `/boot/firmware` y usa el `cmdline.txt` habitual.
- El bootloader activo anuncia `suspend-to-ram=1`. Puedes comprobarlo con el comando de abajo. Raspberry Pi documenta una reescritura completa para su versión preliminar. Consulta el procedimiento específico de CM5 si tu EEPROM carece del soporte. [Anuncio de Raspberry Pi](https://www.raspberrypi.com/news/suspend-to-ram-comes-to-raspberry-pi-5/)
- SD, eMMC o NVMe con arranque directo del firmware de Raspberry Pi. El instalador admite el modo `tryboot.txt` en la misma partición y detecta configuraciones conocidas con `autoboot.txt`, imágenes de arranque y otros archivos `tryboot.txt` ya en uso. [Arranque de prueba de Raspberry Pi](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#tryboot)
- Para la primera prueba usa una instalación de repuesto y guarda el trabajo. Los controladores DKMS se deben compilar para la nueva versión si tu instalación depende de ellos. El paquete trae los módulos de Linux, incluido `mt7921u` para el Wi‑Fi del MediaTek. Conserva la regla udev que tengas configurada para ese adaptador.

```sh
od -An -tx1 /proc/device-tree/chosen/bootloader/suspend-to-ram
```

El valor esperado es `00 00 00 01`.

## Crear el paquete

En un sistema Debian ARM64, instala las herramientas de compilación si te faltan y ejecuta lo siguiente desde el repositorio. La compilación rápida reutiliza el kernel publicado de 4 KiB, verifica el SHA-256 y compila TF‑A localmente. El `.deb` y su suma quedan en `dist/`.

```sh
sudo apt install build-essential curl patch xz-utils dpkg-dev device-tree-compiler
./build.sh
```

Para descargar y verificar las fuentes y comprobar que aplican los **18 parches de Linux** y el parche de TF‑A, usa `./build.sh --prepare`. Para compilar también Linux desde la revisión fijada, instala las dependencias siguientes y ejecuta `./build.sh --from-source`. `JOBS=2` limita el número de trabajos simultáneos si la compilación compite por memoria con otras aplicaciones.

```sh
sudo apt install bc bison flex cpio dwarves kmod libelf-dev libssl-dev lz4 pkg-config rsync zstd
./build.sh --from-source
```

`python3 -m unittest discover -s tests` comprueba la lógica del botón con eventos simulados.

## Instalar y probar

Desde el repositorio o con una copia del `.deb` en el uConsole de pruebas:

```sh
sudo apt install ./dist/uconsole-cm5-suspend_7.3.7+20261202-2_arm64.deb
sudo uconsole-suspend-boot stage
sudo reboot '0 tryboot'
```

`stage` genera el initramfs para la máquina y deja el kernel, los DTB, los overlays y TF‑A en `/boot/firmware/uconsole-suspend/`. El siguiente reinicio normal vuelve a la configuración habitual. Si la prueba se queda bloqueada, reinicia o apaga y vuelve a encender el equipo para recuperar el arranque normal. [Documentación de `tryboot`](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#tryboot)

Después del arranque comprueba `uname -r`, `/sys/power/state` y `/sys/power/mem_sleep`. El binario publicado debe indicar `7.3.7-uconsole-cm5`, `mem` debe aparecer entre los estados y `deep` entre los modos. Ejecuta `systemctl status 'uconsole-suspend-button@*.service'` para comprobar que el servicio detectó el botón. Prueba primero una pulsación corta para suspender, otra para despertar y verifica que el equipo siga despierto. Comprueba pantalla, teclado, NVMe, Wi‑Fi y audio antes de probar la pulsación larga. Guarda el trabajo antes de comprobar el apagado.

Cuando la prueba resulte satisfactoria, puedes seleccionar el kernel de forma persistente con `sudo uconsole-suspend-boot enable`. Para volver al kernel habitual y retirar el paquete, ejecuta:

```sh
sudo uconsole-suspend-boot disable
sudo reboot
# Después de arrancar con el kernel habitual:
sudo apt remove uconsole-cm5-suspend
```

Si habilitaste el arranque persistente y necesitas recuperarlo desde otra máquina, monta la partición de firmware y quita el bloque delimitado por `# BEGIN uconsole-cm5-suspend` y `# END uconsole-cm5-suspend` de `config.txt`.

Para actualizar el paquete, vuelve primero al kernel habitual. Tras la actualización, vuelve a ejecutar `stage` y prueba el arranque.

## Procedencia de las fuentes

- Linux `rpi-7.3.y` se fija en `ca2a655ab584baa5b7b284ed3b1e0db0a56dc37a`. Los 18 parches y fragmentos vienen de la etiqueta `uconsole-pi-kernel-7.3.7_p20261202-r2`, commit `7cb2c5d3fe4c0ea9c1570d5183fbee29bb0751b3` del repositorio de noktoborus. Los saltos de numeración de los parches están en la publicación original. [Linux fijado](https://github.com/raspberrypi/linux/commit/ca2a655ab584baa5b7b284ed3b1e0db0a56dc37a) · [Serie de parches del kernel](https://github.com/noktoborus/uconsole-gentoo/tree/7cb2c5d3fe4c0ea9c1570d5183fbee29bb0751b3/sys-kernel/uconsole-pi-kernel/files/7.3.7)
- TF‑A se fija en `96922f8b04da6d00f84cc6e92cab1aecdfa5d781` y usa el parche `0002` de la misma etiqueta. Raspberry Pi integró la corrección en su rama `bcm2712`. [Revisión base de TF‑A](https://github.com/raspberrypi/arm-trusted-firmware/commit/96922f8b04da6d00f84cc6e92cab1aecdfa5d781) · [Cambio de PSCI](https://github.com/raspberrypi/arm-trusted-firmware/pull/2)
- Linux, sus parches y los scripts de este repositorio se distribuyen bajo GPL-2.0. TF‑A se distribuye bajo BSD-3-Clause, con las excepciones que especifica su árbol fuente. [Licencia de TF‑A](https://github.com/raspberrypi/arm-trusted-firmware/blob/96922f8b04da6d00f84cc6e92cab1aecdfa5d781/docs/license.rst)

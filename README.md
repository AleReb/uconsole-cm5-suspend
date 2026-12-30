# Suspend to RAM on the uConsole CM5

Experimental package for the **ClockworkPi uConsole with Raspberry Pi Compute Module 5** and Rex's ARM64 images that use APT and systemd. It combines Linux **7.3.7 with 4 KiB pages**, patches 0021, 0022 and 0024 for interrupt handling on resume, patch 0023 for RP1 audio, and TF-A `bl31-cm5.bin` with the PSCI fix for secondary CPU cores. The package stages a one-time test boot with `tryboot` and lets you make the kernel the default after verification. [Rex's images](https://images.ak-rex.com/) · [Base kernel release](https://github.com/noktoborus/uconsole-gentoo/releases/tag/uconsole-pi-kernel-7.3.7_p20261202-r2) · [TF-A fix](https://github.com/raspberrypi/arm-trusted-firmware/pull/2)

| Goal | Where to start | When the change takes effect |
|---|---|---|
| Install the published ARM64 package | [Download revision 11](#download-the-package) | At the next test boot |
| Upgrade a running suspend kernel to revision 11 | [Download the package](#download-the-package), then use [online staging](#online-staging) | One test reboot, followed by verification |
| Apply a compatible function fix to a running revision 10 kernel | [Linux livepatch](#linux-livepatch) | After the patch transition completes, without rebooting |

## Credits

- **qkdxorjs1002** developed the original uConsole sleep service, which served as a reference for power button handling and desktop power management. [uConsole-sleep repository](https://github.com/qkdxorjs1002/uConsole-sleep) · [ClockworkPi forum discussion](https://forum.clockworkpi.com/t/uconsole-sleep-v1-2/15612)
- **Arkady Nerkin (noktoborus)** demonstrated suspend to RAM on the CM5 in Gentoo and published the kernel and TF-A patches that this package builds on. His design polls the AXP228 power button through the RTC and keeps NVMe suspended between polls. [uconsole-gentoo repository](https://github.com/noktoborus/uconsole-gentoo) · [Original Gentoo test](https://forum.clockworkpi.com/t/suspend-to-memory-on-cm5/24114) · [Forum reply with the kernel patches](https://forum.clockworkpi.com/t/suspend-to-memory-on-cm5/24114/2) · [Kernel patch series linked in the reply](https://github.com/noktoborus/uconsole-gentoo/tree/edf7f76710005619e6b168c4ddcf613eba3ed831/sys-kernel/uconsole-pi-kernel/files/7.3.7/patches) · [TF-A patch linked in the thread](https://github.com/noktoborus/uconsole-gentoo/blob/414e73c3ee850acf44613418fb3cc20ea190aeae/sys-boot/rpi-trusted-firmware-a/files/0002-rpi5-support-cpu-hotplug.patch)
- **Rex (ak-rex)** maintains the uConsole hardware patches and Linux images that this package targets. [ClockworkPi Linux repository](https://github.com/ak-rex/rpi-linux) · [Rex's images](https://images.ak-rex.com/)

## Status

**[Revision 11](https://github.com/AleReb/uconsole-cm5-suspend/releases/tag/v7.3.7-20261202-11)** is an experimental ARM64 build for [issue #2](https://github.com/AleReb/uconsole-cm5-suspend/issues/2). It passed six deep suspend cycles on a CM5 Rev 1.0. Confirmation on the affected CM5 Lite is still pending.

### Revision 11 USB results

On December 30, 2026, a uConsole with a CM5 Rev 1.0 and NVMe storage completed five deep suspend cycles in a trial boot, each with a 20-second RTC alarm. The DWC2 interrupt counter (IRQ 32 here) advanced after every wake. Linux logged no `nobody cared` or `Disabling IRQ` messages.

A sixth 20-second RTC cycle passed during `--finalize`, making revision 11 the default kernel. All six cycles exercised the connected-port path changed by patch 0024. The temporary diagnostics from patch 0025 showed the same sequence each time.

```text
uconsole diag: suspend lx_state=2 power_down=0 gahbcfg=00000031
uconsole diag: resume registers lost, restoring gahbcfg=00000030
uconsole diag: hcd resume early return, port connected
```

The saved value changed from `0x31` to `0x30`, clearing the global interrupt enable before restoration. The TP-Link UB500 logged one descriptor read error (`-32`) per wake and remained detectable. These automated tests did not measure pointer responsiveness or cover power-button wakes. See [Trackball lag after resume](#trackball-lag-after-resume) for the remaining checks.

### Revision 10 hardware results

**[Revision 10](https://github.com/AleReb/uconsole-cm5-suspend/releases/tag/v7.3.7-20261202-10)** was installed as the default kernel on a CM5 Rev 1.0 after a trial boot. The internal double-speed playback issue did not recur in the recorded measurements. Bluetooth headphones sometimes need a manual reconnect after resume. The affected CM5 Lite still lost its DWC2 interrupt on revision 10 with both `pm_async=1` and `pm_async=0`.

### Revision 6 hardware results

Verified on a uConsole with a **CM5 Rev 1.0**, NVMe boot, the December 2, 2026 EEPROM, and Rex's Debian 13 image. Version `7.3.7+20261202-6+source` became the default kernel via `--finalize` on December 8, 2026. All 20 checks passed.

- The kernel logged entry into `deep` suspend and resume after a 20-second RTC alarm.
- After resume, the internal keyboard, MediaTek Wi-Fi, read-write NVMe root filesystem, display, battery, and `uConsole` sound card were available.
- The kernel logged zero new errors or `Unbalanced IRQ` warnings.
- The power button service was active, systemd skipped `clockworkpi-audio-patch.service`, and the speaker amplifier was off while audio was idle.

Waking with the power button can take up to 5 seconds because the system checks it on each RTC poll. The Gentoo test reported about 1 W in suspend. Power draw for this package is still unmeasured.

## Power button

| Press | Action on supported images |
|---|---|
| Short press while awake | Suspends to RAM in `deep` mode. |
| Short press while suspended | Wakes on the next RTC poll, typically within 5 seconds. |
| Long press of 2.5 seconds or more | Requests an orderly shutdown via `systemctl poweroff`. If the press wakes the system, the service waits for systemd to finish resuming. |
| Hold for 10 seconds | Cuts power in hardware. Reserve this for recovering a frozen system. |

**The original forum test ran on Gentoo.** It verified the 4 KiB kernel, AXP228 wake-up through RTC polling, and that the NVMe drive stays suspended between polls. The Gentoo overlay maps a short press to display control and a long press to suspend. This package uses the same base patches and adapts both presses for images that use systemd. The kernel selects `deep` at boot, and the button service configures systemd to suspend to `mem`. The service ignores short presses delivered during or immediately after resume. [Original Gentoo test](https://forum.clockworkpi.com/t/suspend-to-memory-on-cm5/24114) · [Original button mapping](https://github.com/noktoborus/uconsole-gentoo/releases/tag/uconsole-pi-kernel-7.3.7_p20261202-r2) · [systemd sleep configuration](https://manpages.debian.org/trixie/systemd/systemd-sleep.conf.5.en.html)

## Power menu and idle suspend

Add a **Suspend** option to your desktop's power menu with the command `systemctl --check-inhibitors=yes suspend`. Check whether your session can suspend with `busctl call org.freedesktop.login1 /org/freedesktop/login1 org.freedesktop.login1.Manager CanSuspend`.

On Hyprland, add the following block to `~/.config/hypr/hypridle.conf` to suspend after 20 minutes of inactivity. `hypridle` honors application idle inhibitors, and the suspend command honors systemd sleep inhibitors. [hypridle configuration](https://wiki.hypr.land/hypr-ecosystem/user/hypridle/)

```ini
listener {
    timeout = 1200
    on-timeout = systemctl --check-inhibitors=yes suspend
}
```

## Test requirements

- The uConsole already boots with the `clockworkpi-uconsole-cm5` overlay. Mount the firmware partition at `/boot/firmware` or `/boot`. The installer follows `include` directives and preserves the CM5 kernel command line.
- Use an ARM64 system with APT, Python 3.9 or later, `initramfs-tools`, and systemd 244 or later. The installer supports Rex images that meet these requirements, including Debian 12/13, Ubuntu 24.04, and other APT-based variants such as Kali and Parrot. Hardware testing used Debian 13. Run a `tryboot` test for each other image before making the kernel the default. [Rex's uConsole images](https://forum.clockworkpi.com/t/updated-images-for-new-uconsole-screens/21666)
- The active EEPROM bootloader must advertise `suspend-to-ram=1`. Use the command below to check. Raspberry Pi documents a full reflash for its preview release. If the EEPROM lacks suspend support, follow the procedure for the CM5. [Raspberry Pi announcement](https://www.raspberrypi.com/news/suspend-to-ram-comes-to-raspberry-pi-5/)
- Boot directly from SD, eMMC, or NVMe using the Raspberry Pi firmware. The installer stages `tryboot.txt` on the same partition and detects known configurations that already use `autoboot.txt`, boot images, or a separate `tryboot.txt`. [Raspberry Pi tryboot documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#tryboot)
- Use a spare installation for the first test and save your work. Rebuild any DKMS drivers your setup depends on for the new kernel. The package ships the Linux modules, including `mt7921u` for MediaTek Wi-Fi. Keep any udev rule you have configured for that adapter.

```sh
od -An -tx1 /proc/device-tree/chosen/bootloader/suspend-to-ram
```

The expected value is `00 00 00 01`.

## Download the package

Save the [revision 11 ARM64 package](https://github.com/AleReb/uconsole-cm5-suspend/releases/download/v7.3.7-20261202-11/uconsole-cm5-suspend_7.3.7%2B20261202-11%2Bsource_arm64.deb) and its [SHA-256 file](https://github.com/AleReb/uconsole-cm5-suspend/releases/download/v7.3.7-20261202-11/uconsole-cm5-suspend_7.3.7%2B20261202-11%2Bsource_arm64.deb.sha256) in `dist/`. Verify the download from the repository root.

```sh
(cd dist && sha256sum -c uconsole-cm5-suspend_7.3.7+20261202-11+source_arm64.deb.sha256)
```

For a first installation, follow [Install and test](#install-and-test). If you already run a suspend kernel and want to install revision 11, follow [Online staging](#online-staging).

## Build the package

This checkout builds **revision 11** by default. To reproduce revision 9, use the [revision 9 source tree](https://github.com/AleReb/uconsole-cm5-suspend/tree/v7.3.7-20261202-9) and the Linux and TF-A archives attached to that release. Place both archives in `.work/downloads/` or let the build script fetch them.

On an ARM64 system with APT, install any missing build dependencies and run the commands below from the repository. The default build verifies the sources, applies the 18 uConsole patches and patches 0021 through 0025, and builds Linux and TF-A. The `.deb` and its checksum are written to `dist/`.

```sh
sudo apt install build-essential curl patch xz-utils dpkg-dev device-tree-compiler
sudo apt install bc bison flex cpio dwarves kmod libelf-dev libssl-dev lz4 pkg-config rsync zstd
./build.sh
```

Run `./build.sh --prepare` to verify the sources and apply the patches without compiling. For comparison, `./build.sh --published` downloads the upstream prebuilt kernel, which predates patches 0021 through 0025, builds TF-A, and assembles a local `.deb`. Set `JOBS=2` to limit parallel build jobs when other applications need memory.

Run `python3 -m unittest discover -s tests` to test the button handling, firmware and RTC detection, and installer checks.

### Build `7.3.7+20261202-11+source`

The new kernel reports `7.3.7-uconsole-cm5-suspend-r11`. [Patch 0024](vendor/linux/patches/0024-usb-dwc2-keep-interrupts-off-until-the-hcd-is-back.patch) addresses the DWC2 interrupt that patch 0022 did not fully fix. When the controller loses its registers in deep sleep, `dwc2_resume()` restores `GAHBCFG` with the global interrupt enable set. Until `_dwc2_hcd_resume()` runs, the USB host controller driver ignores interrupts, so a reconnecting hub can leave the line asserted until Linux disables it. The patch removes the enable from the saved registers and turns interrupts on in `_dwc2_hcd_resume()`, including on its early return for a connected port.

[Patch 0025](vendor/linux/patches/0025-usb-dwc2-log-the-suspend-and-resume-path.patch) is temporary. It logs one line per step, so `journalctl -k -b --grep='uconsole diag'` shows the controller state at suspend, whether the registers were restored, and which resume path ran.

### Build `7.3.7+20261202-10+source`

The new kernel reports `7.3.7-uconsole-cm5-suspend-r10`. Each source revision gets its own module directory and enables `CONFIG_LIVEPATCH`. Preserve the matching kernel build tree, configuration and symbol versions for developing patches. The upstream `--published` comparison build has neither of these changes.

See [Linux livepatch](#linux-livepatch) for runtime checks and [Online staging](#online-staging) for a complete kernel upgrade.

#### Check internal audio after deep sleep

[Patch 0023](vendor/linux/patches/0023-ASoC-rp1-aout-restore-audio-on-resume.patch) is an experimental fix for double-speed playback. On one CM5, the internal PCM consumed four seconds of silence in about two seconds after several sleep cycles. Rebinding the RP1 output and sound card restored normal timing. The patch mutes and stops the output before sleep, then restores its clock, PWM and FIFO settings before the card resumes. The test CM5 completed 67 deep sleep cycles before installation. The audio measurements did not reproduce double-speed playback.

With `alsa-utils` installed, pause playback and wait for the internal PCM to close. Run `python3 tests/check_audio_rate.py` before sleep and after each of several deep sleep cycles. The check uses the internal ALSA device directly and expects four seconds of silence to take 3.85 to 4.15 seconds. It never suspends the machine. Also test a cycle with playback active, check for distortion and new PipeWire errors on wake, then pause and repeat the timing check. Verify both speakers and the headphone jack.

### Build `7.3.7+20261202-9+source`

This source build fixes the staged `cmdline` setting, which Raspberry Pi firmware resolves under `os_prefix`. With the published `-8+source` package, you can correct an existing boot slot by changing `cmdline=/uconsole-suspend/cmdline-test.txt` to `cmdline=cmdline-test.txt` in `/boot/firmware/uconsole-suspend/boot.txt`. After rebooting, check that `/proc/cmdline` contains the intended `root=` argument and `mem_sleep_default=deep`, and that `/proc/device-tree/chosen/user-warnings` no longer reports a command-line file error. [Issue #1](https://github.com/AleReb/uconsole-cm5-suspend/issues/1) · [Raspberry Pi firmware documentation](https://www.raspberrypi.com/documentation/computers/config_txt.html#os_prefix)

Patch 0022 also ports Fabrice Gasnier's proposed DWC2 fix. It marks the USB host controller accessible before re-enabling interrupts during resume, so a pending interrupt can be handled. Whether this resolves the intermittent trackball lag on the affected CM5 Lite still needs hardware verification. [Issue #2](https://github.com/AleReb/uconsole-cm5-suspend/issues/2) · [Proposed Linux patch](https://lore.kernel.org/linux-usb/20261209-dwc2-low-power-fixes-stm32-v8-3-d8faa41e00f2@foss.st.com/)

### Builds `7.3.7+20261202-7+source` and `7.3.7+20261202-8+source`

Build `-7+source` installs the ALSA UCM profile for the `uConsole` sound card. The desktop audio session uses the headphone jack signal to disable the internal speaker amplifier when headphones are inserted and select the speakers again when they are removed. Build `-8+source` also disables the RP1 GPIO10 pull-down, which can keep the jack signal low even when headphones are plugged in. During `tryboot`, play audio and check both transitions before and after resuming from suspend.

### Build `7.3.7+20261202-6+source`

This build includes patch 0021 and two changes since `-5+source`.

- **Audio.** `-5+source` added `overlay_map.dtb`, which made the firmware translate `dtoverlay=audremap,pins_12_13` from Rex's image to `audremap-pi5`. The `RP1-Audio-Out` card claimed RP1 audio output, and the `uConsole` card failed with `-ENODEV`. The packaged map now maps `audremap` to `none` on the CM5 because the uConsole overlay already routes audio.
- **Preflight.** The backup check ignores the package-managed `tryboot.txt` and `config.txt` block that the upgrade removes.

A `deep` suspend cycle during the `-5+source` test boot completed without the `Unbalanced IRQ` warning, confirming patch 0021. The GPU device is named `1002000000.gpu` on this kernel and `1002000000.v3d` on Rex's kernel. Scripts that read `gpu_stats` should look under `/sys/bus/platform/drivers/v3d/*/gpu_stats`.

## Preflight checks and backup

From the repository, run `./install.sh` to check the system, the `.deb`, the RTC, and the EEPROM's `suspend-to-ram=1` capability. The backup includes the firmware partition, active modules, boot and power settings, udev configuration, and EEPROM data. The script compares the copies against the originals and writes `SHA256SUMS` and `report.txt`. Use `--backup-dir /path/to/external-drive` to save the backup off the boot disk. With root privileges, the script attempts a full EEPROM dump. If the dump fails and the active configuration is available, it looks for the official image of the same revision and combines it with the active configuration for manual recovery. [EEPROM dump tool](https://github.com/raspberrypi/utils/tree/master/rpieepromab) · [Compute Module EEPROM recovery](https://www.raspberrypi.com/documentation/computers/compute-module.html#flash-compute-module-bootloader-eeprom)

## Install and test

For a first installation, start from Rex’s kernel. The first trial uses **manual suspend** with the button service disabled. `--apply` runs the preflight checks again, creates the backup, installs the package, and stages `tryboot`. Add `--tryboot` to reboot into the test kernel once staging finishes, or run `sudo reboot '0 tryboot'` when you are ready.

The preflight checks also cover audio. On Rex's image, `clockworkpi-audio-patch.service` drives the speaker amplifier (GPIO11) with `pinctrl`. On the test kernel, the audio driver controls the pin, so the package skips the Rex service for that kernel. If the service exists and the package lacks the systemd drop-in, preflight stops. It also reports the current pin state and warns if a firmware configuration section that applies to the CM5 sets GPIO11. The installer selects the newest package in `dist/` by default. Use `--package PATH.deb` to select another.

```sh
./install.sh
sudo ./install.sh --apply --tryboot
```

If you only have the `.deb`, install it with `sudo apt install ./uconsole-cm5-suspend_7.3.7+20261202-11+source_arm64.deb` and run `sudo uconsole-suspend-boot stage`. The `stage` command requires a valid backup before writing to the firmware partition. It builds an initramfs for the machine and stages the kernel, DTBs, overlays, and TF-A under `uconsole-suspend/` on that partition. The next normal reboot restores the regular boot configuration. If the test hangs, reboot or power-cycle the uConsole to recover the normal boot. [Raspberry Pi tryboot documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#tryboot)

After booting, check `uname -r`, `/sys/power/state`, and `/sys/power/mem_sleep`. Source builds through revision 9 report `7.3.7-uconsole-cm5-suspend`. Revision 11 reports `7.3.7-uconsole-cm5-suspend-r11`. The available states should include `mem`, and `[deep]` should be selected. If you have an external RTC, `grep -H '^rpi-rtc' /sys/class/rtc/rtc*/name` identifies the built-in CM5 RTC. The verifier selects it automatically. For the manual test, save your work and schedule a wake-up using the number of the built-in RTC.

```sh
sudo rtcwake -d /dev/rtc0 -m no -s 45
sudo systemctl suspend
sudo journalctl -k -b --grep='PM: suspend (entry|exit)'
```

Check the display, keyboard, trackball responsiveness, NVMe, Wi-Fi, and audio after resume. After validating manual suspend, reboot into the regular kernel, remove the staged files with `sudo uconsole-suspend-boot remove`, and run `sudo ./install.sh --apply --buttons` to test the power button mapping. In this mode, `systemctl status 'uconsole-suspend-button@*.service'` shows whether the service detected the button. Configure idle suspend after verifying both test cycles.

### Make the test kernel the default

Finalize the installation from the test kernel after verifying the hardware. Finalization requires a **button-mode** boot. Manual mode sets `uconsole_suspend.manual=1` on the kernel command line, which would keep the button service disabled if that configuration became the default.

```sh
sudo uconsole-suspend-boot remove   # If a manual-mode test boot is staged
sudo ./install.sh --apply --buttons --tryboot
# After booting into the test kernel
sudo ./install.sh --finalize
```

`--finalize` checks `deep` suspend, the power button service, whether systemd skipped the Rex audio service, the amplifier at idle, the keyboard, Wi-Fi, the root filesystem, the display, the battery, and the sound card. It then suspends the system for 20 seconds with an RTC alarm, repeats the hardware checks after resume, and checks for new kernel errors. It filters two recurring boot errors from the logs, one for the MediaTek Bluetooth interface blocked by udev and one for the UB500 enumeration retry. If all checks pass, it adds the boot block to `config.txt`. The report is saved under `/var/log/uconsole-cm5-suspend/`. Run `sudo uconsole-suspend-boot verify --no-suspend` to run the checks that do not require a suspend cycle.

The default kernel uses the copy of the kernel command line saved during staging. If you change the original command line later, stage the test boot and verify it again.

### Trackball lag after resume

A CM5 Lite user reported that the trackball moved in bursts after Linux disabled the DWC2 USB host interrupt during deep suspend. Verification identifies the DWC2 interrupt from `/proc/interrupts` before suspend and blocks finalization if the kernel logs that it disabled that interrupt during the test. Patch 0022 alone did not prevent the failure on that machine. To test patch 0024, use revision 11 without any local DWC2 unbind and rebind workaround, and check the pointer after several RTC and power button wakes. [Issue #2](https://github.com/AleReb/uconsole-cm5-suspend/issues/2)

If the pointer lags after waking, collect the kernel log and move the trackball while checking whether the DWC2 interrupt count advances. Include the kernel and EEPROM versions and the USB devices present when reporting the result.

```sh
sudo journalctl -k -b --grep='PM: suspend|nobody cared|dwc2|Disabling IRQ|DPM device timeout|uconsole diag'
grep dwc2_hsotg /proc/interrupts
```

### Debian 13 test results

On the CM5 Rev 1.0 with NVMe boot and the December 2, 2026 EEPROM, the logs confirmed two `deep` suspend cycles with RTC alarms set for 45 and 15 seconds. The logged entry and exit were 49 and 20 seconds apart, respectively. The speakers popped during RTC polls in both tests, including the second test with the ALSA `Speaker Switch` turned off. Both cycles logged `Unbalanced IRQ 172 wake disable` as the AXP228 resumed. These tests used the published binary before patch 0021 and the audio fixes.

In the third test, the power button service was enabled temporarily during the same test boot. A short press started `deep` suspend at 00:32:44, and the log identified the AXP228 as the wake source before the fallback alarm expired. The kernel logged resume at 00:32:59. The speakers popped again, and the IRQ warning reappeared.

The original overlay controls the speaker amplifier through RP1 GPIO11. To check the power button, the RTC poll briefly wakes RP1 to read the AXP228. The poll leaves the amplifier GPIO alone. [Original audio patch](https://github.com/noktoborus/uconsole-gentoo/tree/7cb2c5d3fe4c0ea9c1570d5183fbee29bb0751b3/sys-kernel/uconsole-pi-kernel/files/7.3.7/patches) · [RTC polling on Gentoo](https://forum.clockworkpi.com/t/suspend-to-memory-on-cm5/24114)

On Debian, `clockworkpi-audio-patch.service` was still active. It uses `pinctrl` to drive GPIO11 high when headphones are disconnected, and the pin was high with the PCM closed. Stopping that service drove GPIO11 low, eliminated the pop in the next `deep` cycle, and kept audio working. During ALSA playback, the kernel drove the pin high for the tone and low again after playback finished.

### Fixes and verification

- The `.deb` includes a systemd drop-in that skips `clockworkpi-audio-patch.service` on `7.3.7-uconsole-cm5`, `7.3.7-uconsole-cm5-suspend` and revision-specific builds. The service follows its normal policy when booting Rex's kernel. [systemd unit conditions](https://manpages.debian.org/trixie/systemd/systemd.unit.5.en.html#ConditionKernelVersion=)
- On the next `tryboot`, confirm that `systemctl is-active clockworkpi-audio-patch.service` returns `inactive`. Run `sudo pinctrl get 11` with audio idle and again during playback to verify the pin. Repeat a suspend cycle with the RTC and one with the button before configuring idle suspend.
- Patch `0021` addresses the `Unbalanced IRQ 172 wake disable` warning. IRQ 172 is the AXP228 interrupt line on RP1 GPIO2, whose controller does not support wake interrupts. `regmap-irq` discarded the error when enabling wake on that line and then tried to disable wake on resume. The patch tracks successful wake enables. The power button still wakes the system through RTC polling. If the warning reappears on a build with 0021, `--finalize` will stop before setting it as the default kernel.
- Before patch `0021`, the warning persisted after the audio fix. The trace passes through `axp20x_pek_resume` and `axp20x_ac_power_resume` and points to the AXP228 IRQ. If reporting this to the author, include the trace from `journalctl -k -b`, the kernel and EEPROM versions, and whether the system resumed. [Original forum thread](https://forum.clockworkpi.com/t/suspend-to-memory-on-cm5/24114)

Run `sudo ./install.sh --finalize` from the button-mode test boot to set the default kernel. The `enable` command requires a successful verification on the current boot. [Make the test kernel the default](#make-the-test-kernel-the-default)

## Removal and recovery

To return to the regular kernel and remove the package, run the following commands.

```sh
sudo uconsole-suspend-boot disable
sudo reboot
# After booting into the regular kernel
sudo apt remove uconsole-cm5-suspend
```

To recover from another machine after setting the test kernel as the default, mount the firmware partition and remove the block delimited by `# BEGIN uconsole-cm5-suspend` and `# END uconsole-cm5-suspend` from `config.txt`.

## Updating the suspend kernel

Check the installed package and the kernel currently running. Revisions 6 through 9 share the same kernel release string, so use the first command to distinguish their packages.

```sh
dpkg-query -W -f='${Version}\n' uconsole-cm5-suspend
uname -r
```

### Online staging

Use this experimental procedure to upgrade from a running, installed suspend kernel such as revision 9 to a **newer source build starting with revision 10**. It saves the intermediate reboot into Rex’s kernel. The system needs a merged `/usr`, the package-managed boot slot and `tryboot.txt`, and space for both kernels. Complete any pending upgrade first.

**1. Stage the new kernel while the current one runs.** Use the revision 11 checkout and the [matching package](#download-the-package). Run all installer commands from that checkout.

```sh
sudo ./install.sh --apply --online --package dist/uconsole-cm5-suspend_7.3.7+20261202-11+source_arm64.deb
```

The installer verifies the package and backup, copies the new modules into their own directory and builds an initramfs under `uconsole-next/`. It updates `tryboot.txt` while keeping the installed package and normal boot selection intact. Avoid changing packages or boot files during the trial.

**2. Save your work and boot the candidate once.** Online staging leaves the timing of this reboot to you. Run this command separately.

```sh
sudo reboot '0 tryboot'
```

**3. Check the trial before replacing the installed package.** For revision 11, expect `7.3.7-uconsole-cm5-suspend-r11` from `uname -r` and `00 00 00 01` from the bootloader flag. Check the display, keyboard, trackball, storage, Wi-Fi and audio.

```sh
uname -r
od -An -tx1 /proc/device-tree/chosen/bootloader/tryboot
ls -d /sys/kernel/livepatch
```

**To cancel before finishing**, reboot normally if the trial kernel is running. If the test boot hangs, power-cycle the device. From the previous boot, run `sudo ./install.sh --cancel-online` to remove the trial files and restore the previous `tryboot.txt`.

**4. Install the tested package from the trial boot.** This step checks the running revision, the tryboot flag, livepatch support, hardware and checksums. APT then replaces the old package and the installer prepares the regular suspend slot in button mode.

```sh
sudo ./install.sh --finish-online
```

If staging fails after APT installs the package, correct the error and retry `--finish-online` from the same trial boot. After a successful installation, Rex’s kernel remains the fallback until finalization.

**5. Make the new kernel the default.** Check the power button service and save your work. [Finalization](#make-the-test-kernel-the-default) runs a 20-second suspend and resume test before changing the normal boot selection.

```sh
systemctl status 'uconsole-suspend-button@*.service'
sudo ./install.sh --finalize
```

### Conventional update

Use this procedure when the target is revision 9 or older, or when online staging is unavailable. If you are running the suspend kernel, return to Rex’s kernel first.

```sh
sudo uconsole-suspend-boot disable
sudo reboot
```

After the regular boot, select the exact package you downloaded. This example installs revision 9 and immediately reboots into the test kernel. Omit `--tryboot` to reboot later with `sudo reboot '0 tryboot'`.

```sh
sudo ./install.sh --apply --buttons --tryboot --package dist/uconsole-cm5-suspend_7.3.7+20261202-9+source_arm64.deb
```

Check the hardware after the test boot, then follow [Make the test kernel the default](#make-the-test-kernel-the-default) from the `--finalize` step.

### Linux livepatch

Revision 10 enables `CONFIG_LIVEPATCH`. A trusted livepatch module built for the exact running kernel can replace selected functions without rebooting. **No livepatch modules ship with the package.** A complete kernel image, TF-A or device tree update still requires a boot. [Linux livepatch documentation](https://docs.kernel.org/livepatch/livepatch.html)

On a running revision 10 kernel, inspect the patch state with these read-only commands.

```sh
uname -r
ls -d /sys/kernel/livepatch
find /sys/kernel/livepatch -mindepth 2 -maxdepth 2 \( -name enabled -o -name transition \) -exec grep -H . {} +
```

An empty directory means no livepatch modules are loaded. For a loaded patch, a value of `1` in `enabled` and `0` in `transition` indicates an enabled patch with no transition in progress.

## System updates

You can continue to run `sudo apt full-upgrade`.

- `akrex-kernel` updates Rex's kernel under `/boot/firmware`. This package boots from `/boot/firmware/uconsole-suspend/`, and Rex's kernel remains available as a fallback.
- `uconsole-cm5-suspend` is installed from a local package. APT leaves it in place during normal upgrades. Incorporating changes from Rex's kernel requires a new build.
- The initramfs for this kernel is generated during staging. Stage the test boot again if you change your `initramfs-tools` configuration or disk encryption.
- A pending EEPROM update blocks suspend until the next reboot.
- If the `uconsole-cm5-suspend` block is removed from `config.txt`, the uConsole boots into Rex's kernel.

Local scripts that use fixed `/sys` paths may need an update. The GPU is named `1002000000.gpu` on this kernel and `1002000000.v3d` on Rex's kernel. Look for `gpu_stats` under `/sys/bus/platform/drivers/v3d/*/gpu_stats`.

## Source provenance

- Linux `rpi-7.3.y` is pinned to `ca2a655ab584baa5b7b284ed3b1e0db0a56dc37a`. The 18 upstream patches and configuration fragments come from the `uconsole-pi-kernel-7.3.7_p20261202-r2` tag, commit `7cb2c5d3fe4c0ea9c1570d5183fbee29bb0751b3` in noktoborus's repository. The gaps in the patch numbering match the original release. [Pinned Linux revision](https://github.com/raspberrypi/linux/commit/ca2a655ab584baa5b7b284ed3b1e0db0a56dc37a) · [Pinned kernel patch series](https://github.com/noktoborus/uconsole-gentoo/tree/7cb2c5d3fe4c0ea9c1570d5183fbee29bb0751b3/sys-kernel/uconsole-pi-kernel/files/7.3.7)
- TF-A is pinned to `96922f8b04da6d00f84cc6e92cab1aecdfa5d781` and uses patch `0002` from the same tag. Raspberry Pi merged the fix into its `bcm2712` branch. [Pinned TF-A revision](https://github.com/raspberrypi/arm-trusted-firmware/commit/96922f8b04da6d00f84cc6e92cab1aecdfa5d781) · [PSCI fix](https://github.com/raspberrypi/arm-trusted-firmware/pull/2)
- Linux, its patches, and the scripts in this repository are distributed under GPL-2.0. TF-A is distributed under BSD-3-Clause, with the exceptions listed in its source tree. [TF-A license](https://github.com/raspberrypi/arm-trusted-firmware/blob/96922f8b04da6d00f84cc6e92cab1aecdfa5d781/docs/license.rst)

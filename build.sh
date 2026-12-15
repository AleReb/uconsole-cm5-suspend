#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
repo=$PWD
work=$repo/.work
downloads=$work/downloads
linux_commit=ca2a655ab584baa5b7b284ed3b1e0db0a56dc37a
tfa_commit=96922f8b04da6d00f84cc6e92cab1aecdfa5d781
package=uconsole-cm5-suspend
package_version=7.3.7+20261202-10
upstream_release=uconsole-pi-kernel-7.3.7_p20261202-r2
published=kernel-cm5-7.3.7_p20261202-r2.tar.xz
published_sha256=9aa0120cc52e9d120116164f5ae025e64abd7f0d91ee5539597595809a286814
mode=${1:---from-source}

case $mode in
    --published|--prepare|--from-source) ;;
    *) echo "Usage: $0 [--published|--prepare|--from-source]" >&2; exit 2 ;;
esac

mkdir -p "$downloads"
exec 9>"$work/build.lock"
flock 9

fetch() {
    local source_url=$1 filename=$2 expected_size=$3 hash_command=$4 expected_hash=$5
    local destination=$downloads/$filename
    if [[ ! -f $destination && -f $repo/$filename ]] &&
        [[ $(stat -c %s "$repo/$filename") == "$expected_size" ]]; then
        mv -- "$repo/$filename" "$destination"
    fi
    local candidate=$destination
    if [[ ! -f $candidate ]]; then
        candidate=$destination.part
        curl --fail --location --show-error --retry 3 --output "$destination.part" "$source_url"
    fi
    if [[ $(stat -c %s "$candidate") != "$expected_size" ]] ||
        ! printf '%s  %s\n' "$expected_hash" "$candidate" | "$hash_command" --check --status; then
        echo "Size or checksum mismatch for $candidate" >&2
        return 1
    fi
    if [[ $candidate != "$destination" ]]; then
        mv -- "$candidate" "$destination"
    fi
    printf '%s\n' "$destination"
}

fetch_source() {
    local manifest=$1 source_url=$2 filename size sha512
    read -r _ filename size _ _ _ sha512 < "$manifest"
    fetch "$source_url" "$filename" "$size" sha512sum "$sha512"
}

extract() (
    local destination=$1 archive=$2 strip=$3
    shift 3
    [[ ! -d $destination ]] || exit 0
    local temporary
    temporary=$(mktemp -d "$work/extract.XXXXXXXX")
    trap 'rm -rf -- "$temporary"' EXIT
    tar --extract --file "$archive" --strip-components="$strip" --directory "$temporary"
    for file; do
        echo "Applying ${file##*/}"
        patch --directory "$temporary" --strip=1 --batch --forward --fuzz=0 --input "$file"
    done
    mv -T -- "$temporary" "$destination"
)

tfa_archive=$(fetch_source vendor/tfa/Manifest "https://codeload.github.com/raspberrypi/arm-trusted-firmware/tar.gz/$tfa_commit")
tfa_id=$(sha256sum vendor/tfa/Manifest vendor/tfa/*.patch | sha256sum | cut -c1-16)
tfa=$work/tfa-$tfa_id
extract "$tfa" "$tfa_archive" 1 "$repo/vendor/tfa/0002-rpi5-support-cpu-hotplug.patch"

if [[ $mode != --published ]]; then
    linux_archive=$(fetch_source vendor/linux/Manifest "https://codeload.github.com/raspberrypi/linux/tar.gz/$linux_commit")
    linux_id=$(sha256sum vendor/linux/Manifest vendor/linux/*.config vendor/linux/patches/*.patch \
        packaging/debian.config | sha256sum | cut -c1-16)
    linux=$work/linux-$linux_id
    extract "$linux" "$linux_archive" 1 "$repo"/vendor/linux/patches/*.patch
    echo "Verified and patched sources in $linux and $tfa"
    [[ $mode != --prepare ]] || exit 0
fi

[[ $(gcc -dumpmachine) == aarch64* ]] || { echo 'A native ARM64 system is required to build the package.' >&2; exit 1; }
for tool in fdtget fdtput; do
    command -v "$tool" >/dev/null || { echo "Missing $tool from the device-tree-compiler package." >&2; exit 1; }
done
jobs=${JOBS:-$(nproc)}
mkdir -p dist

if [[ $mode == --published ]]; then
    binary_archive=$(fetch "https://github.com/noktoborus/uconsole-gentoo/releases/download/$upstream_release/$published" \
        "$published" 62213380 sha256sum "$published_sha256")
    binary=$work/published-$upstream_release
    extract "$binary" "$binary_archive" 0
    release=7.3.7-uconsole-cm5
    image=$binary/boot/kernel_2712.img
    dtbs=$binary/boot
    overlays=$binary/boot/overlays
else
    # The ABI directory must never be shared with another package revision.
    export LOCALVERSION="-r${package_version##*-}"
    for tool in bison flex bc pkg-config openssl lz4 zstd cpio; do
        command -v "$tool" >/dev/null || { echo "Missing $tool. See README.md." >&2; exit 1; }
    done
    output=$work/build-$linux_id
    mkdir -p "$output"
    if [[ ! -f $output/.config ]]; then
        make -C "$linux" O="$output" ARCH=arm64 bcm2712_defconfig
        "$linux/scripts/kconfig/merge_config.sh" -m -O "$output" "$output/.config" \
            "$repo/vendor/linux/uconsole.config" "$repo/vendor/linux/uconsole-cm5.config" \
            "$repo/packaging/debian.config"
    fi
    make -C "$linux" O="$output" ARCH=arm64 olddefconfig
    for option in CONFIG_SUSPEND=y CONFIG_ARM64_4K_PAGES=y CONFIG_MFD_AXP20X_I2C=y \
        CONFIG_RTC_DRV_RPI=y CONFIG_BLK_DEV_INITRD=y CONFIG_MT7921U=m CONFIG_SECURITY_APPARMOR=y \
        CONFIG_LIVEPATCH=y CONFIG_HAVE_RELIABLE_STACKTRACE=y; do
        grep -qxF "$option" "$output/.config" || { echo "The final kernel configuration is missing $option." >&2; exit 1; }
    done
    make -C "$linux" O="$output" ARCH=arm64 -j "$jobs" Image modules dtbs
    release=$(cat "$output/include/config/kernel.release")
    [[ $release == "7.3.7-uconsole-cm5-suspend$LOCALVERSION" ]] || { echo "Unexpected kernel release: $release" >&2; exit 1; }
    package_version+=+source
    image=$output/arch/arm64/boot/Image
    dtbs=$output/arch/arm64/boot/dts/broadcom
    overlays=$output/arch/arm64/boot/dts/overlays
fi
make -C "$tfa" -j "$jobs" PLAT=rpi5 DEBUG=0 CROSS_COMPILE= bl31

staging=$(mktemp -d "$work/package.XXXXXXXX")
trap 'rm -rf -- "$staging"' EXIT
data=$staging/usr/lib/$package
firmware=$data/firmware
doc=$staging/usr/share/doc/$package
systemd=$staging/usr/lib/systemd
udev=$staging/usr/lib/udev/rules.d
ucm=$staging/usr/share/alsa/ucm2/conf.d/simple-card
mkdir -p "$firmware/overlays" "$staging/DEBIAN" "$staging/usr/sbin" "$staging/usr/lib/modules" "$doc" \
    "$systemd/system/clockworkpi-audio-patch.service.d" "$systemd/system-sleep" "$udev" "$ucm"

if [[ $mode == --published ]]; then
    cp -a "$binary/lib/modules/$release" "$staging/usr/lib/modules/"
    install -m644 "$overlays/README" "$firmware/overlays/README"
else
    make -C "$linux" O="$output" ARCH=arm64 -j "$jobs" INSTALL_MOD_PATH="$staging/usr" \
        INSTALL_MOD_STRIP=1 DEPMOD=true modules_install
    install -m644 "$linux/arch/arm/boot/dts/overlays/README" "$firmware/overlays/README"
    install -m644 "$output/.config" "$doc/kernel.config"
fi
for link in build source; do
    if [[ -L $staging/usr/lib/modules/$release/$link ]]; then
        unlink "$staging/usr/lib/modules/$release/$link"
    fi
done
install -m644 "$image" "$firmware/kernel_2712.img"
install -m644 "$dtbs"/bcm2712-rpi-cm5*.dtb "$firmware/"
install -m644 "$overlays"/*.dtbo "$firmware/overlays/"
if [[ -f $overlays/overlay_map.dtb ]]; then
    install -m644 "$overlays/overlay_map.dtb" "$firmware/overlays/"
    # Rex's config.txt loads audremap, which the map turns into audremap-pi5 on the CM5. Its
    # RP1-Audio-Out card takes the RP1 audio output, and the uConsole card of the patched
    # overlay fails with -ENODEV. That overlay already routes the audio, so drop audremap here.
    fdtput -t s "$firmware/overlays/overlay_map.dtb" /audremap bcm2712 none
fi
install -m644 "$tfa/build/rpi5/release/bl31.bin" "$firmware/bl31-cm5.bin"
overlay=$firmware/overlays/clockworkpi-uconsole-cm5.dtbo
pmic=$(fdtget -t s "$overlay" /__symbols__ axp22x)
# KEY_MACRO1 and KEY_MACRO2 are handled by the package, outside desktop key bindings.
fdtput -t u "$overlay" "$pmic/pek-short-press" linux,code 656
fdtput -t u "$overlay" "$pmic/pek-long-press" linux,code 657
fdtput -t u "$overlay" "$pmic/pek-long-press" x-powers,time-ms 2500
# The baseboard drives HP_DET. Disable the RP1's pull-down so a plugged
# jack can register high, as with Rex's original headphone detection service.
sound=/fragment@7/__overlay__/uconsole-sound
jack_property=simple-audio-card,hp-det-gpios
read -r jack_controller jack_pin jack_flags <<< "$(fdtget -t u "$overlay" "$sound" "$jack_property")"
# GPIO_PULL_DISABLE is bit 6. Clear the pull-up and pull-down flags first.
fdtput -t u "$overlay" "$sound" "$jack_property" \
    "$jack_controller" "$jack_pin" "$(( (jack_flags & ~0x30) | 0x40 ))"

install -m644 README.md LICENSE "$doc/"
install -m644 "$tfa/docs/license.rst" "$doc/TF-A-license.rst"
install -m755 packaging/uconsole-suspend-boot "$staging/usr/sbin/"
install -m755 packaging/uconsole-suspend-preflight "$staging/usr/sbin/"
install -m755 packaging/prerm "$staging/DEBIAN/"
install -m755 packaging/power-button "$data/"
install -m644 packaging/uconsole-suspend-button@.service "$systemd/system/"
install -m644 packaging/60-uconsole-cm5-suspend.conf "$systemd/system/clockworkpi-audio-patch.service.d/"
install -m644 packaging/alsa-ucm/uConsole.conf packaging/alsa-ucm/uConsole-HiFi.conf "$ucm/"
install -m644 packaging/80-uconsole-cm5-suspend.rules "$udev/"
ln -s ../../uconsole-cm5-suspend/power-button "$systemd/system-sleep/uconsole-cm5-suspend"
printf '%s\n' "$release" > "$data/kernel-release"

installed_size=$(du -sk "$staging" | cut -f1)
cat > "$staging/DEBIAN/control" <<EOF
Package: $package
Version: $package_version
Architecture: arm64
Maintainer: uConsole Suspend maintainers <uconsole-suspend@localhost>
Installed-Size: $installed_size
Depends: python3 (>= 3.9), alsa-ucm-conf, initramfs-tools, kmod, systemd (>= 244), udev
Description: Experimental suspend-to-RAM kernel and TF-A for uConsole CM5
 Alternate Linux and Arm Trusted Firmware for the ClockworkPi uConsole with
 Raspberry Pi Compute Module 5. Boot testing is opt-in through tryboot.
EOF
artifact=$repo/dist/${package}_${package_version}_arm64.deb
dpkg-deb --root-owner-group -Zxz -z3 --build "$staging" "$artifact.part"
mv -- "$artifact.part" "$artifact"
(
    cd dist
    sha256sum "${artifact##*/}" > "${artifact##*/}.sha256"
)
echo "$artifact"

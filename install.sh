#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
apply=false
backup_dir=
package=
buttons=()
tryboot=false
finalize=false
online=false
initial_args=$#
while (($#)); do
    case $1 in
        --apply) apply=true; shift ;;
        --buttons) buttons=(--buttons); shift ;;
        --tryboot) tryboot=true; shift ;;
        --finalize) finalize=true; shift ;;
        --online) online=true; shift ;;
        --finish-online|--cancel-online)
            if ((initial_args != 1)); then
                echo "Run $1 on its own." >&2
                exit 2
            fi
            action=${1#--}
            exec ./packaging/uconsole-suspend-online "${action%-online}" ;;
        --backup-dir|--package)
            if (($# < 2)); then
                echo "$1 requires a path." >&2
                exit 2
            fi
            if [[ $1 == --backup-dir ]]; then backup_dir=$2; else package=$2; fi
            shift 2 ;;
        -h|--help)
            echo "Usage: $0 [--apply [--buttons] [--tryboot]] [--backup-dir PATH] [--package FILE.deb]"
            echo "     $0 --apply --online [--package FILE.deb] [--backup-dir PATH]"
            echo "     $0 --finish-online | --cancel-online | --finalize"
            echo "--online prepares a separate button-mode trial while the old suspend kernel is running."
            echo "Boot it once with sudo reboot '0 tryboot' before --finish-online. Cancel from the old boot."
            echo "Run without --apply to check the system and create a backup. The test boot defaults to manual mode."
            echo "--tryboot reboots once into the test kernel after staging."
            echo "--finalize verifies the system from a button-mode test boot with a 20-second suspend"
            echo "cycle and makes the test kernel the default if every check passes."
            exit 0 ;;
        *) echo "Unknown option: $1" >&2; exit 2 ;;
    esac
done

if $online && { ! $apply || $tryboot || $finalize; }; then
    echo 'Use --apply --online without --tryboot or --finalize. Reboot separately.' >&2
    exit 2
fi
if [[ -d /var/lib/uconsole-suspend-online ]] && { $apply || $finalize; }; then
    echo 'Finish or cancel the pending online trial first.' >&2
    exit 1
fi
if $finalize; then
    if $apply || $tryboot; then
        echo 'Run --finalize on its own from the test kernel.' >&2
        exit 2
    fi
    if ((EUID != 0)); then
        echo 'Use sudo to verify the test kernel and make it the default.' >&2
        exit 1
    fi
    echo 'Save your work. The system will suspend for about 20 seconds.'
    exec /usr/sbin/uconsole-suspend-boot finalize
fi

if [[ -z $package ]]; then
    shopt -s nullglob
    latest_version=
    for candidate in dist/uconsole-cm5-suspend_*_arm64.deb; do
        version=$(dpkg-deb -f "$candidate" Version)
        if [[ -z $latest_version ]] || dpkg --compare-versions "$version" gt "$latest_version"; then
            package=$candidate
            latest_version=$version
        fi
    done
    if [[ -z $package ]]; then
        echo 'Build the package with ./build.sh or select a file with --package.' >&2
        exit 1
    fi
fi
package=$(realpath -- "$package")
preflight=(./packaging/uconsole-suspend-preflight --package "$package")
if [[ -n $backup_dir ]]; then
    preflight+=(--backup-dir "$backup_dir")
fi

if $tryboot && ! $apply; then
    echo '--tryboot requires --apply.' >&2
    exit 2
fi
if ! $apply; then
    exec "${preflight[@]}"
fi
if ((EUID != 0)); then
    echo 'Use sudo to install the package and stage a test boot.' >&2
    exit 1
fi

backup=$("${preflight[@]}")
echo "Verified backup saved to $backup"
if $online; then
    exec ./packaging/uconsole-suspend-online stage --package "$package" --backup "$backup"
fi
apt-get install "$package"
/usr/sbin/uconsole-suspend-boot stage --verified-backup "$backup" "${buttons[@]}"
if $tryboot; then
    echo 'Rebooting once into the test kernel. The next normal reboot will use the previous kernel.'
    sync
    exec reboot '0 tryboot'
fi
echo "Test boot staged. To boot it, run sudo reboot '0 tryboot'"

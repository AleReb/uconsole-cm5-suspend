#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
apply=false
backup_dir=
package=
buttons=()
while (($#)); do
    case $1 in
        --apply) apply=true; shift ;;
        --buttons) buttons=(--buttons); shift ;;
        --backup-dir|--package)
            if (($# < 2)); then
                echo "Falta la ruta para $1." >&2
                exit 2
            fi
            if [[ $1 == --backup-dir ]]; then backup_dir=$2; else package=$2; fi
            shift 2 ;;
        -h|--help)
            echo "Uso: $0 [--apply] [--buttons] [--backup-dir RUTA] [--package ARCHIVO.deb]"
            echo "Sin --apply comprueba el equipo y genera el respaldo. La prueba es manual por defecto."
            exit 0 ;;
        *) echo "Opción desconocida: $1" >&2; exit 2 ;;
    esac
done

if [[ -z $package ]]; then
    shopt -s nullglob
    packages=(dist/uconsole-cm5-suspend_*_arm64.deb)
    if ((${#packages[@]} != 1)); then
        echo 'Compila el paquete con ./build.sh o selecciona el archivo con --package.' >&2
        exit 1
    fi
    package=${packages[0]}
fi
package=$(realpath -- "$package")
preflight=(./packaging/uconsole-suspend-preflight --package "$package")
if [[ -n $backup_dir ]]; then
    preflight+=(--backup-dir "$backup_dir")
fi
if ! $apply; then
    exec "${preflight[@]}"
fi
if ((EUID != 0)); then
    echo 'Usa sudo para instalar y preparar la prueba.' >&2
    exit 1
fi

backup=$("${preflight[@]}")
echo "Respaldo verificado en $backup"
apt-get install "$package"
/usr/sbin/uconsole-suspend-boot stage --verified-backup "$backup" "${buttons[@]}"

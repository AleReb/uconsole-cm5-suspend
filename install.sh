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
while (($#)); do
    case $1 in
        --apply) apply=true; shift ;;
        --buttons) buttons=(--buttons); shift ;;
        --tryboot) tryboot=true; shift ;;
        --finalize) finalize=true; shift ;;
        --backup-dir|--package)
            if (($# < 2)); then
                echo "Falta la ruta para $1." >&2
                exit 2
            fi
            if [[ $1 == --backup-dir ]]; then backup_dir=$2; else package=$2; fi
            shift 2 ;;
        -h|--help)
            echo "Uso: $0 [--apply [--buttons] [--tryboot]] [--backup-dir RUTA] [--package ARCHIVO.deb]"
            echo "     $0 --finalize"
            echo "Sin --apply comprueba el equipo y genera el respaldo. La prueba es manual por defecto."
            echo "--tryboot reinicia una sola vez con el kernel de prueba al terminar la preparación."
            echo "--finalize, desde el kernel de prueba en modo botón, verifica el equipo con un ciclo de"
            echo "suspensión de 20 s y, si todo está bien, lo deja como kernel principal."
            exit 0 ;;
        *) echo "Opción desconocida: $1" >&2; exit 2 ;;
    esac
done

if $finalize; then
    if $apply || $tryboot; then
        echo '--finalize se usa solo, desde el kernel de prueba.' >&2
        exit 2
    fi
    if ((EUID != 0)); then
        echo 'Usa sudo para verificar y fijar el kernel.' >&2
        exit 1
    fi
    echo 'Guarda tu trabajo: el equipo se suspenderá unos 20 segundos.'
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
        echo 'Compila el paquete con ./build.sh o selecciona el archivo con --package.' >&2
        exit 1
    fi
fi
package=$(realpath -- "$package")
preflight=(./packaging/uconsole-suspend-preflight --package "$package")
if [[ -n $backup_dir ]]; then
    preflight+=(--backup-dir "$backup_dir")
fi

if $tryboot && ! $apply; then
    echo '--tryboot requiere --apply.' >&2
    exit 2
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
if $tryboot; then
    echo 'Reiniciando una sola vez con el kernel de prueba. El siguiente reinicio vuelve al kernel habitual.'
    sync
    exec reboot '0 tryboot'
fi
echo "Preparado. Para probar: sudo reboot '0 tryboot'"

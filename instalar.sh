#!/bin/bash
set -euo pipefail
[[ $EUID -ne 0 ]] || { echo "Ejecuta el instalador sin sudo."; exit 1; }
umask 077
cd "$(dirname "$0")"
d="${XDG_DATA_HOME:-$HOME/.local/share}"
p="$HOME/.local/share/wsm-gtk-2.2.3"
b="$d/applications/wsm-mantenimiento-local.desktop"
if [[ ${1:-} == revertir ]]; then
 [[ -f "$p/nuevo.desktop" ]] || { echo 'No está instalada la versión 2.2.3'; exit 1; }
 cmp -s "$b" "$p/nuevo.desktop" || { echo 'El lanzador se ha modificado. No se sobrescribe.'; exit 1; }
 if [[ -f "$p/antes.desktop" ]]; then cp -p "$p/antes.desktop" "$b"; else rm -- "$b"; fi
 mv "$p" "$p.anterior-$(date +%s)"
 echo 'Revertida la instalación 2.2.3'
 exit
fi
if [[ -f "$p/nuevo.desktop" ]] && cmp -s "$b" "$p/nuevo.desktop"; then
 if grep -Fxq "Icon=$p/docs/gestor.png" "$b" && cmp -s docs/gestor.png "$p/docs/gestor.png"; then
  echo 'El gestor 2.2.3 ya está instalado'
  exit
 fi
 [[ ! -L "$p" && ! -L "$p/docs" && ! -L "$b" && ! -L "$p/gestor.py" && ! -L "$p/nuevo.desktop" ]]
 grep -Fxq "Icon=$p/gestor.svg" "$b"
 grep -Fq "with_name('gestor.svg')" "$p/gestor.py"
 tmp=$(mktemp -d "$p/icono-anterior-XXXXXXXX")
 cp -p "$p/gestor.py" "$p/nuevo.desktop" "$tmp/"
 sed "s@with_name('gestor.svg')@with_name('docs') / 'gestor.png'@" "$tmp/gestor.py" > "$tmp/actual.py"
 sed 's@/gestor.svg$@/docs/gestor.png@' "$tmp/nuevo.desktop" > "$tmp/actual.desktop"
 desktop-file-validate "$tmp/actual.desktop"
 /usr/bin/python3 -m py_compile "$tmp/actual.py"
 mkdir -p "$p/docs"
 cp docs/gestor.png "$tmp/gestor.png"
 mv -T "$tmp/gestor.png" "$p/docs/gestor.png"
 trap 'cp -p "$tmp/gestor.py" "$p/gestor.py"; cp -p "$tmp/nuevo.desktop" "$p/nuevo.desktop"; cp -p "$tmp/nuevo.desktop" "$b"' ERR
 mv -T "$tmp/actual.py" "$p/gestor.py"
 cp "$tmp/actual.desktop" "$p/nuevo.desktop"
 cp "$p/nuevo.desktop" "$b"
 trap - ERR
 echo "Icono restaurado. Copia anterior en $tmp"
 exit
fi
[[ ! -e "$p" && ! -L "$p" && ! -L "$b" ]] || { echo "Comprueba las rutas existentes $p y $b"; exit 1; }
mkdir -p "$HOME/.local/share"
tmp=$(mktemp -d "$HOME/.local/share/.gestor-XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
/usr/bin/python3 -B equipo.py "$tmp/equipo.json"
if ! /usr/bin/python3 -B -c 'import gestor;assert gestor.Adw.get_minor_version()>=3;assert gestor.DesktopAppInfo; print("GTK 4 y Libadwaita disponibles")' || ! command -v desktop-file-validate >/dev/null; then
 echo 'Revisa dependencias: sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 desktop-file-utils'
 exit 1
fi
mkdir -p "$HOME/.local/share" "$d/applications"
if [[ -n ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]]; then /usr/bin/python3 -B comprobar.py; else echo "Sin sesión gráfica. Prueba visual pendiente."; fi
if [[ -f "$b" ]]; then cp -p "$b" "$tmp/antes.desktop"; echo 'Lanzador previo guardado'; else echo 'Instalación independiente'; fi
cp equipo.py idioma.py en.json motor.py gestor.py README.md GUIA.md THIRD_PARTY_NOTICES.md LICENSE "$tmp/"
cp -R docs "$tmp/"
cat >"$tmp/nuevo.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Mantenimiento WSM
Name[en]=WSM Maintenance
Comment=Gestionar macOS Tahoe, aplicaciones y copias
Exec=/usr/bin/python3 "$p/gestor.py"
Icon=$p/docs/gestor.png
Terminal=false
Categories=System;
Keywords=macOS;Tahoe;WSM;
DESK
desktop-file-validate "$tmp/nuevo.desktop"
mv -T "$tmp" "$p"
trap - EXIT
cp "$p/nuevo.desktop" "$b"
/usr/bin/python3 -B -c 'from gestor import DesktopAppInfo;import sys; assert DesktopAppInfo.new_from_filename(sys.argv[1])' "$b"
echo "Instalado en $p"

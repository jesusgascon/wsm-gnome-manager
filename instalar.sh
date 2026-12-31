#!/bin/bash
set -euo pipefail
[[ $EUID -ne 0 ]] || { echo "Ejecuta el instalador sin sudo."; exit 1; }
umask 077
cd "$(dirname "$0")"
d="${XDG_DATA_HOME:-$HOME/.local/share}"
p="$HOME/.local/share/wsm-gtk-2.9.7"
b="$d/applications/wsm-mantenimiento-local.desktop"
if [[ ${1:-} == reactivar ]]; then
 /usr/bin/python3 -B - "$p" <<'PYCODE'
import json,sys
from pathlib import Path
from actualizaciones import ManagerUpdate,VERSION,safe_regular
p=Path(sys.argv[1])
profile=json.loads(safe_regular(p/'equipo.json'))
u=ManagerUpdate(profile,current=p)
print("Versión reactivada:",u.reactivate(Path.cwd()))
PYCODE
 exit
fi
if [[ ${1:-} == revertir ]]; then
 /usr/bin/python3 -B -c 'from archivos import mounts_at,TOKEN; from pathlib import Path; import sys; sys.exit(any(TOKEN.fullmatch(m["source"]) for m in mounts_at(Path("/proc/self/mountinfo").read_text(),Path.home()/"Mac")))' || { echo 'Desconecta los archivos de macOS desde el gestor antes de revertir.'; exit 1; }
 [[ -f "$p/nuevo.desktop" ]] || { echo 'No está instalada la versión 2.9.7'; exit 1; }
 cmp -s "$b" "$p/nuevo.desktop" || { echo 'El lanzador se ha modificado. No se sobrescribe.'; exit 1; }
 if [[ -f "$p/antes.desktop" ]]; then cp -p "$p/antes.desktop" "$b"; else rm -- "$b"; fi
 mv "$p" "$p.anterior-$(date +%s)"
 echo 'Revertida la instalación 2.9.7'
 exit
fi
if [[ -f "$p/nuevo.desktop" ]] && cmp -s "$b" "$p/nuevo.desktop"; then
 echo 'El gestor 2.9.7 ya está instalado'
 exit
fi
[[ ! -e "$p" && ! -L "$p" && ! -L "$b" ]] || { echo "Comprueba las rutas existentes $p y $b"; exit 1; }
mkdir -p "$HOME/.local/share"
tmp=$(mktemp -d "$HOME/.local/share/.gestor-XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
/usr/bin/python3 -B equipo.py "$tmp/equipo.json"
# Pin the selected root for subsequent GUI checks; do not scan a second time.
export WSM_ROOT
WSM_ROOT=$(/usr/bin/python3 -B -c 'import json,sys; print(json.load(open(sys.argv[1]))["root"])' "$tmp/equipo.json")
if ! /usr/bin/python3 -B -c 'import gestor;assert gestor.Adw.get_minor_version()>=3;assert gestor.DesktopAppInfo; print("GTK 4 y Libadwaita disponibles")' || ! command -v desktop-file-validate >/dev/null; then
 echo 'Revisa dependencias: sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 desktop-file-utils'
 exit 1
fi
mkdir -p "$HOME/.local/share" "$d/applications"
if [[ -n ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]]; then /usr/bin/python3 -B comprobar.py; else echo "Sin sesión gráfica. Prueba visual pendiente."; fi
if [[ -f "$b" ]]; then cp -p "$b" "$tmp/antes.desktop"; echo 'Lanzador previo guardado'; else echo 'Instalación independiente'; fi
cp equipo.py idioma.py en.json motor.py gestor.py archivos.py actualizaciones.py escritorio.py README.md GUIA.md SECURITY.md CHANGELOG.md THIRD_PARTY_NOTICES.md LICENSE "$tmp/"
# Reuse only public SSH pins from the same existing WSM installation.
/usr/bin/python3 -B -c 'from archivos import migrate_trust; import sys; print("Identidad SSH anterior conservada" if any(migrate_trust(old, sys.argv[1]) for old in sys.argv[2:]) else "Registra la identidad SSH desde Aplicaciones si es necesario")' "$tmp" "$HOME/.local/share/wsm-gtk-2.9.5" "$HOME/.local/share/wsm-gtk-2.9.4" "$HOME/.local/share/wsm-gtk-2.9.3" "$HOME/.local/share/wsm-gtk-2.9.2" "$HOME/.local/share/wsm-gtk-2.9.1" "$HOME/.local/share/wsm-gtk-2.9.0" "$HOME/.local/share/wsm-gtk-2.8.2" "$HOME/.local/share/wsm-gtk-2.8.1" "$HOME/.local/share/wsm-gtk-2.8.0" "$HOME/.local/share/wsm-gtk-2.5.3" "$HOME/.local/share/wsm-gtk-2.5.2" "$HOME/.local/share/wsm-gtk-2.5.1" "$HOME/.local/share/wsm-gtk-2.5.0" "$HOME/.local/share/wsm-gtk-2.4.3" "$HOME/.local/share/wsm-gtk-2.4.2" "$HOME/.local/share/wsm-gtk-2.4.1" "$HOME/.local/share/wsm-gtk-2.4.0" "$HOME/.local/share/wsm-gtk-2.3.1" "$HOME/.local/share/wsm-gtk-2.3.0"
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

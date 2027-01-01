#!/bin/bash
set -eu
# CI and standalone runs cover both translations, each with a fresh profile.
if [[ ${LANGUAGE:-} != es && ${LANGUAGE:-} != en ]]; then
    for locale in es en; do
        LANGUAGE="$locale" bash "$0"
    done
    exit 0
fi
HOME=$(mktemp -d)
export HOME XDG_CONFIG_HOME="$HOME/.config" XDG_DATA_HOME="$HOME/.local/share" GTK_A11Y=none
mkdir -p "$XDG_DATA_HOME/applications"
cat > "$HOME/check.py" <<'PY'
import os,sys
from pathlib import Path
sys.path.insert(0,os.getcwd())
import equipo
root=Path.home()
equipo.profile=lambda: dict(root=str(root))
import motor
motor.check=lambda: None
motor.catalog=lambda: []
motor.api=lambda *_: (_ for _ in ()).throw(AssertionError('Unexpected API call'))
import idioma
expected=os.getenv('LANGUAGE')
if expected in ('es','en'):
    assert idioma.active==expected, (idioma.active,expected)
print('GTK language',idioma.active,flush=True)
# PyGObject reports callback exceptions to sys.excepthook and can keep going.
errors=[]
def on_error(*args):
    errors.append(args[0])
    sys.__excepthook__(*args)
sys.excepthook=on_error
import comprobar
assert not errors, errors
(root/'passed').touch()
PY
cat > "$XDG_DATA_HOME/applications/wsm-mantenimiento-local.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=WSM test
Path=$PWD
Exec=/usr/bin/python3 "$HOME/check.py"
Icon=$PWD/docs/gestor.png
Terminal=false
EOF
desktop-file-validate "$XDG_DATA_HOME/applications/wsm-mantenimiento-local.desktop"
gtk-launch wsm-mantenimiento-local
for i in {1..100}; do
    if test -f "$HOME/passed"; then echo 'Launcher test passed'; exit 0; fi
    sleep 0.1
done
exit 1

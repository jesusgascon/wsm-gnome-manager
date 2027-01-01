# Validación, integración continua y publicación

## Entorno aislado (Ubuntu)

Ejecutar la [matriz local](../../AGENTS.md#verificaciones-antes-de-entregar) como usuario normal desde el código fuente. La [CI en Ubuntu 24.04](../../.github/workflows/checks.yml) usa un perfil temporal para GTK y simula WSM. Para preparar otro laboratorio Ubuntu, comprobar antes qué dependencias faltan y obtener autorización para instalar paquetes.

```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 build-essential \
    qemu-utils psmisc xvfb xauth dbus-x11 libgtk-3-bin desktop-file-utils
```

La prueba adicional de [Lab06](../VALIDATION.md#lab06) requiere Git, g++ con C++20 y el [ZIP original de WSM Linux](https://codeload.github.com/kekurttel/WSM/zip/f809034e9d3e8ba63b997b84457502886d0101b6) ya descargado. `experimentales.unpack` verifica la huella y aplica el parche en un directorio temporal. `tests/check-finder.sh` ejecuta las 16 combinaciones del banco C++. Si falta `node`, se omite la prueba de JavaScript sin que falle el guion. Registrar esa omisión.

## Integridad de copias en 2.9.7

Ejecutar la matriz de `AGENTS.md` en un directorio de laboratorio con GNU cp, `/proc`, `psmisc`, `qemu-img`, `qemu-io` y al menos 5 GiB más 64 MiB libres. Comprobar que `test_real_open_files`, `test_real_qcow2` y `test_real_restore_qcow2` aparecen con resultado `ok` en las cuatro series. Una omisión deja la prueba correspondiente pendiente.

`RestoreIntegrity` comprueba descriptores, bloqueos, estado del servicio, volumen y montajes, identidad de selección, cambios durante la operación, inventario, SHA-256, PID residual, permisos, espacio, errores de escritura, sincronización e intercambio. La restauración usa discos QCOW2 temporales de 4 MiB con patrones distintos, GNU cp y `renameat2` reales. Se simulan el perfil, el tipo de volumen, la API y wsmd. La prueba gráfica comprueba la selección al refrescar, verificar, añadir una copia o recuperación, cambiar su contenido, sustituirla y retirarla.

`InstallationLock` prueba la exclusión entre procesos, la liberación al terminar y el rechazo de bloqueos no verificables. Repetir el intento simultáneo de arranque y primera copia en ambos órdenes. Comprobar que el arranque por sí solo deja ausente `backups` y que la exclusión se conserva tras trasladar la carpeta.

`PendingRestore` y `RestartVM` prueban la detección compartida, los restos de 2.9.6 y un cambio de estado durante el apagado. Comprobar también en GTK los accesos indirectos, el apagado, el diagnóstico y la fase final medida. Ante fallos después del renombrado comprobar la marca `.pendiente-Anterior-*` y el bloqueo de arranque, incluso tras volver a abrir el gestor.

Antes de publicar, repetir en un laboratorio aislado de casa y después de oficina. Confirmar la selección por teclado en español e inglés, recuperar una copia anterior de prueba y contrastar la activa, el origen y `Anterior-*`. Ensayar una interrupción controlada en un entorno desechable y medir la fase de lectura final con discos de tamaño representativo. Registrar por separado cada entorno. La CI y el laboratorio Cloud no acreditan el arranque de macOS ni el comportamiento ante un corte eléctrico.

## Matriz manual de aceptación

Para cada candidata, empezar en casa y repetir en oficina con una instalación autorizada y una copia independiente ya a salvo. Con macOS y WSM apagados, confirmar el volumen, el inventario y el espacio disponible. Crear una copia con nombre propio, seleccionarla y pulsar Verificar. Contrastar las cinco entradas y ambos discos. En oficina, confirmar la conservación de ambas licencias en origen. Detenerse ante cualquier aviso. Este primer ensayo excluye restaurar la máquina activa, compactar y redimensionar.

En el laboratorio, repetir `check-gtk.sh` con `LANGUAGE=es` y `LANGUAGE=en` y comprobar el idioma que imprime. La prueba del actualizador con una versión de origen simulada solo acredita la preparación y el cambio local del lanzador. Repetir con el paquete definitivo tras su aprobación.

Registrar versión del gestor y upstream, SO, DE/Wayland/X11, tipo de FS/resolución/escalado, fecha y estado, sin IP/usuario/UUID/ruta personal. No publicar evidencia sin revisar. La tabla es una plantilla para cada revisión.

| Prueba | Casa | Oficina | Criterio |
|---|---|---|---|
| Actualizar desde la estable anterior | Pendiente | Pendiente | Solo con versión posterior aprobada, verificar hashes, pruebas, lanzador, preferencias y VM intactas |
| Favoritas y filtros | Pendiente | Pendiente | No desaparece tarjeta, cambio claro y acceso rápido persistente |
| Guardado y recursos | Pendiente | Pendiente | Perfil correcto, Guardar deshabilitado sin cambios, confirmar descarte, CPU/RAM reales tras reinicio |
| GNOME/UI escalada | Pendiente | Pendiente | 4K y ventana estrecha legibles, filtros juntos, ayuda y botones sin solape |
| Notificación de prueba | Pendiente | Pendiente | Aviso nativo y feedback, desactivar funciona |
| Compartición bidireccional | Pendiente | Pendiente | Son independientes; seis carpetas; solo lectura; busy no forzado, retry correcto |
| Reinicio en tres modos | Pendiente | Pendiente | Guardado/confirmación, apagado verificado, modo correcto |
| Lab06 | Pendiente | Pendiente | [Comprobar reinicio](../VALIDATION.md#2918--lab06), motor activo, selección tras cerrar y reabrir, fondo y resolución |
| Copia/compactación | Pendiente | Pendiente | Primero análisis no destructivo; backup válido; capacidad idéntica, disco comparado y arranque verificado |
| Reversión del gestor | Pendiente | Pendiente | Desconectar ~/Mac; volver a versión compatible y actualizar otra vez, no restaurar VM |
| Restauración completa | Solo laboratorio | Solo laboratorio | Restaurar en copia/VM descartable y verificar arranque, nunca sobre única máquina |

No es necesario probar todas las operaciones de riesgo en ambos equipos a la vez. Comenzar por acciones no destructivas y luego ejecutar pruebas de laboratorio. La versión instalada en oficina no se presume sin comprobar. Para fallos reproducibles del gestor, usar la [plantilla de incidencias](../../.github/ISSUE_TEMPLATE/bug.md).

## Procedimiento de publicación (no ejecutarlo automáticamente)

1. Partir de `main` al día y trabajar en una rama. Revisar código, pruebas, documentación y traducciones. Para una versión nueva, comprobar que coinciden `actualizaciones.py`, `instalar.sh` y las notas en ambos idiomas. Mantener `update.json` intacto durante la revisión.
2. Con autorización, publicar la rama y abrir la PR con los resultados y las omisiones. Tras integrar el código, confirmar que la CI ha pasado para el commit exacto que se ofrecerá. Revisar los registros y las pruebas manuales acordadas. Si cambia el código, repetir la validación.
3. Guardar el SHA completo en `SHA_APROBADO` y las notas revisadas en `NOTAS_ES` y `NOTAS_EN`. Ejecutar el bloque siguiente desde un checkout limpio de ese commit. `make_channel.py` calcula huellas sobre el disco local e incluye los archivos directos de `docs/`. El generador incorpora el SHA que recibe sin contrastarlo con Git.

```bash
(
    set -eu
    umask 077
    test "$(git rev-parse HEAD)" = "${SHA_APROBADO:?}"
    test -z "$(git status --porcelain --untracked-files=all)"
    tmp=$(mktemp -d)
    python3 -B make_channel.py "$SHA_APROBADO" --es "${NOTAS_ES:?}" --en "${NOTAS_EN:?}" > "$tmp/update.json"
    python3 -B - "$tmp/update.json" <<'PYTHON'
import hashlib, pathlib, subprocess, sys
from actualizaciones import manifest
data = manifest(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
for name, expected in data["files"].items():
    blob = subprocess.check_output(["git", "show", data["commit"] + ":" + name])
    if hashlib.sha256(blob).hexdigest() != expected:
        raise SystemExit("Revisar " + name)
print("Manifiesto para revisar", sys.argv[1])
PYTHON
)
```

4. Comparar el inventario con el paquete anterior y verificar que GitHub sirve el ZIP del commit aprobado. Probar ese ZIP y el manifiesto con el actualizador anterior en un perfil temporal. El bloque solo contrasta el formato y los archivos enumerados con Git local.
5. Con la autorización de publicación, llevar el JSON revisado a `update.json` en un commit separado. Verificar el canal remoto, la versión, las huellas y el SHA del código. El SHA del commit que publica el manifiesto será distinto.
6. Confirmar desde la versión previa en un equipo de pruebas que se ofrece la actualización, se abre el gestor esperado y se puede revertir sin modificar la VM. Registrar URL de CI y resultado. Crear una etiqueta o una publicación de GitHub es opcional y requiere autorización específica.

## Recuperación
Para una restauración interrumpida, mantener WSM apagado, conservar los tres estados y seguir el [procedimiento de la guía](../../GUIA.md#recuperación-de-una-restauración-interrumpida). Identificar primero el volumen y el inodo de la máquina anterior. Verificar manifiestos, hashes y ambos QCOW2 antes de cualquier intervención. Un error después del intercambio puede dejar la anterior dentro de `.restaurar-*` o ya en `Anterior-*`. No repetir la operación ni borrar temporales para desbloquear el gestor.

Si falla actualización, no cambiar launcher ni saltar pruebas; mantener versión anterior. Si hay discrepancias de identidad/mount/volumen, investigar sin forzar. Si una compactación se interrumpe, conservar el original y ruta staging que indica el gestor; no borrar ni arrancar hasta verificar ambos. Una copia de código (ZIP o Git) no recupera datos de la VM.

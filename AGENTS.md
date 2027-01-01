# Instrucciones para colaboradores y Codex — WSM GNOME Manager

## Contexto y alcance
Gestor independiente para una instalación existente de WSM Linux-port y la VM wsm-default. Python 3.12+, GTK4 y Libadwaita, Ubuntu GNOME, Bash. Español e inglés. Leer README.md, GUIA.md, SECURITY.md, CHANGELOG.md, CONTRIBUTING.md, docs/VALIDATION.md y docs/continuidad/ antes de modificar funcionalidad. La referencia vigente es el checkout Git; el traspaso de continuidad es histórico y no prevalece sobre el código o update.json actuales.

## Forma de trabajar
- Responder al mantenedor en español de España, con precisión y sin inventar comprobaciones. Explicar alcance, riesgos, pruebas realizadas y pendientes. Priorizar interfaz visual, coherente con GTK/Libadwaita, accesible con teclado, adaptable a pantallas y escalado.
- Identificar la tarea, comprobar git status y rama; no sobrescribir trabajo ajeno. Una rama por cambio. Mantener diffs pequeños, revisar regresiones, incluir traducciones en en.json y documentación. Evitar dependencias nuevas salvo justificación y aprobación.
- No instalar ni modificar WSM, macOS, sistema operativo, servicios, VM, credenciales, permisos del anfitrión o red por iniciativa propia. No usar sudo, chmod indiscriminado, eliminación forzada de montajes ni saltarse verificaciones. No publicar ramas/PR, modificar canal estable, ejecutar una instalación real o efectuar operaciones destructivas sin autorización explícita.
- Usar instalaciones de laboratorio, directorios temporales y mocks. No leer ni imprimir claves, carpetas personales, registros sensibles o manifiestos privados. Nunca subir datos privados al repositorio público. No confiar en nombres de equipo o rutas fijas.
- Tratar el servicio WSM 127.0.0.1:17421 y el SSH loopback como dependencias locales del proyecto, no como servicios a exponer. Mantener identidad SSH estricta; no aceptar cambios de huella automáticamente. Las rutas y UUID deben verificarse; no ignorar montajes ajenos.
- La escritura SFTP requiere confirmación. Las operaciones de disco necesitan VM/servicio parados, copia completa verificada, comprobación de uso y volumen, preflight, bloqueo, verificación de datos y recuperación. No forzar ni borrar la última copia. No implementar reducción de disco con qemu-img resize --shrink sin diseño y pruebas independientes de GPT/APFS.
- El macOS real y su instalación no forman parte del repo. Respetar licencias de upstream y de Apple y trabajar con instalaciones autorizadas; no redistribuir sistemas operativos ni activos ajenos.

## Verificaciones antes de entregar
Desde la raíz del código fuente, en un entorno de prueba sin privilegios, ejecuta la misma matriz que la [CI](.github/workflows/checks.yml). Fuera de GitHub Actions, `WSM_LAB_TESTS=1` habilita las pruebas de procesos locales con `cc` y puertos temporales de bucle local.

```bash
(
    set -e
    bash -n instalar.sh
    python3 -m compileall -q .
    for mask in 0000 0002 0022 0077; do
        (umask "$mask"; WSM_LAB_TESTS=1 python3 -B -m unittest -v)
    done
    env -u LANGUAGE xvfb-run -a dbus-run-session -- bash check-gtk.sh
    git diff --check
    git diff --cached --check
)
```

Comprueba ambos idiomas en GTK y el resultado de `test_real_qcow2`, `test_real_restore_qcow2` y `test_real_open_files` en cada serie. Si faltan dependencias o hay omisiones, identifica qué quedó pendiente y por qué. Consulta el [entorno de validación](docs/continuidad/VALIDACION-Y-RELEASE.md).

Si cambia el parche experimental, ejecuta además `bash tests/check-finder.sh /ruta/WSM-f809034.zip` con el ZIP original de la revisión fijada. Esta prueba C++ está fuera de la CI habitual. Comprueba si se ejecutó también el observador JavaScript con Node.js. Separa los resultados de laboratorio de las pruebas con macOS real.

## Contrato de publicación
El canal update.json apunta a un commit de código exacto, con SHA-256 por archivo. No publicar una versión anticipadamente. Versionar actualizaciones, instalador y documentación de forma coherente; usa make_channel.py únicamente sobre el checkout aprobado. Primero CI y revisión; después un commit separado para update.json, previa autorización. Verifica desde GitHub que el manifiesto apunta al SHA aprobado y el actualizador anterior puede preparar el paquete. Conserva reversión. No reescribir historial ni realizar force push. No confundas las releases/tags de GitHub con el canal estable del gestor.

## Cierre de tarea
Reportar qué cambió (archivos), qué pruebas pasaron/se omitieron, riesgos y próximos pasos. Actualizar docs/continuidad/ESTADO-Y-HOJA-DE-RUTA.md o la validación correspondiente, únicamente con hechos observados. No declarar una fecha, prueba, versión instalada o publicación que no se haya verificado.

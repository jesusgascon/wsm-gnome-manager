# Validación, integración continua y publicación

## Entorno aislado (Ubuntu)
Usar el checkout de desarrollo, no la instalación del gestor. Dependencias de CI en .github/workflows/checks.yml. Si se necesitan instalar en un host local, pedir autorización y revisar el comando antes de usar apt:
```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1     qemu-utils psmisc xvfb xauth dbus-x11 libgtk-3-bin desktop-file-utils
```
Ejecutar como usuario normal las pruebas descritas en AGENTS.md. CI usa Ubuntu 24.04 y no requiere WSM real. Para macOS→Ubuntu pueden requerirse rclone/fuse3/openssh-client (ver guía). Las pruebas GTK usan entorno HOME temporal, no el lanzador real.

## Integridad de copias en 2.9.7

Ejecutar la matriz de `AGENTS.md` en un directorio de laboratorio con GNU cp, `/proc`, `psmisc`, `qemu-img`, `qemu-io` y al menos 5 GiB más 64 MiB libres. En la instancia Cloud de este proyecto activar `source /workspace/.wsm-lab/activate` en cada shell. Comprobar que `test_real_open_files`, `test_real_qcow2` y `test_real_restore_qcow2` aparecen con resultado `ok` en las cuatro series. Una omisión deja la prueba correspondiente pendiente.

`RestoreIntegrity` comprueba descriptores, bloqueos, estado del servicio, volumen y montajes, identidad de selección, cambios durante la operación, inventario, SHA-256, PID residual, permisos, espacio, errores de escritura, sincronización e intercambio. La restauración usa discos QCOW2 temporales de 4 MiB con patrones distintos, GNU cp y `renameat2` reales. Se simulan el perfil, el tipo de volumen, la API y wsmd. La prueba gráfica comprueba la selección al refrescar, verificar, añadir una copia o recuperación, cambiar su contenido, sustituirla y retirarla.

`InstallationLock` prueba la exclusión entre procesos, la liberación al terminar y el rechazo de bloqueos no verificables. Repetir el intento simultáneo de arranque y primera copia en ambos órdenes. Comprobar que el arranque por sí solo deja ausente `backups` y que la exclusión se conserva tras trasladar la carpeta.

`PendingRestore` y `RestartVM` prueban la detección compartida, los restos de 2.9.6 y un cambio de estado durante el apagado. Comprobar también en GTK los accesos indirectos, el apagado, el diagnóstico y la fase final medida. Ante fallos después del renombrado comprobar la marca `.pendiente-Anterior-*` y el bloqueo de arranque, incluso tras volver a abrir el gestor.

Antes de publicar, repetir en un laboratorio aislado de casa y después de oficina. Confirmar la selección por teclado en español e inglés, recuperar una copia anterior de prueba y contrastar la activa, el origen y `Anterior-*`. Ensayar una interrupción controlada en un entorno desechable y medir la fase de lectura final con discos de tamaño representativo. Registrar por separado cada entorno. La CI y el laboratorio Cloud no acreditan el arranque de macOS ni el comportamiento ante un corte eléctrico.

## Matriz manual de aceptación
Para la versión 2.9.8, empezar en casa y repetir en oficina con una instalación autorizada y una copia independiente ya a salvo. Con macOS y WSM apagados, confirmar el volumen, el inventario y el espacio disponible. Crear una copia con nombre propio, seleccionarla y pulsar Verificar. Contrastar las cinco entradas y ambos discos. En oficina, confirmar la conservación de ambas licencias en origen. Detenerse ante cualquier aviso. Este primer ensayo excluye restaurar la máquina activa, compactar y redimensionar.

En el laboratorio, repetir `check-gtk.sh` con `LANGUAGE=es` y `LANGUAGE=en` y comprobar el idioma que imprime. La candidata mantiene la versión publicada. La prueba del actualizador con una versión de origen simulada solo acredita la preparación y el cambio local del lanzador. Repetir con el paquete definitivo cuando se autorice su versión.

Registrar versión del gestor y upstream, SO, DE/Wayland/X11, tipo de FS/resolución/escalado, fecha y estado, sin IP/usuario/UUID/ruta personal. No publicar evidencia sin revisar.
| Prueba | Casa | Oficina | Criterio |
|---|---|---|---|
| Comprobar el salto desde 2.9.7 | Pendiente | Pendiente | Solo con versión posterior aprobada, verificar hashes, pruebas, lanzador, preferencias y VM intactas |
| Favoritas y filtros | Pendiente | Pendiente | No desaparece tarjeta, cambio claro y acceso rápido persistente |
| Guardado y recursos | Pendiente | Pendiente | Perfil correcto, Guardar deshabilitado sin cambios, confirmar descarte, CPU/RAM reales tras reinicio |
| GNOME/UI escalada | Pendiente | Pendiente | 4K y ventana estrecha legibles, filtros juntos, ayuda y botones sin solape |
| Notificación de prueba | Pendiente | Pendiente | Aviso nativo y feedback, desactivar funciona |
| Compartición bidireccional | Pendiente | Pendiente | Son independientes; seis carpetas; solo lectura; busy no forzado, retry correcto |
| Reinicio en tres modos | Pendiente | Pendiente | Guardado/confirmación, apagado verificado, modo correcto |
| Copia/compactación | Pendiente | Pendiente | Primero análisis no destructivo; backup válido; capacidad idéntica, disco comparado y arranque verificado |
| Reversión del gestor | Pendiente | Pendiente | Desconectar ~/Mac; volver a versión compatible y actualizar otra vez, no restaurar VM |
| Restauración completa | Solo laboratorio | Solo laboratorio | Restaurar en copia/VM descartable y verificar arranque, nunca sobre única máquina |

No es necesario probar todas las operaciones de riesgo en ambos equipos a la vez. Comenzar por acciones no destructivas y luego ejecutar pruebas de laboratorio. La versión instalada en oficina no se presume sin comprobar. Para incidencias usar Issue template.

## Procedimiento de publicación (no ejecutarlo automáticamente)
1. Actualizar main local con git pull --ff-only y crear rama por tarea. Revisar cambios, pruebas, docs y traducciones. Abrir PR con evidencia.
2. Aprobar código, asignar versión consistente en actualizaciones.py, instalar.sh y los documentos que la mencionen. No alterar mediante edición manual una versión ya aprobada. 
3. Pasar CI para el commit candidato y comprobar logs, incluyendo test_real_qcow2 de cambios en disco. Si falla, reparar código y volver a probar. Acordar qué validación real hace falta antes del canal estable.
4. Capturar SHA completo exacto del commit de código, checkout limpio de ese commit. Generar en archivo temporal: 
```bash
python3 -B make_channel.py "$SHA_APROBADO" --es 'Notas revisadas en español' --en 'Reviewed English notes' > /tmp/wsm-update-aprobado.json
```
Verificar con manifest de actualizaciones.py, paquetes/archivos y SHA-256, compatibilidad del actualizador anterior, y que GitHub efectivamente contiene los blobs. Evitar referencias a main sin pin. Revisar diffs. Solo tras aprobación copiar ese JSON a update.json, en un commit separado, sin tocar otros archivos. Verificar que el canal remoto apunta al SHA aprobado (no al commit del manifiesto), versión correcta y hash por archivo.
5. Confirmar desde la versión previa en un host de pruebas: disponible, instalación visual y restart del gestor. Confirmar rollback controlado, sin modificación VM. Registrar URL de CI y resultado.
6. Opcional con autorización: tag/release GitHub con notas y enlace al código aprobado. No afirmar que existe un tag o release independiente si no se ha creado; update.json gobierna el canal de la aplicación.

## Recuperación
Para una restauración interrumpida, mantener WSM apagado, conservar los tres estados y seguir el [procedimiento de la guía](../../GUIA.md#recuperación-de-una-restauración-interrumpida). Identificar primero el volumen y el inodo de la máquina anterior. Verificar manifiestos, hashes y ambos QCOW2 antes de cualquier intervención. Un error después del intercambio puede dejar la anterior dentro de `.restaurar-*` o ya en `Anterior-*`. No repetir la operación ni borrar temporales para desbloquear el gestor.

Si falla actualización, no cambiar launcher ni saltar pruebas; mantener versión anterior. Si hay discrepancias de identidad/mount/volumen, investigar sin forzar. Si una compactación se interrumpe, conservar el original y ruta staging que indica el gestor; no borrar ni arrancar hasta verificar ambos. Una copia de código (ZIP o Git) no recupera datos de la VM.

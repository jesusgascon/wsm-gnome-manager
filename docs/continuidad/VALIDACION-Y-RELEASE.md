# Validación, integración continua y publicación

## Entorno aislado (Ubuntu)
Usar el checkout de desarrollo, no la instalación del gestor. Dependencias de CI en .github/workflows/checks.yml. Si se necesitan instalar en un host local, pedir autorización y revisar el comando antes de usar apt:
```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1     qemu-utils psmisc xvfb xauth dbus-x11 libgtk-3-bin desktop-file-utils
```
Ejecutar como usuario normal las pruebas descritas en AGENTS.md. CI usa Ubuntu 24.04 y no requiere WSM real. Para macOS→Ubuntu pueden requerirse rclone/fuse3/openssh-client (ver guía). Las pruebas GTK usan entorno HOME temporal, no el lanzador real.

## Matriz manual de aceptación
Registrar versión del gestor y upstream, SO, DE/Wayland/X11, tipo de FS/resolución/escalado, fecha y estado, sin IP/usuario/UUID/ruta personal. No publicar evidencia sin revisar.
| Prueba | Casa | Oficina | Criterio |
|---|---|---|---|
| Actualizar desde 2.8.2 | Pendiente | Pendiente si instalada 2.8.2; comprobar versión | Se ofrece 2.9.0, hash y tests OK, launcher actualizado, preferencias y VM intactas |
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
Si falla actualización, no cambiar launcher ni saltar pruebas; mantener versión anterior. Si hay discrepancias de identidad/mount/volumen, investigar sin forzar. Si una compactación se interrumpe, conservar el original y ruta staging que indica el gestor; no borrar ni arrancar hasta verificar ambos. Una copia de código (ZIP o Git) no recupera datos de la VM.

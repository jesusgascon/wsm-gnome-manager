# Estado y hoja de ruta
Corte: 2026-12-30. Revisar update.json y git log antes de utilizar este documento como estado vigente.

## Referencia y evidencia
- Código 2.9.0: 9775beec6c79159760ddfc67deb5d17101384d92.
- Canal estable: b3abd2c1d249b28e630a9f28b70030bfe4cf79f6.
- CI: https://github.com/jesusgascon/wsm-gnome-manager/actions/runs/52807197671. 131 tests por configuración (0000, 0002, 0022, 0077), test_real_qcow2 OK en las cuatro, comprobación GTK/launcher OK. El actualizador 2.8.2 aceptó un ZIP preparado con los 35 archivos del manifiesto. El canal fue verificado tras publicarlo. No se ha modificado la VM real durante estas pruebas.
- Capturas de documentación: históricas (mayoritariamente 2.5.1; no presentarlas como 2.9.0).

## Estado funcional por área
| Área | Estado | Pendiente |
|---|---|---|
| Detección WSM y perfiles por volumen | Implementado; detección de disco externo e instalación en dos Ubuntu confirmadas anteriormente | Repetir 2.9.0 en ambos equipos |
| Catálogo y favoritos | Implementado; 4K y acceso rápido comprobados en 2.8.x | Repetir filtro/estrella y persistencia |
| Modos VM y reinicio | Implementado; reinicio con pruebas simuladas | Confirmar tres modos y cambio tras guardar recursos |
| CPU/RAM y perfil | Implementado; persistencia y estado dirty corregidos 2.9.0 | Comprobar límites y reinicio en ambos hosts |
| Notificaciones | Prueba manual confirmada 2.8.1 | Confirmar no duplicados y grupos de operación |
| Ubuntu→macOS | Confirmado previamente | Prueba independiente activación/desactivación |
| macOS→Ubuntu | Seis carpetas legibles confirmadas previamente | Probar montar/desmontar y fallo ocupado |
| Asistente compartición | Implementado con pruebas | Validación de escenarios reales sin modificar claves |
| Copias y borrado | Eliminación legacy real confirmada 2.5.3 | Restauración planificada solo en laboratorio |
| QCOW2 compaction | Implementado y comprobado en laboratorio 2.9.0 | Análisis y compactación real con copia independiente |
| Actualizaciones/reversión | Actualización integrada comprobada 2.5.x y 2.8.x; reversión probada en tests | Confirmar 2.8.2→2.9.0 y reversión controlada |
| Ayuda y acerca de | Implementado 2.8.2 | Actualizar capturas e instrucciones para 2.9.0 |
| Fondo macOS | Causa identificada en upstream; no corregido | Investigar protocolo de modo y preservación de wallpaper |
| Capacidad virtual | No implementado | Ampliación segura, luego estudiar reducción |

## Prioridades propuestas (no compromisos de versión)
P0 — estabilizar 2.9.0 (antes de añadir operaciones de disco): resolver fallos reales de actualización, perfiles y montaje; capturar evidencia de pruebas; verificar que la compactación real no altera capacidad o datos. Prohibido probar con única copia de seguridad.

P1 — deuda técnica y seguridad: revisar estados de servicio/VM, recuperación de .compactando-* y apagados interrumpidos, bloqueo de operaciones simultáneas, comportamiento de update/rollback, concurrencia externa y compatibilidad de rutas. Crear incidencias concretas para resultados reproducibles, no reescribir todo el gestor. Actualizar capturas recortadas y redactadas, ayuda y README de cada versión.

P2 — capacidad virtual (candidata futura 2.10.0, no asignar versión hasta aprobar): asistente de ampliación con preflight, identificar topología GPT/APFS, volumen destino, snapshot/dependencias, capacidad/espacio de respaldo, seguridad de cambios y recuperación. Validar primero en imagen desechable y VM de laboratorio. Separar ampliación de QCOW2 de ampliación APFS; informar si primera fase completada y segunda pendiente. Por defecto, no modificar discos dependientes, cifrados o particiones desconocidas.

P3 — fondo y experiencia de escritorio: revisar releases/commits upstream WSM y reims-vgpu. El script reporter de WSM crea backdrop.png y lo asigna a través de NSWorkspace; investigar restauración respetando fondos dinámicos, pantallas y escritorios virtuales. Proponer issue o patch upstream después de reproducir y con autorización. No modificar la base de datos de fondos del invitado ni desactivar mecanismos de seguridad GNOME. Considerar indicador de modo confirmado, UI responsiva, accesibilidad y traducciones.

P4 — reducción de disco: independiente de compactación y ampliación. Debe estar tras pruebas de backup/restore y librerías/herramientas APFS. GPT y APFS se deben reducir antes de la capacidad QCOW2, con límites exactos validados. Si no se puede garantizar, mantenerla como no soportada. Nunca automatizar qemu-img resize --shrink sobre una VM desconocida.

## Incidencias históricas útiles
- 2.4.0: Desktop/Documents/Downloads mostraban Operation not permitted vía SFTP, mientras Movies/Music/Pictures funcionaban. El acceso a las seis carpetas se confirmó tras autorizar el acceso remoto en los ajustes de privacidad de macOS. El gestor no debe conceder Full Disk Access; es decisión explícita del usuario y afecta a usuarios remotos autorizados.
- 2.4.0: dos pruebas de confianza SSH y migración fallaron al instalar. Se corrigieron posteriormente; no regresar a aceptar claves desconocidas. La identidad debe estar asociada al perfil y verificada por SSH.
- 2.4.1: el montaje aparecía conectado aunque el lanzador informaba timeout; problema de espera/control de proceso. La solución posterior verifica el estado real del montaje y conserva timeouts acotados, sin ocultar fallos genuinos.
- 2.4.2/2.4.3: desmontaje ocupado por Nautilus, procesos o terminales. Mostrar diagnóstico/Reintentar; si falta entrada mtab consultar mountinfo. No forzar ni usar lazy unmount automático.
- 2.5.1: GTK Widget.show/hide deprecados; se reemplazaron por set_visible. No reintroducir APIs deprecadas.
- 2.5.2/2.5.3: la copia legacy incluía config/, kernel.txt, version-wsm.txt, SHA256SUMS y wsm-default/. Se aceptó esa disposición concreta tras verificarla; no confundir con copia GNOME de escritorio.
- 2.8.0: al marcar estrella la tarjeta podía desaparecer hasta alternar filtro. La 2.8.1 actualiza en sitio favoritos y resumen.
- 2.8.1/2.8.2: dos vistas ambiguas, indicadores de actualización, ayuda, switch de montaje, perfiles y reinicio. Modos de permisos independientes. GNOME Wayland puede pedir inhibir atajos a reims-vgpu; el usuario conserva la decisión, Super+Escape restaura atajos según el aviso.
- 2.8.2→2.9.0: guardar perfil máximo etiquetaba Personalizado; se persiste la selección cuando coincide con CPU/RAM y se detectan cambios pendientes. Filtro de servicios quedaba en extremo derecho a 4K; se agruparon los controles en FlowBox.

## Actualización del estado
Al cerrar una tarea, escribir fecha, rama/commit, decisión, prueba y resultado (incluidas limitaciones), y pendiente siguiente. No duplicar el changelog: vincularlo. Si pasa CI pero no hay prueba real, etiquetar CI OK / prueba real pendiente.

## Revisión del 30/12/2026 — candidato local no publicado

- Base estable verificada leyendo el canal en GitHub: 2.9.0, commit de código `9775beec6c79159760ddfc67deb5d17101384d92`. La referencia main consultada `8bc7a7c967e28a8ec7ff47e125da11d807d53374` añade únicamente instrucciones y documentación de continuidad respecto del canal. El acceso Git directo falló por certificado TLS; se usó la copia local cuyos 35 archivos coinciden con los hashes del canal y se preparó la rama local `fix/backup-feedback-help`, sin afirmar un checkout remoto ni desactivar TLS.
- Evidencia real aportada por Jesús (casa): creó copia previa, restauró y pudo iniciar macOS; se generó `Anterior-*` según diseño. Compactación: 128 GiB virtuales, 28,31 GiB asignados antes/después, 0 GiB recuperados, original conservado. No se verificaron de forma independiente los hashes ni los logs de su equipo, ni se ha probado el equipo de oficina.
- Candidato: ubicación de VM y disco explícita, tipo de copia, confirmación origen/destino, progreso medido por fase y duración, resultado de compactación ampliado, navegación agrupada, ayuda local GTK con imágenes empaquetadas. El procesamiento externo de Markdown se sustituye por texto local con imágenes y enlace explícito a GitHub.
- Pruebas: 136 casos descubiertos por cada umask (0000, 0002, 0022, 0077); 135 correctos y un omitido (test_real_qcow2, sin qemu-utils). Incluye restauración sobre archivos de laboratorio, análisis de salida y timeout de proceso. bash -n, compileall y diff --check correctos. GTK/Libadwaita/Xvfb no disponibles aquí: smoke gráfico no ejecutado. CI y validación macOS real del candidato pendientes.
- Incidencia gráfica: el modo apps de upstream recorta imágenes VNC/screendump mediante proporciones framebuffer/NSScreen en window_streamer.cpp; diferencia con escritorio confirmado en código. Hipótesis de desincronización de geometría, sin reproducir. Volver a resolución conocida, apagado completo y probar arranque upstream directo, recoger resolución/escalado y revisión. No parchear upstream ni cambiar resolución sin consentimiento.
- Pendiente: aplicar el parche a una rama del checkout oficial, ejecutar CI completa y comprobar ambos idiomas, sidebar y visor de ayuda a escala normal/4K, progreso QEMU real en imagen de laboratorio y fallo de modo apps en la instalación de casa. Mantener el canal estable sin cambios hasta aprobación.

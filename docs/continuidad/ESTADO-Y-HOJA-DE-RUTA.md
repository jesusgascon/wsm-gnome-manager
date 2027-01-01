# Estado y hoja de ruta

## Referencia del 1 de enero de 2027 · 2.9.18

El [manifiesto publicado](https://github.com/jesusgascon/wsm-gnome-manager/blob/d82d06fe31e63f84cb2fb974011ccaace835d154/update.json) identifica el [código 44cc708](https://github.com/jesusgascon/wsm-gnome-manager/commit/44cc708c4883881185245180a39f5b7c47958322), con 39 archivos verificados y 27 instalables. Pasaron la [CI del código](https://github.com/jesusgascon/wsm-gnome-manager/actions/runs/53172492167) y la [del manifiesto](https://github.com/jesusgascon/wsm-gnome-manager/actions/runs/53172763363). Para identificar la versión ofrecida en otro momento, consultar [update.json](../../update.json). Una revisión posterior de la documentación en `main` no modifica el paquete aprobado.

Se reutiliza Lab06 de 2.9.17. Queda por [comprobar en 2.9.18](../VALIDATION.md#2918--lab06) la selección tras detener el servicio y el primer reinicio a pantalla completa. Comparar motor activo, fondo y resolución en cada equipo. Guardar la selección solo preselecciona los interruptores.

## Incidencias comunicadas a WSM Linux

El mantenedor realizó las pruebas físicas con compilaciones experimentales en un equipo Ubuntu GNOME Wayland. No hubo una comparación controlada con WSM sin modificar.

| Informe | Observación en el equipo | Propuesta independiente |
|---|---|---|
| [#2 · Duplicación y foco de Finder](https://github.com/kekurttel/WSM/issues/2) | Lab03 ocultó la copia. Con Lab04 se pudieron usar tres ventanas por separado. | [Finder y foco](https://github.com/jesusgascon/wsm-gnome-manager/blob/9c79e49a3893cfb186e4e14344c359f0f8c43318/docs/evidence/finder-linux/standalone/README.md) |
| [#3 · Recorte al cambiar a 4K](https://github.com/kekurttel/WSM/issues/3) | Al pasar de 3360 × 1890 a 3840 × 2160, Lab04 recortó la imagen. Se vio completa con Lab05, geometría y Finder activos, sin RFB. | [Geometría](https://github.com/jesusgascon/wsm-gnome-manager/blob/828471999fc0dcb11b1129af1848c1139f726d2f/docs/evidence/linux-display/standalone/README.md) |
| [#4 · Sustitución del fondo](https://github.com/kekurttel/WSM/issues/4) | Con Lab06 y las cuatro opciones el fondo seguía visible a los 21 minutos. En una transición anterior cambiaron fondo y resolución sin poder confirmar el motor activo. | [Fondo](https://github.com/jesusgascon/wsm-gnome-manager/blob/99f0aa9951d780a6784ecf978096548697bf382b/docs/evidence/linux-wallpaper/README.md) |

Cada propuesta se prueba por separado sobre [WSM Linux f809034](https://github.com/kekurttel/WSM/tree/f809034e9d3e8ba63b997b84457502886d0101b6), sin el gestor ni los otros parches. Esas variantes solo se han probado en laboratorio con componentes simulados. Las ramas `evidence/*` conservan código, instrucciones y resultados enlazados desde las incidencias. No forman parte del canal estable.

## Historial de decisiones y pruebas

Las entradas siguientes reflejan cada revisión en su fecha, incluidas las tareas entonces pendientes y las bases de desarrollo de cada candidata. Para conocer el comportamiento actual, consultar la [arquitectura](ARQUITECTURA-Y-DECISIONES.md) y los [cambios por versión](../cambios-es.md).

## 2.9.9 · interfaz adaptable y compatibilidad

Base cd52968. El manifiesto se publica en un commit independiente. El gestor consulta capacidades sin parchear WSM ni Reims. Se contrastó Linux-port f809034 con su Reims fijado en 6f5b0c8. El código de Reims de la rama principal puede diferir. El campo running del servicio solo indica PID. No usarlo para afirmar que macOS está listo. El diálogo de compatibilidad distingue metadatos de fuentes, bibliotecas y API.

Se mantienen el bloqueo de la instalación, la validación de la selección antes de operar, los cinco archivos restaurables y la conservación del original ante intercambios inciertos. Los informes de permisos de montaje divergentes deben permitir desconectar. Si se interrumpe una migración SSH, conserva la identidad registrada y revisa ambos perfiles.

Pendiente en casa y oficina: comprobar la actualización y reversión en GNOME, USB, SSH, suspensión y la creación y verificación de una copia. Quedan fuera el redimensionamiento de discos, el cambio de fondo del invitado y los controladores USB. Véase [validación](../VALIDATION.md).


## 2.9.8 · compactación y compatibilidad de copias

La información recibida de oficina indica que se instaló 2.9.7 mediante Actualizar y se ofreció volver a 2.9.6. No consta que se ejecutara esa reversión. La versión parte de `da0c6e2`. El canal se actualiza en un commit independiente.

El inventario comunicado de ext4 incluye dos licencias OVMF regulares. Se reprodujo el rechazo de la primera en laboratorio. Se aceptan ambos nombres exactos como auxiliares y se mantienen las cinco entradas verificadas. Se corrigieron también la sustitución del disco temporal tras la comparación, la conservación del original en un intercambio incierto, el bloqueo ante compactaciones pendientes y la sincronización de ambos padres al mover copias.

Seguir la [matriz de aceptación](VALIDACION-Y-RELEASE.md#matriz-manual-de-aceptación). En casa y oficina, empezar por crear y verificar una copia independiente. Pendientes la integración con la versión instalada de WSM, Finder, el alta de aplicaciones, el cierre con ajustes pendientes, la compartición, la accesibilidad y la reversión real. Mantener aplazado el redimensionamiento.

## 2.9.7 · integridad de las copias

Base auditada `d755b1c`. El canal se actualiza en un commit independiente. Se han implementado comprobaciones de uso y montaje (A1), identidad y revalidación antes del intercambio (A2), inventario restaurable (A3), bloqueo de arranques con restauración pendiente (A4), exclusión entre arranque y mantenimiento desde la primera copia (A5), selección explícita en GTK (M1), aislamiento de la umask (M2) y conservación de la máquina anterior ante interrupciones (M8). Consultar la [arquitectura](ARQUITECTURA-Y-DECISIONES.md) y el [procedimiento de recuperación](../../GUIA.md#recuperación-de-una-restauración-interrumpida).

En Codex Cloud pasaron 194 pruebas por máscara con las cuatro umask, sin omisiones, incluidas las imágenes QCOW2 desechables y los descriptores reales. También pasaron las seis pestañas GTK y el lanzador temporal en español e inglés. Se restauraron una copia y un `Anterior-*` generados con 2.9.6 en laboratorio. Se reprodujeron interrupciones antes y después del intercambio y después del renombrado. En los tres casos quedaron bloqueados el arranque y el mantenimiento. La [validación](../VALIDATION.md) distingue estas pruebas de las realizadas en equipos físicos.

Revisión 3 de la PR #8 comprobada en Ubuntu 24.04 mediante GitHub Actions (52951924612 y 52952325862). El mantenedor autorizó publicar antes de la validación física. Pendiente probar la actualización desde 2.9.6, la reversión y la integración en casa y oficina. Confirmar el inventario real de WSM apagado, tiempos de lectura y bloqueo en el sistema de archivos de destino con datos desechables. Mantener aparte M3 a M7, las mejoras de baja prioridad y cualquier cambio de capacidad de disco.

## 2.9.6 · Arranque y USB
El mantenedor confirmó el arranque en la oficina con 2.9.5 y Linux 7.3 tras el rechazo de Linux 7.0 por Reims vGPU. El panel de progreso se comprobó visualmente en casa. Validar 2.9.6 en ambos equipos. Pendientes las pruebas con USB físico, permisos, devolución a Linux y compatibilidad del invitado.

## 2.9.5 · Panel de progreso
Tarjeta común de operaciones con fase, porcentaje medido, tiempo transcurrido total y estimación restante de la fase. Animación y Sin estimación cuando no hay datos suficientes. La prueba GTK cubre el ciclo de tarea y las transiciones entre porcentajes y fases indeterminadas. Pendiente comprobar la apariencia en ambos equipos.

## 2.9.4 · Modo de arranque
- Código aprobado: 9a18a778f0469d62f4d4e9e3a13dd3a7fc2182bf.
- CI: https://github.com/jesusgascon/wsm-gnome-manager/actions/runs/52861204228. 139 tests por umask, QCOW2 de laboratorio y GTK/launcher correctos. Canal verificado y paquete simulado aceptado por 2.9.3.

Resumen agrupa los tres botones bajo el título Modo de arranque. La traducción existente se mantiene y la prueba GTK comprueba la estructura. Pendiente comprobar la disposición en casa y oficina.

## 2.9.3 · Directorio de copias
- Código aprobado: 7b4d4b3e5cd1db60ca4f6342df112d2d6dc4e748.
- CI: https://github.com/jesusgascon/wsm-gnome-manager/actions/runs/52860380101. 139 tests por umask, QCOW2 de laboratorio y GTK/launcher correctos. Canal verificado y paquete simulado aceptado por 2.9.2.

Resumen distingue el arranque solicitado del modo detectado. Pendiente comprobar los tres modos en WSM real.

Movimiento con renameat2 sin reemplazo, bloqueo y preferencia por perfil (copias-escritorio-*.json). Se comprueba el inodo para recuperar la ubicación si se interrumpe el traslado. No mover la VM ni su disco. Pendiente en casa y oficina probar el selector, reiniciar, verificar y volver a la raíz antes de una reversión del gestor.

## Referencia y evidencia de 2.9.0
- Código 2.9.0: 9775beec6c79159760ddfc67deb5d17101384d92.
- Canal estable: b3abd2c1d249b28e630a9f28b70030bfe4cf79f6.
- CI: https://github.com/jesusgascon/wsm-gnome-manager/actions/runs/52807197671. 131 tests por configuración (0000, 0002, 0022, 0077), test_real_qcow2 OK en las cuatro, comprobación GTK/launcher OK. El actualizador 2.8.2 aceptó un ZIP preparado con los 35 archivos del manifiesto. El canal fue verificado tras publicarlo. No se ha modificado la VM real durante estas pruebas.
- Capturas de documentación: históricas (mayoritariamente 2.5.1; no presentarlas como 2.9.0).

## Estado funcional por área

Situación de partida en 2.9.0.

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

Lista histórica de 2.9.0. Consultar el historial posterior antes de retomar una tarea.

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

## 2.9.1 — PR #2

El mantenedor confirmó en 2.9.0 restauración y arranque posterior en casa. Compactación sin ahorro con el original conservado. La revisión inicial del PR pasó [CI #35](https://github.com/jesusgascon/wsm-gnome-manager/actions/runs/52856806946) con 136 pruebas por umask, QCOW2 desechable y GTK. Probar la actualización desde 2.9.0 en casa y oficina.

El [port Linux](https://github.com/kekurttel/WSM/tree/linux-port) documenta zonas ocultas en blanco. Traer la ventana al frente y distinguirlas de un fallo general de recorte. Las incidencias [188](https://github.com/mxhm11cr/WSM/issues/188) y [248](https://github.com/mxhm11cr/WSM/issues/248) del proyecto original no acreditan una solución en Linux. Comparar resolución inicial y alta, escalado GNOME constante y arranque directo de WSM. La selección de 1080p solo prepara el ajuste de WSM. No modifica las preferencias internas de macOS. Pendiente reproducción real.

## 31/12/2026 · fix/active-location-rows

Resumen y Copias usan filas Adw.ActionRow para las tres rutas. Subtítulo de una línea, ruta completa al pasar el puntero y copia al portapapeles. La fila del disco solo copia la ruta. La copia seleccionada tiene su propia fila y acciones. Pendiente comprobar el aspecto en Ubuntu con rutas largas y escalado 4K.

## Revisión local posterior a 2.9.9

En casa se observó una solicitud en ventana de 2 min 11 s con el resumen anterior aún visible. Falta identificar la fase que consumió ese tiempo. Durante el arranque se consultan en segundo plano el PID de QEMU, vm/status y stream/status. Una transmisión activa no demuestra que macOS haya iniciado sesión. Revisar la interfaz al cambiar de modo y al recibir respuestas tardías.

Probar el controlador Bluetooth Apple 05ac:828d sin cederlo a la VM, la explicación de copias excluidas, la nota de X11 y el lector de ayuda en ambos idiomas. El historial local en español es un resumen en docs/cambios-es.md. Actualizarlo junto al historial en inglés. No se han cambiado permisos del equipo ni el canal estable.

En casa se recuperaron Finder y Calculadora tras configurar 1920×1080, salir del escritorio completo y volver a modo apps. Las siete muestras de watching=true son posteriores. Mantener 1080p como referencia y comparar modos sin variar la escala de GNOME. Solo con autorización específica, comparar después otras resoluciones. No usar la X del escritorio GPU.

Trabajo local sobre 26ab401, sin cambiar la versión ni el canal. Con el streamer de f809034 y datos sintéticos se reprodujeron recortes desviados y coordenadas de puntero erróneas al inyectar dimensiones antiguas. También se observó una solicitud incremental tras vaciar el framebuffer por DesktopSize. Falta observar esas condiciones durante un fallo físico. El gestor ofrece una consulta de solo lectura y una guía manual. Solo el usuario confirma la imagen. Se comprueba el modo al terminar la orden y se conserva la exclusión si el script supera la espera. Pendientes las pruebas en GNOME Wayland, el reinicio ordenado y la comprobación de Bluetooth sin cesión en casa y oficina.

### Revisión de configuración concurrente

En una API simulada se reprodujo la pérdida de otra edición entre la última lectura y la reversión. Se elimina la escritura compensatoria de CPU y RAM. El gestor bloquea la instalación entre instancias cooperantes, comprueba los valores antes de escribir y tras el guardado y distingue un resultado parcial de otro sin confirmar. El aviso muestra los valores anteriores, solicitados y leídos, permite recargar y exige confirmar la corrección manual. No hay reinicio automático.

En WSM Linux-port `f809034`, `src/wsm-runtime/src/wsmd.cpp` (2357–2407) ofrece lecturas y escrituras separadas sin versión condicional. Un cliente externo aún puede escribir entre la última consulta y el POST inicial, o entre dos consultas. Sería útil que upstream ofreciera una revisión común y una transacción condicional de CPU, memoria y pantalla. Ante conflicto debería rechazar la escritura completa y devolver el estado vigente. Evitar la edición simultánea.

En laboratorio se reprodujeron cambios durante la reversión del lanzador, la retirada de accesos, la edición de preferencias, el desmontaje y el mantenimiento de copias. Se revalidan los archivos y se conservan los resultados dudosos para revisión manual. Si quedan rutas `.wsm-launcher-*`, `.eliminando-*`, `.compactando-*` o `.restaurar-*`, mantenerlas y comprobar las identidades y el estado de la operación antes de intervenir. Los bloqueos del gestor no coordinan los programas externos. Pendientes las pruebas en casa y oficina con GNOME Wayland y sistemas de archivos reales.

### Revisión de la primera instalación de 2.9.10

Sin lanzador previo, el gestor mantiene abierto el archivo preparado hasta terminar la comprobación para evitar que se reutilice su inodo. Verifica los bytes a través del descriptor y vuelve a comprobar la identidad de la ruta y la fecha de cambio del inodo tras la lectura, antes y después de publicar con RENAME_NOREPLACE. Si no coinciden, interrumpe la instalación y muestra la ruta. Conserva el archivo para inspección. No abras el acceso hasta verificarlo. Esta comprobación no impide ediciones posteriores.

## Preparación de 2.9.10

Base 26ab401 y revisión 3 verificada. Se actualizan el instalador, la versión, las guías y ambos historiales. El manifiesto se publica por separado tras la CI. Pendiente comprobar la actualización y reversión en casa y oficina, el arranque en ventana y Finder en GNOME Wayland. Los prototipos gráficos para WSM Linux-port siguen fuera del gestor.

## 2.9.11 · Experimentales

Motor opcional bajo ~/.local/share/wsm-experiments/f809034-lab02/motor. La preparación comprueba el ZIP por SHA-256 y modifica solo fuentes temporales. El servicio alternativo omite el arranque automático y la reanudación del instalador. Comparte puerto y perfil con WSM. La selección dura una sesión del servicio. Comprobar la identidad del proceso tras cambiar de modo. El gestor usa pidfd para cerrar solo el motor identificado con el invitado detenido. Evitar clientes concurrentes ajenos al bloqueo.

Ejecutar WSM_LAB_TESTS=1 python3 -B -m unittest test_experimentales para las pruebas de procesos temporales con cc y puerto efímero. Pendientes compilación completa, geometría real de NSScreen, transporte RFB y pruebas de Finder en casa y oficina. No dar por resuelto el fallo de Wayland.

## 2.9.12 · Pruebas guiadas

La página consulta el estado en segundo plano y separa selección y servicio efectivo. Solo consulta el motor en Resumen. La preparación y la activación repiten sus comprobaciones con bloqueo. La existencia de una copia seleccionable no acredita su integridad. El gestor la verifica al activar. Los resultados voluntarios conservan tres bytes por combinación en la carpeta privada del laboratorio. El botón Retirar mueve solo la carpeta motor verificada a la papelera. El servicio detenido permite volver al original sin eliminarla.

En casa y oficina comprobar el flujo a 1080p o la resolución funcional previa, indicadores, interrupciones de compilación y recuperación. Pendientes las pruebas con macOS real. Sin cambios en los dos parches de 2.9.11.

## 2.9.13 · Dos ventanas de Finder

En casa con la 2.9.12, Wayland, geometría activa, 1080p guardado y escala WSM del 125 %, el usuario observó que la segunda ventana se veía también dentro de la primera. Cambiar de carpeta actualizaba ambas imágenes. Tras salir de pantalla completa también observó un recorte izquierdo intermitente.

Lab03 conserva el código de geometría y RFB y añade WSM_LAB_OVERLAP como tercer bit. Se prepara aparte en ~/.local/share/wsm-experiments/f809034-lab03. El gestor puede identificar y detener Lab02 con macOS apagado, pero solo inicia Lab03. Para comparar Lab02, detener Lab03 y volver al gestor 2.9.12. Historial separado por compilación. No se modifican la instalación original de WSM ni Reims.

En el laboratorio el transmisor C++ de f809034 mostró la segunda ventana también en el recorte de la primera. La máscara opcional evitó la duplicación en la muestra sintética. Se mantienen los menús y emergentes reconocidos. Si faltan píxeles limpios se usa un fondo aproximado. Pendientes las pruebas con macOS físico, ventanas pequeñas, sombras, menús, foco y clics, y el análisis de la restauración de tamaño tras pantalla completa. El parche no modifica la gestión del ratón ni la restauración de geometría.

## 2.9.14 · Recuperación del foco de Finder

En casa, con Lab03, el mantenedor pudo separar dos y tres ventanas de Finder sin verlas duplicadas. Al volver de la segunda a la primera y después a la segunda, esta última se podía mover pero dejaba de responder a clics hasta cerrar la primera. Una causa posible es que el orden de las ventanas siga siendo distinto en GNOME y en macOS.

Lab04 conserva la máscara de Lab03. El tercer interruptor añade un intento de activar la ventana tapada en el invitado y un diagnóstico de la última selección de GNOME y la ventana al frente en macOS. El gestor puede detener Lab02 y Lab03 identificados con macOS apagado. El historial de cada compilación queda separado. Para recuperar Lab03, desconectar los montajes, apagar macOS, desactivar Lab04 y volver al gestor 2.9.13 si está disponible.

En el laboratorio, dos ventanas del mismo proceso se solaparon por completo sobre la segunda. Al volver a ella con Lab03, el transmisor descartó el clic, pero envió la tecla de prueba mientras la primera seguía delante. Con Lab04, el transmisor retuvo la tecla y solo admitió una pulsación nueva tras el cambio de orden simulado. La prueba incluye un envío QMP demorado y un cambio de selección antes de que termine. El observador, las respuestas de macOS y el receptor QMP se simularon. La prueba no acredita que el atajo cambie de ventana en el invitado real.

Pendiente en casa y oficina la [prueba de foco](../VALIDATION.md#lab04--finder-focus--foco-de-finder) con dos y tres ventanas, incluida la distribución española. Mantener la resolución y la escala de referencia. Registrar por separado la imagen, el foco comunicado y el destino efectivo de los clics. El recorte tras volver de pantalla completa sigue en estudio.

## 2.9.15 · Cambio de resolución con las ventanas abiertas

En casa, el mantenedor comunicó que podía usar tres ventanas de Finder con Lab04. En una prueba posterior en modo apps, al pasar de 3360 × 1890 a 3840 × 2160 en Pantallas de macOS, Finder y Ajustes aparecieron recortados y con zonas oscuras. Volver a 3360 × 1890 recuperó la imagen. Faltan las mediciones del momento del fallo para distinguir entre geometría obsoleta y un cambio de tamaño de la imagen transmitida.

Lab05 modifica la primera opción y añade medidas al diagnóstico. Queda pendiente la [prueba en casa y oficina](../VALIDATION.md#lab05--live-resolution-changes--cambio-de-resolución-en-modo-apps), con el ajuste funcional de cada equipo como referencia. Si hace falta recuperar Lab04, restablecer primero el ajuste de macOS, desconectar los montajes, apagar macOS, desactivar Lab05 y volver al gestor 2.9.14 si está disponible.

## 2.9.16 · Candidata local del 1 de enero de 2027

Base `dccc98d`, rama local `ui/resolution-list-2916`. El selector de arranque conserva los 12 tamaños y ordena también los específicos del perfil. Sin cambios en Lab05 ni en el canal estable.

El mantenedor comunicó que en casa funcionó el cambio de resolución en modo apps con Lab05 de la 2.9.15, geometría y Finder activos y repintado RFB desactivado (`101`). Las dos capturas muestran Finder y Pantallas sin el recorte anterior. Sin mediciones de puntos y píxeles para atribuir el resultado a un interruptor concreto. Quedan pendientes la prueba con geometría sola, la de oficina y la validación del selector nuevo.

En laboratorio pasaron 359 pruebas en 16 combinaciones de Python 3.12 y 3.13, idioma y umask (5.744 ejecuciones sin omisiones). Se comprobaron 1.318 selecciones por idioma con los modelos de GTK y controles simulados. El instalador recuperó el lanzador de la 2.9.15 en perfiles temporales en ambos idiomas con WSM simulado. Xvfb no pudo abrir los sockets de la pantalla. Quedan pendientes la prueba gráfica completa y la CI.

## 2.9.17 · Lab06, 1 de enero de 2027

Base `e2400a8`, rama `feature/lab06-wallpaper-2917`. La cuarta opción evita que el observador sustituya el fondo. El gestor puede recordar la selección por perfil sin iniciar el servicio. Se conserva Lab05 para volver a la 2.9.16.

Simulación previa sobre el observador de Lab05 en memoria, con las API de macOS simuladas y dos elecciones de fondo. Al omitir el bloque de fondo hubo cero llamadas de escritura frente a tres sin omitirlo. Pasaron las siete pruebas de geometría y foco en ambos casos. Pendiente la [prueba física de Lab06](../VALIDATION.md#lab06) en casa y oficina, incluida la vuelta desde modo apps con las opciones 1, 3 y 4.

En el laboratorio se compiló el servicio Lab06 desde las fuentes verificadas de Linux. La prueba del observador completo con API simuladas pasó 14 casos, siete con el cuarto interruptor y siete sin él. La primera matriz local pasó 364 pruebas en 16 series de Python 3.12 y 3.13, español e inglés y cuatro umask. El ensayo temporal de instalación, actualización y reversión conservó el lanzador anterior y el perfil. Se añadió una comprobación para evitar otra escritura al restaurar un interruptor tras un error. La prueba gráfica del lanzador en ambos idiomas se ejecuta en GitHub Actions porque el entorno local no permite crear la sesión de D-Bus.

## 2.9.18 · Selección de Lab06 y reinicio, 1 de enero de 2027

Base `65e2d83`, rama `fix/lab06-session-2918`. En casa, el mantenedor confirmó el fondo en ventana con las cuatro opciones activas en 2.9.17 tras 21 minutos. En el primer paso a pantalla completa observó un fondo y una resolución distintos. Volvió a seleccionar las correcciones y conservó el fondo en los recorridos posteriores por los tres modos. No hay medición del motor y del tamaño lógico en el instante del fallo que permita atribuir la causa.

En laboratorio se reprodujo la pérdida de la selección temporal al pasar por un estado no editable y la aceptación de un reinicio con otro motor. El gestor conserva la selección en memoria y verifica la combinación experimental durante la operación. Se mantienen el parche y los binarios de Lab06. Pendiente la [prueba física de la 2.9.18](../VALIDATION.md#2918--lab06) en casa y oficina.

Tras corregir la firma de la función simulada en el banco de reinicio, pasaron 368 pruebas en 16 combinaciones de Python 3.12 y 3.13, español e inglés y cuatro umask, sin omisiones. Pasaron la instalación en perfiles temporales en los dos idiomas y la actualización simulada desde la 2.9.17 con reversión. El entorno local impidió abrir el socket de D-Bus. GitHub Actions ejecuta la prueba gráfica completa.

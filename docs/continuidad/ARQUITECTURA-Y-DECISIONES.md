# Arquitectura y decisiones de diseño

Referencia del gestor 2.9.18. Las secciones por versión explican cuándo se introdujo cada cambio. Consulta también el [historial](../cambios-es.md) y el [estado de las pruebas](../VALIDATION.md).

## Capas y archivos
| Archivo | Responsabilidad |
|---|---|
| gestor.py | Interfaz GTK4 y Libadwaita con siete secciones, incluida Experimentales. Gestiona las tareas en segundo plano, los diálogos y las notificaciones. |
| motor.py | Integración con WSM, API HTTP local, detección de estado, configuración de recursos, acciones VM, catálogo, copias, validación e integridad, compactación y diagnóstico. |
| experimentales.py | Parche integrado de Lab06, preparación y verificación de wsmd, identificación del servicio activo, control del arranque e historial de pruebas. |
| equipo.py | Descubrimiento seguro de instalaciones, volumen y perfil; evitar instalaciones múltiples ambiguas. |
| archivos.py | SFTP inverso, confianza SSH, seguridad de rutas y montaje rclone/FUSE; diagnóstico, estado, permisos y desmontaje no forzado. |
| escritorio.py | Preferencias de escritorio por perfil WSM, favoritas, propuestas y correspondencia de CPU/RAM, frecuencia de avisos y asistente. |
| actualizaciones.py | Canal estable, manifest, descarga/validación/instalación/switch de lanzador, versiones compatibles, UpdateMonitor. |
| idioma.py / en.json | Selección de idioma y traducción al inglés de las cadenas base en español. |
| instalar.sh | Instalación por usuario, detección, smoke, versiones previas, reactivación y reversión. |
| make_channel.py | Generación del manifiesto aprobado; no genera una firma independiente. |
| comprobar.py / check-gtk.sh | Pruebas GTK aisladas de visualización/acciones y lanzamiento. |
| test_*.py | Pruebas unitarias y de regresión con perfiles temporales, procesos locales e imágenes QCOW2 desechables. |
| tests/check-finder.sh | Compila el transmisor con el parche del gestor y ejecuta tests/finder_overlap.cpp. Si encuentra Node.js, ejecuta también tests/check-geometry.cjs. |
| README.md / GUIA.md / SECURITY.md / CHANGELOG.md / docs/cambios-es.md / docs/VALIDATION.md | Documentación de usuario, límites, seguridad, cambios y alcance de validación. |
| .github/workflows/checks.yml | CI Ubuntu 24.04, preparación de dependencias, cuatro umasks, smoke GTK. |
| .github/ISSUE_TEMPLATE/bug.md y .github/PULL_REQUEST_TEMPLATE.md | Información necesaria para reproducir incidencias y revisar contribuciones. |
| LICENSE, THIRD_PARTY_NOTICES.md y docs/WSM-LICENSE.md | Licencia del gestor, créditos y condiciones de las partes de WSM. |
| docs/gestor.png, docs/*.webp y docs/screenshots/ | Icono del lanzador, ejemplos de la ayuda y [galería histórica](../screenshots/README.md). |
| [gestor.svg](../../gestor.svg) | Icono vectorial anterior. El canal verifica su integridad, pero el lanzador utiliza el PNG. |
| [update.json](../../update.json) | Identifica el paquete estable por commit, archivos verificados y subconjunto instalable. |

### Qué se distribuye

En 2.9.18, el actualizador comprueba 39 archivos e instala 27. Los otros 12 son pruebas y herramientas de publicación, el instalador, la guía para colaboradores y el SVG anterior. La instalación manual con `instalar.sh` copia además las subcarpetas de `docs/`. El lector integrado solo usa los archivos admitidos en la raíz y en el primer nivel de `docs/`.

Las plantillas de GitHub, la CI, las instrucciones del repositorio y las pruebas C++ y JavaScript se mantienen con las fuentes. Las ramas de evidencia para WSM Linux se documentan en el [estado del proyecto](ESTADO-Y-HOJA-DE-RUTA.md#incidencias-comunicadas-a-wsm-linux). No se deben incluir en el paquete del gestor.

## Separación de tres componentes
1. Nuestro gestor GNOME: este repositorio independiente, no contiene hipervisor ni imagen macOS.
2. WSM Linux-port (https://github.com/kekurttel/WSM/tree/linux-port): integración original, runtime, binario wsm, wsmd, API loopback 127.0.0.1:17421 y VM wsm-default. Desarrollado contra WSM 0.2.9; revisar compatibilidad antes de asumir APIs.
3. reims-vgpu (https://github.com/steelbrain/reims-vgpu) y QEMU: renderizado/ejecución. No actualizar estos proyectos mediante update.json del gestor.

Instalación normal: carpeta versionada ~/.local/share/wsm-gtk-VERSION, lanzador local wsm-mantenimiento-local.desktop y perfil local. La instalación de WSM puede encontrarse en home, en un volumen local externo o ruta explícita WSM_ROOT. No fijar ruta ni usuario; validar volumen, UUID y rutas por máquina.

## Configuración
La API de recursos y display se consulta mientras el servicio WSM está disponible, aunque macOS esté apagado. Cambios CPU/RAM/resolución aplican al siguiente arranque; el gestor verifica guardado y no inicia macOS de forma implícita. Los perfiles son propuestas calculadas sobre capacidad y límites WSM, reservando recursos para Ubuntu; no controlan el governor ni la GPU. El valor real guardado es la fuente de verdad: si coincide con el perfil seleccionado, recordar la selección por instalación; si hay discrepancia, mostrar personalizado. Los widgets tienen baseline, cambios pendientes y confirmación de descarte. Modificar preferencias de avisos o favorita no debe alterar CPU/RAM.

Desde 2.9.10 el guardado contrasta los valores leídos antes y después de las escrituras. La API no ofrece una transacción conjunta. Si solo se aplica una parte, el gestor informa del resultado y ofrece recargar desde WSM. Revertir a ciegas podría sobrescribir un cambio de otro cliente.

## Arranque y USB
El gestor consulta el kernel en ejecución y MemAvailable en Linux. Una VM activa ya ocupa RAM y queda excluida del cálculo de arranque en frío. Referencia de integración USB en WSM Linux-port, revisión f809034, src/wsm-manager/app.js. La lista se obtiene con GET usb/devices y los cambios confirmados usan POST usb/attach o usb/detach con bus, dirección, producto y fabricante en decimal. Se vuelve a consultar la lista antes de ceder el dispositivo. No se modifican udev, GRUB ni las políticas de WSM.

## Archivos compartidos
Ubuntu → macOS: recurso ~/Linux visto desde Finder, política WSM de compartición. macOS → Ubuntu: ~/Mac, rclone SFTP sobre SSH loopback de la VM, carpetas Desktop, Documents, Downloads, Movies, Music, Pictures. Solo lectura por defecto; escritura requiere consentimiento. Conectar no activa automáticamente compartir Ubuntu. Conexión automática solo lectura y solo mientras el gestor está abierto. La identificación por mountinfo distingue propio/ajeno/apilado, se comprueba estado real y no se fuerza desmontaje. No confundir filtros de cliente con aislamiento de servidor. Registrar identidad SSH desde catálogo autenticado, no omitir verificación ni aceptar nuevo host key por timeout.

## Copias y disco
Las copias de VM completas contienen 5 archivos (disk.qcow2, opencore.qcow2, vm.toml, OVMF_CODE.fd, OVMF_VARS.fd), un SHA256SUMS y wsm-default/. Algunas antiguas contienen auxiliares conocidos. No incluir copia GNOME como VM. Verificar los hashes y las dos imágenes con QEMU. No borrar la última copia, comprobar otra copia válida y volumen, no operar ante enlaces, montajes anidados o disco dependiente. Mantener una copia independiente en otro soporte en operaciones de riesgo.

Compactación 2.9.0: offline (macOS y servicio WSM detenidos), FS local compatible, guard de identidad del disco y busy fuser, rechazo snapshots/backing/data-file/encryption/bitmaps/estado no válido, qemu-img info/measure, suficiente espacio para staging + 2GiB, copia verificada y lock. qemu-img check original, convert sparse, check nuevo, compare, capacidad virtual igual, intercambio atómico renameat2 RENAME_EXCHANGE después de fsync; el original se conserva hasta comprobar durabilidad. Si no hay ahorro, mantener el original; interrupción puede dejar .compactando-* para inspección. No prometer recuperar bloques que APFS no haya puesto a cero, ni igualdad entre bloques de archivo liberados y espacio físico real en FS CoW. No arrancar WSM desde herramientas externas durante esta operación; el lock del gestor no controla todos los programas del host.

### Integridad y recuperación en 2.9.7

Se mantiene la implementación en `motor.py` para compartir inventario, comprobación de uso y operaciones de disco con el código existente del paquete. `gestor.py` conserva la ruta y el inventario de la selección. Los registra en la confirmación y los transmite a las operaciones sensibles. El motor comprueba dispositivo, inodo, tamaño, mtime y ctime en nanosegundos, incluido el manifiesto. El índice del desplegable solo indica la posición visible. Al cambiar la identidad se requiere una selección explícita.

- La importación de `motor` respeta la máscara de quien lo llama. Los puntos de entrada del gestor, detección y comprobación fijan `0077` al ejecutarse. Los directorios y archivos nuevos se solicitan con `0700` y `0600`. El directorio anterior se traslada intacto dentro de una carpeta privada.
- Se exige WSM detenido, sin PID ni wsmd, con rechazo explícito de la conexión local. Se contrastan perfil, UUID, dispositivo, directorio bloqueado y montaje local común. Se rechazan montajes internos. Se usa `fuser` y se toman bloqueos `flock` no bloqueantes de los cinco archivos durante la transferencia y de nuevo al confirmar. Los procesos ajenos pueden ignorar los bloqueos o escapar a la visibilidad de `fuser`.
- GNU cp abre por `/proc/self/fd` los pares de descriptores comprobados. Solo se trasladan los cinco archivos. El manifiesto debe enumerarlos una vez cada uno. Se valida la independencia y estructura de los dos QCOW2. La última lectura SHA-256 contrasta con las sumas elegidas y comunica el progreso por bytes del conjunto. Después del último aviso se repiten las comprobaciones de almacenamiento, uso, selección, manifiesto, directorios y archivos. No se llama a la interfaz entre estos controles y el intercambio.
- `.parcial-*` prepara una copia nueva. `.restaurar-<inodo anterior>-<aleatorio>` prepara la sustitución. Su `SHA256SUMS` describe la máquina anterior. Se sincronizan datos, manifiesto, directorios y padres antes de `RENAME_EXCHANGE`. Después se sincronizan ambos padres y se contrastan las identidades de las dos máquinas. `RENAME_NOREPLACE` guarda la preparación completa en `Anterior-*`. Se vuelve a sincronizar el directorio de copias y se comprueba el resultado.
- Antes del intercambio solo se limpia el conjunto propio identificado. Desde el intento de intercambio se preserva el estado ante cualquier error. Antes de renombrar a `Anterior-*` se crea y sincroniza una marca `.pendiente-Anterior-*`. Se comprueba su identidad antes de retirarla tras la validación del resultado. Si falla la sincronización de la retirada se intenta restablecer la marca sin sobrescritura y se comunica el error.
- `backup_lock` toma primero un `flock` sobre el directorio raíz de la instalación y después sobre la carpeta de copias existente, también si se ha trasladado. Ambos son compartidos hasta entregar la orden de apertura y exclusivos durante el mantenimiento. Se adquieren sin esperar y se liberan en orden inverso. Se comprueba la identidad de los directorios. Solo la primera copia puede crear la carpeta predeterminada, con modo `0700` y bajo el bloqueo exclusivo de la raíz.
- `check_pending_restore` centraliza la detección para el mantenimiento y el arranque. La excepción de 2.9.6 exige un sufijo de ocho caracteres de tempfile, sin enlaces ni montajes y únicamente el manifiesto con sus cinco entradas. Reiniciar comprueba el estado antes del apagado y antes de arrancar. El gestor no controla las llamadas externas a WSM. Seguir la [guía de recuperación](../../GUIA.md#recuperación-de-una-restauración-interrumpida).

La lista de auxiliares de la [guía](../../GUIA.md#cambios-en-298) se contrastó con [RuntimeHost](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/src/wsm-runtime/src/runtime_host.cpp#L319-L388), el [aprovisionamiento](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/src/wsm-runtime/src/provisioner.cpp#L1636) y la [rotación de registros de reims-ctl](https://github.com/steelbrain/reims-vgpu/blob/6f5b0c81a8ef8debab47c51e31020919720f5bc6/crates/reims-ctl/src/runtime.rs#L1442-L1452). El perfil de cinco archivos presupone que `vm.toml` apunta a esos archivos y procede de una instalación de confianza.

### Compactación en 2.9.8

Las dos licencias de la [guía](../../GUIA.md#cambios-en-298) son auxiliares sujetos al mismo control de propietario, tipo, enlaces y dispositivo. El listado inspecciona el inventario y el formato de las sumas fuera del hilo GTK. Verificar vuelve a leer los cinco archivos y comprueba los discos. Cada cambio de selección requiere revalidar la identidad.

La conversión usa un descriptor privado. Se fija la identidad de la imagen antes de comprobarla y se contrasta de nuevo después del último aviso de progreso. Tras intercambiar se comprueban ambos discos por identidad, tamaño y fecha de modificación. Para proteger el original si llega un archivo después de listar el temporal, se traslada el disco anterior a `.compactando-*.original` mediante `RENAME_NOREPLACE`. Solo se retira tras eliminar la carpeta vacía, sincronizar y volver a comprobar el inventario y los discos. Cualquier entrada `.compactando-*` pendiente impide arrancar y hacer mantenimiento desde el gestor. Conservar todas las entradas para inspección manual. Apagar y diagnosticar siguen disponibles. Al trasladar las copias se sincronizan ambos directorios padre.

Contratos consultados en WSM Linux-port, revisión `f809034`, sin cambiar upstream

- [Alta de aplicaciones](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/src/wsm-runtime/src/wsmd.cpp#L2872-L2879) y [cliente](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/src/wsm-manager/app.js#L370-L379). El cuerpo es la ruta. Un resultado positivo con identificador de trabajo confirma que se aceptó la solicitud. El alta se completa de forma asíncrona.
- [Finder](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/src/wsm-runtime/src/wsmd.cpp#L2738-L2750) puede iniciar la máquina. [Abrir la interfaz](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/scripts/mac.sh#L189-L191) puede arrancar el servicio. [Su arranque automático](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/src/wsm-runtime/src/wsmd.cpp#L1505-L1507) depende de la configuración. Se comprueban los requisitos cuando existen los dos indicadores y el servicio no responde. Confirmar estos contratos en cada instalación.

## Actualizador y lanzamiento
Canal fijo https://raw.githubusercontent.com/jesusgascon/wsm-gnome-manager/main/update.json. El actualizador descarga ZIP por SHA de código, comprueba los ficheros permitidos y hashes, tests y smoke GTK, después cambia el lanzador atómicamente. No usa sudo, no actualiza WSM/macOS, conserva versiones compatibles, no cambia con ~/Mac activo o launcher modificado. Checksums y código comparten origen de confianza: no equivalen a firma independiente. Comprobación automática solo mientras gestor abierto y con frecuencia elegida; aviso no instala.

## Upstream: fondo de escritorio
El [observador de WSM Linux f809034](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/src/wsm-runtime/src/window_streamer.cpp#L113-L129) crea y asigna `~/Library/Application Support/WSM/backdrop.png` al iniciarse incluso en escritorio. [WSM 0.3.0 para Windows](https://github.com/mxhm11cr/WSM/releases/tag/v0.3.0) incorporó el [PR #321 de bbisgoren](https://github.com/mxhm11cr/WSM/pull/321). Usa el fondo oscuro en modo apps y puede volver al fondo predeterminado de Apple al regresar al escritorio. El port de Linux de referencia sigue basado en 0.2.9.

## Servicio experimental en 2.9.18

`experimentales.py` verifica el ZIP de WSM Linux `f809034`, aplica el parche en una copia temporal y prepara `~/.local/share/wsm-experiments/f809034-lab06/motor/wsmd`. En esa copia también se desactiva el inicio automático de la VM y la reanudación del instalador en `wsmd.cpp`. La [licencia de WSM](../WSM-LICENSE.md) acompaña al parche. La compilación de 2.9.17 sigue siendo válida. El servicio experimental usa la misma máquina y el mismo perfil que WSM. Se activa expresamente para la sesión y conserva el ejecutable original.

El orden de los bits es geometría, repintado RFB, Finder y fondo. Hay quince combinaciones activables. `0000` representa una selección vacía y sirve como control en las pruebas. Lab06 reúne las correcciones descritas a continuación. El gestor reconoce también servicios de Lab02 a Lab05 para distinguirlos del actual.

## Lab04 · Foco de Finder en modo apps

El tercero (`WSM_LAB_OVERLAP`) conserva la máscara de Lab03 y añade la recuperación de foco.

El orden de apilamiento del invitado puede diferir del de GNOME. Si otra ventana principal de Finder del mismo proceso cubre el punto pulsado en macOS, el transmisor retiene el clic. No lo reenvía después. Un punto expuesto puede recibir el clic habitual. Pasar el puntero o dar foco en GNOME por sí solo no solicita un cambio de ventana en macOS.

Con dos a ocho ventanas principales, la recuperación requiere que el observador detecte Finder al frente y que la ventana solicitada siga seleccionada en el anfitrión. Usa la cola QMP existente para enviar Comando + acento grave. Solo permite otro envío tras observar una ventana al frente aún no visitada durante el intento. El plazo es de 1,6 segundos. Un cambio de selección o de conjunto de ventanas, un menú detectado o la pérdida de Finder como aplicación al frente interrumpen la recuperación. Los eventos son asíncronos. Una distribución de teclado distinta o un atajo modificado pueden producir otro resultado.

El campo opcional `finder_focus` suma 1 por la última selección local y 2 por la ventana al frente detectada en macOS. El valor 3 indica que ambas coinciden. El gestor compara números de ventana asignados en una misma muestra y evita publicar identificadores del proceso o de las ventanas. La coincidencia no confirma la entrega de los eventos. Se exige un clic nuevo de prueba en una carpeta sin datos sensibles.

## Lab05 · Geometría dinámica

El primer interruptor (`WSM_LAB_GEOMETRY`) permite al observador procesar eventos y consultar el tamaño lógico de la pantalla principal mediante `CGDisplayBounds(CGMainDisplayID())`, con `NSScreen` como alternativa. El transmisor usa los puntos de macOS para situar las ventanas en la imagen recibida en píxeles. Al cambiar las dimensiones de cualquiera de las dos referencias, invalida los recortes anteriores. La resolución de arranque guardada en WSM puede diferir de ambas.

El segundo interruptor (`WSM_LAB_RFB`) pide una actualización completa tras `DesktopSize`. Un cambio lógico puede producirse con el mismo framebuffer. El tercer interruptor conserva el tratamiento de Finder de Lab04. Las versiones 2.9.15 y 2.9.16 guardaban el motor y los resultados de Lab05 en `~/.local/share/wsm-experiments/f809034-lab05`.

En `GET /api/stream/latency` se añaden campos numéricos opcionales. `lab_sw`, `lab_sh`, `lab_source` (0 para NSScreen, 1 para CoreGraphics) y `lab_changes` describen la última referencia lógica aceptada y los cambios observados. `lab_fw`, `lab_fh` y `lab_resizes` describen el framebuffer VNC y los avisos DesktopSize. Se leen con bloqueos separados. Las medidas reflejan los valores que usa el motor, sin certificar la imagen que ve el usuario. Ante una lectura de CoreGraphics fallida tras una válida, se conserva la última medida y se vuelve a consultar. Si nunca fue válida se usa AppKit.

## 2.9.16 · Selector de resolución

`escritorio.resolution_choices` combina los modos predefinidos con los valores guardado y confirmado del perfil actual. Ordena el ancho y el alto como números y elimina duplicados. `gestor.py` conserva la lista de valores WSM y usa `resolution_label` solo para el modelo GTK. Para seleccionar un modo se busca su valor en la lista. El nombre comercial y la posición visual pueden cambiar sin alterar el valor que recibe la API.

## 2.9.17 · Lab06

El cuarto interruptor (`WSM_LAB_WALLPAPER`) omite todo el bloque que crea y asigna el fondo cada vez que se inicia el observador. Se aplica también en modo apps para conservar la elección al volver al escritorio. Así evitamos depender de la marca de modo, que puede actualizarse después del inicio del observador, o guardar la ruta y restaurar una imagen obsoleta. El observador sigue midiendo la pantalla y el foco. La prueba física debe cubrir los menús que usan el contraste y los bordes de las ventanas.

La selección de cuatro interruptores solo se recuerda si el usuario lo pide, por perfil de WSM. La preselección y el motor en ejecución son estados distintos. Volver a activar las correcciones requiere confirmación y verificación de la copia. Cada compilación mantiene su propio historial.

## 2.9.18 · Selección y motor activo

El gestor separa la selección temporal (`lab_draft`), la guardada por perfil (`lab_saved`) y el motor observado. Al abrir el gestor con Lab06 activo y sin selección previa, toma los cuatro interruptores de esa sesión como punto de partida. Una elección vacía explícita (`0000`) también se conserva. Los sondeos y los motores anteriores nunca escriben en las preferencias. Desactivar el recordatorio elimina la preferencia del perfil y mantiene la selección en memoria hasta cerrar el gestor.

En los tres modos, Resumen comprueba el motor bajo el bloqueo de arranque. Con motor experimental exige la misma versión y combinación y comprueba el estado de wsmd entre dos lecturas del proceso que escucha. Si cambia durante la parada o el arranque, se interrumpe la secuencia en la primera comprobación fallida. Una orden ya enviada puede haber surtido efecto. Se consulta el estado antes de reintentar. Esto no bloquea cambios de otros clientes entre dos lecturas. El apagado independiente sigue disponible.

Se reutiliza Lab06. El gestor no escribe la preferencia de fondo ni fuerza el tamaño lógico de macOS al cambiar de modo.

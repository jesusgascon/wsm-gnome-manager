# Validation / Validación

[English](#english) · [Español](#español) · [README](../README.md) · [Guía](../GUIA.md)

## English

### 2.9.18 checks

[CI passed for the approved code](https://github.com/jesusgascon/wsm-gnome-manager/actions/runs/53172492167). The workflow runs offline tests under four umasks and exercises GTK in Spanish and English under Xvfb. The [Lab06 fixture](#lab06) runs separately. The [2.9.18 restart checks](#2918--lab06) still need physical testing.

The older entries below record the scope and open questions at each release. Running `tests/check-finder.sh` from 2.9.18 always tests the combined Lab06 patch. The [individual proposals](https://github.com/jesusgascon/wsm-gnome-manager/blob/main/docs/continuidad/ESTADO-Y-HOJA-DE-RUTA.md#incidencias-comunicadas-a-wsm-linux) have separate offline tests. Hardware observations apply to the indicated Lab builds only.

### 2.9.9 laboratory checks

On a clean 2.9.8 tree at cd52968, apply the full binary diff and compare every file with the review ZIP. Run the offline suite for each Python and effective umask from AGENTS.md. Require real disposable QCOW2 checks and zero skips. Run `LANGUAGE=es xvfb-run -a dbus-run-session -- bash check-gtk.sh` and repeat with `LANGUAGE=en`. Check long names, zoomed text, small windows, pending operations, stale selections, partial API schemas and failed SSH pin transfer. Exercise update, rollback and reactivation using an isolated home and a synthetic manifest in memory. Keep the stable channel untouched. Physical GNOME/Wayland validation remains pending.


**2.9.8 validation.** On the Cloud host, 223 tests passed in revision 2 and 226 after the final cleanup fix under each of four effective umasks with both Python 3.12 and 3.13, with no skips. A late directory entry and interruptions during cleanup left the original disk available for inspection. Tests covered disposable QCOW2 images, the reported office layout, replacement of the compacted image after comparison, interrupted restores and concurrent operations. GTK4 under Xvfb exercised all six pages and the temporary launcher in Spanish and English. WSM, host integration and the reported ext4 environment were simulated. Test the first backup and its verification on each host before considering a restore on disposable media. The lab build used the previous version identifier.

**Backup and restore checks for 2.9.7.** In Codex Cloud, 194 tests passed under each of `0000`, `0002`, `0022` and `0077` with no skips. The 48 new cases include interprocess locking before the first backup and after a directory move, pending restore launch guards, final read progress, legacy layouts, open files, permissions, unexpected contents, stale PIDs, replacement during confirmation and transfer, insufficient space, failed writes, sync, exchange and recovery. The suite uses real open descriptors, disposable QCOW2 images, GNU cp and Linux `renameat2`. A separate local experiment restored a backup created by the original `d755b1c` code and verified both sets of five files. Xvfb and D-Bus exercised all six GTK tabs, selection changes and a temporary launcher in Spanish and English.

Use the [offline commands](https://github.com/jesusgascon/wsm-gnome-manager/blob/main/AGENTS.md) with QEMU utilities and psmisc. The real restore test needs 5 GiB plus 64 MiB free. The local profile, volume type and WSM state are simulated. Ubuntu hardware, actual WSM and macOS startup and power loss remain unverified for this change.

**2.9.0:** Offline regression fixtures exercise profile matching and persistence, compaction preflight, backup integrity, busy disks, snapshots, space checks, unchanged and failing conversions, atomic exchange and original retention on errors. A disposable real-QCOW2 test runs when QEMU utilities are present. GTK checks cover pending resource edits, profile reload and compaction dialog states. These tests do not operate on a real macOS VM. Actual host compaction, resource persistence and startup after compaction require validation on the user's hardware. Wallpaper preservation and virtual capacity resize are not implemented.

**2.8.2:** Offline fixtures cover update intervals, manual/background check coalescing, failures, version indication and preference validation. GTK checks exercise both filter states, update dialogs and restart action, Help, About and keyboard guidance. No actual VM or GNOME shortcut permission is modified in these tests. Real-host validation of 2.8.2 remains pending.

**2.8.1:** Regression fixtures cover in-place favorites, confirmed switch transitions, offline/online resource settings, notification test and restart sequencing. The restart tests simulate shutdown and new boot, including failures; they never start a real VM. The maintainer confirmed the integrated 2.8.0 → 2.8.1 update, native GNOME test notification and both favorites filter views. Real VM restart and resource changes remain to be verified.

**2.8.0:** The maintainer confirmed the catalog at 4K, favorites in Overview and access to all six mounted macOS folders. A favorite card could disappear until the filter was toggled. Actual resource changes after reboot and the assistant require real-host validation; notification delivery was later confirmed on 2.8.1. The 2.5.3 installation was confirmed on two Ubuntu computers; deletion of a legacy backup was confirmed on the home computer.

**2.5.3:** A real host reported that a complete legacy backup with additional configuration and version files was incorrectly rejected by 2.5.2. Regression fixtures reproduce the two VM backups and a separate GNOME backup, checking safe deletion in the temporary test directory only. Real-host deletion of the legacy backup was subsequently confirmed on the home computer.

**2.5.2:** Backup deletion has offline regression coverage and a synthetic GTK interaction test. No real backup has been removed as part of development; the first real-host deletion remains a manual check.

**2.5.1 · 29 December 2026**

Approved source: [`59bfad6`](https://github.com/jesusgascon/wsm-gnome-manager/commit/59bfad6bde5fb592a6a8fa3a16e8f77736f57132).

| Check | Result and scope |
| --- | --- |
| [GitHub Actions](https://github.com/jesusgascon/wsm-gnome-manager/actions/runs/52617927318) | 66 offline tests with four umasks (0000, 0002, 0022, 0077) and a GTK smoke check passed for the approved release. |
| First integrated patch update | Confirmed on Ubuntu 26.04: 2.5.0 offered 2.5.1; installation completed and the new manager reported up to date. |
| Guest continuity | The macOS guest was shown running before and after the manager update. |
| Rollback | The retained 2.5.0 was offered in the dialog; automated tests cover rollback. A real rollback on this host was not performed. |
| VM discovery | Earlier 2.3.1 tests found the active installation on an external local ext4 disk; 2.5.1 displays the detected path in Tools. |
| File sharing | Earlier versions demonstrated Finder access to Ubuntu and read-only SFTP access to all six selected macOS folders after reviewing guest permissions. Repeating the complete mount/write/unmount cycle specifically on 2.5.1 remains a manual test. |
| Screenshots | Real 2.5.1 views supplied by the maintainer; update-before screenshot shows 2.5.0. Cropped and redacted for publication. The Finder example is from 2.3.0. |

This remains an experimental manager for an existing authorized WSM installation. CI uses local mocks and a graphical smoke test, not a running macOS VM. The documented screenshots are examples, not guarantees of app compatibility, hardware performance or end-to-end backup/restore. Documentation-only changes on the main branch do not replace the approved 2.5.1 package.

### Optional manual checks for future releases

- Start the manager from GNOME; check the version, icon and detected WSM path.
- With macOS running, refresh the app catalog and check the two file-sharing directions independently. Test read-only access first; close every open file before disconnecting.
- Check for manager updates, read the release notes, disconnect `~/Mac` and install. Confirm that the launcher opens the expected version and the guest state is unchanged.
- For a planned rollback test, disconnect `~/Mac`, choose a compatible retained version, then verify the launcher and update again. Never use a VM restore for a manager rollback.
- Test backup verification and restoration only with a stopped VM, a trusted copy and sufficient disk space.

## Español

### Comprobaciones de 2.9.18

[Pasó la CI del código aprobado](https://github.com/jesusgascon/wsm-gnome-manager/actions/runs/53172492167). Ejecuta pruebas sin conexión con cuatro umask y comprueba GTK en español e inglés bajo Xvfb. El [ensayo de Lab06](#lab06) se ejecuta por separado. Quedan pendientes las [pruebas físicas del reinicio en 2.9.18](#2918--lab06).

Las entradas anteriores a esta versión recogen el alcance y las dudas de cada revisión en su fecha. En 2.9.18, `tests/check-finder.sh` siempre comprueba el parche conjunto de Lab06. Las [propuestas independientes](https://github.com/jesusgascon/wsm-gnome-manager/blob/main/docs/continuidad/ESTADO-Y-HOJA-DE-RUTA.md#incidencias-comunicadas-a-wsm-linux) tienen sus propios ensayos sin conexión. Las observaciones en equipos reales corresponden solo a las compilaciones Lab indicadas.

### Pruebas de laboratorio de 2.9.9

Aplica el parche binario completo sobre una extracción limpia de cd52968 y compara los archivos con el ZIP de revisión. Ejecuta las pruebas de AGENTS.md con cada Python y umask efectiva. Exige discos QCOW2 reales desechables y ninguna omisión. Prueba `LANGUAGE=es xvfb-run -a dbus-run-session -- bash check-gtk.sh` y repite con `LANGUAGE=en`. Revisa nombres largos, texto ampliado, ventanas pequeñas, operaciones pendientes, selecciones antiguas, API parcial y fallo al migrar la identidad SSH. Ensaya actualización, reversión y reactivación con un directorio personal temporal y un manifiesto sintético en memoria. Conserva el canal estable. Queda pendiente repetir en GNOME y Wayland físicos.


**Validación de 2.9.8.** En Cloud pasaron 223 pruebas de la revisión 2 y 226 tras corregir la limpieza final, por cada una de las cuatro máscaras efectivas con Python 3.12 y 3.13, sin omisiones. Se comprobó la conservación del original ante entradas tardías e interrupciones durante la limpieza. Se usaron QCOW2 desechables y se ensayaron el inventario comunicado de oficina, la sustitución de la imagen compactada tras la comparación, interrupciones de restauración y operaciones simultáneas. GTK4 bajo Xvfb cubrió las seis páginas y el lanzador temporal en español e inglés. Se simularon WSM, la integración con el equipo y las condiciones del volumen ext4. Probar primero la creación y la verificación de una copia en cada equipo. Reservar la restauración para medios desechables. El laboratorio utilizó el identificador de la versión anterior.

**Copias y restauración en 2.9.7.** En Codex Cloud pasaron 194 pruebas con cada máscara `0000`, `0002`, `0022` y `0077`, sin omisiones. Los 48 casos nuevos cubren la exclusión entre procesos antes de la primera copia, el bloqueo tras un traslado, arranques bloqueados por restauración pendiente, progreso final, formatos históricos, archivos abiertos, permisos, inventario, PID residual, sustituciones durante la confirmación y transferencia, espacio, errores de escritura, sincronización, intercambio y recuperación. Se usaron descriptores reales, imágenes QCOW2 desechables, GNU cp y `renameat2` de Linux. En un ensayo aparte se restauró una copia creada con el código original de `d755b1c` y se verificaron los dos conjuntos de cinco archivos. Xvfb y D-Bus ejercitaron las seis pestañas GTK, los cambios de selección y un lanzador temporal en español e inglés.

Ejecutar la [secuencia sin conexión](https://github.com/jesusgascon/wsm-gnome-manager/blob/main/AGENTS.md) con las herramientas QEMU y psmisc. La restauración real de laboratorio requiere 5 GiB más 64 MiB libres. Se simulan el perfil, el tipo de volumen y el estado de WSM. Quedan pendientes las pruebas de este cambio en Ubuntu físico, el arranque real de WSM y macOS y el comportamiento ante un corte eléctrico.

**2.9.0:** Pruebas sin conexión de perfiles, preanálisis, copia, disco ocupado, instantáneas, espacio, fallos, intercambio atómico y conservación del original. Se prueba una imagen QCOW2 desechable si están disponibles las herramientas QEMU. Las comprobaciones GTK cubren cambios pendientes, recarga del perfil y ventanas de compactación. No se modifica una VM real durante las pruebas. Pendiente comprobar compactación y arranque en el equipo real. El fondo y la capacidad virtual se documentan; no se modifican.

**2.8.2:** Las pruebas sin conexión cubren intervalos, consultas concurrentes manuales/automáticas, fallos, indicador y preferencias. Las pruebas GTK ejercitan las dos vistas del catálogo, ventanas de actualización, reinicio del gestor, Ayuda, Acerca de y atajos. No se modifica una VM ni el permiso de atajos de GNOME durante las pruebas. Pendiente verificación real de 2.8.2.

**2.8.1:** Las pruebas reproducen las estrellas sin reconstruir las tarjetas, los estados confirmados del interruptor, recursos con el servicio conectado/desconectado, notificación de prueba y la secuencia de reinicio con sus fallos. El reinicio se simula; no se arranca una VM real durante las pruebas. El mantenedor confirmó la actualización integrada 2.8.0 → 2.8.1, el aviso nativo de GNOME y ambas vistas del filtro. Queda validar el reinicio real de la VM y los recursos tras reiniciar.

**2.8.0:** El mantenedor confirmó el catálogo en 4K, las favoritas en Resumen y el acceso a las seis carpetas montadas de macOS. Una tarjeta podía desaparecer al marcar la estrella hasta alternar el filtro. Queda validar los cambios reales de recursos tras reiniciar y el asistente; los avisos nativos se confirmaron después en 2.8.1. Se confirmó la instalación 2.5.3 en dos equipos Ubuntu y el borrado de una copia antigua en el equipo de casa.

**2.5.3:** En un equipo real, la 2.5.2 rechazó una copia completa antigua por contener también configuración y archivos de versión. Las pruebas reproducen las dos copias de VM y una copia independiente de GNOME; el borrado de prueba se realiza únicamente en un directorio temporal. Posteriormente se confirmó el borrado de la copia antigua en el equipo de casa.

**2.5.2:** El borrado tiene pruebas automáticas sin conexión y una prueba GTK con selección simulada. No se ha eliminado ninguna copia real durante el desarrollo; queda la primera prueba en el equipo real.

**2.5.1 · 29 de diciembre de 2026**

Código aprobado: [`59bfad6`](https://github.com/jesusgascon/wsm-gnome-manager/commit/59bfad6bde5fb592a6a8fa3a16e8f77736f57132).

| Comprobación | Resultado y alcance |
| --- | --- |
| [GitHub Actions](https://github.com/jesusgascon/wsm-gnome-manager/actions/runs/52617927318) | 66 pruebas sin conexión con cuatro umask (0000, 0002, 0022, 0077) y prueba gráfica GTK superadas en la versión aprobada. |
| Primera actualización integrada de mantenimiento | Confirmada en Ubuntu 26.04: la 2.5.0 ofreció la 2.5.1; terminó la instalación y el gestor indicó que estaba actualizado. |
| Continuidad de la máquina | macOS aparecía en marcha antes y después del cambio de versión del gestor. |
| Reversión | La ventana ofreció la 2.5.0 conservada; las pruebas automáticas cubren la reversión. No se ha ejecutado una reversión real en este equipo. |
| Detección de WSM | En la 2.3.1 se detectó la máquina activa en un disco local ext4 externo; la 2.5.1 muestra la ruta detectada en Herramientas. |
| Archivos compartidos | En versiones anteriores se comprobó Finder → Ubuntu y el acceso SFTP de solo lectura a las seis carpetas de macOS después de revisar los permisos del invitado. Queda por repetir el ciclo íntegro de montaje, escritura y desmontaje específicamente con 2.5.1. |
| Capturas | Vistas reales de 2.5.1 aportadas por el mantenedor; la captura anterior a la actualización muestra 2.5.0. Se han recortado y ocultado datos para publicar. El ejemplo de Finder pertenece a 2.3.0. |

El gestor sigue siendo experimental y requiere una instalación WSM existente cuyo uso esté autorizado. CI utiliza simulaciones locales y una prueba gráfica; no ejecuta una máquina macOS. Las capturas son ejemplos, no garantizan la compatibilidad de cada aplicación, el rendimiento ni una restauración integral. Los cambios de documentación en la rama principal no sustituyen el paquete aprobado de la 2.5.1.

### Comprobaciones manuales de la experiencia de escritorio

- Marcar y desmarcar una favorita en el catálogo, comprobar que no desaparece de la lista general, activar Solo favoritas y comprobar Resumen. Cerrar y abrir el gestor para verificar persistencia.
- Encender macOS, activar el interruptor de Archivos de macOS en solo lectura, comprobar carpetas desde el asistente y desactivar el interruptor tras cerrar los archivos.
- Enviar una notificación de prueba y comprobar el centro de avisos de GNOME.
- Con macOS apagado y WSM disponible, leer y guardar un perfil; si macOS está en marcha, guardar un ajuste razonable, cerrar los archivos y usar Reiniciar… con el modo deseado. Confirmar CPU/RAM y el modo real después del nuevo arranque. Evitar el perfil Máximo si Ubuntu necesita memoria.
- Reducir y maximizar la ventana; comprobar que el catálogo adapta sus columnas y el campo de nombre de copia tiene separación.

### Comprobaciones manuales para futuras versiones

- Abrir el gestor desde GNOME y comprobar versión, icono y ruta detectada.
- Con macOS arrancado, actualizar el catálogo y comprobar ambas direcciones de compartición por separado. Empezar en solo lectura y cerrar archivos antes de desconectar.
- Buscar actualizaciones del gestor, leer las novedades, desconectar `~/Mac` e instalar. Verificar la versión del lanzador y que el estado de macOS no haya cambiado.
- Para probar la reversión de forma planificada, desconectar `~/Mac`, seleccionar una versión anterior compatible, verificar el lanzador y actualizar de nuevo. No restaurar la máquina virtual para revertir el gestor.
- Probar la verificación y restauración de copias únicamente con la máquina detenida, una copia de confianza y espacio suficiente.

## Development candidate / Candidato local (30/12/2026)

Maintainer-reported home validation of 2.9.0: backup restoration followed by successful macOS startup; compact operation reported no savings (128 GiB virtual, 28.31 GiB allocated before and after), with the original retained. No independent host logs or checksums reviewed. Offline candidate checks: 136 tests per umask (135 passed, real-QCOW2 test skipped because qemu-utils is unavailable). GTK smoke and real app-mode resolution reproduction are pending. Initial PR CI subsequently passed all four suites including QCOW2 and GTK smoke.

Validación comunicada por el mantenedor en casa de 2.9.0: restauración seguida de arranque correcto de macOS; compactación sin ahorro (128 GiB virtuales, 28,31 GiB ocupados antes y después), conservando el original. No se han revisado logs ni hashes independientes del anfitrión. Candidato local: 136 pruebas por umask (135 correctas, prueba QCOW2 real omitida por falta de qemu-utils), smoke GTK y reproducción real de resolución en modo apps pendientes. La CI inicial del PR superó después las cuatro series, QCOW2 y GTK.

## Lab03 · Finder

Run `bash tests/check-finder.sh /path/to/WSM-f809034.zip` from the source checkout with the unmodified GitHub source archive for the pinned commit. The offline test verifies the archive, applies the manager patch and builds a synthetic C++ test with fake VNC, guest and compositor. It does not start macOS.

En el equipo de prueba, mantén la resolución y la escala. Compara geometría sola y geometría con **Ventanas duplicadas de Finder** sin RFB. Entre sesiones, guarda el trabajo, desconecta ~/Mac, apaga macOS y detén el servicio. En cada sesión abre dos ventanas con Ctrl+N, sepáralas con Super y arrastre y navega en la segunda. Comprueba ventanas grandes y pequeñas, desplegables, clics, cambio de foco, fondo y cierre. Anota por separado la cantidad comunicada por WSM y las imágenes visibles. Detén la prueba si los clics llegan a otra ventana. No compartas rutas ni capturas privadas.

Test leaving full screen separately with a single window. Wait for the image to settle before toggling back. Compare the left edge, title-bar buttons and the diagnostic before and after. A negative x position is only a clue. Record unconfirmed results as such.

## Lab04 · Finder focus / Foco de Finder

**Offline.** Run `bash tests/check-finder.sh /path/to/WSM-f809034.zip` with the original archive. The test builds the patched streamer and checks the eight combinations of the first three switches, with and without wallpaper preservation. It controls guest stacking and inspects a simulated QMP trace. Check the return to a covered window, a third window, focus changes, stale replies and a different frontmost process. This cannot validate the macOS shortcut or real Wayland input.

**Physical check.** The maintainer reported three independently usable Finder windows with [Lab04 on one host](https://github.com/kekurttel/WSM/issues/2). To repeat the test, follow the [setup and rollback steps](../README.md#restoring-finder-window-focus). Keep the same resolution and scale. Start with geometry and the third switch on, RFB off. Record the guest keyboard layout, especially Spanish, and any custom window shortcut. Close menus and dialogs. Open a second Finder window with Ctrl+N, separate the windows in GNOME and release Super.

1. Switch **2 → 1 → 2**. Click once on blank space each time and wait up to two seconds. Lab04 can use that click to request activation and never replays it.
2. In **Experiments → Check windows**, compare the last GNOME selection with the front window in macOS within the same sample. Numbers can change when windows open or close. Only if both numbers match, use a fresh click to select a test folder and check which window responds.
3. If successful, repeat with three windows. Check the image for duplicates separately. Stop if the shortcut triggers a different action, either number is missing or different, or another window responds. Record the issue without sharing paths, titles or raw logs.

**Sin conexión.** El guion anterior compila el transmisor con el parche y prueba las ocho combinaciones de las tres primeras opciones con y sin la cuarta. Simula el orden de las ventanas y observa los eventos de entrada QMP. Comprueba el regreso a una ventana tapada, una tercera ventana, el cambio de foco, las respuestas tardías y otra aplicación en primer plano. La respuesta al atajo en macOS y la interacción con Wayland requieren una prueba física.

**Prueba física.** El mantenedor pudo usar tres ventanas independientes de Finder con [Lab04 en un equipo](https://github.com/kekurttel/WSM/issues/2). Para repetir la prueba, sigue la [preparación y reversión](../GUIA.md#recuperar-el-foco-de-finder). Mantén resolución y escala. Empieza con geometría y el tercer interruptor activos, sin RFB. Anota la distribución del teclado del invitado, en especial la española, y si hay un atajo personalizado. Cierra menús y diálogos. Abre otra ventana de Finder con Ctrl+N, sepáralas en GNOME y suelta Super.

1. Alterna **2 → 1 → 2**. Haz un solo clic en un hueco de cada ventana y espera hasta dos segundos. Lab04 puede usarlo solo para intentar activarla. Ese clic se descarta y no se repite.
2. En **Experimentales → Comprobar ventanas**, compara la última selección de GNOME con la ventana al frente de macOS en la misma muestra. Los números pueden cambiar al abrir o cerrar ventanas. Solo si coinciden, selecciona una carpeta de prueba con un clic nuevo y comprueba qué ventana responde.
3. Si funciona, repite con tres ventanas. Anota por separado si la imagen se duplica. Detente si el atajo ejecuta otra acción, los números faltan o difieren, o responde otra ventana. Registra el fallo sin compartir rutas, títulos ni registros completos.

## Lab05 · Live resolution changes / Cambio de resolución en modo apps

**Offline.** Run `bash tests/check-finder.sh /path/to/WSM-f809034.zip` from the checkout. The C++ test checks the first request after a simulated RFB `DesktopSize` in all combinations. With geometry enabled it then keeps the same VNC connection and a static 2560 × 1440 image while the reported logical size changes. Check the crop and pointer coordinates on both transitions. If `node` is available the script also tests the JavaScript reporter with simulated macOS APIs. Record a skipped JavaScript test separately.

**Geometry-only test pending.** The [successful Lab05 test](https://github.com/kekurttel/WSM/issues/3) had both geometry and Finder enabled, with RFB repaint off. Follow the [setup and recovery steps](../README.md#2915--changing-resolution-in-app-mode). Start with geometry only. Keep the saved WSM resolution and GNOME scale unchanged.

1. In macOS Displays, test 3360 × 1890 → 3840 × 2160 → 3360 × 1890 if supported. Keep Finder and Displays open. At each step record the reported logical size, source, image size, visible edges and click alignment. Do not share screenshots containing account details.
2. Stop if the controls are clipped or clicks miss. Restore the initial setting when safe. Record **Issues** under **Last result per Lab06 combination** before shutting down if possible.
3. If successful, repeat in a separate session with RFB repaint added. An unchanged image size alone cannot confirm a `DesktopSize` event. Test Finder focus separately at a fixed size.

**Sin conexión.** Ejecuta el guion anterior desde el repositorio. La prueba C++ comprueba la primera petición tras un `DesktopSize` simulado en todas las combinaciones. Con geometría activa, conserva la conexión VNC y una imagen fija de 2560 × 1440 mientras varía el tamaño lógico. Comprueba el recorte y las coordenadas del puntero en ambos cambios. Si hay `node`, el guion también prueba el observador JavaScript con las API de macOS simuladas. Registra por separado si se omite esta última prueba.

**Prueba con geometría sola pendiente.** La [prueba satisfactoria de Lab05](https://github.com/kekurttel/WSM/issues/3) se hizo con geometría y Finder activos, sin repintado RFB. Sigue la [preparación y recuperación](../GUIA.md#2915--cambiar-de-resolución-en-modo-apps). Empieza solo con geometría. Mantén la resolución guardada en WSM y la escala de GNOME.

1. En Pantallas de macOS, prueba 3360 × 1890 → 3840 × 2160 → 3360 × 1890 si está disponible. Deja abiertos Finder y Pantallas. En cada paso anota el tamaño lógico comunicado, su origen, el tamaño de la imagen, los bordes visibles y la precisión de los clics. Evita compartir capturas con datos de cuentas.
2. Detente si los controles quedan cortados o los clics se desvían. Recupera el ajuste inicial cuando sea seguro. Si puedes, registra **Con fallos** en **Último resultado por combinación de Lab06** antes de apagar.
3. Si funciona, añade el repintado RFB en otra sesión y repite. Que el tamaño de la imagen se mantenga no permite confirmar un aviso `DesktopSize`. Prueba el foco de Finder por separado a tamaño fijo.

## 2.9.16 · Startup resolution / Resolución de arranque

**English.** In Settings, check that 3840 × 2160 · 4K UHD stays selected after reading saved settings with a previously confirmed 3360 × 1890. Check the order, the 1080p shortcut and the absence of pending changes after discarding edits. Repeat in a narrow window in both languages. These checks do not require saving or starting macOS.

**Español.** En Configuración, comprueba que al leer los ajustes se mantiene 3840 × 2160 · 4K UHD si WSM tiene ese valor guardado y se había confirmado 3360 × 1890. Revisa el orden, el acceso a 1080p y la ausencia de cambios pendientes tras descartar la edición. Repite en una ventana estrecha en ambos idiomas. No hace falta guardar ni arrancar macOS.

## Lab06

**Offline.** Run `bash tests/check-finder.sh /path/to/WSM-f809034.zip`. The C++ fixture covers all 16 switch combinations including the all-off control. With Node installed, the reporter runs against simulated macOS APIs. Check that the fourth switch prevents wallpaper writes without changing the geometry and focus results. This does not test native rendering.

**Physical follow-up.** With [2.9.17 on one host](https://github.com/kekurttel/WSM/issues/4), the wallpaper was still visible after 21 minutes with all four fixes. The active engine during an earlier failed transition was unknown. Follow the [Lab06 setup](../README.md#2917--keep-the-macos-wallpaper) with all four fixes (`1111`). For a separate comparison, turn off only RFB (`1011`). Keep resolution and scale unchanged. Save work and close shared files before each restart.

1. In **Windowed** mode, choose a local still image. Check it again after 15 minutes. A reporter handover normally takes at least ten minutes. Record the elapsed time and avoid assuming the handover occurred.
2. Use **Overview → Restart…** to try **Full screen**, then **App mode** and back to **Windowed**. Check Lab06 and the active switches each time. In app mode, test Finder menus, corners, transparency, overlapping windows and clicks. Stop if input goes to the wrong window. Check that the same image returns.
3. With remembering enabled, shut down and confirm the service has stopped. Reopen the manager and check the four preselected switches. Nothing should start automatically. Explicitly enable the fixes and check the wallpaper after startup. Turn remembering off. The selection should remain until the manager closes. With the service stopped, reopen the manager and check for an empty selection. Avoid starting with the original engine unless you accept that the wallpaper may change.

**Sin conexión.** Ejecuta `bash tests/check-finder.sh /ruta/WSM-f809034.zip`. El banco de C++ recorre las 16 combinaciones, incluido el control con todo apagado. Si hay Node, el observador usa las API de macOS simuladas. Comprueba que la cuarta opción evita las escrituras del fondo y mantiene los resultados de geometría y foco. La imagen real queda fuera de esta prueba.

**Seguimiento en equipo real.** Con [2.9.17 en un equipo](https://github.com/kekurttel/WSM/issues/4) y las cuatro opciones activas, el fondo seguía visible a los 21 minutos. No se pudo confirmar el motor activo en una transición anterior fallida. Sigue la [preparación de Lab06](../GUIA.md#2917--conservar-el-fondo-de-macos) con las cuatro opciones (`1111`). Para comparar en otra sesión desactiva solo RFB (`1011`). Mantén la resolución y la escala. Antes de cada reinicio guarda el trabajo y cierra los archivos compartidos.

1. Arranca **En ventana** y elige una imagen local estática. Comprueba el fondo al cabo de 15 minutos. El relevo del observador suele tardar al menos diez minutos. Anota el tiempo transcurrido sin dar por hecho el relevo.
2. Usa **Resumen → Reiniciar…** para pasar a **Pantalla completa**, luego a **Modo apps** y volver a **En ventana**. Comprueba Lab06 y las opciones activas en cada paso. En modo apps revisa menús, esquinas, transparencias, solapamientos y clics de Finder. Detente si responde otra ventana. Al volver al escritorio comprueba que sigue la misma imagen.
3. Con el recordatorio activado, apaga macOS y confirma que se ha detenido el servicio. Abre de nuevo el gestor y verifica la preselección de los cuatro interruptores. Nada debe arrancar automáticamente. Activa expresamente las correcciones y comprueba el fondo tras el arranque. Desactiva el recordatorio. La selección se mantiene hasta cerrar el gestor. Con el servicio detenido, comprueba que queda vacía al volver a abrirlo. Evita arrancar con el motor original salvo que aceptes que pueda cambiar el fondo.

## 2.9.18 · Lab06

**Offline.** The GTK check simulates a service stop, an unavailable status, a different active combination, a failed preference write and a change while the restart dialog is open. The restart tests inject engine changes before shutdown, between shutdown and startup, and after the command. Verify that no command is retried and no success is reported. The process fixture uses a temporary listener and a simulated health reply.

**Physical test pending.** Follow the Lab06 steps above. Compare the active combination in Overview and the setting in macOS Displays before and after the first restart into full screen. Keep the WSM startup setting unchanged. Release the keyboard with Ctrl+Alt+G and switch to GNOME with Alt+Tab. Check that the VM stays up. Separately test GNOME’s toggle-fullscreen shortcut if assigned. Never close the GPU desktop with the X.

**Sin conexión.** La comprobación GTK simula la parada del servicio, una consulta fallida, otra combinación activa, un error de escritura y un cambio de motor con el diálogo de reinicio abierto. Las pruebas de reinicio cambian el motor antes de apagar, entre apagado y arranque y después de la orden. Comprueba que se informa del fallo sin repetir órdenes. El proceso de prueba usa un puerto temporal y simula la respuesta de salud.

**Prueba física pendiente.** Sigue los pasos de Lab06. Compara la combinación activa en Resumen y el ajuste de Pantallas de macOS antes y después del primer reinicio a pantalla completa. Mantén la resolución de arranque de WSM. Libera el teclado con Ctrl+Alt+G y vuelve a GNOME con Alt+Tab. Comprueba que macOS sigue en marcha. Prueba por separado el atajo de pantalla completa de GNOME si está asignado. Evita la X del escritorio GPU.

# Security / Seguridad

## English

Use a trusted WSM checkout and a single local user session. The manager runs the checkout’s scripts and binaries as your user. It assumes the loopback service on port 17421 belongs to that instance. Do not expose it or run competing instances. The SSH inventory trusts the first local host key per installation and rejects changes. Verify unexpected changes independently.

Reverse file sharing (2.4.0) requires loopback-only SSH and an existing trusted host pin. Additional public host keys are obtained over strictly verified SSH, never by accepting a new host key on a failed connection. The optional automatic connection uses read-only mode. Writable mounts require confirmation. Folder filters and mount permissions are local controls, not server-side confinement; authorized SSH users retain their guest permissions. Full Disk Access for remote login is a broad permission and is never enabled by this manager. Close files before unmounting. Only manager-owned mounts are disconnected automatically, and no unrelated mounts or rclone processes are stopped. Keep local state, host keys and logs private.

Integrated manager updates (2.5.0) use fixed HTTPS GitHub endpoints, an approved commit archive and per-file SHA-256 checks. The manifest and the code share the same trust domain; there is no independent signing key. Installing downloaded code runs it as your local account after your explicit confirmation. Review the trusted repository and keep previous versions. The manager never elevates privileges or updates WSM/macOS. It refuses to switch versions with an active `~/Mac` mount or a modified launcher.

Keep backups private. Use only your own trusted backups. SHA-256 detects changes against a local manifest, not malicious replacements of both files and manifest. Do not launch the VM during backup or restore. Keep an independent copy on another device.

For security reports use GitHub's private vulnerability reporting if available. Otherwise open a minimal issue asking for private contact, without exploit details. Never post raw logs, credentials, desktop files, VM data, hostnames or account information.

## Español

El gestor ejecuta los scripts y binarios de WSM con tu cuenta de usuario. Usa una instalación de confianza y una única sesión local. Mantén el servicio del puerto `17421` limitado al equipo y evita ejecutar varias instancias. La primera conexión SSH guarda la clave del servidor. Si cambia, verifica la identidad de la máquina antes de continuar.

La compartición inversa (2.4.0) exige que SSH escuche solo localmente y que exista una clave de servidor previamente conocida. Las demás claves públicas se obtienen a través de SSH con verificación estricta. La conexión automática es de solo lectura y cada montaje de escritura requiere confirmación. Los filtros y permisos del montaje son controles locales, no un aislamiento del servidor. El acceso total al disco de usuarios remotos es un permiso amplio que el gestor nunca activa. Cierra los archivos antes de desmontar. Solo se desmontan conexiones propias y no se detienen otros procesos de rclone. Mantén en privado el estado local, las claves y los registros.

Las actualizaciones del gestor (2.5.0) usan destinos HTTPS fijos de GitHub, un ZIP de un commit aprobado y SHA-256 por archivo. El manifiesto y el código comparten el mismo origen de confianza; no hay una firma independiente. Instalar ejecuta código descargado con tu cuenta local tras confirmación explícita. Conserva versiones anteriores y confía únicamente en el repositorio original. No se elevan privilegios ni se actualiza WSM/macOS. No se cambia de versión si `~/Mac` está montado o el lanzador ha sido modificado.

Usa únicamente copias propias y de confianza. Las sumas SHA-256 permiten detectar cambios si el manifiesto se conserva intacto. Si alguien sustituye también el manifiesto, la verificación puede pasar. Mantén las copias en privado, conserva otra en un dispositivo independiente y evita iniciar la máquina durante una copia o restauración.

Para comunicar una vulnerabilidad, usa el canal privado de GitHub si está disponible. Si no lo está, abre una incidencia para solicitar contacto privado sin describir el fallo. Evita publicar registros completos, credenciales, lanzadores, datos de la máquina virtual, nombres de equipo o datos de cuentas.

# Security / Seguridad

## English

Use a trusted WSM checkout and a single local user session. The manager runs the checkout’s scripts and binaries as your user. It assumes the loopback service on port 17421 belongs to that instance. Do not expose it or run competing instances. The SSH inventory trusts the first local host key per installation and rejects changes. Verify unexpected changes independently.

Keep backups private. Use only your own trusted backups. SHA-256 detects changes against a local manifest, not malicious replacements of both files and manifest. Do not launch the VM during backup or restore. Keep an independent copy on another device.

For security reports use GitHub's private vulnerability reporting if available. Otherwise open a minimal issue asking for private contact, without exploit details. Never post raw logs, credentials, desktop files, VM data, hostnames or account information.

## Español

El gestor ejecuta los scripts y binarios de WSM con tu cuenta de usuario. Usa una instalación de confianza y una única sesión local. Mantén el servicio del puerto `17421` limitado al equipo y evita ejecutar varias instancias. La primera conexión SSH guarda la clave del servidor. Si cambia, verifica la identidad de la máquina antes de continuar.

Usa únicamente copias propias y de confianza. Las sumas SHA-256 permiten detectar cambios si el manifiesto se conserva intacto. Si alguien sustituye también el manifiesto, la verificación puede pasar. Mantén las copias en privado, conserva otra en un dispositivo independiente y evita iniciar la máquina durante una copia o restauración.

Para comunicar una vulnerabilidad, usa el canal privado de GitHub si está disponible. Si no lo está, abre una incidencia para solicitar contacto privado sin describir el fallo. Evita publicar registros completos, credenciales, lanzadores, datos de la máquina virtual, nombres de equipo o datos de cuentas.

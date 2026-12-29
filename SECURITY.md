# Security / Seguridad

Use a trusted WSM checkout and a single local user session. The manager runs the checkout’s scripts and binaries as your user. It assumes the loopback service on port 17421 belongs to that instance. Do not expose it or run competing instances. The SSH inventory trusts the first local host key per installation and rejects changes. Verify unexpected changes independently.

Keep backups private. Use only your own trusted backups. SHA-256 detects changes against a local manifest, not malicious replacements of both files and manifest. Do not launch the VM during backup or restore. Keep an independent copy on another device.

For security reports use GitHub's private vulnerability reporting if available. Otherwise open a minimal issue asking for private contact, without exploit details. Never post raw logs, credentials, desktop files, VM data, hostnames or account information.

Usa una instalación de confianza, una sola instancia local y copias propias. No expongas el puerto local. Si cambia la huella SSH, comprueba la identidad de la máquina. Para comunicar un fallo de seguridad usa el canal privado de GitHub si está disponible o solicita contacto sin publicar detalles sensibles.

# Contributing / Cómo colaborar

## English

Start from `main` and keep each change focused. Use Python 3.12 or later, GTK 4 and Libadwaita. Contributions are covered by the [MIT license](LICENSE).

- Add a regression test and run the [local checks](README.md#local-checks).
- Add English translations for new Spanish strings to `en.json`. Check both languages in a small window.
- Include the Ubuntu, GNOME, WSM and manager versions in bug reports. Use sample data in screenshots, crop unrelated desktop content and redact personal paths, hostnames, identifiers and account information. Keep screenshots representative of the named version; identify historical images. Read the [security policy](SECURITY.md) before sharing diagnostics.

## Español

Parte de la rama `main` y presenta cada cambio por separado. Utiliza Python 3.12 o posterior, GTK 4 y Libadwaita. Las contribuciones se distribuyen bajo la [licencia MIT](LICENSE).

- Añade una prueba de regresión y ejecuta las [comprobaciones locales](README.md#local-checks).
- Traduce al inglés los nuevos textos en español en `en.json`. Comprueba ambos idiomas en una ventana pequeña.
- Al comunicar un fallo, indica las versiones de Ubuntu, GNOME, WSM y el gestor. Usa datos de ejemplo en las capturas, recorta el escritorio ajeno al gestor y oculta rutas personales, nombres de equipo, identificadores y datos de cuentas. Identifica las capturas de versiones anteriores. Revisa la [política de seguridad](SECURITY.md) antes de compartir diagnósticos.

## Stable channel / Canal estable

Maintainers: update `VERSION` in `actualizaciones.py`, bootstrap installer, changelog and docs. Commit the release source, wait for the offline and graphical CI checks to pass, then run the following command from that exact clean checkout:

```bash
python3 make_channel.py "$(git rev-parse HEAD)" --es "Novedades" --en "Changes" > update.json
```

Publish only `update.json` in a separate commit. The resulting manifest refers to the tested source commit, not the manifest commit. Never change the approved commit or hashes for an already published version, or advertise a failed/development build. Documentation corrections can be committed to `main` without changing the stable manifest or bumping the app version. Review [the validation record](docs/VALIDATION.md) and distinguish automated checks from real-host tests. Retain all supported tests and explicit file allowlists; review the update security model before changing schema or origins.

Para publicar: ajusta la versión, el instalador, los cambios y la documentación; espera a que CI apruebe el commit exacto del código. Genera el manifiesto desde esa copia limpia y publica únicamente `update.json` en otro commit. No anuncies código de desarrollo ni cambies el commit aprobado o las sumas de una versión publicada. Las correcciones de documentación pueden publicarse en `main` sin cambiar el manifiesto estable ni la versión del gestor. Distingue las pruebas automáticas de las realizadas en equipos reales en el [registro de validación](docs/VALIDATION.md#español). Revisa la seguridad del canal antes de cambiar el esquema o los orígenes.

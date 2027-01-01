# Contributing / Cómo colaborar

## English

Start from `main` and keep each change focused. Use Python 3.12 or later, GTK 4 and Libadwaita. The [MIT license](LICENSE) covers original manager contributions. Preserve the [WSM license](docs/WSM-LICENSE.md) and [third-party notices](THIRD_PARTY_NOTICES.md) where applicable.

- Add a regression test and run the [local checks](README.md#local-checks).
- Add English translations for new Spanish strings to `en.json`. Check both languages in a small window.
- Include the Ubuntu, GNOME, WSM and manager versions in bug reports. Use sample data in screenshots, crop unrelated desktop content and redact personal paths, hostnames, identifiers and account information. Keep screenshots representative of the named version; identify historical images. Read the [security policy](SECURITY.md) before sharing diagnostics.

## Español

Parte de la rama `main` y presenta cada cambio por separado. Utiliza Python 3.12 o posterior, GTK 4 y Libadwaita. La [licencia MIT](LICENSE) cubre las aportaciones originales al gestor. Conserva la [licencia de WSM](docs/WSM-LICENSE.md) y los [avisos de terceros](THIRD_PARTY_NOTICES.md#español) cuando corresponda.

- Añade una prueba de regresión y ejecuta las [comprobaciones locales](README.md#local-checks).
- Traduce al inglés los nuevos textos en español en `en.json`. Comprueba ambos idiomas en una ventana pequeña.
- Al comunicar un fallo, indica las versiones de Ubuntu, GNOME, WSM y el gestor. Usa datos de ejemplo en las capturas, recorta el escritorio ajeno al gestor y oculta rutas personales, nombres de equipo, identificadores y datos de cuentas. Identifica las capturas de versiones anteriores. Revisa la [política de seguridad](SECURITY.md) antes de compartir diagnósticos.

## Lab06

For changes to the experimental engine, run the disposable process tests and the C++ fixture from the repository root. Supply the original [WSM Linux ZIP](https://codeload.github.com/kekurttel/WSM/zip/f809034e9d3e8ba63b997b84457502886d0101b6) without repacking it. The tests need a C compiler, a temporary loopback port and g++ with C++20. Install Node.js for the simulated macOS reporter test. Record any missing checks separately.

Si modificas el motor experimental, ejecuta desde la raíz las pruebas con procesos desechables y el banco de pruebas C++. Usa el ZIP original enlazado arriba, sin volver a comprimirlo. Necesitarás un compilador de C, un puerto local temporal y g++ con C++20. Instala Node.js para probar el observador con las API simuladas de macOS. Indica qué pruebas se omitieron.

```bash
WSM_LAB_TESTS=1 python3 -B -m unittest -v test_experimentales
bash tests/check-finder.sh /path/to/WSM-f809034.zip
```

These checks do not start a VM. See [validation](docs/VALIDATION.md#lab06) for separate manual tests.

Estas pruebas no arrancan ninguna máquina virtual. Consulta las [pruebas manuales](docs/VALIDATION.md#lab06) por separado.

## Stable channel / Canal estable

Maintainers need release approval. Update `VERSION` in `actualizaciones.py`, the installer, changelogs and guides together. Wait for review and successful CI on the exact source commit. Generate the manifest from that clean checkout, with actual release notes in both languages. The generator reads local files. The commit argument alone does not fetch or verify their contents.

La publicación requiere autorización. Actualiza la versión de `actualizaciones.py`, el instalador, los historiales y las guías. Espera la revisión y el resultado satisfactorio de la CI del commit exacto del código. Desde esa copia limpia, genera el manifiesto con las novedades reales en ambos idiomas. El generador lee los archivos locales. El argumento del commit por sí solo no descarga ni verifica su contenido.

```bash
test -z "$(git status --porcelain)" &&
    candidate=$(mktemp) &&
    python3 -B make_channel.py "$(git rev-parse HEAD)" --es "Novedades" --en "Changes" > "$candidate" &&
    cat "$candidate"
```

Verify the version, commit, file lists, hashes and notes. After approval, publish only the reviewed `update.json` in a separate commit. Verify the [live manifest](https://github.com/jesusgascon/wsm-gnome-manager/blob/main/update.json) and test the previous updater in a temporary profile. Keep the approved source and hashes unchanged for each published version. Documentation corrections can go to `main` without changing the stable channel. Review the [validation record](docs/VALIDATION.md) and update security model before changing file lists, schema or origins.

Comprueba la versión, el commit, los archivos, las sumas y las notas. Tras la aprobación, publica únicamente el `update.json` revisado en un commit independiente. Verifica el [manifiesto publicado](https://github.com/jesusgascon/wsm-gnome-manager/blob/main/update.json) y prueba el actualizador anterior en un perfil temporal. Conserva el código aprobado y las sumas de cada versión publicada. Las correcciones de documentación pueden ir a `main` sin cambiar el canal estable. Revisa el [registro de validación](docs/VALIDATION.md#español) y la seguridad del actualizador antes de modificar las listas de archivos, el esquema o los orígenes.

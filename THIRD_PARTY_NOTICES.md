# Upstream projects and third-party notices

[English](#english) · [Español](#español)

## English

WSM GNOME Manager is an independent companion. It uses a separately installed Linux port through the local WSM API, command-line tools and scripts. It reads the basic app list from the local WSM source file `src/wsm-manager/app.js` and requests icons from the running service. Neither that source file nor a collection of Apple icons is packaged here.

- [WSM for Windows](https://github.com/mxhm11cr/WSM) is the original project. Copyright 2026 mxhm11cr and WSM contributors. [Project files and licensing](https://github.com/mxhm11cr/WSM#license-and-attribution).
- [WSM for Linux](https://github.com/kekurttel/WSM/tree/linux-port) is kekurttel’s adaptation of WSM 0.2.9. This manager targets that branch. See its [license](https://github.com/kekurttel/WSM/blob/linux-port/LICENSE), [NOTICE](https://github.com/kekurttel/WSM/blob/linux-port/NOTICE) and [third-party notices](https://github.com/kekurttel/WSM/blob/linux-port/THIRD_PARTY_NOTICES.md).
- WSM code and documentation generally use Apache-2.0, subject to file-specific exceptions. If you redistribute WSM itself, preserve applicable licenses, attribution and notices and mark modified files. This manager’s MIT license cannot replace those terms.

### Optional Lab06 build

The patch in `experimentales.py` modifies three WSM files in a temporary copy of [the Linux port at f809034](https://github.com/kekurttel/WSM/tree/f809034e9d3e8ba63b997b84457502886d0101b6). See the [modified files, attribution and Apache-2.0 terms](docs/WSM-LICENSE.md). The source repository also contains `tests/finder_overlap.cpp`, an Apache-2.0 test based on the upstream streamer fixture. The manager package contains no compiled WSM service. Preparing the optional engine downloads the pinned source and builds a separate local service using the [Linux development dependencies](README.md#experimental-engine-requirements).

### Software used

| Layer / Capa | Software | Purpose / Función |
| --- | --- | --- |
| Desktop / Escritorio | Python, PyGObject, GTK 4, Libadwaita, GNOME | Interface and launchers / Interfaz y lanzadores |
| Host | Bash, desktop-file-utils, XDG utilities, util-linux, procps, Git, psmisc | Installation, checks and revisions / Instalación, comprobaciones y versiones |
| Guest access / Acceso al invitado | OpenSSH | Local app discovery and authenticated SSH / Catálogo local y SSH autenticado |
| File sharing / Archivos compartidos | [rclone](https://rclone.org/), [libfuse / FUSE 3](https://github.com/libfuse/libfuse), iproute2 | SFTP mount and local endpoint checks / Montaje SFTP y comprobación del puerto local |
| VM | [QEMU](https://www.qemu.org/), KVM, [Reims vGPU](https://github.com/steelbrain/reims-vgpu) | WSM runtime and graphics. The manager also calls `qemu-img` for disk checks / Virtualización y gráficos de WSM. El gestor usa `qemu-img` para verificar discos |

These components are installed separately and retain their own licenses. Upstream WSM and Reims version comparisons only query GitHub. Since 2.5.0 the separate manager updater downloads and installs approved versions of this manager with explicit user confirmation; it never installs WSM, Reims or macOS.

### Apple software and media

The manager includes no Apple software, installer, firmware, guest disk or license. A local VM backup may contain proprietary software and personal data. Keep it private. See the [macOS Tahoe 26 agreement](https://www.apple.com/legal/sla/docs/macOSTahoe.pdf), especially §2B(iii), and [Apple’s license index](https://www.apple.com/legal/sla/) for other releases. The ability to run software does not establish permission to use it.

The [MIT license](LICENSE) applies to original manager code and documentation. Third-party interfaces, icons and marks visible in screenshots remain with their owners. Apple, macOS, Safari and Finder are trademarks of Apple Inc. Windows is a Microsoft trademark. Linux is a trademark of Linus Torvalds. Names identify compatible software or its provenance. This project has no affiliation with or endorsement from Apple, Microsoft, GNOME, WSM or Reims.

## Español

[WSM para Windows](https://github.com/mxhm11cr/WSM), de mxhm11cr y colaboradores, es el proyecto original. [WSM para Linux](https://github.com/kekurttel/WSM/tree/linux-port), de kekurttel, adapta la versión 0.2.9. El gestor se comunica con esa adaptación mediante la API local, comandos y scripts. Lee el catálogo básico de `src/wsm-manager/app.js` en la instalación del usuario y solicita los iconos al servicio local. Consulta la tabla anterior para identificar el software que interviene en cada función.

El código y la documentación de WSM se distribuyen en general bajo Apache-2.0, con excepciones por archivo. Si redistribuyes WSM, conserva las licencias, los créditos y los avisos aplicables e identifica los archivos modificados. Consulta el [NOTICE de la adaptación](https://github.com/kekurttel/WSM/blob/linux-port/NOTICE) y sus [avisos de terceros](https://github.com/kekurttel/WSM/blob/linux-port/THIRD_PARTY_NOTICES.md). Los componentes externos conservan sus licencias. Comparar versiones de WSM y Reims solo consulta GitHub. Desde 2.5.0, el actualizador independiente instala versiones aprobadas únicamente de este gestor, previa confirmación; no actualiza WSM, Reims ni macOS.

El parche de Lab06 en `experimentales.py` modifica tres archivos en una copia temporal de [WSM Linux f809034](https://github.com/kekurttel/WSM/tree/f809034e9d3e8ba63b997b84457502886d0101b6). Consulta los [archivos modificados, créditos y términos de Apache-2.0](docs/WSM-LICENSE.md). El repositorio incluye también `tests/finder_overlap.cpp`, una prueba bajo Apache-2.0 basada en las pruebas del transmisor de WSM. El paquete del gestor se distribuye sin el servicio WSM compilado. La preparación opcional descarga las fuentes de esa revisión y compila un servicio local separado con las [dependencias de desarrollo para Linux](GUIA.md#requisitos-del-motor-experimental).

La [licencia MIT](LICENSE) cubre el código y la documentación propios del gestor. Las marcas, interfaces e iconos de terceros visibles en las capturas pertenecen a sus titulares. El gestor es independiente y no cuenta con el respaldo de Apple, Microsoft, GNOME, WSM o Reims.

El gestor no incluye software de Apple, instaladores de macOS, firmware, discos virtuales ni licencias de uso de macOS. Una copia local de la máquina puede contener software propietario y datos personales. Mantenla en privado. Revisa el [acuerdo de Tahoe 26](https://www.apple.com/legal/sla/docs/macOSTahoe.pdf), en particular el apartado 2B(iii), o la [licencia aplicable a tu versión](https://www.apple.com/legal/sla/).

<p align="center"><img src="docs/gestor.png" width="112" alt="Mantenimiento WSM"></p>

# WSM GNOME Manager

[Guía en español](GUIA.md) · [Releases](https://github.com/jesusgascon/wsm-gnome-manager/releases) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

A GTK 4 and Libadwaita desktop companion for an existing [WSM Linux port](https://github.com/kekurttel/WSM/tree/linux-port) installation. Search macOS apps and utilities, manage GNOME launchers and inspect the VM from one window. Spanish and English UI.

> **Before installing.** This independent manager uses [WSM for Linux](https://github.com/kekurttel/WSM/tree/linux-port), a port of [WSM for Windows](https://github.com/mxhm11cr/WSM). It neither supplies nor licenses macOS.
>
> Under §2B(iii) of the [macOS Tahoe 26 license](https://www.apple.com/legal/sla/docs/macOSTahoe.pdf), up to two additional virtual instances are permitted on an Apple-branded computer you own or control that already runs macOS, for the purposes listed there. That permission excludes non-Apple PCs, even for personal use. [Software, credits and licensing](THIRD_PARTY_NOTICES.md).

**AI-assisted development.** [@jesusgascon](https://github.com/jesusgascon) defined the features, tested the app on Ubuntu and maintains the project. OpenAI’s ChatGPT was used to generate and review code, tests and documentation.

**Status:** experimental, community maintained. Designed around WSM 0.2.9 (linux-port, f809034) and the wsm-default guest. This project does not install WSM or macOS. WSM interfaces and filesystem layouts can change.

| Page | What you can do |
| --- | --- |
| Overview | Check guest state, host memory, disk space and QEMU usage. Request windowed, fullscreen or separate app mode. |
| Applications | Browse a cached catalog, search subfolders, optionally show system services and restore removed launchers. |
| Settings | Choose the UI language and configure guest CPU, memory and resolution. |
| Backups | Copy an offline VM, check five hashes and two QCOW2 images, or restore a trusted local copy. |
| Tools | Read diagnostics, open logs and compare local source revisions with GitHub. |

## Install

Target environment: Ubuntu GNOME, Bash, Python 3.12 or later, GTK 4, Libadwaita 1.3 or later. Run inside your graphical session. Use your regular user for the installer.

```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 desktop-file-utils libgtk-3-bin openssh-client git qemu-utils xdg-user-dirs util-linux procps
```

Extract the release source ZIP, open a terminal in the extracted directory and review instalar.sh before running it.

```bash
bash instalar.sh && gtk-launch wsm-mantenimiento-local
```

Auto-detection checks ~/WSM-linux-port and ~/WSM. For external disks or multiple installations, specify the trusted checkout containing scripts/mac.sh and runtime, for example:

```bash
WSM_ROOT="/path/to/WSM" bash instalar.sh
```

The installer requires a mounted filesystem with a readable UUID, an executable wsm in build/main/bin, build/bin or bin, and runtime/reims-ctl/vms/wsm-default/{vm.toml,disk.qcow2}. It records the paths and volume IDs locally. It checks the GTK pages when a display is available. It does not install a system service.

## Screenshots

Version 2.2.2 on Ubuntu with GNOME. Select an image for a larger view.

[![Overview](docs/overview.webp)](docs/overview.webp)

| Applications | Settings |
| --- | --- |
| [![Applications](docs/apps.webp)](docs/apps.webp) | [![Settings](docs/settings.webp)](docs/settings.webp) |
| **Backups** | **Tools** |
| [![Backups](docs/backups.webp)](docs/backups.webp) | [![Tools](docs/tools.webp)](docs/tools.webp) |

## Operating notes

- Open **WSM Maintenance** in GNOME. Save guest work before mode changes. Switching modes may restart macOS. Resource settings apply on the next boot.
- The Applications page scans a running guest over local SSH. The first connection records its host key. Removed shortcuts are kept under the XDG data directory in wsm-accesos-retirados. Removal does not uninstall guest apps. WSM may regenerate shortcuts.
- Version checks contact GitHub for WSM and [Reims vGPU](https://github.com/steelbrain/reims-vgpu). They compare source commits, not binaries. Missing local history can prevent ordering two revisions. No updates are installed.
- **Before backup or restore**, stop macOS and the WSM service. Keep other launchers closed. Keep an independent backup. Restore requires a filesystem supporting renameat2 exchange on the same volume. The backup covers the VM directory only. Global WSM configuration, SSH keys, launchers and installers are outside its scope.

## Roll back

Close the manager and run from the same release directory:

```bash
bash instalar.sh revertir
```

This restores the previous launcher if present and archives this manager directory under ~/.local/share. It does not roll back guest changes. Restore any removed shortcuts first.

## Local checks

```bash
bash -n instalar.sh
python3 -B -m unittest -v
```

The offline tests use temporary directories and mocks. For a graphical smoke test on a configured host run /usr/bin/python3 -B comprobar.py. See [the Spanish guide](GUIA.md) for troubleshooting.

## License and scope

[MIT](LICENSE) covers this manager, its documentation and original SVG icon. Independent project, unaffiliated with Apple, GNOME, WSM or Reims. No guest images, firmware, standalone Apple icons, WSM or Reims binaries are distributed. Screenshots illustrate the interface. Third-party software and marks remain subject to their own terms. Use only software and environments you are authorized to use.

<p align="center"><img src="docs/gestor.png" width="112" alt="Mantenimiento WSM"></p>

# WSM GNOME Manager

[Guía en español](GUIA.md) · [Releases](https://github.com/jesusgascon/wsm-gnome-manager/releases) · [Changelog](CHANGELOG.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

Manage your macOS virtual machine from GNOME. Open Mac apps in separate windows, organize their launchers and back up your VM. The interface is available in English and Spanish.

**Experimental preview.** Requires [WSM for Linux](https://github.com/kekurttel/WSM/tree/linux-port) and an existing VM named `wsm-default`. The manager was developed against WSM 0.2.9 on Ubuntu with GNOME. Other revisions may use different paths or APIs.

## Before you install

This independent project uses the Linux port of [WSM for Windows](https://github.com/mxhm11cr/WSM). The manager does not install WSM or include macOS.

**macOS licensing.** Section 2B(iii) of the [macOS Tahoe 26 license](https://www.apple.com/legal/sla/docs/macOSTahoe.pdf) permits up to two additional virtual instances on an Apple-branded computer you own or control that already runs macOS. This permission covers only the purposes listed in that section and excludes non-Apple computers, even for personal use.

[Software, credits and licensing](THIRD_PARTY_NOTICES.md)

**AI-assisted development.** [@jesusgascon](https://github.com/jesusgascon) defined the features, tested the manager on Ubuntu and maintains the project. OpenAI’s ChatGPT helped generate and review code, tests and documentation.

## Features

| Page | What you can do |
| --- | --- |
| Overview | Check guest state, host memory, disk space and QEMU usage. Switch between a windowed desktop, full screen and individual apps. |
| Applications | Browse a cached catalog, search subfolders, optionally show system services and restore removed launchers. |
| Settings | Choose the UI language and configure guest CPU, memory and resolution. |
| Backups | Copy an offline VM, check five hashes and two QCOW2 images, or restore a trusted local copy. |
| Tools | Read diagnostics, open logs and compare local source revisions with GitHub. |

## Install

Target environment: Ubuntu GNOME, Bash, Python 3.12 or later, GTK 4, Libadwaita 1.3 or later. Run inside your graphical session. Use your regular user for the installer.

```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 \
    desktop-file-utils libgtk-3-bin openssh-client git \
    qemu-utils xdg-user-dirs util-linux procps
```

[Download the current branch (ZIP)](https://github.com/jesusgascon/wsm-gnome-manager/archive/refs/heads/main.zip) for 2.3.1. Close the previous manager before installing.

Extract the ZIP and open a terminal in the folder containing `instalar.sh`. Review the script before running it. Mount the disk containing WSM first, if it is external.

```bash
bash instalar.sh && gtk-launch wsm-mantenimiento-local
```

Auto-detection searches the home directory and supported local filesystems mounted under `/media`, `/run/media` and `/mnt`, up to 10 directory levels (50,000 directories maximum). Hidden folders, backups, snapshots, symlink directories and network/cloud mounts are skipped. A valid installation must contain the live VM and the executable. If there are multiple matches, no match, or an unusual location, specify the trusted checkout containing `scripts/mac.sh` and `runtime` explicitly.

```bash
WSM_ROOT="/path/to/WSM" bash instalar.sh
```

The installer requires a mounted filesystem with a readable UUID, an executable `wsm` in `build/main/bin`, `build/bin` or `bin`, and both `vm.toml` and `disk.qcow2` in `runtime/reims-ctl/vms/wsm-default/`. It records the paths and volume IDs locally. **Tools → Detected WSM installation** shows the selected root. The manager does not silently select a different disk at runtime. It checks the GTK pages when a display is available. It does not install a system service.

## File sharing in 2.3.0

Open **Settings → File sharing**. Review the warning before enabling access. Mac apps can read, change and delete files in your home folder and other accessible volumes, potentially including cloud folders. WSM remembers the setting. **Open in Finder** requests `~/Linux` and may start macOS. Save open files before switching access off. If the status is unknown, start WSM and click Refresh.

## Screenshots

### 2.3.0 · Overview and file sharing

[![Overview with macOS running](docs/overview.webp)](docs/overview.webp)

In **Settings**, select **Open in Finder** to see the Linux volume and shortcuts to your Ubuntu folders.

[![Settings with read and write access enabled](docs/settings.webp)](docs/settings.webp)

[![Finder shortcuts to the Ubuntu desktop, documents and downloads](docs/finder.webp)](docs/finder.webp)

### 2.2.2 · Other views

| Applications | Backups | Tools |
| --- | --- | --- |
| [![Applications](docs/apps.webp)](docs/apps.webp) | [![Backups](docs/backups.webp)](docs/backups.webp) | [![Tools](docs/tools.webp)](docs/tools.webp) |

## Operating notes

- Open **WSM Maintenance** in GNOME. Save guest work before mode changes. Switching modes may restart macOS. Resource settings apply on the next boot.
- The Applications page scans a running guest over local SSH. The first connection records its host key. Removed shortcuts are kept in `wsm-accesos-retirados` under the XDG data directory. Removal does not uninstall guest apps. WSM may regenerate shortcuts.
- Version checks contact GitHub for WSM and [Reims vGPU](https://github.com/steelbrain/reims-vgpu). They compare source commits, not binaries. Missing local history can prevent ordering two revisions. No updates are installed.
- **Before backup or restore**, stop macOS and the WSM service. Keep other launchers closed. Keep an independent backup. Restore requires a filesystem supporting `renameat2` exchange on the same volume. The backup covers the VM directory only. Global WSM configuration, SSH keys, launchers and installers are outside its scope.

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

The offline tests use temporary directories and mocks. For a graphical smoke test on a configured host run `/usr/bin/python3 -B comprobar.py`. See [the Spanish guide](GUIA.md) for troubleshooting.

## License and scope

[MIT](LICENSE) covers this manager, its documentation and original SVG icon. This project is independent and unaffiliated with Apple, GNOME, WSM or Reims. No guest images, firmware, standalone Apple icons, WSM or Reims binaries are distributed. Screenshots illustrate the interface. Third-party software and marks remain subject to their own terms. Use only software and environments you are authorized to use.

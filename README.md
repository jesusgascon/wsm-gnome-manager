<p align="center"><img src="docs/gestor.png" width="112" alt="Mantenimiento WSM"></p>

# WSM GNOME Manager

[Guía en español](GUIA.md) · [Validation](docs/VALIDATION.md) · [Stable channel](https://github.com/jesusgascon/wsm-gnome-manager/blob/main/update.json) · [Changelog](CHANGELOG.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

Manage your macOS virtual machine from GNOME. Open Mac apps in separate windows, organize their launchers and back up your VM. The interface is available in English and Spanish.

**Version 2.9.18 (experimental project).** Check WSM status during startup. For blank or cropped windows, open the graphics diagnostic in Help.

**Requirements.** Requires [WSM for Linux](https://github.com/kekurttel/WSM/tree/linux-port) and an existing VM named `wsm-default`. The manager was developed against WSM 0.2.9 on Ubuntu with GNOME. Other revisions may use different paths or APIs.

[Install](#install) · [Features](#features) · [Experiments](#experimental-engine-requirements) · [File sharing](#bidirectional-file-sharing) · [Backup and recovery](#backup-integrity-and-recovery--297) · [Screenshots](#screenshots)

## 2.9.18 · Keep your Lab06 selection

If you prepared Lab06 in 2.9.17, you can reuse it without rebuilding. When the service stops, **Experiments** keeps your selection while the manager stays open. Turn on **Remember selected fixes** to restore it the next time you open the manager with the same WSM profile. You can do this even while Lab06 is running. This preference never starts the service or macOS.

When you start or restart macOS from **Overview**, the manager checks the active combination of experimental fixes. If you see a warning about pending fixes, cancel and review **Experiments** first. If the service stopped, select **Enable fixes** and wait for confirmation. To [return to GNOME from full screen](#help-and-desktop-keyboard), release the keyboard with **Ctrl+Alt+G** and press **Alt+Tab**.

## 2.9.17 · Keep the macOS wallpaper

With the fourth fix active, the Lab06 window reporter leaves your wallpaper alone in windowed, full-screen and app modes. macOS manages the image. If WSM already replaced it, choose it again.

1. Save your work, disconnect `~/Mac` and shut down macOS from **Overview**. Avoid the GPU desktop close button. If an experimental service is still active, select **Disable and return to original**. Wait for **Service stopped**.
2. Check the [requirements](#experimental-engine-requirements). In **Experiments**, select **Prepare engine** only if you do not have Lab06 yet. Earlier builds are kept.
3. Select **Keep the macOS wallpaper**. To repeat the test with all four fixes (`1111`), select the first three as well. To compare without the RFB repaint fix (`1011`), turn off only the second switch in a separate session.
4. Select **Enable fixes** and confirm. After the backup check, verify that Lab06 is active with the wallpaper fix. Open **Overview → Windowed** or **Full screen**, then choose a local still image in macOS **System Settings → Wallpaper**.

**Shut down** can also stop the service. Check **Overview** for Lab06 and Wallpaper before the next boot. The original engine can replace your wallpaper again. Use the [round-trip test](docs/VALIDATION.md#lab06) to check whether the same image returns.

## 2.9.16 · Startup resolution

In **Settings → Startup resolution**, sizes are sorted by width and then height. Dimensions appear alongside names such as Full HD, QHD and 4K UHD. The manager keeps installation-specific sizes and shows their dimensions when no label is available. Opening the list leaves your settings unchanged. To apply a different startup resolution, save it, shut down macOS and start it again.

The resolution saved in WSM sets the initial size. [Reims adjusts the available modes](https://github.com/steelbrain/reims-vgpu/blob/6f5b0c81a8ef8debab47c51e31020919720f5bc6/crates/reims-vgpu/src/graphics.rs#L11-L23) to the window size in pixels. They can change in full screen. Compare **System Settings → Displays** in macOS before and after the switch. For example, macOS may show 3360 × 1890 even when WSM starts at 3840 × 2160.

## 2.9.15 · Changing resolution in app mode

If Finder or Settings appear cropped after a resolution change inside macOS, try **Experiments → Black or cropped windows**. The first switch lets Lab06 measure the screen again and recalculate which part of the image belongs to each window. This test uses your real VM.

1. Save your work, disconnect `~/Mac` and shut down macOS from **Overview**. If an experimental engine is still active, select **Disable and return to original**. Wait for **Service stopped**. Avoid the GPU desktop close button.
2. Review the [experimental engine requirements](#experimental-engine-requirements). In **Experiments**, select **Prepare engine** if Lab06 is not ready yet. Earlier builds are kept. Turn on only **Black or cropped windows** and select **Enable fixes**. The manager verifies the latest complete backup and starts the service. Wait for confirmation and select **Overview → App mode**.
3. Check that Lab06 is active with geometry enabled. Open an empty folder in Finder and **System Settings → Displays** in macOS. Note the current setting and how to restore it. Keep the saved WSM resolution and GNOME scale unchanged.
4. If both sizes are available and you can return to the initial setting, try **3360 × 1890 → 3840 × 2160 → 3360 × 1890** in Displays. At each step select **Experiments → Check windows**. Compare the logical size in points, its source and the image size in pixels. With scaling, these sizes may differ. Check the title bars and edges of both windows and confirm that clicks select the intended items.

In **Check windows**, logical size changes are counted after the first measurement. A round trip without intermediate modes should add two changes. The RFB event count may stay the same. The two sizes are sampled separately, so wait for the image to settle before comparing them.

If cropping occurs, restore the previous setting in Displays only if you can see the control and clicks land correctly. Otherwise avoid blind clicks and shut down gracefully from **Overview**. Restore the setting in the macOS desktop when visible. To return to the original engine, repeat step 1. Disabling the engine does not undo changes made in Displays.

**Image does not refresh** requests a full frame only on an RFB resize notification. A macOS scaling change can leave the image size unchanged. **Duplicate Finder windows** retains the Lab04 focus experiment. Test these switches separately in another session.

## Restoring Finder window focus

If you can move a window in GNOME but Finder stops responding when you return to it, try **Experiments → Duplicate Finder windows**. This third switch keeps the Lab03 image fix. Lab04 also tries to activate the window you clicked when another Finder window covers that point in macOS.

The engine may send **Command + grave accent** to macOS to switch windows. With a Spanish keyboard layout or a custom shortcut, this combination may do nothing or trigger another action. Use empty test folders and close menus and dialogs first. You do not need to press the shortcut yourself.

1. Save your work, disconnect `~/Mac` and shut down macOS from **Overview**. If the experimental engine is still running, select **Disable and return to original**. Wait for **Service stopped**. Avoid the GPU desktop close button.
2. In **Experiments**, select **Prepare engine** once for Lab06 if it is not ready yet. Earlier builds are kept. You need a complete backup before selecting fixes.
3. For the Lab06 geometry and Finder test (`1010`), enable only **Black or cropped windows** and **Duplicate Finder windows**. With the fourth fix off, WSM may replace your wallpaper. Keep the resolution and scale unchanged. Select **Enable fixes**. The manager verifies the latest backup and starts the service with your real profile. Wait for confirmation, open **Overview → App mode** and check the engine indicator.
4. Open Finder, press Ctrl+N, hold Super while dragging the windows apart and release Super. Switch in the order **2 → 1 → 2**. Each time, click a blank area in the window once and wait up to two seconds. The first click may only activate the window.
5. With both windows open, select **Experiments → Check windows**. Compare the numbers for **Last Finder selection in GNOME** and **Front window in macOS** in the same sample. If they match, return to Finder and select a folder with a fresh click. Check which window responds. If this works, repeat with a third window.

Stop if the numbers differ, a value is **Unconfirmed** or another window responds. Record **Issues** under **Last result per Lab06 combination** and note what happened. To restore the original engine, repeat step 1.

Matching numbers are a clue. Only the manual test can confirm that the click reached its target. A covered area may retain older pixels or a flat background. The diagnostic also counts overlapping windows and flags negative horizontal positions. Clipping after leaving full screen is still under investigation.

## Experimental engine requirements

All four fixes start off on a new profile with the service stopped. With the fourth switch off, WSM can replace the wallpaper. The original engine stays in place. On one machine, the maintainer changed the display size successfully using Lab05 with the first and third switches enabled. Testing the first switch alone is still pending.

Save your work, disconnect `~/Mac`, disable WSM auto-start and shut down macOS and WSM. Close other clients. All clients share the real guest and profile.

1. **Prepare engine** downloads and verifies the [WSM Linux source](https://github.com/kekurttel/WSM/tree/f809034e9d3e8ba63b997b84457502886d0101b6), applies the experimental patch in a temporary directory and builds a private `wsmd`. You need the same local revision (`f809034`), CMake 3.25+, Ninja, Git, curl, g++, pkg-config and the Linux port development dependencies.
2. **Enable fixes** verifies the latest complete backup and starts the service. Start macOS separately from **Overview**. Read the digits from left to right, following the switches from top to bottom (geometry, RFB repaint, Finder, wallpaper). A `1` means enabled.
3. Before changing the combination, disconnect `~/Mac`, shut down macOS and use **Disable and return to original** if the experimental service is still active. Closing the manager leaves the service running. **Remove experimental engine** moves the Lab06 build to the trash and keeps earlier builds.

## Changes in 2.9.10

If WSM saves only some settings, compare the previous, requested and observed values. Reload from WSM before editing. The manager keeps accepted resources and asks for confirmation before saving again.

## Changes in 2.9.9

Use Tools to check local compatibility after updating WSM. The manager does not modify WSM or Reims.

- On a narrow window, use **Sections** on the left of the header. Resource controls come first in Settings. A valid resolution already saved by WSM is retained when changing CPU or RAM alone.
- **Tools → Compatibility** shows the manager, GTK, Libadwaita, kernel, available source metadata and three local API checks. Missing source trees, service or fields may leave a component unverified. Confirm installed binaries separately.
- For a missing app, clear search and the favorites filter, check system services and refresh the catalog when macOS is ready. SSH discovery, WSM registration and GNOME launchers are separate lists. Open apps in unsupported locations from the macOS desktop. A matching window title is only a hint.
- Shutdown remains available when the status is uncertain. After host suspend, refresh local data and check sharing. If mount permissions differ from the request, close files, disconnect and verify the host identity before reconnecting.
- Name a backup before clicking **Create**. Actions wait for the identity check. Percentages and time remaining refer to the current phase. Elapsed time spans the operation. Wait for the final message. On a pending operation, keep every indicated path and avoid direct launches via WSM or its shortcuts until recovery is complete.


## Startup and USB devices

WSM may restart macOS when switching modes. The manager checks guest and stream status while waiting. A running QEMU process does not confirm a usable session. Avoid starting another instance.

If **USB permissions** appears, identify the device before passing it through. Linux may depend on the Apple Bluetooth controller 05ac:828d. The manager neither installs udev rules nor disconnects peripherals automatically.

Cold starts check the running kernel for Reims vGPU (Linux 7.2 or newer) and compare MemAvailable with configured guest RAM. On restart, RAM is checked after shutdown. The VM stays off if insufficient memory is available.

In **Settings → iPhone, iPad and Bluetooth**, refresh the device list while WSM is running. Connect to a running guest or disconnect to return the device to Linux. Finish transfers first. WSM may attach Apple mobile devices automatically. Keep wired input available before transferring Bluetooth. Detection does not guarantee macOS driver support. The manager does not change host permissions. Keep host Bluetooth controllers used by Linux (HCI) attached to Linux.

## Before you install

This independent project uses the Linux port of [WSM for Windows](https://github.com/mxhm11cr/WSM). The manager does not install WSM or include macOS.

**macOS licensing.** Section 2B(iii) of the [macOS Tahoe 26 license](https://www.apple.com/legal/sla/docs/macOSTahoe.pdf) permits up to two additional virtual instances on an Apple-branded computer you own or control that already runs macOS. This permission covers only the purposes listed in that section and excludes non-Apple computers, even for personal use.

[Software, credits and licensing](THIRD_PARTY_NOTICES.md)

**AI-assisted development.** [@jesusgascon](https://github.com/jesusgascon) defined the features, tested the manager on Ubuntu and maintains the project. OpenAI’s ChatGPT helped generate and review code, tests and documentation.

## Features

| Page | What you can do |
| --- | --- |
| Overview | Open favorite registered apps, check guest state, host memory, disk space and QEMU usage. Switch between a windowed desktop, full screen and individual apps. |
| Applications | Browse a responsive cached catalog, star and filter favorites, search subfolders, optionally show system services and restore removed launchers. |
| Settings | Choose the language, resources and notifications. Set up file sharing and manage USB devices. |
| Backups | Copy an offline VM, check five hashes and two QCOW2 images, restore a trusted local copy, delete a selected backup after verifying another, or safely compact the primary QCOW2 image. |
| Tools | Check and install manager updates, roll back, read diagnostics, open logs and compare upstream source revisions. |
| Help | Open the installed guide, keyboard and permissions help, sharing assistant, changelog, diagnostics, GitHub Issues and About. |
| Experiments | Prepare Lab06, choose optional fixes for windows and wallpaper, check the active engine and record test results. |

## Install

Target environment: Ubuntu GNOME, Bash, Python 3.12 or later, GTK 4, Libadwaita 1.3 or later. Run inside your graphical session. Use your regular user for the installer.

```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 \
    desktop-file-utils libgtk-3-bin openssh-client git \
    qemu-utils xdg-user-dirs util-linux procps psmisc curl unzip
```

For a first installation without the integrated updater, use the exact approved commit in [the stable channel manifest on main](https://github.com/jesusgascon/wsm-gnome-manager/blob/main/update.json). Replace `<commit>` in `https://github.com/jesusgascon/wsm-gnome-manager/archive/<commit>.zip` with that full hash. The manifest is published separately, so a copy inside a source archive can point to an older version. If you already have 2.5.0 or later, use **Update**. Close the previous manager and disconnect its `~/Mac` mount before installing. Do not install an arbitrary ZIP of `main` as a stable release.

Extract the ZIP and open a terminal in the folder containing `instalar.sh`. Review the script before running it. Mount the disk containing WSM first, if it is external.

```bash
/usr/bin/python3 -B -m unittest -v && \
    bash instalar.sh && gtk-launch wsm-mantenimiento-local
```

Auto-detection searches the home directory and supported local filesystems mounted under `/media`, `/run/media` and `/mnt`, up to 10 directory levels (50,000 directories maximum). Hidden folders, backups, snapshots, symlink directories and network/cloud mounts are skipped. A valid installation must contain the live VM and the executable. If there are multiple matches, no match, or an unusual location, specify the trusted checkout containing `scripts/mac.sh` and `runtime` explicitly.

```bash
WSM_ROOT="/path/to/WSM" bash instalar.sh
```

The installer requires a mounted filesystem with a readable UUID, an executable `wsm` in `build/main/bin`, `build/bin` or `bin`, and both `vm.toml` and `disk.qcow2` in `runtime/reims-ctl/vms/wsm-default/`. It records the paths and volume IDs locally. **Tools → Detected WSM installation** shows the selected root. The manager does not silently select a different disk at runtime. It checks the GTK pages when a display is available. It does not install a system service.

## Integrated manager updates (2.5.0 and later)

- **Update** in the header or **Tools → Manager updates** checks the stable GitHub channel. The circular arrow **Refresh data** updates the local status instead.
- In **Settings → Manager updates**, choose automatic checks every 30 minutes, 1 hour (default), 6 hours, 24 hours or never. The first automatic check is shortly after opening; checks run in the background only while the manager is open. If a newer version is known, the header highlights **Update to VERSION**. It does not open a dialog or install automatically. A failed check is indicated separately and does not erase the last known available version. Manual checks remain available.
- The update and restart dialogs use a larger logical size adjusted to the current monitor. If the restart dialog is dismissed after installation or rollback, the header retains **Restart manager**. This only restarts the manager.
- If a newer version is available, review its notes and click **Install**. Confirm explicitly. The manager downloads an exact commit ZIP, validates SHA-256 for the listed files, runs offline tests and a GTK smoke check, and prepares a separate version directory. Only after these checks is the GNOME launcher replaced atomically.
- Disconnect `~/Mac` first in Settings → File sharing · macOS → Ubuntu. Sharing Ubuntu files with macOS is a separate setting; there is no need to change it for a manager update. The operation never runs sudo, reinstalls WSM, modifies macOS or stops the VM. Restart the manager when prompted.
- The previous compatible installations remain on disk. Select a version under **Rollback** and confirm. This also works if GitHub is unavailable; versions and local profiles must match. It only changes which manager GNOME opens.
- The stable channel trusts this repository and HTTPS. Checksums are published in that same repository, not independently signed. Treat GitHub account/repository compromise as a supply-chain risk. No development commits are installed automatically.
- If you return to 2.4.x, the integrated updater is no longer available. Keep the approved source ZIP of your retained 2.5.x version. With the manager closed and `~/Mac` disconnected, run `bash instalar.sh reactivar` from that version’s verified source, then reopen the launcher. This verifies the retained installation against the source before switching.

If a newly announced release is not displayed immediately, compare the installed version with [the published manifest](https://raw.githubusercontent.com/jesusgascon/wsm-gnome-manager/main/update.json), wait briefly and choose **Check again**. A network failure is different from being up to date. Do not bypass validation or manually edit the version number. Documentation-only commits on `main` do not create an app update: the approved package and hashes remain unchanged.

## Desktop experience (2.8.x)

- **Favorites:** star a card in Applications (the card stays in place and the star updates immediately), select **All** or **Favorites only** using the mutually exclusive filters, or launch favorites that already have a GNOME launcher from Overview. Removing a launcher does not delete the favorite; restore or register it explicitly from Applications. Favorites, notification and update-check preferences are stored per detected WSM installation, independently of the manager version.
- **Performance profiles:** open Settings, read the resource limits from WSM, and choose Economy, Balanced or Maximum. These are CPU/RAM suggestions based on host CPU affinity, total RAM and WSM's reported limits. They reserve at least 4 GiB or a quarter of host RAM, whichever is greater, when possible. Available RAM changes with other workloads; check Overview before saving. Profiles leave resolution unchanged. The saved profile is remembered per WSM installation if CPU and RAM still match; manual edits use Custom. **Save changes** is only available when something changes, including the selected profile. Reloading saved settings asks before discarding edits. Saved VM settings apply on the next boot. These are not CPU power-management modes or GPU acceleration modes.
- **GNOME notifications:** enable or disable in Settings. Explicit backups, restores, deletions, manual file connections/disconnections and manager installation/rollback generate generic completion/failure notifications without paths, filenames or private diagnostics. They require a running graphical notification service and optional `libnotify-bin`; in-app feedback remains available.
- **File sharing assistant:** open Settings → Desktop experience → Open assistant. It checks WSM, dependencies, mount ownership, the local folder, SSH trust and the authenticated connection when possible. It offers context-specific actions (copy the installation command, register identity via the catalog, connect read-only, inspect folders and safely disconnect). It does not install dependencies, bypass SSH verification, grant macOS permissions, delete files or force unmounts. Ubuntu-to-macOS sharing still requires its separate explicit confirmation.
- **Large screens:** the application catalog uses up to nine columns as space permits, with a wider responsive content area. Other pages use a moderate width to keep controls readable. GNOME controls logical size and HiDPI scaling; no forced desktop scaling is applied.

### Resource changes and VM restart

The WSM service must respond to read and save resources, but macOS itself does not have to be running. When the service is offline, use **Open WSM service** in Settings. It opens the original library and respects WSM’s existing automatic-start setting. Save changes while the VM is stopped, or save them while running and shut down/start again. CPU and RAM are not hot-plugged by this manager.

**Settings partially applied** means WSM accepted the CPU and RAM settings and the latest read shows those resources with a different resolution. **Settings unconfirmed** means the manager could not verify the full save. Compare the previous and requested values with the last read from WSM. Unavailable fields are marked **Unconfirmed**. These are stored settings. The running session and visible picture may differ.

Select **Reload from WSM** or close the warning and use **Reload saved settings**. Reloading only reads settings. Editing stays disabled until the read succeeds. Review all three values, select **Save changes** and confirm any manual correction. The manager does not automatically revert resources or restart macOS. Avoid simultaneous edits from other clients. WSM stores resources and display separately and another client can write between a read and a save.

In Overview, **Restart…** opens a boot-mode selector (window, fullscreen or apps). Save work and close shared files first. The manager disconnects its own Mac mount without forcing it, asks WSM to shut down the guest normally (keeping the service running), verifies the old VM has stopped and starts the chosen mode. It checks the new VM PID and WSM mode; guest applications may still be loading. If shutdown cannot be verified or the mount is busy, the new boot is not requested. Automatic read-only file connection, if enabled, may reconnect after boot.

**Test GNOME notifications:** enable the switch and click **Send test** in Settings → Desktop experience. This sends a harmless notification, without touching the VM or backups. Check GNOME’s notification center and Do Not Disturb.

### Help and desktop keyboard

**Return to GNOME without shutting down macOS.** With the GPU desktop focused, press **Ctrl+Alt+G**, release the keys and press **Alt+Tab**. If GNOME still does not respond, press **Super+Esc** to restore desktop shortcuts and try **Alt+Tab** again. The [WSM Linux shortcut](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/docs/LINUX.md#L25) releases the keyboard and leaves the full-screen desktop open. Avoid the GPU desktop close button, which can abruptly power off the VM.

**Switching to a window without restarting** still needs testing with Reims. Open GNOME **Settings → Keyboard → View and Customize Shortcuts → Windows**. Find [Toggle fullscreen mode](https://github.com/GNOME/mutter/blob/main/data/50-mutter-windows.xml#L10) and assign an unused shortcut if disabled. Try it with Reims focused after releasing the keyboard. If that fails, save your work and use **Overview → Restart… → Windowed**. This last step restarts macOS.

**Help → Keyboard and shortcuts** explains GNOME's permission to send desktop shortcuts to macOS on Wayland. Super acts as Command in the full desktop and Ctrl acts as Command in app mode. Review the permission in **Settings → Apps** if Reims-vGPU appears there. The manager leaves it unchanged. GNOME may ask again if it cannot identify the launcher.

Help opens the installed guides in a built-in GTK reader, including when macOS is off. Choose **View on GitHub** to open the online document in your browser. About displays the manager version, licence and third-party credits.

## Bidirectional file sharing

### Ubuntu → macOS

Open **Settings → File sharing · Ubuntu → macOS**. Review the warning before enabling access. Mac apps can read, change and delete files in your home folder and other accessible volumes, potentially including cloud folders. WSM remembers the setting. **Open in Finder** requests `~/Linux` and may start macOS. Save open files before switching access off. If the status is unknown, start WSM and click Refresh data.

### macOS → Ubuntu

Install the optional file sharing dependencies:

```bash
sudo apt install rclone fuse3 openssh-client iproute2 psmisc
```

1. Start macOS and refresh the Applications catalog to establish its SSH host identity. Setup checks retained compatible versions from 2.3.0 onwards for matching installation and volume IDs. If a port changes or verification fails, verify the port and host fingerprint independently before proceeding. Keep `known_hosts` intact.
2. Open **Settings → File sharing · macOS → Ubuntu**. Choose the folders and keep **Read-only** selected initially. Default folders: Desktop, Documents, Downloads, Movies, Music and Pictures.
3. Turn on the **macOS files** switch, then click **Open in Files** to browse `~/Mac` in Nautilus. **Check folders** verifies real SFTP directory access and displays a result for each folder.
4. To change folders or access mode, disconnect first. Read/write requires confirmation every time; direct VFS writes are used without writeback caching. Edit a local copy and copy it back rather than relying on arbitrary applications to edit a remote file in place.
5. Optional automatic connection retries in read-only mode while this manager is open and macOS is already running. It never starts macOS. An existing mount remains available if you close the manager. Disconnect explicitly before stopping the guest outside this manager. Turning the switch off explicitly also disables automatic connection. The switch reflects the confirmed mount, not merely the requested state.

Open **Permission help** for the current mount status, stored SSH identity, dependency checks and guided steps for macOS permissions. The help does not grant permissions. Since 2.4.2, a launcher timeout does not report failure when the exact expected mount and access mode are confirmed by Linux. If the mount is missing, check the private log at `${XDG_STATE_HOME:-$HOME/.local/state}/wsm-mantenimiento/mac-files/mount.log`.

The manager checks that SSH is bound to loopback, uses strict host verification and derives the additional public keys over that authenticated SSH connection. This avoids the rclone 1.60 compatibility issue with a literal `none` host-key file. It does not change remote login settings or grant Full Disk Access.

If Desktop, Documents or Downloads report **Protected by macOS**, see macOS System Settings → General → Sharing → Remote Login → Info. Full Disk Access for remote users grants broad permissions to authorized remote users; enable it only if needed and only on a trusted guest. Alternatively deselect protected folders. Read-only describes the Linux FUSE mount, not the underlying SSH account. Folder selection filters what Nautilus sees; it is not an SSH sandbox.

The manager reserves `~/Mac` for this feature only if empty and not already mounted. If a previous manual mount exists, close open files and unmount that specific mount yourself first (e.g. `fusermount3 -u "$HOME/Mac"` after verifying it with `findmnt --mountpoint "$HOME/Mac"`). If the FUSE 3 helper reports an entry missing from /etc/mtab, the manager tries the FUSE 2 helper if available, only for the same manager-owned mount. For a manual mount, recheck its exact source and current mount state; a normal privileged unmount may be needed. Never edit /etc/mtab or use forced or lazy unmounts as a workaround. It never unmounts unrelated mounts, overwrites existing files, or force-unmounts a busy volume. Mounting and folder access were manually demonstrated in an existing WSM guest; this release's full lifecycle must still be validated on the target system.

**Busy volume (2.4.3):** if a normal unmount reports the device is busy, the manager tries up to three times with brief intervals. It checks the original mount identity before retrying and does not force unmounts or terminate processes. The busy-volume dialog lists up to 24 process names and PIDs visible to the current user using optional `fuser` (package `psmisc`). No private file names or full command lines are included. Close the files or applications, then click **Retry**. If the mount was replaced, retry is refused. If the process list is incomplete, the dialog can copy a separate administrative diagnostic command; the manager never runs sudo itself. VM actions interrupted by a busy mount must be requested again.

## Screenshots

This gallery shows the 2.9.9 GTK4 interface in a test environment, before the seventh section, **Experiments**, was added. The build still displayed 2.9.8. Machine status, paths and update responses are simulated.

[![Overview with macOS running](docs/overview.webp)](docs/overview.webp)

| Applications | Settings and resource profiles |
| --- | --- |
| [![Application catalog and registered launchers](docs/apps.webp)](docs/apps.webp) | [![Virtual machine resources and profile](docs/settings.webp)](docs/settings.webp) |

| Backups | Tools |
| --- | --- |
| [![VM backup controls](docs/backups.webp)](docs/backups.webp) | [![Detected WSM installation and tools](docs/tools.webp)](docs/tools.webp) |

### Compact windows

| Section menu with the sidebar collapsed | WSM compatibility checks and local components |
| --- | --- |
| [![Section menu with the sidebar collapsed](docs/screenshots/sections.webp)](docs/screenshots/sections.webp) | [![WSM compatibility checks and local components](docs/screenshots/compatibility.webp)](docs/screenshots/compatibility.webp) |

[View all eight compact layouts, including dark mode and high contrast](docs/screenshots/README.md)

### Integrated update in the lab

| Simulated update available | Current version and rollback |
| --- | --- |
| [![Update available with release notes](docs/updates-available.webp)](docs/updates-available.webp) | [![Current version and rollback selector](docs/updates-current.webp)](docs/updates-current.webp) |

### Finder integration (earlier 2.3.0 example)

[![Finder shortcuts to the Ubuntu desktop, documents and downloads](docs/finder.webp)](docs/finder.webp)

## Operating notes

- Open **WSM Maintenance** in GNOME. Save guest work before mode changes. Switching modes may restart macOS. Resource settings apply on the next boot.
- The Applications page scans a running guest over local SSH. The first connection records its host key. Removed shortcuts are kept in `wsm-accesos-retirados` under the XDG data directory. Removal does not uninstall guest apps. WSM may regenerate shortcuts.
- **Compare versions** contacts GitHub for WSM and [Reims vGPU](https://github.com/steelbrain/reims-vgpu). It compares source commits, not binaries. Missing local history can prevent ordering revisions. It does not update upstream projects; use **Update** for this manager only.
- **Delete a backup (2.5.2):** stop macOS and WSM, select the exact backup in Backups and click **Delete…**. Check the name and size and confirm permanent deletion. Another independent complete copy must pass the five SHA-256 and QCOW2 checks first. The last backup cannot be deleted here. The selected folder must be a complete, direct child of the WSM backups directory on the original volume, without links or nested mounts. Since 2.5.3, the recognized legacy auxiliary entries `config/`, `kernel.txt` and `version-wsm.txt` are also allowed; they are deleted with the selected backup, not with the live WSM installation. Other top-level entries and non-VM backups are rejected. If deletion is interrupted, inspect the reported hidden `.eliminando-*` directory. Do not manipulate backups concurrently from another tool.
- **Before backup or restore**, stop macOS and the WSM service. Keep other launchers closed. Keep an independent backup. Restore requires a filesystem supporting `renameat2` exchange on the same volume. The backup covers the VM directory only. Global WSM configuration, SSH keys, launchers and installers are outside its scope.

### Changes in 2.9.8

The manager now accepts the two OVMF licence filenames listed below. Keep both files in place.

An unreadable location, an empty destination and incomplete backup folders have separate messages. Listing checks the layout and manifest. Use **Verify** for the five hashes and both disk images. Recheck the full path if a selection changes.

If a `.compactando-*` directory or a `.compactando-*.original` file remains, keep WSM and the guest stopped, including external launchers. Preserve the active machine and all these entries separately. The original disk may be inside the directory or in the adjacent file, even if the directory is gone. Check both images without repair and compare their contents and virtual capacity against an appropriate reference. Seek review before moving any uncertain state.

**Copy summary** omits raw doctor output. Review local details before sharing them. SFTP via rclone and FUSE ignores inherited `RCLONE_*` options and retains explicit confirmation for manual write access.

### Backup integrity and recovery · 2.9.7

Select a backup explicitly. Refresh keeps the same path and file identities even when a new backup or a recovery directory sorts first. If the selection changes or disappears, select again. Check the source and destination in the restore dialog.

Stop WSM and the guest, close disk viewers and keep an independently verified backup on another device. Copy and restore require GNU cp, fuser (psmisc), the same local mount and enough free space for the five logical file sizes plus 5 GiB. Restore requires atomic directory exchange. Only `disk.qcow2`, `opencore.qcow2`, `vm.toml`, `OVMF_CODE.fd` and `OVMF_VARS.fd` are activated. The checks accept complete 2.9.6 backups with the documented layout. Known legacy extras, an empty snapshots directory and a regular stale `qemu.pid` in a backup stay in the source. Never remove a live PID to bypass a check. Unknown items, links, special files and nested mounts stop the operation.

A manually renamed, visible backup can be verified and restored. Deletion retains the dated-name requirement. Recognized WSM state includes `OVMF-License.txt`, `OVMF-OvmfPkg-License.txt`, `wsm-profile`, `wsm-welcome-restart`, `qemu.pid.stale-<digits>`, `qemu.log` and `logs/` containing only QEMU or serial logs and rotations 1–4. These remain in the source. WSM can regenerate the profile marker and reapply NVMe settings. Check the trusted VM configuration and disk paths first. The five-file layout does not cover additional disk images.

The final verification phase measures bytes read across all five files. Once the read is complete, the manager rechecks identities and exchanges directories without further progress callbacks. Wait for a confirmed result.

**If interrupted, keep WSM stopped.** The manager blocks starts, restarts and indirect launch requests while a restore is pending. Shutdown and diagnostics remain available. Direct WSM launches, external shortcuts and existing browser sessions are outside this protection. Keep the selected backup, active directory, `.parcial-*`, `.restaurar-*`, `.pendiente-Anterior-*` and `Anterior-*` intact. A pending marker requires inspection even after the final rename. A new restore stage is named `.restaurar-<previous-directory-inode>-<random>`. Its checksum list, when complete, describes the previous machine. Before exchange that machine is active. After exchange it is under the stage, then under `Anterior-*`. Check the volume, directory identities, all five hashes and both images before moving anything or restarting. Older 2.9.6 stages use a different layout. Never infer success from names alone. See the [recovery procedure](GUIA.md#recuperación-de-una-restauración-interrumpida).

## Local files

The manager stores versioned installations in `~/.local/share/wsm-gtk-<version>/`. The GNOME launcher is `${XDG_DATA_HOME:-$HOME/.local/share}/applications/wsm-mantenimiento-local.desktop`. Language, desktop preferences and SFTP mount state use XDG configuration and state directories; see the [Spanish guide](GUIA.md#archivos-locales-y-configuración). Keep profiles, SSH identities and logs private. Lab06 stores its build and the last result for each combination in `~/.local/share/wsm-experiments/f809034-lab06/`. Results are shared across WSM profiles for that Linux user. The optional switch selection is saved separately per profile.

## Manual recovery of the bootstrap installation

Prefer visual rollback (2.5.0 or later). If the bootstrap manager cannot start, disconnect any macOS file mount created by this manager, close the manager and run from the same release directory:

```bash
bash instalar.sh revertir
```

This legacy command restores the launcher that existed immediately before the manual bootstrap if present and archives this manager directory under ~/.local/share. It is not the normal integrated rollback. It does not roll back guest changes. Restore any removed shortcuts first.

If another application edits the launcher during activation, the operation may stop. Keep the indicated files, including hidden `.wsm-launcher-*` files. Check the launcher target in `applications` and both version directories before retrying. Keep temporary files and older versions until the conflict is resolved. The file system must support Linux atomic exchange and rename without replacement.

## Local checks

```bash
bash -n instalar.sh
python3 -m compileall -q .
for mask in 0000 0002 0022 0077; do
    (umask "$mask"; python3 -B -m unittest -v) || exit 1
done
env -u LANGUAGE xvfb-run -a dbus-run-session -- bash check-gtk.sh
git diff --check
```

Run these commands from a development checkout. The GTK check uses temporary profiles in Spanish and English. Install Xvfb, xauth and D-Bus for this check. The disk tests need qemu-utils and psmisc. Report any skips. See [Contributing](CONTRIBUTING.md) for additional Lab06 checks, [validation and limitations](docs/VALIDATION.md) for recorded results and [the Spanish guide](GUIA.md#diagnóstico-y-reversión) for troubleshooting.

## Disk maintenance (2.9.0)

**Backups → Disk maintenance → Analyze disk** reports the virtual capacity, actual
allocated blocks and free host space. Shut down macOS and the original WSM
service, disconnect `~/Mac`, and do not start WSM or apps during the procedure.
Choose a current complete backup (creating a fresh one first is recommended).
The operation checks the backup's hashes and both QCOW2 images, rejects busy
or dependent images, snapshots, unexpected extra QCOW2 images and unsafe paths,
and requires a supported local Linux filesystem and temporary headroom plus 2 GiB.
It uses the bundled QEMU tools or the local `qemu-img`, and requires `fuser`
from psmisc. It converts the original to a temporary sparse image, checks it
and compares every guest-visible sector before an atomic exchange. The original
is kept until the exchange is confirmed and synced. If no reduction is possible,
it is kept unchanged. An interrupted or uncertain exchange leaves a hidden
`.compactando-*` file or directory for inspection. Keep every such entry and leave
macOS stopped until the retained and active images have been checked. No snapshots are removed.
Actual host free space can differ from the change in allocated image blocks,
for example on a CoW filesystem with snapshots.

This is not a virtual-capacity resize. Deleted APFS files may still contain
nonzero sectors. The manager does not write zeros to the guest or run guest TRIM.
To increase capacity, a future guided operation must enlarge the QCOW2 image
while offline, then safely extend the guest GPT/APFS container after boot
and verify the result. Shrinking is more dangerous: APFS and the partition table
must be safely reduced first, with a verified recovery copy. Not implemented.

## Wallpaper when switching desktop modes

The [Linux window reporter](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/src/wsm-runtime/src/window_streamer.cpp#L113-L129) can set the dark `~/Library/Application Support/WSM/backdrop.png` every time it starts, including during desktop sessions. Deleting the image only causes WSM to recreate it. Keep the [fourth Lab06 switch](#2917--keep-the-macos-wallpaper) on even in app mode to protect your choice when you return to the desktop. Check menus, window corners and translucent areas with a non-private test image. Dynamic wallpapers and multiple Spaces still need physical testing.

## 2.9.2: backup feedback and app-mode resolution

Copy full paths in Overview and Backups. The selected backup folder button opens that backup. Backup directory opens the parent folder.

An ellipsis in Overview indicates a pending request. A check mark appears on Apps Mode only when the QEMU PID, ready state and WSM mode flags agree. GPU desktop reports the mode returned by WSM. The saved window or full-screen preference cannot confirm the current presentation.

External launchers and direct WSM commands bypass manager locks. Avoid them during maintenance or pending recovery.

**Move backup directory.** Shut down macOS and WSM and disconnect macOS files. Click the pencil in Overview or Backups. Select a parent you own without shared write access outside WSM on the same volume. The manager verifies the latest backup and moves the entire `backups` directory, including auxiliary files, without merging. The path is saved per profile. To undo, select the WSM root before downgrading. If the directory is missing, check the mount and restart the manager. The VM and disk stay in place.

Overview distinguishes the detected active machine (`runtime/reims-ctl/vms/wsm-default`), its `disk.qcow2` and the separate backup directory. Restore retains the selected backup and keeps the previous active VM in an `Anterior-date-time` recovery folder; verify it before relying on it. The progress card shows the operation, current phase, progress bar and separate time fields. Elapsed time covers the whole operation; only SHA-256, conversion and comparison expose measured phase progress/estimated remaining time. Sparse copy and checks remain indeterminate (No estimate); the observed destination QCOW2 allocation is shown during copying. A zero-saving compaction is valid and retains the original; the result also shows the temporary image allocation.

## Black, blank or clipped app windows

Open **Check windows** or the **Recovery guide** in Help or Settings. The check is read-only. The guide never saves settings or restarts WSM. A connected reporter, a global frame count, a ready guest or a working SFTP mount cannot verify the picture. Finder sizes use macOS points. WSM window scaling and GNOME display scaling are separate settings.

1. Try Super and drag inside a window. Compare Finder and Calculator. Save work and finish transfers before switching modes, which may restart macOS. Compare the windowed desktop at the same GNOME scale. **Avoid the X on the GPU desktop**. It may cut VM power. Shut down from macOS or the manager.
2. Record both the saved setting and the actual macOS display size. Keep 1920×1080 if it works. To try it, select 1080p in Settings, review CPU and memory too, then explicitly save. Shut down macOS and WSM fully and gracefully before testing apps mode again. To revert, save the previous setting and repeat the shutdown.
3. After booting with the setting and testing the picture, clicks and dragging in apps mode, choose **Confirm picture**. The manager remembers your confirmation for this installation only. A setting read from WSM may still be pending. Saving preferences after reverting to 2.9.9 can erase this reminder.

The [WSM crop](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/src/wsm-runtime/src/window_streamer.cpp) depends on reported screen geometry and framebuffer dimensions. The Lab05 test with geometry and Finder enabled cannot establish which fix accounted for the result.

## License and scope

[MIT](LICENSE) covers the original manager code, documentation and SVG icon. See the [WSM license](docs/WSM-LICENSE.md) and [third-party notices](THIRD_PARTY_NOTICES.md) for upstream material. This project is independent and unaffiliated with Apple, GNOME, WSM or Reims. No guest images, firmware, standalone Apple icons, WSM or Reims binaries are distributed. Screenshots illustrate the interface. Third-party software and marks remain subject to their own terms. Use only software and environments you are authorized to use.

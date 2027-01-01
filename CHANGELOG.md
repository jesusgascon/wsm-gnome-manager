# Changelog

Each entry describes what was known at release time. See [validation](docs/VALIDATION.md#english) for later results and the [stable manifest](https://github.com/jesusgascon/wsm-gnome-manager/blob/main/update.json) for the version offered by the updater.

## 2.9.18 · Lab06 across restarts

Experiments keeps the selected switches while the manager stays open, including after a service stop or a failed check. You can enable **Remember selected fixes** for a running Lab06 session. If the service has stopped, enable the fixes again before starting macOS.

Overview warns about pending fixes and verifies the experimental engine and its combination across startup and restart. Help explains how to return to GNOME while macOS stays on. Reuse your Lab06 build from 2.9.17.

## 2.9.17 · macOS wallpaper and remembered fixes

Prepare Lab06 once under **Experiments**. **Keep the macOS wallpaper** prevents the window reporter from resetting the background in any mode. Choose a wallpaper in macOS after activation if WSM has already replaced it.

**Remember selected fixes** optionally preselects the four switches for this WSM profile. You still need to enable the fixes each time the service stops. Lab05 remains available for rollback with 2.9.16.

## 2.9.16 · Startup resolution

Sort the 12 presets and any profile-specific sizes by width and height. Show names alongside dimensions while keeping the WSM value and 1080p shortcut intact. Lab05 retains its three independent switches and reuses the 2.9.15 build.

## 2.9.15 · Live display changes in app mode

Lab05 updates **Black or cropped windows**. It reads the logical screen size from Core Graphics with an AppKit fallback and discards cached window crops when the logical or image size changes. **Check windows** shows the reported dimensions and source when available.

The RFB repaint and Finder focus switches remain independent. Switching to 4K in macOS Displays while apps are running still needs a physical test.

## 2.9.14 · Finder focus in app mode

Lab04 extends the optional **Duplicate Finder windows** switch. Clicking a covered point can trigger a window switch in macOS using Command + grave accent. The engine discards the intercepted click. A custom shortcut or a different keyboard layout may change the result. Test with empty folders.

**Check windows** compares the last Finder selection in GNOME with the front Finder window reported by macOS, using numbers local to the sample. Lab02 and Lab03 can be identified and stopped. Their results stay separate. Physical validation of Lab04 is pending.

## 2.9.13 · Duplicate Finder windows

The third switch in **Experiments** tries to hide a second copy of a Finder window inside another. It targets main Finder windows only. An area hidden in macOS may temporarily show the last available image or a flat background. Clipping after leaving full screen is still under investigation.

All three switches remain visible. During a session they show which fixes are active. **Check windows** counts overlapping Finder windows in macOS and flags negative horizontal positions. These are diagnostic clues.

## 2.9.12 · Guided window tests

Open **Experiments** and review the current engine and requirements. Follow the suggested step. A prepared engine is reused. Try **Black or cropped windows** first for geometry, then **Image does not refresh** for RFB. Switches apply to the next service session.

## 2.9.11 · Experiments

Both switches default to off. Dynamic geometry queries macOS screen dimensions again. RFB repaint requests a full frame after a resize. Both need physical testing. The original engine stays in place.

## 2.9.10 · Startup, window diagnostics and settings

- Show startup observations and keep overlapping launches blocked if the script outlives the wait.
- Add read-only graphics checks, manual recovery guidance and a user-confirmed display size. Blank or cropped app windows can still occur in WSM.
- Explain Linux Bluetooth usage and unavailable backups. Improve local help and Spanish diagnostic messages.
- Report partially saved settings and require a reload before correction. Avoid automatic CPU and RAM rollback.
- Check launcher identity during installation and preserve conflicting edits during updates and rollback. Strengthen checks on preferences, mounts and backup operations.

## 2.9.9 · Adaptive GNOME interface and WSM compatibility

- Adapt navigation and secondary dialogs to small screens and larger text. Keep recovery paths and dialog actions accessible. Group resource controls first.
- Distinguish VM readiness, pause, transitions and unconfirmed states. Verify local QEMU identity, tolerate partial optional responses and report local API capabilities.
- Index desktop launchers by bundle, isolate broken entries and filter the existing cards. Keep valid upstream resolutions when editing resources.
- Check backup selections off the GTK thread. Retain all disk integrity checks. Avoid reporting a completed phase too early.
- Harden SSH identity migration, mount permissions, update locking and manual launcher replacement. Add offline and GTK regression coverage.

Physical validation on GNOME Wayland, USB and SSH remains pending.


## 2.9.8 · Disk integrity and backup compatibility

- Recognize two exact OVMF licence filenames as source-only auxiliaries. Keep the five-file restore contract.
- Distinguish an empty backup destination from a listing error. Keep shutdown available on ambiguous probes.
- Check launch requirements for Finder and require an explicit success response when adding an application.
- Confirm closing with pending resource settings, check the desktop launcher before restarting, label shared folders and evict obsolete catalogue icons.
- Check the verified compaction output again before exchanging disks. Preserve uncertain exchanges for inspection, block starts and sync both parents when moving backups.
- List backup layouts off the GTK thread. Flag incomplete folders, keep long names from widening the window and ignore stale results after closing.
- Check WSM library auto-start conditions and the accepted job identifier for built-in apps. Use a single status probe and copy a diagnostic summary without raw output.
- Recheck the update target before switching launchers, guard manual rollback and preserve matching SSH trust from retained installations.
- Keep SFTP filters on every allowed folder, isolate rclone options, tighten automatic installation discovery and preserve long Unicode favorites.

## 2.9.7 · Backup and restore integrity

- Coordinate launches and maintenance on the installation directory, even before the first backup or after moving the backup folder.
- Block manager-initiated starts and restarts during unresolved restores, including launch requests through the app catalogue, Finder, library and local web UI. Keep shutdown and diagnostics available.
- Retain a pending marker across the final rename. Show byte progress for the final integrity read before checking identities and exchanging directories.
- Accept identified WSM runtime files without activating them. Recognize historical recovery folders and verify or restore manually renamed backups without relaxing deletion checks.

- Pin the selected backup across refreshes and confirmations. Require a fresh selection if it changes or disappears.
- Copy only the five verified VM files. Leave known legacy metadata and stale PID files in the original backup. Refuse unknown objects, links, nested mounts, ambiguous service state and busy files.
- Recheck hashes and identities before exchanging directories, sync data and parents, and retain the previous VM in recoverable staging until publication without replacement.
- Apply private permissions at application entry points without changing the importing process's umask. Exercise real descriptors, sparse copies, QCOW2 restores, interruption handling and GTK selection in the lab.

## 2.9.6 · Startup checks and USB devices

- Check host kernel and available RAM before cold launches. Check RAM again after stopping for restart.
- List and switch WSM Apple and Bluetooth USB devices with confirmation and a fresh device check.

## 2.9.5 · Operation progress

- Present task progress in a native card with separate operation and phase labels, phase percentage, elapsed time and estimated phase time remaining.
- Keep the animated bar and explicitly show when no estimate is available. Preserve normal status messages outside the panel.

## 2.9.4 · Boot mode heading

- Add a dedicated Boot mode heading above the three launch buttons in Overview.

## 2.9.3 · Backup directory

- Separate restart and shutdown in the VM header.
- Highlight the requested launch mode while starting, then mark the detected mode instead of always highlighting Window.

- Move backups within the same volume from Overview or Backups. Keep the active VM and disk paths read-only in Overview.

## 2.9.2 · Storage locations

- Group paths in native rows on Overview and Backups. Copy full paths or open the active folder, backup directory or selected backup directly.

## 2.9.1 · Backup feedback and local help

- Show the detected active VM directory, disk path and separate backup location in Overview and Backups. Identify recovery backups created on restoration.
- Show elapsed time and measured progress/phase ETA for SHA-256, QEMU conversion and disk comparison; retain indeterminate progress for sparse copy and checks with no measurable progress. Show the observed destination allocation during copying.
- Explain zero savings after compaction and display the temporary image allocation. Preserve the existing safety checks.
- Group navigation and show local documentation in GTK without active HTML; use local packaged screenshots and a separate GitHub link.
- Add a 1080p selection shortcut without automatic writes. Document the app-mode resolution issue and a reversible troubleshooting path; no upstream fix has been validated.

## 2.9.0 · Disk maintenance and desktop refinements

- Offline QCOW2 analysis and compaction with verified backup, checks for snapshots
  and open disk references, sparse conversion, integrity check and data comparison,
  atomic exchange and recovery staging. No resize and no automatic guest cleanup.
- Performance preset follows verified saved CPU/RAM, is remembered per installation,
  and returns to Custom for manual changes.
- Save is disabled without pending changes. Reading settings asks before discarding
  edits; incidental refreshes preserve them.
- Application filter controls wrap together with the adjacent system-services switch.
- Documented upstream backdrop behavior and the safe two-stage approach to virtual disk resizing.

## 2.8.2 · Updates, help and visible filters

- Check the stable channel in the background at a configurable interval; highlight a newer version without opening a dialog or installing it. Distinguish network errors from successful checks.
- Improve update and restart dialogs for different screen sizes; keep the restart action available after dismissing the confirmation.
- Use mutually exclusive All and Favorites only filters with visible selection.
- Add Help, About, keyboard/Wayland guidance, local documentation and explicit project links. No host shortcut permission is changed.
- Extend offline tests and GTK smoke checks.

## 2.8.1 · Desktop refinements and VM restart

- Update favorite stars and Overview shortcuts in place; only rebuild the filtered list after removing a favorite.
- Replace the manual Mac-files action with a switch that reflects the confirmed mount state, retaining write confirmations and safe unmount safeguards.
- Distinguish an offline WSM service from a stopped VM, offer access to the original library and verify saved resources through WSM itself.
- Add a VM restart dialog with window, fullscreen and individual apps modes; disconnect safely and require verified shutdown before starting.
- Add an explicit native notification test and separate the optional backup name field from the create row.
- Extend offline and GTK regression coverage; preserve the stable updater and per-installation preferences.

## 2.8.0 · Desktop experience

- Star applications, filter favorites and launch registered favorites from Overview. Persist favorites and notification settings per WSM installation.
- Suggest economy, balanced and maximum CPU/RAM profiles using host resources and reported WSM limits, with explicit saving for the next boot.
- Optional native GNOME completion/failure notifications for important operations, without private paths or filenames.
- Add a non-destructive file sharing assistant with actionable checks and safe read-only connection.
- Expand the responsive catalog to up to nine columns on wide displays; retain compact readable settings.
- Preserve the existing updater and backup safeguards; add offline and GTK regression coverage for desktop features.

## 2.5.3 · Legacy backup compatibility

- Recognize complete legacy VM backups containing the optional `config/`, `kernel.txt` and `version-wsm.txt` entries alongside `SHA256SUMS` and `wsm-default/`. The prior exact layout check incorrectly rejected these backups.
- Preserve the verified remaining-backup requirement, original-volume checks, mount and link rejection, and the live VM. Reject unrelated top-level entries and GNOME-only backups.
- Report the precise reason for invalid layouts and clarify that deleting a backup deletes its entire selected directory, including auxiliary files.
- Add regression tests for the reported layout, retained legacy backups, unrelated data, links, mounts, special files and incomplete backups.

## 2.5.2 · Guarded backup deletion

- Add a destructive **Delete…** action to Backups with the exact selected name, size and explicit confirmation.
- Reject the last backup, dependent live disks, changed directories, links, nested mounts and concurrent manager backup operations. Verify another complete backup before deleting.
- Refresh the list and report the retained verified copy. Keep any interrupted deletion in an explicitly reported hidden folder.
- Add offline regression tests and an isolated GTK interaction test. The 2.5.1 screenshots remain historical examples.

## 2.5.1 · GTK progress compatibility

- Replace deprecated Gtk.Widget.show()/hide() calls on the progress indicator with set_visible().
- Exercise the progress lifecycle in GTK smoke checks, including successful and failed tasks, and fail if either deprecated method emits a warning.
- First patch release delivered through the integrated updater introduced in 2.5.0.
- Documentation refresh on 29 December 2026: real 2.5.1 screenshots, bilingual setup and update guidance, troubleshooting and [validation record](https://github.com/jesusgascon/wsm-gnome-manager/blob/main/docs/VALIDATION.md). Documentation only; the approved 2.5.1 commit and manifest are unchanged.

## 2.5.0 · Integrated manager updates

- Give the header Update button a dedicated stable-channel checker; retain Refresh data separately.
- Native bilingual version, release notes, explicit installation, progress, restart and rollback dialogs.
- Download a fixed Git commit, verify per-file SHA-256, run offline and GTK checks, and atomically switch the launcher only after preparing a separate version directory.
- Preserve compatible versions and SSH trust, refuse active file mounts and modified launchers, and support rollback without network access. No sudo or changes to WSM or the guest.
- Publish the stable channel separately after CI passes. Checksums rely on the same repository trust; independent signing is not included.

## 2.4.3 · Safe busy-volume handling

- Retry a normal FUSE unmount up to three times when Linux reports a busy device; stop if the mount identity changes or another error occurs. Retain the mount record when it remains connected. Never force or lazily detach.
- Add a dedicated visual busy-volume dialog with best-effort process names and PIDs (optional `fuser`, no privilege escalation or process termination), copyable diagnostics, and manual retry limited to the original mount. Other interrupted VM operations must be requested again.
- Preserve compatible SSH trust records from 2.4.2. Add regression tests for busy retries, mount replacement, optional diagnostics, and the GTK retry action.

## 2.4.2 · Connection feedback and visual permission help

- Reconcile rclone launcher timeouts with the actual Linux mount; accept only the unique manager-owned FUSE mount with the requested access mode. Report genuine failures and preserve ownership records for safe recovery.
- Avoid waiting for inherited output pipes when starting a background rclone mount. Preserve the observed connection state during automatic retries.
- Replace the plain permission text dialog with a native, scrollable Libadwaita guide: connection state, stored SSH identity, dependencies, macOS permissions, safe access modes, and direct folder diagnostics. Provide copyable instructions in Spanish and English.
- Preserve trusted SSH pins on upgrade from 2.4.1 where the installation and volume IDs match. Add mount reconciliation and launcher regression tests and exercise the help window in GTK smoke checks.

## 2.4.1 · Installation and mount helper fixes

- Set private file permissions explicitly in SSH trust test fixtures, independent of the shell umask. Keep runtime validation unchanged; reject group- or world-writable host pin files.
- Recognize a missing FUSE mount-table entry, verify the mount is unchanged before trying the legacy FUSE helper and never force a busy mount.
- Improve visual feedback for an existing unsafe SSH identity and reuse trusted pins from 2.4.0 or 2.3.1.
- Add regression tests for unsafe host pins and FUSE helper failures.

## 2.4.0 · Bidirectional file sharing

- Native Settings controls for macOS-to-Ubuntu SFTP mounts, folder selection, access mode, connection status, diagnostics and automatic read-only connection.
- Use verified local SSH host keys with rclone, including additional keys learned through an authenticated session for compatibility with older rclone versions.
- Read-only by default; confirm each writable mount, without deferred writeback. No implicit remote permission changes.
- Protect existing directories and unrelated mounts. Disconnect manager-owned mounts before guest mode changes, backup or restore.
- Preserve trusted host pins on upgrade from 2.3.1 for the same installation. Spanish and English UI and documentation.
- Add offline mount/SSH regression tests and GTK connection-state checks.

## 2.3.1 · Portable discovery

- Discover WSM in nested home directories and mounted local data volumes without hard-coded workstation paths.
- Skip backups, symbolic links and network/cloud mounts; require an explicit root for ambiguous results.
- Pin the detected root during installer checks and display it in Tools.
- Avoid duplicated running-state text and add offline discovery regression tests.

## 2.3.0 · File sharing

- Restore the purple gear in GNOME and Overview.
- Confirm sharing changes and verify the WSM state. Open Finder without granting access implicitly.

## 2.2.3 · First public preview

- Portable WSM root detection and explicit `WSM_ROOT` for external drives.
- Original SVG icon, public application IDs and removal of workstation-specific paths.
- Spanish and English UI, app catalog, GNOME shortcuts, diagnostics and source comparison.
- User-level installation and rollback. The installer refuses to run as root.
- The manager rejects symbolic links at the backup root and incomplete verification sets.
- Offline tests and bilingual documentation.

Earlier versions were local prototypes. This release does not bundle or update the guest runtime.

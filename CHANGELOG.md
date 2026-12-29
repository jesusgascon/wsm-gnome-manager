# Changelog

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

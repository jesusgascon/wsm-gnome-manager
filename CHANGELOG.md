# Changelog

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

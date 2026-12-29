"""Portable discovery tests, with no access to the actual mount table."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import equipo


class Discovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.home = self.base / 'home'
        self.home.mkdir()
        self.disk = self.base / 'external'
        self.disk.mkdir()
        self.table = {self.home: 'ext4', self.disk: 'ext4'}
        for mock in (
            patch.dict(os.environ, {}, clear=True),
            patch.object(equipo.Path, 'home', return_value=self.home),
            patch.object(equipo, 'mounts', return_value=self.table),
            patch.object(equipo, 'search_roots', return_value=[self.home, self.disk]),
            patch.object(equipo, 'device', return_value='mock-uuid'),
        ):
            mock.start()
            self.addCleanup(mock.stop)

    def installation(self, root):
        vm = root / equipo.VM_REL
        vm.mkdir(parents=True)
        for name in ('vm.toml', 'disk.qcow2'):
            (vm / name).touch()
        (root / 'build/main/bin').mkdir(parents=True)
        (root / 'build/main/bin/wsm').touch(mode=0o700)
        return root

    def test_home(self):
        root = self.installation(self.home / 'WSM-linux-port')
        self.assertEqual(equipo.detect()['root'], str(root))

    def test_external_nested_with_spaces(self):
        root = self.installation(self.disk / 'Virtual machines' / 'nested' / 'WSM')
        self.assertEqual(equipo.detect(), dict(root=str(root), uuid='mock-uuid', vm_uuid='mock-uuid'))

    def test_backups_and_incomplete_installations_ignored(self):
        root = self.installation(self.disk / 'WSM')
        self.installation(self.home / 'backups' / 'WSM')
        self.installation(self.home / 'Incomplete')
        (self.home / 'Incomplete' / equipo.VM_REL / 'disk.qcow2').unlink()
        # The backup layout reported by the user is not a live runtime.
        backup = self.disk / 'backups' / 'Tahoe' / 'wsm-default'
        backup.mkdir(parents=True)
        (backup / 'vm.toml').touch()
        self.assertEqual(equipo.detect()['root'], str(root))

    def test_multiple_candidates_requires_explicit_selection(self):
        a = self.installation(self.home / 'WSM')
        b = self.installation(self.disk / 'WSM')
        with self.assertRaises(RuntimeError) as err:
            equipo.detect()
        self.assertIn(str(a), str(err.exception))
        self.assertIn(str(b), str(err.exception))
        with patch.dict(os.environ, WSM_ROOT=str(b)):
            self.assertEqual(equipo.detect()['root'], str(b))

    def test_bad_override_does_not_fall_back(self):
        self.installation(self.home / 'WSM')
        with patch.dict(os.environ, WSM_ROOT=str(self.base / 'missing')):
            with self.assertRaisesRegex(RuntimeError, 'WSM_ROOT'):
                equipo.detect()

    def test_network_mount_and_symlink_not_traversed(self):
        cloud = self.home / 'Cloud'
        self.installation(cloud / 'WSM')
        self.table[cloud] = 'fuse.rclone'
        elsewhere = self.installation(self.base / 'Elsewhere' / 'WSM')
        (self.home / 'Alias').symlink_to(elsewhere, target_is_directory=True)
        with self.assertRaisesRegex(RuntimeError, 'No se encontró'):
            equipo.detect()

    def test_no_candidate(self):
        with self.assertRaisesRegex(RuntimeError, 'WSM_ROOT'):
            equipo.detect()

    def test_search_limit(self):
        (self.home / 'a').mkdir()
        with patch.object(equipo, 'MAX_DIRS', 1):
            with self.assertRaisesRegex(RuntimeError, 'límite'):
                equipo.detect()

    def test_mount_root_selection(self):
        # Exercise the real selection function, without touching live disks.
        table = {
            Path('/'): 'ext4',
            self.home / 'Cloud': 'fuse.rclone',
            Path('/run/media/user/external'): 'ext4',
            Path('/media/other disk'): 'xfs',
            Path('/mnt/remote'): 'nfs',
            Path('/mnt/local'): 'btrfs',
            Path('/boot'): 'vfat',
        }
        original = SEARCH_ROOTS
        self.assertEqual(set(original(self.home, table)),
                         {self.home, Path('/run/media/user/external'),
                          Path('/media/other disk'), Path('/mnt/local')})


SEARCH_ROOTS = equipo.search_roots

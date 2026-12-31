"""Portable discovery tests, with no access to the actual mount table."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import equipo


class MountResults(unittest.TestCase):
    def test_invalid_table_does_not_enable_discovery(self):
        for data in ('[]', '[null]', '[{"fstype":"ext4"}]',
                     '[{"target":"relative","fstype":"ext4"}]',
                     '[{"target":"/","fstype":null}]'):
            with self.subTest(data=data), patch.object(equipo.subprocess,'run') as run:
                run.return_value.stdout='{"filesystems":'+data+'}'
                with self.assertRaisesRegex(RuntimeError,'WSM_ROOT'):
                    equipo.mounts()

    def test_mixed_mount_types_are_never_assumed_local(self):
        import json
        for order in (('nfs','ext4'),('ext4','nfs')):
            entries=[dict(target='/lab',fstype=fs) for fs in order]
            entries.append(dict(target='/independent',fstype='ext4'))
            with patch.object(equipo.subprocess,'run') as run:
                run.return_value.stdout=json.dumps(dict(filesystems=entries))
                table=equipo.mounts()
            self.assertFalse(equipo.local_mount(Path('/lab/WSM'),table))
            self.assertTrue(equipo.local_mount(Path('/independent'),table))

    def test_no_ambiguous_volume_id(self):
        with patch.object(equipo.subprocess,'run') as run:
            run.return_value.returncode=0
            run.return_value.stdout='disk-a\ndisk-b\n'
            with self.assertRaises(RuntimeError):
                equipo.device(Path('/lab'))
            run.return_value.stdout='disk-a\n'
            self.assertEqual(equipo.device(Path('/lab')),'disk-a')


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
        with self.assertRaisesRegex(RuntimeError, 'No se encontró|No valid WSM installation'):
            equipo.detect()

    def test_auto_discovery_rejects_linked_required_paths(self):
        for i, rel in enumerate(('runtime', equipo.VM_REL, equipo.VM_REL/'disk.qcow2',
                                 'build/main/bin', 'build/main/bin/wsm')):
            with self.subTest(path=rel):
                root = self.installation(self.home/str(i))
                path = root/rel
                moved = self.base/str(i)
                path.rename(moved)
                path.symlink_to(moved)
                self.assertFalse(equipo.discover([root], self.table))

    def test_remote_mount_inside_required_paths(self):
        root = self.installation(self.disk/'WSM')
        for path in (root/'runtime', root/equipo.VM_REL, root/'build/main'):
            with self.subTest(path=path):
                self.assertFalse(equipo.discover([root], {**self.table, path:'fuse.rclone'}))
        self.assertEqual(equipo.discover([root], {**self.table, root/equipo.VM_REL:'ext4'}), {root})

    def test_nested_candidates_are_ambiguous(self):
        first=self.installation(self.home/'WSM')
        second=self.installation(first/'test'/'WSM')
        with self.assertRaisesRegex(RuntimeError,'WSM_ROOT') as err:
            equipo.detect()
        self.assertIn(str(second),str(err.exception))

    def test_search_roots_excludes_hidden_or_backup_volumes(self):
        visible=self.home/'local'
        table={self.home:'ext4', visible:'ext4', self.home/'.old'/'disk':'ext4',
               self.home/'backups'/'disk':'xfs', self.home/'runtime':'ext4'}
        self.assertEqual(set(SEARCH_ROOTS(self.home,table)),{self.home,visible})

    def test_no_candidate(self):
        with self.assertRaisesRegex(RuntimeError, 'WSM_ROOT'):
            equipo.detect()

    def test_search_limit(self):
        (self.home / 'a').mkdir()
        with patch.object(equipo, 'MAX_DIRS', 1):
            with self.assertRaisesRegex(RuntimeError, 'límite|search limit'):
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

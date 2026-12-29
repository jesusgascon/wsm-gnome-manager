"""Offline regression tests. No real guest, desktop, account or network."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import equipo
import idioma

class Manager(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        with patch.object(equipo, 'profile', return_value={'root':str(self.root)}):
            import motor
        self.m = motor

    def test_languages(self):
        self.assertEqual(idioma.detect({'LANG':'es_ES.UTF-8'}), 'es')
        self.assertEqual(idioma.detect({'LANGUAGE':'en:es'}), 'en')

    def test_catalog(self):
        p = '/System/Applications/Utilities/Terminal.app'
        data = (p+'\0id\0')*2
        self.assertEqual(self.m.parse_scan(data.encode()), [('id','Terminal',p)])
        self.assertTrue(self.m.supported(p))
        self.assertFalse(self.m.supported('/Applications/../Other.app'))
        self.assertTrue(self.m.service('/System/Library/CoreServices/Applications/X.app'))

    def test_diagnostics(self):
        self.assertEqual(len(self.m.diagnostics('[ok  ] KVM ready\n[note] Audio off')),2)

    def test_shortcut_roundtrip(self):
        d = self.root
        name = 'WSM.App.org.example.Test.desktop'
        menu = d/'applications'/name
        desk = d/'Desktop'/'Test.desktop'
        for p in (menu, desk):
            p.parent.mkdir()
            p.write_text('[Desktop Entry]\nExec=example Test\n')
        items = [name]
        def write(values):
            items[:] = values
        with patch.object(self.m,'desktop_folder',return_value=desk.parent), patch.object(self.m,'members',side_effect=items.copy), patch.object(self.m,'write_members',side_effect=write):
            self.m.shortcut(d,name)
            self.assertFalse(menu.exists() or desk.exists() or items)
            desk.write_text('new')
            with self.assertRaises(ValueError):
                self.m.shortcut(d,name,True)
            self.assertEqual(desk.read_text(),'new')
            desk.unlink()
            self.m.shortcut(d,name,True)
            self.assertEqual(menu.read_bytes(),desk.read_bytes())
            self.assertEqual(items,[name])

    def test_detect(self):
        vm = self.root/'runtime/reims-ctl/vms/wsm-default'
        vm.mkdir(parents=True)
        for f in ('vm.toml','disk.qcow2'):
            (vm/f).touch()
        (self.root/'bin').mkdir()
        (self.root/'bin/wsm').touch(mode=0o700)
        with patch.dict(os.environ, WSM_ROOT=str(self.root)), patch.object(equipo,'device',return_value='mock'):
            self.assertEqual(equipo.detect()['vm_uuid'],'mock')
            (vm/'disk.qcow2').unlink()
            with self.assertRaises(RuntimeError):
                equipo.detect()

    def test_invalid_backup(self):
        with patch.object(self.m,'check'),patch.object(self.m,'back',self.root):
            with self.assertRaises(ValueError):
                self.m.verify(self.root/'missing')

class Sharing(unittest.TestCase):
    setUp = Manager.setUp

    def test_change_and_verify(self):
        flag = self.root / 'runtime/config/share-off'
        flag.parent.mkdir(parents=True)
        for enabled in (True, False):
            if not enabled:
                flag.touch()
            with patch.object(self.m, 'root', self.root), patch.object(self.m, 'check'), patch.object(
                self.m, 'api', side_effect=[{'ok': True}, {'enabled': enabled, 'mac_path': '~/Linux'}]
            ) as api:
                self.m.set_share(enabled)
                self.assertEqual(api.call_args_list, [(('share', 'on' if enabled else 'off'),), (('share',),)])

    def test_finder_post(self):
        with patch.object(self.m, 'check'), patch.object(self.m, 'api',side_effect=[
                {'enabled':True,'mac_path':'~/Linux'}, {'ok':True}]) as api:
            self.m.open_finder()
            api.assert_called_with('fs/open', '')

    def test_no_implicit_access(self):
        for state in (False, None, 'false'):
            with patch.object(self.m,'check'), patch.object(self.m,'api',return_value={'enabled':state,'mac_path':'~/Linux'}) as api:
                with self.assertRaises(RuntimeError):
                    self.m.open_finder()
                api.assert_called_once_with('share')

    def test_mismatch(self):
        with patch.object(self.m,'check'), patch.object(self.m,'api',side_effect=[
                {'ok':True},{'enabled':False,'mac_path':'~/Linux'}]):
            with self.assertRaises(RuntimeError):
                self.m.set_share(True)

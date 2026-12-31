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

class OperationFeedback(unittest.TestCase):
    setUp = Manager.setUp

    def test_hash_progress_matches_original(self):
        path = self.root/'hash'
        path.write_bytes(b'a' * (9*2**20))
        progress = []
        self.assertEqual(self.m.sha(path, progress.append), self.m.sha(path))
        self.assertEqual(progress[-1], 1)
        self.assertEqual(progress, sorted(progress))
        self.assertGreater(len(progress), 1)

    def test_qemu_progress_parser(self):
        self.assertIsNone(self.m.qemu_progress(b'checking'))
        self.assertEqual(self.m.qemu_progress(b' (4.50/100%)\r (80.00/100%)\r'), .8)
        self.assertEqual(self.m.qemu_progress(b'(100.00/100%)'), 1)

    def test_stream_progress_and_error(self):
        import sys
        values = []
        self.m.run(sys.executable, '-c',
                   "import time; print('(20.00/100%)',flush=True);time.sleep(.4);print('(100.00/100%)',flush=True)",
                   progress=values.append)
        self.assertEqual(values, [.2, 1])
        with self.assertRaisesRegex(RuntimeError,'failed'):
            self.m.run(sys.executable,'-c',"raise SystemExit('failed')",progress=values.append)
        with self.assertRaises(self.m.sp.TimeoutExpired):
            self.m.run(sys.executable,'-c','import time; time.sleep(3)',timeout=.1,progress=values.append)

    def test_copy_reports_destination_allocation(self):
        import shutil
        if not shutil.which('cp'):
            self.skipTest('GNU cp unavailable')
        src, dst = self.root/'src', self.root/'dst'
        src.mkdir()
        (src/'disk.qcow2').write_bytes(b'data' * 1024)
        events=[]
        with patch.object(self.m.shutil,'disk_usage',return_value=type('Usage',(),{'free':20*2**30})()):
            self.m.copy(src,dst,lambda *event: events.append(event))
        self.assertEqual((dst/'disk.qcow2').read_bytes(),(src/'disk.qcow2').read_bytes())
        self.assertTrue(events)
        self.assertTrue(all(len(event)==1 for event in events))

    def test_restore_keeps_selected_and_previous(self):
        import shutil
        vm, back = self.root/'vm', self.root/'backups'
        vm.mkdir()
        selected = back/'Tahoe-20261229-224758'
        (selected/'wsm-default').mkdir(parents=True)
        for name in self.m.files:
            (vm/name).write_bytes(b'current')
            (selected/'wsm-default'/name).write_bytes(b'restored')
        (selected/'SHA256SUMS').write_text(''.join(
            self.m.sha(selected/'wsm-default'/n)+'  '+n+'\n' for n in self.m.files))
        events=[]
        def fake_run(*args, **kwargs):
            return '{"format":"qcow2"}' if args[1]=='info' else ''
        with patch.object(self.m,'vm',vm), patch.object(self.m,'back',back), \
                patch.object(self.m,'offline'), patch.object(self.m,'check'), \
                patch.object(self.m,'run',side_effect=fake_run), \
                patch.object(self.m,'copy',side_effect=lambda src,dst,progress: shutil.copytree(src,dst)):
            self.m.restore(selected,lambda *event: events.append(event))
            previous, = list(back.glob('Anterior-*'))
            self.m.verify(previous)
            self.m.verify(selected)
            for name in self.m.files:
                self.assertEqual((vm/name).read_bytes(),b'restored')
                self.assertEqual((selected/'wsm-default'/name).read_bytes(),b'restored')
                self.assertEqual((previous/'wsm-default'/name).read_bytes(),b'current')
            self.assertTrue(any(len(event)==2 for event in events))

class Resources(unittest.TestCase):
    setUp = Manager.setUp

    def state(self, running=False, cpu=6, ram=5120):
        return dict(running=running, cpus=cpu, memory_mib=ram, max_cpus=8, max_mib=12288)

    def test_save_while_guest_off_or_on(self):
        for running in (False, True):
            with patch.object(self.m,'check'), patch.object(self.m,'api',side_effect=[
                self.state(running), {'resolution':'1920x1080'}, {'ok':True}, {'ok':True},
                self.state(running,4,8192), {'resolution':'2560x1440'}
            ]) as api:
                self.m.configure(4,8192,'2560x1440')
                self.assertEqual(api.call_args_list, [
                    (('settings/resources',),), (('settings/display',),),
                    (('settings/resources','4 8192'),), (('settings/display','2560x1440'),),
                    (('settings/resources',),), (('settings/display',),)])

    def test_unchanged_never_posts(self):
        with patch.object(self.m,'check'), patch.object(self.m,'api',side_effect=[
            self.state(), {'resolution':'1920x1080'}, self.state(), {'resolution':'1920x1080'}
        ]) as api:
            self.m.configure(6,5120,'1920x1080')
            self.assertTrue(all(len(c.args)==1 for c in api.call_args_list))

    def test_offline_never_posts(self):
        with patch.object(self.m,'check'), patch.object(self.m,'api',side_effect=OSError('offline')) as api:
            with self.assertRaises(OSError):
                self.m.configure(4,8192,'1920x1080')
            api.assert_called_once_with('settings/resources')

    def test_resources_rejected_never_write_display(self):
        with patch.object(self.m,'check'), patch.object(self.m,'api',side_effect=[
            self.state(), {'resolution':'1920x1080'}, {'ok':False}
        ]) as api:
            with self.assertRaises(RuntimeError):
                self.m.configure(4,8192,'2560x1440')
            self.assertEqual(api.call_count,3)

    def test_display_rejected_rolls_back_resources(self):
        with patch.object(self.m,'check'), patch.object(self.m,'api',side_effect=[
            self.state(), {'resolution':'1920x1080'}, {'ok':True}, {'ok':False}, {'ok':True}
        ]) as api:
            with self.assertRaises(RuntimeError):
                self.m.configure(4,8192,'2560x1440')
            api.assert_called_with('settings/resources','6 5120')

    def test_confirm_readback(self):
        with patch.object(self.m,'check'), patch.object(self.m,'api',side_effect=[
            self.state(), {'resolution':'1920x1080'}, {'ok':True},
            self.state(), {'resolution':'1920x1080'}
        ]):
            with self.assertRaises(RuntimeError):
                self.m.configure(4,8192,'1920x1080')

    def test_bad_running_value_not_accepted(self):
        with patch.object(self.m,'check'), patch.object(self.m,'api',side_effect=[
            dict(self.state(),running='false'), {'resolution':'1920x1080'}
        ]):
            with self.assertRaises(RuntimeError):
                self.m.resource_settings()

class RestartVM(unittest.TestCase):
    setUp = Manager.setUp

    def scenario(self, mode='window', fault=None):
        from unittest.mock import Mock
        vm = self.root/'vm'
        vm.mkdir(exist_ok=True)
        pidfile = vm/'qemu.pid'
        cfg = self.root/'runtime/config'
        cfg.mkdir(parents=True,exist_ok=True)
        pidfile.write_text('123')
        (vm/'vm.toml').write_text('memory_mib = 1\n')
        order = []
        def api(path):
            if path == 'settings/desktop-mode':
                return {'gpu_desktop':mode != 'apps' if fault != 'mode' else mode == 'apps'}
            self.assertEqual(path,'vm/status')
            if fault == 'offline_after_stop' and 'stop' in order:
                raise OSError('offline')
            if fault == 'wrong_pid' and not order:
                return {'pid':999}
            if fault == 'off' and not order:
                return {'pid':0}
            return {'pid':int(pidfile.read_text()) if pidfile.exists() else 0}
        def command(*args, **kw):
            if args[1] == 'stop':
                self.assertEqual(args, (self.root/'wsm','stop'))
                order.append('stop')
                if fault == 'stop_failed':
                    raise RuntimeError('stop failed')
                if fault != 'still_running':
                    pidfile.unlink()
            else:
                self.assertEqual(args,(self.root/'scripts/mac.sh',mode))
                self.assertFalse(pidfile.exists())
                order.append('boot')
                if fault != 'boot_missing':
                    pidfile.write_text('456')
                if mode == 'window':
                    (cfg/'gpu-desktop-window').touch()
        def unmount():
            order.append('unmount')
            if fault == 'busy':
                raise RuntimeError('busy')
        disconnect = Mock(side_effect=unmount)
        with patch.object(self.m,'check'), patch.object(self.m,'root',self.root), patch.object(self.m,'vm',vm), patch.object(self.m,'binario',self.root/'wsm'), patch.object(self.m,'api',side_effect=api), patch.object(self.m,'run',side_effect=command), patch.object(self.m.time,'monotonic',side_effect=[0,31]):
            if fault:
                with self.assertRaises((RuntimeError,OSError)):
                    self.m.restart_vm(mode,disconnect)
            else:
                self.m.restart_vm(mode,disconnect)
        return order

    def test_restart_each_mode(self):
        for mode in ('window','start','apps'):
            with self.subTest(mode=mode):
                marker=self.root/'runtime/config/gpu-desktop-window'
                marker.unlink(missing_ok=True)
                self.assertEqual(self.scenario(mode),['unmount','stop','boot'])

    def test_unknown_mode_never_commands(self):
        with patch.object(self.m,'run') as command:
            with self.assertRaises(ValueError):
                self.m.restart_vm('other',lambda:None)
            command.assert_not_called()

    def test_wrong_pid_and_stopped_guest_never_commands(self):
        for fault in ('wrong_pid','off'):
            self.assertEqual(self.scenario(fault=fault),[])

    def test_busy_mount_never_stops(self):
        self.assertEqual(self.scenario(fault='busy'),['unmount'])

    def test_failed_or_unconfirmed_stop_never_starts(self):
        for fault in ('stop_failed','still_running','offline_after_stop'):
            self.assertEqual(self.scenario(fault=fault),['unmount','stop'])

    def test_failed_boot_or_wrong_mode_not_success(self):
        for fault in ('boot_missing','mode'):
            self.assertEqual(self.scenario(fault=fault),['unmount','stop','boot'])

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

class BackupDeletion(unittest.TestCase):
    def setUp(self):
        Manager.setUp(self)
        self.back = self.root/'backups'
        self.back.mkdir()
        self.vm = self.root/'runtime/reims-ctl/vms/wsm-default'
        self.vm.mkdir(parents=True)
        for name in self.m.files:
            (self.vm/name).write_text('live '+name)
        self.old = self.make_copy('Tahoe-26.7.3-Limpio-20261228-215511')
        self.new = self.make_copy('Tahoe-20261229-224758')
        for name, value in (('root',self.root),('back',self.back),('vm',self.vm),
                            ('perfil',{'uuid':'mock'})):
            p=patch.object(self.m,name,value);p.start();self.addCleanup(p.stop)
        for obj,name,kwargs in ((equipo,'device',dict(return_value='mock')),
                                (equipo,'mounts',dict(return_value={})),
                                (self.m,'offline',{}),(self.m,'check',{}),
                                (self.m,'run',dict(side_effect=self.fake_qemu))):
            p=patch.object(obj,name,**kwargs);p.start();self.addCleanup(p.stop)

    def fake_qemu(self,*args,**kwargs):
        if 'info' in args:
            return '{"format":"qcow2"}'
        if 'check' in args:
            return ''
        raise AssertionError(args)

    def make_copy(self,name):
        folder=self.back/name
        v=folder/'wsm-default'
        v.mkdir(parents=True)
        for item in self.m.files:
            (v/item).write_text(name+' '+item)
        (folder/'SHA256SUMS').write_text(''.join(self.m.sha(v/n)+'  '+n+'\n' for n in self.m.files))
        return folder

    def delete(self,p=None):
        p=p or self.old
        return self.m.delete_backup(p,self.m.backup_identity(p))

    def test_move_roundtrip(self):
        with patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root/'prefs')):
            parent = self.root.parent/(self.root.name+'-other')
            parent.mkdir(mode=0o700)
            self.addCleanup(parent.rmdir)
            (self.back/'legacy.desktop').write_text('legacy')
            before = self.back.stat().st_ino
            self.m.move_backups(parent)
            self.assertEqual(self.m.stored_location(), parent/'backups')
            self.assertEqual(self.m.back.stat().st_ino, before)
            self.assertFalse(self.back.exists())
            self.m.verify(self.m.back/self.old.name)
            self.m.move_backups(self.root)
            self.assertEqual(self.m.stored_location(), self.back)
            self.assertEqual((self.back/'legacy.desktop').read_text(), 'legacy')

    def test_move_interrupted(self):
        with patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root/'prefs')):
            target = self.root/'other'/'backups'
            self.m.location_settings().write_json(dict(source=str(self.back),
                target=str(target), inode=self.back.stat().st_ino))
            self.assertEqual(self.m.stored_location(), self.back)
            self.back.rename(self.root/'missing')
            with self.assertRaises(ValueError):
                self.m.backup()
            self.assertFalse(self.back.exists())

    def test_move_refusals(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root/'prefs')):
            parent = Path(temp)
            alias = self.root/'link'
            alias.symlink_to(parent)
            for path in (self.vm, self.back, self.root, alias):
                with self.assertRaises(ValueError):
                    self.m.move_backups(path)
            (parent/'backups').mkdir()
            with self.assertRaises(ValueError):
                self.m.move_backups(parent)
            (parent/'backups').rmdir()
            with patch.object(equipo,'device',return_value='different'), self.assertRaises(ValueError):
                self.m.move_backups(parent)
            with self.m.backup_lock(), self.assertRaises(RuntimeError):
                self.m.move_backups(parent)
            with patch.object(self.m,'verify',side_effect=ValueError), self.assertRaises(ValueError):
                self.m.move_backups(parent)
            self.assertTrue(self.old.exists())
            self.assertIsNone(self.m.stored_location())

    def test_delete_selected_preserves_verified_and_live(self):
        before=(self.vm/'disk.qcow2').read_bytes()
        result=self.delete()
        self.assertIn(self.old.name,result)
        self.assertIn(self.new.name,result)
        self.assertFalse(self.old.exists())
        self.assertEqual(list(self.back.iterdir()),[self.new])
        self.assertEqual((self.vm/'disk.qcow2').read_bytes(),before)
        self.m.verify(self.new)

    def legacy_layout(self, folder):
        (folder/'config/guest').mkdir(parents=True)
        (folder/'config/guest/settings').write_text('legacy configuration')
        (folder/'kernel.txt').write_text('kernel version')
        (folder/'version-wsm.txt').write_text('WSM version')

    def test_legacy_backup_delete_preserves_new_and_gnome(self):
        self.legacy_layout(self.old)
        gnome = self.back/'gnome-20261228-221922'
        (gnome/'escritorio').mkdir(parents=True)
        (gnome/'gnome-folders.ini').write_text('preserve')
        live = (self.vm/'disk.qcow2').read_bytes()
        new = self.m.backup_inventory(self.new)
        self.delete()
        self.assertFalse(self.old.exists())
        self.assertEqual(self.m.backup_inventory(self.new), new)
        self.assertEqual((gnome/'gnome-folders.ini').read_text(), 'preserve')
        self.assertEqual((self.vm/'disk.qcow2').read_bytes(), live)

    def test_legacy_backup_can_be_verified_and_retained(self):
        self.legacy_layout(self.old)
        self.m.verify(self.old)
        self.delete(self.new)
        self.assertTrue((self.old/'config/guest/settings').is_file())
        self.assertFalse(self.new.exists())

    def test_legacy_config_symlink_refused(self):
        self.legacy_layout(self.old)
        (self.old/'config/guest/link').symlink_to(self.vm, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.delete()
        self.assertTrue(self.old.is_dir())
        self.assertTrue(self.vm.is_dir())

    def test_legacy_config_mount_refused(self):
        self.legacy_layout(self.old)
        with patch.object(equipo,'mounts',return_value={self.old/'config/guest':'ext4'}):
            with self.assertRaises(ValueError):
                self.delete()
        self.assertTrue(self.old.is_dir())

    def test_unknown_extra_rejected_with_name(self):
        (self.old/'unrelated-data').mkdir()
        with self.assertRaisesRegex(ValueError,'unrelated-data'):
            self.delete()
        self.assertTrue(self.old.is_dir())

    def test_legacy_wrong_types_refused(self):
        (self.old/'config').write_text('not a directory')
        with self.assertRaisesRegex(ValueError,'config'):
            self.delete()
        (self.old/'config').unlink()
        (self.old/'kernel.txt').mkdir()
        with self.assertRaisesRegex(ValueError,'kernel.txt'):
            self.delete()
        self.assertTrue(self.old.is_dir())

    def test_legacy_special_file_refused(self):
        self.legacy_layout(self.old)
        os.mkfifo(self.old/'config/pipe')
        with self.assertRaises(ValueError):
            self.delete()
        self.assertTrue(self.old.is_dir())

    def test_missing_vm_file_reports_name(self):
        (self.old/'wsm-default/vm.toml').unlink()
        with self.assertRaisesRegex(ValueError,'vm.toml'):
            self.delete()
        self.assertTrue(self.old.is_dir())

    def test_gnome_backup_cannot_be_deleted_as_vm(self):
        gnome = self.back/'gnome-20261228-221922'
        (gnome/'escritorio').mkdir(parents=True)
        (gnome/'gnome-folders.ini').write_text('preserve')
        with self.assertRaises(ValueError):
            self.delete(gnome)
        self.assertTrue(gnome.is_dir())

    def test_last_backup_refused(self):
        import shutil
        shutil.rmtree(self.new)
        with self.assertRaises(RuntimeError):
            self.delete()
        self.assertTrue(self.old.is_dir())

    def test_corrupted_remaining_refused(self):
        (self.new/'wsm-default/disk.qcow2').write_text('changed')
        with self.assertRaises(RuntimeError):
            self.delete()
        self.assertTrue(self.old.is_dir())

    def test_external_and_symlink_refused(self):
        outsider=self.root/'Outside-20261229-224758'
        outsider.mkdir()
        (outsider/'important').write_text('keep')
        alias=self.back/'Other-20261229-224758'
        alias.symlink_to(outsider,target_is_directory=True)
        with self.assertRaises(ValueError):
            self.delete(outsider)
        with self.assertRaises(ValueError):
            self.delete(alias)
        (self.old/'wsm-default/link').symlink_to(outsider,target_is_directory=True)
        with self.assertRaises(ValueError):
            self.delete()
        self.assertEqual((outsider/'important').read_text(),'keep')

    def test_nested_mount_refused(self):
        with patch.object(equipo,'mounts',return_value={self.old/'wsm-default':'ext4'}):
            with self.assertRaises(ValueError):
                self.delete()
        self.assertTrue(self.old.is_dir())

    def test_machine_running_refused(self):
        with patch.object(self.m,'offline',side_effect=RuntimeError('running')):
            with self.assertRaises(RuntimeError):
                self.delete()
        self.assertTrue(self.old.is_dir())

    def test_live_dependent_disk_refused(self):
        with patch.object(self.m,'run',return_value='{"format":"qcow2","backing-filename":"backup"}'):
            with self.assertRaises(RuntimeError):
                self.delete()
        self.assertTrue(self.old.is_dir())

    def test_wrong_volume_refused(self):
        with patch.object(equipo,'device',return_value='changed'):
            with self.assertRaises(ValueError):
                self.delete()
        self.assertTrue(self.old.is_dir())

    def test_changed_selection_refused(self):
        expected=self.m.backup_identity(self.old)
        self.old.rename(self.back/'old-original')
        replacement=self.make_copy(self.old.name)
        with self.assertRaises(RuntimeError):
            self.m.delete_backup(replacement,expected)
        self.assertTrue(replacement.is_dir())

    def test_change_during_verification_refused(self):
        verify=self.m.verify
        def change(candidate):
            result=verify(candidate)
            (self.old/'wsm-default/disk.qcow2').write_text('changed')
            return result
        with patch.object(self.m,'verify',side_effect=change):
            with self.assertRaises(RuntimeError):
                self.delete()
        self.assertTrue(self.old.is_dir())

    def test_concurrent_operation_refused(self):
        with self.m.backup_lock():
            with self.assertRaises(RuntimeError):
                self.delete()
        self.assertTrue(self.old.is_dir())

    def test_interrupted_deletion_reports_isolated_copy(self):
        with patch.object(self.m.shutil,'rmtree',side_effect=PermissionError('interrupted')):
            with self.assertRaises(RuntimeError) as err:
                self.delete()
        hidden=list(self.back.glob('.eliminando-*'))
        self.assertEqual(len(hidden),1)
        self.assertIn(str(hidden[0]),str(err.exception))
        self.assertTrue((hidden[0]/self.old.name).is_dir())
        self.assertTrue(self.new.is_dir())

class DiskCompaction(unittest.TestCase):
    def setUp(self):
        Manager.setUp(self)
        self.vm = self.root/'vm'
        self.back = self.root/'backups'
        self.vm.mkdir()
        self.back.mkdir()
        self.disk = self.vm/'disk.qcow2'
        self.copy = self.back/'Tahoe-20261230-180000'
        (self.copy/'wsm-default').mkdir(parents=True)
        for name in self.m.files:
            (self.vm/name).write_bytes(b'original')
            (self.copy/'wsm-default'/name).write_bytes(b'backup')
        self.disk.write_bytes(b'\x11' * (4*2**20))
        self.sums()
        self.failure = None
        self.commands = []
        self.free = 20*2**30
        for obj,name,kwargs in [
            (self.m,'root',dict(new=self.root)), (self.m,'back',dict(new=self.back)),
            (self.m,'vm',dict(new=self.vm)), (self.m,'perfil',dict(new={'uuid':'mock'})),
            (self.m,'offline',{}), (self.m,'check',{}),
            (equipo,'device',dict(return_value='mock')),
            (equipo,'mounts',dict(return_value={self.root: 'ext4'})),
            (self.m.shutil,'disk_usage',dict(side_effect=lambda _: type('Usage',(),{'free':self.free})())),
            (self.m,'run',dict(side_effect=self.fake)),
            (self.m.sp,'run',dict(return_value=__import__('subprocess').CompletedProcess([],1,b'',b''))),
        ]:
            p=patch.object(obj,name,**kwargs)
            started=p.start()
            self.addCleanup(p.stop)
            if name == 'run' and obj is self.m:
                self.command_mock = started
            if name == 'run' and obj is self.m.sp:
                self.fuser_mock = started

    def sums(self):
        (self.copy/'SHA256SUMS').write_text(''.join(
            self.m.sha(self.copy/'wsm-default'/n)+'  '+n+'\n' for n in self.m.files))

    def fake(self,*args,**kwargs):
        self.commands.append(args)
        cmd=args[1]
        if cmd == 'info':
            data={'format':'qcow2','virtual-size':64*2**20}
            if self.failure in ('backing','snapshot','bitmap','encrypted'):
                data.update({'backing':{'backing-filename':'base'},
                             'snapshot':{'snapshots':[{'id':'1'}]},
                             'bitmap':{'format-specific':{'data':{'bitmaps':[{}]}}},
                             'encrypted':{'encrypted':True}}[self.failure])
            return __import__('json').dumps(data)
        if cmd == 'measure':
            return '{"required": 1048576}'
        if cmd == 'check':
            if self.failure == 'check':
                raise RuntimeError('check failed')
            return ''
        if cmd == 'convert':
            if self.failure == 'convert':
                Path(args[-1]).write_bytes(b'partial')
                raise RuntimeError('convert failed')
            if self.failure == 'no_saving':
                Path(args[-1]).write_bytes(self.disk.read_bytes())
            else:
                Path(args[-1]).write_bytes(b'compact')
            return ''
        if cmd == 'compare':
            if self.failure == 'compare':
                raise RuntimeError('compare failed')
            if self.failure == 'changed':
                with self.disk.open('ab') as f: f.write(b'changed')
            return ''
        raise AssertionError(args)

    def perform(self):
        return self.m.compact_disk(self.m.compact_analysis()['identity'],self.copy)

    def test_analysis_is_read_only(self):
        before=self.disk.read_bytes()
        result=self.m.compact_analysis()
        self.assertEqual(result['virtual'],64*2**20)
        self.assertEqual(result['allocated'],self.disk.stat().st_blocks*512)
        self.assertGreaterEqual(result['required'],self.m.COMPACT_MARGIN)
        self.assertEqual(self.disk.read_bytes(),before)
        self.assertTrue(all(c[1] in ('info','measure') for c in self.commands))
        self.assertFalse(list(self.vm.glob('.compactando-*')))

    def test_success_and_atomic_exchange(self):
        result=self.perform()
        self.assertTrue(result['changed'])
        self.assertGreater(result['recovered'],0)
        self.assertEqual(self.disk.read_bytes(),b'compact')
        self.assertEqual((self.copy/'wsm-default/disk.qcow2').read_bytes(),b'backup')
        self.assertEqual((self.vm/'opencore.qcow2').read_bytes(),b'original')
        self.assertFalse(list(self.vm.glob('.compactando-*')))
        self.assertIn('compare',[c[1] for c in self.commands])

    def test_failures_preserve_source(self):
        original=self.disk.read_bytes()
        for failure in ('backing','snapshot','bitmap','encrypted','check','convert','compare'):
            self.failure=failure
            with self.subTest(failure=failure), self.assertRaises((ValueError,RuntimeError)):
                self.perform()
            self.assertEqual(self.disk.read_bytes(),original)
            self.assertFalse(list(self.vm.glob('.compactando-*')))

    def test_no_saving_keeps_original(self):
        inode=self.disk.stat().st_ino
        self.failure='no_saving'
        self.assertFalse(self.perform()['changed'])
        self.assertEqual(self.disk.stat().st_ino,inode)

    def test_space_changed_and_bad_backup(self):
        expected=self.m.compact_analysis()['identity']
        self.free=1
        with self.assertRaises(RuntimeError):
            self.m.compact_disk(expected,self.copy)
        self.free=20*2**30
        with self.disk.open('ab') as f: f.write(b'changed')
        with self.assertRaises(RuntimeError):
            self.m.compact_disk(expected,self.copy)
        (self.copy/'wsm-default/disk.qcow2').write_bytes(b'damaged')
        with self.assertRaises(ValueError):
            self.perform()
        self.assertNotIn('convert',[c[1] for c in self.commands])

    def test_busy_disk_external_snapshot_symlink_and_stage(self):
        with patch.object(self.m,'offline',side_effect=RuntimeError('running')):
            with self.assertRaises(RuntimeError): self.m.compact_analysis()
        self.fuser_mock.return_value=__import__('subprocess').CompletedProcess([],0,b'123',b'')
        with self.assertRaises(RuntimeError): self.m.compact_analysis()
        self.fuser_mock.return_value=__import__('subprocess').CompletedProcess([],1,b'',b'')
        for path in ('snapshots','disk.new.qcow2','.compactando-interrupted'):
            p=self.vm/path
            p.mkdir() if path=='snapshots' else p.touch()
            if path=='snapshots': (p/'point').touch()
            with self.assertRaises(RuntimeError): self.m.compact_analysis()
            if p.is_dir(): (p/'point').unlink(); p.rmdir()
            else: p.unlink()
        self.disk.unlink()
        self.disk.symlink_to(self.copy/'wsm-default/disk.qcow2')
        with self.assertRaises(ValueError): self.m.compact_analysis()

    def test_change_during_comparison_and_exchange_error(self):
        self.failure='changed'
        with self.assertRaises(RuntimeError): self.perform()
        changed=self.disk.read_bytes()
        self.failure=None
        with patch.object(self.m,'compact_exchange',side_effect=OSError('unsupported')):
            with self.assertRaises(OSError): self.perform()
        self.assertEqual(self.disk.read_bytes(),changed)
        self.assertFalse(list(self.vm.glob('.compactando-*')))

    def test_original_retained_after_exchange_failure(self):
        original=self.disk.read_bytes()
        fsync=self.m.compact_fsync
        def fail_after(path,directory=False):
            if path == self.vm and self.disk.read_bytes()==b'compact':
                raise OSError('fsync failed')
            return fsync(path,directory)
        with patch.object(self.m,'compact_fsync',side_effect=fail_after):
            with self.assertRaises(RuntimeError): self.perform()
        stage=list(self.vm.glob('.compactando-*'))
        self.assertEqual(len(stage),1)
        self.assertEqual((stage[0]/'disk.qcow2').read_bytes(),original)
        with self.assertRaises(RuntimeError): self.m.compact_analysis()

    def test_real_qcow2(self):
        import shutil, subprocess
        img=shutil.which('qemu-img')
        io=shutil.which('qemu-io')
        if not img or not io:
            self.skipTest('qemu-utils unavailable')
        # Run real QEMU against disposable images. Simulated offline state and
        # storage headroom avoid any host/VM dependence.
        # Use Popen directly, which is not patched by the fuser fixture.
        def qemu(*args,timeout=60,**kwargs):
            if kwargs.get('progress') is not None:
                return self.m.run_progress(args,timeout,(0,),kwargs['progress'])
            with subprocess.Popen([str(x) for x in args],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True) as p:
                out,_=p.communicate(timeout=timeout)
                if p.returncode: raise RuntimeError(out)
                return out.strip()
        for name in self.m.files[:2]:
            target=self.vm/name
            target.unlink()
            qemu(img,'create','-f','qcow2','-o','preallocation=full',target,'64M')
        qemu(io,'-f','qcow2','-c','write -P 0x11 0 16M','-c','write -P 0x00 0 16M',
             '-c','write -P 0x33 32M 4M',self.disk)
        for name in self.m.files[:2]:
            shutil.copyfile(self.vm/name,self.copy/'wsm-default'/name)
        self.sums()
        with patch.object(self.m,'run',side_effect=qemu):
            result=self.perform()
        self.assertTrue(result['changed'])
        self.assertGreater(result['recovered'],8*2**20)
        qemu(img,'compare','-f','qcow2','-F','qcow2',self.disk,self.copy/'wsm-default/disk.qcow2')
        qemu(img,'check','-f','qcow2',self.disk)


class StartupAndUSB(unittest.TestCase):
    def setUp(self):
        Manager.setUp(self)
        self.vm = self.root/'guest'
        self.vm.mkdir()
        (self.vm/'vm.toml').write_text('graphics="reims-vgpu"\nmemory_mib=5120\n')
        for p in (patch.object(self.m,'vm',self.vm), patch.object(self.m,'check')):
            p.start()
            self.addCleanup(p.stop)
        self.bt = dict(bus=1, address=4, vendor=0x8087, product=0x33,
                       kind='bluetooth', attached=False)

    def test_running_kernel_gate(self):
        with patch.object(self.m.os,'uname') as uname:
            for release in ('7.0.0-56-generic','7.1.9','unknown'):
                uname.return_value.release=release
                with self.assertRaisesRegex(RuntimeError,'7.2'):
                    self.m.check_startup(memory=False)
            for release in ('7.2.0','7.3.0-23-generic','7.10.1','8.0'):
                uname.return_value.release=release
                self.m.check_startup(memory=False)
            uname.return_value.release='7.0.0'
            (self.vm/'vm.toml').write_text('graphics="other"\n')
            self.m.check_startup(memory=False)

    def test_available_ram_ignores_swap(self):
        original = Path.read_text
        with patch.object(self.m.os,'uname') as uname:
            uname.return_value.release='7.3.0'
            for mib in (2900, 5119, 5120, 7500):
                def read(path):
                    return ('MemAvailable: %d kB\nSwapFree: 9999999 kB' % (mib*1024)
                            if str(path)=='/proc/meminfo' else original(path))
                with patch.object(Path,'read_text',read):
                    if mib < 5120:
                        with self.assertRaisesRegex(RuntimeError,'5120'):
                            self.m.check_launch()
                    else:
                        self.m.check_launch()

    def test_active_guest_does_not_count_twice(self):
        (self.vm/'qemu.pid').write_text('123')
        with patch.object(Path,'samefile',return_value=True), patch.object(self.m,'check_startup') as gate:
            self.m.check_launch()
            gate.assert_not_called()

    def test_usb_attach_and_detach(self):
        (self.vm/'qemu.pid').write_text('42')
        with patch.object(self.m,'api',side_effect=[dict(ok=True,devices=[self.bt]),dict(pid=42),dict(ok=True)]) as api:
            self.m.change_usb(self.bt)
            api.assert_called_with('usb/attach','1 4 51 32903')
        apple = dict(bus=2,address=3,product=1234,attached=True,auto=True)
        with patch.object(self.m,'api',side_effect=[dict(ok=True,devices=[apple]),dict(ok=True)]) as api:
            self.m.change_usb(dict(apple,vendor=1452))
            api.assert_called_with('usb/detach','2 3 1234 1452')

    def test_usb_reject_changed_or_ambiguous(self):
        for devices in ([], [dict(self.bt,address=7)], [self.bt,self.bt],
                        [dict(self.bt,address=True)], [dict(self.bt,attached=True)]):
            with patch.object(self.m,'api',return_value=dict(ok=True,devices=devices)) as api:
                with self.assertRaises(RuntimeError):
                    self.m.change_usb(self.bt)
                api.assert_called_once_with('usb/devices')

    def test_usb_problem_or_stopped_guest(self):
        bad=dict(self.bt,problem='busy')
        with patch.object(self.m,'api',return_value=dict(ok=True,devices=[bad])) as api:
            with self.assertRaisesRegex(RuntimeError,'busy'):
                self.m.change_usb(bad)
            api.assert_called_once_with('usb/devices')
        with patch.object(self.m,'api',side_effect=[dict(ok=True,devices=[self.bt]),dict(pid=0)]) as api:
            with self.assertRaises(RuntimeError):
                self.m.change_usb(self.bt)
            self.assertEqual(api.call_count,2)

    def test_usb_offline(self):
        with patch.object(self.m,'api',side_effect=OSError):
            with self.assertRaisesRegex(RuntimeError,'USB'):
                self.m.usb_devices()

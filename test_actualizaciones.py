"""Offline update channel, ZIP verification and activation/rollback tests."""
import hashlib
import io
import json
import os
import shutil
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from actualizaciones import (ManagerUpdate, REQUIRED, TESTS, VERSION, manifest,
                            stage_archive, desktop_bytes, download, version_key, UpdateMonitor)

COMMIT='a'*40
NEW='.'.join(map(str,(*version_key(VERSION)[:2],version_key(VERSION)[2]+1)))

def fixture(version=NEW):
    payload={name: (b"VERSION = '"+version.encode()+b"'\n" if name=='actualizaciones.py' else name.encode())
             for name in REQUIRED|TESTS}
    release=dict(schema=1,version=version,commit=COMMIT,
                 files={k:hashlib.sha256(v).hexdigest() for k,v in payload.items()},
                 install=sorted(REQUIRED),notes={'es':'Prueba','en':'Test'})
    return release,payload

def packed(payload,extra=()):
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w') as archive:
        for name,value in payload.items():
            archive.writestr('wsm-gnome-manager-'+COMMIT+'/'+name,value)
        for name,value in extra:
            archive.writestr(name,value)
    return output.getvalue()

class ActivationChecks(unittest.TestCase):
    def test_update_smoke_callback_error_stops_activation(self):
        # GTK callbacks can fail while Python still exits with a zero status.
        up=ManagerUpdate({'root':'lab'})
        suite=subprocess.CompletedProcess([],0,'OK')
        smoke=subprocess.CompletedProcess([],0,'Traceback (most recent call last):\nRuntimeError: test')
        with patch('actualizaciones.sp.run',side_effect=[suite,smoke]), self.assertRaises(RuntimeError):
            up.run_tests(Path('.'))

class Monitor(unittest.TestCase):
    def test_initial_periodic_and_manual(self):
        monitor=UpdateMonitor(60,10,current='2.8.2')
        self.assertFalse(monitor.begin(14.99))
        self.assertTrue(monitor.begin(15))
        self.assertFalse(monitor.begin(16,manual=True))
        monitor.finish(dict(version='2.8.3'),None,20,1000)
        self.assertEqual(monitor.available,'2.8.3')
        self.assertEqual(monitor.checked,1000)
        self.assertFalse(monitor.begin(3619))
        self.assertTrue(monitor.begin(3620))
        monitor.finish(dict(version='2.8.2'),None,3630,2000)
        self.assertIsNone(monitor.available)
        self.assertTrue(monitor.begin(3631,manual=True))

    def test_disabled_manual_and_change_interval(self):
        monitor=UpdateMonitor(0,0)
        self.assertFalse(monitor.begin(999999))
        self.assertTrue(monitor.begin(10,manual=True))
        monitor.finish(dict(version=VERSION),None,11,100)
        self.assertFalse(monitor.begin(999999))
        monitor.change_interval(30,20)
        self.assertFalse(monitor.begin(24))
        self.assertTrue(monitor.begin(25))
        monitor.change_interval(0,26)
        monitor.finish(dict(version=VERSION),None,27,101)
        self.assertFalse(monitor.begin(999999))

    def test_offline_preserves_last_success_and_version(self):
        monitor=UpdateMonitor(60,0,current='2.8.2')
        monitor.begin(5)
        monitor.finish(dict(version='2.8.9'),None,6,123)
        monitor.begin(7,manual=True)
        monitor.finish(None,'offline',8,456)
        self.assertTrue(monitor.failed)
        self.assertEqual(monitor.available,'2.8.9')
        self.assertEqual(monitor.checked,123)
        self.assertFalse(monitor.pending)
        monitor.begin(9,manual=True)
        monitor.finish(dict(version='2.8.1'),None,10,789)
        self.assertFalse(monitor.failed)
        self.assertIsNone(monitor.available)
        self.assertEqual(monitor.checked,789)

    def test_first_offline_not_up_to_date(self):
        monitor=UpdateMonitor(60,0)
        monitor.begin(5)
        monitor.finish(None,'unreachable',6,1000)
        self.assertTrue(monitor.failed)
        self.assertIsNone(monitor.checked)
        self.assertIsNone(monitor.available)
        self.assertFalse(monitor.begin(7))

class Updates(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.base=self.home/'.local/share'
        self.base.mkdir(parents=True)
        self.profile=dict(root='/test/WSM',uuid='same-volume',vm_uuid='same-vm')
        self.cur=self.local(VERSION)
        self.launcher=self.base/'applications/wsm-mantenimiento-local.desktop'
        self.launcher.parent.mkdir()
        self.launcher.write_bytes(desktop_bytes(self.cur))
        self.launcher.chmod(0o600)
        self.up=ManagerUpdate(self.profile,self.cur,self.home,self.base,VERSION)
        self.unmounted=patch.object(ManagerUpdate,'ensure_unmounted',return_value=None).start()
        self.tests=patch.object(ManagerUpdate,'run_tests',return_value=None).start()
        self.addCleanup(patch.stopall)

    def local(self,version,profile=None):
        path=self.base/('wsm-gtk-'+version)
        path.mkdir(mode=0o700)
        for name in REQUIRED:
            p=path/name
            p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            p.write_bytes(name.encode())
            p.chmod(0o600)
        for name,data in [('equipo.json',json.dumps(profile or self.profile).encode()),
                          ('nuevo.desktop',desktop_bytes(path))]:
            (path/name).write_bytes(data)
            (path/name).chmod(0o600)
        return path

    def install(self):
        release,payload=fixture()
        with patch('actualizaciones.download',return_value=packed(payload)):
            return self.up.install(release)

    def assert_activation_refused(self, action, change):
        """Change the destination after writing the new launcher, before activation."""
        old=self.launcher.read_bytes()
        fsync=os.fsync
        def during_sync(fd):
            fsync(fd)
            if Path(os.readlink(f'/proc/self/fd/{fd}')).name.startswith('.wsm-launcher-'):
                change()
        with patch('actualizaciones.os.fsync',side_effect=during_sync):
            with self.assertRaises(RuntimeError):
                action()
        self.assertEqual(self.launcher.read_bytes(),old)
        self.assertFalse(list(self.launcher.parent.glob('.wsm-launcher-*')))

    def test_changed_install_before_activation(self):
        target=self.up.folder(NEW)
        self.assert_activation_refused(self.install,lambda:(target/'gestor.py').write_text('changed'))
        self.assertEqual((target/'gestor.py').read_text(),'changed')

    def test_changed_rollback_before_activation(self):
        old=self.local('2.4.3')
        action=lambda:self.up.rollback('2.4.3')
        self.assert_activation_refused(action,lambda:(old/'motor.py').write_text('changed'))
        other=dict(self.profile,vm_uuid='other')
        self.assert_activation_refused(action,lambda:(old/'equipo.json').write_text(json.dumps(other)))

    def test_changed_reactivation_before_activation(self):
        self.local('2.4.3')
        self.up.rollback('2.4.3')
        source=self.home/'trusted'
        shutil.copytree(self.cur,source)
        self.assert_activation_refused(lambda:self.up.reactivate(source),
                                       lambda:(self.cur/'gestor.py').write_text('changed'))

    def test_bootstrap_uses_latest_compatible_pin(self):
        from actualizaciones import migrate_previous_trust
        for v in ('2.9.5','2.9.6','2.9.6.anterior-1',NEW):
            place=self.base/('wsm-gtk-'+v)
            place.mkdir(mode=0o700)
            shutil.copyfile(self.cur/'equipo.json',place/'equipo.json')
            pin=place/'known_hosts'
            pin.write_text(v)
            pin.chmod(0o600)
        self.assertTrue(migrate_previous_trust(self.cur))
        self.assertEqual((self.cur/'known_hosts').read_text(),'2.9.6')
        self.assertFalse(migrate_previous_trust(self.cur))

    def test_bootstrap_invalid_matching_identity_blocks_fallback(self):
        from actualizaciones import migrate_previous_trust
        old=self.local('2.8.0')
        latest=self.local('2.9.7')
        (old/'known_hosts').write_bytes(b'older')
        (old/'known_hosts').chmod(0o600)
        pin=latest/'known_hosts'
        pin.write_bytes(b'unsafe')
        pin.chmod(0o666)
        with self.assertRaises(RuntimeError):
            migrate_previous_trust(self.cur)
        self.assertFalse((self.cur/'known_hosts').exists())
        (latest/'equipo.json').write_text(json.dumps(dict(self.profile,uuid='other')))
        self.assertTrue(migrate_previous_trust(self.cur))
        self.assertEqual((self.cur/'known_hosts').read_bytes(),b'older')

    def test_bootstrap_recovery_refuses_links(self):
        # Only the recovery subcommand, isolated from the real HOME and XDG.
        env=dict(os.environ,HOME=str(self.home),XDG_DATA_HOME=str(self.base))
        cmd=['bash',Path(__file__).with_name('instalar.sh'),'revertir']
        saved=self.cur/'antes.desktop'
        saved.write_bytes(b'previous')
        other=self.launcher.with_name('other')
        self.launcher.rename(other)
        self.launcher.symlink_to(other)
        for kind in ('linked-launcher','broken-previous'):
            with self.subTest(kind=kind):
                if kind=='broken-previous':
                    self.launcher.unlink()
                    other.rename(self.launcher)
                    saved.unlink()
                    saved.symlink_to(self.home/'missing')
                p=subprocess.run(cmd,env=env,capture_output=True,timeout=10)
                self.assertNotEqual(p.returncode,0)
                self.assertTrue(self.cur.is_dir())
                self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))

    def test_numeric_version_order(self):
        self.assertGreater(version_key('2.10.0'),version_key('2.9.9'))
        for value in ('2.05.1','v2.5.1','2.5.1-rc1','../../x'):
            with self.assertRaises(ValueError): version_key(value)

    def test_manifest_validation(self):
        release,payload=fixture()
        self.assertEqual(manifest(json.dumps(release)),release)
        for bad in (dict(release,commit='https://invalid'),dict(release,version='2.05.1'),
                    dict(release,files={**release['files'],'../evil.py':'a'*64}),
                    dict(release,files={**release['files'],'known_hosts':'a'*64}),
                    dict(release,install=['gestor.py']),dict(release,notes={'es':'x'})):
            with self.assertRaises(RuntimeError): manifest(json.dumps(bad))
        with self.assertRaises(RuntimeError): manifest('{"schema":1,"schema":1}')

    def test_trust_read_error_stops_activation(self):
        previous=self.launcher.read_bytes()
        pin=self.cur/'known_hosts'
        pin.write_bytes(b'synthetic')
        pin.chmod(0o600)
        read=Path.read_bytes
        def unreadable(path):
            if path==pin:
                raise OSError('cannot read pin')
            return read(path)
        with patch.object(Path,'read_bytes',unreadable), self.assertRaises(RuntimeError):
            self.install()
        self.assertEqual(self.launcher.read_bytes(),previous)
        self.assertFalse(self.up.folder(NEW).exists())
        self.assertEqual(pin.read_bytes(),b'synthetic')

    def test_profile_read_error_does_not_reset_identity(self):
        source=self.cur/'known_hosts'
        source.write_bytes(b'synthetic')
        source.chmod(0o600)
        read=Path.read_text
        def unreadable(path,*args,**kwargs):
            if path==self.cur/'equipo.json':
                raise OSError('cannot read profile')
            return read(path,*args,**kwargs)
        with patch.object(Path,'read_text',unreadable), self.assertRaises(RuntimeError):
            self.install()
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))
        self.assertFalse(self.up.folder(NEW).exists())
        self.assertEqual(source.read_bytes(),b'synthetic')

    def test_unsafe_identity_must_not_reset_during_install(self):
        source=self.cur/'known_hosts'
        source.write_bytes(b'synthetic')
        source.chmod(0o666)
        with self.assertRaises(RuntimeError):
            self.install()
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))
        self.assertFalse(self.up.folder(NEW).exists())

    def test_rollback_keeps_existing_valid_identity_only(self):
        place=self.local('2.4.3')
        target=place/'known_hosts'
        target.write_bytes(b'retained')
        target.chmod(0o666)
        with self.assertRaises(RuntimeError):
            self.up.rollback('2.4.3')
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))
        target.chmod(0o600)
        source=self.cur/'known_hosts'
        source.write_bytes(b'synthetic')
        source.chmod(0o600)
        self.assertEqual(self.up.rollback('2.4.3'),'2.4.3')
        self.assertEqual(target.read_bytes(),b'retained')

    def test_manual_rollback_refuses_unsafe_lock(self):
        lock=self.base/'.wsm-gnome-update.lock'
        lock.touch()
        lock.chmod(0o666)
        cmd=['bash',Path(__file__).with_name('instalar.sh'),'revertir']
        env=dict(os.environ,HOME=str(self.home),XDG_DATA_HOME=str(self.base))
        p=subprocess.run(cmd,env=env,capture_output=True,timeout=10)
        self.assertNotEqual(p.returncode,0)
        self.assertTrue(self.cur.is_dir())
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))

    def test_rollback_rejects_empty_code(self):
        previous=self.local('2.9.8')
        (previous/'motor.py').write_bytes(b'')
        self.assertNotIn('2.9.8',self.up.previous())
        with self.assertRaises(RuntimeError):
            self.up.rollback('2.9.8')
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))

    def test_first_launcher_publication_checks_content_and_identity(self):
        import actualizaciones as updates
        original=updates.rename_launcher
        for change in ('edit', 'replace', 'none'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as folder:
                staged=Path(folder)/'staged'
                launcher=Path(folder)/'launcher'
                staged.write_bytes(b'expected')
                staged.chmod(0o600)
                def inject(src,dst,flags):
                    if change=='edit':
                        src.write_bytes(b'changed')
                    original(src,dst,flags)
                    if change=='replace':
                        src.write_bytes(b'expected')
                        src.chmod(0o600)
                        src.replace(dst)
                with patch.object(updates,'rename_launcher',side_effect=inject):
                    if change=='none':
                        updates.publish_launcher(launcher,staged,None,b'expected')
                    else:
                        with self.assertRaises(RuntimeError) as error:
                            updates.publish_launcher(launcher,staged,None,b'expected')
                        self.assertIn(str(launcher),str(error.exception))
                self.assertEqual(launcher.read_bytes(),b'changed' if change=='edit' else b'expected')

    def test_first_launcher_rechecks_name_during_verification(self):
        import actualizaciones as updates
        with tempfile.TemporaryDirectory() as folder:
            staged, launcher, editor = (Path(folder)/n for n in ('staged','launcher','editor'))
            for path in (staged,editor):
                path.write_bytes(b'expected')
                path.chmod(0o600)
            replacement = editor.stat()
            lstat = Path.lstat
            def snapshot(path):
                st = lstat(path)
                if path == launcher and editor.exists():
                    editor.replace(launcher)
                return st
            with patch.object(Path,'lstat',snapshot), self.assertRaises(RuntimeError) as error:
                updates.publish_launcher(launcher,staged,None,b'expected')
            self.assertIn(str(launcher),str(error.exception))
            self.assertTrue(os.path.samestat(launcher.stat(),replacement))
            self.assertEqual(launcher.read_bytes(),b'expected')

    def test_first_launcher_keeps_prepared_inode_until_verified(self):
        import actualizaciones as updates
        rename = updates.rename_launcher
        with tempfile.TemporaryDirectory() as folder:
            staged, launcher = Path(folder)/'staged', Path(folder)/'launcher'
            staged.write_bytes(b'expected')
            staged.chmod(0o600)
            prepared = staged.stat()
            def recreate(src,dst,flags):
                rename(src,dst,flags)
                dst.unlink()
                dst.write_bytes(b'expected')
                dst.chmod(0o600)
            with patch.object(updates,'rename_launcher',recreate), self.assertRaises(RuntimeError) as error:
                updates.publish_launcher(launcher,staged,None,b'expected')
            self.assertIn(str(launcher),str(error.exception))
            self.assertFalse(os.path.samestat(launcher.stat(),prepared))
            self.assertEqual(launcher.read_bytes(),b'expected')

    def test_launcher_changed_at_publication(self):
        import actualizaciones as updates
        self.local('2.9.8')
        original=updates.rename_launcher
        def edit(src,dst,flags):
            if dst==self.launcher and self.launcher.read_bytes()==desktop_bytes(self.cur):
                self.launcher.write_bytes(b'edited')
            original(src,dst,flags)
        with patch.object(updates,'rename_launcher',side_effect=edit),self.assertRaises(RuntimeError):
            self.up.rollback('2.9.8')
        self.assertEqual(self.launcher.read_bytes(),b'edited')
        self.assertFalse(list(self.launcher.parent.glob('.wsm-launcher-*')))

    def test_launcher_edited_after_exchange_keeps_both(self):
        import actualizaciones as updates
        self.local('2.9.8')
        original=updates.rename_launcher
        def edit(src,dst,flags):
            original(src,dst,flags)
            self.launcher.write_bytes(b'later edit')
        with patch.object(updates,'rename_launcher',side_effect=edit),self.assertRaises(RuntimeError):
            self.up.rollback('2.9.8')
        self.assertEqual(self.launcher.read_bytes(),b'later edit')
        saved,=self.launcher.parent.glob('.wsm-launcher-*')
        self.assertEqual(saved.read_bytes(),desktop_bytes(self.cur))

    def test_manual_recovery_preserves_late_edits_with_and_without_predecessor(self):
        import actualizaciones as updates
        original=updates.rename_launcher
        saved=self.cur/'antes.desktop'
        def edit(src,dst,flags):
            if not injected:
                injected.append(True)
                self.launcher.write_bytes(b'edited')
            original(src,dst,flags)
        for predecessor in (False,True):
            injected=[]
            temp=None
            self.launcher.write_bytes(desktop_bytes(self.cur))
            if predecessor:
                saved.write_bytes(desktop_bytes(self.local('2.9.8')))
                temp=self.launcher.parent/'.wsm-launcher-test'
                temp.write_bytes(saved.read_bytes())
                for p in (saved,temp):
                    p.chmod(0o600)
            with patch.object(updates,'rename_launcher',side_effect=edit),self.assertRaises(RuntimeError):
                updates.bootstrap_launcher(self.cur,self.launcher,temp,True)
            self.assertEqual(self.launcher.read_bytes(),b'edited')

    def test_manual_recovery_refuses_truncated_or_missing_target(self):
        saved=self.cur/'antes.desktop'
        cmd=['bash',Path(__file__).with_name('instalar.sh'),'revertir']
        env=dict(os.environ,HOME=str(self.home),XDG_DATA_HOME=str(self.base))
        for data in (b'',desktop_bytes(self.up.folder('2.9.8'))):
            saved.write_bytes(data)
            saved.chmod(0o600)
            p=subprocess.run(cmd,env=env,capture_output=True,timeout=10)
            self.assertNotEqual(p.returncode,0)
            self.assertTrue(self.cur.is_dir())
            self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))

    def test_manual_rollback_respects_active_update(self):
        saved=self.cur/'antes.desktop'
        previous=b'[Desktop Entry]\nType=Application\nName=Previous\nExec=/bin/true\n'
        saved.write_bytes(previous)
        saved.chmod(0o600)
        cmd=['bash',Path(__file__).with_name('instalar.sh'),'revertir']
        env=dict(os.environ,HOME=str(self.home),XDG_DATA_HOME=str(self.base))
        with self.up.lock():
            p=subprocess.run(cmd,env=env,capture_output=True,timeout=10)
        self.assertNotEqual(p.returncode,0)
        self.assertTrue(self.cur.is_dir())
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))
        p=subprocess.run(cmd,env=env,capture_output=True,timeout=10)
        self.assertEqual(p.returncode,0)
        self.assertEqual(self.launcher.read_bytes(),previous)
        self.assertFalse(self.cur.exists())

    def test_install_and_rollback(self):
        pin=self.cur/'known_hosts'
        pin.write_text('[127.0.0.1]:2222 ssh-ed25519 AAAA\n')
        pin.chmod(0o600)
        self.assertEqual(self.install(),NEW)
        target=self.up.folder(NEW)
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(target))
        self.assertEqual((target/'antes.desktop').read_bytes(),desktop_bytes(self.cur))
        self.assertEqual((target/'known_hosts').read_bytes(),pin.read_bytes())
        self.assertTrue(self.cur.is_dir())
        after=ManagerUpdate(self.profile,target,self.home,self.base,NEW)
        self.assertIn(VERSION,after.previous())
        self.assertEqual(after.rollback(VERSION),VERSION)
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))
        self.assertTrue(target.is_dir())
        # Reinstall after rollback: reuse identical files, not overwrite the version.
        self.assertEqual(self.install(),NEW)
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(target))

    def test_checksum_failure_preserves_launcher(self):
        release,payload=fixture()
        payload['gestor.py']=b'tampered'
        with patch('actualizaciones.download',return_value=packed(payload)):
            with self.assertRaises(RuntimeError): self.up.install(release)
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))
        self.assertFalse(self.up.folder(NEW).exists())
        self.tests.assert_not_called()

    def test_candidate_test_failure_preserves_launcher(self):
        self.tests.side_effect=RuntimeError('test failed')
        with self.assertRaises(RuntimeError): self.install()
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))
        self.assertFalse(self.up.folder(NEW).exists())

    def test_unmount_required_no_download(self):
        self.unmounted.side_effect=RuntimeError('mounted')
        with patch('actualizaciones.download') as get:
            with self.assertRaises(RuntimeError): self.install()
            get.assert_not_called()
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))

    def test_modified_launcher_refused(self):
        self.launcher.write_bytes(b'changed')
        with patch('actualizaciones.download') as get:
            with self.assertRaises(RuntimeError): self.install()
            get.assert_not_called()
        self.assertEqual(self.launcher.read_bytes(),b'changed')

    def test_rollback_only_same_profile(self):
        valid=self.local('2.4.3')
        bad=self.local('2.4.2',dict(root='/other',uuid='wrong',vm_uuid='wrong'))
        self.assertEqual(self.up.previous(),['2.4.3'])
        with self.assertRaises(RuntimeError): self.up.rollback('2.4.2')
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))
        self.assertEqual(self.up.rollback('2.4.3'),'2.4.3')
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(valid))

    def test_wrong_version_in_package(self):
        release,payload=fixture()
        payload['actualizaciones.py']=b"VERSION='9.9.9'\n"
        release['files']['actualizaciones.py']=hashlib.sha256(payload['actualizaciones.py']).hexdigest()
        with patch('actualizaciones.download',return_value=packed(payload)):
            with self.assertRaises(RuntimeError): self.up.install(release)
        self.tests.assert_not_called()
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))

    def test_zip_extra_traversal_not_extracted(self):
        release,payload=fixture()
        folder=self.home/'stage'
        folder.mkdir()
        raw=packed(payload,[('wsm-gnome-manager-'+COMMIT+'/../../evil',b'unsafe')])
        stage_archive(raw,release,folder)
        self.assertFalse((self.home/'evil').exists())
        self.assertEqual((folder/'gestor.py').read_bytes(),payload['gestor.py'])

    def test_zip_missing_file_rejected(self):
        release,payload=fixture()
        del payload['gestor.py']
        folder=self.home/'stage'
        folder.mkdir()
        with self.assertRaises(RuntimeError): stage_archive(packed(payload),release,folder)

    def test_zip_symlink_rejected(self):
        release,payload=fixture()
        raw=io.BytesIO()
        with zipfile.ZipFile(raw,'w') as archive:
            for name,value in payload.items():
                entry=zipfile.ZipInfo('wsm-gnome-manager-'+COMMIT+'/'+name)
                if name=='gestor.py':
                    entry.create_system=3
                    entry.external_attr=0o120777<<16
                archive.writestr(entry,value)
        folder=self.home/'stage'
        folder.mkdir()
        with self.assertRaises(RuntimeError): stage_archive(raw.getvalue(),release,folder)

    def test_origin_restricted(self):
        with patch('actualizaciones.web.build_opener') as opener:
            with self.assertRaises(ValueError): download('https://example.com/archive.zip',1024)
            opener.assert_not_called()

    def test_activation_failure_keeps_old_launcher(self):
        with patch.object(self.up,'switch',side_effect=RuntimeError('activation failed')):
            with self.assertRaises(RuntimeError): self.install()
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))
        self.assertTrue(self.up.folder(NEW).is_dir())
        self.assertEqual(self.install(),NEW)

    def test_reactivate_bootstrap_after_legacy_rollback(self):
        old=self.local('2.4.3')
        self.up.rollback('2.4.3')
        source=self.home/'trusted-source'
        for name in REQUIRED:
            dst=source/name
            dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes((self.cur/name).read_bytes())
            dst.chmod(0o600)
        self.assertEqual(self.up.reactivate(source),VERSION)
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))
        self.up.rollback('2.4.3')
        (source/'gestor.py').write_bytes(b'changed')
        with self.assertRaises(RuntimeError): self.up.reactivate(source)
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(old))

    def test_existing_modified_target_never_overwritten(self):
        self.install()
        target=self.up.folder(NEW)
        new=ManagerUpdate(self.profile,target,self.home,self.base,NEW)
        new.rollback(VERSION)
        (target/'gestor.py').write_bytes(b'changed')
        with self.assertRaises(RuntimeError): self.install()
        self.assertEqual((target/'gestor.py').read_bytes(),b'changed')
        self.assertEqual(self.launcher.read_bytes(),desktop_bytes(self.cur))

if __name__=='__main__':
    unittest.main()

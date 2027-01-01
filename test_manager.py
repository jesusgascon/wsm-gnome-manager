"""Offline regression tests. No real guest, desktop, account or network."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import equipo
import idioma

def process_mask():
    return next(line.split()[1] for line in Path('/proc/self/status').read_text().splitlines()
                if line.startswith('Umask:'))


INITIAL_MASK = process_mask()


class Manager(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        with patch.object(equipo, 'profile', return_value={'root':str(self.root)}):
            import motor
        self.m = motor
        self.enterContext(patch.object(motor, 'root', self.root))
        self.enterContext(patch.object(motor, 'back', self.root/'backups'))
        self.assertEqual(process_mask(), INITIAL_MASK)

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

    def test_controller_identity(self):
        for kind in ('apple', '', 'bluetooth'):
            self.assertTrue(self.m.bluetooth_device(dict(kind=kind, vendor=0x05ac, product=0x828d)))
        self.assertFalse(self.m.bluetooth_device(dict(vendor=0x05ac, product=1)))

    def test_pending_boot(self):
        with patch.object(self.m,'active_pid',return_value=None), patch.object(self.m,'api') as api:
            self.assertEqual(self.m.launch_observation()[1], idioma.tr('QEMU aún sin confirmar'))
            api.assert_not_called()

    def test_stream_requires_boolean(self):
        with patch.object(self.m,'active_pid',return_value=15), patch.object(self.m,'api') as api:
            ready = dict(pid=15,state='ready')
            for reply in ({}, {'watching':1}, {'ok':False,'watching':True}, TimeoutError()):
                api.side_effect = [ready,reply]
                self.assertEqual(self.m.launch_observation()[1], idioma.tr('QEMU activo · Observador sin confirmar'))
            api.side_effect = [ready, {'watching':False}, ready, {'watching':True}]
            self.assertEqual(self.m.launch_observation()[1], idioma.tr('QEMU activo · Esperando al observador de ventanas'))
            self.assertEqual(self.m.launch_observation()[1], idioma.tr('QEMU activo · Observador conectado · Imagen sin verificar'))
            api.assert_called_with('stream/status',timeout=1)

    def test_boot_state_requires_matching_pid(self):
        with patch.object(self.m,'active_pid',return_value=15) as pid, patch.object(self.m,'api') as api:
            api.return_value = dict(pid=14, state='ready')
            self.assertIsNone(self.m.launch_observation()[0])
            api.return_value = dict(pid=15, state='waiting_for_guest')
            self.assertEqual(self.m.launch_observation()[0], idioma.tr('Esperando a macOS…'))
            pid.side_effect = [15,16]
            self.assertEqual(self.m.launch_observation(), (None,idioma.tr('QEMU aún sin confirmar')))

    def test_doctor_note(self):
        rows = self.m.diagnostics('[ok] KVM\n[note] Clipboard This compositor has no data-control protocol: the clipboard goes through X11.')
        self.assertEqual(len(rows),2)
        with patch.object(idioma,'active','es'):
            title,detail = idioma.doctor_row(*rows[1])
            self.assertEqual(title,'Portapapeles · Nota')
            self.assertIn('usa X11',detail)

    def test_guide_text(self):
        self.assertEqual(idioma.help_line('- **Uno** [dos](https://example.org) `a_b`'),'• Uno dos a_b')
        self.assertEqual(idioma.help_line('[English](README.md) · …'),'')
        self.assertEqual(idioma.help_line('| uno | dos |'),'uno · dos')
        for lang,wanted in [('es','dos'),('en','one')]:
            with patch.object(idioma,'active',lang):
                self.assertEqual(idioma.local_section('SECURITY.md','## English\none\n## Español\ndos').strip(),wanted)

    def test_diagnostics(self):
        self.assertEqual(len(self.m.diagnostics('[ok  ] KVM ready\n[note] Audio off')),2)

    def test_shortcut_rollback_respects_changed_paths(self):
        for case in ('unchanged','replaced','edited','origin_recreated'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                a,b,c,d,other=[Path(tmp)/name for name in ('a','b','c','d','other')]
                a.write_text('first')
                c.write_text('second')
                def fail(_):
                    if case=='replaced':
                        other.write_text('external')
                        other.replace(d)
                    if case=='edited':
                        d.write_text('external')
                    if case=='origin_recreated':
                        c.write_text('new')
                    raise OSError('settings')
                with patch.object(self.m,'members',return_value=['item']),patch.object(self.m,'write_members',side_effect=fail):
                    with self.assertRaises((OSError, RuntimeError)):
                        self.m.move_set([(a,b),(c,d)], ['item'], [])
                self.assertEqual(a.read_text(),'first')
                self.assertFalse(b.exists())
                if case=='unchanged':
                    self.assertEqual(c.read_text(),'second')
                    self.assertFalse(d.exists())
                elif case=='origin_recreated':
                    self.assertEqual(c.read_text(),'new')
                    self.assertEqual(d.read_text(),'second')
                else:
                    self.assertEqual(d.read_text(),'external')
                    self.assertFalse(c.exists())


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
        dst.mkdir(mode=0o700)
        for name in self.m.files:
            (src/name).touch()
            (dst/name).touch(mode=0o600)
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
        def copy_fixture(src,dst,progress):
            for name in self.m.files:
                shutil.copyfile(src/name,dst/name)
        def fake_run(*args, **kwargs):
            return '{"format":"qcow2"}' if args[1]=='info' else ''
        with patch.object(self.m,'vm',vm), patch.object(self.m,'back',back), \
                patch.object(self.m,'offline'), patch.object(self.m,'check'), \
                patch.object(self.m,'run',side_effect=fake_run), \
                patch.object(equipo, 'device', return_value='lab'), \
                patch.object(equipo, 'mounts', return_value={self.root: 'ext4'}), \
                patch.object(self.m, 'perfil', {'uuid':'lab'}), \
                patch.object(self.m, 'check_unused'), \
                patch.object(self.m,'copy',side_effect=copy_fixture):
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
                self.state(running), {'resolution':'1920x1080'}, self.state(running), {'ok':True},
                self.state(running,4,8192), {'resolution':'1920x1080'}, {'ok':True},
                self.state(running,4,8192), {'resolution':'2560x1440'}
            ]) as api:
                self.m.configure(4,8192,'2560x1440')
                self.assertEqual(api.call_args_list, [
                    (('settings/resources',),), (('settings/display',),),
                    (('settings/resources',),), (('settings/resources','4 8192'),),
                    (('settings/resources',),), (('settings/display',),), (('settings/display','2560x1440'),),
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
        for result in ({'ok':False}, TimeoutError()):
            with patch.object(self.m,'check'), patch.object(self.m,'api',side_effect=[
                self.state(), {'resolution':'1920x1080'}, self.state(), result,
                {'resolution':'1920x1080'}, self.state()
            ]) as api:
                with self.assertRaises(self.m.ConfigurationIncomplete) as caught:
                    self.m.configure(4,8192,'2560x1440')
                self.assertFalse(caught.exception.resources_saved)
                self.assertEqual([c.args for c in api.call_args_list if len(c.args)==2],
                                 [('settings/resources','4 8192')])

    def test_interleaved_configuration_reads(self):
        for case in ('initial','before_display','rollback','rollback_unavailable'):
            with self.subTest(case=case):
                current=self.state()
                screen=['1920x1080']
                writes=[]
                changed=False
                rejected=False
                def api(path, body=None):
                    nonlocal changed, rejected
                    if body is not None:
                        writes.append(body)
                        if path=='settings/resources':
                            current['cpus'],current['memory_mib']=map(int,body.split())
                            if case=='before_display':
                                screen[0]='3840x2160'
                            return {'ok':True}
                        rejected=True
                        return {'ok':False}
                    if path=='settings/resources':
                        if changed and case=='rollback_unavailable':
                            raise TimeoutError()
                        return current.copy()
                    if (case=='initial' and not writes or case.startswith('rollback') and rejected):
                        changed=True
                        current.update(cpus=8,memory_mib=10240)
                    return {'resolution':screen[0]}
                with patch.object(self.m,'check'),patch.object(self.m,'api',side_effect=api):
                    with self.assertRaises(RuntimeError):
                        self.m.configure(4,8192,'2560x1440',expected=(6,5120,'1920x1080'))
                if case=='before_display':
                    self.assertEqual(writes,['4 8192'])
                    self.assertEqual(screen[0],'3840x2160')
                else:
                    self.assertEqual(writes,[] if case=='initial' else ['4 8192','2560x1440'])
                    self.assertEqual((current['cpus'],current['memory_mib']),(8,10240))

    def test_settings_lock_across_post_and_release_on_error(self):
        def api(path,body=None):
            if body is None:
                return self.state() if path=='settings/resources' else {'resolution':'1920x1080'}
            with patch.object(self.m,'api') as second:
                with self.assertRaises(RuntimeError):
                    self.m.configure(8,10240,'1920x1080')
                second.assert_not_called()
            return {'ok':False}
        with patch.object(self.m,'check'),patch.object(self.m,'api',side_effect=api) as mock:
            with self.assertRaises(RuntimeError):
                self.m.configure(4,8192,'1920x1080')
            self.assertEqual([c.args for c in mock.call_args_list if len(c.args)==2],
                             [('settings/resources','4 8192')])
            self.m.configure(6,5120,'1920x1080')
        self.assertFalse(self.m.back.exists())


    def test_display_failure_preserves_concurrent_resources(self):
        current = self.state()
        writes = []
        def api(path, body=None):
            if path == 'settings/resources':
                if body is None:
                    return current.copy()
                writes.append(body)
                current['cpus'], current['memory_mib'] = map(int, body.split())
                return {'ok':True}
            if body is None:
                return {'resolution':'1920x1080'}
            current.update(cpus=8, memory_mib=10240)  # Another WSM client.
            return {'ok':False}

        with patch.object(self.m,'check'), patch.object(self.m,'api',side_effect=api):
            with self.assertRaises(RuntimeError):
                self.m.configure(4,8192,'2560x1440',expected=(6,5120,'1920x1080'))
        self.assertEqual((current['cpus'],current['memory_mib']), (8,10240))
        self.assertEqual(writes, ['4 8192'])

    def failed_display(self, failure, screen, resources):
        replies = [self.state(), {'resolution':'1920x1080'}, self.state(), {'ok':True},
                   self.state(False,4,8192), {'resolution':'1920x1080'}, failure, screen, resources]
        with patch.object(self.m,'check'), patch.object(self.m,'api',side_effect=replies) as api:
            with self.assertRaises(self.m.ConfigurationIncomplete) as caught:
                self.m.configure(4,8192,'2560x1440')
            self.assertEqual([c.args for c in api.call_args_list if len(c.args)==2],
                             [('settings/resources','4 8192'),('settings/display','2560x1440')])
            self.assertEqual([c.args for c in api.call_args_list[-2:]],
                             [('settings/display',),('settings/resources',)])
        self.assertTrue(caught.exception.resources_saved)
        return caught.exception

    def test_uncertain_display_failure_does_not_restore_blindly(self):
        for screen in ('2560x1440','3840x2160'):
            error = self.failed_display(TimeoutError(), {'resolution':screen}, self.state(False,4,8192))
            self.assertEqual(error.current,(4,8192,screen))
            self.assertEqual(error.partial,screen!='2560x1440')

    def test_display_rejected_preserves_resources_for_manual_correction(self):
        error = self.failed_display({'ok':False}, {'resolution':'1920x1080'}, self.state(False,4,8192))
        self.assertTrue(error.partial)
        self.assertEqual(str(error),idioma.tr('Configuración aplicada parcialmente'))
        self.assertEqual(error.previous,(6,5120,'1920x1080'))
        self.assertEqual(error.requested,(4,8192,'2560x1440'))
        self.assertEqual(error.current,(4,8192,'1920x1080'))

    def test_snapshot_only_shows_confirmed_fields(self):
        for screen, resources, expected in (
                (TimeoutError(),self.state(False,8,10240),(8,10240,None)),
                ({'resolution':'1920x1080'},OSError(),(None,None,'1920x1080')),
                ({'ok':False,'resolution':'1920x1080'},dict(cpus=True,memory_mib=5376),(None,5376,None)),
                ({'resolution':'private'},dict(cpus=8,memory_mib=-1),(8,None,None)),
                (None,dict(self.state(),ok=False),(None,None,None))):
            error = self.failed_display(RuntimeError('private'),screen,resources)
            self.assertFalse(error.partial)
            self.assertEqual(error.current,expected)
            self.assertEqual(str(error),idioma.tr('Configuración sin confirmar'))

    def test_display_only_rejection_never_writes_resources(self):
        with patch.object(self.m,'check'),patch.object(self.m,'api',side_effect=[
            self.state(), {'resolution':'1920x1080'}, {'ok':False},
            {'resolution':'1920x1080'}, self.state()
        ]) as api:
            with self.assertRaises(self.m.ConfigurationIncomplete) as caught:
                self.m.configure(6,5120,'2560x1440')
            self.assertFalse(caught.exception.partial)
            self.assertEqual([c.args for c in api.call_args_list if len(c.args)==2],
                             [('settings/display','2560x1440')])

    def test_lost_final_readback_never_reports_success(self):
        with patch.object(self.m,'check'),patch.object(self.m,'api',side_effect=[
            self.state(), {'resolution':'1920x1080'}, self.state(), {'ok':True},
            self.state(False,4,8192), {'resolution':'1920x1080'}, {'ok':True},
            OSError(), {'resolution':'2560x1440'}, self.state(False,4,8192)
        ]) as api:
            with self.assertRaises(self.m.ConfigurationIncomplete) as caught:
                self.m.configure(4,8192,'2560x1440')
            self.assertEqual(caught.exception.current,caught.exception.requested)
            self.assertFalse(caught.exception.partial)
            self.assertEqual([c.args[1] for c in api.call_args_list if len(c.args)==2],
                             ['4 8192','2560x1440'])

    def test_confirm_readback(self):
        with patch.object(self.m,'check'), patch.object(self.m,'api',side_effect=[
            self.state(), {'resolution':'1920x1080'}, self.state(), {'ok':True},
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


class Compatibility(unittest.TestCase):
    setUp = Manager.setUp

    def test_nonstandard_test_port_never_mixes_command_and_api(self):
        with patch.dict(os.environ, WSM_PORT='17422'), patch.object(self.m.web,'build_opener') as http:
            for action in (self.m.check, lambda: self.m.api('settings/resources'), lambda: self.m.icon_data('id')):
                with self.assertRaisesRegex(RuntimeError, '17421'):
                    action()
            http.assert_not_called()
            with self.assertRaises(RuntimeError):
                self.m.probe_resources()

    def test_local_versions_and_read_only_capabilities(self):
        header = self.root/'src/wsm-runtime/include/wsm/version.hpp'
        header.parent.mkdir(parents=True)
        header.write_text('inline constexpr const char* kWsmVersion = "0.2.9";')
        reims = self.root/'upstream/reims-vgpu'
        qemu = reims/'vendor/qemu'
        for path in (self.root, reims, qemu):
            (path/'.git').mkdir(parents=True)
        (self.root/'.git/HEAD').write_text('ref: refs/heads/linux-port\n')
        (self.root/'.git/packed-refs').write_text('a'*40+' refs/heads/linux-port\n')
        (reims/'.git/HEAD').write_text('b'*40+'\n')
        (qemu/'.git/HEAD').write_text('ref: refs/heads/main\n')
        (qemu/'.git/refs/heads').mkdir(parents=True)
        (qemu/'.git/refs/heads/main').write_text('c'*40+'\n')
        (qemu/'VERSION').write_text('10.2.0\n')
        responses = [dict(cpus=4, memory_mib=5120, max_cpus=8, max_mib=16384, running=False),
                     dict(resolution='1920x1080'), dict(gpu_desktop=False,enabled=False)]
        with patch.object(self.m,'api',side_effect=responses) as api, \
                patch.object(self.m.sp,'Popen',side_effect=AssertionError('unexpected subprocess')):
            result = self.m.compatibility()
        self.assertEqual(list(result), ['wsm','reims','kernel','qemu','api','integration'])
        self.assertEqual([c.args for c in api.call_args_list],
                         [('settings/resources',), ('settings/display',), ('settings/desktop-mode',)])
        self.assertIn('0.2.9', result['wsm'])
        self.assertIn('a'*12, result['wsm'])
        self.assertIn('b'*12, result['reims'])
        self.assertIn('c'*12, result['qemu'])
        self.assertIn('10.2.0', result['qemu'])
        self.assertEqual(result['kernel'], os.uname().release)
        self.assertEqual(result['integration'], idioma.tr('Compatible en las consultas comprobadas'))
        self.assertNotIn(str(self.root), str(result))

    def test_partial_or_missing_api_and_untrusted_metadata(self):
        git = self.root/'.git'
        git.mkdir()
        (git/'HEAD').symlink_to(self.root/'elsewhere')
        (self.root/'elsewhere').write_text('d'*40)
        reims = self.root/'upstream/reims-vgpu/.git'
        reims.mkdir(parents=True)
        os.mkfifo(reims/'HEAD')
        qemu = reims.parent/'vendor/qemu'
        qemu.mkdir(parents=True)
        (qemu/'VERSION').write_text('unknown private metadata')
        with patch.object(self.m,'api',side_effect=[{'running': True}, {'resolution':'1280x800'},
                                                    {'gpu_desktop':False}]):
            result = self.m.compatibility()
            self.assertEqual(result['integration'], idioma.tr('Parcial'))
            self.assertEqual(result['api'], 'settings/display')
            for key in ('wsm', 'reims', 'qemu'):
                self.assertEqual(result[key], idioma.tr('Sin comprobar'))
        with patch.object(self.m,'api',side_effect=TimeoutError('private data')):
            result = self.m.compatibility()
            self.assertEqual(result['integration'], idioma.tr('Sin comprobar'))
            self.assertNotIn('private', str(result))

    def test_reject_inconsistent_failed_responses(self):
        data = dict(ok=False, cpus=2, memory_mib=4096, max_cpus=4, max_mib=8192, running=True)
        with patch.object(self.m,'api',return_value=data):
            with self.assertRaises(RuntimeError):
                self.m.running()
            with self.assertRaises(RuntimeError):
                self.m.probe_resources()
        for settings, display in ((data, {'resolution':'1920x1080'}),
                                  (dict(data,ok=True), {'resolution':' '}),
                                  (dict(data,ok=True), {'ok':False,'resolution':'1920x1080'})):
            with patch.object(self.m,'check'), patch.object(self.m,'api',side_effect=[settings,display]) as api:
                with self.assertRaises(RuntimeError):
                    self.m.configure(2,4096,'1920x1080')
                self.assertEqual(api.call_count, 2)

    def test_status_distinguishes_refusal_from_unknown(self):
        from urllib.error import URLError
        with patch.object(self.m,'api',side_effect=URLError(ConnectionRefusedError())):
            self.assertEqual(self.m.running(), {})
        for failure in (TimeoutError(), URLError(TimeoutError()), ValueError(), RuntimeError()):
            with patch.object(self.m,'api',side_effect=failure), self.assertRaises(RuntimeError):
                self.m.running()

    def test_http_no_redirects_bounded_reads_and_private_errors(self):
        import io
        from urllib.error import HTTPError
        self.assertIsNone(self.m.LocalOnly().redirect_request(None,None,302,'',{},'https://example.invalid/'))
        with patch.object(self.m.web, 'build_opener') as factory:
            request = factory.return_value.open
            for data in (b'not json', b' '*2**21+b'{}'):
                request.return_value = io.BytesIO(data)
                with self.assertRaises(RuntimeError):
                    self.m.api('settings/resources')
                self.assertEqual(request.call_args.kwargs['timeout'], 2)
            request.side_effect = HTTPError('', 409, 'Conflict', {}, io.BytesIO(b'private name'))
            with self.assertRaisesRegex(RuntimeError, '409') as exc:
                self.m.api('apps/add-builtin','/Applications/Example.app')
            self.assertNotIn('private', str(exc.exception))
            self.assertEqual(request.call_args.kwargs['timeout'], 125)
            request.side_effect = None
            request.return_value = io.BytesIO(b'icon')
            self.assertEqual(self.m.icon_data('id'), b'icon')
            for call in factory.call_args_list:
                self.assertEqual(call.args[0].proxies, {})
                self.assertIsInstance(call.args[1], self.m.LocalOnly)


class ApplicationCatalog(unittest.TestCase):
    setUp = Manager.setUp

    def test_optional_basic_catalog_and_supported_paths(self):
        path = self.root/'src/wsm-manager/app.js'
        self.assertEqual(self.m.catalog(), [])
        path.parent.mkdir(parents=True)
        path.write_text('const DIFFERENT = [];')
        self.assertEqual(self.m.catalog(), [])
        path.write_text('const SYSTEM_APPS=[\n'
                        '{ path: "/Applications/One.app", name:"One", id:"example.One" },\n'
                        '{ id: "example.one", name: "Duplicate", path: "/Applications/Two.app" },\n'
                        '{ id: "x", name: "Unsafe", path: "/Applications/../X.app" },\n'
                        '{ id: "id", name: "Finder", path: "/System/Library/CoreServices/Finder.app" }];')
        self.assertEqual(self.m.catalog(), [('example.One','One','/Applications/One.app'),
                                            ('id','Finder','/System/Library/CoreServices/Finder.app')])

    def test_registered_path_wins_over_hidden_and_incomplete_duplicates(self):
        raw = (b'/System/Library/CoreServices/Applications/One.app\0ID\0'
               b'/Users/wsm/Applications/Copy.app\0Id\0'
               b'/Applications/One.app\0\0/Applications/One.app\0id\0')
        self.assertEqual(self.m.parse_scan(raw), [('id','One','/Applications/One.app')])
        self.assertFalse(self.m.supported('/Users/wsm/Applications/Copy.app'))
        self.assertFalse(self.m.supported('/System/Library/CoreServices/Applications/One.app'))

    def test_bad_record_does_not_hide_valid_apps(self):
        raw = (b'/Applications/\xff.app\0bad\0/Applications//Escaped.app\0bad2\0'
               b'/Applications/Control\x7f.app\0bad3\0/Applications/One.app\0good\0'
               b'/Applications/Two.app\0\xff\0')
        self.assertEqual(self.m.parse_scan(raw), [('good','One','/Applications/One.app'),
                                                  ('ruta:/Applications/Two.app','Two','/Applications/Two.app')])
        for broken in (raw[:-1], raw+b'/unfinished.app\0'):
            with self.assertRaises(ValueError):
                self.m.parse_scan(broken)

    def test_failed_cache_publication_keeps_previous_and_removes_own_temp(self):
        cache = self.root/'catalogo.bin'
        cache.write_bytes(b'/Applications/Old.app\0id\0')
        current = [('id','Current','/Applications/Current.app')]
        with patch.object(self.m,'scan',return_value=current), patch.object(self.m,'cache_file',cache), \
                patch.object(os,'replace',side_effect=OSError('no space')):
            self.assertEqual(self.m.scan_cached(), current)
            self.assertEqual(self.m.cached_apps(), [('id','Old','/Applications/Old.app')])
        self.assertEqual(list(self.root.iterdir()), [cache])

    def test_cache_ignores_links_and_pipes(self):
        cache = self.root/'catalogo.bin'
        other = self.root/'other'
        other.write_bytes(b'/Applications/Other.app\0id\0')
        with patch.object(self.m,'cache_file',cache):
            cache.symlink_to(other)
            self.assertEqual(self.m.cached_apps(), [])
            cache.unlink()
            os.mkfifo(cache)
            self.assertEqual(self.m.cached_apps(), [])

    def test_cache_limit_never_replaces_readable_offline_list(self):
        cache = self.root/'catalogo.bin'
        cache.write_bytes(b'/Applications/Old.app\0id\0')
        current = [('id','Current','/Applications/Current.app')]
        with patch.object(self.m,'scan',return_value=current), patch.object(self.m,'cache_file',cache):
            with patch.object(self.m,'CATALOG_LIMIT',26):
                self.assertEqual(self.m.scan_cached(), current)
                self.assertEqual(self.m.cached_apps(), [('id','Old','/Applications/Old.app')])
            self.assertEqual(self.m.scan_cached(), current)
            self.assertEqual(self.m.cached_apps(), current)

    def test_scan_refuses_invalid_ssh_port_and_unsafe_pins(self):
        vm = self.root/'vm'
        vm.mkdir()
        key = self.root/'runtime/config/guest/id_ed25519'
        key.parent.mkdir(parents=True)
        key.touch()
        hosts = self.root/'known_hosts'
        with patch.object(self.m,'vm',vm), patch.object(self.m,'check'), \
                patch.object(self.m,'__file__',str(self.root/'motor.py')), \
                patch.object(self.m,'running',return_value={'running':True}), \
                patch.object(self.m.sp,'run') as run:
            for port in ('true','"2222"','22.5'):
                (vm/'vm.toml').write_text('ssh_port='+port)
                with self.assertRaises(RuntimeError):
                    self.m.scan()
            (vm/'vm.toml').write_text('ssh_port=2222')
            hosts.symlink_to(key)
            with self.assertRaises(RuntimeError):
                self.m.scan()
            run.assert_not_called()
            hosts.unlink()
            run.return_value = subprocess.CompletedProcess([], 0, stdout=b'/Applications/App.app\0app\0')
            self.m.scan()
            self.assertIn('StrictHostKeyChecking=accept-new', run.call_args.args[0])
            hosts.touch(mode=0o600)
            hosts.write_text('fixture')
            self.m.scan()
            self.assertIn('StrictHostKeyChecking=yes', run.call_args.args[0])


class UsbHostHci(unittest.TestCase):
    def setUp(self):
        Manager.setUp(self)
        self.device = dict(vendor=0x05ac, product=0x828d, bus=1, address=8, kind='apple', attached=False)
        self.usb = self.root/'sys/bus/usb/devices'
        self.controllers = self.root/'sys/class/bluetooth'
        self.node = self.root/'sys/devices/usb1/1-2/1-2.1'
        for directory in (self.usb, self.controllers, self.node):
            directory.mkdir(parents=True)
        (self.usb/self.node.name).symlink_to(self.node)
        for key, value in (('busnum','1'),('devnum','8'),('idVendor','05ac'),('idProduct','828d')):
            (self.node/key).write_text(value+'\n')
        self.enterContext(patch.object(self.m, 'P', side_effect=lambda path: self.root/str(path).lstrip('/')))
        self.enterContext(patch.object(self.m, 'check'))

    def controller(self, node):
        child = node/(node.name+':1.0')/'bluetooth/hci0'
        child.mkdir(parents=True)
        (self.controllers/'hci0').symlink_to(child)

    def test_reported_bluetooth_of_another_vendor(self):
        (self.node/'idVendor').write_text('8087')
        (self.node/'idProduct').write_text('0033')
        self.controller(self.node)
        device = dict(self.device, vendor=0x8087, product=0x33, kind='bluetooth', host_hci=False)
        with patch.object(self.m, 'api', return_value=dict(ok=True,devices=[device])) as api:
            original, = self.m.usb_devices()
            self.assertIs(original.get('host_hci'), True)
            (self.controllers/'hci0').unlink()
            with self.assertRaises(RuntimeError):
                self.m.change_usb(original)
            self.assertEqual([c.args for c in api.call_args_list], [('usb/devices',)]*2)

    def test_exact_usb_identity(self):
        self.assertIs(self.m.usb_host_hci(self.device), False)
        self.controller(self.node)
        self.assertIs(self.m.usb_host_hci(self.device), True)
        for key in ('bus','address','vendor','product'):
            with self.subTest(key=key):
                self.assertIsNone(self.m.usb_host_hci(dict(self.device, **{key:self.device[key]+1})))
        (self.usb/'1-3').symlink_to(self.node)
        self.assertIsNone(self.m.usb_host_hci(self.device))

    def test_other_usb_device_and_incomplete_topology(self):
        self.controller(self.node/'1-2.1.3')
        self.assertIs(self.m.usb_host_hci(self.device), False)
        (self.controllers/'hci0').unlink()
        (self.controllers/'hci0').symlink_to(self.root/'gone')
        self.assertIsNone(self.m.usb_host_hci(self.device))
        (self.node/'devnum').write_text('invalid')
        self.assertIsNone(self.m.usb_host_hci(self.device))

    def test_local_hci_revalidated_before_assignment(self):
        data = dict(ok=True, devices=[dict(self.device, host_hci=True)])
        with patch.object(self.m, 'api', return_value=data) as api:
            original, = self.m.usb_devices()
            self.assertIs(original['host_hci'], False)
            self.assertTrue(self.m.bluetooth_device(original))
            self.controller(self.node)
            with self.assertRaises(RuntimeError):
                self.m.change_usb(original)
            self.assertEqual([c.args for c in api.call_args_list], [('usb/devices',)]*2)


class Graphics(unittest.TestCase):
    def setUp(self):
        Manager.setUp(self)
        self.enterContext(patch.object(self.m, 'check'))
        self.pid = self.enterContext(patch.object(self.m, 'active_pid',return_value=15))
        self.info = {'vm/status':dict(pid=15,state='ready',last_error='PRIVATE'),
                     'settings/display':dict(resolution='3840x2160'),
                     'settings/desktop-mode':dict(enabled=False,gpu_desktop=False),
                     'settings/ui-scale':dict(scale=125),
                     'stream/status':dict(watching=True,frames=0,transport='vnc'),
                     'stream/latency':dict(dump_ms=1),
                     'stream/windows':[dict(bundle='com.apple.finder',w=902,h=501,covered=1,
                                            layer=0,missing=0,title='PRIVATE',x=12345)]}
        def read(path,*,timeout):
            self.assertEqual(timeout, 1)
            return self.info[path]
        self.api = self.enterContext(patch.object(self.m, 'api',side_effect=read))

    def test_read_only_no_image_or_titles(self):
        text = self.m.graphics_report()
        self.assertIn('3840x2160',text)
        self.assertIn('902×501',text)
        self.assertIn('vnc',text)
        self.assertIn('125 %',text)
        self.assertNotIn('PRIVATE',text)
        self.assertNotIn('12345',text)
        self.assertEqual([x.args[0] for x in self.api.call_args_list],list(self.info))

    def test_lab05_scale_changes_without_desktop_size(self):
        info = self.info['stream/latency']
        info.update(lab_source=1, lab_fw=2560, lab_fh=1440, lab_resizes=0, extra='PRIVATE')
        for n, (w, h) in enumerate(((3360,1890), (3840,2160), (3360,1890))):
            info.update(lab_sw=w, lab_sh=h, lab_changes=n)
            report = self.m.graphics_report()
            self.assertIn(f'{w}×{h} · CoreGraphics', report)
            self.assertIn('2560×1440', report)
            self.assertIn(self.m.tr('Cambios de tamaño lógico detectados') + f' · {n}', report)
            self.assertIn(self.m.tr('Avisos de cambio de tamaño por RFB') + ' · 0', report)
            self.assertNotIn('PRIVATE', report)
        info['lab_source'] = 0
        self.info['stream/status']['transport'] = 'screendump'
        report = self.m.graphics_report()
        self.assertIn('3360×1890 · NSScreen', report)
        self.assertNotIn('2560×1440', report)

    def test_lab05_rejects_malformed_and_stale_measurements(self):
        data = dict(lab_sw=3360, lab_sh=1890, lab_source=1, lab_fw=2560, lab_fh=True,
                    lab_changes=-1, lab_resizes='PRIVATE')
        self.assertEqual(len(self.m.lab_display(data,'vnc')), 1)
        for key, bad in [('lab_sw',1), ('lab_sh',99999), ('lab_source',True),
                         ('lab_source','PRIVATE'), ('lab_source',2), ('lab_sw',3.5)]:
            self.assertEqual(self.m.lab_display(dict(data, **{key:bad}), 'vnc'), [])
        self.info['stream/latency'] = dict(data, ok=False)
        self.assertNotIn('CoreGraphics', self.m.graphics_report())
        self.info['stream/latency'] = data
        self.pid.side_effect = [15,16]
        self.assertNotIn('CoreGraphics', self.m.graphics_report())

    def test_configuration_not_equated_with_current_display(self):
        self.info['settings/display']['resolution']='1920x1080'
        with patch.object(self.m,'local_text',return_value='[extra_env]\nREIMS_VGPU_HEADLESS_MODE="2560x1440"\nOTHER="PRIVATE"'):
            report = self.m.graphics_report()
            self.assertIn('1920x1080',report)
            self.assertIn('2560x1440',report)
            self.assertNotIn('PRIVATE',report)

    def test_stale_pid_rejects_all_stream_data(self):
        self.pid.side_effect = [15,16]
        self.assertNotIn('902×501',self.m.graphics_report())
        self.pid.side_effect = None
        self.info['vm/status']['pid'] = 999
        self.assertNotIn('vnc',self.m.graphics_report())
        self.api.reset_mock()
        self.assertIsNone(self.m.launch_observation()[0])
        self.assertEqual(self.api.call_count,1)

    def test_no_apps_in_gpu_or_unknown(self):
        for mode in ({},{'gpu_desktop':True},{'gpu_desktop':0,'enabled':False},
                     {'gpu_desktop':False,'enabled':True}):
            self.info['settings/desktop-mode']=mode
            self.assertNotIn('vnc',self.m.graphics_report())
            self.assertNotIn('stream/status',[x.args[0] for x in self.api.call_args_list])

    def test_no_details_for_inactive_or_malformed_stream(self):
        for stream in ({'watching':False}, {'watching':1}, {'watching':True,'ok':False}):
            self.info['stream/status']=stream
            self.assertNotIn('902×501',self.m.graphics_report())
        self.info['stream/status']=dict(watching=True,transport='PRIVATE',frames=True)
        self.info['stream/windows']=[dict(self.info['stream/windows'][0],w=True)]
        text=self.m.graphics_report()
        for value in ('PRIVATE','True','902×501'):
            self.assertNotIn(value,text)

    def test_several_windows_and_panels(self):
        w=self.info['stream/windows'][0]
        self.assertEqual(self.m.finder_summary([w,dict(w,layer=2),dict(w,missing=1)]).count('×'),1)
        self.assertEqual(self.m.finder_summary([w]*1000).count('×'),6)
        for data in ([None],{'ok':False},[dict(w,covered=-2)]):
            self.assertNotIn('902',self.m.finder_summary(data))

    def test_finder_overlap_is_distinct_from_wsm_coverage_and_private(self):
        w = dict(self.info['stream/windows'][0], wid=1234567, pid=45678, y=-7890, menu=0, covered=0)
        self.info['stream/windows'] = [
            w, dict(w, wid=1234568, x=12400), dict(w, wid=1234569, x=15000),
            dict(w, wid=1234570, menu=1), dict(w, wid=1234571, missing=1),
            dict(w, wid=1234572, layer=2), dict(w, wid=1234573, bundle='PRIVATE')]
        text = self.m.graphics_report()
        self.assertIn('(3)', text)
        self.assertIn(idioma.tr('Ventanas de Finder que se solapan entre sí en macOS') + ' · 2', text)
        for value in ('PRIVATE', '12345', '45678', '7890', '12400', '15000'):
            self.assertNotIn(value, text)
        self.assertEqual([x.args[0] for x in self.api.call_args_list], list(self.info))

    def test_finder_overlap_distinct_windows_and_touching_edges(self):
        w = dict(self.info['stream/windows'][0], wid=1, x=-902, y=0)
        edge = dict(w, wid=2, x=0)
        self.assertEqual(self.m.finder_overlap([w, edge, dict(w, wid=3, y=501)]), '0')
        self.assertEqual(self.m.finder_overlap([w, edge, dict(w, wid=3, x=-1)]), '3')
        self.assertEqual(self.m.finder_overlap([w, dict(w, wid=2, h=100, w=100)]), '2')

    def test_finder_overlap_optional_data_and_work_limit(self):
        w = dict(self.info['stream/windows'][0], wid=1, y=0)
        for values in (dict(wid=1), dict(wid=True), dict(y='PRIVATE'), dict(x=None), dict(x=10**30)):
            text = self.m.finder_summary([w, dict(w, wid=2) | values])
            self.assertIn('902×501', text)
            self.assertIn(' · ?', text)
            self.assertNotIn('PRIVATE', text)
        self.assertEqual(self.m.finder_overlap([dict(w, wid=i+1) for i in range(65)]), '?')

    def test_finder_focus_compares_stable_numbers_without_ids(self):
        a = dict(self.info['stream/windows'][0], wid=1234567, pid=45678, y=0, finder_focus=2)
        b = dict(a, wid=1234568, w=810, finder_focus=1)
        c = dict(a, wid=1234569, w=770, finder_focus=0)
        self.info['stream/windows'] = [c, a, b, dict(a, menu=1), dict(a, missing=1),
                                       dict(a, layer=8), dict(a, bundle='PRIVATE')]
        text = self.m.graphics_report()
        host = idioma.tr('Última selección de Finder en GNOME')
        front = idioma.tr('Ventana al frente en macOS')
        self.assertIn(host + ' · #2 / ' + front + ' · #1', text)
        self.assertIn('#1 · 902×501', text)
        self.assertIn('#2 · 810×501', text)
        self.assertIn('#3 · 770×501', text)
        self.assertEqual(self.m.finder_summary([c, a, b]), self.m.finder_summary([b, c, a]))
        for value in ('PRIVATE', '12345', '45678'):
            self.assertNotIn(value, text)
        self.assertEqual([x.args[0] for x in self.api.call_args_list], list(self.info))
        aligned = self.m.finder_summary([dict(b, finder_focus=3), c, dict(a, finder_focus=0)])
        self.assertIn(host + ' · #2 / ' + front + ' · #2', aligned)

    def test_finder_focus_optional_and_unconfirmed(self):
        a = dict(self.info['stream/windows'][0], wid=10, y=0)
        b = dict(a, wid=11)
        host = idioma.tr('Última selección de Finder en GNOME')
        front = idioma.tr('Ventana al frente en macOS')
        unknown = idioma.tr('Sin confirmar')
        self.assertNotIn(host, self.m.finder_summary([a,b]))
        self.assertNotIn(host, self.m.finder_summary([dict(a, finder_focus=3)]))
        text = self.m.finder_summary([dict(a, finder_focus=0), dict(b, finder_focus=2)])
        self.assertIn(host + ' · ' + unknown + ' / ' + front + ' · #2', text)
        unconfirmed = host + ' · ' + unknown + ' / ' + front + ' · ' + unknown
        for change in ({}, dict(wid=10, finder_focus=0), dict(wid=[], finder_focus=0),
                       *(dict(finder_focus=f) for f in (True, 'PRIVATE', None, -1, 4, 1, 2, 3))):
            with self.subTest(change=change):
                text = self.m.finder_summary([dict(a, finder_focus=3), b | change])
                self.assertIn(unconfirmed, text)
                self.assertIn('902×501', text)
                self.assertNotIn('PRIVATE', text)
        large = self.m.finder_summary([dict(a, wid=i+1, finder_focus=3 if not i else 0) for i in range(65)])
        self.assertIn(unconfirmed, large)
        self.assertEqual(large.count('×'), 6)

    def test_possible_left_crop_without_coordinates(self):
        w = dict(self.info['stream/windows'][0], x=-12345)
        label = idioma.tr('Posible recorte izquierdo · Ventanas de Finder con posición horizontal negativa')
        text = self.m.finder_summary([w])
        self.assertIn(label + ' · 1', text)
        self.assertNotIn('12345', text)
        for x in (0, None, False, -100000):
            self.assertNotIn(label, self.m.finder_summary([dict(w, x=x)]))

    def test_conflicting_guest_signal_does_not_confirm_ready(self):
        ready = self.info['vm/status']
        self.assertEqual(self.m.guest_phase(ready,15),'ready')
        for connected in (False, 1, None, 'true'):
            with self.subTest(connected=connected):
                self.assertEqual(self.m.guest_phase(dict(ready,guest_connected=connected),15),'')

    def test_application_requires_frames_except_desktop(self):
        item=dict(title='Finder')
        for n in (False,0,True,None,-1,'1'):
            self.assertFalse(self.m.window_reported([dict(item,frames=n)],'Finder'))
        self.assertTrue(self.m.window_reported([dict(item,frames=2)],'finder'))
        self.assertTrue(self.m.window_reported([dict(item,desktop=True,frames=0)],'Finder'))
        self.assertFalse(self.m.window_reported([dict(item,frames=1,ok=False)],'Finder'))


class BootChecks(unittest.TestCase):
    def setUp(self):
        Manager.setUp(self)
        self.vm = self.root/'machine'
        self.vm.mkdir()
        self.enterContext(patch.object(self.m,'vm',self.vm))
        self.enterContext(patch.object(self.m.equipo,'mounts',return_value={}))
        self.enterContext(patch.object(self.m,'check_location'))

    def test_boot_lock_orders_and_error(self):
        with self.assertRaisesRegex(ValueError,'simulated'), self.m.boot_lock():
            with self.assertRaises(RuntimeError), self.m.boot_lock():
                self.fail('duplicate')
            with self.assertRaises(RuntimeError), self.m.backup_lock(create=True):
                self.fail('maintenance')
            raise ValueError('simulated')
        self.assertFalse(self.m.back.exists())
        with self.m.backup_lock(create=True):
            with self.assertRaises(RuntimeError), self.m.boot_lock():
                self.fail('boot')
        with self.m.boot_lock():
            pass

    def test_mode_change_blocks_finder_and_shared_start(self):
        with self.m.boot_lock(), patch.object(self.m,'share_status',return_value=True), patch.object(self.m,'api') as api:
            with self.assertRaises(RuntimeError):
                self.m.open_finder()
            api.assert_not_called()
        with self.m.backup_lock(launch=True):
            with self.assertRaises(RuntimeError), self.m.boot_lock():
                self.fail('shared launch still active')

    def test_timeout_keeps_lock_until_child_exits(self):
        import time
        script = self.root/'wait.py'
        script.write_text('import time, pathlib\nfor i in range(300):\n if pathlib.Path(__file__).with_suffix(".end").exists():break\n time.sleep(.01)\n')
        try:
            with self.assertRaises(RuntimeError), self.m.boot_lock() as locks:
                self.m.run_boot(sys.executable,script,locks,timeout=0.1)
            with self.assertRaises(RuntimeError), self.m.backup_lock(create=True):
                self.fail('lost lock')
            with self.assertRaises(RuntimeError), self.m.boot_lock():
                self.fail('duplicate')
        finally:
            script.with_suffix('.end').touch()
        for _ in range(200):
            try:
                with self.m.backup_lock(create=True):
                    return
            except RuntimeError:
                time.sleep(.01)
        self.fail('lock leaked')

    def test_command_exit_zero_does_not_confirm_a_session(self):
        good = dict(pid=42,state='ready')
        mode = dict(gpu_desktop=False,enabled=False)
        for status,display,pids in (({},mode,[42]), (dict(good,state='starting'),mode,[42]),
                (dict(good,pid=43),mode,[42]), (good,{},[42]), (good,mode,[42,43]),
                (dict(good,state='paused'),mode,[42]), (dict(good,state=[]),mode,[42])):
            with self.m.boot_lock() as locks, patch.object(self.m,'run_boot') as run, \
                    patch.object(self.m,'api',side_effect=[status,display]), patch.object(self.m,'active_pid',side_effect=pids):
                with self.assertRaises(RuntimeError):
                    self.m.boot_command('apps',locks)
                run.assert_called_once()

    def test_expired_or_nonzero_command_is_not_repeated(self):
        for error in (TimeoutError(), RuntimeError('exit 1')):
            with self.m.boot_lock() as locks, patch.object(self.m,'run_boot',side_effect=error) as run, \
                    patch.object(self.m,'api') as api, self.assertRaises(RuntimeError):
                self.m.boot_command('apps',locks)
            run.assert_called_once()
            api.assert_not_called()

    def test_empty_post_and_truncated_response(self):
        import http.client
        with patch.object(self.m,'local_http') as session:
            response=session.return_value.open.return_value.__enter__.return_value
            response.read.return_value=b'{"ok":true}'
            self.m.api('fs/open','')
            self.assertEqual(session.return_value.open.call_args.kwargs['timeout'],125)
            self.m.api('vm/status')
            self.assertEqual(session.return_value.open.call_args.kwargs['timeout'],2)
            response.read.side_effect=http.client.IncompleteRead(b'{')
            self.assertEqual(self.m.optional_status('vm/status'),{})

    def test_changed_resources_before_resolution_save(self):
        r=dict(cpus=8,memory_mib=30720,max_cpus=16,max_mib=32768,running=True)
        with patch.object(self.m,'check'),patch.object(self.m,'api',side_effect=[r,{'resolution':'3840x2160'}]) as api:
            with self.assertRaises(RuntimeError):
                self.m.configure(6,30720,'1920x1080',expected=(6,30720,'3840x2160'))
            self.assertEqual(api.call_count,2)

    def test_finder_timeout_never_retried(self):
        with patch.object(self.m,'check_launch'),patch.object(self.m,'share_status',return_value=True), \
             patch.object(self.m,'api',side_effect=TimeoutError()) as api:
            with self.assertRaises(RuntimeError):
                self.m.open_finder()
            api.assert_called_once_with('fs/open','')


class RestartVM(unittest.TestCase):
    setUp = Manager.setUp

    def scenario(self, mode='window', fault=None):
        from unittest.mock import Mock
        import experimentales as lab
        vm = self.root/'vm'
        vm.mkdir(exist_ok=True)
        pidfile = vm/'qemu.pid'
        cfg = self.root/'runtime/config'
        cfg.mkdir(parents=True,exist_ok=True)
        pidfile.write_text('123')
        (vm/'vm.toml').write_text('graphics="vmware-svga"\nmemory_mib = 1\n')
        order = []
        def engine(manager):
            if fault == 'lab_before_stop' and 'unmount' in order:
                return 'original'
            if fault == 'lab_after_stop' and 'stop' in order:
                return 'off'
            if fault == 'lab_after_boot' and 'boot' in order:
                return '1011'
            return '1111'
        check_engine = lab.boot_guard(self.m, '1111')
        def api(path, **kw):
            if path == 'health':
                return dict(service='wsmd',status='ok')
            if path == 'stream/status':
                return {'watching': fault != 'disconnected'}
            if path == 'settings/desktop-mode':
                return {'gpu_desktop':mode != 'apps' if fault != 'mode' else mode == 'apps',
                        'enabled': fault == 'desktop_streaming'}
            self.assertEqual(path,'vm/status')
            if fault == 'offline_after_stop' and 'stop' in order:
                raise OSError('offline')
            if fault == 'wrong_pid' and not order:
                return {'pid':999}
            if fault == 'off' and not order:
                return {'pid':0}
            return {'pid':int(pidfile.read_text()) if pidfile.exists() else 0, 'state':'ready'}
        def command(*args, **kw):
            if args[1] == 'stop':
                self.assertEqual(args, (self.root/'wsm','stop'))
                order.append('stop')
                if fault == 'stop_failed':
                    raise RuntimeError('stop failed')
                if fault != 'still_running':
                    pidfile.unlink()
                if fault == 'pending_after_stop':
                    (self.m.back/'.restaurar-interrupted').mkdir(parents=True)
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
        # The PID file is real. Simulate only /proc/<pid>/exe matching the expected QEMU.
        with patch.object(Path, 'samefile', return_value=True), patch.object(lab,'active_engine',side_effect=engine), \
                patch.object(self.m,'check'), patch.object(self.m,'root',self.root), patch.object(self.m,'vm',vm), patch.object(self.m,'binario',self.root/'wsm'), patch.object(self.m,'api',side_effect=api), patch.object(self.m,'run',side_effect=command), patch.object(self.m,'run_boot',side_effect=lambda script,mode,locks: command(script,mode)), patch.object(self.m.time,'monotonic',side_effect=[0,31]):
            if fault:
                with self.assertRaises((RuntimeError,OSError)):
                    self.m.restart_vm(mode,disconnect,check_engine=check_engine)
            else:
                self.m.restart_vm(mode,disconnect,check_engine=check_engine)
        return order

    def test_restart_rejects_lost_or_changed_engine_without_retry(self):
        for mode in ('window','start','apps'):
            for fault,order in [('lab_before_stop',['unmount']), ('lab_after_stop',['unmount','stop']),
                                ('lab_after_boot',['unmount','stop','boot'])]:
                with self.subTest(mode=mode,fault=fault):
                    (self.root/'runtime/config/gpu-desktop-window').unlink(missing_ok=True)
                    self.assertEqual(self.scenario(mode,fault),order)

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

    def test_reused_pid_never_stops_another_process(self):
        vm = self.root/'vm'
        vm.mkdir()
        (vm/'qemu.pid').write_text('42')
        with patch.object(self.m,'check'), patch.object(self.m,'vm',vm), \
                patch.object(self.m,'api',return_value={'pid':42}), patch.object(Path,'samefile',return_value=False), \
                patch.object(self.m,'run') as command, self.assertRaises(RuntimeError):
            self.m.restart_vm('window',lambda:self.fail('unexpected unmount'))
        command.assert_not_called()

    def test_changed_identity_after_unmount_prevents_stop(self):
        with patch.object(self.m,'active_pid',side_effect=[123,None]):
            self.assertEqual(self.scenario(fault='stale_after_unmount'), ['unmount'])

    def test_busy_mount_never_stops(self):
        self.assertEqual(self.scenario(fault='busy'),['unmount'])

    def test_failed_or_unconfirmed_stop_never_starts(self):
        for fault in ('stop_failed','still_running','offline_after_stop'):
            self.assertEqual(self.scenario(fault=fault),['unmount','stop'])

    def test_failed_boot_or_wrong_mode_not_success(self):
        for fault in ('boot_missing','mode'):
            self.assertEqual(self.scenario(fault=fault),['unmount','stop','boot'])
        self.assertEqual(self.scenario('apps', 'desktop_streaming'), ['unmount','stop','boot'])
        self.assertEqual(self.scenario('apps', 'disconnected'), ['unmount','stop','boot'])

    def test_pending_restart_before_and_after_stop(self):
        with patch.object(equipo, 'mounts', return_value={}):
            for mode in ('window', 'start', 'apps'):
                with self.subTest(mode=mode), patch.object(self.m, 'back', self.root/mode/'backups'):
                    self.m.back.mkdir(parents=True)
                    self.assertEqual(self.scenario(mode, 'pending_after_stop'), ['unmount','stop'])
                    self.assertEqual(self.scenario(mode, 'pending_before_stop'), [])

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
            with patch.object(self.m, 'check_launch') as guard:
                self.m.open_finder()
                guard.assert_called_once_with()
            api.assert_called_with('fs/open', '')

    def test_finder_preflight_failure_blocks_open(self):
        with patch.object(self.m, 'share_status', return_value=True), patch.object(
                self.m, 'check_launch', side_effect=RuntimeError('RAM')), patch.object(self.m, 'api') as api:
            with self.assertRaisesRegex(RuntimeError, 'RAM'):
                self.m.open_finder()
            api.assert_not_called()

    def test_add_requires_confirmation(self):
        app = '/Applications/Example.app'
        found = [('example', 'Example', app)]
        with patch.object(self.m, 'check'), patch.object(self.m, 'running', return_value={'running':True}), patch.object(self.m, 'api') as api:
            for result in ({'ok':False}, {'ok':1,'job':5}, {}, None, {'ok':True},
                           {'ok':True,'job':True}, {'ok':True,'job':0}):
                api.return_value = result
                with self.assertRaises(RuntimeError):
                    self.m.add(app, found)
            api.return_value = {'ok':True,'job':7}
            self.m.add(app, found)
            api.assert_called_with('apps/add-builtin', app)

    def test_ambiguous_status_does_not_add_or_scan(self):
        app = '/Applications/Example.app'
        with patch.object(self.m, 'check'), patch.object(self.m, 'api') as api:
            for result in (None, {}, {'running':1}, {'running':'false'}):
                api.return_value = result
                with self.assertRaises(RuntimeError):
                    self.m.add(app, [('example','Example',app)])
                with self.assertRaises(RuntimeError):
                    self.m.scan()
            self.assertTrue(all(call.args == ('settings/resources',) for call in api.call_args_list))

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

    def test_move_preserves_concurrent_location_update(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root/'prefs')):
            prefs = self.m.location_settings()
            other = dict(source=str(self.back), target=str(self.back), inode=self.back.stat().st_ino)
            def change(*args):
                prefs.write_json(other)
            with self.assertRaises(RuntimeError):
                self.m.move_backups(Path(temp), change)
            self.assertEqual(__import__('json').loads(prefs.path.read_text()), other)
            self.assertTrue(self.old.is_dir())
            self.assertFalse((Path(temp)/'backups').exists())

    def test_move_rechecks_published_location_before_rename(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root/'prefs')):
            prefs = self.m.location_settings()
            other = dict(source=str(self.back), target=str(self.back), inode=self.back.stat().st_ino)
            sync = os.fsync
            def changed(fd):
                sync(fd)
                if os.path.samestat(os.fstat(fd), prefs.directory.stat()):
                    prefs.write_json(other)
            with patch.object(os, 'fsync', side_effect=changed), self.assertRaises(RuntimeError):
                self.m.move_backups(Path(temp))
            self.assertEqual(__import__('json').loads(prefs.path.read_text()), other)
            self.assertTrue(self.old.is_dir())
            self.assertFalse((Path(temp)/'backups').exists())

    def test_move_sync_failure_reports_both_paths(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root/'prefs')):
            parent = Path(temp)
            target = parent/'backups'
            sync = os.fsync
            seen = []
            def fail(fd):
                for directory in (parent, self.root):
                    if target.exists() and os.path.samestat(os.fstat(fd), directory.stat()):
                        seen.append(directory)
                        if directory == parent:
                            raise OSError('destination sync failed')
                return sync(fd)
            with patch.object(os, 'fsync', side_effect=fail), self.assertRaises(RuntimeError) as error:
                self.m.move_backups(parent)
            self.assertEqual(seen, [parent, self.root])
            for path in (self.back, target):
                self.assertIn(str(path), str(error.exception))
            self.assertEqual(self.m.stored_location(), target)
            self.m.verify(target/self.old.name)

    def test_launch_excludes_maintenance_after_move(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root/'prefs')):
            self.m.move_backups(Path(temp))
            moved = self.m.back
            selected = moved/self.old.name
            before = self.m.backup_inventory(selected)
            busy = idioma.tr('Hay una operación de copias, configuración o arranque en curso.')
            with self.m.backup_lock(launch=True):
                for operation in (self.m.backup, lambda: self.m.restore(selected),
                                  lambda: self.m.compact_disk(None, selected),
                                  lambda: self.delete(selected), lambda: self.m.move_backups(self.root)):
                    with self.assertRaises(RuntimeError) as err:
                        operation()
                    self.assertEqual(str(err.exception), busy)
                self.assertEqual(self.m.backup_inventory(selected), before)
            # A stale instance must not recreate the default folder after the move.
            with patch.object(self.m, 'back', self.back):
                with self.assertRaises(RuntimeError):
                    self.m.backup()
                with self.assertRaises(RuntimeError), self.m.backup_lock(launch=True):
                    self.fail('stale backup location accepted')
            self.assertFalse(self.back.exists())
            self.m.move_backups(self.root)
            self.m.verify(self.old)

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

    def test_delete_preserves_late_write_through_open_descriptor(self):
        mkdir = os.mkdir
        with (self.old/'wsm-default/disk.qcow2').open('ab') as writer:
            def changed(name, *args, **kwargs):
                mkdir(name, *args, **kwargs)
                if str(name).startswith('.eliminando-'):
                    writer.write(b'late')
                    writer.flush()
            with patch.object(os, 'mkdir', changed), self.assertRaises(RuntimeError) as err:
                self.delete()
        hidden, = self.back.glob('.eliminando-*')
        self.assertIn(str(hidden), str(err.exception))
        self.assertTrue((hidden/self.old.name/'wsm-default/disk.qcow2').read_bytes().endswith(b'late'))
        issues = []
        self.assertTrue(self.m.list_backups(issues)[1])
        self.assertIn(hidden.name, [name for name, reason in issues])
        self.m.verify(self.new)

    def test_delete_never_removes_extra_in_isolation_directory(self):
        mkdir = os.mkdir
        def changed(name, *args, **kwargs):
            mkdir(name, *args, **kwargs)
            if str(name).startswith('.eliminando-'):
                (self.back/name/'note').write_bytes(b'external')
        with patch.object(os, 'mkdir', changed), self.assertRaises(RuntimeError):
            self.delete()
        hidden, = self.back.glob('.eliminando-*')
        self.assertEqual((hidden/'note').read_bytes(), b'external')
        self.assertTrue(self.old.is_dir())
        self.m.verify(self.new)

    def test_delete_never_removes_late_entry_during_cleanup(self):
        unlink = os.unlink
        def changed(name, *args, **kwargs):
            if name == 'SHA256SUMS':
                hidden, = self.back.glob('.eliminando-*')
                (hidden/self.old.name/'wsm-default/late').write_bytes(b'external')
            return unlink(name, *args, **kwargs)
        with patch.object(os, 'unlink', changed), self.assertRaises(RuntimeError):
            self.delete()
        hidden, = self.back.glob('.eliminando-*')
        self.assertEqual((hidden/self.old.name/'wsm-default/late').read_bytes(), b'external')
        self.m.verify(self.new)

    def test_interrupted_deletion_reports_isolated_copy(self):
        with patch.object(os, 'unlink', side_effect=PermissionError('interrupted')):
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

    def test_compaction_rejects_late_edits_even_without_savings(self):
        expected = self.m.compact_analysis()['identity']
        for phase, self.failure in (('Comparando ambos discos', 'no_saving'),
                                    ('Sustituyendo el disco comprobado', None)):
            def edit(message, *_):
                if message == idioma.tr(phase):
                    new, = self.vm.glob('.compactando-*/disk.qcow2')
                    new.write_bytes(b'changed')
            with self.subTest(phase=phase), patch.object(self.m, 'compact_exchange') as exchange:
                with self.assertRaises(RuntimeError):
                    self.m.compact_disk(expected, self.copy, edit)
                exchange.assert_not_called()
                self.assertEqual(self.m.compact_identity(self.disk), expected)

    def test_compaction_never_writes_or_removes_replaced_target(self):
        expected = self.m.compact_analysis()['identity']
        def replace(message, *_):
            if message == idioma.tr('Compactando el disco QCOW2'):
                new, = self.vm.glob('.compactando-*/disk.qcow2')
                new.rename(self.root/'held')
                new.write_bytes(b'foreign')
        with self.assertRaises(RuntimeError) as error:
            self.m.compact_disk(expected, self.copy, replace)
        new, = self.vm.glob('.compactando-*/disk.qcow2')
        self.assertIn(str(new.parent), str(error.exception))
        self.assertEqual(new.read_bytes(), b'foreign')
        self.assertEqual((self.root/'held').read_bytes(), b'compact')
        self.assertEqual(self.m.compact_identity(self.disk), expected)

    def test_compaction_ambiguous_exchange_keeps_original(self):
        original = self.disk.stat().st_ino
        exchange = self.m.compact_exchange
        def interrupted(disk, new):
            exchange(disk, new)
            raise OSError('exchange completed, reply lost')
        with patch.object(self.m, 'compact_exchange', side_effect=interrupted), self.assertRaises(RuntimeError):
            self.perform()
        previous, = self.vm.glob('.compactando-*/disk.qcow2')
        self.assertEqual(previous.stat().st_ino, original)
        self.assertEqual(self.disk.read_bytes(), b'compact')

    def test_compaction_keeps_original_if_backup_changes_after_exchange(self):
        original = self.disk.stat()
        exchange = self.m.compact_exchange
        def changed(active, temporary):
            exchange(active, temporary)
            (self.copy/'wsm-default/disk.qcow2').write_bytes(b'changed')
        with patch.object(self.m, 'compact_exchange', changed), self.assertRaises(RuntimeError) as err:
            self.perform()
        kept, = self.vm.glob('.compactando-*.original')
        self.assertTrue(os.path.samestat(kept.stat(), original))
        self.assertEqual(self.disk.read_bytes(), b'compact')
        self.assertIn(str(self.copy), str(err.exception))
        self.assertIn(str(kept), str(err.exception))
        with self.assertRaises(RuntimeError):
            self.m.check_pending_restore()

    def test_compaction_preserves_original_if_stage_changes_after_exchange(self):
        exchange = self.m.compact_exchange
        original = self.disk.read_bytes()

        def unexpected_entry(active, temporary):
            exchange(active, temporary)
            (temporary.parent/'extra').write_bytes(b'external')

        with patch.object(self.m, 'compact_exchange', side_effect=unexpected_entry):
            with self.assertRaises(RuntimeError):
                self.perform()
        stage, = self.vm.glob('.compactando-*')
        self.assertEqual((stage/'extra').read_bytes(), b'external')
        self.assertEqual((stage/'disk.qcow2').read_bytes(), original)
        self.assertEqual(self.disk.read_bytes(), b'compact')
        with self.assertRaises(RuntimeError):
            self.m.check_pending_restore()

    def test_compaction_keeps_original_if_entry_arrives_after_listing(self):
        original = self.disk.stat()
        data = self.disk.read_bytes()
        iterdir = Path.iterdir
        def late_entry(folder):
            yield from iterdir(folder)
            if folder.name.startswith('.compactando-') and self.disk.read_bytes() == b'compact':
                (folder/'late').write_bytes(b'external')
        with patch.object(Path, 'iterdir', late_entry), self.assertRaises(RuntimeError) as err:
            self.perform()
        late, = self.vm.glob('.compactando-*/late')
        self.assertEqual(late.read_bytes(), b'external')
        self.assertEqual(self.disk.read_bytes(), b'compact')
        kept, = [p for p in self.vm.rglob('*') if p.is_file() and os.path.samestat(p.stat(), original)]
        self.assertEqual(kept.read_bytes(), data)
        self.assertIn(str(kept), str(err.exception))
        with self.assertRaises(RuntimeError):
            self.m.check_pending_restore()

    def test_compaction_never_overwrites_retained_disk_name(self):
        original = self.disk.stat()
        exchange = self.m.compact_exchange
        def collision(active, temporary):
            exchange(active, temporary)
            temporary.parent.with_suffix('.original').write_bytes(b'external')
        with patch.object(self.m, 'compact_exchange', collision), self.assertRaises(RuntimeError):
            self.perform()
        previous, = self.vm.glob('.compactando-*/disk.qcow2')
        self.assertTrue(os.path.samestat(previous.stat(), original))
        self.assertEqual(previous.parent.with_suffix('.original').read_bytes(), b'external')

    def test_compaction_keeps_original_if_cleanup_sync_fails(self):
        original = self.disk.stat()
        sync = os.fsync
        def fail_after_rmdir(fd):
            if (os.path.samestat(os.fstat(fd), self.vm.stat()) and
                    any(self.vm.glob('.compactando-*.original')) and
                    not any(p.is_dir() for p in self.vm.glob('.compactando-*'))):
                raise OSError('cleanup sync failed')
            sync(fd)
        with patch.object(os, 'fsync', fail_after_rmdir), self.assertRaises(RuntimeError) as err:
            self.perform()
        kept, = self.vm.glob('.compactando-*.original')
        self.assertTrue(os.path.samestat(kept.stat(), original))
        self.assertIn(str(kept), str(err.exception))
        with self.assertRaises(RuntimeError):
            self.m.check_launch()

    def test_compaction_checks_office_auxiliaries(self):
        for name in ('OVMF-License.txt', 'OVMF-OvmfPkg-License.txt'):
            (self.vm/name).write_text('fixture')
        self.m.compact_analysis()
        (self.vm/'OVMF-Other-License.txt').touch()
        with self.assertRaises(ValueError):
            self.perform()
        self.assertNotIn('convert', [c[1] for c in self.commands])
        for name in ('OVMF-License.txt', 'OVMF-OvmfPkg-License.txt'):
            self.assertEqual((self.vm/name).read_text(), 'fixture')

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
        self.assertEqual(process_mask(), INITIAL_MASK)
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
                return self.m.run_progress(args,timeout,(0,),kwargs['progress'],pass_fds=kwargs.get('pass_fds', ()))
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
        self.enterContext(patch.object(self.m, 'usb_host_hci', return_value=False))
        self.bt = dict(bus=1, address=4, vendor=0x8087, product=0x33,
                       kind='bluetooth', attached=False, host_hci=False)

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

    def test_legacy_graphics_defaults_and_alias_follow_reims_kernel_gate(self):
        with patch.object(self.m.os,'uname') as uname:
            for cfg in ('', 'graphics="apple-gfx"\n'):
                (self.vm/'vm.toml').write_text(cfg+'memory_mib=5120\n')
                uname.return_value.release = '7.1.9-arch1-1'
                with self.assertRaisesRegex(RuntimeError,'7.2'):
                    self.m.check_startup(memory=False)
                uname.return_value.release = '7.2.0-23-generic'
                self.m.check_startup(memory=False)

    def test_invalid_or_unrelated_pid_does_not_skip_startup(self):
        path = self.vm/'qemu.pid'
        with patch.object(self.m,'check_startup') as startup, patch.object(Path,'samefile',return_value=True):
            for invalid in ('1_23','-1','0','x','9'*120):
                path.write_text(invalid)
                self.m.check_launch()
            path.unlink()
            path.symlink_to(self.vm/'vm.toml')
            self.m.check_launch()
            path.unlink()
            os.mkfifo(path)
            self.m.check_launch()
            self.assertEqual(startup.call_count, 7)
        path.unlink()
        path.write_text('42')
        with patch.object(Path,'samefile',return_value=False), patch.object(self.m,'check_startup') as startup:
            self.m.check_launch()
            startup.assert_called_once_with()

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
        with patch.object(Path, 'samefile', return_value=True), \
                patch.object(self.m,'api',side_effect=[dict(ok=True,devices=[self.bt]),dict(pid=42),dict(ok=True)]) as api:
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

    def test_usb_incomplete_or_ambiguous_records_never_post(self):
        missing_vendor = dict(self.bt)
        del missing_vendor['vendor']
        for devices in ([missing_vendor], [dict(self.bt,auto='false')], [dict(self.bt,problem=0)],
                        [self.bt, dict(self.bt,product=9)]):
            with patch.object(self.m,'api',return_value=dict(ok=True,devices=devices)) as api:
                with self.assertRaises(RuntimeError):
                    self.m.change_usb(self.bt)
                api.assert_called_once_with('usb/devices')

    def test_usb_attach_rejects_reused_pid_and_error_replies(self):
        (self.vm/'qemu.pid').write_text('42')
        for reply, active in (({'pid':42},False), ({'pid':42,'ok':False},True)):
            with patch.object(self.m,'api',side_effect=[dict(ok=True,devices=[self.bt]),reply]) as api, \
                    patch.object(Path,'samefile',return_value=active), self.assertRaises(RuntimeError):
                self.m.change_usb(self.bt)
            self.assertEqual(api.call_count, 2)

    def test_usb_problem_translated_without_host_instructions(self):
        for msg in ('Another program on this PC is using the device. private',
                    "Linux doesn't let WSM open this USB device. private", 'Unrecognized message private'):
            dev = dict(self.bt, problem=msg)
            with patch.object(self.m,'api',return_value=dict(ok=True,devices=[dev])) as api:
                device, = self.m.usb_devices()
                self.assertTrue(device['problem'])
                self.assertNotIn('private', device['problem'])
                with self.assertRaises(RuntimeError):
                    self.m.change_usb(device)
                self.assertTrue(all(c.args==('usb/devices',) for c in api.call_args_list))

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


class RestoreIntegrity(unittest.TestCase):
    """No WSM, network, real installation or production backups."""
    def setUp(self):
        Manager.setUp(self)
        self.vm = self.root/'vms/wsm-default'
        self.back = self.root/'backups'
        self.selected = self.back/'Tahoe-20261229-224758'
        self.source = self.selected/'wsm-default'
        for folder in (self.vm, self.source):
            folder.mkdir(parents=True)
            for name in self.m.files:
                (folder/name).write_bytes(b'current' if folder == self.vm else b'selected')
        self.original = self.vm.stat().st_ino
        self.sums()
        self.enterContext(patch.multiple(self.m, root=self.root, vm=self.vm, back=self.back,
                                        perfil=dict(root=str(self.root), uuid='lab', vm_uuid='lab')))
        self.enterContext(patch.object(equipo, 'device', return_value='lab'))
        # The lab can be on overlayfs. Model a local volume, retaining all
        # real nested mounts and using the actual files and renameat2.
        mounts = equipo.mounts
        self.enterContext(patch.object(equipo, 'mounts', side_effect=lambda: {**mounts(), self.root:'ext4'}))
        self.enterContext(patch.object(self.m, 'check'))
        self.enterContext(patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root/'preferences')))
        # Exercise the actual offline guard, simulating only the API and pgrep.
        self.api = self.enterContext(patch.object(self.m, 'api',
            side_effect=self.m.urllib.error.URLError(ConnectionRefusedError())))
        self.run = self.m.run
        self.enterContext(patch.object(self.m, 'run', side_effect=self.command))
        self.expected = self.m.backup_inventory(self.selected)

    def sums(self):
        (self.selected/'SHA256SUMS').write_text(''.join(
            self.m.sha(self.source/n)+'  '+n+'\n' for n in self.m.files))

    def command(self, *args, **kwargs):
        if args[0] == 'pgrep':
            return ''
        if args[0] == 'cp':
            return self.run(*args, **kwargs)
        if args[1] == 'info':
            return '{"format":"qcow2"}'
        if args[1] == 'check':
            return ''
        raise AssertionError(args)

    def simulated(self):
        # Keep real inventory, hashing, locks, sync, rename and recovery.
        self.enterContext(patch.object(self.m, 'check_unused'))
        self.enterContext(patch.object(equipo, 'mounts', return_value={self.root:'ext4'}))
        def transfer(src, dst, progress):
            for name in self.m.files:
                shutil.copyfile(src/name, dst/name)
        self.enterContext(patch.object(self.m, 'copy', side_effect=transfer))

    def unchanged(self):
        self.assertEqual(self.vm.stat().st_ino, self.original)
        for name in self.m.files:
            self.assertEqual((self.vm/name).read_bytes(), b'current')
        self.assertTrue(self.selected.is_dir())
        self.assertFalse(list(self.back.glob('Anterior-*')))

    def test_import_preserves_process_umask(self):
        code = """
import os, equipo
from pathlib import Path
def mask():
    return Path('/proc/self/status').read_text().split('Umask:')[1].split()[0]
equipo.profile=lambda: dict(root=os.getcwd())
before=mask()
import motor
assert mask()==before
print(mask())
"""
        self.assertEqual(subprocess.check_output([sys.executable,'-B','-c',code],
                         text=True).strip(), INITIAL_MASK)

    def test_real_open_files(self):
        if not shutil.which('fuser'):
            self.skipTest('psmisc unavailable')
        for name in self.m.files:
            with self.subTest(name=name), (self.vm/name).open('rb'):
                with self.assertRaises(RuntimeError):
                    self.m.restore(self.selected)
                with self.assertRaises(RuntimeError):
                    self.m.backup()
                self.unchanged()
        with (self.source/'opencore.qcow2').open('rb'), self.assertRaises(RuntimeError):
            self.m.restore(self.selected)
        self.assertFalse(list(self.back.glob('.*-*')))

    def test_open_after_verification(self):
        if not shutil.which('fuser'):
            self.skipTest('psmisc unavailable')
        def change(message, *args):
            if message == idioma.tr('Intercambiando la máquina activa'):
                self.enterContext((self.vm/'OVMF_VARS.fd').open('rb'))
        with patch.object(self.m.shutil,'disk_usage',return_value=shutil.disk_usage(self.root)._replace(free=10*2**30)):
            with self.assertRaises(RuntimeError):
                self.m.restore(self.selected, change)
        self.unchanged()
        self.assertFalse(list(self.back.glob('.restaurar-*')))

    def test_lock_even_if_probe_reports_free(self):
        self.simulated()
        with (self.vm/'vm.toml').open('rb') as stream:
            self.m.fcntl.flock(stream, self.m.fcntl.LOCK_SH)
            with self.assertRaises(RuntimeError):
                self.m.restore(self.selected)
        self.unchanged()

    def test_ambiguous_probe_and_service(self):
        with patch.object(self.m.shutil, 'which', return_value='/synthetic/fuser'), \
             patch.object(self.m.sp, 'run', return_value=subprocess.CompletedProcess([],1,b'',b'error')):
            with self.assertRaises(RuntimeError):
                self.m.check_unused([self.vm/'disk.qcow2'])
        self.api.side_effect = self.m.urllib.error.URLError(TimeoutError())
        with self.assertRaises(RuntimeError):
            self.m.restore(self.selected)
        self.api.side_effect = None
        self.api.return_value = {}
        with self.assertRaises(RuntimeError):
            self.m.backup()
        self.unchanged()

    def test_confirmed_backup_replaced(self):
        self.simulated()
        self.selected.rename(self.back/'original')
        shutil.copytree(self.back/'original',self.selected)
        with self.assertRaises(RuntimeError):
            self.m.restore(self.selected, expected=self.expected)
        self.unchanged()
        self.assertTrue((self.back/'original').is_dir())

    def test_confirmed_files_changed_in_place(self):
        self.simulated()
        (self.source/'disk.qcow2').write_bytes(b'modified')
        self.sums()  # Even an internally consistent replacement requires confirmation.
        self.assertEqual(self.m.backup_identity(self.selected),self.expected[0])
        for operation in (self.m.verify, self.m.restore):
            with self.assertRaises(RuntimeError):
                operation(self.selected, expected=self.expected)
        with self.assertRaises(RuntimeError):
            self.m.delete_backup(self.selected,self.expected[0],self.expected)
        self.unchanged()

    def test_stage_changed_after_verification(self):
        self.simulated()
        def change(message, *args):
            if message == idioma.tr('Verificación final antes del intercambio') and not args:
                stage, = self.back.glob('.restaurar-*')
                (stage/'wsm-default/vm.toml').write_text('unexpected')
                (stage/'SHA256SUMS').write_bytes((self.selected/'SHA256SUMS').read_bytes())
        with patch.object(self.m,'rename_directory') as rename, self.assertRaises(ValueError):
            self.m.restore(self.selected, change, self.expected)
        rename.assert_not_called()
        self.unchanged()
        self.assertFalse(list(self.back.glob('.restaurar-*')))

    def test_source_changed_during_preparation(self):
        self.simulated()
        def change(message, *args):
            if message == idioma.tr('Intercambiando la máquina activa'):
                (self.source/'disk.qcow2').write_bytes(b'new')
                self.sums()
        with self.assertRaises(RuntimeError):
            self.m.restore(self.selected, change)
        self.unchanged()

    def test_final_guard_rejects_live_change(self):
        self.simulated()
        def change(message, *args):
            if message == idioma.tr('Intercambiando la máquina activa'):
                (self.vm/'vm.toml').write_text('updated')
        with self.assertRaises(RuntimeError):
            self.m.restore(self.selected, change)
        self.assertEqual(self.vm.stat().st_ino, self.original)
        self.assertEqual((self.vm/'vm.toml').read_text(),'updated')
        self.assertFalse(list(self.back.glob('.restaurar-*')))

    def test_volume_mount_and_service_rechecked(self):
        self.simulated()
        for change in ('volume','mount','service'):
            with self.subTest(change=change), patch.object(equipo,'device',return_value='lab') as device, \
                 patch.object(equipo,'mounts',return_value={self.root:'ext4'}) as mounts, \
                 patch.object(self.m,'api',side_effect=self.api.side_effect) as api:
                def interrupt(message,*args):
                    if message == idioma.tr('Intercambiando la máquina activa'):
                        if change == 'volume':
                            device.return_value='other'
                        elif change == 'mount':
                            mounts.return_value={self.root:'ext4',self.vm/'disk.qcow2':'ext4'}
                        else:
                            api.side_effect=None
                            api.return_value={'running':True}
                with self.assertRaises((ValueError,RuntimeError)):
                    self.m.restore(self.selected,interrupt)
                self.unchanged()

    def test_ambiguous_remote_or_split_mount(self):
        self.simulated()
        for table in ({}, {self.root:'nfs'}, {self.root:'ext4', self.vm.parent:'ext4'}):
            with self.subTest(table=table), patch.object(equipo,'mounts',return_value=table):
                for operation in (self.m.backup, lambda:self.m.restore(self.selected)):
                    with self.assertRaises(ValueError):
                        operation()
                    self.unchanged()
                    self.assertEqual(list(self.back.iterdir()), [self.selected])

    def test_reject_unsafe_contents(self):
        self.simulated()
        extra = self.source/'extra'
        for kind in ('file','symlink','fifo','hardlink','pid-link','snapshot'):
            with self.subTest(kind=kind):
                path = extra
                if kind=='symlink':
                    path.symlink_to(self.vm)
                elif kind=='fifo':
                    os.mkfifo(path)
                elif kind=='hardlink':
                    path.hardlink_to(self.vm/'disk.qcow2')
                elif kind=='pid-link':
                    path=self.source/'qemu.pid'
                    path.symlink_to(self.vm/'vm.toml')
                elif kind=='snapshot':
                    path=self.source/'snapshots'
                    path.mkdir()
                    (path/'data').touch()
                else:
                    path.touch()
                with self.assertRaises(ValueError):
                    self.m.restore(self.selected)
                self.unchanged()
                if kind=='snapshot':
                    (path/'data').unlink()
                    path.rmdir()
                else:
                    path.unlink()
        for name in ('disk.qcow2','vm.toml'):
            path=self.source/name
            path.unlink()
            path.hardlink_to(self.vm/name)
            with self.assertRaises(ValueError):
                self.m.restore(self.selected)
            path.unlink()
            path.write_bytes(b'selected')
        with patch.object(equipo,'mounts',return_value={self.root:'ext4',self.source:'ext4'}), self.assertRaises(ValueError):
            self.m.restore(self.selected)

    def test_invalid_manifest_is_never_used(self):
        self.simulated()
        path=self.selected/'SHA256SUMS'
        raw=path.read_bytes()
        for data in (raw+raw, raw.splitlines()[0], b'bad\n'+raw):
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                self.m.restore(self.selected)
        path.unlink()
        os.mkfifo(path)
        with self.assertRaises(ValueError):
            self.m.restore(self.selected)
        self.unchanged()

    def test_legacy_and_pid_not_activated(self):
        self.simulated()
        BackupDeletion.legacy_layout(self,self.selected)
        (self.source/'snapshots').mkdir()
        (self.source/'qemu.pid').write_text('0\n')
        before=self.m.backup_inventory(self.selected)
        self.m.restore(self.selected,expected=before)
        self.assertEqual(self.m.backup_inventory(self.selected),before)
        self.assertEqual(set(p.name for p in self.vm.iterdir()),set(self.m.files))
        self.assertEqual((self.selected/'config/guest/settings').read_text(),'legacy configuration')
        self.m.offline()

    def test_space_preflight(self):
        self.enterContext(patch.object(self.m,'check_unused'))
        with patch.object(shutil,'disk_usage',return_value=shutil.disk_usage(self.root)._replace(free=1)):
            for operation in (lambda:self.m.restore(self.selected),self.m.backup):
                with self.assertRaises(RuntimeError):
                    operation()
                self.unchanged()
                self.assertEqual(list(self.back.iterdir()),[self.selected])

    def test_write_and_sync_failures(self):
        self.simulated()
        for method in ('write','sync','copy'):
            with self.subTest(method=method):
                operation = {'write':(self.m.BackupStage,'write_sums'),
                             'sync':(self.m.os,'fsync'),'copy':(self.m,'copy')}[method]
                with patch.object(*operation,side_effect=[OSError('I/O'), None]):
                    with self.assertRaises(OSError):
                        self.m.restore(self.selected)
                self.unchanged()
                self.assertEqual(list(self.back.iterdir()),[self.selected])

    def test_interrupted_exchange_and_rename(self):
        self.simulated()
        rename = self.m.rename_directory
        def fail(*args):
            if args[-1] == 1:
                raise OSError('rename')
            rename(*args)
        with patch.object(self.m,'rename_directory',side_effect=fail), self.assertRaises(RuntimeError) as err:
            self.m.restore(self.selected)
        self.assert_recoverable(err)

    def assert_recoverable(self,err):
        stage, = self.back.glob('.restaurar-*')
        self.assertIn(str(stage),str(err.exception))
        self.assertEqual((stage/'wsm-default').stat().st_ino,self.original)
        self.m.check_hashes(stage/'wsm-default',self.m.read_sums(stage))
        self.m.check_hashes(self.vm,self.m.read_sums(self.selected))
        self.assertEqual(self.m.backup_inventory(self.selected),self.expected)
        with self.assertRaises(RuntimeError):
            self.m.restore(self.selected)

    def test_exchange_fails_without_swapping(self):
        self.simulated()
        with patch.object(self.m,'rename_directory',side_effect=OSError('exchange')), \
             self.assertRaises(RuntimeError) as err:
            self.m.restore(self.selected)
        self.unchanged()
        stage, = self.back.glob('.restaurar-*')
        self.assertIn(str(stage),str(err.exception))
        self.assertNotEqual((stage/'wsm-default').stat().st_ino,self.original)

    def test_sync_failure_after_exchange(self):
        self.simulated()
        rename = self.m.rename_directory
        def swap(*args):
            rename(*args)
            self.enterContext(patch.object(os,'fsync',side_effect=OSError('sync')))
        with patch.object(self.m,'rename_directory',side_effect=swap), self.assertRaises(RuntimeError) as err:
            self.m.restore(self.selected)
        self.assert_recoverable(err)

    def test_never_delete_replaced_stage(self):
        self.simulated()
        def change(message,*args):
            if message == idioma.tr('Intercambiando la máquina activa'):
                stage, = self.back.glob('.restaurar-*')
                stage.rename(self.back/'.moved')
                stage.mkdir()
                (stage/'preserve').write_text('keep')
        with self.assertRaises(RuntimeError):
            self.m.restore(self.selected,change)
        self.unchanged()
        self.assertEqual(next(self.back.glob('.restaurar-*/preserve')).read_text(),'keep')
        self.assertTrue((self.back/'.moved/wsm-default/disk.qcow2').is_file())

    def test_real_restore_qcow2(self):
        for exe in ('qemu-img','qemu-io','fuser','cp'):
            if not shutil.which(exe):
                self.skipTest(exe+' unavailable')
        if shutil.disk_usage(self.root).free < 5*2**30 + 64*2**20:
            self.skipTest('less than the required 5 GiB of staging headroom')
        def run(*args,**kwargs):
            return '' if args[0]=='pgrep' else self.run(*args,**kwargs)
        self.m.run.side_effect=run
        self.assertEqual(process_mask(),INITIAL_MASK)
        for name in self.m.files[:2]:
            disk=self.vm/name
            disk.unlink()
            self.run('qemu-img','create','-f','qcow2',disk,'4M')
            self.run('qemu-io','-f','qcow2','-c','write -P 0x11 0 64k',disk)
        self.m.backup('Real')
        saved,=self.back.glob('Real-*')
        before=self.m.backup_inventory(saved)
        self.run('qemu-io','-f','qcow2','-c','write -P 0x22 0 64k',self.vm/'disk.qcow2')
        (self.vm/'vm.toml').write_text('changed')
        prior={n:self.m.sha(self.vm/n) for n in self.m.files}
        self.m.restore(saved,expected=before)
        previous,=self.back.glob('Anterior-*')
        self.assertEqual((previous/'wsm-default').stat().st_ino,self.original)
        self.assertEqual(self.m.backup_inventory(saved),before)
        self.assertFalse(list(self.back.glob('.*-*')))
        for folder in (previous,saved):
            self.m.verify(folder)
            self.assertEqual(folder.stat().st_mode & 0o777,0o700)
            self.assertEqual((folder/'SHA256SUMS').stat().st_mode & 0o777,0o600)
        for folder in (saved/'wsm-default',self.vm):
            self.assertEqual(folder.stat().st_mode & 0o777,0o700)
            for name in self.m.files:
                self.assertEqual((folder/name).stat().st_mode & 0o777,0o600)
        for name in self.m.files:
            self.assertEqual(self.m.sha(self.vm/name),self.m.sha(saved/'wsm-default'/name))
            self.assertEqual(self.m.sha(previous/'wsm-default'/name),prior[name])
        for name in self.m.files[:2]:
            self.run('qemu-img','compare','-f','qcow2','-F','qcow2',self.vm/name,saved/'wsm-default'/name)
            self.run('qemu-img','check','-f','qcow2',self.vm/name)
        self.assertEqual(process_mask(),INITIAL_MASK)

    def test_first_backup_excluded_by_launch_without_backups(self):
        self.back.rename(self.root/'legacy')
        space = shutil.disk_usage(self.root)._replace(free=10*2**30)
        busy = idioma.tr('Hay una operación de copias, configuración o arranque en curso.')
        with patch.object(shutil, 'disk_usage', return_value=space):
            with self.m.backup_lock(launch=True):
                self.assertFalse(self.back.exists())
                try:
                    result = self.m.backup('concurrent')
                except RuntimeError as exc:
                    self.assertEqual(str(exc), busy)
                else:
                    self.fail(f'Concurrent backup succeeded: {result}')
                self.assertFalse(self.back.exists())
            self.m.backup('first')
        saved, = self.back.glob('first-*')
        self.m.verify(saved)
        self.assertEqual(self.back.stat().st_mode & 0o777, 0o700)

    def test_creation_permissions_and_retained_legacy_temp(self):
        self.back.rename(self.root/'legacy')
        with patch.object(self.m,'check_unused'), patch.object(shutil,'disk_usage',
                return_value=shutil.disk_usage(self.root)._replace(free=10*2**30)):
            self.m.backup('Private')
        saved,=self.back.iterdir()
        for folder in (self.back,saved,saved/'wsm-default'):
            self.assertEqual(folder.stat().st_mode & 0o777,0o700)
        for path in [saved/'SHA256SUMS',*(saved/'wsm-default'/n for n in self.m.files)]:
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
        # 2.9.6 left the manifest alone after successful restore.
        legacy = self.back/'.restaurar-ab1_cd23'
        legacy.mkdir()
        original = (saved/'SHA256SUMS').read_bytes()
        (legacy/'SHA256SUMS').write_bytes(original)
        self.simulated()
        self.m.restore(saved)
        self.assertEqual((legacy/'SHA256SUMS').read_bytes(),original)
        self.assertEqual(list(self.back.glob('.restaurar-*')),[legacy])

    def test_incomplete_new_stage_is_not_a_legacy_remnant(self):
        self.simulated()
        valid = (self.selected/'SHA256SUMS').read_bytes()
        for suffix, data in ((f'{self.original}-' + 'a'*24, valid),
                             ('unknown', valid), ('ab1_cd23', b'truncated')):
            with self.subTest(suffix=suffix):
                pending = self.back / ('.restaurar-' + suffix)
                pending.mkdir()
                sums = pending/'SHA256SUMS'
                sums.write_bytes(data)
                with self.assertRaises(RuntimeError) as err:
                    self.m.restore(self.selected)
                self.assertIn(str(pending), str(err.exception))
                self.assertEqual(sums.read_bytes(), data)
                self.unchanged()
                pending.rename(self.root/suffix)

    def test_sparse_copy_does_not_follow_replaced_destination(self):
        untouched=self.root/'untouched'
        untouched.write_text('keep')
        def change(message,*args):
            if message.startswith(idioma.tr('Copiando QCOW2 · Espacio asignado en destino: ')):
                stage,=self.back.glob('.restaurar-*')
                target=stage/'wsm-default/vm.toml'
                if not target.is_symlink():
                    target.rename(stage/'original')
                    target.symlink_to(untouched)
        with patch.object(self.m,'check_unused'), patch.object(shutil,'disk_usage',
                return_value=shutil.disk_usage(self.root)._replace(free=10*2**30)):
            with self.assertRaises(RuntimeError):
                self.m.restore(self.selected,change)
        self.unchanged()
        self.assertEqual(untouched.read_text(),'keep')
        stage,=self.back.glob('.restaurar-*')
        self.assertTrue((stage/'wsm-default/vm.toml').is_symlink())
        self.assertEqual((stage/'original').read_bytes(),b'selected')

    def test_no_replace_if_target_appears_during_exchange(self):
        self.simulated()
        rename=self.m.rename_directory
        def conflict(*args):
            if args[-1]==1:
                (self.back/args[3]).mkdir()
            rename(*args)
        with patch.object(self.m,'rename_directory',side_effect=conflict), self.assertRaises(RuntimeError) as err:
            self.m.restore(self.selected)
        self.assert_recoverable(err)
        self.assertFalse(list(next(self.back.glob('Anterior-*')).iterdir()))

    def test_unexpected_post_exchange_result_refuses_publication(self):
        self.simulated()
        rename=self.m.rename_directory
        def change(*args):
            rename(*args)
            if args[-1]==2:
                (self.vm/'vm.toml').write_text('changed')
        with patch.object(self.m,'rename_directory',side_effect=change), self.assertRaises(RuntimeError):
            self.m.restore(self.selected)
        stage,=self.back.glob('.restaurar-*')
        self.assertEqual((stage/'wsm-default').stat().st_ino,self.original)
        self.m.check_hashes(stage/'wsm-default', self.m.read_sums(stage))
        self.assertFalse(list(self.back.glob('Anterior-*')))
        self.assertEqual(self.m.backup_inventory(self.selected),self.expected)

    def test_last_sync_failure_reports_published_previous(self):
        self.simulated()
        rename=self.m.rename_directory
        def fail(*args):
            rename(*args)
            if args[-1]==1:
                self.enterContext(patch.object(os,'fsync',side_effect=OSError('sync')))
        with patch.object(self.m,'rename_directory',side_effect=fail), self.assertRaises(RuntimeError) as err:
            self.m.restore(self.selected)
        old,=self.back.glob('Anterior-*')
        self.assertIn(str(old),str(err.exception))
        self.assertEqual((old/'wsm-default').stat().st_ino,self.original)
        self.m.verify(old)
        self.m.verify(self.selected)
        marker, = self.back.glob('.pendiente-Anterior-*')
        self.assertIn(str(marker), str(err.exception))
        with self.assertRaises(RuntimeError) as blocked:
            self.m.check_launch()
        self.assertIn(str(old), str(blocked.exception))
        with self.assertRaises(RuntimeError), self.m.backup_lock():
            self.fail('maintenance must be blocked')

    def test_marker_cleanup_sync_failure_reinstates_warning(self):
        self.simulated()
        rmdir = os.rmdir
        def finish(name, **kwargs):
            rmdir(name, **kwargs)
            self.enterContext(patch.object(os, 'fsync', side_effect=[OSError('sync'), None]))
        with patch.object(os, 'rmdir', side_effect=finish), self.assertRaises(RuntimeError):
            self.m.restore(self.selected)
        self.assertEqual(len(list(self.back.glob('.pendiente-Anterior-*'))), 1)
        with self.assertRaises(RuntimeError):
            self.m.check_pending_restore()
        previous, = self.back.glob('Anterior-*')
        self.m.verify(previous)
        self.assertEqual(self.m.backup_inventory(self.selected), self.expected)

    def test_final_progress_by_bytes_before_commit_checks(self):
        self.simulated()
        (self.source/'disk.qcow2').write_bytes(b'x'*48)
        self.sums()
        trace = []
        events = []
        def report(message, fraction=None):
            trace.append('progress')
            if message == idioma.tr('Verificación final antes del intercambio'):
                events.append(fraction)
        guard, rename = self.m.storage_guard, self.m.rename_directory
        def guarded(fd):
            trace.append('guard')
            guard(fd)
        def swap(*args):
            trace.append('exchange' if args[-1]==2 else 'publish')
            rename(*args)
        with patch.object(self.m,'storage_guard',side_effect=guarded), \
                patch.object(self.m,'rename_directory',side_effect=swap):
            self.m.restore(self.selected,report)
        self.assertEqual(events,[None, .6, .7, .8, .9, 1.0])
        self.assertEqual(trace[trace.index('exchange')-1:], ['guard','exchange','publish','guard'])
        self.assertFalse(list(self.back.glob('.*-*')))

    def test_final_progress_cannot_change_already_read_bytes(self):
        self.simulated()
        def report(message, fraction=None):
            if message == idioma.tr('Verificación final antes del intercambio') and fraction == 1:
                stage, = self.back.glob('.restaurar-*')
                (stage/'wsm-default/disk.qcow2').write_bytes(b'TAMPERED')
        with patch.object(self.m, 'rename_directory') as rename, self.assertRaises(RuntimeError):
            self.m.restore(self.selected, report)
        rename.assert_not_called()
        self.unchanged()

    def test_renamed_copy_verifies_restores_but_cannot_be_deleted(self):
        self.simulated()
        manual = self.selected.rename(self.back/'Mi copia de casa (área 1)')
        inventory = self.m.backup_inventory(manual)
        self.m.verify(manual, expected=inventory)
        self.m.restore(manual, expected=inventory)
        self.assertEqual(self.m.backup_inventory(manual), inventory)
        with self.assertRaises(ValueError):
            self.m.delete_backup(manual, inventory[0], inventory)
        self.assertTrue(manual.is_dir())

    def test_wsm_generated_files_and_historical_recovery(self):
        self.simulated()
        for folder in (self.source, self.vm):
            (folder/'logs').mkdir()
            for name in ('wsm-profile','wsm-welcome-restart','qemu.pid.stale-4242','qemu.log',
                         'logs/serial.log','logs/qemu.1.log','logs/serial.4.log'):
                (folder/name).write_text('generated')
        old = self.selected.rename(self.back/'Anterior-20250101-010203')
        before = self.m.backup_inventory(old)
        self.m.restore(old,expected=before)
        self.assertEqual(set(p.name for p in self.vm.iterdir()),set(self.m.files))
        self.assertEqual(self.m.backup_inventory(old),before)
        previous, = set(self.back.glob('Anterior-*')) - {old}
        self.m.verify(previous)
        self.assertTrue((previous/'wsm-default/logs/serial.4.log').is_file())

    def test_ovmf_office_layout_and_legacy_restore(self):
        self.simulated()
        licences = ('OVMF-License.txt', 'OVMF-OvmfPkg-License.txt')
        for folder in (self.vm, self.source):
            (folder/'logs').mkdir()
            for name in (*licences, 'wsm-profile', 'qemu.pid.stale-123', 'logs/qemu.4.log', 'logs/serial.log'):
                (folder/name).write_text('auxiliary')
        self.m.backup('Office')
        saved, = self.back.glob('Office-*')
        self.assertEqual(set(p.name for p in (saved/'wsm-default').iterdir()), set(self.m.files))
        self.m.verify(saved)
        self.m.restore(self.selected)
        old, = self.back.glob('Anterior-*')
        self.m.verify(old)
        for name in licences:
            self.assertFalse((self.vm/name).exists())
            for folder in (self.source, old/'wsm-default'):
                self.assertEqual((folder/name).read_text(), 'auxiliary')

    def test_ovmf_invalid_items_before_copy(self):
        self.simulated()
        for name in ('OVMF-License.txt', 'OVMF-OvmfPkg-License.txt'):
            item = self.vm/name
            for create in (lambda: item.symlink_to(self.vm/'vm.toml'), lambda: os.mkfifo(item), item.mkdir):
                create()
                with self.assertRaises(ValueError):
                    self.m.backup()
                item.rmdir() if item.is_dir() else item.unlink()
            target = self.root/'outside'
            target.touch()
            os.link(target, item)
            with self.assertRaises(ValueError):
                self.m.backup()
            item.unlink()
        (self.vm/'OVMF-Other-License.txt').touch()
        with self.assertRaises(ValueError):
            self.m.backup()
        self.assertEqual(list(self.back.iterdir()), [self.selected])

    def test_confirmed_offline_requires_evidence(self):
        self.assertEqual(self.m.probe_resources(), ({},True))
        with patch.object(Path, 'lstat', side_effect=PermissionError()):
            with self.assertRaises(PermissionError):
                self.m.probe_resources()
        (self.vm/'qemu.pid').touch()
        self.assertEqual(self.m.probe_resources(), ({},False))
        self.api.side_effect = TimeoutError()
        with self.assertRaises(RuntimeError):
            self.m.probe_resources()
        self.api.side_effect = None
        self.api.return_value = {'running':False}
        self.assertEqual(self.m.probe_resources(), ({'running':False},False))

    def test_backup_listing_distinguishes_errors(self):
        self.assertEqual(self.m.list_backups(), ([self.selected],False))
        with patch.object(Path, 'iterdir', side_effect=PermissionError()):
            with self.assertRaises(PermissionError):
                self.m.list_backups()
        self.back.rename(self.root/'old')
        self.assertEqual(self.m.list_backups(), ([],False))
        self.assertFalse(self.back.exists())

    def test_incomplete_or_linked_backups_are_not_empty_or_selectable(self):
        extra = self.back/'Partial'
        (extra/'wsm-default').mkdir(parents=True)
        (extra/'wsm-default/disk.qcow2').touch()
        self.assertEqual(self.m.list_backups(), ([self.selected],True))
        issues = []
        self.assertEqual(self.m.list_backups(issues), ([self.selected],True))
        self.assertEqual([name for name, reason in issues], ['Partial'])
        sums = self.selected/'SHA256SUMS'
        original = self.root/'manifest'
        sums.rename(original)
        sums.symlink_to(original)
        self.assertEqual(self.m.list_backups(), ([],True))
        sums.unlink()
        sums.write_text('broken')
        self.assertEqual(self.m.list_backups(), ([],True))
        self.assertTrue(original.is_file())

    def test_unsafe_wsm_auxiliaries_refused(self):
        self.simulated()
        (self.source/'logs').mkdir()
        for name in ('wsm-installing','qemu.pid.stale-x','logs/qemu.5.log','logs/unknown','wsm27-work.qcow2'):
            with self.subTest(name=name):
                path = self.source/name
                path.touch()
                with self.assertRaises(ValueError):
                    self.m.restore(self.selected)
                path.unlink()
        for name in ('logs/qemu.log','wsm-profile','qemu.pid.stale-42'):
            path = self.source/name
            path.symlink_to(self.vm/'vm.toml')
            with self.assertRaises(ValueError):
                self.m.restore(self.selected)
            path.unlink()
        self.unchanged()


class InstallationLock(unittest.TestCase):
    def setUp(self):
        Manager.setUp(self)
        self.enterContext(patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root/'prefs')))
        self.enterContext(patch.object(self.m, 'perfil', {'root':str(self.root)}))

    def test_first_launch_shared_private_and_specific_to_installation(self):
        before = self.root.stat().st_mode
        with self.m.backup_lock(launch=True) as first, self.m.backup_lock(launch=True) as second:
            self.assertNotEqual(first, second)
            for fd in (first, second):
                self.assertTrue(os.path.samestat(self.root.stat(), os.fstat(fd)))
                self.assertFalse(os.get_inheritable(fd))
            self.assertEqual(list(self.root.iterdir()), [])
            with tempfile.TemporaryDirectory() as other, patch.object(self.m,'root',Path(other)), \
                    patch.object(self.m,'back',Path(other)/'backups'):
                with self.m.backup_lock(create=True):
                    self.assertTrue(self.m.back.is_dir())
        self.assertEqual(self.root.stat().st_mode, before)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_exclusive_precedes_first_mkdir(self):
        mkdir = os.mkdir
        def attempt(*args, **kwargs):
            self.assertFalse(self.m.back.exists())
            with self.assertRaises(RuntimeError), self.m.backup_lock(launch=True):
                self.fail('launch during first mkdir')
            return mkdir(*args, **kwargs)
        with patch.object(os, 'mkdir', side_effect=attempt) as create:
            with self.m.backup_lock(create=True) as fd:
                self.assertTrue(os.path.samestat(self.m.back.stat(), os.fstat(fd)))
        create.assert_called_once()

    def test_exception_and_secondary_lock_release(self):
        with self.assertRaisesRegex(ValueError, 'inside'), self.m.backup_lock(create=True):
            raise ValueError('inside')
        # Also coordinate with a process locking only the existing backups folder.
        with self.m.directory_fd(self.m.back) as fd:
            self.m.fcntl.flock(fd, self.m.fcntl.LOCK_EX | self.m.fcntl.LOCK_NB)
            with self.assertRaises(RuntimeError), self.m.backup_lock(launch=True):
                self.fail('secondary lock ignored')
        with self.m.backup_lock():
            self.assertTrue(self.m.back.is_dir())

    def test_lock_or_identity_failure_never_dispatches(self):
        for error in (patch.object(self.m.fcntl, 'flock', side_effect=OSError('unsupported')),
                      patch.object(os.path, 'samestat', return_value=False),
                      patch.object(os, 'open', side_effect=PermissionError('denied'))):
            with error:
                for request in (dict(launch=True), dict(create=True)):
                    with self.assertRaises(RuntimeError), self.m.backup_lock(**request):
                        self.fail('unverified lock accepted')
        self.assertFalse(self.m.back.exists())
        with self.m.backup_lock(create=True):
            self.assertTrue(self.m.back.is_dir())

    def test_replaced_installation_before_dispatch(self):
        installation = self.root/'installation'
        installation.mkdir()
        def replace(fd):
            installation.rename(self.root/'previous')
            installation.mkdir()
        with patch.object(self.m, 'root', installation), patch.object(self.m, 'back', installation/'backups'), \
                patch.object(self.m, 'check_pending_restore', side_effect=replace):
            with self.assertRaises(RuntimeError), self.m.backup_lock(launch=True):
                self.fail('launch after installation replacement')
        self.assertEqual(list(installation.iterdir()), [])
        self.assertEqual(list((self.root/'previous').iterdir()), [])

    def test_independent_processes_and_abrupt_exit(self):
        # A fresh interpreter cannot reuse an inherited open file description.
        code = """
import os, sys
sys.path.insert(0,sys.argv[1])
import equipo
equipo.profile=lambda: dict(root=sys.argv[2])
import motor
launch=sys.argv[3]=='launch'
try:
    with motor.backup_lock(launch=launch,create=not launch):
        os._exit(83)
except RuntimeError as err:
    if str(err)!=motor.tr('Hay una operación de copias, configuración o arranque en curso.'):
        raise
    sys.exit(71)
"""
        def child(action, expected):
            proc = subprocess.run([sys.executable,'-I','-B','-c',code,
                                   str(Path(__file__).resolve().parent),str(self.root),action],
                                  timeout=10, capture_output=True, text=True)
            self.assertEqual(proc.returncode, expected, proc.stderr)
        with self.m.backup_lock(launch=True):
            child('launch',83)
            child('maintenance',71)
            self.assertFalse(self.m.back.exists())
            self.m.back.mkdir(mode=0o700)
            child('maintenance',71)
        child('maintenance',83)
        with self.m.backup_lock():
            child('launch',71)
            child('maintenance',71)
        child('launch',83)
        with self.m.backup_lock():
            self.assertEqual(list(self.m.back.iterdir()), [])


class PendingRestore(unittest.TestCase):
    def setUp(self):
        Manager.setUp(self)
        self.vm = self.root/'wsm-default'
        self.vm.mkdir()
        (self.vm/'vm.toml').write_text('graphics="vmware-svga"\nmemory_mib=1')
        self.enterContext(patch.object(self.m, 'vm', self.vm))
        self.enterContext(patch.object(self.m, 'check'))
        self.enterContext(patch.object(equipo, 'mounts', return_value={}))
        self.enterContext(patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root/'preferences')))
        self.pending = self.m.back/'.restaurar-interrupted'

    def test_interrupted_compaction_blocks_launch_before_first_backup(self):
        stage = self.vm/'.compactando-123'
        stage.mkdir()
        original = stage/'disk.qcow2'
        original.write_bytes(b'original')
        with self.assertRaises(RuntimeError) as err:
            self.m.check_launch()
        self.assertIn(str(stage), str(err.exception))
        with self.assertRaises(RuntimeError), self.m.backup_lock(launch=True):
            self.fail('launch after uncertain compaction')
        self.assertEqual(original.read_bytes(), b'original')
        self.assertFalse(self.m.back.exists())

    def test_library_preflight_only_for_possible_cold_autostart(self):
        flags = self.root/'runtime/config'
        flags.mkdir(parents=True)
        with patch.object(self.m,'check_startup',side_effect=RuntimeError('RAM')) as startup, \
                patch.object(self.m,'running',return_value={}) as status:
            self.m.check_library_launch()
            (flags/'auto-start').touch()
            self.m.check_library_launch()
            status.assert_not_called()
            (flags/'runtime-ready.json').touch()
            with self.assertRaisesRegex(RuntimeError,'RAM'):
                self.m.check_library_launch()
            status.return_value = {'running':False}
            self.m.check_library_launch()
            startup.assert_called_once_with()

    def test_same_block_for_maintenance_launch_and_active_pid(self):
        self.pending.mkdir(parents=True)
        another = self.m.back/'.restaurar-12345678'
        another.mkdir()
        (another/'SHA256SUMS').write_text('incomplete')
        with self.assertRaises(RuntimeError) as maintenance, self.m.backup_lock():
            self.fail('maintenance accepted')
        for lang in ('es', 'en'):
            with patch.object(idioma,'active',lang), self.assertRaises(RuntimeError) as launch:
                self.m.check_launch()
            for path in (self.vm,self.pending,another):
                self.assertIn(str(path),str(launch.exception))
            self.assertIn('Restauración pendiente' if lang=='es' else 'Unresolved restore',str(launch.exception))
            if lang==idioma.active:
                self.assertEqual(str(launch.exception),str(maintenance.exception))
        (self.vm/'qemu.pid').write_text('123')
        with patch.object(Path,'samefile',return_value=True), self.assertRaises(RuntimeError):
            self.m.check_launch()
        self.assertEqual((another/'SHA256SUMS').read_text(),'incomplete')

    def test_legacy_or_no_backup_allows_launch_without_creation(self):
        self.m.check_launch()
        with self.m.backup_lock(launch=True):
            self.assertFalse(self.m.back.exists())
        old = self.m.back/'.restaurar-ab1_cd23'
        old.mkdir(parents=True)
        sums = old/'SHA256SUMS'
        data = ''.join('a'*64+'  '+name+'\n' for name in self.m.files)
        sums.write_text(data)
        with self.m.backup_lock(launch=True):
            self.m.check_launch()
            with self.assertRaises(RuntimeError), self.m.backup_lock():
                self.fail('overlapping maintenance')
        self.assertEqual(sums.read_text(), data)
        (old/'wsm-default').mkdir()
        with self.assertRaises(RuntimeError):
            self.m.check_launch()

    def test_unknown_backup_location_or_link_fails_closed(self):
        with patch.object(self.m, 'back', self.root/'.unavailable-backup-location'), self.assertRaises(RuntimeError):
            self.m.check_launch()
        self.m.back.symlink_to(self.vm, target_is_directory=True)
        with self.assertRaises(RuntimeError), self.m.backup_lock(launch=True):
            self.fail('unsafe location')

    def test_legacy_looking_symlink_or_mount_is_not_exempt(self):
        self.m.back.mkdir()
        folder = self.m.back/'.restaurar-ab1_cd23'
        folder.mkdir()
        original = self.root/'sums'
        original.write_text(''.join('b'*64+'  '+name+'\n' for name in self.m.files))
        sums = folder/'SHA256SUMS'
        sums.symlink_to(original)
        with self.assertRaises(RuntimeError):
            self.m.check_launch()
        self.assertTrue(sums.is_symlink())
        sums.unlink()
        sums.write_bytes(original.read_bytes())
        with patch.object(equipo,'mounts',return_value={sums:'ext4'}), self.assertRaises(RuntimeError):
            self.m.check_launch()
        self.assertEqual(sums.read_bytes(),original.read_bytes())

    def test_finder_and_add_do_not_send_start_requests(self):
        self.pending.mkdir(parents=True)
        app = '/Applications/Example.app'
        with patch.object(self.m,'share_status',return_value=True), \
                patch.object(self.m,'running',return_value={'running':True}), patch.object(self.m,'api') as api:
            with self.assertRaises(RuntimeError):
                self.m.open_finder()
            with self.assertRaises(RuntimeError):
                self.m.add(app, [('example','Example',app)])
            api.assert_not_called()

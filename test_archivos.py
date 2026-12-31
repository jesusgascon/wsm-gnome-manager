"""Offline regression tests for reverse file sharing. No real SSH or FUSE."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from archivos import MacFiles, FOLDERS, config_for, keys_from_guest, mounts_at, migrate_trust, MountBusy

TOKEN = 'wsm-gnome-' + 'a'*24


class ReverseFiles(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        home = Path(self.temp.name)
        self.root = home/'WSM'
        self.root.mkdir()
        self.profile = dict(root=str(self.root), uuid='root-id', vm_uuid='vm-id')
        self.trust = home/'known_hosts'
        self.trust.write_text('[127.0.0.1]:2222 ssh-ed25519 AAAA\n')
        self.trust.chmod(0o600)
        self.m = MacFiles(self.root, self.profile, lambda: None,
                          lambda: {'running':True}, home=home, state=home/'state', trust=self.trust)
        self.mounts = []
        self.m.mount_entries = lambda: self.mounts[:]
        self.commands = []
        self.addCleanup(patch.stopall)
        patch('archivos.shutil.which', side_effect=lambda x: '/usr/bin/'+x).start()

    def mark(self, **kw):
        self.m.write('mount.json', dict(identity=self.profile, token=TOKEN, folders=['Desktop'], **kw))
        self.mounts = [dict(id='42',fs='fuse.rclone',source=TOKEN,readonly=True)]

    def fake_call(self, cmd, timeout=20, ok=True, quiet=False):
        self.commands.append((cmd,quiet))
        if cmd[:2] == ['rclone','mount']:
            self.mounts = [dict(id='42',fs='fuse.rclone',
                                source=cmd[cmd.index('--devname')+1],readonly='--read-only' in cmd)]
        if cmd[0] == 'fusermount3':
            self.mounts = []
        return SimpleNamespace(stdout='',stderr='',returncode=0)

    def simulate(self):
        self.m.endpoint = lambda: (2222, self.root/'private-key')
        self.m.pins = lambda *_: '[127.0.0.1]:2222 ssh-ed25519 AAAA\n'
        self.m.call = self.fake_call
        self.m.launch_mount = self.fake_call

    def test_mountinfo_escaped_exact_mount(self):
        target = '/home/a b/Mac'
        sample = ('42 40 0:80 / /home/a\\040b/Mac ro,nosuid - fuse.rclone '+TOKEN+' rw\n'
                  '43 40 0:80 / /home/a\\040b/Mac2 rw - fuse.rclone other rw\n')
        self.assertEqual(mounts_at(sample,target), [dict(id='42',fs='fuse.rclone',source=TOKEN,readonly=True)])

    def test_default_and_foreign_settings(self):
        self.assertEqual(self.m.preferences(),dict(auto=False,folders=list(FOLDERS)))
        self.m.save_preferences(True,['Music','Desktop'])
        self.assertEqual(self.m.preferences(),dict(auto=True,folders=['Desktop','Music']))
        self.assertFalse(config_for(self.m.read('preferences.json'),{})['auto'])
        with self.assertRaises(ValueError):
            self.m.save_preferences(True,[])
        with self.assertRaises(ValueError):
            self.m.save_preferences(True,['.ssh'])
        self.assertFalse(config_for(dict(identity=self.profile,auto=True,folders=['Linux']),self.profile)['auto'])

    def test_owned_foreign_and_stacked(self):
        self.mark()
        self.assertEqual(self.m.status()['kind'],'owned')
        self.mounts.append(self.mounts[0])
        self.assertEqual(self.m.status()['kind'],'foreign')
        self.mounts.pop()
        self.mounts[0]['source']='OneDrive:'
        self.assertEqual(self.m.status()['kind'],'foreign')
        self.assertIsNone(self.m.status()['readonly'])
        self.mounts=[]
        self.assertEqual(self.m.status()['kind'],'off')

    def test_mount_mode_change_keeps_safe_disconnect(self):
        self.simulate()
        self.m.connect(True,['Music'])
        self.assertFalse(self.m.status().get('mode_mismatch'))
        self.mounts[0]['readonly']=False
        info=self.m.status()
        self.assertTrue(info.get('mode_mismatch'))
        self.assertEqual(info['kind'],'owned')
        self.assertFalse(info['readonly'])
        self.m.disconnect()
        self.assertEqual(self.m.status()['kind'],'off')

    def test_temporary_pin_prepare_failure_cleans_only_own_file(self):
        self.simulate()
        with patch.object(Path,'chmod',side_effect=OSError('permission error')), self.assertRaises(OSError):
            self.m.connect(True,['Music'])
        self.assertFalse(self.commands)
        self.assertFalse(list(self.m.state.glob('*.hosts')))
        existing=self.m.state/(TOKEN+'.hosts')
        existing.write_bytes(b'keep')
        with patch('archivos.secrets.token_hex',return_value='a'*24), self.assertRaises(FileExistsError):
            self.m.connect(True,['Music'])
        self.assertEqual(existing.read_bytes(),b'keep')

    def test_mount_refuses_replaced_empty_target(self):
        self.simulate()
        def swap(cmd,*args,**kw):
            self.m.target.rename(self.root/'original')
            self.m.target.mkdir()
            return self.fake_call(cmd,*args,**kw)
        self.m.call=swap
        with self.assertRaises(RuntimeError):
            self.m.connect(True,['Music'])
        self.assertFalse(self.mounts)
        self.assertFalse((self.m.state/'mount.json').exists())
        self.assertFalse(list(self.m.state.glob('*.hosts')))

    def test_mount_readonly_and_selection(self):
        self.simulate()
        self.m.connect(True,['Desktop','Music'])
        mount = self.commands[-1][0]
        self.assertTrue(self.m.status()['readonly'])
        self.assertIn('--read-only',mount)
        self.assertEqual([mount[i+1] for i,x in enumerate(mount) if x=='--include'],['/Desktop/**','/Music/**'])
        self.assertNotIn('--allow-other',mount)
        self.assertNotIn('none',mount)
        pin=Path(mount[mount.index('--sftp-known-hosts-file')+1])
        self.assertTrue(pin.is_file())
        self.assertEqual(pin.stat().st_mode & 0o777,0o600)
        self.assertTrue(self.commands[0][1])
        self.m.disconnect()
        self.assertEqual(self.commands[-1][0],['fusermount3','-u',str(self.m.target)])
        self.assertFalse(pin.exists())
        self.assertEqual(self.m.status()['kind'],'off')

    def test_write_explicit_no_writeback(self):
        self.simulate()
        self.m.connect(False,['Documents'])
        args=self.commands[-1][0]
        self.assertFalse(self.m.status()['readonly'])
        self.assertNotIn('--read-only',args)
        self.assertEqual(args[args.index('--vfs-cache-mode')+1],'off')

    def test_single_pass_selection_keeps_filters_and_ownership(self):
        self.simulate()
        self.m.save_preferences(False, iter(['Music']))
        self.assertEqual(self.m.preferences()['folders'], ['Music'])
        with self.assertRaises(ValueError):
            self.m.connect(False, iter(()))
        self.assertFalse(self.commands)
        self.m.connect(False, iter(['Music']))
        args = self.commands[-1][0]
        self.assertEqual([args[i+1] for i,x in enumerate(args) if x=='--include'], ['/Music/**'])
        self.assertEqual(self.m.status()['kind'], 'owned')
        self.assertEqual(self.m.status()['folders'], ['Music'])
        self.m.disconnect()

    def test_private_rclone_settings_and_errors(self):
        self.m.state.mkdir(mode=0o700)
        failed = SimpleNamespace(returncode=1, stdout='private-stdout', stderr='private-stderr')
        with patch.dict(os.environ, RCLONE_ALLOW_OTHER='true', RCLONE_INCLUDE='/other/**'), \
                patch('archivos.sp.run',return_value=failed) as run:
            for fn, cmd in ((self.m.call, ['rclone','lsf']), (self.m.launch_mount, ['rclone','mount']),
                            (self.m.call, ['ssh','-n'])):
                with self.subTest(command=cmd), self.assertRaises(RuntimeError) as err:
                    fn(cmd)
                self.assertNotIn('private-', str(err.exception))
                env = run.call_args.kwargs['env']
                if cmd[0] == 'rclone':
                    self.assertNotIn('RCLONE_ALLOW_OTHER', env)
                    self.assertNotIn('RCLONE_INCLUDE', env)
                self.assertEqual(env['LC_ALL'], 'C')
            self.assertEqual(os.environ['RCLONE_ALLOW_OTHER'],'true')

    def test_refuse_foreign_nonempty_symlink(self):
        self.simulate()
        self.mounts=[dict(id='2',fs='fuse.rclone',source='OneDrive:',readonly=False)]
        with self.assertRaises(RuntimeError): self.m.connect()
        with self.assertRaises(RuntimeError): self.m.disconnect()
        self.assertEqual(self.commands,[])
        self.mounts=[]
        self.m.target.mkdir()
        (self.m.target/'keep.txt').write_text('keep')
        with self.assertRaises(RuntimeError): self.m.connect()
        self.assertEqual((self.m.target/'keep.txt').read_text(),'keep')
        (self.m.target/'keep.txt').unlink()
        self.m.target.rmdir()
        self.m.target.symlink_to(self.root)
        with self.assertRaises(RuntimeError): self.m.connect()
        self.assertEqual(self.commands,[])

    def test_busy_unmount_does_not_force(self):
        self.mark()
        pin=self.m.state/(TOKEN+'.hosts')
        pin.touch()
        def fail(cmd,*_,**__):
            self.commands.append(cmd)
            if cmd[0]=='fuser':
                return SimpleNamespace(returncode=0,stderr='private-name-not-in-report',
                                       stdout=f' {os.getpid()} invalid 0 {os.getpid()}')
            return SimpleNamespace(returncode=1,stderr='private-name: Device or resource busy',stdout='')
        self.m.call=fail
        with patch('archivos.time.sleep') as sleep:
            with self.assertRaises(MountBusy) as exc: self.m.disconnect()
        self.assertEqual(self.commands,[['fusermount3','-u',str(self.m.target)]]*3+
                         [['fuser','-m','-M','--',str(self.m.target)]])
        self.assertEqual([x.args for x in sleep.call_args_list],[(0.6,),(1.2,)])
        self.assertEqual([p for p,n in exc.exception.processes],[os.getpid()])
        self.assertNotIn('private-name',str(exc.exception))
        self.assertNotIn('private-name',exc.exception.diagnostic)
        self.assertTrue(pin.is_file())
        self.assertTrue((self.m.state/'mount.json').is_file())
        self.assertEqual(self.m.status()['kind'],'owned')

    def test_disconnect_keeps_external_state_changes(self):
        for changed in ('marker', 'pin', 'new_pin'):
            with self.subTest(changed=changed):
                self.mark()
                path = self.m.state/'mount.json'
                pin = self.m.state/(TOKEN+'.hosts')
                pin.unlink(missing_ok=True)
                if changed != 'new_pin':
                    pin.write_text('old')
                def unmount(*args, **kwargs):
                    self.mounts.clear()
                    if changed == 'marker':
                        # Same contents and token, different inode.
                        self.m.write('mount.json', self.m.read('mount.json'))
                    else:
                        pin.write_text('external')
                    return SimpleNamespace(returncode=0)
                self.m.call = unmount
                with self.assertRaises(RuntimeError):
                    self.m.disconnect()
                self.assertTrue(path.exists())
                self.assertEqual(pin.read_text(), 'old' if changed == 'marker' else 'external')

    def test_busy_retry_stops_when_marker_changes(self):
        self.mark()
        def reply(cmd,*args,**kwargs):
            self.commands.append(cmd)
            return SimpleNamespace(returncode=1,stderr='Device or resource busy')
        self.m.call = reply
        def replace(_):
            self.m.write('mount.json', dict(self.m.read('mount.json'), folders=['Music']))
        with patch('archivos.time.sleep',side_effect=replace), self.assertRaises(RuntimeError):
            self.m.disconnect()
        self.assertEqual(len(self.commands),1)
        self.assertEqual(self.m.read('mount.json')['folders'], ['Music'])

    def test_busy_retry_succeeds(self):
        self.mark()
        pin=self.m.state/(TOKEN+'.hosts')
        pin.touch()
        def reply(cmd,*_,**__):
            self.commands.append(cmd)
            if len(self.commands)==1:
                return SimpleNamespace(returncode=1,stderr='Device or resource busy',stdout='')
            self.mounts=[]
            return SimpleNamespace(returncode=0,stderr='',stdout='')
        self.m.call=reply
        with patch('archivos.time.sleep'): self.m.disconnect()
        self.assertEqual(self.commands,[['fusermount3','-u',str(self.m.target)]]*2)
        self.assertFalse(pin.exists())
        self.assertEqual(self.m.status()['kind'],'off')

    def test_busy_retry_cannot_detach_replacement(self):
        self.mark()
        def reply(cmd,*_,**__):
            self.commands.append(cmd)
            return SimpleNamespace(returncode=1,stderr='Device or resource busy',stdout='')
        self.m.call=reply
        with patch('archivos.time.sleep',side_effect=lambda _:self.mounts.__setitem__(0,dict(id='43',fs='fuse.rclone',source='OneDrive:',readonly=True))):
            with self.assertRaises(RuntimeError): self.m.disconnect()
        self.assertEqual(len(self.commands),1)
        self.assertEqual(self.m.status()['kind'],'foreign')
        self.assertTrue((self.m.state/'mount.json').is_file())

    def test_busy_retry_already_unmounted(self):
        self.mark()
        def reply(cmd,*_,**__):
            self.commands.append(cmd)
            return SimpleNamespace(returncode=1,stderr='Device or resource busy',stdout='')
        self.m.call=reply
        with patch('archivos.time.sleep',side_effect=lambda _:self.mounts.clear()):
            self.m.disconnect()
        self.assertEqual(len(self.commands),1)
        self.assertFalse((self.m.state/'mount.json').is_file())

    def test_manual_retry_rejects_replaced_owned_mount(self):
        self.mark()
        expected=[dict(m) for m in self.mounts]
        self.mounts[0]['id']='different'
        self.m.call=lambda *args,**kw: self.fail('unexpected unmount')
        with self.assertRaises(RuntimeError): self.m.disconnect(expected=expected)
        self.assertEqual(self.m.status()['kind'],'owned')

    def test_non_busy_unmount_fails_without_retry(self):
        self.mark()
        def reply(cmd,*_,**__):
            self.commands.append(cmd)
            return SimpleNamespace(returncode=1,stderr='Permission denied',stdout='')
        self.m.call=reply
        with self.assertRaises(RuntimeError) as err: self.m.disconnect()
        self.assertNotIsInstance(err.exception,MountBusy)
        self.assertEqual(len(self.commands),1)

    def test_busy_lookup_missing_fuser_is_optional(self):
        self.mark()
        def reply(cmd,*_,**__):
            self.commands.append(cmd)
            return SimpleNamespace(returncode=1,stderr='Device or resource busy',stdout='')
        self.m.call=reply
        with patch('archivos.time.sleep'), patch('archivos.shutil.which',side_effect=lambda x:None if x=='fuser' else '/usr/bin/'+x):
            with self.assertRaises(MountBusy) as exc: self.m.disconnect()
        self.assertEqual(exc.exception.processes,())
        self.assertEqual(len(self.commands),3)

    def test_busy_lookup_timeout_is_nonfatal(self):
        self.mark()
        def reply(cmd,*_,**__):
            self.commands.append(cmd)
            if cmd[0]=='fuser':
                raise RuntimeError('timeout')
            return SimpleNamespace(returncode=1,stderr='Device or resource busy',stdout='')
        self.m.call=reply
        with patch('archivos.time.sleep'):
            with self.assertRaises(MountBusy) as exc: self.m.disconnect()
        self.assertEqual(exc.exception.processes,())
        self.assertEqual(len(self.commands),4)

    def test_busy_legacy_mount_uses_only_normal_unmount(self):
        self.mark()
        def reply(cmd,*_,**__):
            self.commands.append(cmd)
            if cmd[0]=='fusermount3':
                return SimpleNamespace(returncode=1,stderr='not found in /etc/mtab',stdout='')
            if cmd[0]=='fusermount' and len(self.commands)==2:
                return SimpleNamespace(returncode=1,stderr='Device or resource busy',stdout='')
            self.mounts=[]
            return SimpleNamespace(returncode=0,stderr='',stdout='')
        self.m.call=reply
        with patch('archivos.time.sleep'): self.m.disconnect()
        self.assertEqual([c[0] for c in self.commands],['fusermount3','fusermount','fusermount'])
        self.assertTrue(all(c[1:]==['-u',str(self.m.target)] for c in self.commands))

    def test_endpoint_loopback_and_trust(self):
        vm=self.root/'runtime/reims-ctl/vms/wsm-default'
        vm.mkdir(parents=True)
        (vm/'vm.toml').write_text('ssh_port=2222\n')
        key=self.root/'runtime/config/guest/id_ed25519'
        key.parent.mkdir(parents=True)
        key.touch()
        self.m.call=lambda *args: SimpleNamespace(stdout='LISTEN 0 128 127.0.0.1:2222 0.0.0.0:*\n')
        self.assertEqual(self.m.endpoint(),(2222,key))
        self.m.call=lambda *args: SimpleNamespace(stdout='LISTEN 0 128 0.0.0.0:2222 0.0.0.0:*\n')
        with self.assertRaises(RuntimeError): self.m.endpoint()
        self.m.call=lambda *args: SimpleNamespace(stdout='LISTEN 0 128 127.0.0.1:2222 0.0.0.0:*\n')
        self.trust.unlink()
        with self.assertRaises(RuntimeError): self.m.endpoint()

    def test_endpoint_rejects_ambiguous_running_state_before_any_probe(self):
        for status in (None, [], {}, {'running':1}, {'running':'false'}, {'running':False}):
            with self.subTest(status=status), patch.object(self.m,'running',return_value=status), \
                    patch.object(self.m,'call') as helper, patch.object(Path,'read_text') as read:
                with self.assertRaises(RuntimeError):
                    self.m.endpoint()
                helper.assert_not_called()
                read.assert_not_called()

    def test_host_path_with_spaces_and_tokens_is_literal(self):
        self.trust=self.trust.with_name('lab  path %h "A"')
        self.m.trust=self.trust
        def response(cmd,*args):
            expected=str(self.trust).replace('"','\\"').replace('%','%%')
            self.assertIn(f'UserKnownHostsFile="{expected}"',cmd)
            return SimpleNamespace(stdout='ssh-ed25519 AAAA')
        self.m.call=response
        self.m.pins(2222,self.root/'key')
        for name in ('${HOME}','bad\nname'):
            self.m.trust=self.trust.with_name(name)
            with self.assertRaises(ValueError):
                self.m.pins(2222,self.root/'key')

    def test_authenticated_host_keys(self):
        def response(cmd,*args):
            self.assertIn('StrictHostKeyChecking=yes',cmd)
            self.assertIn('UpdateHostKeys=no',cmd)
            self.assertIn(f'UserKnownHostsFile="{self.trust}"',cmd)
            self.assertIn('-n',cmd)
            return SimpleNamespace(stdout='ssh-ed25519 AAAA comment\necdsa-sha2-nistp256 BBBB comment\n')
        self.m.call=response
        data=self.m.pins(2222,self.root/'key')
        self.assertIn('[127.0.0.1]:2222 ssh-ed25519 AAAA',data)
        self.assertIn('[127.0.0.1]:2222 ecdsa-sha2-nistp256 BBBB',data)
        with self.assertRaises(RuntimeError): keys_from_guest('not a key',2222)

    def test_diagnostics_no_filenames(self):
        self.simulate()
        self.m.connect(True,['Desktop','Music','Pictures'])
        def response(cmd,*args,**kw):
            self.assertTrue(kw['quiet'])
            if cmd[2].endswith('/Desktop'):
                return SimpleNamespace(returncode=1,stderr='Operation not permitted')
            if cmd[2].endswith('/Music'):
                return SimpleNamespace(returncode=0,stderr='')
            return SimpleNamespace(returncode=1,stderr='network error')
        self.m.call=response
        self.assertEqual(self.m.diagnose(),dict(Desktop='protected',Documents='excluded',
            Downloads='excluded',Movies='excluded',Music='ok',Pictures='error'))

    def test_timeout_is_not_a_mac_permission_error(self):
        self.simulate()
        self.m.connect(True, ['Music'])
        for number, expected in ((1,'protected'), (13,'protected'), (11,'error'), (110,'error')):
            result = SimpleNamespace(returncode=1, stderr=f'private-name (os error {number})')
            with self.subTest(number=number), patch.object(self.m,'call',return_value=result):
                self.assertEqual(self.m.diagnose()['Music'], expected)

    def test_migrate_sync_failure_leaves_no_partial_pin(self):
        old=self.root/'old'
        new=self.root/'new'
        for folder in (old,new):
            folder.mkdir(mode=0o700)
            (folder/'equipo.json').write_text(json.dumps(self.profile))
        pin=old/'known_hosts'
        pin.write_bytes(b'synthetic')
        pin.chmod(0o600)
        with patch('archivos.os.fsync',side_effect=OSError('sync failed')), self.assertRaises(RuntimeError):
            migrate_trust(old,new)
        self.assertEqual(list(new.iterdir()),[new/'equipo.json'])
        self.assertEqual(pin.read_bytes(),b'synthetic')
        self.assertTrue(migrate_trust(old,new))

    def test_migrate_does_not_replace_newer_pin(self):
        old=self.root/'old'
        new=self.root/'new'
        for folder in (old,new):
            folder.mkdir(mode=0o700)
            (folder/'equipo.json').write_text(json.dumps(self.profile))
        pin=old/'known_hosts'
        pin.write_bytes(b'synthetic')
        pin.chmod(0o600)
        target=new/'known_hosts'
        read=Path.read_bytes
        def new_pin(path):
            if path==pin:
                target.write_bytes(b'newer')
            return read(path)
        with patch.object(Path,'read_bytes',new_pin), self.assertRaises(RuntimeError):
            migrate_trust(old,new)
        self.assertEqual(target.read_bytes(),b'newer')
        self.assertEqual(set(new.iterdir()),{new/'equipo.json',target})

    def test_migrate_only_same_profile(self):
        old=self.root/'old'
        new=self.root/'new'
        old.mkdir(); new.mkdir()
        (old/'equipo.json').write_text(json.dumps(self.profile))
        (new/'equipo.json').write_text(json.dumps(self.profile))
        (old/'known_hosts').write_text(self.trust.read_text())
        (old/'known_hosts').chmod(0o600)
        self.assertTrue(migrate_trust(old,new))
        self.assertEqual((new/'known_hosts').read_text(),self.trust.read_text())
        self.assertEqual((new/'known_hosts').stat().st_mode & 0o777,0o600)
        (new/'known_hosts').unlink()
        (new/'equipo.json').write_text(json.dumps(dict(self.profile,vm_uuid='other')))
        self.assertFalse(migrate_trust(old,new))
        self.assertFalse((new/'known_hosts').exists())

    def test_host_identity_rejects_hard_links(self):
        link=self.root/'other'
        link.hardlink_to(self.trust)
        self.assertFalse(self.m.trusted())
        link.unlink()
        self.assertTrue(self.m.trusted())

    def test_insecure_host_pins_are_rejected(self):
        for mode in (0o600, 0o644, 0o664, 0o666):
            with self.subTest(mode=oct(mode)):
                self.trust.chmod(mode)
                self.assertEqual(self.m.trusted(), mode in (0o600, 0o644))
        old=self.root/'old'
        new=self.root/'new'
        old.mkdir(); new.mkdir()
        (old/'equipo.json').write_text(json.dumps(self.profile))
        (new/'equipo.json').write_text(json.dumps(self.profile))
        (old/'known_hosts').write_text(self.trust.read_text())
        (old/'known_hosts').chmod(0o664)
        self.assertFalse(migrate_trust(old,new))
        self.assertFalse((new/'known_hosts').exists())

    def test_mtab_missing_legacy_fusermount(self):
        self.mark()
        def response(cmd,*args,**kw):
            self.commands.append(cmd)
            if cmd[0]=='fusermount3':
                return SimpleNamespace(returncode=1,stderr='entry for /home/a/Mac not found in /etc/mtab',stdout='')
            self.mounts=[]
            return SimpleNamespace(returncode=0,stderr='',stdout='')
        self.m.call=response
        self.m.disconnect()
        self.assertEqual(self.commands,[['fusermount3','-u',str(self.m.target)],['fusermount','-u',str(self.m.target)]])
        self.assertEqual(self.m.status()['kind'],'off')

    def test_mtab_missing_never_detach_changed_mount(self):
        self.mark()
        def response(cmd,*args,**kw):
            self.commands.append(cmd)
            self.mounts=[dict(id='43',fs='fuse.rclone',source='OneDrive:',readonly=False)]
            return SimpleNamespace(returncode=1,stderr='entry for /home/a/Mac not found in /etc/mtab',stdout='')
        self.m.call=response
        with self.assertRaises(RuntimeError): self.m.disconnect()
        self.assertEqual(len(self.commands),1)
        self.assertEqual(self.m.status()['kind'],'foreign')

    def test_mtab_missing_already_unmounted(self):
        self.mark()
        def response(cmd,*args,**kw):
            self.commands.append(cmd)
            self.mounts=[]
            return SimpleNamespace(returncode=1,stderr='entry for /home/a/Mac not found in /etc/mtab',stdout='')
        self.m.call=response
        self.m.disconnect()
        self.assertEqual(len(self.commands),1)
        self.assertEqual(self.m.status()['kind'],'off')

    def test_mount_timeout_but_verified_mount_is_success(self):
        self.simulate()
        def launch(args):
            self.fake_call(args)
            raise RuntimeError('launcher timed out')
        self.m.launch_mount=launch
        self.assertIn('~/Mac',self.m.connect(True,['Desktop']))
        self.assertEqual(self.m.status()['kind'],'owned')
        self.assertTrue(self.m.status()['readonly'])
        self.m.disconnect()

    def test_mount_launcher_error_but_wrong_mount_mode_is_failure(self):
        self.simulate()
        def launch(args):
            self.fake_call(args)
            self.mounts[0]['readonly']=False
            raise RuntimeError('launcher error')
        self.m.launch_mount=launch
        with self.assertRaises(RuntimeError): self.m.connect(True,['Desktop'])
        self.assertFalse(self.m.status()['readonly'])

    def test_mount_launcher_timeout_but_foreign_mount_is_failure(self):
        self.simulate()
        def launch(args):
            self.fake_call(args)
            self.mounts[0]['source']='OneDrive:'
            raise RuntimeError('launcher timeout')
        self.m.launch_mount=launch
        with self.assertRaises(RuntimeError): self.m.connect(True,['Desktop'])
        self.assertEqual(self.m.status()['kind'],'foreign')

    def test_mount_timeout_without_matching_mount_is_failure(self):
        self.simulate()
        self.m.launch_mount=lambda args: (_ for _ in ()).throw(RuntimeError('launcher timeout'))
        verify=self.m.confirm_mount
        self.m.confirm_mount=lambda token,ro,failure: verify(token,ro,failure,grace=0)
        with self.assertRaisesRegex(RuntimeError,'launcher timeout'):
            self.m.connect()
        self.assertEqual(self.m.status()['kind'],'off')
        self.assertTrue((self.m.state/'mount.json').is_file())

    def test_mount_waits_for_late_entry(self):
        self.simulate()
        # The launcher has returned but the kernel entry appears on the next poll.
        def launch(args):
            self.fake_call(args)
            entries=self.mounts[:]
            self.mounts=[]
            original=self.m.mount_entries
            def next_entries():
                self.mounts=entries
                self.m.mount_entries=original
                return []
            self.m.mount_entries=next_entries
        self.m.launch_mount=launch
        self.assertIn('~/Mac',self.m.connect())
        self.assertEqual(self.m.status()['kind'],'owned')

    def test_mount_launcher_does_not_wait_for_inherited_output(self):
        # A real child process leaves its stdout/stderr open in a descendant.
        # No FUSE, network or privileges: the marker file proves the descendant
        # is still alive after the launcher returns.
        self.m.state.mkdir(mode=0o700)
        started=self.root/'started'
        released=self.root/'released'
        finished=self.root/'finished'
        child=(
            "from pathlib import Path; import sys,time\n"
            "Path(sys.argv[1]).touch()\n"
            "end=time.monotonic()+8\n"
            "while not Path(sys.argv[2]).exists() and time.monotonic()<end:\n"
            "    time.sleep(0.05)\n"
            "Path(sys.argv[3]).touch()\n")
        launcher=("import subprocess,sys;"
                  "subprocess.Popen([sys.executable,'-c',sys.argv[1],*sys.argv[2:]])")
        try:
            self.m.launch_mount([sys.executable,'-c',launcher,child,str(started),str(released),str(finished)])
            self.assertFalse(finished.exists(),'launcher waited for descendant output')
        finally:
            released.touch()
            deadline=time.monotonic()+5
            while not finished.exists() and time.monotonic()<deadline:
                time.sleep(0.05)
        self.assertTrue(started.exists())
        self.assertTrue(finished.exists())

    def test_mount_launcher_timeout_is_reported(self):
        self.m.state.mkdir(mode=0o700)
        with patch('archivos.sp.run',side_effect=subprocess.TimeoutExpired(['rclone'],35)):
            with self.assertRaises(RuntimeError):
                self.m.launch_mount(['rclone','mount'])

    def test_failed_sftp_does_not_mount(self):
        self.simulate()
        def fail(cmd,*_,**__):
            self.commands.append(cmd)
            raise RuntimeError('key mismatch')
        self.m.call=fail
        with self.assertRaises(RuntimeError): self.m.connect()
        self.assertEqual(len(self.commands),1)
        self.assertEqual(self.commands[0][:2],['rclone','lsf'])
        self.assertEqual(list(self.m.state.glob('*.hosts')),[])
        self.assertEqual(self.m.status()['kind'],'off')


if __name__ == '__main__':
    unittest.main()

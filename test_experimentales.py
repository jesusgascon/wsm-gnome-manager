"""Fake WSM, ephemeral loopback port, disposable process and filesystem."""
import contextlib, os, socket, subprocess, tempfile, unittest
from unittest.mock import patch, Mock
from pathlib import Path
import experimentales as lab
C=r'''
#include <unistd.h>
#include <arpa/inet.h>
#include <stdlib.h>
int main(void){
 int s=socket(AF_INET,SOCK_STREAM,0);
 struct sockaddr_in a={.sin_family=AF_INET,.sin_port=htons(atoi(getenv("WSM_PORT"))),.sin_addr.s_addr=htonl(INADDR_LOOPBACK)};
 if(bind(s,(void*)&a,sizeof a)||listen(s,2))return 1;
 pause();
}
'''
@unittest.skipUnless(os.getenv('GITHUB_ACTIONS')=='true' or os.getenv('WSM_LAB_TESTS')=='1','Opt-in local process tests')
@unittest.skipUnless(__import__("shutil").which("cc"),"cc")
class Test(unittest.TestCase):
    def setUp(self):
        stack=contextlib.ExitStack()
        self.addCleanup(stack.close)
        d=Path(stack.enter_context(tempfile.TemporaryDirectory()))
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            stack.enter_context(patch.object(lab,'PORT',sock.getsockname()[1]))
        exe=d/'wsmd'
        labtest_umask=os.umask(0o077)
        stack.callback(os.umask,labtest_umask)
        stack.enter_context(patch.object(lab,'BIN',exe))
        stack.enter_context(patch.object(lab,'unmounted'))
        subprocess.run(['cc','-x','c','-','-o',exe],input=C,text=True,check=True)
        (d/'SHA256SUMS').write_text(lab.sha(exe)+'  wsmd\n')
        m=self.m=Mock(root=d,vm=d)
        m.boot_lock.side_effect=contextlib.nullcontext
        m.list_backups.return_value=([d],False)
        m.sha.return_value='20019ceb90be328278ec3f15592bc538780d9abc432eaa5be8652c86148729a2'
        m.running.return_value=dict(running=False)
        m.api.return_value=dict(state='stopped',pid=0)
        self.child=None
        def run(cmd,*a,**kw):
            if cmd=='git':return lab.REV
            return str(self.child.pid) if self.child and self.child.poll() is None else ''
        m.run.side_effect=run
        real=subprocess.Popen
        def spawn(*a,**kw):
            self.child=real(*a,**kw)
            stack.callback(self.child.wait,3)
            stack.callback(self.child.terminate)
            return self.child
        stack.enter_context(patch.object(lab.subprocess,'Popen',spawn))
    def test_modes(self):
        for bits in lab.MODES:
            result=lab.start(self.m,bits)
            hint=lab.tr('En Resumen pulsa En ventana o Pantalla completa.') if bits[3]=='1' else lab.tr('En Resumen pulsa Modo apps.')
            self.assertIn(hint,result)
            self.assertEqual(lab.identify(self.m,self.child.pid),bits)
            with patch.object(self.m,'api',return_value=dict(status='ok',service='wsmd')):
                lab.boot_guard(self.m,bits)()
            lab.stop(self.m)
            self.assertIsNone(lab.find(self.m))
    def test_legacy_recovery(self):
        old=lab.BIN.with_name('previous')
        lab.BIN.rename(old)
        env=dict(os.environ,WSM_ROOT=str(self.m.root),WSM_PORT=str(lab.PORT),
                 WSM_LAB_GEOMETRY='1',WSM_LAB_RFB='0')
        with patch.object(lab,'PREVIOUS',old):
            p=subprocess.Popen([old],env=env)
            import time
            for _ in range(50):
                if lab.owner(p.pid):
                    break
                time.sleep(.02)
            self.assertEqual(lab.active_engine(self.m),'10')
            self.assertEqual(lab.next_action(dict(engine='10',guest='off'),'0010'),'legacy')
            self.assertEqual(lab.next_action(dict(engine='10',guest='ready'),'0010'),'overview')
            lab.stop(self.m)
            self.assertIsNone(lab.find(self.m))

    def test_lab03_service_does_not_count_as_lab06(self):
        self.check_previous('Lab03')

    def test_lab04_service_does_not_count_as_lab06(self):
        self.check_previous('Lab04')

    def test_lab05_service_does_not_count_as_lab06(self):
        self.check_previous('Lab05')

    def check_previous(self,build):
        # A previous build can still be active when the manager is upgraded.
        old=lab.BIN.with_name(build.lower())
        os.link(lab.BIN,old)
        env=dict(os.environ,WSM_ROOT=str(self.m.root),WSM_PORT=str(lab.PORT),
                 WSM_LAB_GEOMETRY='1',WSM_LAB_RFB='0',WSM_LAB_OVERLAP='1',WSM_LAB_WALLPAPER='1')
        with patch.object(lab,build.upper(),old),patch.object(lab,'HERE',self.m.root):
            p=subprocess.Popen([old],env=env)
            for _ in range(50):
                if lab.owner(p.pid):
                    break
                lab.time.sleep(.02)
            self.assertEqual(lab.active_engine(self.m),build+':101')
            self.assertIn(build,lab.status(self.m))
            self.assertEqual(lab.flags(build+':101'),'101')
            info=lab.inspect_session(self.m)
            self.assertIsNone(info['built'])
            self.assertEqual(lab.next_action(info,'1011'),'legacy')
            with self.assertRaises(RuntimeError):lab.start(self.m,'1011')
            with self.assertRaises(RuntimeError):lab.prepare(self.m)
            with self.assertRaises(RuntimeError):lab.record(self.m,'1011',True)
            self.assertFalse((self.m.root/'result-1011').exists())
            self.m.api.return_value=dict(state='ready',pid=7)
            with self.assertRaises(RuntimeError):lab.stop(self.m)
            self.assertIsNone(self.child.poll())
            self.m.api.return_value=dict(state='stopped',pid=0)
            lab.stop(self.m)
            self.assertIsNone(lab.find(self.m))

    def test_ambiguous_profile_cannot_stop_service(self):
        lab.start(self.m,'1010')
        env=(Path(f'/proc/{self.child.pid}')/'environ').read_bytes()
        with patch.object(lab.P,'read_bytes',return_value=env+b'WSM_ROOT=/different\0'):
            with self.assertRaises(RuntimeError):lab.stop(self.m)
        self.assertIsNone(self.child.poll())

    def test_incomplete_flags(self):
        lab.start(self.m,'0010')
        with patch.object(lab.P,'read_bytes',return_value=b'WSM_ROOT='+os.fsencode(self.m.root)+b'\0WSM_LAB_OVERLAP=1\0'):
            with self.assertRaises(RuntimeError):
                lab.identify(self.m,self.child.pid)

    def test_lab06_requires_one_confirmed_wallpaper_flag(self):
        lab.start(self.m,'1011')
        env=(Path(f'/proc/{self.child.pid}')/'environ').read_bytes()
        flag=b'WSM_LAB_WALLPAPER=1\0'
        self.assertIn(flag,env)
        for invalid in (b'',flag+flag,b'WSM_LAB_WALLPAPER=yes\0'):
            with patch.object(lab.P,'read_bytes',return_value=env.replace(flag,invalid)):
                with self.assertRaises(RuntimeError):lab.stop(self.m)
            self.assertIsNone(self.child.poll())

    def test_running(self):
        lab.start(self.m,'1000')
        self.m.api.return_value=dict(state='ready',pid=7)
        with self.assertRaises(RuntimeError): lab.stop(self.m)
        self.assertIsNone(self.child.poll())
    def test_disabled(self):
        for bits in ('0000','00','01','10','11','101','111','002','1002','11111',None):
            with self.assertRaises(RuntimeError):lab.start(self.m,bits)
        self.assertIsNone(self.child)
    def test_port(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',lab.PORT))
            sock.listen()
            with self.assertRaises(RuntimeError):lab.start(self.m,'1100')
            with self.assertRaises(RuntimeError):lab.stop(self.m)
    def test_backup(self):
        self.m.list_backups.return_value=([],False)
        with self.assertRaises(RuntimeError):lab.start(self.m,'0100')
        self.assertIsNone(self.child)
    def test_changed(self):
        self.m.verify.side_effect=lambda *_:lab.BIN.write_bytes(b'changed')
        with self.assertRaises(RuntimeError):lab.start(self.m,'1000')
        self.assertIsNone(self.child)
    def test_failure(self):
        lab.BIN.write_text('#!/bin/sh\nexit 1\n')
        (self.m.root/'SHA256SUMS').write_text(lab.sha(lab.BIN)+'  wsmd\n')
        with self.assertRaises(RuntimeError):lab.start(self.m,'1000')
        self.assertIsNone(lab.find(self.m))
    def test_auto(self):
        p=self.m.root/'runtime/config/auto-start'
        p.parent.mkdir(parents=True)
        p.touch()
        with self.assertRaises(RuntimeError):lab.start(self.m,'0100')
    def test_foreign(self):
        self.m.run.side_effect=None
        self.m.run.return_value=str(os.getpid())
        with self.assertRaises(RuntimeError):lab.stop(self.m)
        self.m.api.assert_not_called()
    def test_incomplete(self):
        lab.start(self.m,'0100')
        self.m.api.return_value=dict(pid=False,state='stopped')
        with self.assertRaises(RuntimeError):lab.stop(self.m)
        self.assertIsNone(self.child.poll())
    def test_revision(self):
        self.m.run.side_effect=None
        self.m.run.return_value='other'
        with self.assertRaises(RuntimeError):lab.start(self.m,'1100')
        self.assertIsNone(self.child)

class GuidedSteps(unittest.TestCase):
    def test_guard_pins_verified_lab_and_rechecks_after_health(self):
        m=Mock()
        m.api.return_value=dict(status='ok',service='wsmd')
        verify=lab.boot_guard(m,'unknown')
        with patch.object(lab,'active_engine',side_effect=['1111','1111','off']):
            verify()
            with self.assertRaises(RuntimeError):verify()
        m.api.assert_called_once_with('health')
        with patch.object(lab,'active_engine',side_effect=['1111','original']):
            with self.assertRaises(RuntimeError):lab.boot_guard(m,'1111')()

    def test_guard_requires_healthy_lab(self):
        m=Mock()
        with patch.object(lab,'active_engine',return_value='1111'):
            for reply in ({},dict(status='ok',service='other'),dict(status='busy',service='wsmd')):
                m.api.return_value=reply
                with self.assertRaises(RuntimeError):lab.boot_guard(m,'1111')()
            m.api.side_effect=TimeoutError()
            with self.assertRaises(RuntimeError):lab.boot_guard(m,'1111')()

    def test_guard_allows_normal_boot_only_without_switching_to_lab(self):
        m=Mock()
        verify=lab.boot_guard(m,'off')
        with patch.object(lab,'active_engine',side_effect=['off','original','1111','unknown']):
            verify()
            verify()
            with self.assertRaises(RuntimeError):verify()
            with self.assertRaises(RuntimeError):verify()
        m.api.assert_not_called()

    def setUp(self):
        self.info=dict(engine='off',guest='off',compatible=True,built=True,problem='',backup=True)

    def test_prepare_once(self):
        self.info['built']=False
        self.assertEqual(lab.next_action(self.info,'1000'),'prepare')
        self.info['built']=True
        self.assertEqual(lab.next_action(self.info,'0000'),'choose')
        for bits in lab.MODES:
            self.assertEqual(lab.next_action(self.info,bits),'start')

    def test_missing_backup(self):
        self.info['backup']=False
        self.assertEqual(lab.next_action(self.info,'1000'),'copies')

    def test_blockers(self):
        for change in (dict(engine='unknown'),dict(guest='unknown'),dict(compatible=False),dict(problem='busy')):
            self.assertEqual(lab.next_action({**self.info,**change},'1100'),'refresh')

    def test_live_session(self):
        for mode in lab.MODES:
            self.info.update(engine=mode,guest='off')
            self.assertEqual(lab.next_action(self.info,'0000'),'apps')
            self.info.update(guest='ready')
            self.assertEqual(lab.next_action(self.info,'0000'),'test')
        self.info['engine']='original'
        self.assertEqual(lab.next_action(self.info,'1000'),'overview')

    def test_legacy_modes_are_read_only(self):
        self.assertEqual(len(lab.LEGACY),24)
        self.assertTrue(set(lab.MODES).isdisjoint(lab.LEGACY))
        for mode,build in lab.LEGACY.items():
            self.assertIn(build,lab.describe(mode))
            self.info.update(engine=mode,guest='ready')
            self.assertEqual(lab.next_action(self.info,'1010'),'overview')
            self.info.update(guest='off')
            self.assertEqual(lab.next_action(self.info,'1010'),'legacy')
            with self.assertRaises(RuntimeError):lab.start(None,mode)
            with self.assertRaises(RuntimeError):lab.record(None,mode,True)

    def test_unknown_service_no_requests(self):
        m=Mock()
        with patch.object(lab,'active_engine',return_value='unknown'),patch.object(lab,'history',return_value=''):
            self.assertEqual(lab.inspect_session(m)['engine'],'unknown')
        self.assertFalse(m.mock_calls)

    def test_fifteen_private_results(self):
        self.assertEqual(set(lab.MODES),{format(i,'04b') for i in range(1,16)})
        with tempfile.TemporaryDirectory() as d,patch.object(lab,'HERE',Path(d)):
            for mode in lab.MODES:
                with patch.object(lab,'active_engine',return_value=mode):
                    lab.record(None,mode,True)
            self.assertEqual(len(set(lab.history().splitlines())),15)
            self.assertIn('Finder',lab.describe('0010'))
            self.assertNotIn('RFB',lab.describe('0010'))

    def test_lab06_independent_wallpaper_option(self):
        self.assertEqual(lab.KEYS,('WSM_LAB_GEOMETRY','WSM_LAB_RFB','WSM_LAB_OVERLAP','WSM_LAB_WALLPAPER'))
        self.assertEqual(lab.describe('0001'),'Lab06 · '+lab.tr('Fondo'))
        self.assertEqual(lab.describe('1011'),lab.describe('1010')+' + '+lab.tr('Fondo'))
        self.assertNotIn(lab.tr('Fondo'),lab.describe('Lab05:101'))
        self.assertEqual(lab.next_action(self.info,'101'),'choose')

    def test_lab06_history_and_removal_are_isolated(self):
        import sys
        self.assertEqual(lab.HERE.name,'f809034-lab06')
        self.assertEqual(lab.LAB05,lab.HERE.with_name('f809034-lab05')/'motor/wsmd')
        with tempfile.TemporaryDirectory() as d:
            old=Path(d)/'f809034-lab05'
            new=Path(d)/lab.HERE.name
            for engine in (old,new):
                build=engine/'motor'
                build.mkdir(mode=0o700,parents=True)
                exe=build/'wsmd'
                exe.write_bytes(b'fake')
                exe.chmod(0o700)
                sums=build/'SHA256SUMS'
                sums.write_text(lab.sha(exe)+'  wsmd\n')
                sums.chmod(0o600)
            new.chmod(0o700)
            (old/'result-100').write_bytes(b'100-')
            gio=Mock()
            m=Mock()
            m.boot_lock.side_effect=contextlib.nullcontext
            with (patch.object(lab,'HERE',new),patch.object(lab,'BIN',new/'motor/wsmd'),
                  patch.object(lab,'LAB05',old/'motor/wsmd'),
                  patch.object(lab,'active_engine',return_value='1000') as active,
                  patch.dict(sys.modules,{'gi.repository':Mock(Gio=gio)})):
                self.assertEqual(lab.history(),lab.tr('Sin pruebas registradas'))
                lab.record(m,'1000',True)
                self.assertIn(lab.tr('Funciona'),lab.history())
                for active.return_value in ('Lab05:100','1000','unknown','original'):
                    with self.assertRaises(RuntimeError):lab.trash_engine(m)
                gio.File.new_for_path.assert_not_called()
                active.return_value='off'
                lab.trash_engine(m)
                gio.File.new_for_path.assert_called_once_with(str(new/'motor'))
                gio.File.new_for_path.return_value.trash.assert_called_once_with(None)
                self.assertEqual((new/'result-1000').read_bytes(),b'1000+')
                self.assertEqual((old/'result-100').read_bytes(),b'100-')

    def test_results_local_only(self):
        with tempfile.TemporaryDirectory() as d,patch.object(lab,'HERE',Path(d)),patch.object(lab,'active_engine',return_value='0100'):
            with self.assertRaises(RuntimeError):lab.record(None,'1100',True)
            lab.record(None,'0100',False)
            lab.record(None,'0100',True)
            self.assertEqual([p.read_bytes() for p in Path(d).iterdir()],[b'0100+'])
            self.assertIn('RFB',lab.history())

    def test_incomplete_preflight(self):
        with patch.object(lab,'active_engine',return_value='off'),patch.object(lab,'history',return_value=''),patch.object(lab,'compatible',side_effect=RuntimeError('blocked')),patch.object(lab.os.path,'lexists',return_value=False):
            info=lab.inspect_session(Mock())
            self.assertEqual(lab.next_action(info,'1000'),'refresh')

    def test_listener_confirmation(self):
        with patch.object(lab,'owns_listener',side_effect=[False,True]):
            self.assertTrue(lab.owner(123))
        with patch.object(lab,'owns_listener',return_value=False) as read:
            self.assertFalse(lab.owner(123))
            self.assertEqual(read.call_count,3)

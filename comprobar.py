from gestor import Adw,Gtk,Window,DesktopAppInfo,m,Gio,MountBusy
import os
m.check()
print('Catálogo WSM:',len(m.catalog()),'aplicaciones')
if not Gtk.init_check() or not (os.getenv('DISPLAY') or os.getenv('WAYLAND_DISPLAY')):
 raise SystemExit('Ejecuta el instalador en una terminal de GNOME.')
app=Adw.Application(application_id='io.github.jesusgascon.WsmPrueba',flags=Gio.ApplicationFlags.NON_UNIQUE)
app.register(None)
class Test(Window):
 testing=True
 def poll(self):return False
 def readcfg(self):pass
w=Test(app)
w.show_share(False,None)
assert not w.finder.get_sensitive()
w.confirm=lambda *args: None
w.share_switch.set_active(True)
assert not w.share_switch.get_active()
w.show_share(True,None)
assert w.finder.get_sensitive() and w.share_switch.get_active()
w.show_share(None,"offline")
assert not w.share_switch.get_sensitive() and not w.finder.get_sensitive()
# Exercise visible states without SSH or mounting a filesystem.
w.paint_reverse(dict(kind='off',readonly=None,folders=[],available=True,trusted=True))
assert isinstance(w.rev_connect,Gtk.Switch)
assert w.rev_connect.get_sensitive() and not w.rev_open.get_sensitive()
assert not w.rev_connect.get_active() and not w.rev_connect.get_state()
assert w.rev_mode.get_sensitive()
w.paint_reverse(dict(kind='owned',readonly=True,folders=['Desktop'],available=True,trusted=True))
assert w.rev_open.get_sensitive() and w.rev_diag.get_sensitive()
assert w.rev_connect.get_active() and w.rev_connect.get_state()
assert w.rev_checks['Desktop'].get_active() and not w.rev_checks['Music'].get_active()
assert not w.rev_mode.get_sensitive()
w.paint_reverse(dict(kind='foreign',readonly=None,folders=[],available=True,trusted=True))
assert not w.rev_connect.get_sensitive() and not w.rev_open.get_sensitive()
assert not w.rev_connect.get_active()
# A requested switch transition must not claim success before the mount exists.
from unittest.mock import patch
off=dict(kind='off',readonly=None,folders=[],available=True,trusted=True)
on=dict(kind='owned',readonly=True,folders=['Desktop'],available=True,trusted=True)
w.paint_reverse(off)
with patch.object(w,'reverse_toggle') as toggle:
 w.rev_connect.set_active(True)
 toggle.assert_called_once_with(True)
 assert not w.rev_connect.get_active() and not w.rev_connect.get_state()
 w.paint_reverse(on)
 toggle.assert_called_once_with(True)
 assert w.rev_connect.get_active()
 toggle.reset_mock()
 w.rev_connect.set_active(False)
 toggle.assert_called_once_with(False)
 assert w.rev_connect.get_active() and w.rev_connect.get_state()
 w.paint_reverse(off)
 toggle.assert_called_once_with(False)
 assert not w.rev_connect.get_active()
# The help is a native window and displays both connected and offline states.
original_status=w.reverse.status
for kind in ('owned','off','foreign'):
 w.reverse.status=lambda: dict(kind=kind,readonly=True,folders=['Desktop'],available=True,trusted=True)
 help_win=w.reverse_help()
 assert isinstance(help_win,Adw.Window)
 assert help_win.get_content().get_first_child() is not None
 help_win.destroy()
w.reverse.status=original_status
# Exercise the specific busy dialog, including missing process visibility and
# the restricted retry mode for a user-initiated disconnect.
from idioma import tr
from actualizaciones import VERSION, version_key
def descendants(widget):
 yield widget
 child=widget.get_first_child()
 while child is not None:
  yield from descendants(child)
  child=child.get_next_sibling()
for processes,retry in ((((123,'nautilus'),),True),((),False)):
 busy=MountBusy([dict(id='fake',fs='fuse.rclone',source='wsm-test',readonly=True)],
                processes,'Device or resource busy')
 dialog=w.result(tr('Desconectando archivos') if retry else 'Other operation',None,busy)
 assert isinstance(dialog,Adw.Window)
 widgets=list(descendants(dialog.get_content()))
 buttons={v.get_label():v for v in widgets if isinstance(v,Gtk.Button)}
 assert (tr('Reintentar') in buttons)==retry
 if processes:
  assert any(isinstance(v,Adw.ActionRow) and v.get_title()=='nautilus' for v in widgets)
 if retry:
  # Verify the button retries only the captured mount and no original VM action.
  called=[]
  original_task=w.task
  original_disconnect=w.reverse.disconnect
  w.task=lambda title,fn,check=True: (called.append((title,check)),fn())
  w.reverse.disconnect=lambda **kw: called.append(kw)
  buttons[tr('Reintentar')].emit('clicked')
  assert called==[(tr('Desconectando archivos'),False),dict(expected=busy.mount)]
  w.task=original_task
  w.reverse.disconnect=original_disconnect
 else:
  dialog.destroy()
# Update UI: available, current, offline and rollback; no real network or installation.
original_previous=w.updater.previous
w.updater.previous=lambda:['2.4.3']
newer='.'.join(map(str,(*version_key(VERSION)[:2],version_key(VERSION)[2]+1)))
for release,err in ((dict(version=newer,notes={'es':'Prueba','en':'Test'}),None),
                    (dict(version=VERSION,notes={'es':'Prueba','en':'Test'}),None),
                    (None,'offline')):
 dlg=w.update_dialog(release,err)
 assert isinstance(dlg,Adw.Window)
 labels=[v.get_label() for v in descendants(dlg.get_content()) if isinstance(v,Gtk.Button)]
 assert (tr('Instalar') in labels)==(release is not None and release['version']==newer)
 assert tr('Revertir') in labels
 dlg.destroy()
w.updater.previous=original_previous
# Exercise the backup delete UI with synthetic selection and no real deletion.
from unittest.mock import patch
saved_copies = w.copies
from pathlib import Path
fake = [Path('/tmp/Tahoe-20261229-224758'), Path('/tmp/Tahoe-20261228-215511')]
with patch.object(m,'copy_label',return_value='1 GiB'), patch.object(m,'backup_identity',return_value=(1,2,3)), patch.object(m,'delete_backup') as delete:
 w.copies=fake[:1]
 w.pick.set_model(Gtk.StringList.new([p.name for p in w.copies]))
 w.selection()
 assert not w.delete_button.get_sensitive()
 w.copies=fake
 w.pick.set_model(Gtk.StringList.new([p.name for p in w.copies]))
 w.pick.set_selected(1)
 w.selection()
 assert w.delete_button.get_sensitive()
 confirmations=[]
 with patch.object(w,'confirm',side_effect=lambda *a: confirmations.append(a)), patch.object(w,'task',side_effect=lambda title,fn:fn()):
  w.delete_button.emit('clicked')
  assert len(confirmations)==1 and fake[1].name in confirmations[0][1]
  assert confirmations[0][3] is True
  delete.assert_not_called()
  confirmations[0][2]()
  delete.assert_called_once_with(fake[1],(1,2,3))
w.copies=saved_copies
w.pick.set_model(Gtk.StringList.new([p.name for p in saved_copies]))
w.selection()
# Exercise the common progress lifecycle; obsolete GTK show/hide methods fail CI.
import warnings
from unittest.mock import patch
def progress_worker(fn, done):
 assert w.busy and w.progress.get_visible()
 assert not w.body.get_sensitive()
 try:
  result=fn()
 except RuntimeError as exc:
  done(None,str(exc))
 else:
  done(result,None)
 assert not w.busy and not w.progress.get_visible()
 assert w.body.get_sensitive()
def fail_task():
 raise RuntimeError('Test failure')
with warnings.catch_warnings(), patch('gestor.worker',progress_worker), patch.object(w,'refresh'):
 warnings.filterwarnings('error', message=r'Gtk\.Widget\.(show|hide) is deprecated', category=DeprecationWarning)
 results=[]
 for operation in (lambda:'OK',fail_task):
  w.task('Test',operation,check=False,finish=lambda out,err:results.append((out,err)))
 assert results==[('OK',None),(None,'Test failure')]
# Desktop preferences are tested against an isolated synthetic catalog.
from tempfile import TemporaryDirectory
from escritorio import DesktopPreferences
from gestor import GLib
with TemporaryDirectory() as temp:
 from pathlib import Path
 base=Path(temp)
 (base/'applications').mkdir()
 (base/'applications/WSM.App.com.example.Favorite.desktop').write_text(
     '[Desktop Entry]\nType=Application\nName=Favorite Test\nExec=/bin/true\n')
 old_prefs,old_settings,old_found=w.desktop_prefs,w.desktop_settings,w.found
 w.desktop_prefs=DesktopPreferences(dict(root='test',uuid='test',vm_uuid='test'),base/'prefs')
 w.desktop_settings=w.desktop_prefs.load()
 w.found=[('com.example.Favorite','Favorite Test','/Applications/Favorite.app'),
          ('com.example.Other','Other','/Applications/Other.app')]
 with patch.object(GLib,'get_user_data_dir',return_value=str(base)):
  w.listapps()
  star=w.favorite_buttons['com.example.favorite']
  container=star.get_parent()
  before=set(w.favorite_buttons)
  with patch.object(w,'launchapp') as launch:
   star.emit('clicked')
   launch.assert_not_called()
  assert star is w.favorite_buttons['com.example.favorite']
  assert star.get_parent() is container and star.get_visible()
  assert star.get_icon_name()=='starred-symbolic'
  assert set(w.favorite_buttons)==before
  assert 'com.example.favorite' in w.desktop_prefs.load()['favorites']
  assert 'com.example.favorite' in w.quick_buttons
  w.favorites_filter.set_active(True)
  assert 'com.example.other' not in w.favorite_buttons
  w.favorite_buttons['com.example.favorite'].emit('clicked')
  assert not w.quick_buttons
  # The unstarred card is removed when the signal has returned.
  for _ in range(100):
   if 'com.example.favorite' not in w.favorite_buttons:
    break
   GLib.MainContext.default().iteration(False)
  assert 'com.example.favorite' not in w.favorite_buttons
  w.favorites_filter.set_active(False)
  assert set(w.favorite_buttons)==before
  assert w.favorite_buttons['com.example.favorite'].get_icon_name()=='non-starred-symbolic'
 w.desktop_prefs,w.desktop_settings,w.found=old_prefs,old_settings,old_found
 w.listapps()
with patch('gestor.host_capacity',return_value=(16,14848)), patch.object(m,'configure') as configure:
 w.load_resources(dict(max_cpus=16,max_mib=12288,cpus=6,memory_mib=5120,running=False),'1920x1080')
 assert w.profile_choice.get_sensitive() and w.save.get_sensitive()
 assert w.cpu.get_sensitive() and not w.resource_service.get_sensitive()
 assert tr('macOS detenido · Puedes guardar los ajustes antes de arrancar.') in w.resource_state.get_subtitle()
 w.profile_choice.set_selected(2)
 assert (w.cpu.get_value_as_int(),w.ram.get_value_as_int())==(8,5)
 assert w.res.get_selected()==0
 configure.assert_not_called()
 w.cpu.set_value(4)
 assert w.profile_choice.get_selected()==0
 w.load_resources(dict(max_cpus=16,max_mib=12288,cpus=6,memory_mib=5120,running=False),'unsupported')
 assert not w.profile_choice.get_sensitive() and not w.save.get_sensitive()
 assert not w.cpu.get_sensitive()
 # Simulate the daemon going offline and becoming available with the guest stopped.
 def read_worker(fn, done): done(None,'offline')
 with patch('gestor.worker',read_worker):
  Window.readcfg(w)
  assert not w.save.get_sensitive() and not w.ram.get_sensitive()
  assert w.resource_service.get_sensitive()
 def online_worker(fn,done):
  done((dict(max_cpus=16,max_mib=12288,cpus=6,memory_mib=5120,running=False),'1920x1080'),None)
 with patch('gestor.worker',online_worker):
  Window.readcfg(w)
  assert w.save.get_sensitive() and not w.resource_service.get_sensitive()
# Restart dialog confirms a chosen mode; no real VM shutdown or launch.
with patch.object(w,'restart_in_mode') as restart:
 w.last_mode='apps'
 dialog=w.restart_dialog()
 mode=next(v for v in descendants(dialog.get_content()) if isinstance(v,Gtk.DropDown))
 assert mode.get_selected()==2
 buttons={v.get_label():v for v in descendants(dialog.get_content()) if isinstance(v,Gtk.Button)}
 buttons[tr('Cancelar')].emit('clicked')
 restart.assert_not_called()
 for index,key in enumerate(('window','start','apps')):
  dialog=w.restart_dialog()
  mode=next(v for v in descendants(dialog.get_content()) if isinstance(v,Gtk.DropDown))
  mode.set_selected(index)
  next(v for v in descendants(dialog.get_content()) if isinstance(v,Gtk.Button) and v.get_label()==tr('Reiniciar')).emit('clicked')
  restart.assert_called_with(key)
 assert restart.call_count==3
# Backup entry is separate from the Adw row list, with an explicit label.
assert isinstance(w.copyname.get_parent(),Gtk.Box)
assert w.copyname.get_parent().get_first_child() is not w.copyname
# Explicit notification test performs no VM operation.
with patch('gestor.notification_command',return_value=['notify-send','test']), patch('gestor.subprocess.run') as send, patch.object(w,'task',side_effect=lambda title,fn,check:fn()):
 old=w.desktop_settings
 w.desktop_settings=dict(old,notifications=True)
 w.test_notification()
 send.assert_called_once()
 w.desktop_settings=old
# Check actionable assistant states without accessing a real guest.
for target,kind,ssh,expected in [('ready','off','verified',True),('foreign','foreign','unchecked',False),
                                ('mounted','owned','verified',False),('occupied','off','verified',False)]:
 dlg=w.assistant_dialog(dict(dependencies=True,kind=kind,target=target,trust='registered',
                             guest='running',ssh=ssh,forward='off'))
 labels=[v.get_label() for v in descendants(dlg.get_content()) if isinstance(v,Gtk.Button)]
 assert (tr('Conectar en solo lectura') in labels)==expected
 assert (tr('Comprobar carpetas') in labels)==(kind=='owned')
 dlg.destroy()
from gestor import Adw
clamps=[v for v in descendants(w.stack) if isinstance(v,Adw.Clamp)]
assert any(c.get_maximum_size()==1480 for c in clamps)
assert any(c.get_maximum_size()==940 for c in clamps)
import idioma
assert w.language.get_selected()==idioma.codes.index(idioma.choice)
w.listapps()
assert not w.services.get_active()
w.services.set_active(True)
w.services.set_active(False)
for key in list(w.cards)[:1]:
 w.launches[key]="Prueba"
 w.paint_launch(key)
 assert w.cards[key][1].get_spinning()
 w.launches.clear()
 w.paint_launch(key)
 assert not w.cards[key][1].get_spinning()
if w.stack.get_pages().get_n_items()!=5:raise RuntimeError('No se pudieron crear las cinco páginas')
for i in range(5):w.stack.set_visible_child(w.stack.get_pages().get_item(i).get_child())
w.result("Configuración","Ajustes guardados",None)
w.result("Verificación",None,"Prueba de error\nDetalles de prueba")
w.result("Diagnosticando","Prueba de informe",None)
w.visual_report("",[dict(repo="WSM",branch="linux-port",state="same",detail="",local="abc",remote="abc",link="https://github.com")])
w.visual_report("","[ok  ] KVM  ready")
for win in list(app.get_windows()):
 if win != w:win.destroy()
w.destroy()
print('Comprobación de las cinco pestañas superada.')

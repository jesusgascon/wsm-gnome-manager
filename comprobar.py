import os
if __name__ == '__main__':
 os.umask(0o077)
from gestor import Adw,Gtk,Window,DesktopAppInfo,m,Gio,MountBusy
m.check()
print('Catálogo WSM:',len(m.catalog()),'aplicaciones')
if not Gtk.init_check() or not (os.getenv('DISPLAY') or os.getenv('WAYLAND_DISPLAY')):
 raise SystemExit('Ejecuta el instalador en una terminal de GNOME.')
app=Adw.Application(application_id='io.github.jesusgascon.WsmPrueba',flags=Gio.ApplicationFlags.NON_UNIQUE)
app.register(None)
from unittest.mock import patch
def immediate(fn, done):
 try:
  value=fn()
 except Exception as err:
  done(None,err if isinstance(err,m.ConfigurationIncomplete) else str(err) or type(err).__name__)
 else:
  done(value,None)
class Test(Window):
 testing=True
 def selection(self,*args,**kw):
  with patch("gestor.worker",immediate):
   super().selection(*args,**kw)
 def poll(self):return False
 def readcfg(self):pass
 def read_copies(self):
  with patch('gestor.worker',immediate):
   super().read_copies()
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
assert all(w.rev_rows[k].get_activatable_widget()==c for k,c in w.rev_checks.items())
w.icons['removed-test-id'] = object()
w.listapps()
assert 'removed-test-id' not in w.icons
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
# USB controls must ask before changing host ownership.
bt = dict(kind='bluetooth',vendor=0x8087,product=0x33,bus=1,address=4,attached=False)
w.show_usb([bt])
with patch.object(w,'confirm') as ask, patch.object(w,'task') as run_usb:
 connect_usb = next(v for v in descendants(w.usb_box) if isinstance(v,Gtk.Button) and v.get_label()==tr('Conectar'))
 connect_usb.emit('clicked')
 ask.assert_called_once()
 assert '8087:0033' in ask.call_args.args[0] and 'Bluetooth' in ask.call_args.args[1]
 run_usb.assert_not_called()
apple=dict(bt,vendor=0x05ac,product=0x828d,kind='apple')
w.show_usb([dict(apple,problem=tr('WSM no tiene permiso para acceder a este dispositivo en Linux.'))])
with patch.object(w, 'report') as explain:
 next(v for v in descendants(w.usb_box) if isinstance(v,Gtk.Button) and v.get_label()==tr('Permisos USB')).emit('clicked')
 assert 'Bluetooth' in explain.call_args.args[1]
w.show_usb([dict(bt,problem='busy')])
assert not next(v for v in descendants(w.usb_box) if isinstance(v,Gtk.Button) and v.get_label()==tr('Conectar')).get_sensitive()
w.show_usb([])
w.show_usb(None,'offline')
w.show_usb(None)
launch_actions = w.mode_buttons['window'][0].get_parent()
assert all(btn.get_parent() == launch_actions for btn, _ in w.mode_buttons.values())
launch_heading = launch_actions.get_parent().get_first_child()
assert isinstance(launch_heading, Gtk.Label)
assert launch_heading.get_label() == tr('Modo de arranque')
assert launch_heading.has_css_class('heading')
assert launch_heading.get_next_sibling() == launch_actions
assert w.restart_button.get_parent() == w.stop_button.get_parent()
assert w.stop_button.has_css_class('destructive-action')
assert w.restart_button.has_css_class('flat')
assert all(btn.get_parent() != w.stop_button.get_parent() for btn, _ in w.mode_buttons.values())
for mode in ('apps', 'start', 'window', None):
 for pending in (True, False):
  w.mark_mode(mode, pending)
  for key, (control, title) in w.mode_buttons.items():
   assert control.has_css_class('suggested-action') == (key == mode)
   assert control.get_label() == (title if key != mode else title+'…' if pending else '✓ '+title)
# Both pages must group paths as native rows. Exercise actions without opening files.
for page in ('Resumen', 'Copias'):
 for title, target, folder in (('Carpeta activa de WSM',m.vm,True),
                               ('Disco virtual activo',m.vm/'disk.qcow2',False),
                               ('Directorio de copias',m.back,True)):
  rows = [v for v in descendants(w.stack.get_child_by_name(tr(page)))
               if isinstance(v,Adw.ActionRow) and v.get_title()==tr(title)]
  if page == 'Copias' and target != m.back:
   assert not rows
   continue
  location, = rows
  assert location.get_subtitle_lines()==1 and location.get_tooltip_text()==str(target)
  with patch.object(w,'copy_location') as copy_path, patch.object(w,'openpath') as open_path:
   actions={b.get_icon_name():b for b in descendants(location) if isinstance(b,Gtk.Button)}
   assert ('document-edit-symbolic' in actions) == (target == m.back)
   if target == m.back:
    with patch.object(w,'edit_location') as edit:
     actions['document-edit-symbolic'].emit('clicked')
     edit.assert_called_once()
   actions['edit-copy-symbolic'].emit('clicked')
   copy_path.assert_called_once_with(target)
   if folder:
    actions['folder-open-symbolic'].emit('clicked')
    open_path.assert_called_once_with(target)
   else:
    assert 'folder-open-symbolic' not in actions
    open_path.assert_not_called()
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
# Background checks never open a dialog or install, and a manual click
# during an in-flight check reuses that request.
from tempfile import TemporaryDirectory
from pathlib import Path
from escritorio import DesktopPreferences
from actualizaciones import UpdateMonitor
import time
with TemporaryDirectory() as temp:
 old_prefs,old_settings,old_monitor=w.desktop_prefs,w.desktop_settings,w.update_monitor
 w.desktop_prefs=DesktopPreferences(dict(root='test'),Path(temp)/'prefs')
 w.desktop_settings=w.desktop_prefs.load()
 w.update_monitor=UpdateMonitor(60,time.monotonic()-10)
 callbacks=[]
 with patch('gestor.worker',side_effect=lambda fn,done:callbacks.append(done)), patch.object(w,'update_dialog') as dialog, patch.object(w.updater,'install') as install:
  w.auto_update_tick()
  assert len(callbacks)==1 and w.update_monitor.pending
  w.auto_update_tick()
  assert len(callbacks)==1
  callbacks.pop()(dict(version=newer,notes={'es':'Prueba','en':'Test'}),None)
  assert newer in w.update_button.get_label()
  assert w.update_button.has_css_class('suggested-action')
  dialog.assert_not_called()
  w.check_updates()
  w.check_updates()
  assert len(callbacks)==1
  callbacks.pop()(None,'offline')
  dialog.assert_called_once_with(None,'offline')
  assert newer in w.update_button.get_label()
  assert w.update_monitor.failed
  w.update_interval.set_selected(0)
  assert w.desktop_prefs.load()['update_interval']==0
  w.auto_update_tick()
  assert not callbacks
  w.check_updates()
  callbacks.pop()(dict(version=VERSION,notes={'es':'Prueba','en':'Test'}),None)
  assert w.update_button.get_label()==tr('Actualizar')
  assert not w.update_button.has_css_class('suggested-action')
  install.assert_not_called()
 w.update_interval.set_selected(2)
 w.desktop_prefs,w.desktop_settings,w.update_monitor=old_prefs,old_settings,old_monitor
 w.paint_update_status()
# Help document/website actions do not require a live WSM installation.
assert w.stack.get_child_by_name(tr('Ayuda')) is not None
with patch.object(m,'check',side_effect=RuntimeError('offline')),patch.object(Gio.AppInfo,'launch_default_for_uri') as launch:
 guide=w.open_help_document('GUIA.md')
 assert isinstance(guide,Adw.Window)
 assert len([v for v in descendants(guide.get_content()) if isinstance(v,Gtk.Picture)])>=2
 launch.assert_not_called()
 guide.destroy()
 history=w.open_help_document('CHANGELOG.md')
 assert any(isinstance(v,Gtk.Label) and ('2.9.10 · Arranque' if m.idioma.active=='es' else '2.9.10 · Startup') in v.get_text() for v in descendants(history.get_content()))
 history.destroy()
 w.open_help_url('issues')
 assert launch.call_args.args[0]=='https://github.com/jesusgascon/wsm-gnome-manager/issues'
 assert w.open_help_document('../other') is None
 assert launch.call_count==1
for name,item in w.nav_rows.items():
 w.nav.select_row(item)
 assert w.stack.get_visible_child_name()==name
w.stack.set_visible_child_name(tr('Resumen'))
assert w.nav.get_selected_row()==w.nav_rows[tr('Resumen')]
about=w.about_dialog()
assert any(isinstance(v,Gtk.Label) and VERSION in v.get_label() for v in descendants(about.get_content()))
assert tr('Ver licencia') in [v.get_label() for v in descendants(about.get_content()) if isinstance(v,Gtk.Button)]
about.destroy()
keyboard=w.keyboard_help()
assert isinstance(keyboard,Adw.Window)
keys=[v.get_label() for v in descendants(keyboard.get_content()) if isinstance(v,Gtk.Label)]
assert 'Super + Esc' in keys and 'Ctrl + Alt + G' in keys and 'Alt + Tab' in keys
assert w.fullscreen_hint() in w.mode_buttons['start'][0].get_tooltip_text()
keyboard.destroy()

# Exercise the backup delete UI with synthetic selection and no real deletion.
from unittest.mock import patch
saved_copies = w.copies
w.set_copies([])
assert w.copy_empty_group.get_visible() and not w.copy_controls.get_visible()
assert w.copy_empty.get_title()==tr('Sin copias disponibles')
w.set_copies([], failed=True)
assert w.copy_empty.get_title()==tr('No se pudo consultar la lista de copias')
w.set_copies([], excluded=True)
assert w.copy_empty.get_title()==tr('Hay copias incompletas o elementos no admitidos')
with patch.object(w,'report') as report:
 excluded='X'*230+'<>&\n'
 w.set_copies([],excluded=True,issues=[(excluded,'reason')])
 assert w.copy_details.get_visible()
 w.copy_details.emit('clicked')
 assert repr(excluded) in report.call_args.args[1]
callbacks=[]
with patch('gestor.worker',side_effect=lambda fn,done:callbacks.append(done)):
 Window.read_copies(w)
 assert not w.copy_details.get_visible() and not w.exclusions
 Window.read_copies(w)
 assert not w.copy_controls.get_sensitive()
 callbacks[1](([],False),None)
 callbacks[0](None,'late')
 assert w.copy_controls.get_sensitive() and w.copy_empty.get_title()==tr('Sin copias disponibles')
with patch.object(w,'listapps',side_effect=OSError('catalogue')), patch.object(m,'list_backups',return_value=([],False)):
 w.refresh()
 assert w.copy_empty.get_title()==tr('Sin copias disponibles')
from pathlib import Path
fake = [Path('/tmp/Tahoe-20261229-224758'), Path('/tmp/Tahoe-20261228-215511')]
with patch.object(m,'copy_label',return_value='1 GiB'), patch.object(m,'backup_inventory',return_value=((1,2,3),())), patch.object(m,'delete_backup') as delete:
 w.set_copies(fake[:1])
 assert w.copy_controls.get_visible() and not w.copy_empty_group.get_visible()
 assert w.pick.get_factory() is not None
 long_name='W'*40+'-20261231-230101'
 w.set_copies([Path('/tmp')/long_name])
 w.pick.set_selected(0)
 assert w.pick.get_selected_item().get_string()==long_name
 assert w.selected_copy[0].name==long_name
 assert w.pick.measure(Gtk.Orientation.HORIZONTAL,-1).minimum < 450
 w.selected_copy=None
 w.set_copies(fake[:1])
 w.pick.set_model(Gtk.StringList.new([p.name for p in w.copies]))
 w.selection()
 assert not w.delete_button.get_sensitive()
 w.copies=fake
 w.pick.set_model(Gtk.StringList.new([p.name for p in w.copies]))
 w.pick.set_selected(1)
 w.selection()
 assert w.delete_button.get_sensitive()
 assert w.copyinfo.get_tooltip_text()==str(fake[1])
 with patch.object(w,'copy_location') as copy_path, patch.object(w,'openpath') as open_path:
  w.copy_path_button.emit('clicked')
  w.copy_folder_button.emit('clicked')
  copy_path.assert_called_once_with(fake[1])
  open_path.assert_called_once_with(fake[1])
 confirmations=[]
 with patch.object(w,'confirm',side_effect=lambda *a: confirmations.append(a)), patch.object(w,'task',side_effect=lambda title,fn:fn()):
  w.delete_button.emit('clicked')
  assert len(confirmations)==1 and fake[1].name in confirmations[0][1]
  assert confirmations[0][3] is True
  delete.assert_not_called()
  confirmations[0][2]()
  delete.assert_called_once_with(fake[1],(1,2,3),((1,2,3),()))
# Reordering and replacing the model must not change the authorized directory.
with TemporaryDirectory() as temp, patch.object(m,'back',Path(temp)):
 def add_backup(name):
  p=m.back/name
  (p/'wsm-default').mkdir(parents=True)
  for n in m.files:(p/'wsm-default'/n).write_text(name)
  (p/'SHA256SUMS').write_text(''.join(m.sha(p/'wsm-default'/n)+'  '+n+'\n' for n in m.files))
  return p
 a=add_backup('A-20261229-224758')
 b=add_backup('B-20261229-225758')
 with patch.object(m,'check_location'), patch.object(m,'check'), patch.object(m.equipo,'mounts',return_value={}):
  w.refresh()
  assert not w.selected_copy
  w.pick.set_selected(w.copies.index(a))
  initial=w.selected_copy
  assert initial==(a,m.backup_inventory(a))
  with patch.object(w,'task',side_effect=lambda title,fn,**kw:fn(m.no_progress)), patch.object(m,'verify') as verify:
   w.verify_button.emit('clicked')
   verify.assert_called_once_with(a,m.no_progress,initial[1])
  w.refresh()
  assert w.selected_copy==initial
  for name in ('Nueva-20261230-100000','Anterior-20261230-110000'):
   add_backup(name)
   w.refresh()
   assert w.selected_copy==initial and w.copies[w.pick.get_selected()]==a
  confirmations=[]
  with patch.object(w,'confirm',side_effect=lambda *args:confirmations.append(args)), \
       patch.object(w,'task',side_effect=lambda title,fn,**kw:fn(m.no_progress)), \
       patch.object(w.reverse,'disconnect'), patch.object(m,'restore') as restore:
   w.restore_button.emit('clicked')
   assert len(confirmations)==1 and str(a) in confirmations[0][1]
   a.rename(m.back/'.original')
   add_backup(a.name)
   confirmations[0][2]()
   restore.assert_called_once_with(a,m.no_progress,initial[1])
  w.refresh()
  assert w.selected_copy is None and not w.restore_button.get_sensitive()
  w.refresh()
  assert w.selected_copy is None and not w.delete_button.get_sensitive()
  w.pick.set_selected(w.copies.index(a))
  assert w.selected_copy and w.selected_copy!=initial
  (a/'wsm-default/vm.toml').write_text('changed')
  w.refresh()
  assert w.selected_copy is None and not w.verify_button.get_sensitive()
  w.pick.set_selected(w.copies.index(b))
  b.rename(m.back/'.deleted')
  w.refresh()
  assert w.selected_copy is None and w.pick.get_selected()==len(w.copies)
  w.pick.set_selected(w.copies.index(a))
  assert w.selected_copy[0]==a and w.restore_button.get_sensitive()
  manual=add_backup('Mi copia de casa')
  custom=add_backup('Anterior-oficina-20261230-110000')
  w.refresh()
  w.pick.set_selected(w.copies.index(manual))
  assert w.verify_button.get_sensitive() and w.restore_button.get_sensitive()
  assert not w.delete_button.get_sensitive()
  w.pick.set_selected(w.copies.index(custom))
  assert w.copyinfo.get_title().startswith(tr('Copia de la máquina'))
  w.pick.set_selected(w.copies.index(m.back/'Anterior-20261230-110000'))
  assert w.copyinfo.get_title().startswith(tr('Recuperación tras restauración'))
w.selected_copy=None
w.set_copies(saved_copies)
# A late inventory must never authorize the wrong directory, even when it
# completes after selection B. Invoke the real asynchronous implementation.
w.set_copies([Path('/example/A'),Path('/example/B')])
queue=[]
with patch('gestor.worker',side_effect=lambda fn,done:queue.append(done)):
 w.updating_copies=True
 w.pick.set_selected(0)
 w.updating_copies=False
 Window.selection(w)
 w.updating_copies=True
 w.pick.set_selected(1)
 w.updating_copies=False
 Window.selection(w)
 assert w.selected_copy is None and not w.restore_button.get_sensitive()
 queue[1](((2,3),'B'),None)
 queue[0](((1,2),'A'),None)
 assert w.selected_copy==(Path('/example/B'),(2,3))
w.set_copies(saved_copies)
# Pending recovery must block launch requests without disabling stop or doctor.
from unittest.mock import Mock
def tool_action(title):
 page=w.stack.get_child_by_name(tr('Herramientas'))
 item=next(v for v in descendants(page) if isinstance(v,Adw.ActionRow) and v.get_title()==tr(title))
 next(v for v in descendants(item) if isinstance(v,Gtk.Button) and v.get_label()==tr('Abrir')).emit('clicked')
# Keep the fixture below Ubuntu's Python 3.12 static block limit.
from contextlib import ExitStack
with TemporaryDirectory() as temp, ExitStack() as stack:
 enter=stack.enter_context
 enter(patch.object(m,'root',Path(temp)))
 enter(patch.object(m,'back',Path(temp)/'backups'))
 enter(patch.object(w,'lab_draft',None))
 enter(patch('gestor.lab.active_engine',return_value='off'))
 enter(patch.object(m,'vm',Path(temp)/'wsm-default'))
 enter(patch.object(m,'check_location'))
 enter(patch.object(m,'check'))
 enter(patch.object(m.equipo,'mounts',return_value={}))
 disconnect=enter(patch.object(w.reverse,'disconnect'))
 command=enter(patch.object(m,'run'))
 enter(patch('gestor.worker',immediate))
 report=enter(patch.object(w,'report'))
 enter(patch.object(w,'refresh'))
 enter(patch.object(w,'notify_completion'))
 web=enter(patch.object(Gio.AppInfo,'launch_default_for_uri'))
 m.vm.mkdir()
 (m.vm/'vm.toml').write_text('graphics="vmware-svga"\nmemory_mib=1')
 pending=m.back/'.restaurar-interrupted'
 pending.mkdir(parents=True)
 for mode in ('window','start','apps'):
  w.action(mode)
 tool_action('Biblioteca y ajustes')
 tool_action('WSM en el navegador')
 launcher=Mock()
 w.launchapp(launcher,'test-pending','Test')
 assert report.call_count==6
 assert all(c.args[0]=='Error' and str(pending) in str(c.args[1]) for c in report.call_args_list)
 command.assert_not_called()
 disconnect.assert_not_called()
 launcher.launch.assert_not_called()
 web.assert_not_called()
 w.action('stop')
 command.assert_called_once_with(m.binario,'stop','--service',timeout=300)
 tool_action('Diagnóstico')
 command.assert_called_with(m.binario,'doctor',ok=(0,1))
 assert pending.is_dir()
 pending.rename(m.back/'archived-test')
 command.reset_mock()
 with patch.object(m,'check_startup') as startup:
  w.action('ui')
  command.assert_called_once_with(m.root/'scripts/mac.sh','ui',timeout=600)
  startup.assert_not_called()
 command.reset_mock()
 with patch.object(m,'check_library_launch',side_effect=RuntimeError('RAM')):
  w.action('ui')
  command.assert_not_called()
 with patch.object(m,'probe_resources',side_effect=TimeoutError()):
  Window.poll(w)
  assert w.stop_button.get_sensitive()
 with patch.object(m,'probe_resources',return_value=({},True)):
  (m.vm/'vm.toml').write_text('graphics="vmware-svga"\nmemory_mib=1\ncpus=2')
  (m.vm/'disk.qcow2').touch()
  with patch.object(m,'base',m.vm):
   Window.poll(w)
   assert not w.stop_button.get_sensitive()
 # Optional display failures must not erase a valid running state or invent a mode.
 with patch.object(m,'base',m.vm), patch.object(m,'active_pid',return_value=90000001), \
      patch.object(m,'probe_resources',return_value=({'running':True},False)):
  for mode,expected in [({},None),({'gpu_desktop':True},None),
                        ({'gpu_desktop':False,'enabled':True},None),
                        ({'gpu_desktop':False,'enabled':False},'apps')]:
   def partial(key):
    if key=='vm/status':return {'state':'ready','pid':90000001}
    if key=='settings/desktop-mode':return mode
    if key=='settings/display':return {'resolution':False}
    raise TimeoutError()
   with patch.object(m,'api',side_effect=partial):
    Window.poll(w)
    assert w.restart_button.get_sensitive() and w.stop_button.get_sensitive()
    assert w.gpu_warning.get_visible() == (mode.get('gpu_desktop') is True)
    if w.gpu_warning.get_visible():
     assert w.fullscreen_hint() in w.gpu_warning.get_text()
    assert tr('macOS en marcha') in w.state.get_text()
    assert tr('Resolución sin confirmar') in w.gpu.get_subtitle()
    assert [k for k,(b,_) in w.mode_buttons.items() if b.has_css_class('suggested-action')]==([expected] if expected else [])
  for phase,identity,label in [('paused',90000001,'Máquina en pausa'),('waiting_for_guest',90000001,'Esperando a macOS…'),
                               ('ready',2,'Estado de macOS sin confirmar'),([],90000001,'Estado de macOS sin confirmar')]:
   with patch.object(m,'api',return_value={'state':phase,'pid':identity}):
    Window.poll(w)
    assert w.state.get_text()==tr(label)
    assert not w.restart_button.get_sensitive() and w.stop_button.get_sensitive()
 with patch.object(m,'base',m.vm), patch.object(m,'active_pid',return_value=None), \
      patch.object(m,'probe_resources',return_value=({},False)):
  Window.poll(w)
  assert tr('Estado de macOS sin confirmar')==w.state.get_text()
  assert not w.restart_button.get_sensitive() and w.stop_button.get_sensitive()
 disconnect.side_effect=pending.mkdir
 w.action('window')
 command.assert_not_called()
 assert str(pending) in str(report.call_args.args[1])
 with patch.object(w.overlay,'add_toast') as toast:
  for title in ('Restauración','Copiando y verificando'):
   w.result(tr(title),'unexpected success','I/O')
  toast.assert_not_called()
# Exercise the common progress lifecycle; obsolete GTK show/hide methods fail CI.
import warnings
from unittest.mock import patch
assert not w.progress_panel.get_visible()
assert w.progress_panel.has_css_class('card')
assert w.progress_panel.get_margin_top() > 0
assert not w.progress.get_show_text()
def progress_worker(fn, done):
 assert w.busy and w.progress.get_visible() and w.progress_panel.get_visible()
 assert w.task_heading.get_label()=='Test'
 assert w.task_elapsed.get_label()=='00:00:00'
 assert w.task_remaining.get_label()==tr('Sin estimación')
 assert w.task_percent.get_label()==tr('En curso')
 assert not w.task_phase.get_visible()
 w.paint_task_progress('Test', 'Hash', .55, 43, 43)
 assert w.task_phase.get_visible() and w.task_phase.get_label()=='Hash'
 assert w.task_percent.get_label()==tr('Fase: ')+'55%'
 assert w.task_elapsed.get_label()=='00:00:43'
 assert w.task_remaining.get_label()=='00:00:35'
 assert w.progress.get_fraction()==.55
 final_phase=tr('Verificación final antes del intercambio')
 w.paint_task_progress('Test',final_phase,.25,44,4)
 assert w.task_phase.get_label()==final_phase and w.task_percent.get_label()==tr('Fase: ')+'25%'
 assert w.task_elapsed.get_label()=='00:00:44' and w.task_remaining.get_label()=='00:00:12'
 w.paint_task_progress('Test', 'Check', None, 45, 0)
 assert w.task_percent.get_label()==tr('En curso')
 assert w.task_remaining.get_label()==tr('Sin estimación')
 assert w.task_elapsed.get_label()=='00:00:45'
 w.paint_task_progress('Test', 'Next hash', .03, 46, 1)
 assert w.task_remaining.get_label()==tr('Sin estimación')
 w.paint_task_progress('Test', 'Next hash', .998, 49, 4)
 assert w.task_percent.get_label()==tr('Fase: ')+'99%'
 assert w.task_remaining.get_label()=='00:00:01'
 w.paint_task_progress('Test', 'Next hash', 1, 50, 5)
 assert w.task_percent.get_label()==tr('Fase: ')+'100%'
 assert w.task_remaining.get_label()=='00:00:00'
 assert w.task_elapsed.get_label()=='00:00:50'
 assert not w.body.get_sensitive()
 try:
  result=fn()
 except RuntimeError as exc:
  done(None,str(exc))
 else:
  done(result,None)
 assert not w.busy and not w.progress.get_visible() and not w.progress_panel.get_visible()
 assert w.body.get_sensitive()
def fail_task():
 raise RuntimeError('Test failure')
with warnings.catch_warnings(), patch('gestor.worker',progress_worker), patch.object(w,'refresh'):
 warnings.filterwarnings('error', message=r'Gtk\.Widget\.(show|hide) is deprecated', category=DeprecationWarning)
 results=[]
 for operation in (lambda:'OK',fail_task):
  w.task('Test',operation,check=False,finish=lambda out,err:results.append((out,err)))
 assert results==[('OK',None),(None,'Test failure')]
# Late observations must not overwrite a newer operation.
with patch('gestor.GLib.timeout_add_seconds') as timer, patch('gestor.worker') as sample:
 token=w.task_token=object()
 w.observe_launch(token,'Test')
 timer.call_args.args[1]()
 deliver=sample.call_args.args[1]
 deliver(('Starting','QEMU'),None)
 assert w.state.get_text()=='Starting'
 w.task_token=None
 deliver(('Old','Stale'),None)
 assert w.state.get_text()=='Starting'
# Sampled launch diagnostics remain visible outside the disabled page, including on timeout.
queue=[]
with patch('gestor.GLib.timeout_add_seconds') as timer, patch('gestor.GLib.timeout_add'), \
     patch('gestor.worker',side_effect=lambda fn,done:queue.append(done)), patch.object(w,'refresh') as refresh, \
     patch.object(w,'report') as warn:
 w.task('Boot',lambda:None,monitor=True)
 assert not w.body.get_sensitive() and w.task_observation.is_sensitive() and w.task_observation.get_visible()
 assert w.close_check()
 timer.call_args.args[1]()
 queue[1](('Waiting','Live'),None)
 assert w.task_observation.get_text()=='Waiting · Live'
 timer.call_args.args[1]()
 w.update_closed=True
 queue[2](('Old','Stale'),None)
 assert w.task_observation.get_text()=='Waiting · Live'
 w.update_closed=False
 queue[0](None,'timeout')
 warn.assert_called_once()
 refresh.assert_called_once()
 assert w.body.get_sensitive() and not w.progress_panel.get_visible()
 queue[2](('Old','Stale'),None)
 assert w.state.get_text()!='Old'
# No refresh of sharing, catalog or settings after a read-only request.
with patch('gestor.worker', immediate),patch.object(m,'graphics_report',return_value='Test') as probe, \
     patch.object(w,'refresh') as refresh,patch.object(w,'report'),patch.object(w,'toast'):
 w.graphics_check()
 probe.assert_called_once()
 refresh.assert_not_called()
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
  assert w.favorites_filter.get_active() and not w.all_filter.get_active()
  assert 'com.example.other' not in w.favorite_buttons
  w.favorite_buttons['com.example.favorite'].emit('clicked')
  assert not w.quick_buttons
  # The unstarred card is removed when the signal has returned.
  for _ in range(100):
   if 'com.example.favorite' not in w.favorite_buttons:
    break
   GLib.MainContext.default().iteration(False)
  assert 'com.example.favorite' not in w.favorite_buttons
  w.all_filter.set_active(True)
  assert w.all_filter.get_active() and not w.favorites_filter.get_active()
  assert set(w.favorite_buttons)==before
  assert w.favorite_buttons['com.example.favorite'].get_icon_name()=='non-starred-symbolic'
  # Resolve collision suffixes by bundle, retaining the actual file for removal.
  filename='WSM.App.org.demo-2.desktop'
  (base/'applications/WSM.App.broken.desktop').write_text('invalid')
  (base/'applications/WSM.App.missing.desktop').write_text(
      '[Desktop Entry]\nType=Application\nName=Missing\nExec=/invalid/executable\n')
  (base/'applications'/filename).write_text(
      '[Desktop Entry]\nType=Application\nName=Sample\nExec=/bin/true\nX-WSM-Bundle=org.demo\n')
  w.found.extend([('org.demo','Sample','/Applications/Sample.app'),('ORG.DEMO','Dup','/Applications/Dup.app')])
  w.listapps()
  assert 'org.demo' in w.cards and 'org.demo-2' not in w.cards
  assert 'broken' not in w.cards and 'missing' not in w.cards
  card=w.cards['org.demo'][0]
  with patch.object(w,'change_shortcut') as remove:
   next(v for v in descendants(card.get_parent()) if isinstance(v,Gtk.Button) and v.get_icon_name()=='list-remove-symbolic').emit('clicked')
   remove.assert_called_once_with(filename,'Sample')
  with patch.object(w,'read_app_index',side_effect=AssertionError('filter must not read the file system')):
   for query,match in [('ORG.DEMO',True),('missing',False),('Sample.app',True),('',True)]:
    w.search.set_text(query)
    w.filter_apps()
    assert card is w.cards['org.demo'][0] and card.get_parent().get_parent().get_visible()==match
    assert w.no_results.get_visible()!=match
  w.icons.clear()
  w.apply_icon('org.demo',b'invalid',w.icon_epoch-1)
  assert not w.icons
 w.desktop_prefs,w.desktop_settings,w.found=old_prefs,old_settings,old_found
 w.listapps()
with patch('gestor.host_capacity',return_value=(16,14848)), patch.object(m,'configure') as configure:
 w.load_resources(dict(max_cpus=16,max_mib=12288,cpus=6,memory_mib=5120,running=False),'1920x1080')
 assert w.profile_choice.get_sensitive() and not w.save.get_sensitive()
 assert w.cpu.get_sensitive() and not w.resource_service.get_sensitive()
 assert tr('macOS detenido · Puedes guardar los ajustes antes de arrancar.') in w.resource_state.get_subtitle()
 w.profile_choice.set_selected(2)
 assert (w.cpu.get_value_as_int(),w.ram.get_value_as_int())==(8,5)
 assert w.save.get_sensitive()
 assert w.current_resources()[2]=='1920x1080'
 assert w.res.get_selected_item().get_string()=='1920 × 1080 · Full HD'
 configure.assert_not_called()
 w.cpu.set_value(4)
 assert w.profile_choice.get_selected()==0
 # Saving a preset must remember it after confirmed WSM readback.
 from unittest.mock import Mock
 old_settings=w.desktop_settings
 old_prefs=w.desktop_prefs
 fake_prefs=Mock()
 fake_prefs.save.side_effect=lambda settings,expected: dict(expected,**settings)
 w.desktop_prefs=fake_prefs
 w.profile_choice.set_selected(3)
 with patch.object(w,'confirm',side_effect=lambda title,msg,fn:fn()), patch.object(w,'task',side_effect=lambda title,fn,**kw:kw['finish'](fn(),None)), patch.object(w,'result'):
  w.savecfg()
 assert w.desktop_settings['performance_profile']=='maximum'
 assert not w.save.get_sensitive()
 fake_prefs.save.assert_called_once()
 maximum=w.profile_options['maximum']
 w.load_resources(dict(max_cpus=16,max_mib=12288,cpus=maximum[0],memory_mib=maximum[1]*1024,running=True),'1920x1080')
 assert w.profile_choice.get_selected()==3
 assert tr('Perfil guardado: ') in w.profile_row.get_subtitle()
 assert not w.save.get_sensitive()
 w.cpu.set_value(maximum[0]-1)
 assert w.save.get_sensitive()
 w.cpu.set_value(maximum[0])
 assert w.profile_choice.get_selected()==3 and not w.save.get_sensitive()
 w.res.set_selected(w.sizes.index('2560x1440'))
 assert w.save.get_sensitive()
 with patch.object(m,'configure') as configure:
  assert w.display_test.get_sensitive()
  before=w.res.get_selected()
  with patch.object(w,'report') as guide:
   w.window_help()
   assert w.resource_baseline[2] in guide.call_args.args[1] and '1080p' in guide.call_args.args[1]
  assert w.res.get_selected()==before
  w.display_test.emit('clicked')
  configure.assert_not_called()
  assert w.current_resources()==w.resource_baseline
 assert not w.save.get_sensitive()
 w.cpu.set_value(maximum[0]-1)
 assert w.profile_choice.get_selected()==0
 with patch.object(w,'confirm') as ask:
  assert w.close_check() and w.resources_dirty()
  ask.assert_called_once()
 with patch.object(w,'task') as action, patch.object(w,'toast') as warning:
  w.update_operation('test',lambda:None)
  action.assert_not_called()
  warning.assert_called_once()
 # Failed resource save must not overwrite the remembered profile.
 with patch.object(w,'confirm',side_effect=lambda title,msg,fn:fn()), patch.object(w,'task',side_effect=lambda title,fn,**kw:kw['finish'](None,'failed')), patch.object(w,'result'):
  w.savecfg()
 fake_prefs.save.assert_called_once()
 # Partial apply: only a manual reload can re-enable editing. A second
 # confirmation is mandatory, even if the user wants the previous values.
 previous=(6,5120,'1920x1080')
 requested=(4,8192,'2560x1440')
 partial=m.ConfigurationIncomplete(previous,requested,(4,8192,'1920x1080'),True)
 fresh=dict(max_cpus=16,max_mib=12288,cpus=8,memory_mib=10240,running=True)
 w.load_resources(dict(fresh,cpus=6,memory_mib=5120),previous[2])
 w.cpu.set_value(4)
 w.ram.set_value(8)
 w.res.set_selected(w.sizes.index(requested[2]))
 with (patch('gestor.worker',immediate), patch.object(m,'check'),
       patch.object(m,'configure',side_effect=[partial,'ok']) as save,
       patch.object(m,'resource_settings',return_value=(fresh,previous[2])) as read,
       patch.object(w,'readcfg',side_effect=lambda:Window.readcfg(w)),
       patch.object(w,'confirm') as ask, patch.object(w,'result') as result,
       patch.object(w,'refresh') as refresh, patch.object(w,'action') as action):
  w.savecfg()
  save.assert_not_called()
  ask.call_args.args[2]()
  save.assert_called_once_with(*requested,expected=previous)
  result.assert_not_called()
  refresh.assert_not_called()
  read.assert_not_called()
  fake_prefs.save.assert_called_once()
  assert not w.save.get_sensitive() and w.resource_baseline is None
  dialog=next(d for d in Gtk.Window.get_toplevels() if d.get_transient_for()==w and d.get_title()==tr('Configuración') and d.get_visible())
  assert dialog.get_modal()
  assert any(isinstance(v,Gtk.Label) and v.get_text()==str(partial) for v in descendants(dialog))
  reload_btn=next(v for v in descendants(dialog) if isinstance(v,Gtk.Button) and v.get_label()==tr('Recargar desde WSM'))
  reload_btn.emit('clicked')
  read.assert_called_once_with()
  assert w.resource_baseline[:3]==(8,10240,'1920x1080') and not w.save.get_sensitive()
  w.cpu.set_value(6)
  w.savecfg()
  assert ask.call_count==2
  w.ram.set_value(5)
  ask.call_args.args[2]()  # Stale confirmation must be ignored.
  w.savecfg()
  assert ask.call_count==3 and save.call_count==1
  ask.call_args.args[2]()
  assert save.call_count==2
  save.assert_called_with(*previous,expected=(8,10240,'1920x1080'))
  result.assert_called_once_with(tr('Configuración'),'ok',None)
  action.assert_not_called()
 w.desktop_prefs,w.desktop_settings=old_prefs,old_settings

 for memory,display in ((5376,'5.25'),(5888,'5.75')):
  w.load_resources(dict(max_cpus=16,max_mib=12288,cpus=6,memory_mib=memory,running=False),'1920x1080')
  assert w.ram.get_text().replace(',','.')==display and w.current_resources()[1]==memory
 w.ram.set_value(5.30)
 assert not w.save.get_sensitive() and w.ram_row.get_subtitle()==tr('Usa incrementos de 0,25 GiB (256 MiB).')
 with patch.object(w,'confirm') as ask:
  w.savecfg()
  ask.assert_not_called()
 w.ram.set_value(5.25)
 assert w.save.get_sensitive() and not w.ram_row.get_subtitle()
 for size in ('1280x800','1920x1200','1920x1080'):
  w.load_resources(dict(max_cpus=16,max_mib=12288,cpus=6,memory_mib=5120,running=False),size)
  assert w.cpu.get_sensitive() and w.current_resources()[2]==size and not w.resources_dirty()
  w.cpu.set_value(4)
  assert w.current_resources()[2]==size and w.resources_dirty()
 assert '1280x800' in w.sizes and '1920x1200' in w.sizes
 # Reloading a custom mode must not change the stored resolution or leak it to another profile.
 resources=dict(max_cpus=16,max_mib=32768,cpus=6,memory_mib=30720,running=True)
 with patch.dict(w.desktop_settings,working_resolution='3360x1890'):
  w.load_resources(resources,'3840x2160')
  assert w.sizes[-3:]==['3200x1800','3360x1890','3840x2160']
  assert w.res.get_selected_item().get_string()=='3840 × 2160 · 4K UHD'
  assert w.current_resources()[:3]==(6,30720,'3840x2160') and not w.save.get_sensitive()
  w.load_resources(resources,'3360x1890')
  assert w.res.get_selected_item().get_string()=='3360 × 1890' and not w.resources_dirty()
  w.load_resources(resources,None)
  assert not w.res.get_sensitive() and w.current_resources() is None
 with patch.dict(w.desktop_settings,working_resolution=None):
  w.load_resources(resources,'3840x2160')
  assert '3360x1890' not in w.sizes and w.current_resources()[2]=='3840x2160'
  assert not w.save.get_sensitive()
 with patch.object(w,'confirm') as ask, patch.object(w.desktop_prefs,'save',side_effect=lambda x,expected:dict(expected,**x)) as store, patch.object(m,'configure') as settings:
  w.remember_button.emit('clicked')
  store.assert_not_called()
  assert '3840x2160' in ask.call_args.args[1]
  w.display_test.emit('clicked')
  assert w.save.get_sensitive() and w.current_resources()[:3]==(6,30720,'1920x1080')
  assert not w.remember_button.get_sensitive()
  ask.call_args.args[2]()
  store.assert_not_called()
  settings.assert_not_called()
  w.load_resources(dict(max_cpus=16,max_mib=32768,cpus=6,memory_mib=30720,running=True),'1920x1080')
  w.remember_button.emit('clicked')
  ask.call_args.args[2]()
  assert w.working_resolution()=='1920x1080'
  store.assert_called_once()
  settings.assert_not_called()
 # A different session may alter another preference while the confirmation is open.
 with TemporaryDirectory() as folder, patch.object(w,'confirm') as ask:
  prefs=DesktopPreferences(dict(root='test'),Path(folder))
  with patch.object(w,'desktop_prefs',prefs), patch.object(w,'desktop_settings',prefs.load()):
   w.remember_button.emit('clicked')
   prefs.toggle('external')
   ask.call_args.args[2]()
   assert prefs.load()['favorites']==['external'] and w.working_resolution()=='1920x1080'
   prefs.save(dict(update_interval=1440))
   w.change_notifications(w.notification_switch,False)
   assert prefs.load()['update_interval']==1440 and not prefs.load()['notifications']
 w.load_resources(dict(max_cpus=16,max_mib=12288,cpus=6,memory_mib=5120,running=False),'unsupported')
 assert not w.profile_choice.get_sensitive() and not w.save.get_sensitive()
 assert not w.cpu.get_sensitive()
 # Simulate the daemon going offline and becoming available with the guest stopped.
 def read_worker(fn, done): done(None,'offline')
 with patch('gestor.worker',read_worker):
  Window.readcfg(w)
  assert not w.save.get_sensitive() and not w.ram.get_sensitive()
  assert w.resource_service.get_sensitive() and not w.display_test.get_sensitive()
 def online_worker(fn,done):
  done((dict(max_cpus=16,max_mib=12288,cpus=6,memory_mib=5120,running=False),'1920x1080'),None)
 with patch('gestor.worker',online_worker):
  Window.readcfg(w)
  assert not w.save.get_sensitive() and not w.resource_service.get_sensitive()
# Compact dialog shows measured capacity, requires backup and headroom.
disk_data=dict(identity=(1,2), virtual=64*2**30, allocated=20*2**30, required=22*2**30, free=30*2**30)
for backup, free, enabled in ((None,30*2**30,False),(m.back/'mock',1,False),(m.back/'mock',30*2**30,True)):
 dialog=w.compact_dialog(dict(disk_data,free=free),backup)
 b=next(v for v in descendants(dialog.get_content()) if isinstance(v,Gtk.Button) and v.get_label()==tr('Compactar…'))
 assert b.get_sensitive() == enabled
 dialog.destroy()
dialog=w.compact_dialog(dict(virtual=64*2**30,before=20*2**30,after=15*2**30,recovered=5*2**30,changed=True),result=True)
assert any(isinstance(v,Adw.ActionRow) and v.get_title()==tr('Espacio recuperado') for v in descendants(dialog.get_content()))
dialog.destroy()
# Restart dialog confirms a chosen mode; no real VM shutdown or launch.
with patch.object(w,'lab_draft','1111'), patch.object(w,'lab_observed_engine','off'), \
     patch.object(w,'confirm') as ask, patch.object(w,'task') as run:
 for key in ('window','start','apps'):
  w.action(key)
  w.restart_in_mode(key)
 assert ask.call_count==6 and all(tr('Experimentales') in args.args[1] for args in ask.call_args_list)
 run.assert_not_called()
 w.lab_observed_engine='1111'
 assert not w.inactive_fixes_warning()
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
  hint=next(v for v in descendants(dialog.get_content()) if isinstance(v,Gtk.Label) and v.get_text()==w.fullscreen_hint())
  assert hint.get_visible()==(index==1)
  next(v for v in descendants(dialog.get_content()) if isinstance(v,Gtk.Button) and v.get_label()==tr('Reiniciar')).emit('clicked')
  restart.assert_called_with(key)
 assert restart.call_count==3
 with patch.object(w,'lab_observed_engine','1111'), patch.object(w,'toast') as warn:
  dialog=w.restart_dialog()
  w.lab_observed_engine='original'
  next(v for v in descendants(dialog.get_content()) if isinstance(v,Gtk.Button) and v.get_label()==tr('Reiniciar')).emit('clicked')
  warn.assert_called_once()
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
# A mismatch still permits a safe disconnect, never a successful access indicator.
mismatch=dict(kind='owned',mode_mismatch=True,readonly=False,folders=['Desktop'],available=True,trusted=True)
w.paint_reverse(mismatch)
assert w.rev_connect.get_sensitive() and w.rev_connect.get_active()
assert not w.rev_open.get_sensitive() and not w.rev_diag.get_sensitive()
with patch.object(w.reverse,'status',return_value=mismatch), patch.object(w,'report') as warn, \
     patch.object(Gio.AppInfo,'launch_default_for_uri') as launch:
 w.reverse_open()
 warn.assert_called_once()
 launch.assert_not_called()
dlg=w.assistant_dialog(dict(mismatch,dependencies=True,target='mounted',trust='registered',
                            guest='running',ssh='unchecked',forward='off'))
actions=[v.get_label() for v in descendants(dlg.get_content()) if isinstance(v,Gtk.Button)]
assert tr('Desconectar') in actions and tr('Comprobar carpetas') not in actions
dlg.destroy()
w.paint_reverse(off)
with patch.object(m,'api',side_effect=TimeoutError()):
 data=m.compatibility()
 assert data['integration']==tr('Sin comprobar')
 dialog=w.compatibility_dialog(data)
 labels={v.get_title() for v in descendants(dialog.get_content()) if isinstance(v,Adw.ActionRow)}
 assert {'WSM GNOME Manager','WSM Linux-port','Reims vGPU','QEMU','Linux','GTK','Libadwaita',tr('Integración'),tr('Consultas confirmadas')}<=labels
 dialog.destroy()
# Check actionable assistant states without accessing a real guest.
for target,kind,ssh,expected in [('ready','off','verified',True),('foreign','foreign','unchecked',False),
                                ('mounted','owned','verified',False),('occupied','off','verified',False)]:
 dlg=w.assistant_dialog(dict(dependencies=True,kind=kind,target=target,trust='registered',
                             guest='running',ssh=ssh,forward='off'))
 labels=[v.get_label() for v in descendants(dlg.get_content()) if isinstance(v,Gtk.Button)]
 assert (tr('Conectar en solo lectura') in labels)==expected
 assert (tr('Comprobar carpetas') in labels)==(kind=='owned')
 if kind in ('foreign','owned'):
  detail = ('Montaje ajeno en ~/Mac. No se modificará desde el gestor.' if kind=='foreign'
            else 'Comprueba SFTP y los permisos de las carpetas seleccionadas.')
  assert any(isinstance(v,Adw.ActionRow) and v.get_subtitle()==tr(detail) for v in descendants(dlg.get_content()))
  if m.idioma.active=='en':
   assert tr(detail)!=detail
 dlg.destroy()
from gestor import Adw
clamps=[v for v in descendants(w.stack) if isinstance(v,Adw.Clamp)]
assert any(c.get_maximum_size()==1480 for c in clamps)
assert any(c.get_maximum_size()==940 for c in clamps)
import idioma
assert w.language.get_selected()==idioma.codes.index(idioma.choice)
w.listapps()
assert not w.services.get_active()
# The switch is adjacent to its label in a compact non-expanding group.
services_group=w.services.get_parent()
assert isinstance(services_group,Gtk.Box)
assert isinstance(w.services.get_next_sibling(),Gtk.Label)
assert not services_group.get_hexpand()
assert isinstance(services_group.get_parent().get_parent(),Gtk.FlowBox)
assert w.all_filter.get_parent()==w.favorites_filter.get_parent()
w.services.set_active(True)
w.services.set_active(False)
for key in list(w.cards)[:1]:
 w.launches[key]="Prueba"
 w.paint_launch(key)
 assert w.cards[key][1].get_spinning()
 w.launches.clear()
 w.paint_launch(key)
 assert not w.cards[key][1].get_spinning()
# Never write or load the real profile's Lab06 choices during the installer smoke test.
with TemporaryDirectory() as temp, patch.object(w,'desktop_prefs',DesktopPreferences(dict(root='test'),Path(temp))), \
     patch.object(w,'desktop_settings',{}), patch.object(w,'lab_saved',None), patch.object(w,'lab_draft',None):
 w.lab_info=None
 w.paint_lab()
 panel=w.stack.get_child_by_name(tr("Experimentales"))
 assert panel is not None
 switches=[v for v in descendants(w.lab_choices) if isinstance(v,Gtk.Switch)]
 assert set(switches)==set(w.lab_switches) and all(v.is_ancestor(panel) for v in switches)
 assert len(switches)==4 and not any(v.get_active() for v in switches)
 assert not any(sw.get_sensitive() and sw.get_active() for sw in switches)
 assert w.lab_choices.get_visible() and not any(sw.get_sensitive() for sw in switches)
 w.lab_info=dict(engine='off',guest='off',compatible=True,built=False,backup=None,problem='')
 w.paint_lab()
 assert w.lab_go.get_label()==tr('Preparar motor') and not w.lab_back.get_visible()
 assert 'Lab06' in w.lab_details.get_subtitle() and 'Lab06' in w.lab_next.get_text()
 w.lab_info.update(built=True,backup=False)
 w.paint_lab()
 assert w.lab_go.get_label()==tr('Ir a Copias') and not any(sw.get_sensitive() for sw in switches)
 w.lab_info.update(backup=True)
 w.paint_lab()
 assert w.lab_choices.get_visible() and not w.lab_go.get_sensitive()
 assert all(sw.get_sensitive() for sw in switches)
 # A manager opened during an existing session may first see it in Overview.
 # Only Lab06 can seed a fresh draft, and no probe can write preferences.
 with patch.object(w.desktop_prefs,'save') as save,patch.object(w,'task') as run:
  w.paint_lab_summary('Lab05:111')
  assert w.lab_draft is None
  w.paint_lab_summary('1111')
  assert w.lab_observed_engine=='1111' and w.lab_draft=='1111'
  w.paint_lab_summary(None)
  assert w.lab_observed_engine=='unknown'
  w.paint_lab()
  assert w.lab_bits()=='1111' and not w.lab_remember.get_active()
  for sw in switches:sw.set_active(False)
  w.paint_lab_summary('1111')
  w.paint_lab()
  assert w.lab_bits()=='0000' and not w.lab_go.get_sensitive()
  save.assert_not_called()
  run.assert_not_called()
 w.lab_switches[2].set_active(True)
 assert w.lab_go.get_sensitive() and w.lab_bits()=='0010'
 w.lab_switches[0].set_active(True)
 assert w.lab_bits()=='1010'
 with patch.object(w,'confirm') as ask,patch.object(w,'task') as run:
  w.lab_click()
  ask.assert_called_once()
  assert 'Lab06' in ask.call_args.args[1] and 'macOS' in ask.call_args.args[1]
  w.lab_switches[2].set_active(False)
  w.lab_click()
  assert ask.call_count==2 and 'Lab06' in ask.call_args.args[1] and 'macOS' not in ask.call_args.args[1]
  assert w.lab_remove.get_visible()
  w.lab_do('trash')
  assert all(build in ask.call_args.args[1] for build in ('Lab02','Lab03','Lab04','Lab05','Lab06'))
  run.assert_not_called()
 assert not w.lab_remember.get_active() and w.lab_remember.get_sensitive()
 assert w.desktop_prefs.revision() is None
 w.lab_switches[2].set_active(True)
 w.lab_switches[3].set_active(True)
 assert w.lab_bits()=='1011'
 with patch.object(w,'task') as run,patch.object(w,'confirm') as ask:
  w.lab_remember.set_active(True)
  assert w.desktop_prefs.load()['lab06_selection']=='1011'
  assert w.lab_reminder.get_visible()
  w.lab_switches[1].set_active(True)
  assert w.desktop_prefs.load()['lab06_selection']=='1111'
  w.lab_switches[1].set_active(False)
  w.lab_click()
  assert tr('Fondo') in ask.call_args.args[1] and 'Lab06' in ask.call_args.args[1]
  run.assert_not_called()
 w.lab_info.update(engine='1011',guest='off')
 w.paint_lab()
 assert not w.lab_reminder.get_visible()
 assert tr('Pantalla completa') in w.lab_next.get_text()
 assert tr('Fondo') in w.lab_summary.get_label()
 w.lab_info.update(guest='ready')
 w.paint_lab()
 assert w.lab_go.get_label()==tr('Comprobar ventanas')
 assert 'Finder' in w.lab_next.get_text()
 w.lab_info.update(engine='10',guest='off')
 w.paint_lab()
 assert w.lab_back.get_visible() and not w.lab_go.get_visible() and w.lab_bits()=='1000'
 assert 'Lab02' in w.lab_details.get_subtitle()
 for build in ('Lab03','Lab04','Lab05'):
  w.lab_info.update(engine=build+':101',guest='off')
  w.paint_lab()
  assert w.lab_back.get_visible() and not w.lab_go.get_visible() and w.lab_bits()=='1010'
  assert build in w.lab_summary.get_text() and build in w.lab_details.get_subtitle()
  assert 'Lab06' in w.lab_results.get_title() and not w.lab_remove.get_visible()
  w.lab_info.update(guest='ready')
  w.paint_lab()
  assert w.lab_go.get_label()==tr('Ir a Resumen') and not w.lab_back.get_visible()
  assert not any(item.get_visible() for item in w.lab_save)
  assert not any(sw.get_sensitive() for sw in switches)
 w.lab_info.update(engine='0110',guest='off')
 w.paint_lab()
 assert 'Lab06' in w.lab_details.get_subtitle() and 'Lab06' in w.lab_summary.get_text()
 assert w.lab_summary.get_visible() and 'RFB' in w.lab_summary.get_text()
 assert w.lab_back.get_visible() and w.lab_choices.get_visible()
 assert w.lab_bits()=='0110' and not any(sw.get_sensitive() for sw in switches)
 assert 'Finder' in w.lab_summary.get_text()
 assert tr('Fondo') in w.lab_remember_row.get_subtitle() and w.lab_draft=='1011'
 w.lab_info.update(guest='ready')
 w.paint_lab()
 assert w.lab_go.get_label()==tr('Comprobar ventanas') and not w.lab_back.get_visible()
 assert all(item.get_visible() for item in w.lab_save)
 w.lab_info.update(engine='off',guest='off')
 w.paint_lab()
 assert w.lab_bits()=='1011' and w.lab_go.get_sensitive() and w.lab_reminder.get_visible()
 assert w.desktop_prefs.load()['lab06_selection']=='1011'
 with patch.object(w,'report') as warn,patch.object(w.desktop_prefs,'save',side_effect=RuntimeError('test')):
  w.lab_switches[0].set_active(False)
  warn.assert_called_once()
  assert w.lab_bits()=='1011'
 w.lab_remember.set_active(False)
 assert w.desktop_prefs.load()['lab06_selection'] is None
 assert w.lab_reminder.get_visible()
 assert w.lab_bits()=='1011'
 w.lab_switches[1].set_active(True)
 # Changing guest state, losing a probe, and waiting for preflight must not
 # reset this session's selection or start the service.
 with patch.object(w.desktop_prefs,'save') as save,patch.object(w,'task') as run:
  for engine,guest,problem in (('1111','ready',''),('1111','off',''),('unknown','unknown',''),
                               ('off','off','busy'),('original','off',''),('off','off','')):
   w.lab_info.update(engine=engine,guest=guest,problem=problem)
   w.paint_lab()
   assert w.lab_bits()=='1111' and w.lab_draft=='1111'
   assert all(sw.get_sensitive()==(engine=='off' and not problem) for sw in switches)
   assert not w.lab_remember.get_active()
  save.assert_not_called()
  run.assert_not_called()
 assert w.lab_go.get_sensitive() and w.lab_reminder.get_visible()
 # Remember the confirmed running Lab06 combination even after startup.
 w.lab_info.update(engine='1111',guest='ready')
 w.paint_lab()
 assert w.lab_remember.get_sensitive()
 with patch.object(w,'task') as run:
  w.lab_remember.set_active(True)
  assert w.desktop_prefs.load()['lab06_selection']=='1111'
  with patch.object(w,'report') as warn,patch.object(w.desktop_prefs,'save',side_effect=RuntimeError('test')) as save:
   w.lab_remember.set_active(False)
   warn.assert_called_once()
   save.assert_called_once()
   assert w.lab_remember.get_active() and w.lab_draft=='1111'
  run.assert_not_called()
 w.lab_info.update(engine='off',guest='off')
 w.paint_lab()
 assert w.lab_bits()=='1111' and w.lab_remember.get_active()
 w.lab_remember.set_active(False)
 assert w.lab_draft=='1111' and w.desktop_prefs.load()['lab06_selection'] is None
 w.lab_info.update(engine='unknown',problem='/home/private/example')
 w.paint_lab()
 with patch.object(w,'get_clipboard') as clip:
  w.copy_lab()
  assert 'private' not in clip.return_value.set.call_args.args[0]
 w.lab_switches[0].set_active(False)
 w.lab_info=None
 w.paint_lab()
if w.stack.get_pages().get_n_items()!=7:raise RuntimeError('No se pudieron crear las siete páginas')
for i in range(7):w.stack.set_visible_child(w.stack.get_pages().get_item(i).get_child())
w.result("Configuración","Ajustes guardados",None)
w.result("Verificación",None,"Prueba de error\nDetalles de prueba")
w.result("Diagnosticando","Prueba de informe",None)
w.visual_report("",[dict(repo="WSM",branch="linux-port",state="same",detail="",local="abc",remote="abc",link="https://github.com")])
with patch.object(w,'get_clipboard') as clipboard:
 existing=Gtk.Window.list_toplevels()
 raw='\n'.join('[ok  ] '+name+' /home/synthetic/private' for name in
               ('KVM','Vulkan','udmabuf','reims-ctl','QEMU','OpenSSH','Display','PipeWire','Disk','macOS','Service'))
 raw+='\n[note] Clipboard This compositor has no data-control protocol: the clipboard goes through X11.'
 w.visual_report('',raw)
 diag=next(v for v in Gtk.Window.list_toplevels() if v not in existing and v.get_title()==tr('Diagnóstico de WSM'))
 next(v for v in descendants(diag.get_content()) if isinstance(v,Gtk.Button) and v.get_label()==tr('Copiar resumen')).emit('clicked')
 summary=clipboard.return_value.set.call_args.args[0]
 assert tr('Correctas: {ok} · Notas: {notes} · Por revisar: {other}').format(ok=11,notes=1,other=0) in summary and 'synthetic' not in summary
 exp=next(v for v in descendants(diag.get_content()) if isinstance(v,Gtk.Expander))
 assert not exp.get_expanded()
 exp.set_expanded(True)
 assert exp.get_child().get_text()==raw and 'X11' not in summary
late=[]
with patch('gestor.worker',side_effect=lambda fn,done:late.append(done)), patch.object(w,'report') as dialog:
 w.scan_apps()
 w.update_closed=True
 late[0](None,'late')
 assert not Window.poll(w) and not w.auto_scan() and not w.reverse_tick()
 dialog.assert_not_called()
 w.update_closed=False
# The prepared-version dialog is larger, does not actually restart in tests,
# and can reopen from the header after being dismissed.
ready=w.update_finished(newer,None)
assert w.update_restart_required and ready is w.ready_window
assert w.update_button.get_label()==tr('Reiniciar gestor')
assert not w.body.get_sensitive()
ready.close()
assert w.ready_window is None
w.check_updates()
assert w.ready_window is not None
restart=next(v for v in descendants(w.ready_window.get_content()) if isinstance(v,Gtk.Button) and v.get_label()==tr('Reiniciar gestor'))
with patch('gestor.os.access',return_value=False), patch('gestor.subprocess.Popen') as spawn, \
     patch.object(app,'quit') as quit_app, patch.object(w,'toast') as warning:
 restart.emit('clicked')
 spawn.assert_not_called()
 quit_app.assert_not_called()
 warning.assert_called_once()
 assert w.ready_window is None
for win in list(app.get_windows()):
 if win != w:win.destroy()
w.release_catalog()
assert w.update_closed and w.app_index is None and not w.icons
assert not w.quick.get_first_child() and not w.applist.get_first_child()
w.listapps()
assert w.app_index is None
w.destroy()
print('Comprobación de las siete pestañas superada.')

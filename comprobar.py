from gestor import Adw,Gtk,Window,DesktopAppInfo,m,Gio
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
assert w.rev_connect.get_sensitive() and not w.rev_open.get_sensitive()
assert w.rev_mode.get_sensitive()
w.paint_reverse(dict(kind='owned',readonly=True,folders=['Desktop'],available=True,trusted=True))
assert w.rev_open.get_sensitive() and w.rev_diag.get_sensitive()
assert w.rev_checks['Desktop'].get_active() and not w.rev_checks['Music'].get_active()
assert not w.rev_mode.get_sensitive()
w.paint_reverse(dict(kind='foreign',readonly=None,folders=[],available=True,trusted=True))
assert not w.rev_connect.get_sensitive() and not w.rev_open.get_sensitive()
# The help is a native window and displays both connected and offline states.
original_status=w.reverse.status
for kind in ('owned','off','foreign'):
 w.reverse.status=lambda: dict(kind=kind,readonly=True,folders=['Desktop'],available=True,trusted=True)
 help_win=w.reverse_help()
 assert isinstance(help_win,Adw.Window)
 assert help_win.get_content().get_first_child() is not None
 help_win.destroy()
w.reverse.status=original_status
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

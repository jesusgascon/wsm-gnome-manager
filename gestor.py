import os
if __name__ == '__main__':
    os.umask(0o077)

import idioma
from idioma import tr
import gi, threading, sys, time, subprocess
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Adw, Gtk, Gio, GLib
gi.require_version('Gdk', '4.0')
from gi.repository import Gdk, Pango, GObject
try:
    gi.require_version('GioUnix', '2.0')
    from gi.repository import GioUnix
    DesktopAppInfo = GioUnix.DesktopAppInfo
except (ValueError, ImportError):
    DesktopAppInfo = Gio.DesktopAppInfo
import motor as m
import experimentales as lab
from archivos import MacFiles, FOLDERS, MountBusy
from actualizaciones import ManagerUpdate, UpdateMonitor, REPO, VERSION, check_channel, version_key
from escritorio import (DesktopPreferences, PROFILES, resource_profiles, saved_resource_profile,
                        host_capacity, notification_command, sharing_check, UPDATE_INTERVALS,
                        resolution_choices, resolution_label, valid_resolution)
P = m.P

def box(vertical=True, space=12):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL, spacing=space)

def label(t, style='body'):
    a = Gtk.Label(label=t, xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, selectable=True)
    a.add_css_class(style)
    return a

def button(t, fn, style=''):
    b = Gtk.Button(label=t, valign=Gtk.Align.CENTER)
    if style:
        b.add_css_class(style)
    b.connect('clicked', lambda *_: fn())
    return b

def row(parent, title, sub='', widget=None):
    r = Adw.ActionRow(title=GLib.markup_escape_text(title), subtitle=GLib.markup_escape_text(sub))
    if widget:
        r.add_suffix(widget)
        if isinstance(widget, (Gtk.Switch, Gtk.DropDown)):
            widget.update_property([Gtk.AccessibleProperty.LABEL], [title])
        if isinstance(widget, Gtk.Switch):
            r.set_activatable_widget(widget)
        elif isinstance(widget, Gtk.Button) and widget.get_label():
            widget.update_property([Gtk.AccessibleProperty.LABEL], [widget.get_label() + ' · ' + title])
    parent.add(r)
    return r

def group(parent, t):
    g = Adw.PreferencesGroup(title=t)
    parent.append(g)
    return g

def worker(fn, done):

    def execute():
        try:
            value = fn()
            error = None
        except Exception as e:
            value = None
            error = e if isinstance(e, (MountBusy, m.ConfigurationIncomplete)) else (str(e) or type(e).__name__)
        def deliver():
            done(value, error)
            return GLib.SOURCE_REMOVE
        GLib.idle_add(deliver)
    threading.Thread(target=execute, daemon=True).start()

class Window(Adw.ApplicationWindow):

    def __init__(self, app):
        super().__init__(application=app, title=tr('Mantenimiento WSM'), default_width=1000, default_height=724)
        self.app_index = None
        self.icon_epoch = 0
        self.launches = {}
        self.task_token = None
        self.graphics_pending = False
        self.cards = {}
        self.icons = {}
        self.loading = False
        self.busy = False
        self.polling = False
        self.update_restart_required = False
        self.updater = ManagerUpdate(m.perfil)
        self.desktop_prefs = DesktopPreferences(m.perfil)
        self.desktop_settings = self.desktop_prefs.load()
        self.update_monitor = UpdateMonitor(self.desktop_settings['update_interval'], time.monotonic())
        self.update_wants_dialog = False
        self.update_closed = False
        self.update_interval_sync = False
        self.prepared_version = None
        self.ready_window = None
        self.profile_options = {}
        self.profile_sync = False
        self.resource_baseline = None
        self.cfg_generation = 0
        self.last_mode = 'window'
        self.connect('close-request', self.close_check)
        allbox = box(space=0)
        self.overlay = Adw.ToastOverlay()
        self.overlay.set_child(allbox)
        self.set_content(self.overlay)
        h = Adw.HeaderBar()
        self.window_title = Adw.WindowTitle(title=tr('Mantenimiento WSM'), subtitle=VERSION)
        h.set_title_widget(self.window_title)
        self.update_button = button(tr('Actualizar'), self.check_updates)
        self.refresh_button = Gtk.Button(icon_name='view-refresh-symbolic', tooltip_text=tr('Refrescar datos'))
        self.refresh_button.update_property([Gtk.AccessibleProperty.LABEL], [tr('Refrescar datos')])
        self.refresh_button.connect('clicked', lambda *_: self.refresh())
        h.pack_end(self.update_button)
        h.pack_end(self.refresh_button)
        allbox.append(h)
        self.build_progress_panel(allbox)
        self.notice = label('', 'caption')
        self.notice.set_lines(2)
        self.notice.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self.notice.bind_property('label', self.notice, 'tooltip-text', GObject.BindingFlags.SYNC_CREATE)
        self.notice.set_halign(Gtk.Align.CENTER)
        for side in ('start', 'end', 'top', 'bottom'):
            getattr(self.notice, 'set_margin_' + side)(8)
        self.notice.set_visible(False)
        self.notice.connect('notify::label', lambda widget, _: widget.set_visible(bool(widget.get_label())))
        allbox.append(self.notice)
        body = box(False, 0)
        allbox.append(body)
        self.body = body
        self.stack = Gtk.Stack(hexpand=True, vexpand=True, transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.nav_rows = {}
        self.nav = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE, width_request=190)
        self.nav.add_css_class('navigation-sidebar')
        self.nav.connect('row-selected', self.nav_selected)
        self.stack.connect('notify::visible-child-name', self.nav_sync)
        side = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                                  vscrollbar_policy=Gtk.PolicyType.AUTOMATIC)
        side.set_child(self.nav)
        body.append(side)
        divider = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        body.append(divider)
        body.append(self.stack)
        self.sections = Gtk.MenuButton(icon_name='sidebar-show-symbolic', visible=False,
                                      tooltip_text=tr('Secciones'))
        self.sections.update_property([Gtk.AccessibleProperty.LABEL], [tr('Secciones')])
        h.pack_start(self.sections)
        self.nav_group(tr('Máquina virtual'))
        home = self.page(tr('Resumen'), icon='computer-symbolic')
        head = box(False, 18)
        home.append(head)
        head.append(Gtk.Image.new_from_file(str(P(__file__).with_name('docs') / 'gestor.png')))
        head.get_first_child().set_pixel_size(72)
        title = box(space=3)
        head.append(title)
        title.append(label('macOS', 'title-1'))
        self.state = label(tr('Consultando…'))
        title.append(self.state)
        launch_section = box(space=8)
        launch_section.append(label(tr('Modo de arranque'), 'heading'))
        actions = box(False, 8)
        launch_section.append(actions)
        home.append(launch_section)
        self.mode_buttons = {}
        self.mode_epoch = 0
        for t, key in [(tr('En ventana'), 'window'), (tr('Pantalla completa'), 'start'), (tr('Modo apps'), 'apps')]:
            control = button(t, lambda k=key: self.action(k))
            actions.append(control)
            self.mode_buttons[key] = (control, t)

        power = box(False, 8)
        power.set_hexpand(True)
        power.set_halign(Gtk.Align.END)
        head.append(power)
        self.restart_button = button(tr('Reiniciar…'), self.restart_dialog, 'flat')
        self.restart_button.set_sensitive(False)
        self.restart_button.set_tooltip_text(tr('Requiere que WSM confirme que macOS está en marcha.'))
        self.stop_button = button(tr('Apagar'), lambda: self.action('stop'), 'destructive-action')
        for control, icon in ((self.restart_button, 'view-refresh-symbolic'),
                              (self.stop_button, 'system-shutdown-symbolic')):
            content = Adw.ButtonContent(icon_name=icon, label=control.get_label())
            control.set_child(content)
            power.append(control)
        self.gpu_warning = label(tr('No cierres el escritorio GPU con la X. Puede cortar la alimentación de la máquina. Apaga desde macOS o el gestor.'), 'warning')
        self.gpu_warning.set_visible(False)
        launch_section.append(self.gpu_warning)
        self.mode_buttons['start'][0].set_tooltip_text(self.fullscreen_hint())
        self.quick_buttons = {}
        self.quick = box(space=8)
        home.append(self.quick)
        g = group(home, tr('Máquina virtual'))
        self.cpuclock = None
        self.vm = row(g, tr('Procesadores y memoria'))
        self.gpu = row(g, tr('Gráficos y pantalla'))
        self.usage = row(g, tr('Proceso QEMU'))
        g = group(home, tr('Equipo anfitrión'))
        self.mem = row(g, tr('Memoria disponible'))
        self.disk = row(g, tr('Disco de macOS'))
        self.bars = []
        for item in (self.usage, self.mem, self.disk):
            bar = Gtk.ProgressBar(width_request=112, valign=Gtk.Align.CENTER)
            item.add_suffix(bar)
            self.bars.append(bar)
        self.back_rows = []
        self.active_location(home)
        apps = self.page(tr('Aplicaciones'), wide=True, icon='view-app-grid-symbolic')
        apps.append(label(tr('Aplicaciones de Mac'), 'title-1'))
        self.search = Gtk.SearchEntry(placeholder_text=tr('Buscar por nombre, carpeta o identificador'))
        apps.append(self.search)
        self.search.update_property([Gtk.AccessibleProperty.LABEL], [tr('Buscar por nombre, carpeta o identificador')])
        self.search.connect('search-changed', self.filter_apps)
        apps.append(label(tr('«Añadir» registra una app de macOS en WSM y puede crear un acceso en el escritorio.'), 'dim-label'))
        self.found = m.cached_apps()
        self.scanning = False
        self.nextscan = 0
        self.services = Gtk.Switch(active=False, valign=Gtk.Align.CENTER)
        controls = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=False,
                               min_children_per_line=1, max_children_per_line=2,
                               column_spacing=24, row_spacing=8, halign=Gtk.Align.START)
        services_controls = box(False, 8)
        caption = label(tr('Mostrar servicios del sistema'))
        self.services.set_tooltip_text(tr('Mostrar servicios del sistema'))
        caption.set_mnemonic_widget(self.services)
        services_controls.append(self.services)
        services_controls.append(caption)
        controls.append(services_controls)
        apps.append(controls)
        self.services.connect('notify::active', lambda *_: self.listapps(reuse=True))
        self.explore = button(tr('Actualizar catálogo'), self.scan_apps)
        catalog_header = box(False, 10)
        apps.insert_child_after(catalog_header, apps.get_first_child())
        self.scanlabel = label(tr('Última lista guardada') if self.found else tr('Catálogo básico de WSM'), 'dim-label')
        self.scanlabel.set_hexpand(True)
        catalog_header.append(self.scanlabel)
        catalog_header.append(self.explore)
        filters=box(False,12)
        self.all_filter=Gtk.CheckButton(label=tr('Todas'),valign=Gtk.Align.CENTER)
        self.favorites_filter=Gtk.CheckButton(label=tr('Solo favoritas'),valign=Gtk.Align.CENTER)
        self.favorites_filter.set_group(self.all_filter)
        self.all_filter.set_active(True)
        self.all_filter.set_tooltip_text(tr('Mostrar todas las aplicaciones del catálogo.'))
        self.favorites_filter.set_tooltip_text(tr('Mostrar únicamente las aplicaciones marcadas como favoritas.'))
        filters.append(self.all_filter)
        filters.append(self.favorites_filter)
        controls.insert(filters, 0)
        self.applist = box()
        apps.append(self.applist)
        self.favorites_filter.connect('toggled', lambda *_: self.listapps(reuse=True))
        self.nav_group(tr('Administración'))
        prefs = self.page(tr('Configuración'), icon='preferences-system-symbolic')
        resources = box(space=14)
        prefs.append(resources)
        lang_group=group(prefs,tr('Idioma del gestor'))
        options=[tr('Idioma del sistema')+' ('+{'es':'Español','en':'English'}[idioma.detect(os.environ)]+')','Español','English']
        self.language=Gtk.DropDown.new_from_strings(options)
        self.language.update_property([Gtk.AccessibleProperty.LABEL], [tr('Idioma del gestor')])
        self.language.set_selected(idioma.codes.index(idioma.choice))
        lang_group.add(self.language)
        def select_language(widget,*args):
            try:
                idioma.save(idioma.codes[widget.get_selected()])
            except OSError as e:
                self.report('Error',e)
                return
            self.toast(tr('Se aplicará al volver a abrir el gestor.'))
        self.language.connect('notify::selected',select_language)
        desktop = group(prefs, tr('Experiencia de escritorio'))
        self.notification_switch = Gtk.Switch(active=self.desktop_settings['notifications'], valign=Gtk.Align.CENTER)
        notifications_detail = (tr('Avisos de operaciones importantes; sin rutas ni nombres de archivos.')
                                if m.shutil.which('notify-send') else
                                tr('Para recibir avisos del sistema instala libnotify-bin.'))
        row(desktop, tr('Notificaciones de GNOME'), notifications_detail, self.notification_switch)
        self.notification_sync = False
        self.notification_switch.connect('state-set', self.change_notifications)
        row(desktop, tr('Notificación de prueba'), tr('Comprueba los avisos sin crear copias ni cambiar archivos.'),
            button(tr('Enviar prueba'), self.test_notification))
        row(desktop, tr('Asistente de archivos compartidos'), tr('Comprueba la conexión y propone acciones seguras.'),
            button(tr('Abrir asistente'), self.open_assistant))
        updates = group(prefs,tr('Actualizaciones del gestor'))
        intervals = [tr('Desactivada'), tr('Cada 30 minutos'), tr('Cada hora'), tr('Cada 6 horas'), tr('Cada 24 horas')]
        self.update_interval = Gtk.DropDown.new_from_strings(intervals)
        self.update_interval.set_valign(Gtk.Align.CENTER)
        self.update_interval.set_selected(UPDATE_INTERVALS.index(self.desktop_settings['update_interval']))
        row(updates,tr('Comprobación automática'),tr('Solo busca versiones mientras el gestor está abierto. No instala nada.'),self.update_interval)
        self.update_interval.connect('notify::selected',self.change_update_interval)
        self.update_status_row = row(updates,tr('Estado del canal estable'),tr('Todavía no se ha consultado GitHub.'),button(tr('Comprobar'),self.check_updates))
        self.usb_box = box()
        prefs.append(self.usb_box)
        self.show_usb(None)
        self.share_controls(prefs)
        self.reverse_controls(prefs)
        resources.append(label(tr('Recursos de macOS'), 'title-1'))
        g = group(resources, tr('Se aplican en el siguiente arranque'))
        self.resource_service = button(tr('Abrir servicio WSM'), self.open_resource_service)
        self.resource_state = row(g, tr('Estado de los recursos'), tr('Consultando WSM…'), self.resource_service)
        self.resource_service.bind_property('sensitive', self.resource_service, 'visible', GObject.BindingFlags.SYNC_CREATE)
        self.profile_choice = Gtk.DropDown.new_from_strings([tr('Personalizado'), tr('Ahorro'), tr('Equilibrado'), tr('Máximo')])
        self.profile_choice.set_valign(Gtk.Align.CENTER)
        self.profile_choice.update_property([Gtk.AccessibleProperty.LABEL], [tr('Perfil de rendimiento')])
        self.profile_choice.set_sensitive(False)
        self.profile_row = row(g, tr('Perfil de rendimiento'), tr('Lee los ajustes de WSM para calcular recomendaciones.'), self.profile_choice)
        self.cpu = Gtk.SpinButton.new_with_range(2, 8, 1)
        self.ram = Gtk.SpinButton.new_with_range(4, 30, 0.25)
        self.ram.set_digits(2)  # 256 MiB is exactly 0.25 GiB.
        # Until WSM replies, do not suggest that the first entry is the current mode.
        self.sizes = []
        self.res = Gtk.DropDown.new_from_strings([])
        for name, w in [(tr('CPU virtuales'), self.cpu), (tr('Memoria en GiB'), self.ram), (tr('Resolución de arranque'), self.res)]:
            w.set_valign(Gtk.Align.CENTER)
            w.update_property([Gtk.AccessibleProperty.LABEL], [name])
            resource_row = row(g, name, '', w)
            if w is self.ram:
                self.ram_row = resource_row
        self.profile_choice.connect('notify::selected', self.apply_profile)
        self.cpu.connect('value-changed', self.custom_profile)
        self.ram.connect('value-changed', self.custom_profile)
        self.save = button(tr('Guardar cambios'), self.savecfg, 'suggested-action')
        self.res.connect('notify::selected', self.update_resource_save)
        save_bar = box(False, 8)
        save_bar.set_halign(Gtk.Align.END)
        save_bar.append(button(tr('Leer ajustes guardados'), self.reload_resources))
        save_bar.append(self.save)
        resources.append(save_bar)
        resources.append(label(tr('Los perfiles usan la memoria total. Comprueba la memoria disponible en Resumen antes de arrancar.'), 'dim-label'))
        self.display_test = button(tr('Seleccionar 1080p'), lambda: self.res.set_selected(self.sizes.index('1920x1080')))
        self.res.bind_property('sensitive', self.display_test, 'sensitive', GObject.BindingFlags.SYNC_CREATE)
        display_help = group(resources, tr('Modo apps'))
        row(display_help, tr('Ventanas negras, en blanco o recortadas'),
            tr('Anota la resolución anterior. Prueba 1080p, guarda los cambios y apaga macOS por completo antes de volver a abrirlo.'),
            self.display_test)
        self.window_help_row(display_help)
        self.remember_button = button(tr('Confirmar imagen'), self.remember_resolution)
        self.working_row = row(display_help, tr('Última resolución que confirmaste'),
                               self.working_resolution(), self.remember_button)
        self.disable_resources()
        b = self.page(tr('Copias'), icon='document-save-symbolic')
        b.append(label(tr('Copias de seguridad'), 'title-1'))
        b.append(label(tr('Cierra WSM antes de copiar o restaurar. No abras aplicaciones de Mac durante la operación. Las copias contienen la máquina, sin la configuración global de WSM.')))
        self.active_location(b, backups=True)
        self.copyname = Gtk.Entry(placeholder_text=tr('Nombre opcional, por ejemplo, Antes de actualizar'), max_length=40)
        self.copyname.update_property([Gtk.AccessibleProperty.LABEL], [tr('Nombre de la copia (opcional)')])
        namebox = box(space=6)
        namebox.append(label(tr('Nombre de la copia (opcional)'), 'heading'))
        namebox.append(self.copyname)
        b.append(namebox)
        g = group(b, '')
        row(g, tr('Crear copia verificada'), tr('Conserva el disco disperso, firmware y configuración de la VM.'), button(tr('Crear'), self.newcopy))
        self.copy_empty_group = group(b, '')
        self.copy_details = button(tr('Ver motivos'), self.show_exclusions)
        self.copy_details.set_visible(False)
        self.copy_empty = row(self.copy_empty_group, tr('Consultando copias…'), widget=self.copy_details)
        self.copy_generation = 0
        self.selection_generation = 0
        self.rechecking_copy = None
        self.copy_controls = box(space=12)
        self.copy_controls.set_visible(False)
        b.append(self.copy_controls)
        self.pick = Gtk.DropDown()
        self.pick.update_property([Gtk.AccessibleProperty.LABEL], [tr('Copia seleccionada')])
        # Keep the distinguishing timestamp and the full accessible string.
        # A long filename must not set the minimum width of the whole window.
        names = Gtk.SignalListItemFactory()
        def bind_name(_, item):
            name = item.get_item().get_string()
            item.get_child().set_label(name)
            item.get_child().set_tooltip_text(name)
        names.connect('setup', lambda _, item: item.set_child(Gtk.Label(
            xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=32)))
        names.connect('bind', bind_name)
        self.pick.set_factory(names)
        self.copy_controls.append(self.pick)
        self.copyinfo = row(group(self.copy_controls, tr('Copia seleccionada')), tr('Sin copias disponibles'))
        self.copyinfo.set_subtitle_lines(1)
        self.copy_path_button = Gtk.Button(icon_name='edit-copy-symbolic', valign=Gtk.Align.CENTER)
        self.copy_path_button.add_css_class('flat')
        self.copy_path_button.set_tooltip_text(tr('Copiar ruta'))
        self.copyinfo.add_suffix(self.copy_path_button)
        self.copy_folder_button = Gtk.Button(icon_name='folder-open-symbolic', valign=Gtk.Align.CENTER)
        self.copy_folder_button.add_css_class('flat')
        self.copy_folder_button.set_tooltip_text(tr('Abrir carpeta'))
        self.copyinfo.add_suffix(self.copy_folder_button)
        self.copyinfo.set_activatable_widget(self.copy_folder_button)

        def selected_path(_, action):
            index = self.pick.get_selected()
            if index < len(self.copies):
                action(self.copies[index])
        self.copy_path_button.connect('clicked', lambda btn: selected_path(btn, self.copy_location))
        self.copy_folder_button.connect('clicked', lambda btn: selected_path(btn, self.openpath))
        self.copies = []
        bar = box(False)
        bar.set_halign(Gtk.Align.END)
        self.copy_controls.append(bar)
        self.verify_button = button(tr('Verificar'), lambda: self.copyaction(False))
        self.restore_button = button(tr('Restaurar…'), lambda: self.copyaction(True), 'destructive-action')
        self.delete_button = button(tr('Eliminar…'), self.delete_copy, 'destructive-action')
        bar.append(self.verify_button)
        bar.append(self.restore_button)
        bar.append(self.delete_button)
        self.copy_controls.append(label(tr('Para eliminar una copia debe quedar otra verificada. Apaga macOS y WSM antes de continuar.'), 'dim-label'))
        self.copy_controls.append(label(tr('Al restaurar se conserva la máquina sustituida en una copia Anterior. La copia elegida no se elimina y la ubicación activa no cambia.'), 'dim-label'))
        storage = group(b, tr('Mantenimiento del disco'))
        self.compact_button = button(tr('Analizar disco'), self.analyze_disk)
        row(storage, tr('Compactar disco QCOW2'),
            tr('Recupera espacio físico sin reducir la capacidad de macOS. Requiere una copia verificada y WSM cerrado.'),
            self.compact_button)
        self.disk_hint = label('', 'dim-label')
        b.append(self.disk_hint)

        self.selected_copy = None
        self.updating_copies = False
        self.pick.connect('notify::selected', self.selection)
        self.selection()
        self.nav_group(tr('Soporte'))
        t = self.page(tr('Herramientas'), icon='applications-system-symbolic')
        t.append(label(tr('Herramientas'), 'title-1'))
        g = group(t, tr('WSM · Gestor local')+' '+VERSION)
        install = row(g, tr('Carpeta de WSM'), str(m.root), button(tr('Abrir carpeta'), lambda: self.openpath(m.root)))
        install.set_subtitle_lines(1)
        install.set_tooltip_text(str(m.root))
        row(g, tr('Compatibilidad'), tr('Consulta las versiones locales y las respuestas de la API de WSM.'),
            button(tr('Comprobar'), self.check_compatibility))
        row(g, tr('Actualizaciones del gestor'), tr('Comprueba versiones, instala y vuelve a una versión anterior.'), button(tr('Abrir'), self.check_updates))
        row(g, tr('Revisar accesos retirados'), tr('Retira de macOS Apps y del escritorio los accesos pendientes de versiones anteriores.'), button(tr('Sincronizar'), self.sync_removed))
        for name, desc, fn in [(tr('Biblioteca y ajustes'), tr('Abre el gestor original de WSM.'), lambda: self.action('ui')), (tr('Diagnóstico'), tr('Ejecuta wsm doctor.'), lambda: self.task(tr('Diagnosticando'), lambda: m.run(m.binario, 'doctor', ok=(0, 1)))), (tr('Registros'), tr('Abrir la carpeta logs en Archivos.'), lambda: self.openpath(m.root / 'logs')), (tr('Comparar versiones'), tr('Consulta GitHub sin instalar cambios.'), lambda: self.task(tr('Consultando GitHub'), m.updates)), (tr('WSM en el navegador'), tr('Abre la interfaz local de WSM si un diálogo aparece recortado.'), self.open_wsm_web)]:
            row(g, name, desc, button(tr('Abrir'), fn))
        self.build_help()
        self.build_experiments(home,head)
        self.adapt_navigation(side, divider, (head, actions, bar, save_bar, catalog_header))
        self.nav_sync()
        self.paint_update_status()
        self.refresh()
        GLib.timeout_add_seconds(5, self.poll)
        if not getattr(self, 'testing', False):
            self.stack.connect('notify::visible-child', self.auto_scan)
            self.stack.connect('notify::visible-child', self.read_share)
            GLib.timeout_add_seconds(5, self.auto_scan)
            GLib.timeout_add_seconds(8, self.reverse_tick)
            GLib.timeout_add_seconds(5, self.initial_update_check)
            GLib.timeout_add_seconds(30, self.auto_update_tick)

    def adapt_navigation(self, side, divider, rows):
        # Keep the original sidebar on libadwaita < 1.4.
        if not hasattr(Adw, 'Breakpoint'):
            return
        menu = Gtk.Popover()
        choices = box(space=2)
        menu.set_child(choices)
        self.sections.set_popover(menu)
        def select(name):
            menu.popdown()
            self.stack.set_visible_child_name(name)
        for name in self.nav_rows:
            choices.append(button(name, lambda key=name: select(key), 'flat'))
        self.set_size_request(480, 360)
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 860sp'))
        for widget, visible in ((side, False), (divider, False), (self.sections, True)):
            narrow.add_setter(widget, 'visible', visible)
        self.add_breakpoint(narrow)
        small = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 540sp'))
        # Only one breakpoint applies at a time.
        for widget, visible in ((side, False), (divider, False), (self.sections, True)):
            small.add_setter(widget, 'visible', visible)
        for widget in rows:
            small.add_setter(widget, 'orientation', Gtk.Orientation.VERTICAL)
        self.add_breakpoint(small)
        self.sections.connect('notify::visible', self.nav_sync)

    def check_compatibility(self):
        def done(data, err):
            if err:
                self.report('Error', err)
            else:
                self.compatibility_dialog(data)
        self.task(tr('Comprobando compatibilidad'), m.compatibility, check=False, finish=done)

    def compatibility_dialog(self, data):
        title = tr('Compatibilidad')
        win = Adw.Window(transient_for=self, modal=True, title=title, **self.dialog_size(580, 640))
        outer = box(space=0)
        win.set_content(outer)
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(title=title))
        outer.append(header)
        content = box(space=16)
        for edge in ('start', 'end', 'top', 'bottom'):
            getattr(content, 'set_margin_' + edge)(20)
        outer.append(Gtk.ScrolledWindow(child=content, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        status = group(content, tr('Servicio local'))
        row(status, tr('Integración'), data['integration'])
        row(status, tr('Consultas confirmadas'), data['api'])
        content.append(label(tr('Una respuesta de WSM no confirma el funcionamiento de macOS ni de los dispositivos USB.'), 'dim-label'))
        versions = group(content, tr('Componentes'))
        row(versions, 'WSM GNOME Manager', VERSION)
        for name, key in (('WSM Linux-port', 'wsm'), ('Reims vGPU', 'reims'), ('QEMU', 'qemu'), ('Linux', 'kernel')):
            row(versions, name, data[key])
        for lib, name in ((Gtk, 'GTK'), (Adw, 'Libadwaita')):
            row(versions, name, f'{lib.get_major_version()}.{lib.get_minor_version()}.{lib.get_micro_version()}')
        win.present()
        return win

    def build_experiments(self,home,head):
        page=self.page(tr('Experimentales'),icon='applications-engineering-symbolic')
        page.append(label(tr('Experimentales'),'title-1'))
        page.append(label(tr('Prueba cambios de ventanas y fondo con tu máquina real. El motor original se conserva.')))
        self.lab_summary=label('', 'accent')
        self.lab_summary.set_visible(False)
        home.insert_child_after(self.lab_summary,head)
        self.lab_saved=self.desktop_settings.get('lab06_selection')
        # None means no choice yet. An explicitly empty selection ('0000') counts.
        self.lab_draft=self.lab_saved
        self.lab_observed_engine='unknown'
        self.lab_reminder=box(False, 8)
        self.lab_reminder_text=label('')
        self.lab_reminder_text.set_hexpand(True)
        self.lab_reminder.append(self.lab_reminder_text)
        self.lab_reminder.append(button(tr('Revisar correcciones'),lambda:self.stack.set_visible_child_name(tr('Experimentales'))))
        self.lab_reminder.set_visible(False)
        home.insert_child_after(self.lab_reminder,self.lab_summary)
        self.lab_info=None
        self.lab_pending=False
        self.lab_error=False
        self.lab_epoch=0
        self.lab_message=label('')
        self.lab_message.set_visible(False)
        current=group(page,tr('Sesión actual'))
        self.lab_refresh=button(tr('Actualizar estado'),lambda:(self.lab_message.set_visible(False),self.read_lab()))
        self.lab_engine=row(current,tr('Motor activo'),tr('Consultando…'),self.lab_refresh)
        self.lab_details=Adw.ExpanderRow(title=tr('Requisitos y comprobaciones'))
        current.add(self.lab_details)
        self.lab_checks=[]
        for name in (tr('Compatibilidad con WSM'),tr('Motor experimental'),tr('Copia de seguridad')):
            check=Adw.ActionRow(title=name)
            self.lab_details.add_row(check)
            self.lab_checks.append(check)
        self.lab_choices=group(page,tr('Correcciones para la próxima sesión'))
        self.lab_switches=[]
        self.lab_syncing=False
        self.lab_editing=False
        for title,sub in (
            (tr('Ventanas negras o recortadas'),tr('Geometría dinámica. Mide la pantalla de macOS en vivo para ajustar la imagen y los clics al cambiar la resolución.')),
            (tr('Imagen que no se actualiza'),tr('Repintado RFB. Pide la imagen completa cuando cambia el tamaño de pantalla por RFB.')),
            (tr('Ventanas duplicadas de Finder'),tr('Intenta ocultar la imagen duplicada. Desde Lab04 también intenta recuperar el foco al cambiar de ventana. El primer clic puede servir solo para activarla.')),
            (tr('Conservar el fondo de macOS'),tr('Deja que macOS gestione tu fondo en todos los modos. Si ya está oscuro, elige una imagen en macOS después de activar esta opción.'))):
            sw=Gtk.Switch(valign=Gtk.Align.CENTER)
            row(self.lab_choices,title,sub,sw)
            sw.update_property([Gtk.AccessibleProperty.DESCRIPTION],[sub])
            self.lab_switches.append(sw)
        self.lab_remember=Gtk.Switch(valign=Gtk.Align.CENTER)
        self.lab_remember_row=row(group(page,''),tr('Recordar las correcciones seleccionadas'),'',self.lab_remember)
        self.lab_next=label('', 'heading')
        page.append(self.lab_next)
        self.lab_go=button(tr('Consultando…'),self.lab_click,'suggested-action')
        self.lab_go.set_halign(Gtk.Align.START)
        page.append(self.lab_go)
        page.append(self.lab_message)
        self.lab_back=button(tr('Desactivar y volver al original'),lambda:self.lab_do('stop'))
        self.lab_back.set_halign(Gtk.Align.START)
        page.append(self.lab_back)
        help_group=group(page,tr('Ayuda y resultados'))
        wallpaper=Adw.ExpanderRow(title=tr('Cómo probar el fondo de macOS'),
                                 subtitle=tr('Empieza en ventana o a pantalla completa con una imagen fija.'))
        help_group.add(wallpaper)
        for title,sub in (
            (tr('1. Elige un fondo'),tr('Comprueba que Fondo está activo. En macOS abre Ajustes del Sistema → Fondo de pantalla. Elige una imagen local y comprueba que siga visible después de unos 15 minutos.')),
            (tr('2. Cambia de modo'),tr('Guarda el trabajo y usa Reiniciar para pasar a Modo apps. Revisa los menús y las esquinas de Finder. Vuelve al escritorio y comprueba que sigue tu imagen.')),
            (tr('3. Tras apagar'),tr('Apagar también puede detener el servicio. Vuelve a activar las correcciones antes de arrancar. El motor original puede sustituir tu fondo.'))):
            wallpaper.add_row(Adw.ActionRow(title=title,subtitle=sub))
        guide=Adw.ExpanderRow(title=tr('Cómo probar con Finder'),subtitle=tr('Mantén la resolución habitual y cambia una sola opción por prueba.'))
        help_group.add(guide)
        for title,sub in (
            (tr('1. Compara con el original'),tr('Abre Finder y Calculadora. Guarda el trabajo, desconecta ~/Mac y apaga desde Resumen. Desactiva el arranque automático de WSM.')),
            (tr('2. Prepara una vez'),tr('Prepara el motor, selecciona una corrección y activa el servicio. Se verifica la copia más reciente. Espera la confirmación antes de abrir aplicaciones.')),
            (tr('3. Comprueba la imagen'),tr('Abre Modo apps desde Resumen. Vuelve aquí para confirmar el motor. Prueba la barra superior, los clics en los extremos, el arrastre y el redimensionado.')),
            (tr('Prueba opcional de geometría'),tr('Con Geometría activa, anota el ajuste de Pantallas de macOS. Compara los puntos y píxeles de Comprobar ventanas antes y después del cambio. Si la imagen se corta, vuelve al ajuste anterior solo si los clics coinciden.')),
            (tr('4. Busca imágenes duplicadas'),tr('Pulsa Ctrl+N en Finder. Separa las ventanas con Super y arrastre. Cambia de carpeta en la segunda y comprueba si también aparece dentro de la primera. Revisa los menús y los clics.')),
            (tr('5. Prueba el foco de Finder'),tr('Alterna entre las ventanas 2 → 1 → 2. Haz clic en una zona vacía y espera a que se active la ventana. Selecciona una carpeta y abre un menú. Si responde otra ventana, detén la prueba.')),
            (tr('6. Cambia de prueba'),tr('Guarda el trabajo, desconecta ~/Mac y apaga macOS desde Resumen. Desactiva el servicio experimental antes de elegir otra combinación. Cerrar el gestor no detiene el servicio.'))):
            guide.add_row(Adw.ActionRow(title=title,subtitle=sub))
        self.lab_results=Adw.ExpanderRow(title=tr('Último resultado por combinación de Lab06'))
        help_group.add(self.lab_results)
        self.lab_save=[]
        for ok,name in [(True,tr('Funciona')),(False,tr('Con fallos'))]:
            item=Adw.ActionRow(title=name)
            item.add_suffix(button(tr('Registrar'),lambda value=ok:self.lab_do('record',value)))
            self.lab_results.add_row(item)
            self.lab_save.append(item)
        row(help_group,tr('Diagnóstico sin datos personales'),tr('Solo versión, motor y estado de las comprobaciones.'),
            button(tr('Copiar'),self.copy_lab))
        self.lab_remove=row(help_group,tr('Retirar el motor experimental'),tr('Mueve solo el motor Lab06 a la papelera.'),
                            button(tr('Retirar…'),lambda:self.lab_do('trash')))
        for sw in [*self.lab_switches,self.lab_remember]:
            sw.connect('notify::active',self.lab_changed)
        self.paint_lab()
        if not getattr(self,'testing',False):
            self.stack.connect('notify::visible-child-name',lambda *_:self.lab_tick())
            GLib.timeout_add_seconds(8,self.lab_tick)
            self.lab_tick()

    def lab_tick(self):
        if self.update_closed or self.update_restart_required:
            return False
        if self.stack.get_visible_child_name() in (tr('Resumen'),tr('Experimentales')):
            self.read_lab()
        return True

    def read_lab(self):
        if self.lab_pending or self.busy or self.update_closed or self.update_restart_required:
            return
        summary=self.stack.get_visible_child_name()==tr('Resumen')
        self.lab_pending=True
        epoch=self.lab_epoch
        self.lab_refresh.set_sensitive(False)
        def done(info,err):
            self.lab_pending=False
            if self.update_closed or self.update_restart_required:
                return
            self.lab_refresh.set_sensitive(True)
            if epoch!=self.lab_epoch or self.busy:
                if not self.busy:
                    self.lab_tick()
                return
            if summary:
                self.paint_lab_summary(info)
                if self.stack.get_visible_child_name()==tr('Experimentales'):
                    self.read_lab()
                return
            self.lab_info=info
            if self.lab_error and not err:
                self.lab_message.set_visible(False)
            self.lab_error=bool(err)
            if err:
                self.lab_message.set_label(tr('No se pudo confirmar el estado. Pulsa Actualizar estado.'))
                self.lab_message.set_visible(True)
            self.paint_lab()
        worker(lambda:lab.active_engine(m) if summary else lab.inspect_session(m),done)

    def lab_bits(self):
        return ''.join(str(int(sw.get_active())) for sw in self.lab_switches)

    def paint_lab_summary(self,engine):
        self.lab_observed_engine=engine or 'unknown'
        # Opening the manager while Lab06 is running can seed an empty draft.
        # Never replace the user's choices or promote an older build's flags.
        if self.lab_draft is None and engine in lab.MODES:
            self.lab_draft=engine
        active=engine in lab.ENGINES
        self.lab_summary.set_label(tr('Motor experimental activo')+' · '+lab.describe(engine) if active else '')
        self.lab_summary.set_visible(active)
        pending=self.lab_draft in lab.MODES and not active
        self.lab_reminder.set_visible(pending)
        if pending:
            if self.lab_saved is None:
                hint=tr('Selección temporal. Comprueba el motor antes de arrancar.')
            else:
                hint=tr('Selección guardada. Comprueba el motor antes de arrancar.')
            if engine in ('off','original') and self.lab_draft[3]=='1':
                hint=tr('Correcciones sin activar. El motor original puede sustituir el fondo.')
            self.lab_reminder_text.set_label(hint+'\n'+lab.describe(self.lab_draft))

    def lab_changed(self,widget,*_):
        if self.lab_syncing:
            return
        if widget is self.lab_remember:
            remember=widget.get_active()
            if remember==(self.lab_saved is not None):
                return  # A delayed notification after restoring a failed save.
            engine=(self.lab_info or {}).get('engine')
            if not remember:
                selection=None
            elif self.lab_editing:
                selection=self.lab_bits()
            elif engine in lab.MODES and engine==self.lab_observed_engine:
                selection=engine
            else:
                self.paint_lab()
                return
        elif self.lab_editing:
            selection=self.lab_bits()
            if self.lab_saved is None:
                self.lab_draft=selection
                self.paint_lab()
                return
        else:
            return
        if selection!=self.lab_saved:
            try:
                self.desktop_settings=self.desktop_prefs.save(
                    dict(lab06_selection=selection),expected=dict(lab06_selection=self.lab_saved))
                self.lab_saved=selection
            except (OSError,ValueError,RuntimeError) as exc:
                self.lab_saved=self.desktop_prefs.load().get('lab06_selection')
                self.report('Error',exc)
            # Turning off persistence keeps the draft until the manager closes.
            if self.lab_saved is not None:
                self.lab_draft=self.lab_saved
        self.paint_lab()

    def paint_lab(self):
        info=self.lab_info or {}
        engine=info.get('engine','unknown')
        active=engine in lab.ENGINES
        name=lab.describe(engine) if active else {'off':tr('Servicio detenido'),'original':tr('Motor original')}.get(engine,tr('Sin confirmar'))
        if active:
            name=tr('Motor experimental activo')+' · '+name
        guest={'ready':tr('macOS en marcha'),'off':tr('macOS apagado')}.get(info.get('guest'),tr('Estado de macOS sin confirmar'))
        self.lab_engine.set_title(name)
        self.lab_engine.set_subtitle(guest)
        self.paint_lab_summary(engine)
        self.lab_values=[name,guest]
        for widget,key,yes,no in zip(self.lab_checks,('compatible','built','backup'),
                (tr('Revisión compatible'),tr('Preparado'),tr('Disponible. Se verificará al activar.')),
                (tr('Se requiere WSM f809034.'),tr('Por preparar'),tr('Falta una copia completa.'))):
            msg={True:yes,False:no}.get(info.get(key),tr('Sin comprobar'))
            widget.set_subtitle(msg)
            self.lab_values.append(widget.get_title()+' · '+msg)
        if active:
            detail=tr('Motor anterior')+' · '+lab.LEGACY[engine] if engine in lab.LEGACY else tr('Motor experimental · Lab06')
        elif engine=='off':
            detail='Lab06 · '+self.lab_checks[1].get_subtitle()
        else:
            detail=tr('Consulta los detalles antes de activar.')
        self.lab_details.set_subtitle(detail)
        can_select=lab.next_action(info,'0000')=='choose'
        # Status widgets are a view, never the source of the next selection.
        flags=lab.flags(engine) if active else (self.lab_draft or '')
        self.lab_choices.set_title(tr('Correcciones activas') if active else tr('Correcciones para la próxima sesión'))
        if self.lab_saved is not None:
            saved=lab.describe(self.lab_saved) if self.lab_saved in lab.MODES else tr('Ninguna corrección')
            help_text=tr('Selección guardada para la próxima vez. La activación es manual.')+'\n'+saved
        elif engine in lab.MODES:
            help_text=tr('Activa esta opción para recordar las correcciones que usa Lab06 ahora.')
        else:
            help_text=tr('La selección se mantiene mientras el gestor siga abierto. Activa esta opción para conservarla al volver a abrirlo.')
        self.lab_remember_row.set_subtitle(GLib.markup_escape_text(help_text))
        self.lab_remember.update_property([Gtk.AccessibleProperty.DESCRIPTION],[help_text])
        self.lab_syncing=True
        try:
            for index,sw in enumerate(self.lab_switches):
                sw.set_active(index<len(flags) and flags[index]=='1')
                sw.set_sensitive(can_select)
            self.lab_remember.set_active(self.lab_saved is not None)
            self.lab_remember.set_sensitive(can_select or engine in lab.MODES or self.lab_saved is not None)
            self.lab_editing=can_select
        finally:
            self.lab_syncing=False
        action=lab.next_action(info,self.lab_bits())
        buttons={
            'refresh':(tr('Volver a comprobar'),tr('Comprueba el estado de WSM antes de continuar.')),
            'overview':(tr('Ir a Resumen'),tr('Guarda el trabajo y apaga macOS desde Resumen antes de cambiar de motor.')),
            'legacy':(tr('Volver al motor original'),tr('El motor anterior sigue activo. Desactívalo antes de preparar el nuevo.')),
            'prepare':(tr('Preparar motor'),tr('Paso 1 de 3 · Prepara Lab06 para elegir correcciones. Se conservan las compilaciones anteriores.')),
            'copies':(tr('Ir a Copias'),tr('Crea una copia completa antes de activar el servicio.')),
            'choose':(tr('Activar correcciones'),tr('Paso 2 de 3 · Elige qué probar. Puedes combinar las correcciones.')),
            'start':(tr('Activar correcciones'),tr('Paso 2 de 3 · Verifica la copia e inicia el servicio sin arrancar macOS.')),
            'apps':(tr('Ir a Resumen'),tr('Paso 3 de 3 · Pulsa Modo apps en Resumen y vuelve para comprobar el motor.')),
            'test':(tr('Comprobar ventanas'),tr('Prueba Finder y registra el resultado. Para cambiar de motor, apaga macOS.'))}
        caption,message=buttons[action]
        if engine in lab.MODES and flags[3]=='1':
            if action=='apps':
                message=tr('Paso 3 de 3 · En Resumen pulsa En ventana o Pantalla completa. Elige el fondo en macOS.')
            elif action=='test':
                message=tr('Comprueba el fondo en el escritorio y los menús de Finder en Modo apps. Abre Último resultado para registrar la prueba.')
        self.lab_next.set_label(info.get('problem') or message)
        self.lab_go.set_label(caption)
        self.lab_go.set_visible(action not in ('refresh','legacy'))
        self.lab_go.set_sensitive(action!='choose')
        self.lab_back.set_visible(action in ('apps','legacy'))
        self.lab_remove.set_visible(engine=='off' and info.get('built') is True)
        for item in self.lab_save:
            item.set_visible(action=='test')
        self.lab_results.set_subtitle(info.get('history',tr('Sin pruebas registradas')))
        self.lab_results.set_activatable(action=='test')
        if action!='test':
            self.lab_results.set_expanded(False)

    def copy_lab(self):
        self.get_clipboard().set('\n'.join(['WSM GNOME Manager '+VERSION]+self.lab_values))
        self.toast(tr('Copiado'))

    def lab_click(self):
        action=lab.next_action(self.lab_info,self.lab_bits())
        if action in ('overview','apps','copies'):
            self.stack.set_visible_child_name(tr('Copias') if action=='copies' else tr('Resumen'))
        elif action=='test':
            self.graphics_check()
        elif action in ('prepare','start'):
            self.lab_do(action)
        elif action=='refresh':
            self.read_lab()

    def lab_do(self,action,ok=False):
        bits=self.lab_bits()
        engine=(self.lab_info or {}).get('engine')
        tasks={
            'prepare':(tr('Preparar motor'),tr('Se descargará WSM desde GitHub y se compilará una copia local. Necesita herramientas de desarrollo y puede tardar varios minutos. No arranca macOS.'),lab.prepare),
            'start':(tr('Activar correcciones'),lab.describe(bits)+'\n'+tr('Se verificará la última copia y se iniciará el servicio con tu perfil real. Espera al resultado antes de abrir apps.'),lambda manager,progress:lab.start(manager,bits,progress)),
            'stop':(tr('Volver al motor original'),tr('Con macOS apagado se cerrará el servicio experimental. El arranque siguiente será normal.'),lab.stop),
            'trash':(tr('Retirar el motor experimental'),tr('Se moverá Lab06 a la papelera. Se conservan Lab02, Lab03, Lab04, Lab05 y el motor original. Para volver a usar Lab06 tendrás que prepararlo de nuevo.'),lab.trash_engine),
            'record':(tr('Registrar resultado'),'',lambda manager:lab.record(manager,engine,ok))}
        title,body,fn=tasks[action]
        if action=='start' and bits[3]=='1':
            body+='\n\n'+tr('En todos los modos se respetará la elección de macOS. El motor original puede volver a imponer el fondo oscuro.')
        if action=='start' and bits[2]=='1':
            body+='\n\n'+tr('Al pulsar una ventana tapada de Finder, Lab06 intenta activarla con Comando + acento grave en macOS. El atajo puede variar según el teclado. Haz clic en una zona vacía y espera a que se active.')
        def execute():
            if self.busy or self.rev_auto_busy or self.launches or self.update_closed or self.update_restart_required:
                return
            self.lab_epoch+=1
            self.lab_error=False
            self.lab_message.set_visible(False)
            def done(out,err):
                self.lab_message.set_label(str(err or ''))
                self.lab_message.set_visible(bool(err))
                self.lab_info=None
                self.paint_lab()
                self.read_lab()
                if not err and action=='record':
                    self.toast(tr('Resultado guardado'))
            tracked=action in ('prepare','start')
            self.task(title,(lambda report:fn(m,report)) if tracked else (lambda:fn(m)),finish=done,tracked=tracked)
        if action=='record':
            execute()
        else:
            self.confirm(title,body,execute)

    def build_help(self):
        help_page=self.page(tr('Ayuda'), icon='help-browser-symbolic')
        help_page.append(label(tr('Ayuda y documentación'),'title-1'))
        g=group(help_page,tr('Primeros pasos'))
        row(g,tr('Guía de uso'),tr('Instalación, aplicaciones, recursos, copias y actualizaciones.'),
            button(tr('Abrir guía'),lambda:self.open_help_document('GUIA.md' if idioma.active=='es' else 'README.md')))
        row(g,tr('Actualizaciones del gestor'),tr('Consulta el canal estable, instala o vuelve a una versión anterior.'),
            button(tr('Abrir'),self.check_updates))
        row(g,tr('Archivos compartidos'),tr('Comprueba la conexión, identidad SSH y acceso a carpetas.'),
            button(tr('Abrir asistente'),self.open_assistant))
        row(g,tr('Permisos de macOS'),tr('Consulta los pasos para acceder a las carpetas protegidas.'),
            button(tr('Ayuda de permisos'),self.reverse_help))
        row(g,tr('Teclado y atajos'),tr('Qué significa el aviso de GNOME y cómo recuperar los atajos de Ubuntu.'),
            button(tr('Ver atajos'),self.keyboard_help))
        row(g,tr('Fondo de pantalla de macOS'),
            tr('En Experimentales puedes evitar que WSM sustituya tu fondo. Consulta cómo probarlo y qué ocurre al volver al motor original.'),
            button(tr('Abrir guía'),lambda:self.open_help_document('GUIA.md' if idioma.active=='es' else 'README.md')))
        g=group(help_page,tr('Resolución de problemas'))
        self.window_help_row(g)
        row(g,tr('Diagnóstico de WSM'),tr('Ejecuta la comprobación del entorno virtual.'),
            button(tr('Abrir'),lambda:self.task(tr('Diagnosticando'),lambda:m.run(m.binario,'doctor',ok=(0,1)))))
        row(g,tr('Historial de cambios'),tr('Consulta las novedades de las versiones del gestor.'),
            button(tr('Abrir'),lambda:self.open_help_document('CHANGELOG.md')))
        row(g,tr('Informar de un problema'),tr('Abre GitHub Issues. Revisa los datos privados antes de compartir registros.'),
            button(tr('Abrir GitHub'),lambda:self.open_help_url('issues')))
        g=group(help_page,tr('Acerca de'))
        about=row(g,'WSM GNOME Manager',tr('Versión instalada: ')+VERSION,
                  button(tr('Acerca de'),self.about_dialog))
        icon=Gtk.Image.new_from_file(str(P(__file__).with_name('docs')/'gestor.png'))
        icon.set_pixel_size(44)
        about.add_prefix(icon)
        row(g,tr('Licencia y seguridad'),tr('Consulta la licencia MIT y las recomendaciones de seguridad.'),
            button(tr('Seguridad'),lambda:self.open_help_document('SECURITY.md')))

    def window_help_row(self, parent):
        row(parent, tr('Modo apps'), tr('Prueba Finder y otra aplicación. Compara el modo apps con el escritorio completo.'),
            button(tr('Guía de recuperación'), self.window_help))
        row(parent, tr('Diagnóstico gráfico'), tr('Solo lectura. No captura imágenes ni títulos.'),
            button(tr('Comprobar ventanas'), self.graphics_check))

    def graphics_check(self):
        if self.graphics_pending or self.busy or self.update_closed or self.update_restart_required:
            return
        self.graphics_pending = True
        epoch = self.mode_epoch
        self.toast(tr('Consultando WSM…'), 'dialog-information-symbolic')
        def show(out, err):
            self.graphics_pending = False
            if (self.update_closed or self.update_restart_required or self.busy or epoch != self.mode_epoch):
                return
            self.report('Error' if err else tr('Diagnóstico gráfico'), err or out)
        # Never route a read-only check through task(), which refreshes mounts.
        worker(m.graphics_report, show)

    def working_resolution(self):
        return self.desktop_settings.get('working_resolution') or tr('Sin confirmar')

    def remember_resolution(self):
        if not self.resource_baseline or self.resources_dirty() or self.busy:
            return
        size = self.resource_baseline[2]
        def save():
            if (self.update_closed or self.update_restart_required or self.busy or self.resources_dirty()
                    or not self.resource_baseline or self.resource_baseline[2] != size):
                return
            try:
                self.desktop_settings = self.desktop_prefs.save(dict(working_resolution=size), expected=self.desktop_settings)
            except (OSError, ValueError, RuntimeError) as exc:
                self.report('Error', exc)
                return
            self.working_row.set_subtitle(size)
        self.confirm(tr('¿Has probado esta resolución en modo apps?'),
                     size + ' · ' + tr('Confirma solo si has arrancado con este ajuste y has comprobado la imagen y los controles. Se recordará en este perfil sin cambiar WSM.'), save)

    def window_help(self):
        resolution = self.resource_baseline[2] if self.resource_baseline else tr('Resolución sin confirmar')
        steps = [tr('Última resolución leída de WSM') + ' · ' + resolution,
                 tr('Última resolución que confirmaste') + ' · ' + self.working_resolution(),
                 tr('No cierres el escritorio GPU con la X. Puede cortar la alimentación de la máquina. Apaga desde macOS o el gestor.'),
                 tr('1. En GNOME, prueba Super y arrastra desde el interior de la ventana. Comprueba si también falla otra aplicación, por ejemplo Calculadora.'),
                 tr('2. Guarda el trabajo y termina las transferencias. El cambio de modo puede reiniciar macOS. Compara Finder en modo apps y en el escritorio de macOS en ventana.'),
                 tr('3. Si solo falla el modo apps, anota la resolución y la escala de GNOME. En Configuración, selecciona 1080p y revisa los demás ajustes antes de guardar. Apaga macOS y WSM por completo y vuelve a probar el modo apps.'),
                 tr('4. Para volver, guarda la resolución anterior y repite el apagado completo. Si ya usabas 1080p, omite el cambio. Esta guía no modifica ajustes.')]
        self.report(tr('Ventanas negras, en blanco o recortadas'), '\n\n'.join(steps))

    @staticmethod
    def fullscreen_hint():
        return tr('Para volver a GNOME sin apagar macOS, pulsa Ctrl + Alt + G, suelta las teclas y usa Alt + Tab. La ventana seguirá abierta.')

    def keyboard_help(self):
        heading=tr('Teclado y atajos')
        win=Adw.Window(transient_for=self,modal=True,title=heading,**self.dialog_size(680,550))
        outer=box(space=0)
        win.set_content(outer)
        bar=Adw.HeaderBar()
        bar.set_title_widget(Adw.WindowTitle(title=heading))
        outer.append(bar)
        scroll=Gtk.ScrolledWindow(vexpand=True,hscrollbar_policy=Gtk.PolicyType.NEVER)
        outer.append(scroll)
        body=box(space=16)
        scroll.set_child(body)
        for side in ('start','end','top','bottom'):
            getattr(body,'set_margin_'+side)(20)
        self.update_hero(body,'input-keyboard-symbolic','accent',tr('Atajos en macOS y Ubuntu'),
                         tr('El aviso de Reims-vGPU procede de GNOME bajo Wayland.'))
        g=group(body,tr('Permitir inhibir los atajos'))
        row(g,tr('Permitir'),tr('Concede los atajos a macOS mientras su ventana tenga el foco.'))
        row(g,tr('Denegar'),tr('GNOME conserva sus atajos; algunas combinaciones de macOS pueden fallar.'))
        g=group(body,tr('Recuperar el teclado'))
        row(g,'Super + Esc',tr('Restaurar los atajos de GNOME.'))
        row(g,'Ctrl + Alt + G',tr('Liberar o recuperar el teclado en el escritorio de WSM para Linux.'))
        row(g,'Alt + Tab',self.fullscreen_hint())
        row(g,tr('Volver a una ventana'),tr('Con el teclado liberado, prueba el atajo de GNOME para cambiar el modo a pantalla completa. Si no está asignado, puedes configurarlo en Teclado → Atajos → Ventanas. Depende de la versión de Reims y de GNOME.'))
        row(g,'Super (⌘)',tr('Tecla Comando en el escritorio completo de macOS; en modo apps se usa Ctrl.'))
        g=group(body,tr('Seguridad'))
        row(g,tr('Permiso por aplicación'),tr('Si Reims-vGPU aparece en Ajustes de Ubuntu → Aplicaciones, revisa allí el permiso. El gestor no lo concede automáticamente.'))
        row(g,tr('Apagado seguro'),tr('No cierres a la fuerza la ventana del escritorio GPU: usa Apagar en el gestor o el menú de macOS.'))
        buttons=box(False,10)
        buttons.set_halign(Gtk.Align.END)
        buttons.set_margin_end(20)
        buttons.set_margin_top(12)
        buttons.set_margin_bottom(16)
        buttons.append(button(tr('Cerrar'),win.close))
        outer.append(Gtk.Separator())
        outer.append(buttons)
        win.present()
        return win

    def open_help_document(self, name):
        if name not in ('GUIA.md','README.md','CHANGELOG.md','LICENSE','SECURITY.md','THIRD_PARTY_NOTICES.md'):
            return
        path=P(__file__).resolve().with_name(name)
        content = ''
        if name == 'CHANGELOG.md' and idioma.active == 'es':
            content = m.local_text(path.parent/'docs'/'cambios-es.md', 512*1024)
        if not content.strip():
            content = idioma.local_section(name, m.local_text(path, 512*1024))
            if content and name == 'CHANGELOG.md' and idioma.active == 'es':
                content = 'Resumen en español no disponible. Historial original en inglés.\n\n' + content
        if not content.strip():
            self.report('Error',tr('No se pudo leer la documentación local.'))
            return
        # Render only trusted installed text and known packaged images with GTK.
        # No HTML, JavaScript, external viewer or automatic remote requests.
        win=Adw.Window(transient_for=self, modal=True, title=name, **self.dialog_size(860,680))
        outer=box(space=0)
        win.set_content(outer)
        header=Adw.HeaderBar()
        caption = {'CHANGELOG.md':tr('Historial de cambios'), 'SECURITY.md':tr('Seguridad'),
                   'GUIA.md':tr('Guía de uso'), 'README.md':tr('Guía de uso')}.get(name, name)
        header.set_title_widget(Adw.WindowTitle(title=caption,subtitle=tr('Documentación local')))
        outer.append(header)
        online=button(tr('Ver en GitHub'),lambda:Gio.AppInfo.launch_default_for_uri(
            'https://github.com/'+REPO+'/blob/main/'+name,None))
        header.pack_end(online)
        scroll=Gtk.ScrolledWindow(vexpand=True,hscrollbar_policy=Gtk.PolicyType.NEVER)
        outer.append(scroll)
        clamp=Adw.Clamp(maximum_size=820,tightening_threshold=720)
        scroll.set_child(clamp)
        body=box(space=12)
        for edge in ('start','end','top','bottom'):
            getattr(body,'set_margin_'+edge)(20)
        clamp.set_child(body)
        if name in ('GUIA.md', 'README.md'):
            body.append(label(tr('Las capturas pueden mostrar versiones anteriores. Abre GitHub para consultar los enlaces.'),'dim-label'))
        allowed={'gestor.png','overview.webp','apps.webp','settings.webp','backups.webp','tools.webp',
                 'updates-available.webp','updates-current.webp','finder.webp'}
        fenced=False
        for line in content.splitlines():
            if line.startswith(chr(96)*3):
                fenced=not fenced
                continue
            if not line.strip():
                continue
            matches = [] if fenced else m.re.findall(r'!\[([^\]]*)\]\(docs/([\w.-]+)\)|<img src="docs/([\w.-]+)"[^>]*>',line)
            if matches:
                # The current guide uses image-only rows, including two-image tables.
                for caption, image, html_image in matches:
                    image=image or html_image
                    if image not in allowed:
                        continue
                    src=path.parent/'docs'/image
                    if src.is_file() and not src.is_symlink():
                        picture=Gtk.Picture.new_for_filename(str(src))
                        picture.set_can_shrink(True)
                        if image=='gestor.png':
                            picture.set_size_request(96,96)
                            picture.set_halign(Gtk.Align.CENTER)
                        body.append(picture)
                        if caption:
                            body.append(label(caption,'caption'))
                    else:
                        body.append(label(tr('Imagen local no disponible: ')+image,'dim-label'))
                continue
            if not fenced and m.re.fullmatch(r'[| :\-]+',line):
                continue
            heading=not fenced and m.re.match(r'^#{1,6}\s+(.+)$',line)
            text = line if fenced or name == 'LICENSE' else idioma.help_line(heading[1] if heading else line)
            if not text:
                continue
            item=label(text,'title-2' if heading else 'monospace' if fenced else 'body')
            item.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
            body.append(item)
        win.present()
        return win

    def open_help_url(self, section=''):
        if section not in ('','issues','releases'):
            return
        try:
            Gio.AppInfo.launch_default_for_uri('https://github.com/'+REPO+('/'+section if section else ''),None)
        except Exception as e:
            self.report('Error',e)

    def about_dialog(self):
        heading=tr('Acerca de')
        win=Adw.Window(transient_for=self,modal=True,title=heading,**self.dialog_size(600,485))
        outer=box(space=0)
        win.set_content(outer)
        bar=Adw.HeaderBar()
        bar.set_title_widget(Adw.WindowTitle(title=heading))
        outer.append(bar)
        scroll=Gtk.ScrolledWindow(vexpand=True,hscrollbar_policy=Gtk.PolicyType.NEVER)
        outer.append(scroll)
        body=box(space=16)
        scroll.set_child(body)
        for side in ('start','end','top','bottom'):
            getattr(body,'set_margin_'+side)(20)
        icon=Gtk.Image.new_from_file(str(P(__file__).with_name('docs')/'gestor.png'))
        icon.set_pixel_size(96)
        body.append(icon)
        name=label('WSM GNOME Manager','title-1')
        name.set_halign(Gtk.Align.CENTER)
        body.append(name)
        version=label(tr('Versión')+' '+VERSION,'dim-label')
        version.set_halign(Gtk.Align.CENTER)
        body.append(version)
        description=label(tr('Gestor independiente para una instalación existente de WSM en Linux. Interfaz GTK 4 y Libadwaita.'))
        description.set_justify(Gtk.Justification.CENTER)
        description.set_halign(Gtk.Align.CENTER)
        body.append(description)
        g=group(body,tr('Proyecto'))
        row(g,tr('Código fuente'), 'jesusgascon/wsm-gnome-manager',button(tr('Abrir GitHub'),self.open_help_url))
        row(g,tr('Licencia MIT'), '© 2026 WSM GNOME Manager contributors',button(tr('Ver licencia'),lambda:self.open_help_document('LICENSE')))
        row(g,tr('Créditos y software de terceros'),tr('Componentes, autores y licencias.'),button(tr('Abrir'),lambda:self.open_help_document('THIRD_PARTY_NOTICES.md')))
        buttons=box(False,10)
        buttons.set_halign(Gtk.Align.END)
        buttons.set_margin_end(20)
        buttons.set_margin_top(12)
        buttons.set_margin_bottom(16)
        buttons.append(button(tr('Cerrar'),win.close))
        outer.append(Gtk.Separator())
        outer.append(buttons)
        win.present()
        return win

    def update_operation(self, title, action):
        if self.resources_dirty():
            self.toast(tr('Guarda o descarta los cambios de configuración antes de actualizar o revertir.'), 'dialog-information-symbolic')
            return
        if self.scanning or self.launches:
            self.toast(tr('Espera a que termine el catálogo o la apertura de aplicaciones.'),'dialog-information-symbolic')
            return
        self.task(title,action,check=False,finish=self.update_finished)

    def change_update_interval(self, widget, *_):
        if self.update_interval_sync:
            return
        selected = widget.get_selected()
        if selected >= len(UPDATE_INTERVALS):
            return
        try:
            self.desktop_settings = self.desktop_prefs.save(dict(update_interval=UPDATE_INTERVALS[selected]), expected=self.desktop_settings)
        except (OSError, RuntimeError, ValueError) as e:
            self.update_interval_sync = True
            try:
                widget.set_selected(UPDATE_INTERVALS.index(self.desktop_settings['update_interval']))
            finally:
                self.update_interval_sync = False
            self.report('Error', e)
            return
        self.update_monitor.change_interval(self.desktop_settings['update_interval'],time.monotonic())
        self.paint_update_status()

    def update_status_text(self):
        monitor = self.update_monitor
        if monitor.pending:
            return tr('Consultando GitHub…')
        if monitor.failed:
            status = tr('No se pudo consultar GitHub.')
            if monitor.available:
                status += ' '+tr('Última versión detectada: ')+monitor.available
        elif monitor.available:
            status = tr('Nueva versión disponible: ')+monitor.available
        elif monitor.checked is not None:
            status = tr('El gestor está actualizado')
        else:
            status = tr('Todavía no se ha consultado GitHub.')
        if monitor.checked is not None:
            status += ' · '+tr('Última comprobación correcta: ')+time.strftime('%d/%m/%Y %H:%M',time.localtime(monitor.checked))
        return status

    def paint_update_status(self):
        if self.update_restart_required:
            return
        monitor=self.update_monitor
        self.update_button.set_label(tr('Actualizar a ')+monitor.available if monitor.available else tr('Actualizar'))
        self.update_button.set_tooltip_text(self.update_status_text())
        if monitor.available:
            self.update_button.add_css_class('suggested-action')
        else:
            self.update_button.remove_css_class('suggested-action')
        self.update_status_row.set_subtitle(GLib.markup_escape_text(self.update_status_text()))

    def initial_update_check(self):
        self.auto_update_tick()
        return False

    def auto_update_tick(self):
        if self.update_closed or self.update_restart_required:
            return False
        if not self.busy and not self.rev_auto_busy:
            self.start_update_check(False)
        return True

    def check_updates(self):
        if self.update_restart_required:
            if self.prepared_version is not None:
                self.show_update_ready(self.prepared_version)
            return
        if self.busy or self.rev_auto_busy:
            self.toast(tr('Espera a que termine la operación antes de continuar.'))
            return
        self.start_update_check(True)

    def start_update_check(self, manual):
        if self.update_closed or self.update_restart_required:
            return
        if manual:
            self.update_wants_dialog = True
        if not self.update_monitor.begin(time.monotonic(),manual):
            return
        self.paint_update_status()
        def done(data,err):
            if self.update_closed or self.update_restart_required:
                return False
            self.update_monitor.finish(data,err,time.monotonic(),time.time())
            self.paint_update_status()
            show,self.update_wants_dialog=self.update_wants_dialog,False
            if show:
                self.update_dialog(data,err)
            return False
        worker(check_channel,done)

    def dialog_size(self, width, height):
        # GTK monitor geometry is in logical pixels; cap the dialog on small displays.
        surface=self.get_surface()
        if surface is not None:
            monitor=self.get_display().get_monitor_at_surface(surface)
            if monitor is not None:
                rect=monitor.get_geometry()
                width=min(width,max(320,rect.width-80))
                height=min(height,max(300,rect.height-110))
        return dict(default_width=width,default_height=height)

    def update_hero(self, parent, icon_name, style, heading, detail):
        hero=box(False,16)
        hero.set_margin_top(6)
        icon=Gtk.Image.new_from_icon_name(icon_name)
        icon.set_pixel_size(52)
        icon.add_css_class(style)
        hero.append(icon)
        words=box(space=5)
        words.set_hexpand(True)
        title=label(heading,'title-1')
        title.set_selectable(False)
        words.append(title)
        subtitle=label(detail,'dim-label')
        subtitle.set_selectable(False)
        words.append(subtitle)
        hero.append(words)
        parent.append(hero)
        return hero

    def update_dialog(self, release, error=None):
        heading = tr('Actualizaciones del gestor')
        win = Adw.Window(transient_for=self, modal=True, title=heading,
                         **self.dialog_size(800,610))
        outer = box(space=0)
        win.set_content(outer)
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(title=heading))
        outer.append(header)
        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        outer.append(scroll)
        body = box(space=16)
        scroll.set_child(body)
        for side in ('start','end','top','bottom'):
            getattr(body,'set_margin_'+side)(20)
        newer=not error and version_key(release['version'])>version_key(VERSION)
        self.update_hero(body,'dialog-warning-symbolic' if error else 'software-update-available-symbolic' if newer else 'object-select-symbolic',
                         'warning' if error else 'accent' if newer else 'success',
                         tr('Consulta no disponible') if error else tr('Nueva versión disponible') if newer else tr('El gestor está actualizado'),
                         tr('Revisa la conexión y vuelve a comprobar.') if error else (VERSION+' → '+release['version']) if newer else VERSION)
        g = group(body,tr('Versión del gestor'))
        row(g,tr('Instalada'),VERSION)
        if error:
            r = row(g,tr('No se pudo consultar GitHub'),str(error))
            icon=Gtk.Image.new_from_icon_name('dialog-warning-symbolic')
            icon.add_css_class('warning')
            r.add_prefix(icon)
        else:
            latest=release['version']
            newer=version_key(latest)>version_key(VERSION)
            def install():
                win.close()
                self.confirm(tr('¿Instalar la nueva versión?'),
                    VERSION+' → '+latest+'\n'+tr('Se verificará el paquete y se conservará la versión anterior. Desconecta ~/Mac antes de continuar. No se actualizará WSM ni macOS.'),
                    lambda:self.update_operation(tr('Descargando, verificando e instalando'),lambda:self.updater.install(release)))
            action=button(tr('Instalar'),install,'suggested-action') if newer else None
            r=row(g,tr('Disponible en GitHub') if newer else tr('Versión en GitHub'),latest,action)
            icon=Gtk.Image.new_from_icon_name('software-update-available-symbolic' if newer else 'object-select-symbolic')
            icon.add_css_class('accent' if newer else 'success')
            r.add_prefix(icon)
            if newer:
                notes=label(release['notes'].get(idioma.active,release['notes']['en']))
                notes.set_selectable(False)
                body.append(label(tr('Novedades'),'title-3'))
                body.append(notes)
        g=group(body,tr('Reversión'))
        previous=self.updater.previous()
        if previous:
            dropdown=Gtk.DropDown.new_from_strings(previous)
            dropdown.set_valign(Gtk.Align.CENTER)
            row(g,tr('Versiones anteriores compatibles'),tr('Conservadas en este equipo.'),dropdown)
            def rollback():
                version=previous[dropdown.get_selected()]
                win.close()
                self.confirm(tr('¿Volver a la versión anterior?'),
                    VERSION+' → '+version+'\n'+tr('Solo se cambiará el lanzador del gestor. Las versiones anteriores a 2.5.0 no incluyen actualización integrada.'),
                    lambda:self.update_operation(tr('Restaurando versión del gestor'),lambda:self.updater.rollback(version)))
            row(g,tr('Volver a una versión anterior'),tr('No restaura ni modifica la máquina virtual.'),button(tr('Revertir'),rollback))
        else:
            row(g,tr('No hay versiones anteriores compatibles'),tr('Se conservarán las instalaciones futuras.'))
        status=label(self.update_status_text(),'dim-label')
        status.set_selectable(False)
        body.append(status)
        footer=label(tr('Canal estable de GitHub · La instalación requiere confirmación. No se ejecuta sudo.'),'dim-label')
        footer.set_selectable(False)
        body.append(footer)
        buttons=box(False,10)
        buttons.set_halign(Gtk.Align.END)
        buttons.set_margin_end(20)
        buttons.set_margin_top(12)
        buttons.set_margin_bottom(16)
        def recheck():
            win.close()
            self.check_updates()
        buttons.append(button(tr('Comprobar de nuevo'),recheck))
        close=button(tr('Cerrar'),win.close)
        buttons.append(close)
        outer.append(Gtk.Separator())
        outer.append(buttons)
        win.set_focus(close)
        win.present()
        return win

    def update_finished(self,version,error):
        if error:
            self.report('Error',error)
            return
        self.update_restart_required=True
        self.body.set_sensitive(False)
        self.prepared_version=version
        self.update_button.set_sensitive(True)
        self.update_button.set_label(tr('Reiniciar gestor'))
        self.update_button.set_tooltip_text(tr('Versión preparada. Reinicia el gestor.'))
        self.update_button.add_css_class('suggested-action')
        self.refresh_button.set_sensitive(False)
        self.notice.set_label(tr('Versión preparada. Reinicia el gestor.')+' '+version)
        return self.show_update_ready(version)

    def show_update_ready(self,version):
        if self.ready_window is not None:
            self.ready_window.present()
            return self.ready_window
        heading=tr('Versión del gestor preparada')
        win=Adw.Window(transient_for=self,modal=True,title=heading,**self.dialog_size(650,430))
        self.ready_window=win
        def closed(*_):
            self.ready_window=None
            return False
        win.connect('close-request',closed)
        body=box(space=14)
        outer=box(space=0)
        win.set_content(outer)
        bar=Adw.HeaderBar()
        bar.set_title_widget(Adw.WindowTitle(title=heading))
        outer.append(bar)
        for side in ('start','end','top','bottom'):
            getattr(body,'set_margin_'+side)(20)
        scroll=Gtk.ScrolledWindow(vexpand=True,hscrollbar_policy=Gtk.PolicyType.NEVER)
        outer.append(scroll)
        scroll.set_child(body)
        self.update_hero(body,'object-select-symbolic','success',tr('Gestor listo para reiniciar'),VERSION+' → '+version)
        group_status=group(body,tr('Preparación completada'))
        for title,sub in [(tr('Lanzador actualizado'),tr('La nueva versión se abrirá desde GNOME.')),
                          (tr('Máquina virtual intacta'),tr('El cambio solo afecta al gestor.')),
                          (tr('Versión anterior conservada'),tr('Puedes volver a ella desde Actualizaciones.'))]:
            item=row(group_status,title,sub)
            check=Gtk.Image.new_from_icon_name('object-select-symbolic')
            check.add_css_class('success')
            item.add_prefix(check)
        msg=label(tr('Reinicia el gestor para utilizar la versión preparada. macOS no se reiniciará.'),'dim-label')
        msg.set_selectable(False)
        body.append(msg)
        def restart():
            # The next instance must wait for the old GApplication to release D-Bus.
            try:
                if not os.path.isfile('/usr/bin/gtk-launch') or not os.access('/usr/bin/gtk-launch', os.X_OK):
                    raise FileNotFoundError('gtk-launch')
                fd=os.pidfd_open(os.getpid())
                try:
                    code=("import os,select,sys; p=select.poll(); p.register(int(sys.argv[1]),select.POLLIN); "
                          "p.poll(30000) and os.execv('/usr/bin/gtk-launch',['gtk-launch','wsm-mantenimiento-local'])")
                    subprocess.Popen(['/usr/bin/python3','-c',code,str(fd)],pass_fds=(fd,),
                        stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
                finally:
                    os.close(fd)
            except (OSError,AttributeError):
                self.toast(tr('Cierra el gestor y vuelve a abrirlo desde GNOME.'),'dialog-information-symbolic')
                win.close()
                return
            win.close()
            self.get_application().quit()
        buttons=box(False,10)
        buttons.set_halign(Gtk.Align.END)
        buttons.append(button(tr('Cerrar gestor'),lambda:(win.close(),self.get_application().quit())))
        buttons.append(button(tr('Reiniciar gestor'),restart,'suggested-action'))
        buttons.set_margin_end(20)
        buttons.set_margin_top(12)
        buttons.set_margin_bottom(16)
        outer.append(Gtk.Separator())
        outer.append(buttons)
        win.present()
        return win

    def show_usb(self, devices, error=None):
        while self.usb_box.get_first_child():
            self.usb_box.remove(self.usb_box.get_first_child())
        g = group(self.usb_box, tr('iPhone, iPad y Bluetooth'))
        row(g, tr('Dispositivos USB'), tr('WSM puede conectar el iPhone o iPad automáticamente. Actualiza la lista tras enchufar o retirar un dispositivo.'),
            button(tr('Actualizar'), self.refresh_usb))
        if error or devices is None:
            row(g, str(error) if error else tr('Pulsa Actualizar para consultar los dispositivos de WSM.'))
            return
        if not devices:
            row(g, tr('No se han detectado dispositivos compatibles.'))
        for d in devices:
            bluetooth = m.bluetooth_device(d)
            name = tr('Adaptador Bluetooth') if bluetooth else (
                tr('iPhone o iPad') if d.get('auto') else tr('Dispositivo Apple'))
            name += f" · {d['vendor']:04x}:{d['product']:04x} · USB {d['bus']}/{d['address']}"
            action = tr('Desconectar') if d['attached'] else tr('Conectar')
            status = tr('Asignado por WSM · Comprueba en macOS si funciona') if d['attached'] else tr('Sin asignar')
            if d.get('host_hci') is True:
                status += ' · ' + tr('Linux usa este adaptador como controlador Bluetooth (HCI).')
            if d.get('problem'):
                status += ' · ' + d['problem']
            control = button(action, lambda item=d, title=name, verb=action: self.confirm_usb(item, title, verb))
            control.set_sensitive(d['attached'] or not d.get('problem'))
            item = row(g, name, status, control)
            if not d['attached'] and d.get('problem') == tr('WSM no tiene permiso para acceder a este dispositivo en Linux.'):
                hint = tr('Comprueba qué dispositivo usa Linux y revisa sus permisos con el administrador. Evita conceder acceso a todos los dispositivos del fabricante. El gestor no cambia permisos.')
                if bluetooth:
                    hint = tr('Si cedes este adaptador a macOS, Linux puede perder el teclado, el ratón y el audio Bluetooth. Prepara controles por cable.') + ' ' + hint
                # Keep the action row narrow enough for compact windows.
                item.remove(control)
                item.add_suffix(button(tr('Permisos USB'), lambda title=name, msg=hint: self.report(title, msg)))

    def refresh_usb(self):
        self.task(tr('Dispositivos USB'), m.usb_devices, finish=self.show_usb)

    def confirm_usb(self, device, name, action):
        if device['attached']:
            warning = tr('Finaliza las transferencias antes de devolver el dispositivo a Linux.')
        elif m.bluetooth_device(device):
            warning = tr('Linux puede perder el teclado, ratón y audio Bluetooth. Ten a mano controles por cable. macOS podría no reconocer este adaptador.')
            if device.get('host_hci') is True:
                warning = tr('Linux usa este adaptador como controlador Bluetooth (HCI).') + ' ' + warning
        else:
            warning = tr('El dispositivo pasará a macOS y dejará de estar disponible en Linux. Finaliza antes las transferencias.')
        def change():
            m.change_usb(device)
            return m.usb_devices()
        def done(devices, error):
            self.show_usb(devices, error)
            if error:
                self.report('Error', error)
        self.confirm(action + ' · ' + name, warning,
                     lambda: self.task(action, change, finish=done))

    def open_finder(self):
        if self.launches:
            self.toast(tr('Espera a que terminen las aperturas de aplicaciones.'), 'dialog-information-symbolic')
            return
        self.task(tr('Abrir en Finder'), m.open_finder, monitor=True)

    def share_controls(self, prefs):
        g = group(prefs, tr('Archivos compartidos · Ubuntu → macOS'))
        self.share_switch = Gtk.Switch(valign=Gtk.Align.CENTER, sensitive=False)
        self.share_row = row(g, tr('Compartir la carpeta personal con macOS'),
                             tr('Consultando WSM…'), self.share_switch)
        self.finder = button(tr('Abrir en Finder'), self.open_finder)
        self.finder.set_sensitive(False)
        row(g, '~/Linux', tr('Puede iniciar macOS. No activa la compartición.'), self.finder)
        self.share_switch.connect('state-set', self.request_share)
        self.share_sync = False
        self.share_reading = False

    def request_share(self, switch, enabled):
        if self.share_sync:
            return False
        self.share_sync = True
        try:
            switch.set_active(switch.get_state())
        finally:
            self.share_sync = False
        def apply():
            self.task(tr('Archivos compartidos'), lambda: m.set_share(enabled))
        if enabled:
            self.confirm(tr('¿Permitir el acceso desde macOS?'),
                         tr('Las aplicaciones de Mac podrán leer, modificar y borrar archivos de tu carpeta personal y de otros volúmenes accesibles. Puede incluir carpetas sincronizadas. El permiso se conserva al reiniciar WSM.'), apply)
        else:
            self.confirm(tr('¿Desactivar el acceso desde macOS?'),
                         tr('Guarda los documentos abiertos en Finder y en las aplicaciones de Mac antes de continuar.'), apply)
        return True

    def show_share(self, enabled, error):
        if self.update_closed or self.update_restart_required:
            return
        self.share_reading = False
        self.share_sync = True
        try:
            self.share_switch.set_active(enabled is True)
            self.share_switch.set_state(enabled is True)
        finally:
            self.share_sync = False
        self.share_switch.set_sensitive(not error)
        self.finder.set_sensitive(enabled is True and not error)
        if error:
            status = tr('Estado desconocido. Comprueba WSM y pulsa Refrescar datos.')
        else:
            status = tr('Acceso de lectura y escritura activo') if enabled else tr('Acceso desactivado')
        self.share_row.set_subtitle(status)
        self.share_row.set_tooltip_text(error)

    def read_share(self, *_):
        if self.busy or self.share_reading or self.update_closed or self.update_restart_required or getattr(self, 'testing', False):
            return
        if self.stack.get_visible_child_name() != tr('Configuración'):
            return
        self.share_reading = True
        self.share_switch.set_sensitive(False)
        self.finder.set_sensitive(False)
        worker(m.share_status, self.show_share)

    def reverse_controls(self, prefs):
        self.reverse = MacFiles(m.root, m.perfil, m.check, m.running)
        settings = self.reverse.preferences()
        self.rev_sync = False
        self.rev_auto_busy = False
        self.rev_wait_off = False
        self.rev_next_auto = 0
        self.rev_kind = None
        self.rev_results = {}
        g = group(prefs, tr('Archivos compartidos · macOS → Ubuntu'))
        self.rev_connect = Gtk.Switch(valign=Gtk.Align.CENTER, sensitive=False)
        self.rev_connect.connect('state-set', self.request_reverse)
        self.rev_status = row(g, tr('Archivos de macOS'), tr('Sin conexión'), self.rev_connect)
        self.rev_icon = Gtk.Image.new_from_icon_name('network-offline-symbolic')
        self.rev_status.add_prefix(self.rev_icon)
        self.rev_open = button(tr('Abrir en Archivos'), self.reverse_open)
        row(g, '~/Mac', tr('Carpetas de macOS en Nautilus'), self.rev_open)
        self.rev_mode = Gtk.DropDown.new_from_strings([tr('Solo lectura'), tr('Lectura y escritura')])
        self.rev_mode.set_valign(Gtk.Align.CENTER)
        row(g, tr('Permisos del montaje'), tr('La escritura requiere confirmación cada vez.'), self.rev_mode)
        self.rev_auto = Gtk.Switch(active=settings['auto'], valign=Gtk.Align.CENTER)
        row(g, tr('Conexión automática'), tr('Solo lectura mientras el gestor esté abierto. No inicia macOS.'), self.rev_auto)
        self.rev_expander = Adw.ExpanderRow(title=tr('Carpetas disponibles'),
                                           subtitle=tr('Elige las carpetas que se mostrarán en Ubuntu.'))
        g.add(self.rev_expander)
        self.rev_checks = {}
        self.rev_rows = {}
        names = ('Escritorio','Documentos','Descargas','Vídeos','Música','Imágenes')
        for folder, name in zip(FOLDERS, names):
            c = Gtk.CheckButton(active=folder in settings['folders'], valign=Gtk.Align.CENTER)
            r = Adw.ActionRow(title=tr(name), subtitle=tr('Sin comprobar'))
            c.update_property([Gtk.AccessibleProperty.LABEL], [tr(name)])
            r.add_suffix(c)
            r.set_activatable_widget(c)
            self.rev_expander.add_row(r)
            self.rev_checks[folder], self.rev_rows[folder] = c, r
            c.connect('toggled', self.reverse_preferences)
        self.rev_diag = button(tr('Comprobar carpetas'), self.reverse_diagnose)
        row(g, tr('Diagnóstico de acceso'), tr('Verifica SFTP y los permisos de las carpetas seleccionadas.'), self.rev_diag)
        self.rev_help = button(tr('Ayuda de permisos'), self.reverse_help)
        row(g, tr('Identidad SSH y privacidad'), tr('No se desactiva la verificación de claves ni se conceden permisos automáticamente.'), self.rev_help)
        self.rev_auto.connect('notify::active', self.reverse_preferences)
        self.rev_mode.connect('notify::selected', self.reverse_mode_changed)
        self.reverse_refresh()

    def reverse_before(self, fn, *args):
        self.reverse.disconnect()
        return fn(*args)

    def reverse_selection(self):
        return [f for f, c in self.rev_checks.items() if c.get_active()]

    def reverse_preferences(self, *_):
        if self.rev_sync:
            return
        old = self.reverse.preferences()
        selected = self.reverse_selection()
        auto = self.rev_auto.get_active()
        info = self.reverse.status()
        if not selected or (auto and (self.rev_mode.get_selected() == 1 or info['readonly'] is False)):
            self.rev_sync = True
            try:
                self.rev_auto.set_active(old['auto'] and self.rev_mode.get_selected() == 0)
                for f, c in self.rev_checks.items():
                    c.set_active(f in old['folders'])
            finally:
                self.rev_sync = False
            self.toast(tr('Selecciona al menos una carpeta y usa solo lectura para la conexión automática.'), 'dialog-warning-symbolic')
            return
        try:
            self.reverse.save_preferences(auto, selected)
            if selected != old['folders']:
                self.rev_results = {}
            self.rev_wait_off = False
            self.rev_next_auto = 0
        except Exception as e:
            self.report('Error', e)
            self.rev_sync = True
            try:
                self.rev_auto.set_active(old['auto'])
                for f, c in self.rev_checks.items():
                    c.set_active(f in old['folders'])
            finally:
                self.rev_sync = False

    def reverse_mode_changed(self, *_):
        if not self.rev_sync and self.rev_mode.get_selected() == 1 and self.rev_auto.get_active():
            self.rev_auto.set_active(False)
            self.toast(tr('Conexión automática desactivada para permitir escritura.'), 'dialog-information-symbolic')

    def open_assistant(self):
        self.task(tr('Comprobando conexión de archivos'),
                  lambda: sharing_check(self.reverse, m.share_status), check=False,
                  finish=lambda data, err: self.report('Error', err) if err else self.assistant_dialog(data))

    def assistant_connect(self):
        # The existing backend rechecks the mount, endpoint and SSH identity.
        try:
            kind = self.reverse.status()['kind']
        except (OSError, RuntimeError, ValueError) as e:
            self.report('Error', e)
            return
        if kind != 'off':
            self.reverse_refresh()
            self.toast(tr('El montaje ha cambiado. Comprueba de nuevo.'), 'dialog-warning-symbolic')
            return
        folders = self.reverse_selection()
        self.rev_mode.set_selected(0)
        self.rev_wait_off = False
        self.rev_results = {}
        self.task(tr('Conectando archivos'), lambda: self.reverse.connect(True, folders), check=False)

    def assistant_dialog(self, data):
        heading = tr('Asistente de archivos compartidos')
        win = Adw.Window(transient_for=self, modal=True, **self.dialog_size(690, 660), title=heading)
        outer = box(space=0)
        win.set_content(outer)
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(title=heading))
        outer.append(header)
        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        outer.append(scroll)
        body = box(space=14)
        scroll.set_child(body)
        for edge in ('start','end','top','bottom'):
            getattr(body,'set_margin_'+edge)(20)
        body.append(label(tr('Diagnóstico y próximos pasos'), 'title-2'))
        body.append(label(tr('La comprobación no cambia permisos, no monta carpetas ni sustituye claves SSH.'), 'dim-label'))

        def act(text, fn):
            return button(tr(text), lambda: (win.close(), fn()))
        def checkrow(g, title, detail, good=None, action=None):
            r = row(g, tr(title), tr(detail), action)
            icon = Gtk.Image.new_from_icon_name('object-select-symbolic' if good is True else
                       'dialog-warning-symbolic' if good is False else 'dialog-information-symbolic')
            icon.add_css_class('success' if good is True else 'warning' if good is False else 'dim-label')
            r.add_prefix(icon)
        def goto(page):
            self.stack.set_visible_child_name(tr(page))
        def catalog():
            goto('Aplicaciones')
            self.scan_apps()
        g = group(body, tr('Comprobaciones'))
        guest = data['guest']
        checkrow(g, 'macOS', {'running':'macOS en marcha','stopped':'macOS detenido',
                            'offline':'Servicio sin conexión','unknown':'No se pudo consultar WSM'}[guest],
                 guest == 'running', act('Ir a Resumen', lambda:goto('Resumen')) if guest != 'running' else None)
        deps = data['dependencies']
        command = 'sudo apt install rclone fuse3 openssh-client iproute2 psmisc'
        def copy_command():
            win.get_clipboard().set(command)
        checkrow(g, 'Dependencias', 'Dependencias disponibles' if deps else 'Faltan dependencias',
                 deps, None if deps else button(tr('Copiar comando'),copy_command))
        trust = data['trust']
        checkrow(g, 'Identidad SSH', {'registered':'Identidad SSH registrada','missing':'Actualiza el catálogo para registrar la identidad SSH.',
                                     'unsafe':'Revisa el registro y verifica la huella antes de continuar.',
                                     'unknown':'No se pudo consultar la identidad SSH.'}[trust],
                 trust == 'registered', act('Actualizar catálogo',catalog) if trust == 'missing' and guest == 'running'
                 else act('Ayuda de permisos',self.reverse_help) if trust != 'registered' else None)
        ssh = data['ssh']
        checkrow(g, 'Conexión SSH', {'verified':'Identidad del servidor verificada','failed':'No se verificó la conexión SSH. Revisa WSM, el puerto local y la identidad.',
                                     'unchecked':'Pendiente de las comprobaciones anteriores.'}[ssh],
                 True if ssh == 'verified' else False if ssh == 'failed' else None,
                 act('Ayuda de permisos',self.reverse_help) if ssh == 'failed' else None)
        target = data['target']
        target_text = {'ready':'Carpeta disponible para conectar','mounted':'Montaje del gestor detectado',
                       'foreign':'Montaje ajeno en ~/Mac. No se modificará desde el gestor.',
                       'occupied':'La carpeta ~/Mac no está vacía. No se montará sobre tus archivos.',
                       'unsafe':'La ruta ~/Mac no es una carpeta segura.','unknown':'No se pudo consultar el montaje.'}
        checkrow(g, '~/Mac',target_text[target], target in ('ready','mounted') and not data.get('mode_mismatch'),
                 act('Ayuda de permisos',self.reverse_help) if target not in ('ready','mounted') else None)
        g = group(body, tr('Archivos compartidos · Ubuntu → macOS'))
        forward = data['forward']
        checkrow(g, 'Acceso desde Finder', {'on':'Acceso de lectura y escritura activo','off':'Acceso desactivado',
                                            'unknown':'Estado desconocido. Comprueba WSM y pulsa Refrescar datos.'}[forward],
                 True if forward == 'on' else None, act('Abrir configuración',lambda:goto('Configuración')))
        g = group(body, tr('Archivos compartidos · macOS → Ubuntu'))
        if data['kind'] == 'owned':
            if data.get('mode_mismatch'):
                checkrow(g, 'Montaje existente', 'Los permisos reales no coinciden con los solicitados. Desconecta el montaje y comprueba los permisos.', False)
            else:
                checkrow(g, 'Montaje existente', 'Comprueba SFTP y los permisos de las carpetas seleccionadas.',
                         True, act('Comprobar carpetas',self.reverse_diagnose))
            checkrow(g, 'Desconectar de forma segura', 'Cierra los archivos antes de desconectar o apagar macOS.',
                     None, act('Desconectar',lambda:self.reverse_toggle() if self.reverse.status()['kind']=='owned' else self.reverse_refresh()))
        elif target == 'ready' and ssh == 'verified':
            checkrow(g, 'Listo para conectar', 'Se utilizarán las carpetas seleccionadas y solo lectura.',
                     True, act('Conectar en solo lectura',self.assistant_connect))
        else:
            checkrow(g, 'Conexión pendiente', 'Resuelve las comprobaciones anteriores y vuelve a comprobar.',None)
        buttons = box(False,10)
        buttons.set_halign(Gtk.Align.END)
        buttons.set_margin_end(20)
        buttons.set_margin_top(12)
        buttons.set_margin_bottom(16)
        buttons.append(act('Comprobar de nuevo',self.open_assistant))
        buttons.append(button(tr('Cerrar'),win.close,'suggested-action'))
        outer.append(Gtk.Separator())
        outer.append(buttons)
        win.present()
        return win

    def reverse_help(self):
        heading = tr('Ayuda de permisos')
        win = Adw.Window(transient_for=self, modal=True, **self.dialog_size(660, 680), title=heading)
        outer = box(space=0)
        win.set_content(outer)
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(title=heading))
        outer.append(header)
        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        outer.append(scroll)
        body = box(space=18)
        scroll.set_child(body)
        for side in ('start', 'end', 'top', 'bottom'):
            getattr(body, 'set_margin_'+side)(20)

        def icon(name, style='', size=22):
            image = Gtk.Image.new_from_icon_name(name)
            image.set_pixel_size(size)
            if style:
                image.add_css_class(style)
            return image

        guide = []
        def item(g, title, detail, name, style='', action=None, include=True):
            r = row(g, title, detail, action)
            r.add_prefix(icon(name, style))
            if include:
                guide.append(title+'\n'+detail)
            return r

        intro = box(False, 14)
        intro.append(icon('folder-remote-symbolic', 'accent', 48))
        words = box(space=4)
        title = label(tr('Accede a tus archivos de macOS'), 'title-2')
        summary = label(tr('Consulta el estado y configura los permisos necesarios para abrir las carpetas en Ubuntu.'), 'dim-label')
        for widget in (title, summary):
            widget.set_selectable(False)
            words.append(widget)
        intro.append(words)
        body.append(intro)

        g = group(body, tr('Estado actual'))
        try:
            info = self.reverse.status()
        except Exception:
            info = None
        if info is not None:
            owned = info['kind'] == 'owned'
            if info.get('mode_mismatch'):
                item(g, '~/Mac', tr('Los permisos reales no coinciden con los solicitados. Desconecta el montaje y comprueba los permisos.'),
                     'dialog-warning-symbolic', 'warning', include=False)
            elif owned:
                state = tr('Conectado · Solo lectura') if info['readonly'] else tr('Conectado · Lectura y escritura')
                item(g, state, '~/Mac', 'object-select-symbolic', 'success', include=False)
            elif info['kind'] == 'off':
                item(g, tr('Sin conexión'), tr('Conecta desde Configuración cuando macOS esté listo.'),
                     'network-offline-symbolic', 'dim-label', include=False)
            else:
                item(g, tr('Montaje ajeno en ~/Mac'), tr('No se modificará desde el gestor.'),
                     'dialog-warning-symbolic', 'warning', include=False)
            if info['trusted']:
                item(g, tr('Identidad SSH registrada'), tr('La identidad se verifica al conectar.'),
                     'changes-prevent-symbolic', 'success', include=False)
            else:
                detail = tr('Revisa el registro y verifica la huella antes de continuar.') if info.get('trust_present') else tr('Actualiza el catálogo para registrar la identidad SSH.')
                item(g, tr('Revisar identidad SSH'), detail, 'dialog-warning-symbolic', 'warning', include=False)
            if info['available']:
                item(g, tr('Dependencias disponibles'), 'rclone · FUSE · SSH · ss',
                     'object-select-symbolic', 'success', include=False)
            else:
                item(g, tr('Faltan dependencias'), tr('Consulta el comando de instalación más abajo.'),
                     'dialog-warning-symbolic', 'warning', include=False)
        else:
            owned = False
            item(g, tr('No se pudo consultar el montaje.'), tr('Puedes consultar la guía sin conexión.'),
                 'dialog-warning-symbolic', 'warning', include=False)

        g = group(body, tr('Conexión y acceso'))
        item(g, tr('Prepara macOS'), tr('Arranca macOS y espera a que esté listo.'), 'computer-symbolic')
        item(g, tr('Registra la identidad SSH'),
             tr('Usa Actualizar catálogo en Aplicaciones para registrar la clave SSH de macOS. Si cambia, verifica su identidad antes de continuar.'),
             'changes-prevent-symbolic')
        def diagnose():
            win.close()
            self.reverse_diagnose()
        action = button(tr('Comprobar carpetas'), diagnose) if owned else None
        item(g, tr('Selecciona y comprueba las carpetas'),
             tr('En Configuración, selecciona las carpetas, conecta en solo lectura y usa Comprobar carpetas.'),
             'folder-symbolic', action=action)

        g = group(body, tr('Permisos en macOS'))
        item(g, tr('Escritorio, Documentos y Descargas'),
             tr('Si aparece Protegida por macOS, abre Ajustes del Sistema → General → Compartir → Sesión remota (Información).'),
             'folder-documents-symbolic')
        item(g, tr('Acceso total al disco'),
             tr('Permitir el acceso total al disco a los usuarios remotos amplía los permisos de todos los usuarios remotos autorizados. Actívalo solo si necesitas acceder a carpetas protegidas. El gestor no cambia este permiso.'),
             'dialog-warning-symbolic', 'warning')

        g = group(body, tr('Uso seguro'))
        item(g, tr('Solo lectura'),
             tr('Es el modo recomendado. La conexión automática solo usa este modo.'),
             'changes-prevent-symbolic')
        item(g, tr('Lectura y escritura'),
             tr('Requiere confirmación. Edita una copia local y vuelve a copiarla; cierra los archivos antes de desconectar o apagar macOS.'),
             'document-edit-symbolic')

        g = group(body, tr('Dependencias en Ubuntu'))
        command = 'sudo apt install rclone fuse3 openssh-client iproute2 psmisc'
        def copy_command():
            win.get_clipboard().set(command)
            copy_btn.set_label(tr('Copiado'))
        copy_btn = button(tr('Copiar comando'), copy_command)
        item(g, tr('Instala solo si faltan componentes'), command, 'utilities-terminal-symbolic', action=copy_btn)
        guide_text = heading+'\n\n'+'\n\n'.join(guide)

        buttons = box(False, 10)
        buttons.set_halign(Gtk.Align.END)
        buttons.set_margin_end(20)
        buttons.set_margin_top(12)
        buttons.set_margin_bottom(16)
        def copy_guide():
            win.get_clipboard().set(guide_text)
            copy_all.set_label(tr('Copiado'))
        copy_all = button(tr('Copiar guía'), copy_guide)
        close = button(tr('Cerrar'), win.close, 'suggested-action')
        buttons.append(copy_all)
        buttons.append(close)
        outer.append(Gtk.Separator())
        outer.append(buttons)
        win.set_focus(close)
        win.present()
        return win

    def busy_mount_dialog(self, error, retry=False):
        heading = tr('El volumen Mac está en uso')
        win = Adw.Window(transient_for=self, modal=True, **self.dialog_size(560, 460), title=heading)
        outer = box(space=0)
        win.set_content(outer)
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(title=heading))
        outer.append(header)
        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        outer.append(scroll)
        body = box(space=16)
        scroll.set_child(body)
        for side in ('start','end','top','bottom'):
            getattr(body,'set_margin_'+side)(20)
        intro = box(False, 12)
        icon = Gtk.Image.new_from_icon_name('dialog-warning-symbolic')
        icon.set_pixel_size(40)
        icon.add_css_class('warning')
        intro.append(icon)
        words = box(space=4)
        for message, style in (
            (tr('El volumen sigue conectado'), 'title-2'),
            (tr('Cierra los archivos o las ventanas que estén usando ~/Mac. No se cerrará ningún proceso ni se forzará el desmontaje.'), 'body'),
        ):
            item = label(message, style)
            item.set_selectable(False)
            words.append(item)
        intro.append(words)
        body.append(intro)

        g = group(body, tr('Procesos detectados'))
        g.set_description(tr('Lista orientativa de hasta 24 procesos visibles para tu usuario.'))
        if error.processes:
            for pid, name in error.processes:
                r = row(g, name, 'PID '+str(pid))
                r.add_prefix(Gtk.Image.new_from_icon_name('application-x-executable-symbolic'))
        else:
            r = row(g, tr('No se pudieron identificar procesos'),
                    tr('Puede haber aplicaciones no visibles o un acceso temporal al volumen.'))
            r.add_prefix(Gtk.Image.new_from_icon_name('dialog-information-symbolic'))

        if not retry:
            note = label(tr('La operación solicitada se ha interrumpido. Desconecta los archivos y vuelve a solicitarla.'), 'dim-label')
            note.set_selectable(False)
            body.append(note)
        command = 'sudo fuser -vmM -- "$HOME/Mac"'
        g = group(body, tr('Diagnóstico adicional'))
        def copy_command():
            win.get_clipboard().set(command)
            copy_btn.set_label(tr('Copiado'))
        copy_btn = button(tr('Copiar comando'), copy_command)
        row(g, tr('Consultar procesos con permisos de administrador'),
            command, copy_btn)
        buttons = box(False, 10)
        buttons.set_halign(Gtk.Align.END)
        buttons.set_margin_start(20)
        buttons.set_margin_end(20)
        buttons.set_margin_top(12)
        buttons.set_margin_bottom(16)

        def copy_details():
            details = [tr('El volumen sigue conectado'), error.diagnostic, command]
            win.get_clipboard().set('\n'.join(details))
            copy_all.set_label(tr('Copiado'))
        copy_all = button(tr('Copiar resumen'), copy_details)
        close = button(tr('Cerrar'), win.close, '' if retry else 'suggested-action')
        buttons.append(copy_all)
        buttons.append(close)
        if retry:
            def again():
                win.close()
                # Retry only this same mount; never re-run a different operation.
                self.task(tr('Desconectando archivos'),
                          lambda: self.reverse.disconnect(expected=error.mount), check=False)
            buttons.append(button(tr('Reintentar'), again, 'suggested-action'))
        outer.append(Gtk.Separator())
        outer.append(buttons)
        win.set_focus(close)
        win.present()
        return win

    def request_reverse(self, switch, desired):
        if self.rev_sync:
            return False
        # Keep the actual state until the backend confirms a mount/unmount.
        self.rev_sync = True
        try:
            switch.set_active(switch.get_state())
        finally:
            self.rev_sync = False
        self.reverse_toggle(desired)
        return True

    def reverse_toggle(self, desired=None):
        if self.busy or self.rev_auto_busy or self.update_restart_required:
            return
        try:
            info = self.reverse.status()
        except Exception as e:
            self.report('Error', e)
            self.reverse_refresh()
            return
        if desired is not None and (info['kind'] not in ('off','owned') or
                                    desired == (info['kind'] == 'owned')):
            self.paint_reverse(info)
            return
        if info['kind'] == 'owned':
            def stop():
                # Explicit disconnect disables auto reconnect until enabled again.
                self.reverse.save_preferences(False, self.reverse.preferences()['folders'])
                return self.reverse.disconnect()
            self.confirm(tr('¿Desconectar los archivos de macOS?'),
                         tr('Cierra los archivos abiertos. La conexión automática también se desactivará.'),
                         lambda: self.task(tr('Desconectando archivos'), stop, check=False))
        elif info['kind'] == 'off':
            folders = self.reverse_selection()
            readonly = self.rev_mode.get_selected() == 0
            def connect():
                self.rev_wait_off = False
                self.rev_results = {}
                self.task(tr('Conectando archivos'), lambda: self.reverse.connect(readonly, folders), check=False)
            if readonly:
                connect()
            else:
                self.confirm(tr('¿Permitir escritura desde Ubuntu?'),
                    tr('Podrás modificar y borrar archivos de las carpetas elegidas. Sin caché de escritura: copia los archivos localmente para editarlos y vuelve a copiarlos. Cierra todas las operaciones antes de desconectar.'), connect)

    def reverse_open(self):
        try:
            info = self.reverse.status()
            if info.get('mode_mismatch'):
                raise RuntimeError(tr('Los permisos reales no coinciden con los solicitados. Desconecta el montaje y comprueba los permisos.'))
            if info['kind'] != 'owned':
                raise RuntimeError(tr('Conecta primero los archivos de macOS desde este gestor.'))
            Gio.AppInfo.launch_default_for_uri(self.reverse.target.as_uri(), None)
        except Exception as e:
            self.report('Error', e)

    def reverse_diagnose(self):
        def done(data, err):
            if err:
                self.report('Error', err)
            else:
                self.rev_results = data
                self.rev_expander.set_expanded(True)
                self.paint_reverse(self.reverse.status())
                count = sum(x == 'ok' for x in data.values())
                self.toast(f"{count}/{sum(x != 'excluded' for x in data.values())} "+tr('carpetas accesibles'))
        self.task(tr('Comprobando carpetas'), self.reverse.diagnose, check=False, finish=done)

    def paint_reverse(self, info):
        kind = info['kind']
        owned = kind == 'owned'
        off = kind == 'off'
        if self.rev_kind != kind:
            self.rev_results = {}
        self.rev_kind = kind
        mismatch = info.get('mode_mismatch', False)
        if mismatch:
            self.rev_results = {}
            status = tr('Los permisos reales no coinciden con los solicitados. Desconecta el montaje y comprueba los permisos.')
            icon, style = 'dialog-warning-symbolic', 'warning'
        elif owned:
            status = tr('Conectado · Solo lectura') if info['readonly'] else tr('Conectado · Lectura y escritura')
            icon, style = 'object-select-symbolic', 'success'
        elif not off:
            status = tr('Montaje ajeno en ~/Mac. Desconéctalo manualmente desde Archivos.')
            icon, style = 'dialog-warning-symbolic', 'warning'
        elif not info['available']:
            status = tr('Faltan rclone o fuse3. Consulta Ayuda de permisos.')
            icon, style = 'dialog-warning-symbolic', 'warning'
        elif not info['trusted']:
            if info.get('trust_present'):
                status = tr('La identidad SSH existente no es segura o está vacía. Revisa su propietario y permisos; no la sustituyas sin verificar la huella.')
                icon, style = 'dialog-warning-symbolic', 'warning'
            else:
                status = tr('Actualiza el catálogo para registrar la identidad SSH.')
                icon, style = 'dialog-information-symbolic', 'accent'
        else:
            status = tr('Sin conexión')
            icon, style = 'network-offline-symbolic', 'dim-label'
        self.rev_icon.set_from_icon_name(icon)
        for css in ('success','warning','accent','dim-label'):
            self.rev_icon.remove_css_class(css)
        self.rev_icon.add_css_class(style)
        if self.rev_auto_busy:
            status = tr('Conectando automáticamente…')
        self.rev_status.set_subtitle(GLib.markup_escape_text(status))
        self.rev_status.set_tooltip_text(None)
        self.rev_connect.set_sensitive(not self.rev_auto_busy and (owned or
            (off and info['available'] and info['trusted'])))
        self.rev_open.set_sensitive(owned and not mismatch and not self.rev_auto_busy)
        self.rev_diag.set_sensitive(owned and not mismatch and not self.rev_auto_busy)
        self.rev_mode.set_sensitive(off and not self.rev_auto_busy)
        self.rev_auto.set_sensitive(not mismatch and not self.rev_auto_busy and (off or (owned and info['readonly'])))
        settings = self.reverse.preferences()
        self.rev_sync = True
        try:
            self.rev_connect.set_active(owned)
            self.rev_connect.set_state(owned)
            self.rev_auto.set_active(settings['auto'])
            if owned:
                self.rev_mode.set_selected(0 if info['readonly'] else 1)
            for f, c in self.rev_checks.items():
                c.set_sensitive(off and not self.rev_auto_busy)
                c.set_active(f in (info['folders'] if owned else settings['folders']))
                code = self.rev_results.get(f, 'excluded' if not c.get_active() else '')
                labels = {'ok':tr('Acceso disponible'), 'protected':tr('Protegida por macOS'),
                          'error':tr('No se pudo acceder'), 'excluded':tr('No compartida'),
                          '':tr('Sin comprobar')}
                self.rev_rows[f].set_subtitle(labels[code])
        finally:
            self.rev_sync = False

    def reverse_refresh(self):
        try:
            info = self.reverse.status()
            self.paint_reverse(info)
            return info
        except Exception as e:
            self.rev_status.set_subtitle(tr('No se pudo consultar el montaje.'))
            self.rev_status.set_tooltip_text(str(e))
            self.rev_connect.set_sensitive(False)
            self.rev_open.set_sensitive(False)
            self.rev_diag.set_sensitive(False)

    def reverse_tick(self):
        if self.update_closed or self.update_restart_required:
            return False
        if self.busy or self.rev_auto_busy:
            return True
        info = self.reverse_refresh()
        if info is None:
            return True
        settings = self.reverse.preferences()
        if (getattr(self, 'testing', False) or not settings['auto'] or
                self.rev_mode.get_selected() != 0 or time.monotonic() < self.rev_next_auto):
            return True
        if info['kind'] != 'off' or not info['available'] or not info['trusted']:
            return True
        self.rev_auto_busy = True
        self.rev_next_auto = time.monotonic() + 30
        self.paint_reverse(info)
        def run_auto():
            self.reverse.check()
            active = self.reverse.running().get('running')
            if self.rev_wait_off:
                if active is False or (active is None and m.probe_resources()[1]):
                    self.rev_wait_off = False
                return None
            if active is True:
                return self.reverse.connect(True, settings['folders'])
            return None
        def done(out, err):
            self.rev_auto_busy = False
            self.rev_next_auto = time.monotonic() + 30
            self.reverse_refresh()
            if err and self.rev_kind == 'off':
                self.rev_status.set_subtitle(tr('Conexión automática pendiente. Se volverá a intentar.'))
                self.rev_status.set_tooltip_text(err)
            elif out:
                self.toast(out)
        worker(run_auto, done)
        return True

    def nav_group(self, title):
        heading = Gtk.ListBoxRow(selectable=False, activatable=False, focusable=False)
        text = label(title, 'heading')
        text.set_selectable(False)
        text.set_margin_start(12)
        text.set_margin_top(14)
        text.set_margin_bottom(4)
        heading.set_child(text)
        self.nav.append(heading)

    def nav_selected(self, _, item):
        if item is not None and item in self.nav_rows.values():
            name = next(key for key, value in self.nav_rows.items() if value == item)
            if self.stack.get_visible_child_name() != name:
                self.stack.set_visible_child_name(name)

    def nav_sync(self, *_):
        name = self.stack.get_visible_child_name()
        self.window_title.set_title(name if name and self.sections.get_visible() else tr('Mantenimiento WSM'))
        item = self.nav_rows.get(name)
        if item is not None and self.nav.get_selected_row() != item:
            self.nav.select_row(item)

    def edit_location(self):
        picker = Gtk.FileChooserNative(title=tr('Elegir la carpeta que contendrá backups'),
            transient_for=self, modal=True, action=Gtk.FileChooserAction.SELECT_FOLDER,
            accept_label=tr('Continuar'), cancel_label=tr('Cancelar'))
        picker.set_current_folder(Gio.File.new_for_path(str(m.back.parent)))
        def selected(dialog, response):
            file = dialog.get_file() if response == Gtk.ResponseType.ACCEPT else None
            dialog.destroy()
            if not file:
                return
            parent = file.get_path()
            if not parent:
                return self.report('Error', tr('Se requiere el mismo volumen'))
            title = tr('Mover directorio de copias')
            def move(report):
                if self.reverse.status()['kind'] != 'off':
                    raise RuntimeError(tr('Desconecta los archivos de macOS antes de mover las copias.'))
                return m.move_backups(parent, report)
            def done(out, err):
                for item in self.back_rows:
                    item.set_subtitle(GLib.markup_escape_text(str(m.back)))
                    item.set_tooltip_text(str(m.back))
                self.set_copies([])
                self.result(title, out, err)
            message = tr('Con macOS y WSM apagados, se moverá todo el directorio, incluidos archivos de GNOME. La máquina y su disco seguirán donde están. Elige el mismo volumen y un destino sin backups.')
            self.confirm(title, message + '\n\n' + str(m.back) + '\n→ ' + os.path.join(parent, 'backups'),
                         lambda: self.task(title, move, finish=done, tracked=True))
        picker.connect('response', selected)
        picker.show()

    def active_location(self, parent, backups=False):
        g = group(parent, tr('Destino') if backups else tr('Ubicación de la máquina activa'))
        locations = (
            (tr('Carpeta activa de WSM'), m.vm, m.vm),
            (tr('Disco virtual activo'), m.vm/'disk.qcow2', None),
            (tr('Directorio de copias'), m.back, m.back))
        for title, path, folder in (locations[-1:] if backups else locations):
            editable = path == m.back
            item = row(g, title, str(path))
            item.set_subtitle_lines(1)
            item.set_tooltip_text(str(path))
            copy = Gtk.Button(icon_name='edit-copy-symbolic', valign=Gtk.Align.CENTER)
            copy.add_css_class('flat')
            copy.set_tooltip_text(tr('Copiar ruta') + ' · ' + title)
            copy.connect('clicked', lambda _, target=path, live=editable: self.copy_location(m.back if live else target))
            item.add_suffix(copy)
            if editable:
                self.back_rows.append(item)
                edit = Gtk.Button(icon_name='document-edit-symbolic', valign=Gtk.Align.CENTER)
                edit.add_css_class('flat')
                edit.set_tooltip_text(tr('Mover directorio de copias'))
                edit.connect('clicked', lambda _: self.edit_location())
                item.add_suffix(edit)
            if folder is not None:
                open_folder = Gtk.Button(icon_name='folder-open-symbolic', valign=Gtk.Align.CENTER)
                open_folder.add_css_class('flat')
                open_folder.set_tooltip_text(tr('Abrir carpeta') + ' · ' + title)
                open_folder.connect('clicked', lambda _, target=folder, live=editable: self.openpath(m.back if live else target))
                item.add_suffix(open_folder)
                item.set_activatable_widget(open_folder)
            else:
                item.set_activatable_widget(copy)

    def copy_location(self, path):
        self.get_clipboard().set(str(path))
        self.toast(tr('Ruta copiada'))

    def page(self, name, wide=False, icon='folder-symbolic'):
        s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        c = Adw.Clamp(maximum_size=1480 if wide else 940, tightening_threshold=1120 if wide else 760)
        s.set_child(c)
        v = box(space=14)
        c.set_child(v)
        for edge in ['start', 'end', 'top', 'bottom']:
            getattr(v, 'set_margin_' + edge)(20)
        self.stack.add_titled(s, name, name)
        item = Gtk.ListBoxRow()
        line = box(False, 10)
        line.set_margin_start(8)
        line.set_margin_end(8)
        line.set_margin_top(8)
        line.set_margin_bottom(8)
        line.append(Gtk.Image.new_from_icon_name(icon))
        title = label(name)
        title.set_selectable(False)
        line.append(title)
        item.update_property([Gtk.AccessibleProperty.LABEL], [name])
        item.set_child(line)
        self.nav_rows[name] = item
        self.nav.append(item)
        return v

    def close_check(self, *_):
        if self.busy or self.rev_auto_busy:
            self.notice.set_label(tr('Espera a que termine la operación antes de cerrar.'))
            return True
        if self.resources_dirty():
            def discard():
                if self.busy or self.rev_auto_busy:
                    self.notice.set_label(tr('Espera a que termine la operación antes de cerrar.'))
                    return
                self.release_catalog()
                self.destroy()
            self.confirm(tr('¿Cerrar sin guardar los cambios?'),
                         tr('Se perderán los ajustes pendientes de procesadores, memoria o pantalla.'), discard)
            return True
        self.release_catalog()
        return False

    def release_catalog(self):
        # A GTK callback can retain a closed window in a long-lived application.
        # Do not keep launchers, cards or decoded icons alive along with it.
        self.update_closed = True
        self.icon_epoch += 1
        self.app_index = None
        self.found = []
        self.app_groups = []
        self.quick_available = {}
        self.quick_buttons = {}
        self.favorite_buttons = {}
        self.images = {}
        self.cards = {}
        self.icons = {}
        for parent in (self.applist, self.quick):
            while child := parent.get_first_child():
                parent.remove(child)

    def confirm(self, title, msg, fn, destructive=False):
        modern = hasattr(Adw, 'AlertDialog')
        d = Adw.AlertDialog(heading=title, body=msg) if modern else Adw.MessageDialog(transient_for=self, heading=title, body=msg)
        d.add_response('no', tr('Cancelar'))
        d.add_response('yes', tr('Eliminar definitivamente') if destructive else tr('Continuar'))
        if destructive:
            d.set_response_appearance('yes', Adw.ResponseAppearance.DESTRUCTIVE)
        d.set_default_response('no')
        d.set_close_response('no')
        d.connect('response', lambda _, r: fn() if r == 'yes' else None)
        if modern:
            d.present(self)
        else:
            d.present()

    def toast(self, text, icon='object-select-symbolic'):
        line = box(False, 8)
        line.append(Gtk.Image.new_from_icon_name(icon))
        line.append(Gtk.Label(label=text, wrap=True, max_width_chars=42))
        toast = Adw.Toast.new(text)
        toast.set_custom_title(line)
        toast.set_timeout(4)
        self.overlay.add_toast(toast)

    def visual_report(self, title, data):
        versions=isinstance(data,list)
        heading=tr('Comparación de versiones') if versions else tr('Diagnóstico de WSM')
        win=Adw.Window(transient_for=self,modal=True,**self.dialog_size(620, 520),title=heading)
        outer=box(space=0)
        win.set_content(outer)
        bar=Adw.HeaderBar()
        bar.set_title_widget(Adw.WindowTitle(title=heading))
        outer.append(bar)
        scroll=Gtk.ScrolledWindow(vexpand=True,hscrollbar_policy=Gtk.PolicyType.NEVER)
        outer.append(scroll)
        body=box(space=16)
        scroll.set_child(body)
        for side in ('start','end','top','bottom'):getattr(body,'set_margin_'+side)(20)
        def entry(g,name,sub,kind,action=None):
            r=row(g,name,sub,action)
            icon=Gtk.Image.new_from_icon_name({'success':'object-select-symbolic','warning':'dialog-warning-symbolic','error':'dialog-error-symbolic','accent':'dialog-information-symbolic'}[kind])
            icon.add_css_class(kind)
            r.add_prefix(icon)
        if versions:
            body.append(label(tr('Código fuente local y GitHub'),'title-2'))
            body.append(label(tr('Se compara el código, no los binarios instalados. No se modifican archivos.'),'dim-label'))
            states={'same':('success',tr('Misma revisión')),'ahead':('accent',tr('Hay cambios posteriores en GitHub')),'local':('accent',tr('La copia local está más adelantada')),'different':('warning',tr('Revisiones distintas. Revisa el historial.')),'unknown':('warning',tr('No se pudo comparar'))}
            lines=[]
            for item in data:
                kind,status=states[item['state']]
                g=group(body,item['repo']+' · '+item['branch'])
                detail=tr('Local')+'  '+item['local'][:10]+'     GitHub  '+item['remote'][:10]
                link=button(tr('Ver historial') if item['remote']!='—' else 'GitHub',lambda url=item['link']:Gio.AppInfo.launch_default_for_uri(url,None))
                entry(g,status,detail,kind,link)
                lines.append('\n'.join([item['repo'],status,item['local'],item['remote']]))
                if item['detail']:
                    exp=Gtk.Expander(label=tr('Detalles técnicos'))
                    exp.set_child(label(item['detail'],'caption'))
                    body.append(exp)
            text='\n'.join(lines)
        else:
            text=str(data)
            rows=m.diagnostics(text)
            count=sum(k.lower()=='ok' for k,n,d in rows)
            if rows:
                notes = sum(k.lower() in ('note', 'info') for k, _, _ in rows)
                summary = tr('Correctas: {ok} · Notas: {notes} · Por revisar: {other}').format(
                    ok=count, notes=notes, other=len(rows)-count-notes)
                body.append(label(summary,'title-2'))
                g=group(body,tr('Componentes'))
                for k,n,d in rows:
                    kind={'ok':'success','note':'accent','info':'accent','warn':'warning','warning':'warning'}.get(k.lower(),'error')
                    title_text, detail = idioma.doctor_row(k, n, d)
                    entry(g, title_text, detail, kind)
            exp=Gtk.Expander(label=tr('Informe original de WSM'),expanded=not bool(rows))
            raw=label(text)
            raw.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
            exp.set_child(raw)
            body.append(exp)
            # Keep raw doctor output on screen. Copy only aggregate results.
            text = heading + '\n' + (summary if rows else tr('Sin resultados.'))
        buttons=box(False,10)
        buttons.set_halign(Gtk.Align.END)
        buttons.set_margin_end(18);buttons.set_margin_bottom(16)
        copier=button(tr('Copiar resumen'),lambda:(self.get_clipboard().set(text),copier.set_label(tr('Copiado'))))
        buttons.append(copier);buttons.append(button(tr('Cerrar'),win.close,'suggested-action'))
        outer.append(buttons)
        win.present()

    def report(self, title, msg):
        if isinstance(msg,list) or title==tr('Diagnosticando'):
            return self.visual_report(title,msg)
        if title in (tr('Copias'), tr('Nombre de copia')):
            self.toast(str(msg), 'dialog-warning-symbolic')
            return
        text = str(msg).strip() or tr('Sin datos disponibles.')
        error = title == 'Error'
        headings = {tr('Diagnosticando'): tr('Diagnóstico de WSM'), tr('Consultando GitHub'): tr('Comparación de versiones')}
        heading = tr('No se pudo completar la operación') if error else headings.get(title, title)
        w = Adw.Window(transient_for=self, modal=True, **self.dialog_size(480 if error else 640, 380 if error else 450), title=heading)
        v = box(space=0)
        w.set_content(v)
        bar = Adw.HeaderBar()
        bar.set_title_widget(Adw.WindowTitle(title=tr('Mantenimiento WSM') if error else heading))
        v.append(bar)
        body = box(space=16)
        v.append(Gtk.ScrolledWindow(child=body, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        body.set_margin_start(22)
        body.set_margin_end(22)
        body.set_margin_top(16)
        body.set_margin_bottom(20)
        if error:
            icon = Gtk.Image.new_from_icon_name('dialog-warning-symbolic')
            icon.set_pixel_size(40)
            icon.add_css_class('warning')
            body.append(icon)
            heading_label = label(heading, 'title-3')
            heading_label.set_selectable(False)
            body.append(heading_label)
        # Keep the entire report (including recovery paths) in one scroll area.
        body.append(label(text))
        buttons = box(False, 10)
        buttons.set_halign(Gtk.Align.END)

        def copy():
            self.get_clipboard().set(text)
            copier.set_label(tr('Copiado'))
        copier = button(tr('Copiar detalles'), copy)
        buttons.append(copier)
        buttons.append(button(tr('Cerrar'), w.close, 'suggested-action'))
        self.dialog_actions(v, buttons)
        w.set_focus(buttons.get_last_child())
        w.present()
        return w

    @staticmethod
    def dialog_actions(parent, buttons):
        buttons.set_margin_end(18)
        buttons.set_margin_top(12)
        buttons.set_margin_bottom(16)
        parent.append(Gtk.Separator())
        parent.append(buttons)

    def result(self, title, out, err):
        if isinstance(err, MountBusy):
            return self.busy_mount_dialog(err, retry=title == tr('Desconectando archivos'))
        if err:
            self.report('Error', err)
        elif title in (tr('Diagnosticando'), tr('Consultando GitHub')):
            self.report(title, out or tr('Sin resultados.'))
        elif title in (tr('Restauración'), tr('Copiando y verificando')):
            toast = Adw.Toast.new(tr('Máquina restaurada') if title == tr('Restauración') else tr('Copia creada y verificada'))
            toast.set_timeout(8)
            toast.set_button_label(tr('Ver carpeta'))
            toast.connect('button-clicked', lambda *_: self.openpath(m.back))
            self.overlay.add_toast(toast)
        elif out:
            self.toast(str(out))

    def build_progress_panel(self, parent):
        self.progress_panel = box(space=0)
        self.progress_panel.add_css_class('card')
        self.progress_panel.set_margin_start(16)
        self.progress_panel.set_margin_end(16)
        self.progress_panel.set_margin_top(12)
        self.progress_panel.set_margin_bottom(12)
        content = box(space=10)
        for side in ('start', 'end', 'top', 'bottom'):
            getattr(content, 'set_margin_' + side)(14)
        self.progress_panel.append(content)

        header = box(False, 12)
        content.append(header)
        icon = Gtk.Image.new_from_icon_name('system-run-symbolic')
        icon.set_pixel_size(24)
        icon.set_valign(Gtk.Align.CENTER)
        header.append(icon)
        description = box(space=3)
        description.set_hexpand(True)
        header.append(description)
        self.task_heading = label('', 'heading')
        self.task_phase = label('', 'dim-label')
        self.task_phase.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        description.append(self.task_heading)
        description.append(self.task_phase)
        self.task_observation = label('')
        self.task_observation.set_selectable(False)
        description.append(self.task_observation)
        self.task_percent = label('', 'title-2')
        self.task_percent.set_halign(Gtk.Align.END)
        self.task_percent.set_valign(Gtk.Align.CENTER)
        header.append(self.task_percent)

        self.progress = Gtk.ProgressBar(visible=False, show_text=False)
        content.append(self.progress)
        times = box(False, 24)
        times.set_homogeneous(True)
        content.append(times)
        for caption, attr in ((tr('Tiempo transcurrido'), 'task_elapsed'),
                              (tr('Restante estimado de la fase'), 'task_remaining')):
            column = box(space=3)
            column.append(label(caption, 'dim-label'))
            value = label('', 'heading')
            value.add_css_class('numeric')
            column.append(value)
            setattr(self, attr, value)
            times.append(column)
        for widget in (self.task_heading, self.task_phase, self.task_percent,
                       self.task_elapsed, self.task_remaining):
            widget.set_selectable(False)
        self.task_percent.add_css_class('numeric')
        self.task_percent.add_css_class('accent')
        self.task_indeterminate = True
        self.progress_panel.set_visible(False)
        parent.append(self.progress_panel)

    def paint_task_progress(self, title, message, fraction, elapsed, phase_elapsed):
        def duration(seconds):
            seconds = max(0, int(seconds))
            return f'{seconds//3600:02}:{seconds//60%60:02}:{seconds%60:02}'

        self.task_heading.set_label(title)
        self.task_phase.set_label(message if message != title else '')
        self.task_phase.set_visible(message != title)
        self.task_elapsed.set_label(duration(elapsed))
        remaining = tr('Sin estimación')
        if fraction is None:
            if not self.task_indeterminate:
                self.progress.set_fraction(0)
            self.task_indeterminate = True
            self.task_percent.set_label(tr('En curso'))
            self.task_percent.remove_css_class('accent')
            self.progress.pulse()
        else:
            self.task_indeterminate = False
            self.progress.set_fraction(fraction)
            percent = 100 if fraction == 1 else min(99, round(100 * fraction))
            self.task_percent.set_label(tr('Fase: ') + f'{percent}%')
            self.task_percent.add_css_class('accent')
            if fraction == 1:
                remaining = duration(0)
            elif fraction >= 0.05 and phase_elapsed >= 2:
                remaining = duration(max(1, phase_elapsed*(1-fraction)/fraction))
        self.task_remaining.set_label(remaining)

    def observe_launch(self, token, title):
        self.state.set_tooltip_text(None)
        self.status_text(title, 'warning')
        self.usage.set_subtitle(tr('Comprobando QEMU…'))
        self.task_observation.set_label(tr('Comprobando QEMU…'))
        self.bars[0].set_visible(False)
        self.gpu_warning.set_visible(False)

        def sample():
            if self.task_token is token and not self.update_closed:
                worker(m.launch_observation, display)
            return False

        def display(value, error):
            if self.task_token is not token or self.update_closed:
                return
            state, usage = value if not error else (None, tr('QEMU aún sin confirmar'))
            self.status_text(state or title, 'warning')
            self.usage.set_subtitle(GLib.markup_escape_text(usage))
            self.task_observation.set_label((state + ' · ' if state else '') + usage)
            GLib.timeout_add_seconds(4, sample)

        GLib.timeout_add_seconds(2, sample)

    def task(self, title, fn, check=True, finish=None, tracked=False, monitor=False):
        if self.update_closed or self.update_restart_required:
            return
        if self.busy or self.rev_auto_busy:
            self.toast(tr('Hay otra operación de archivos en curso.'), 'dialog-information-symbolic')
            return
        self.busy = True
        token = object()
        self.task_token = token
        self.task_observation.set_visible(monitor)
        if monitor:
            self.mode_epoch += 1
            self.observe_launch(token, title)
        self.body.set_sensitive(False)
        self.notice.set_label('')
        self.progress.set_visible(True)
        self.progress.set_fraction(0)
        self.task_indeterminate = True
        self.progress_panel.set_visible(True)
        started = time.monotonic()
        phase = [title, None, started]
        self.paint_task_progress(title, title, None, 0, 0)

        def pulse():
            if self.task_token is not token or self.update_closed:
                return False
            now = time.monotonic()
            message, fraction, phase_start = phase
            self.paint_task_progress(title, message, fraction, now-started, now-phase_start)
            return True

        def report_progress(message, fraction=None):
            def display():
                if self.task_token is token and not self.update_closed:
                    if message != phase[0] or (fraction is None and phase[1] is not None):
                        phase[2] = time.monotonic()
                    phase[0], phase[1] = message, fraction
                return False
            GLib.idle_add(display)

        GLib.timeout_add(130, pulse)

        def done(out, err):
            if self.task_token is not token or self.update_closed:
                return
            self.task_token = None
            self.busy = False
            self.body.set_sensitive(True)
            self.progress.set_visible(False)
            self.progress_panel.set_visible(False)
            self.notice.set_label('')
            if not getattr(self,'testing',False):
                GLib.idle_add(lambda: (self.lab_tick(),False)[1])
            if monitor:
                self.status_text(tr('Actualizando el estado de macOS…'), 'dim-label')
                self.usage.set_subtitle(tr('Comprobando QEMU…'))
            self.notify_completion(title, err)
            if finish:
                finish(out, err)
            else:
                self.result(title, out, err)
            if not isinstance(err, m.ConfigurationIncomplete):
                self.refresh()

        def checked():
            if check:
                m.check()
            return fn(report_progress) if tracked else fn()
        worker(checked, done)

    def restart_dialog(self):
        if self.busy or self.rev_auto_busy or self.update_restart_required:
            return
        if self.launches:
            self.toast(tr('Espera a que terminen las aperturas de aplicaciones.'))
            return
        modes = ('window','start','apps')
        names = [tr('En ventana'), tr('Pantalla completa'), tr('Modo apps')]
        win = Adw.Window(transient_for=self, modal=True, **self.dialog_size(500, 385), title=tr('Reiniciar macOS'))
        outer = box(space=0)
        win.set_content(outer)
        bar = Adw.HeaderBar()
        bar.set_title_widget(Adw.WindowTitle(title=tr('Reiniciar macOS')))
        outer.append(bar)
        content = box(space=16)
        for edge in ('start','end','top','bottom'):
            getattr(content,'set_margin_'+edge)(20)
        outer.append(Gtk.ScrolledWindow(child=content, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        content.append(label(tr('Guarda tu trabajo y cierra los archivos compartidos. Se apagará macOS y volverá a arrancar con los recursos guardados. Las aplicaciones abiertas se cerrarán.')))
        g = group(content,tr('Modo de arranque'))
        choice = Gtk.DropDown.new_from_strings(names)
        choice.set_valign(Gtk.Align.CENTER)
        choice.set_selected(modes.index(self.last_mode))
        row(g,tr('Arrancar después del apagado'),'',choice)
        hint=label(self.fullscreen_hint())
        hint.set_visible(choice.get_selected()==1)
        choice.connect('notify::selected',lambda selector,*_:hint.set_visible(selector.get_selected()==1))
        content.append(hint)
        observed=self.lab_observed_engine
        if observed in lab.ENGINES:
            content.append(label(tr('Motor experimental activo')+' · '+lab.describe(observed)))
        buttons = box(False,8)
        buttons.set_halign(Gtk.Align.END)
        self.dialog_actions(outer, buttons)
        buttons.append(button(tr('Cancelar'),win.destroy))
        def execute():
            mode = modes[choice.get_selected()]
            win.destroy()
            if observed!=self.lab_observed_engine and (observed in lab.ENGINES or self.lab_observed_engine in lab.ENGINES):
                self.toast(tr('No se pudo confirmar el mismo motor y sus correcciones. Comprueba Resumen y Experimentales antes de repetir la operación.'))
                return
            self.restart_in_mode(mode)
        buttons.append(button(tr('Reiniciar'),execute,'suggested-action'))
        win.present()
        return win

    def mark_mode(self, mode, pending=False):
        for key, (control, title) in self.mode_buttons.items():
            if key == mode:
                control.add_css_class('suggested-action')
                control.set_label(title + '…' if pending else '✓ ' + title)
            else:
                control.remove_css_class('suggested-action')
                control.set_label(title)

    def inactive_fixes_warning(self):
        if self.lab_draft in lab.MODES and self.lab_observed_engine not in lab.ENGINES:
            return tr('Hay correcciones seleccionadas sin activar o sin confirmar. Si continúas, WSM puede usar el motor original y cambiar el fondo. Para comprobarlas, cancela y abre Experimentales.')
        return ''

    def restart_in_mode(self, mode):
        if self.busy or self.rev_auto_busy or self.update_restart_required or self.launches:
            self.toast(tr('Espera a que termine la operación antes de continuar.'))
            return
        warning=self.inactive_fixes_warning()
        if warning:
            self.confirm(tr('¿Reiniciar sin confirmar las correcciones?'), warning, lambda:self.run_restart(mode))
            return
        self.run_restart(mode)

    def run_restart(self, mode):
        if self.busy or self.rev_auto_busy or self.update_restart_required or self.launches:
            self.toast(tr('Espera a que termine la operación antes de continuar.'))
            return
        self.rev_wait_off = False
        self.rev_next_auto = time.monotonic() + 30
        check_engine=lab.boot_guard(m,self.lab_observed_engine)
        def launch():
            return m.restart_vm(mode, self.reverse.disconnect, check_engine=check_engine)
        def done(out, err):
            self.rev_next_auto = time.monotonic() + 30
            if not err:
                self.last_mode = mode
            self.mark_mode(None)  # Only the service can confirm a mode.
            self.result(tr('Reiniciando macOS'),out,err)
        self.mark_mode(mode, pending=True)
        self.task(tr('Reiniciando macOS'),launch,finish=done,monitor=True)

    def action(self, k):
        starting = k in ('window', 'start', 'apps')
        check_engine=lab.boot_guard(m,self.lab_observed_engine) if starting else None
        def execute():
            if k in self.mode_buttons and self.launches:
                return self.toast(tr('Espera a que terminen las aperturas de aplicaciones.'))
            if self.busy or self.rev_auto_busy:
                return self.toast(tr('Hay otra operación de archivos en curso.'))
            if k != 'ui':
                if k == 'stop':
                    self.mode_epoch += 1
                self.mark_mode(k, pending=True)
                self.rev_wait_off = k == 'stop'
                self.rev_next_auto = time.monotonic() + 30

            def launch(progress=None):
                if starting:
                    progress(tr('Comprobando los requisitos de arranque…'))
                    with m.boot_lock() as locks:
                        m.check_launch()
                        check_engine()
                        progress(tr('Preparando la desconexión de las carpetas de macOS…'))
                        self.reverse.disconnect()
                        progress(tr('Esperando a WSM. El servicio puede tardar en responder. No repitas el arranque.'))
                        return m.boot_command(k, locks, check_engine=check_engine)
                if k == 'stop':
                    self.reverse.disconnect()
                    m.run(m.binario, 'stop', '--service', timeout=300)
                    return tr('Apagado solicitado')
                with m.backup_lock(launch=True):
                    m.check_library_launch()
                    m.run(m.root / 'scripts/mac.sh', k, timeout=600)
                return tr('Abriendo la biblioteca de WSM')
            def done(out, err):
                if k != 'ui':
                    if not err and k in self.mode_buttons:
                        self.last_mode = k
                    self.mark_mode(None)
                self.result(title, out, err)
            title = {'stop': tr('Apagando macOS y WSM'), 'window': tr('Abriendo macOS'), 'start': tr('Abriendo macOS a pantalla completa'), 'apps': tr('Activando modo apps'), 'ui': tr('Abriendo biblioteca')}[k]
            self.task(title, launch, finish=done, tracked=starting, monitor=starting)
        warnings=[]
        if k != 'ui' and ((m.vm / 'qemu.pid').exists() or self.restart_button.get_sensitive()):
            warnings.append(tr('Guarda el trabajo abierto. La acción puede apagar o reiniciar macOS. El cambio entre ventana y pantalla completa puede requerir otro arranque. Se desconectarán los archivos de macOS gestionados por esta aplicación.'))
        if starting and (warning:=self.inactive_fixes_warning()):
            warnings.append(warning)
        if warnings:
            self.confirm(tr('¿Continuar?'), '\n\n'.join(warnings), execute)
        else:
            execute()

    def open_wsm_web(self):
        try:
            m.check()
            with m.backup_lock(launch=True):
                Gio.AppInfo.launch_default_for_uri('http://127.0.0.1:17421/', None)
        except Exception as exc:
            self.report('Error', exc)

    def openpath(self, path):
        try:
            m.check()
            Gio.AppInfo.launch_default_for_uri(path.as_uri(), None)
        except Exception as e:
            self.report('Error', e)

    def selection(self, *_, previous=None):
        if self.updating_copies:
            return
        self.selection_generation += 1
        self.rechecking_copy = previous
        token = self.selection_generation
        i = self.pick.get_selected()
        self.selected_copy = None
        self.copyinfo.set_title(tr('Selecciona una copia válida.') if self.copies else tr('Sin copias disponibles'))
        self.enable_copy_actions()
        if i >= len(self.copies):
            self.rechecking_copy = None
            if previous:
                self.notice.set_label(tr('La copia ha cambiado o ya no está disponible. Selecciona otra vez.'))
            return
        path = self.copies[i]
        self.copyinfo.set_title(tr('Consultando copias…'))

        def read():
            return m.backup_inventory(path), m.copy_label(path)

        def done(data, err):
            if token != self.selection_generation or self.update_closed or self.update_restart_required:
                return
            self.rechecking_copy = None
            if previous and (err or previous != (path, data[0])):
                self.pick.set_selected(len(self.copies))
                self.notice.set_label(tr('La copia ha cambiado o ya no está disponible. Selecciona otra vez.'))
                return
            if err:
                self.copyinfo.set_title(tr('Actualiza las copias'))
                self.notice.set_label(str(err))
                return
            inventory, detail = data
            kind = (tr('Recuperación tras restauración') if m.re.fullmatch(r'Anterior-[0-9]{8}-[0-9]{6}', path.name)
                    else tr('Copia de la máquina'))
            self.copyinfo.set_title(GLib.markup_escape_text(kind + ' · ' + detail))
            self.copyinfo.set_subtitle(GLib.markup_escape_text(str(path)))
            self.copyinfo.set_tooltip_text(str(path))
            self.selected_copy = (path, inventory)
            self.enable_copy_actions()
        worker(read, done)

    def enable_copy_actions(self):
        valid = self.selected_copy is not None
        if not valid:
            self.copyinfo.set_subtitle('')
            self.copyinfo.set_tooltip_text(None)
        self.copyinfo.set_sensitive(valid)
        self.verify_button.set_sensitive(valid)
        self.restore_button.set_sensitive(valid)
        manual = valid and not m.dated_backup(self.selected_copy[0])
        self.delete_button.set_sensitive(valid and not manual and len(self.copies) > 1)
        self.delete_button.set_tooltip_text(tr('Solo se pueden eliminar copias con fecha y hora en el nombre.') if manual else None)

    def show_exclusions(self):
        if self.copy_details.get_visible() and self.exclusions:
            self.report(tr('Elementos excluidos'), '\n\n'.join(
                f'{name!r} · {reason}' for name, reason in self.exclusions))

    def set_copies(self, paths, *, failed=False, excluded=False, issues=()):
        self.exclusions = issues
        self.copy_details.set_visible(bool(issues))
        self.disk_hint.set_label(tr('Selecciona una copia de seguridad reciente antes de compactar. El análisis no modifica archivos.') if paths else
                                 tr('Puedes analizar el disco sin modificarlo. Para compactarlo necesitas una copia verificada.'))
        self.copy_controls.set_visible(bool(paths))
        self.copy_empty_group.set_visible(not paths or excluded)
        if failed:
            self.copy_empty.set_title(tr('No se pudo consultar la lista de copias'))
            self.copy_empty.set_subtitle(tr('Revisa el destino y pulsa Refrescar datos.'))
        elif excluded:
            self.copy_empty.set_title(tr('Hay copias incompletas o elementos no admitidos'))
            self.copy_empty.set_subtitle(tr('Solo se muestran las copias con estructura y manifiesto válidos. Revisa el destino sin borrar archivos.'))
        elif not paths:
            self.copy_empty.set_title(tr('Sin copias disponibles'))
            self.copy_empty.set_subtitle(tr('Pulsa Crear para guardar tu primera copia verificada de macOS.'))
        # Gtk.DropDown selects index 0 as soon as its model changes. Never let
        # that transient choice authorize an operation, even with one item left.
        previous = self.selected_copy or self.rechecking_copy
        self.copies = paths
        self.updating_copies = True
        try:
            labels = [p.name for p in paths]
            self.pick.set_model(Gtk.StringList.new(labels + [tr('Selecciona una copia válida.')]))
            self.pick.set_selected(paths.index(previous[0]) if previous and previous[0] in paths else len(paths))
        finally:
            self.updating_copies = False
        self.selection(previous=previous)
        if previous and not paths and not failed and not excluded:
            self.copy_empty.set_subtitle(tr('La copia ha cambiado o ya no está disponible. Selecciona otra vez.'))

    def confirmed_copy(self):
        if not self.selected_copy:
            return None
        try:
            m.check_selection(*self.selected_copy)
        except (OSError, RuntimeError, ValueError) as exc:
            self.pick.set_selected(len(self.copies))
            self.report('Error', exc)
            return None
        return self.selected_copy

    def read_copies(self):
        # Inventory walks and mount checks can take seconds on removable disks.
        self.copy_generation += 1
        generation = self.copy_generation
        self.copy_controls.set_sensitive(False)
        self.exclusions = ()
        self.copy_details.set_visible(False)
        issues = []
        def read():
            m.check()
            return m.list_backups(issues)
        def done(data, err):
            if (generation != self.copy_generation or self.update_closed
                    or self.update_restart_required or self.busy):
                return
            self.copy_controls.set_sensitive(True)
            if err:
                self.set_copies([], failed=True)
                self.notice.set_label(str(err))
            else:
                paths, excluded = data
                self.set_copies(paths, excluded=excluded, issues=issues)
        worker(read, done)

    def refresh(self):
        if self.busy or self.update_restart_required or self.update_closed:
            return
        self.read_share()
        self.reverse_refresh()
        self.poll()
        self.read_copies()
        try:
            self.listapps()
        except Exception as e:
            self.notice.set_label(str(e))
        if not self.resources_dirty():
            self.readcfg()

    def copyaction(self, restore):
        selected = self.confirmed_copy()
        if not selected:
            return
        p, inventory = selected
        if restore:
            detail = tr('Origen: ') + str(p) + '\n' + tr('Destino activo: ') + str(m.vm)
            detail += '\n\n' + tr('Solo se activarán los cinco archivos verificados. Los auxiliares y qemu.pid quedan fuera.')
            detail += '\n\n' + tr('La copia elegida se conserva. La máquina actual pasará a una carpeta Anterior en backups. Mantén WSM cerrado.')
            self.confirm(tr('¿Sustituir la máquina actual?'), detail,
                         lambda: self.task(tr('Restauración'), lambda report: self.reverse_before(m.restore, p, report, inventory), tracked=True))
        else:
            self.task(tr('Verificación'), lambda report: m.verify(p, report, inventory), tracked=True)

    def delete_copy(self):
        selected = self.confirmed_copy()
        if not selected:
            return
        if len(self.copies) < 2:
            return self.report(tr('Copias'), tr('No hay otra copia verificada. Se conserva la copia seleccionada.'))
        p, inventory = selected
        try:
            expected = inventory[0]
            details = m.copy_label(p)
        except (OSError, ValueError) as e:
            return self.report('Error', e)
        self.confirm(tr('¿Eliminar esta copia de seguridad?'),
                     p.name + '\n' + details + '\n\n' +
                     tr('Se comprobará otra copia completa antes de eliminar toda la carpeta seleccionada, incluidos sus archivos auxiliares. No se puede deshacer. Mantén macOS y WSM cerrados.'),
                     lambda: self.task(tr('Verificando y eliminando copia'),
                                       lambda: m.delete_backup(p, expected, inventory)), True)

    def analyze_disk(self):
        if self.launches or self.scanning or self.update_restart_required:
            return self.toast(tr('Espera a que terminen las operaciones en curso.'))
        selected = self.confirmed_copy()
        backup, inventory = selected or (None, None)
        def done(data, err):
            if err:
                return self.report('Error', err)
            self.compact_dialog(data, backup, inventory=inventory)
        self.task(tr('Analizando disco QCOW2'), m.compact_analysis, finish=done)

    def compact_dialog(self, data, backup=None, result=False, inventory=None):
        title = tr('Resultado de la compactación') if result else tr('Compactar disco QCOW2')
        w = Adw.Window(transient_for=self, modal=True, **self.dialog_size(620, 480 if result else 610), title=title)
        outer = box(space=0)
        w.set_content(outer)
        h = Adw.HeaderBar()
        h.set_title_widget(Adw.WindowTitle(title=title))
        outer.append(h)
        content = box(space=18)
        for edge in ('start','end','top','bottom'):
            getattr(content,'set_margin_'+edge)(20)
        outer.append(Gtk.ScrolledWindow(child=content, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        def size(n):
            return f'{n/2**30:.2f} GiB'
        g = group(content, tr('Espacio del disco'))
        row(g, tr('Capacidad virtual'), size(data['virtual']))
        row(g, tr('Espacio físico antes') if result else tr('Espacio físico actual'),
            size(data['before'] if result else data['allocated']))
        if result:
            row(g, tr('Espacio físico después'), size(data['after']))
            row(g, tr('Espacio recuperado'), size(data['recovered']))
            if not data['changed'] and 'candidate_allocated' in data:
                row(g, tr('Tamaño de la imagen temporal comprobada'), size(data['candidate_allocated']))
            content.append(label(tr('Disco comprobado y compactado. Capacidad virtual y contenido conservados.') if data['changed']
                                 else tr('No se obtuvo una reducción. Se conserva el disco original.')))
            if not data['changed']:
                content.append(label(tr('Es un resultado válido: los bloques libres de macOS pueden contener datos no eliminables por QEMU. No se ha reducido la capacidad virtual ni se ha sustituido el disco.'), 'dim-label'))
        else:
            row(g, tr('Espacio libre en Ubuntu'), size(data['free']))
            row(g, tr('Espacio temporal recomendado'), size(data['required']))
            g = group(content, tr('Copia de seguridad'))
            row(g, backup.name if backup else tr('No hay copia seleccionada'),
                tr('Se comprobarán sus SHA-256 y discos antes de compactar.'))
            content.append(label(tr('No se puede garantizar cuánto espacio se recuperará. Solo se recuperan bloques que puedan omitirse; la capacidad virtual no cambia.')))
            if not backup:
                content.append(label(tr('Crea o selecciona una copia completa antes de continuar.'), 'dim-label'))
            elif data['free'] < data['required']:
                content.append(label(tr('Espacio insuficiente para compactar con el margen de 2 GiB.'), 'dim-label'))
        buttons = box(False, 10)
        buttons.set_halign(Gtk.Align.END)
        buttons.append(button(tr('Cerrar'), w.close, 'suggested-action' if result else ''))
        if not result:
            def proceed():
                w.close()
                self.confirm(tr('¿Compactar el disco de macOS?'),
                             tr('Comprueba que la copia seleccionada es reciente. Mantén macOS, el servicio WSM y las demás aplicaciones de Mac cerrados hasta finalizar. Desconecta ~/Mac. El proceso puede tardar varios minutos.'),
                             lambda: self.start_compaction(data['identity'], backup, inventory))
            start = button(tr('Compactar…'), proceed, 'suggested-action')
            start.set_sensitive(backup is not None and data['free'] >= data['required'])
            buttons.append(start)
        self.dialog_actions(outer, buttons)
        w.present()
        return w

    def start_compaction(self, expected, backup, inventory):
        if self.launches or self.scanning or self.update_restart_required:
            return self.toast(tr('Espera a que terminen las operaciones en curso.'))
        def operation(report):
            if self.reverse.status()['kind'] != 'off':
                raise RuntimeError(tr('Desconecta los archivos de macOS antes de compactar.'))
            return m.compact_disk(expected, backup, report, inventory)
        def done(data, err):
            if err:
                return self.report('Error', err)
            self.compact_dialog(data, result=True)
        self.task(tr('Compactando disco QCOW2'), operation, finish=done, tracked=True)

    def change_notifications(self, switch, enabled):
        if self.notification_sync:
            return False
        try:
            self.desktop_settings = self.desktop_prefs.save(dict(notifications=enabled), expected=self.desktop_settings)
        except (OSError, RuntimeError, ValueError) as e:
            self.notification_sync = True
            try:
                switch.set_active(self.desktop_settings['notifications'])
            finally:
                self.notification_sync = False
            self.report('Error', e)
            return True
        return False

    def test_notification(self):
        if not self.desktop_settings['notifications']:
            self.toast(tr('Activa las notificaciones de GNOME para realizar la prueba.'))
            return
        args = notification_command(tr('Notificación de prueba'), tr('WSM GNOME Manager: notificaciones activas.'),
                                    P(__file__).with_name('docs')/'gestor.png')
        if not args:
            self.toast(tr('Para recibir avisos del sistema instala libnotify-bin.'), 'dialog-warning-symbolic')
            return
        def send():
            subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.PIPE, timeout=5, check=True)
            return tr('Notificación enviada al servicio de GNOME. Comprueba el centro de notificaciones.')
        self.task(tr('Notificación de prueba'), send, check=False)

    def notify_completion(self, title, error):
        if getattr(self, 'testing', False) or not self.desktop_settings['notifications']:
            return
        important = {tr('Restauración'), tr('Copiando y verificando'), tr('Verificando y eliminando copia'),
                     tr('Conectando archivos'), tr('Desconectando archivos'),
                     tr('Descargando, verificando e instalando'), tr('Restaurando versión del gestor'), tr('Reiniciando macOS'), tr('Compactando disco QCOW2')}
        if title not in important:
            return
        message = tr('Operación no completada. Consulta el gestor.') if error else tr('Operación completada.')
        args = notification_command(title, message, P(__file__).with_name('docs')/'gestor.png')
        if args:
            def send():
                try:
                    subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=5, check=False)
                except (OSError, subprocess.SubprocessError):
                    pass
            threading.Thread(target=send, daemon=True).start()

    def current_resources(self):
        index = self.res.get_selected()
        if index >= len(self.sizes):
            return None
        n = self.profile_choice.get_selected()
        selected = PROFILES[n-1] if 1 <= n <= len(PROFILES) else 'custom'
        cpu = self.cpu.get_value_as_int()
        memory = round(self.ram.get_value()*1024)
        if selected in PROFILES and self.profile_options.get(selected) != (cpu,memory/1024):
            selected = 'custom'
        return cpu, memory, self.sizes[index], selected

    def resources_dirty(self):
        return self.resource_baseline is not None and self.current_resources() != self.resource_baseline

    def update_resource_save(self, *_):
        if self.profile_sync or not hasattr(self,'save'):
            return
        dirty = self.resources_dirty()
        invalid_step = dirty and round(self.ram.get_value() * 1024) % 256 != 0
        self.ram_row.set_subtitle(tr('Usa incrementos de 0,25 GiB (256 MiB).') if invalid_step else '')
        self.save.set_sensitive(dirty and not invalid_step)
        self.remember_button.set_sensitive(self.resource_baseline is not None and not dirty)
        self.save.set_label(tr('Guardar cambios') if dirty or self.resource_baseline is None else tr('Sin cambios pendientes'))

    def custom_profile(self, *_):
        if not self.profile_sync:
            self.profile_sync = True
            try:
                cpu, memory = self.cpu.get_value_as_int(), round(self.ram.get_value()*1024)
                selected = (self.resource_baseline[3] if self.resource_baseline
                            and (cpu,memory) == self.resource_baseline[:2] else 'custom')
                self.profile_choice.set_selected(PROFILES.index(selected)+1 if selected in PROFILES else 0)
                self.profile_row.set_subtitle(
                    tr('Perfil guardado: ') + f'{cpu} CPU · {memory/1024:g} GiB.'
                    if selected in PROFILES else tr('Configuración personalizada.'))
            finally:
                self.profile_sync = False
            self.update_resource_save()

    def apply_profile(self, *_):
        n = self.profile_choice.get_selected()
        if self.profile_sync:
            return
        if n == 0:
            self.profile_row.set_subtitle(tr('Configuración personalizada.'))
            self.update_resource_save()
            return
        if not 1 <= n <= len(PROFILES):
            return
        values = self.profile_options.get(PROFILES[n-1])
        if values is None:
            return
        self.profile_sync = True
        try:
            self.cpu.set_value(values[0])
            self.ram.set_value(values[1])
        finally:
            self.profile_sync = False
        self.profile_row.set_subtitle(tr('Propuesta: ') + f'{values[0]} CPU · {values[1]} GiB. ' +
                                      tr('Guarda para aplicar en el siguiente arranque.'))
        self.update_resource_save()

    def disable_resources(self):
        self.ram_row.set_subtitle('')
        self.resource_baseline = None
        self.profile_options = {}
        for widget in (self.profile_choice, self.cpu, self.ram, self.res, self.save, self.remember_button):
            widget.set_sensitive(False)
        self.save.set_label(tr('Guardar cambios'))

    def reload_resources(self):
        if self.resources_dirty():
            self.confirm(tr('¿Descartar cambios pendientes?'),
                         tr('Se volverán a leer los ajustes guardados de WSM.'),
                         self.readcfg)
        else:
            self.readcfg()

    def open_resource_service(self):
        self.confirm(tr('Abrir servicio WSM'),
                     tr('Se abrirá la biblioteca original. WSM respeta su ajuste de inicio automático de macOS. No se cambiarán recursos ni preferencias.'),
                     lambda: self.action('ui'))

    def load_resources(self, r, d):
        self.disable_resources()
        self.resource_service.set_sensitive(False)
        running = r.get('running') if isinstance(r, dict) else None
        self.resource_state.set_subtitle(tr('WSM indica un proceso activo. Apaga y vuelve a arrancar para aplicar los cambios.') if running is True else
                                         tr('macOS detenido · Puedes guardar los ajustes antes de arrancar.') if running is False else
                                         tr('No se pudo determinar el estado de macOS.'))
        try:
            caps = [r[k] for k in ('max_cpus','max_mib','cpus','memory_mib')]
            if any(type(x) is not int or x <= 0 for x in caps) or caps[0] < 2 or caps[1] < 4096:
                raise ValueError()
            host_cpus, host_mib = host_capacity()
            self.profile_options = resource_profiles(caps[0], caps[1], host_cpus, host_mib)
        except (OSError, ValueError, TypeError, KeyError, StopIteration):
            self.profile_row.set_subtitle(tr('No se pudieron obtener los límites de recursos.'))
            return
        self.profile_sync = True
        try:
            self.cpu.set_range(2, caps[0])
            self.ram.set_range(4, (caps[1]//256)*0.25)
            self.cpu.set_value(caps[2])
            self.ram.set_value(caps[3]/1024)
            selected = saved_resource_profile(self.profile_options, caps[2], caps[3],
                                              self.desktop_settings.get('performance_profile'))
            self.profile_choice.set_selected(PROFILES.index(selected)+1 if selected in PROFILES else 0)
        finally:
            self.profile_sync = False
        sizes = resolution_choices(d, self.desktop_settings.get('working_resolution')) if valid_resolution(d) else []
        if sizes != self.sizes:
            self.sizes = sizes
            self.res.set_model(Gtk.StringList.new([resolution_label(size) for size in sizes]))
        self.profile_choice.set_sensitive(bool(self.profile_options) and d in self.sizes)
        for widget in (self.cpu, self.ram, self.res):
            widget.set_sensitive(d in self.sizes)
        self.profile_row.set_subtitle(
            tr('Perfil guardado: ') + f'{caps[2]} CPU · {caps[3]/1024:g} GiB.'
            if selected in PROFILES else
            tr('Elige una propuesta de CPU y RAM; la resolución no cambia.') if self.profile_options
            else tr('No hay margen seguro para sugerir un perfil.'))
        if d in self.sizes:
            self.profile_sync = True
            try:
                self.res.set_selected(self.sizes.index(d))
            finally:
                self.profile_sync = False
            self.resource_baseline = (caps[2], caps[3], d, selected)
            # If the original configuration cannot be represented losslessly,
            # refuse edits here rather than changing it implicitly.
            if caps[3] % 256 or self.current_resources() != self.resource_baseline:
                self.disable_resources()
                self.resource_state.set_subtitle(tr('Recursos no compatibles con los controles. Usa los ajustes originales.'))
            self.update_resource_save()
        else:
            self.notice.set_label(tr('Resolución no incluida. Usa los ajustes originales.'))

    def readcfg(self):
        self.disable_resources()
        self.resource_service.set_sensitive(False)
        self.resource_state.set_tooltip_text(None)
        self.resource_state.set_subtitle(tr('Consultando WSM…'))
        self.cfg_generation += 1
        generation = self.cfg_generation
        def done(data, err):
            if generation != self.cfg_generation or self.update_closed or self.update_restart_required:
                return
            if not err and data:
                self.load_resources(*data)
            else:
                self.resource_state.set_subtitle(tr('No se pudieron leer los recursos. Comprueba el servicio y la compatibilidad.'))
                self.resource_state.set_tooltip_text(str(err) if err else None)
                self.resource_service.set_sensitive(True)
                self.profile_row.set_subtitle(tr('No se pudieron obtener los límites de recursos.'))
        worker(m.resource_settings, done)

    def configuration_warning(self, error):
        heading = tr('Configuración')
        win = Adw.Window(transient_for=self, modal=True, title=heading,
                         **self.dialog_size(600, 510))
        outer = box(space=0)
        win.set_content(outer)
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(title=heading))
        outer.append(header)
        body = box(space=16)
        for side in ('start', 'end', 'top', 'bottom'):
            getattr(body, 'set_margin_' + side)(18)
        outer.append(Gtk.ScrolledWindow(child=body, vexpand=True,
                                       hscrollbar_policy=Gtk.PolicyType.NEVER))
        if error.partial:
            detail = tr('WSM aceptó la CPU y la RAM. La resolución leída difiere de la solicitada.')
        elif error.resources_saved:
            detail = tr('WSM aceptó la CPU y la RAM, pero no se pudo confirmar la configuración completa.')
        else:
            detail = tr('No se pudo verificar el guardado completo.')
        detail += ' ' + tr('El gestor no ha revertido los recursos ni ha reiniciado macOS.')
        self.update_hero(body, 'dialog-warning-symbolic', 'warning', str(error), detail)

        def describe(values):
            cpu, ram, resolution = values
            unknown = tr('Sin confirmar')
            memory = f'{ram // 1024} GiB' if ram and ram % 1024 == 0 else f'{ram} MiB' if ram else unknown
            return f"CPU · {cpu or unknown}    RAM · {memory}    {tr('Resolución')} · {resolution or unknown}"

        states = group(body, '')
        row(states, tr('Anteriores'), describe(error.previous))
        row(states, tr('Solicitados'), describe(error.requested))
        row(states, tr('Última lectura de WSM'), describe(error.current))
        body.append(label(tr('Recarga los ajustes antes de corregirlos. Para aplicar cambios, pulsa Guardar cambios y confirma.'), 'dim-label'))

        def reload_settings():
            win.close()
            if not (self.busy or self.update_closed or self.update_restart_required):
                self.readcfg()

        buttons = box(False, 10)
        buttons.set_halign(Gtk.Align.END)
        buttons.append(button(tr('Cerrar'), win.close))
        reload_button = button(tr('Recargar desde WSM'), reload_settings, 'suggested-action')
        buttons.append(reload_button)
        self.dialog_actions(outer, buttons)
        win.set_focus(reload_button)
        win.present()
        return win

    def savecfg(self):
        if not self.resources_dirty() or not self.save.get_sensitive():
            return
        c, memory, d, selected = self.current_resources()
        expected = self.resource_baseline[:3]
        def saved(out, err):
            if isinstance(err, m.ConfigurationIncomplete):
                self.cfg_generation += 1
                self.disable_resources()
                self.resource_state.set_subtitle(tr('Recarga los ajustes de WSM antes de continuar.'))
                self.configuration_warning(err)
                return
            if not err:
                try:
                    self.desktop_settings = self.desktop_prefs.save(dict(
                        performance_profile=selected), expected=self.desktop_settings)
                except (OSError, ValueError, RuntimeError) as exc:
                    self.resource_baseline = None
                    self.report('Error', tr('Los recursos se guardaron, pero no se pudo recordar el perfil.') + '\n' + str(exc))
                    return
                self.resource_baseline = (c, memory, d, selected)
                self.update_resource_save()
            self.result(tr('Configuración'), out, err)
        def apply_confirmed():
            if (not self.resource_baseline or self.resource_baseline[:3] != expected
                    or self.current_resources() != (c, memory, d, selected)
                    or not self.save.get_sensitive()):
                return
            self.task(tr('Configuración'), lambda: m.configure(c, memory, d, expected=expected), finish=saved)

        self.confirm(tr('Guardar configuración'), f'{c} CPU · {memory/1024:g} GiB · {d}', apply_confirmed)

    def paint_launch(self, key):
        if key in self.quick_buttons:
            self.quick_buttons[key].set_sensitive(key not in self.launches)
        if key not in self.cards:
            return
        card, spinner, note = self.cards[key]
        active = key in self.launches
        spinner.set_visible(active)
        spinner.set_spinning(active)
        card.set_cursor_from_name('progress' if active else 'pointer')
        note.set_label(tr('Abriendo…') if active else tr('Abrir'))
        if active:
            card.add_css_class('suggested-action')
        else:
            card.remove_css_class('suggested-action')

    def launchapp(self, a, key, name):
        if key in self.launches or self.busy or self.update_closed or self.update_restart_required:
            return
        self.launches[key] = name
        self.paint_launch(key)

        def finish(message=None):
            self.launches.pop(key, None)
            self.paint_launch(key)
            if message:
                self.toast(message, 'dialog-information-symbolic')

        def sent(_, err):
            if self.update_closed or self.update_restart_required:
                return
            if err:
                finish()
                self.report('Error', err)
                return
            deadline = time.monotonic() + 60

            def check_window():
                if self.update_closed or self.update_restart_required:
                    return False
                worker(lambda: m.api('windows'), received)
                return False

            def received(rows, error):
                if self.update_closed or self.update_restart_required:
                    return
                if m.window_reported(rows, name):
                    finish()
                elif time.monotonic() >= deadline:
                    finish(f"{tr('No se pudo confirmar la apertura de ')}{name}{tr('. Comprueba sus ventanas.')}")
                else:
                    GLib.timeout_add(950, check_window)
            GLib.timeout_add(850, check_window)

        def send():
            m.check()
            m.check_launch()
            with m.backup_lock(launch=True):
                if not a.launch([], None):
                    raise RuntimeError(tr('No se pudo iniciar ') + name)
        worker(send, sent)

    def newcopy(self):
        name = self.copyname.get_text().strip()
        if name and (not m.re.fullmatch('[\\w -]{1,40}', name)):
            return self.report(tr('Nombre de copia'), tr('Utiliza letras, números, espacios, guiones o guiones bajos.'))
        self.confirm(tr('Crear copia de ') + (name or 'Tahoe'), tr('Mantén apagado macOS y cerrado el servicio de WSM. La fecha se añade automáticamente.'), lambda: self.task(tr('Copiando y verificando'), lambda report: self.reverse_before(m.backup, name, report), tracked=True))

    def auto_scan(self, *_):
        if self.update_closed or self.update_restart_required:
            return False
        if self.stack.get_visible_child_name() == tr('Aplicaciones') and time.monotonic() >= self.nextscan:
            self.scan_apps(True)
        return True

    def scan_apps(self, automatic=False):
        if self.scanning or self.busy or self.update_closed or self.update_restart_required:
            return
        self.scanning = True
        self.explore.set_sensitive(False)
        if not automatic or not self.nextscan:
            self.scanlabel.set_label(tr('Buscando aplicaciones en macOS…'))

        def done(data, err):
            self.scanning = False
            if self.update_closed or self.update_restart_required:
                return
            self.explore.set_sensitive(True)
            if err:
                self.nextscan = time.monotonic() + 30
                self.scanlabel.set_label((tr('Última lista guardada') if self.found else tr('Catálogo básico')) + tr(' · No se pudo actualizar. Se volverá a intentar.'))
                if not automatic:
                    self.report('Error', err)
                return
            self.nextscan = time.monotonic() + 300
            self.icon_epoch += 1
            self.icons.clear()
            self.found = data
            self.scanlabel.set_label(f"{tr('Catálogo actualizado · ')}{time.strftime('%H:%M')}")
            self.listapps()
        worker(m.scan_cached, done)

    def sync_removed(self):

        def sync():
            try:
                m.reconcile(GLib.get_user_data_dir())
            except Exception as e:
                self.report('Error', e)
                return
            self.listapps()
            self.toast(tr('Accesos retirados sincronizados'))
        self.confirm(tr('¿Sincronizar los accesos retirados?'), tr('Se guardarán las referencias de macOS Apps y los accesos del escritorio cuyo comando coincida con un lanzador retirado. Se mantienen los lanzadores activos.'), sync)

    def change_shortcut(self, filename, name, restore=False):

        def change():
            try:
                m.shortcut(GLib.get_user_data_dir(), filename, restore)
            except Exception as e:
                self.report('Error', e)
                return
            self.listapps()
            self.toast(name + (tr(' vuelve a GNOME') if restore else tr(' se ha retirado de GNOME')))
        if restore:
            change()
        else:
            self.confirm(tr('¿Quitar ') + name + tr(' de GNOME?'), tr('Se guardarán el acceso del menú, su posición en macOS Apps y los accesos del escritorio con el mismo comando. Podrás recuperarlos desde el catálogo. La aplicación seguirá instalada en macOS y registrada en WSM.'), change)

    def toggle_favorite(self, ident):
        try:
            self.desktop_settings = self.desktop_prefs.toggle(ident)
        except (OSError, RuntimeError, ValueError) as e:
            self.report('Error', e)
            return
        key = ident.lower()
        star = self.favorite_buttons.get(key)
        if star:
            self.paint_favorite(star, key in self.desktop_settings['favorites'])
        self.quick_access(self.quick_available)
        if self.favorites_filter.get_active():
            # Do not destroy the button while its clicked signal is being dispatched.
            GLib.idle_add(self.refresh_favorite_filter)

    def refresh_favorite_filter(self):
        if not self.update_closed and not self.update_restart_required and self.favorites_filter.get_active():
            self.listapps(reuse=True)
        return False

    def paint_favorite(self, star, active):
        star.set_icon_name('starred-symbolic' if active else 'non-starred-symbolic')
        action = tr('Quitar de favoritas') if active else tr('Marcar como favorita')
        star.set_tooltip_text(action)
        star.update_property([Gtk.AccessibleProperty.LABEL], [action + ' · ' + star.app_name])
        if active:
            star.add_css_class('accent')
        else:
            star.remove_css_class('accent')

    def quick_access(self, available):
        while self.quick.get_first_child():
            self.quick.remove(self.quick.get_first_child())
        heading = box(False, 8)
        text = label(tr('Acceso rápido'), 'heading')
        text.set_hexpand(True)
        heading.append(text)
        heading.append(button(tr('Ver favoritas'), self.show_favorites))
        self.quick.append(heading)
        favorites = self.desktop_settings['favorites']
        self.quick_buttons = {}
        if not favorites:
            self.quick.append(label(tr('Marca aplicaciones con la estrella del catálogo.'), 'dim-label'))
            return
        grid = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                           max_children_per_line=5, column_spacing=6, row_spacing=6)
        for key in [key for key in favorites if key in available][:10]:
            app, ident = available[key]
            name = app.get_name()
            tile = box(False, 6)
            img = Gtk.Image.new_from_gicon(app.get_icon()) if app.get_icon() else Gtk.Image.new_from_icon_name('application-x-executable-symbolic')
            img.set_pixel_size(26)
            tile.append(img)
            name_label = Gtk.Label(label=name, max_width_chars=16, ellipsize=Pango.EllipsizeMode.END)
            tile.append(name_label)
            b = Gtk.Button(child=tile, tooltip_text=name)
            b.update_property([Gtk.AccessibleProperty.LABEL], [tr('Abrir') + ' · ' + name])
            b.set_sensitive(key not in self.launches)
            b.connect('clicked', lambda _, a=app,k=key,n=name: self.launchapp(a,k,n))
            self.quick_buttons[key] = b
            grid.insert(b,-1)
        if self.quick_buttons:
            self.quick.append(grid)
        if any(key not in available for key in favorites):
            self.quick.append(label(tr('Las favoritas sin lanzador activo se gestionan desde Aplicaciones.'), 'dim-label'))

    def show_favorites(self):
        self.search.set_text('')
        self.favorites_filter.set_active(True)
        self.stack.set_visible_child_name(tr('Aplicaciones'))

    def read_app_index(self):
        def launcher(path):
            try:
                app = DesktopAppInfo.new_from_filename(str(path))
            except (TypeError, ValueError, GLib.Error):
                # Gio rejects malformed files and launchers missing their executable.
                app = None
            # WSM may suffix filenames on collision. Keep the actual filename
            # for removal, but use the original bundle ID to join the catalog.
            ident = (DesktopAppInfo.get_string(app, 'X-WSM-Bundle') if app else None) or path.name[8:-8]
            return app, ident
        paths = sorted(P(GLib.get_user_data_dir(), 'applications').glob('WSM.App.*.desktop'))
        available = {}
        for p in paths:
            a, ident = launcher(p)
            if a and not DesktopAppInfo.get_is_hidden(a):
                available.setdefault(ident.lower(), (a, ident))
        try:
            entries = {}
            for item in self.found or m.catalog():
                entries.setdefault(item[0].lower(), item)
            catalog = list(entries.values())
        except Exception:
            catalog = []
        saved = {}
        known = {i.lower() for i, n, p in catalog}
        for p in sorted(P(GLib.get_user_data_dir(), 'wsm-accesos-retirados').glob('WSM.App.*.desktop')):
            old, ident = launcher(p)
            key = ident.lower()
            if not old or key in available or key in saved:
                continue
            saved[key] = (p.name, old)
            if key not in known:
                catalog.append((ident, old.get_name() if old else ident, '/Applications/'))
        return catalog, available, saved

    def listapps(self, *, reuse=False):
        if self.update_closed or self.update_restart_required:
            return
        if not reuse or self.app_index is None:
            self.app_index = self.read_app_index()
        catalog, available, saved = self.app_index
        self.app_groups = []
        v = self.applist
        while v.get_first_child():
            v.remove(v.get_first_child())
        self.catalog_ids = {ident for ident, _, _ in catalog}
        self.icons = {key: value for key, value in self.icons.items() if key in self.catalog_ids}
        self.images = {}
        self.cards = {}
        folder = m.section
        hidden = {i.lower() for i, n, p in catalog if m.service(p) and (not self.services.get_active())}
        catalog = [x for x in catalog if x[0].lower() not in hidden]
        available = {k: v for k, v in available.items() if k not in hidden}
        if not reuse or available != getattr(self, 'quick_available', None):
            self.quick_available = available
            self.quick_access(available)
        favorites = set(self.desktop_settings['favorites'])
        only_favorites = self.favorites_filter.get_active()
        self.favorite_buttons = {}

        def draw(title, items):
            matches = items
            if only_favorites:
                matches = [i for i in matches if i[0].lower() in favorites]
            if not matches:
                return
            heading = label(title, 'heading')
            v.append(heading)
            grid = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=1, max_children_per_line=9, column_spacing=8, row_spacing=8)
            v.append(grid)
            children = []
            self.app_groups.append((title, heading, grid, children))
            for ident, name, path in matches:
                app = available.get(ident.lower(), (None, None))[0]
                filename, old = saved.get(ident.lower(), (None, None))
                tile = box(space=6)
                tile.set_size_request(126, -1)
                tile.set_margin_top(20)
                tile.set_margin_bottom(10)
                img = Gtk.Image.new_from_gicon(app.get_icon()) if app and app.get_icon() else Gtk.Image.new_from_icon_name('application-x-executable-symbolic')
                if old and old.get_icon():
                    img.set_from_gicon(old.get_icon())
                img.set_pixel_size(50)
                tile.append(img)
                if not app and (not old):
                    self.images[ident] = img
                    if ident in self.icons:
                        img.set_from_paintable(self.icons[ident])
                titlelabel = Gtk.Label(label=name, max_width_chars=16, ellipsize=Pango.EllipsizeMode.END)
                titlelabel.add_css_class('heading')
                tile.append(titlelabel)
                note = Gtk.Label(label=tr('Abrir') if app else tr('+ Añadir'))
                note.add_css_class('caption')
                line = box(False, 5)
                line.set_halign(Gtk.Align.CENTER)
                spinner = Gtk.Spinner(visible=False)
                line.append(spinner)
                line.append(note)
                tile.append(line)
                if not app:
                    note.add_css_class('accent')
                card = Gtk.Button(child=tile, tooltip_text=name + ' · ' + ident + ('\n' + path if path else ''))
                card.add_css_class('card')
                overlay = Gtk.Overlay()
                overlay.set_child(card)
                grid.insert(overlay, -1)
                children.append((overlay.get_parent(), ' '.join((ident, name, path, folder(path))).casefold()))
                is_favorite = ident.lower() in favorites
                star = Gtk.Button(halign=Gtk.Align.START, valign=Gtk.Align.START)
                star.add_css_class('flat')
                star.add_css_class('circular')
                star.app_name = name
                self.paint_favorite(star, is_favorite)
                star.connect('clicked', lambda _, i=ident: self.toggle_favorite(i))
                self.favorite_buttons[ident.lower()] = star
                overlay.add_overlay(star)
                if app:
                    key = ident.lower()
                    self.cards[key] = (card, spinner, note)
                    self.paint_launch(key)
                    card.connect('clicked', lambda _, a=app, k=key, n=name: self.launchapp(a, k, n))
                    remove = Gtk.Button(icon_name='list-remove-symbolic', halign=Gtk.Align.END, valign=Gtk.Align.START, tooltip_text=tr('Quitar ') + name + tr(' de GNOME'))
                    remove.add_css_class('flat')
                    remove.add_css_class('circular')
                    remove.connect('clicked', lambda _, f=P(DesktopAppInfo.get_filename(app)).name, n=name: self.change_shortcut(f, n))
                    overlay.add_overlay(remove)
                    card.update_property([Gtk.AccessibleProperty.LABEL], [tr('Abrir') + ' · ' + name])
                    continue
                elif filename:
                    note.set_label(tr('+ Recuperar'))
                    card.set_tooltip_text(tr('Volver a añadir ') + name + tr(' a GNOME'))
                    card.connect('clicked', lambda _, f=filename, n=name: self.change_shortcut(f, n, True))
                elif not m.supported(path):
                    note.set_label(tr('Ver ruta'))
                    card.connect('clicked', lambda _, p=path, n=name: self.report(n, tr('WSM no permite registrar aplicaciones en esta ubicación. Puedes abrirla desde el escritorio de macOS.\n\n') + p))
                else:
                    card.connect('clicked', lambda _, p=path, n=name: self.confirm(tr('Añadir ') + n, tr('WSM puede crear accesos en GNOME y abrir la aplicación.'), lambda: self.task(tr('Aplicaciones'), lambda: m.add(p, self.found))))
                card.update_property([Gtk.AccessibleProperty.LABEL], [note.get_label() + ' · ' + name])
        paths_by_id = {i.lower(): p for i, n, p in catalog}
        draw(tr('Registradas en GNOME'), [(i, a.get_name(), paths_by_id.get(i.lower(), '')) for a, i in available.values()])
        pending = [item for item in catalog if item[0].lower() not in available]
        for section in (tr('Aplicaciones'), tr('Utilidades'), tr('Servicios del sistema')):
            draw(section, [x for x in pending if folder(x[2]) == section])
        self.no_results = label(tr('Ninguna aplicación coincide con la búsqueda.') if self.app_groups else
                                tr('Marca aplicaciones con la estrella del catálogo.') if only_favorites else
                                tr('Sin catálogo local. Abre macOS y pulsa Actualizar catálogo.'))
        v.append(self.no_results)
        self.filter_apps()
        if not self.loading and (not getattr(self, 'testing', False)):
            ids = [i for i in self.images if not i.startswith('ruta:') and i not in self.icons]
            if not ids:
                return
            epoch = self.icon_epoch
            self.loading = True

            def load():
                if m.running().get('running') is not True:
                    return
                for i in ids:
                    if self.update_closed or self.update_restart_required or epoch != self.icon_epoch:
                        return
                    if i not in self.images:
                        continue
                    try:
                        data = m.icon_data(i)
                        if data:
                            GLib.idle_add(self.apply_icon, i, data, epoch)
                    except (OSError, RuntimeError, ValueError):
                        continue

            def finish(*_):
                self.loading = False
                if self.update_closed or self.update_restart_required:
                    return
                if epoch != self.icon_epoch or any(i not in ids and i not in self.icons and not i.startswith('ruta:') for i in self.images):
                    self.listapps(reuse=True)
            worker(load, finish)

    def filter_apps(self, *_):
        # Searching reuses the visible catalogue, including focus and pending launches.
        if self.update_closed or self.update_restart_required or not hasattr(self, 'no_results'):
            return
        query = self.search.get_text().strip().casefold()
        any_hits = False
        for title, heading, grid, children in self.app_groups:
            count = 0
            for child, keywords in children:
                show = query in keywords
                child.set_visible(show)
                count += show
            grid.set_visible(bool(count))
            heading.set_visible(bool(count))
            heading.set_label(f'{title} · {count}')
            any_hits |= bool(count)
        self.no_results.set_visible(not any_hits)

    def apply_icon(self, ident, data, epoch=None):
        if epoch is not None and epoch != self.icon_epoch:
            return
        if self.update_closed or self.update_restart_required or ident not in self.catalog_ids:
            return
        try:
            texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(data))
        except Exception:
            return
        self.icons[ident] = texture
        if ident in self.images:
            self.images[ident].set_from_paintable(texture)

    def status_text(self, text, style):
        for name in ('error', 'success', 'warning', 'dim-label'):
            self.state.remove_css_class(name)
        self.state.add_css_class(style)
        self.state.set_label(text)
        self.state.update_property([Gtk.AccessibleProperty.LABEL], [tr('Estado de macOS') + ' · ' + text])

    def qemu_usage(self, pid):
        # /proc/PID/stat starts with PID and a parenthesized comm (may contain spaces).
        unavailable = (tr('Sin datos'), None, '')
        previous, self.cpuclock = self.cpuclock, None
        if not pid:
            return unavailable
        try:
            fields = P(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
            ticks = int(fields[11]) + int(fields[12])
            identity = (pid, int(fields[19]))
            rss = int(fields[21]) * os.sysconf('SC_PAGE_SIZE')
            hz = os.sysconf('SC_CLK_TCK')
            now = time.monotonic()
            secs = max(0, int(time.clock_gettime(time.CLOCK_BOOTTIME) - identity[1] / hz))
            if m.active_pid() != pid:
                return unavailable
            fraction, cpu = None, ''
            if previous and previous[0] == identity and now > previous[2]:
                fraction = max(0, ticks - previous[1]) / hz / (now - previous[2]) / (os.cpu_count() or 1)
                cpu = f"{fraction:.1%}{tr(' del equipo · ')}"
            self.cpuclock = (identity, ticks, now)
            elapsed = f"  ·  {secs // 3600:02}:{secs // 60 % 60:02}:{secs % 60:02}"
            return cpu + f"{rss / 2**30:.1f}{tr(' GiB residentes · PID ')}{pid}", fraction, elapsed
        except (OSError, ValueError, IndexError):
            return unavailable

    def poll(self):
        if self.update_closed or self.update_restart_required:
            return False
        if self.polling or self.busy:
            return True
        self.polling = True
        epoch = self.mode_epoch

        def read():
            m.check()
            r, stopped = m.probe_resources()
            def optional(path):
                try:
                    value = m.api(path)
                    return value if m.valid_reply(value) else {}
                except (OSError, ValueError, RuntimeError):
                    return {}
            g = optional('settings/graphics') if r else {}
            display = optional('settings/display') if r else {}
            d = display['resolution'] if m.valid_display(display) else tr('Resolución sin confirmar')
            import tomllib
            cfg = tomllib.loads((m.vm / 'vm.toml').read_text())
            lines = dict(((l.split(':')[0], int(l.split()[1])) for l in P('/proc/meminfo').read_text().splitlines()))
            disk = m.vm / 'disk.qcow2'
            pid = m.active_pid()
            usage, fraction, elapsed = self.qemu_usage(pid)
            fs = m.shutil.disk_usage(m.base)
            active = r.get('running')
            mode = None
            # In linux-port 'running' only means that a PID was reported.
            status = optional('vm/status') if active is True and pid else {}
            phase = m.guest_phase(status, pid)
            ready = phase == 'ready'
            info = optional('settings/desktop-mode') if ready else {}
            if ready:
                state, style = tr('macOS en marcha') + elapsed, 'success'
                # The window marker is a preference, not the current presentation.
                if info.get('gpu_desktop') is True:
                    state += ' · ' + tr('Escritorio GPU')
                elif info.get('gpu_desktop') is False and info.get('enabled') is False:
                    mode = 'apps'
                elif info.get('gpu_desktop') is False and info.get('enabled') is True:
                    state += ' · ' + tr('Escritorio')
                else:
                    state += ' · ' + tr('Modo sin confirmar')
            elif active is True or pid or (not r and not stopped):
                state, style = m.launch_states().get(phase, tr('Estado de macOS sin confirmar')), 'warning'
            elif stopped:
                state, style = tr('Servicio sin conexión'), 'dim-label'
                usage = tr('Sin proceso activo')
            else:
                state, style = tr('macOS detenido'), 'dim-label'
                usage = tr('Sin proceso activo')
            if m.active_pid() != pid:
                ready, mode, fraction = False, None, None
                state, style = tr('Estado de macOS sin confirmar'), 'warning'
                usage = tr('QEMU aún sin confirmar')
                stopped = False
            graphics = g.get('gpu')
            if not isinstance(graphics, str) or not graphics:
                graphics = str(cfg.get('graphics') or tr('Sin datos'))
            gpu = graphics + ' · ' + d
            if type(g.get('vram_mb')) is int and g['vram_mb'] > 0:
                gpu += f" · {g['vram_mb']} MiB VRAM"
            vals = [f"{cfg['cpus']} CPU · {cfg['memory_mib'] / 1024:g}{tr(' GiB configurados')}", gpu, usage, f"{lines['MemAvailable'] / 1048576:.1f}{tr(' GiB libres de ')}{lines['MemTotal'] / 1048576:.1f} GiB", f"{fs.free / 2 ** 30:.1f}{tr(' GiB libres · macOS ocupa ')}{disk.stat().st_blocks / 2 ** 21:.1f} GiB"]
            return (state, style, vals, [fraction, 1 - lines['MemAvailable'] / lines['MemTotal'], fs.used / fs.total], ready, mode, not stopped or bool(pid), ready and info.get('gpu_desktop') is True)

        def done(data, err):
            self.polling = False
            if self.update_closed or self.update_restart_required:
                return
            if self.busy:
                return  # Completion refreshes all data.
            if epoch != self.mode_epoch:
                self.poll()
                return
            self.gpu_warning.set_visible(not err and data[7])
            if not err and data[7]:
                self.gpu_warning.set_label(tr('No cierres el escritorio GPU con la X. Puede cortar la alimentación de la máquina. Apaga desde macOS o el gestor.')+'\n'+self.fullscreen_hint())
            self.stop_button.set_sensitive(True if err else data[6])
            self.stop_button.set_tooltip_text(None if err or data[6] else tr('Servicio sin conexión'))
            self.mark_mode(None if err else data[5])
            if err:
                self.restart_button.set_sensitive(False)
                self.status_text(tr('Estado de macOS sin confirmar'), 'error')
                for bar in self.bars:
                    bar.set_visible(False)
                    bar.set_tooltip_text(None)
                    bar.set_fraction(0)
                for r in [self.vm, self.gpu, self.usage, self.mem, self.disk]:
                    r.set_subtitle(tr('Sin datos'))
                self.state.set_tooltip_text(err)
                return
            self.restart_button.set_sensitive(data[4])
            if data[5] is not None:
                self.last_mode = data[5]
            self.state.set_tooltip_text(None)
            suffix = ' · ' + self.mode_buttons[data[5]][1] if data[5] else ''
            self.status_text(data[0] + suffix, data[1])
            for bar, f in zip(self.bars, data[3]):
                bar.set_visible(f is not None)
                if f is None:
                    bar.set_tooltip_text(None)
                    continue
                bar.set_fraction(min(1, max(0, f)))
                bar.set_tooltip_text(f"{f:.1%}{tr(' en uso')}")
            for r, t in zip([self.vm, self.gpu, self.usage, self.mem, self.disk], data[2]):
                r.set_subtitle(GLib.markup_escape_text(t))
        worker(read, done)
        return True
if __name__ == '__main__':
    app = Adw.Application(application_id='io.github.jesusgascon.WsmLocal')
    app.connect('activate', lambda x: (x.get_active_window() or Window(x)).present())
    sys.exit(app.run(sys.argv))

import http.client
import ctypes
import idioma
from idioma import tr
import os, re, json, shutil, subprocess as sp, hashlib, time, urllib.request as web, urllib.error, tempfile, stat, fcntl, contextlib, secrets
from pathlib import Path as P
import equipo
from escritorio import DesktopPreferences
perfil=equipo.profile()
root=P(perfil['root'])
vm = root / 'runtime/reims-ctl/vms/wsm-default'
back = root / 'backups'
base=vm
binario=equipo.binary(root)
files = ['disk.qcow2', 'opencore.qcow2', 'vm.toml', 'OVMF_CODE.fd', 'OVMF_VARS.fd']
os.environ['WSM_ROOT'] = str(root)

def run(*args, timeout=60, ok=(0,), progress=None, observe=None, pass_fds=()):
    if progress is not None or observe is not None:
        return run_progress(args, timeout, ok, progress, observe, pass_fds)
    p = sp.run(args, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=timeout, pass_fds=pass_fds)
    if p.returncode not in ok:
        raise RuntimeError(p.stdout[-900:] or f"{tr('Error en ')}{args[0]}")
    return p.stdout.strip()

def qemu_progress(output):
    """QEMU reports (NN.NN/100%) on a stream with carriage returns."""
    values = re.findall(rb'\(\s*(\d+(?:\.\d+)?)/100%\)', output)
    return min(1.0, float(values[-1])/100) if values else None


def run_progress(args, timeout, ok, progress=None, observe=None, pass_fds=()):
    # A temporary output file avoids a pipe deadlock and provides bounded polling
    # even when the subprocess is silent. No shell, same timeout/exit contract.
    with tempfile.TemporaryFile() as output:
        with sp.Popen(args, stdout=output, stderr=sp.STDOUT, pass_fds=pass_fds) as proc:
            deadline = time.monotonic() + timeout
            last = None
            try:
                while True:
                    status = proc.poll()
                    end = os.fstat(output.fileno()).st_size
                    tail = os.pread(output.fileno(), min(end, 8192), max(0, end-8192))
                    value = qemu_progress(tail)
                    if progress is not None and value is not None and (last is None or value > last):
                        progress(value)
                        last = value
                    if observe is not None:
                        observe()
                    if status is not None:
                        if status not in ok:
                            raise RuntimeError(tail.decode(errors='replace')[-900:] or
                                               f"{tr('Error en ')}{args[0]}")
                        return tail.decode(errors='replace').strip()
                    remaining = deadline-time.monotonic()
                    if remaining <= 0:
                        raise sp.TimeoutExpired(args, timeout)
                    time.sleep(min(0.25, remaining))
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()


def no_progress(*_):
    pass


def check_service_port():
    # mac.sh and wsmd honour a test-only override. Never mix two services.
    if os.getenv('WSM_PORT') not in (None, '', '17421'):
        raise RuntimeError(tr('WSM_PORT usa otro puerto. Abre el gestor sin esa variable para usar el servicio local en 17421.'))


def check():
    check_service_port()
    if not binario or not binario.is_file() or not (vm/'vm.toml').is_file():
        raise RuntimeError(tr('Comprueba la instalación de WSM en ')+str(root))
    if equipo.device(root)!=perfil['uuid'] or equipo.device(vm)!=perfil['vm_uuid']:
        raise RuntimeError(tr('El volumen de WSM ha cambiado. Revisa el montaje.'))

class LocalOnly(web.HTTPRedirectHandler):
    """The loopback contract never redirects, even for icons or diagnostics."""
    def redirect_request(self, *args):
        return None


def local_http():
    check_service_port()
    return web.build_opener(web.ProxyHandler({}), LocalOnly())


def api(key, body=None, *, timeout=None):
    req = web.Request('http://127.0.0.1:17421/api/' + key, data=None if body is None else body.encode())
    try:
        with local_http().open(req, timeout=timeout if timeout is not None else (125 if body is not None else 2)) as r:
            raw = r.read(2**21 + 1)
            if len(raw) > 2**21:
                raise ValueError
            return json.loads(raw)
    except urllib.error.HTTPError as e:
        e.close()
        raise RuntimeError(tr('WSM rechazó la solicitud (HTTP {code}). Comprueba el estado del servicio y su versión.').format(code=e.code)) from e
    except (ValueError, RecursionError, http.client.HTTPException) as e:
        raise RuntimeError(tr('Respuesta de WSM incompatible.')) from e


def valid_reply(data):
    # Older successful GETs do not have an "ok" field.
    return isinstance(data, dict) and data.get('ok', True) is True


def valid_resources(data):
    return (valid_reply(data) and type(data.get('running')) is bool
            and all(type(data.get(k)) is int and data[k] > 0
                    for k in ('cpus', 'memory_mib', 'max_cpus', 'max_mib')))


def valid_display(data):
    return (valid_reply(data) and isinstance(data.get('resolution'), str)
            and bool(re.fullmatch(r'[1-9][0-9]{2,4}x[1-9][0-9]{2,4}', data['resolution'])))


def local_data(path, limit):
    """Read bounded regular metadata without evaluating or executing it."""
    try:
        if path.resolve(strict=True) != path.absolute():
            return b''
        with open(path, 'rb', opener=no_follow) as file:
            info = os.fstat(file.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
                return b''
            data = file.read(limit+1)
        return data if len(data) <= limit else b''
    except (OSError, RuntimeError):
        return b''


def local_text(path, limit):
    try:
        return local_data(path, limit).decode('utf-8')
    except UnicodeError:
        return ''


def source_revision(folder):
    """Read a detached HEAD or ordinary branch. Do not invoke Git or hooks."""
    git = folder/'.git'
    head = local_text(git/'HEAD', 512).strip()
    if head.startswith('ref: '):
        ref = head[5:]
        if not re.fullmatch(r'refs/heads/[\w./-]+', ref) or '..' in ref:
            return ''
        head = local_text(git/ref, 128).strip()
        if not head:
            for line in local_text(git/'packed-refs', 2**20).splitlines():
                value, _, name = line.partition(' ')
                if name == ref:
                    head = value
                    break
    return head[:12] if re.fullmatch(r'[a-f0-9]{40}(?:[a-f0-9]{24})?', head) else ''


def compatibility():
    """Source metadata and three read-only schemas, never a binary version claim."""
    unknown = tr('Sin comprobar')
    reims = root/'upstream/reims-vgpu'
    qemu = reims/'vendor/qemu'
    version = local_text(root/'src/wsm-runtime/include/wsm/version.hpp', 4096)
    match = re.search(r'\bkWsmVersion\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"', version)
    qemu_version = local_text(qemu/'VERSION', 64).strip()

    def source(folder, number=''):
        values = [v for v in (number, source_revision(folder)) if v]
        return tr('Código fuente') + ' · ' + ' · '.join(values) if values else unknown

    # /api/health in linux-port f809034 reports a constant 0.1.0, unrelated
    # to kWsmVersion. Validate each endpoint independently, without POSTs.
    def mode(data):
        return (valid_reply(data) and type(data.get('gpu_desktop')) is bool
                and type(data.get('enabled')) is bool)

    probes = (('settings/resources', valid_resources),
              ('settings/display', valid_display),
              ('settings/desktop-mode', mode))
    confirmed = []
    for endpoint, validate in probes:
        try:
            data = api(endpoint)
        except (OSError, ValueError, RuntimeError):
            continue
        if validate(data):
            confirmed.append(endpoint)
    state = tr('Parcial') if confirmed else unknown
    if len(confirmed) == len(probes):
        state = tr('Compatible en las consultas comprobadas')
    return dict(wsm=source(root, match[1] if match else ''), reims=source(reims),
                kernel=os.uname().release,
                qemu=source(qemu, qemu_version if re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', qemu_version) else ''),
                api=' · '.join(confirmed) or tr('Ninguna consulta confirmada'),
                integration=state)

def running(*, timeout=2):
    """Only a refused connection means offline. Unknown is not stopped."""
    try:
        data = api('settings/resources') if timeout == 2 else api('settings/resources', timeout=timeout)
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, ConnectionRefusedError):
            return {}
        raise RuntimeError(tr('No se pudo determinar el estado de macOS.')) from exc
    except (OSError, ValueError) as exc:
        raise RuntimeError(tr('No se pudo determinar el estado de macOS.')) from exc
    if not valid_reply(data) or type(data.get('running')) is not bool:
        raise RuntimeError(tr('Respuesta de WSM incompatible.'))
    return data

def resource_settings():
    # The daemon can read and write settings even when the VM is stopped.
    check()
    resources = api('settings/resources')
    display = api('settings/display')
    if not valid_resources(resources) or not valid_display(display):
        raise RuntimeError(tr('Respuesta de WSM incompatible.'))
    return resources, display['resolution']

class ConfigurationIncomplete(RuntimeError):
    """Snapshot for a manual decision. None means a field was unverifiable."""
    def __init__(self, previous, requested, current, resources_saved):
        self.previous, self.requested, self.current = previous, requested, current
        self.resources_saved = resources_saved
        self.partial = (resources_saved and current[:2] == requested[:2]
                        and current[2] is not None and current[2] != requested[2])
        super().__init__(tr('Configuración aplicada parcialmente') if self.partial
                         else tr('Configuración sin confirmar'))


def _configuration_snapshot():
    # Independent GETs, never a transactional snapshot or permission to write.
    try:
        check()
    except (OSError, ValueError, RuntimeError, sp.SubprocessError):
        return None, None, None

    def read(path):
        try:
            return api(path)
        except (OSError, ValueError, RuntimeError):
            return None

    screen = read('settings/display')
    values = read('settings/resources')
    def positive(key):
        value = values.get(key) if valid_reply(values) else None
        return value if type(value) is int and value > 0 else None
    return (positive('cpus'), positive('memory_mib'),
            screen['resolution'] if valid_display(screen) else None)


def configure(cpu, ram, display, *, expected=None):
    # Serialize cooperating instances from the first snapshot through readback.
    with contextlib.ExitStack() as locks:
        lock_directory(locks, root, fcntl.LOCK_EX)
        return _configure(cpu, ram, display, expected)


def _configure(cpu, ram, display, expected):
    old, old_display = resource_settings()
    previous = old['cpus'], old['memory_mib']
    requested = cpu, ram
    conflict = tr('Los ajustes de WSM han cambiado. Lee los ajustes guardados antes de continuar.')
    if expected is not None and (*previous, old_display) != expected:
        raise RuntimeError(conflict)
    if (type(cpu) is not int or type(ram) is not int or not isinstance(display,str)
            or not 2 <= cpu <= old['max_cpus'] or not 4096 <= ram <= old['max_mib']
            or ram % 256):
        raise ValueError(tr('Supera el límite de este equipo.'))

    def post(path, value):
        response = api(path,value)
        if not isinstance(response,dict) or response.get('ok') is not True:
            raise RuntimeError(tr('WSM no confirmó el cambio.'))

    changed_resources = requested != previous
    changed_display = display != old_display
    if changed_resources:
        # The display GET can take seconds. Recheck before writing CPU and RAM.
        current = api('settings/resources')
        if not valid_resources(current) or (current['cpus'],current['memory_mib']) != previous:
            raise RuntimeError(conflict)

    before, wanted = (*previous, old_display), (*requested, display)
    resources_saved = False
    try:
        if changed_resources:
            post('settings/resources',f'{cpu} {ram}')
            resources_saved = True
        if changed_display:
            if changed_resources:
                current, resolution = resource_settings()
                if (current['cpus'],current['memory_mib'],resolution) != (*requested,old_display):
                    raise RuntimeError(conflict)
            post('settings/display',display)
        saved, saved_display = resource_settings()
    except (OSError, ValueError, RuntimeError, sp.SubprocessError) as original:
        # WSM has no conditional POST. Even a fresh GET cannot make a
        # compensating write safe against a concurrent external client.
        raise ConfigurationIncomplete(before, wanted, _configuration_snapshot(),
                                      resources_saved) from original
    observed = saved['cpus'], saved['memory_mib'], saved_display
    if observed != wanted:
        raise ConfigurationIncomplete(before, wanted, observed, resources_saved)
    if saved['running']:
        return tr('Ajustes guardados. Apaga y vuelve a arrancar macOS para aplicar los recursos.')
    return tr('Ajustes guardados. Se aplicarán al próximo arranque de macOS.')

def check_startup(memory=True):
    """Check the running host, never an installed but inactive kernel."""
    import tomllib
    cfg = tomllib.loads((vm/'vm.toml').read_text())
    release = os.uname().release
    version = re.match(r'^(\d+)\.(\d+)', release)
    # Reims VmConfig::graphics defaults to ReimsVgpu. Older TOML may also
    # spell it "apple-gfx" (serde alias in reims-ctl 6f5b0c8, vm.rs).
    if cfg.get('graphics', 'reims-vgpu') in ('reims-vgpu', 'apple-gfx') and (
            not version or tuple(map(int, version.groups())) < (7, 2)):
        raise RuntimeError(tr('Kernel activo: {kernel}. Reims vGPU necesita Linux 7.2 o posterior. Reinicia Ubuntu con un kernel compatible.').format(kernel=release))
    if not memory:
        return
    required = cfg.get('memory_mib')
    available = re.search(r'^MemAvailable:\s+(\d+) kB', P('/proc/meminfo').read_text(), re.M)
    if not available or type(required) is not int or required <= 0:
        raise RuntimeError(tr('No se pudo comprobar la memoria. Revisa los recursos de macOS.'))
    free = int(available[1]) // 1024
    if free < required:
        raise RuntimeError(tr('RAM insuficiente. Disponibles {free} MiB de los {required} MiB necesarios. Cierra aplicaciones o reduce la memoria de macOS en Configuración.').format(free=free, required=required))


def active_pid():
    """Match RuntimeHost::pid against this installation's executable."""
    try:
        with open(vm/'qemu.pid', 'rb', opener=no_follow) as file:
            info = os.fstat(file.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_size > 32:
                return None
            value = file.read(33).strip()
        if value.isdigit() and (pid := int(value)) > 0 and (P('/proc')/str(pid)/'exe').samefile(
                root/'runtime/reims-ctl/qemu/current/bin/qemu-system-x86_64'):
            return pid
    except OSError:
        pass
    return None


def check_launch():
    check_pending_restore()
    # A running VM already holds its RAM. A stale PID file is not proof.
    if active_pid() is None:
        check_startup()


def check_library_launch():
    # mac.sh ui starts wsmd if absent. Its startup thread can boot a ready VM.
    config = root/'runtime/config'
    try:
        (config/'auto-start').stat()
        (config/'runtime-ready.json').stat()
    except FileNotFoundError:
        return
    if not running():
        check_launch()


def bluetooth_device(device):
    # WSM may report this Apple controller as a generic device.
    return (device.get('kind') == 'bluetooth' or
            (device.get('vendor'), device.get('product')) == (0x05ac, 0x828d))


def launch_states():
    return {'starting': tr('Arrancando macOS…'),
            'waiting_for_guest': tr('Esperando a macOS…'),
            'setup_attention': tr('Revisa la configuración inicial en WSM'),
            'paused': tr('Máquina en pausa'),
            'stopping': tr('Apagando macOS…')}


def optional_status(key):
    try:
        data = api(key, timeout=1)
    except (OSError, RuntimeError, ValueError):
        return {}
    return data if valid_reply(data) else {}


def guest_phase(data, pid):
    if (pid and type(data.get('pid')) is int and data['pid'] == pid
            and isinstance(data.get('state'), str)
            and (data['state'] != 'ready' or data.get('guest_connected', True) is True)):
        return data['state']
    return ''


def launch_observation():
    """watching describes a reporter, never the contents of a frame."""
    pid = active_pid()
    if not pid:
        return None, tr('QEMU aún sin confirmar')
    data = optional_status('vm/status')
    phase = guest_phase(data, pid)
    watching = optional_status('stream/status').get('watching') if phase else None
    if active_pid() != pid:
        return None, tr('QEMU aún sin confirmar')
    state = tr('macOS en marcha') if phase == 'ready' else launch_states().get(phase)
    if type(watching) is bool:
        return state, (tr('QEMU activo · Observador conectado · Imagen sin verificar') if watching else
                       tr('QEMU activo · Esperando al observador de ventanas'))
    return state, tr('QEMU activo · Observador sin confirmar')


def lab_display(data, transport):
    """Lab05 telemetry only. Keep the report compatible with older engines."""
    def size(width, height):
        return all(type(n) is int and 2 <= n <= 32768 for n in (width, height))

    def counter(n):
        return type(n) is int and 0 <= n < 2**64

    w, h, source = data.get('lab_sw'), data.get('lab_sh'), data.get('lab_source')
    if not size(w, h) or type(source) is not int or source not in (0, 1):
        return []
    origin = ('NSScreen', 'CoreGraphics')[source]
    lines = [tr('Pantalla usada para el recorte (puntos)') + f' · {w}×{h} · {origin}']
    changes = data.get('lab_changes')
    if counter(changes):
        lines.append(tr('Cambios de tamaño lógico detectados') + f' · {changes}')
    fw, fh, resizes = data.get('lab_fw'), data.get('lab_fh'), data.get('lab_resizes')
    if transport == 'vnc' and size(fw, fh):
        lines.append(tr('Imagen VNC (píxeles)') + f' · {fw}×{fh}')
        if counter(resizes):
            lines.append(tr('Avisos de cambio de tamaño por RFB') + f' · {resizes}')
    return lines


def graphics_report():
    """Manual bounded GETs. No screenshots, titles, log output or guest commands."""
    check()
    pid = active_pid()
    status = optional_status('vm/status')
    phase = guest_phase(status, pid)
    display = optional_status('settings/display')
    size = display['resolution'] if valid_display(display) else tr('Resolución sin confirmar')
    session = os.getenv('XDG_SESSION_TYPE')
    lines = [tr('Sesión del gestor') + ' · ' + (session if session in ('wayland', 'x11') else '?'),
             tr('Resolución guardada en WSM') + ' · ' + size]
    if size == '1920x1080':
        # The pinned reims-ctl can omit the default size. Only compare explicit
        # settings, without inferring the active framebuffer from the TOML.
        import tomllib
        try:
            extras = tomllib.loads(local_text(vm/'vm.toml', 256*1024)).get('extra_env')
        except (ValueError, RecursionError):
            extras = None
        fallback = extras.get('REIMS_VGPU_HEADLESS_MODE') if isinstance(extras, dict) else None
        if fallback != size and valid_display({'resolution':fallback}):
            lines.append(tr('Tamaño de reserva distinto en la configuración de Reims') + ' · ' + fallback)
    if not phase:
        return '\n'.join(lines + [tr('Sin sesión de macOS confirmada para esta instalación.')])
    mode = optional_status('settings/desktop-mode')
    gpu, desktop = mode.get('gpu_desktop'), mode.get('enabled')
    apps = gpu is False and desktop is False
    label = (tr('Escritorio GPU') if gpu is True else tr('Modo apps') if apps else
             tr('Escritorio') if gpu is False and desktop is True else tr('Modo sin confirmar'))
    state = tr('macOS en marcha') if phase == 'ready' else launch_states().get(phase, tr('Estado de macOS sin confirmar'))
    lines.append(state + ' · ' + label)
    measured = []
    if apps:
        scale = optional_status('settings/ui-scale').get('scale')
        if type(scale) is int and 1 <= scale <= 1000:
            lines.append(tr('Escala de ventanas indicada por WSM') + f' · {scale} %')
        data = optional_status('stream/status')
        watching = data.get('watching')
        lines.append(tr('Observador de ventanas') + ' · ' +
                     (tr('Conectado') if watching is True else tr('Desconectado') if watching is False else '?'))
        if watching is True:
            transport = data.get('transport')
            frames = data.get('frames')
            lines.append(tr('Transporte indicado por WSM') + ' · ' +
                         (transport if transport in ('vnc', 'screendump') else '?'))
            lines.append(tr('Fotogramas globales acumulados') + ' · ' +
                         (str(frames) if type(frames) is int and 0 <= frames < 2**64 else '?'))
            measured = lab_display(optional_status('stream/latency'), transport)
            lines.extend(measured)
            try:
                windows = api('stream/windows', timeout=1)
            except (OSError, RuntimeError, ValueError):
                windows = None
            lines.append(finder_summary(windows))
    if active_pid() != pid:
        return tr('El estado de macOS ha cambiado. Vuelve a intentarlo.')
    if measured:
        lines.append(tr('El motor informa de las medidas que utiliza. Comprueba la imagen y los clics en macOS.'))
    else:
        lines.append(tr('La resolución guardada puede estar pendiente. WSM no confirma qué imagen ves ni el tamaño lógico actual de macOS.'))
    return '\n'.join(lines)


def finder_overlap(windows):
    """Count distinct Finder windows that intersect in guest coordinates.

    WSM's covered counter can omit other windows of the same process. Bound
    pairwise work and never report positions or identifiers to the user.
    """
    if len(windows) > 64:
        return '?'
    rects = {}
    for item in windows:
        wid, x, y = item.get('wid'), item.get('x'), item.get('y')
        if (type(wid) is not int or not 0 < wid < 2**32 or wid in rects
                or any(type(v) is not int or abs(v) >= 100000 for v in (x, y))):
            return '?'
        rects[wid] = (x, y, x + item['w'], y + item['h'])
    overlapping = set()
    for wid, (left, top, right, bottom) in rects.items():
        for other, (x0, y0, x1, y1) in rects.items():
            if wid < other and left < x1 and right > x0 and top < y1 and bottom > y0:
                overlapping.update((wid, other))
    return str(len(overlapping))


def finder_focus_summary(windows, numbered):
    """Compare Lab04's last host selection with the front guest window, not key delivery."""
    unknown = tr('Sin confirmar')
    host = guest = unknown
    if numbered:
        flags = [w.get('finder_focus') for w in windows]
        if all(type(f) is int and 0 <= f <= 3 for f in flags):
            selected = [f'#{i}' for i, f in enumerate(flags, 1) if f & 1]
            front = [f'#{i}' for i, f in enumerate(flags, 1) if f & 2]
            if len(selected) <= 1 and len(front) <= 1:
                host = selected[0] if selected else unknown
                guest = front[0] if front else unknown
    return (tr('Última selección de Finder en GNOME') + ' · ' + host + ' / ' +
            tr('Ventana al frente en macOS') + ' · ' + guest)


def finder_summary(windows):
    unknown = tr('Geometría de Finder sin confirmar')
    if not isinstance(windows, list):
        return unknown
    main = []
    for item in windows:
        if not valid_reply(item) or not isinstance(item.get('bundle'), str):
            return unknown
        if item['bundle'].casefold() != 'com.apple.finder':
            continue
        if any(type(item.get(k)) is not int for k in ('layer','missing','w','h','covered')):
            return unknown
        menu = item.get('menu', 0)
        if type(menu) is not int or menu not in (0, 1):
            return unknown
        if item['layer'] != 0 or item['missing'] != 0 or menu:
            continue
        w, h, count = item['w'], item['h'], item['covered']
        if not (0 < w < 100000 and 0 < h < 100000 and -1 <= count < 100000):
            return unknown
        main.append(item)
    if not main:
        return tr('WSM no indica ventanas principales de Finder en esta muestra.')
    lines = [tr('Finder en puntos de macOS') + f" ({len(main)})"]
    # Number by stable guest IDs within a sample, never by the changing z order.
    numbered = False
    if 1 < len(main) <= 64:
        ids = [w.get('wid') for w in main]
        if all(type(i) is int and 0 < i < 2**32 for i in ids) and len(set(ids)) == len(ids):
            main.sort(key=lambda w: w['wid'])
            numbered = True
    for i, item in enumerate(main[:6], 1):
        prefix = f'#{i} · ' if numbered else ''
        count = item['covered']
        lines.append(prefix + f"{item['w']}×{item['h']} · " + tr('Regiones tapadas') + f" {count if count >= 0 else '?'}")
    if len(main) > 6:
        lines.append('…')
    if len(main) > 1 and any('finder_focus' in w for w in main):
        lines.append(finder_focus_summary(main, numbered))
    if all(type(item.get('x')) is int and abs(item['x']) < 100000 for item in main):
        left = sum(item['x'] < 0 for item in main)
        if left:
            lines.append(tr('Posible recorte izquierdo · Ventanas de Finder con posición horizontal negativa') + f' · {left}')
    if len(main) > 1:
        lines.append(tr('Ventanas de Finder que se solapan entre sí en macOS') + ' · ' + finder_overlap(main))
        lines.append(tr('El solapamiento por sí solo no confirma una imagen duplicada en GNOME.'))
    return '\n'.join(lines)


def window_reported(rows, name):
    """Desktop entries are synthetic. App windows need at least one submitted frame."""
    return isinstance(rows, list) and any(
        valid_reply(row) and isinstance(row.get('title'), str)
        and row['title'].strip().casefold() == name.strip().casefold()
        and (row.get('desktop') is True or (type(row.get('frames')) is int and row['frames'] > 0))
        for row in rows)


def usb_host_hci(device):
    """Match one Linux HCI controller to the exact USB device, never just a VID/PID."""
    bus = device['bus']
    usb = P('/sys/bus/usb/devices')
    controllers = P('/sys/class/bluetooth')
    try:
        # USB entries include interfaces (1-2:1.0) as well as devices (1-2).
        matches = [item for item in usb.iterdir()
                   if re.fullmatch(rf'{bus}-[0-9]+(?:\.[0-9]+)*', item.name)
                   and int((item/'devnum').read_text()) == device['address']]
        if len(matches) != 1:
            return None
        node = matches[0].resolve(strict=True)
        def identity():
            return (int((node/'busnum').read_text()), int((node/'devnum').read_text()),
                    int((node/'idVendor').read_text(), 16), int((node/'idProduct').read_text(), 16))
        expected = (bus, device['address'], device['vendor'], device['product'])
        if identity() != expected:
            return None
        found = False
        for controller in controllers.iterdir():
            if not re.fullmatch(r'hci[0-9]+', controller.name):
                continue
            # A hub is also an ancestor. Only count the nearest USB device.
            parents = controller.resolve(strict=True).parents
            owner = next((p for p in parents if re.fullmatch(r'[0-9]+-[0-9]+(?:\.[0-9]+)*', p.name)), None)
            if owner == node:
                found = True
                break
        return found if matches[0].resolve(strict=True) == node and identity() == expected else None
    except (OSError, RuntimeError, ValueError):
        return None


def usb_devices():
    check()
    try:
        result = api('usb/devices')
    except (OSError, RuntimeError, ValueError) as exc:
        raise RuntimeError(tr('No se pudo consultar USB. Comprueba el servicio y la versión de WSM.')) from exc
    if not isinstance(result, dict) or result.get('ok') is not True or not isinstance(result.get('devices'), list):
        raise RuntimeError(tr('Respuesta de WSM incompatible.'))
    devices = []
    addresses = set()
    for item in result['devices']:
        if not isinstance(item, dict):
            raise RuntimeError(tr('Respuesta de WSM incompatible.'))
        d = dict(item)
        d.setdefault('vendor', 1452)  # Legacy Apple-only API
        if (any(type(d.get(k)) is not int or not 1 <= d[k] <= limit for k, limit in
                [('vendor',65535), ('product',65535), ('bus',255), ('address',127)])
                or type(d.get('attached')) is not bool
                or type(d.get('auto', False)) is not bool
                or not isinstance(d.get('problem', ''), str)
                or not isinstance(d.get('kind', ''), str)
                or (d.get('kind') == 'bluetooth' and 'vendor' not in item)):
            raise RuntimeError(tr('Respuesta de WSM incompatible.'))
        address = (d['bus'], d['address'])
        if address in addresses:
            raise RuntimeError(tr('El dispositivo USB ha cambiado. Actualiza la lista.'))
        addresses.add(address)
        d.pop('host_hci', None)  # Derived locally, never trusted from the API.
        if bluetooth_device(d):
            d['host_hci'] = usb_host_hci(d)
        problem = d.get('problem', '')
        # WSM may return system-wide commands. Explain the cause locally,
        # without suggesting changes to udev or disabling host services.
        if problem.startswith("Linux doesn't let WSM open"):
            d['problem'] = tr('WSM no tiene permiso para acceder a este dispositivo en Linux.')
        elif problem.startswith('Another program on this PC'):
            d['problem'] = tr('Otro programa está usando el dispositivo en Linux.')
        elif problem == 'The device was unplugged.':
            d['problem'] = tr('Dispositivo desconectado. Actualiza la lista.')
        elif problem and not re.fullmatch(r'[\w.-]{1,32}', problem):
            d['problem'] = tr('WSM no puede usar este dispositivo USB.')
        if d['vendor'] == 1452 or (d.get('kind') == 'bluetooth' and 'vendor' in item):
            devices.append(d)
    return devices


def change_usb(device):
    # Revalidate the exact enumeration and ownership after user confirmation.
    if usb_devices().count(device) != 1:
        raise RuntimeError(tr('El dispositivo USB ha cambiado. Actualiza la lista.'))
    attach = not device['attached']
    if attach and device.get('problem'):
        raise RuntimeError(device['problem'])
    if attach:
        status = api('vm/status')
        if (not valid_reply(status) or type(status.get('pid')) is not int
                or status['pid'] <= 0 or status['pid'] != active_pid()):
            raise RuntimeError(tr('Arranca macOS y espera a que esté listo.'))
    body = ' '.join(str(device[k]) for k in ('bus','address','product','vendor'))
    result = api('usb/attach' if attach else 'usb/detach', body)
    if not isinstance(result, dict) or result.get('ok') is not True:
        raise RuntimeError(tr('WSM no pudo cambiar la conexión USB.'))


def restart_vm(mode, disconnect, *, check_engine=no_progress):
    """Use WSM's normal guest shutdown, retaining the daemon for the selected boot."""
    if mode not in ('window', 'start', 'apps'):
        raise ValueError(tr('Modo de arranque desconocido.'))
    check()
    with boot_lock() as locks:
        return _restart_vm(mode, disconnect, locks, check_engine)


def _restart_vm(mode, disconnect, locks, check_engine=no_progress):
    pidfile = vm/'qemu.pid'
    status = api('vm/status')
    pid = status.get('pid') if valid_reply(status) else None
    if type(pid) is not int or pid < 0:
        raise RuntimeError(tr('Respuesta de WSM incompatible.'))
    if pid == 0:
        raise RuntimeError(tr('macOS no está en marcha. Utiliza el botón de arranque.'))
    # Reject an endpoint referring to a different installation.
    if pid != active_pid():
        raise RuntimeError(tr('No se pudo confirmar la identidad de la máquina en marcha.'))
    check_startup(memory=False)
    check_engine()
    disconnect()
    check()
    current = api('vm/status')
    if (not valid_reply(current) or type(current.get('pid')) is not int
            or current['pid'] != pid or active_pid() != pid):
        raise RuntimeError(tr('El estado de macOS ha cambiado. Vuelve a intentarlo.'))
    check_engine()
    run(binario, 'stop', timeout=650)
    # The CLI can exit without a running service. Require positive evidence that
    # the original guest has stopped; an unavailable API is not proof.
    deadline = time.monotonic() + 30
    while True:
        check()
        stopped = api('vm/status')
        if not valid_reply(stopped) or type(stopped.get('pid')) is not int:
            raise RuntimeError(tr('No se pudo confirmar el apagado. No se iniciará otra máquina.'))
        if stopped['pid'] == 0:
            try:
                pidfile.lstat()
            except FileNotFoundError:
                break
        if stopped['pid'] not in (0,pid) or time.monotonic() >= deadline:
            raise RuntimeError(tr('No se pudo confirmar el apagado. No se iniciará otra máquina.'))
        time.sleep(0.5)
    check()
    check_startup()
    return boot_command(mode, locks, previous=pid, check_engine=check_engine)


@contextlib.contextmanager
def boot_lock():
    """Serialize explicit mode changes, including shutdown, under maintenance exclusion."""
    with contextlib.ExitStack() as locks:
        locks.enter_context(backup_lock(launch=True, exclusive=True))
        yield locks


def run_boot(script, mode, locks, timeout=600):
    # mac.sh can wait on flock -o and a second shell. Killing just the first
    # shell on timeout leaves an orphan boot outside the maintenance lock.
    import threading
    proc = sp.Popen([script, mode], stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    try:
        code = proc.wait(timeout)
    except sp.TimeoutExpired:
        retained = locks.pop_all()
        def reap():
            with retained:
                proc.wait()
        try:
            threading.Thread(target=reap, daemon=False).start()
        except RuntimeError:
            reap()
        raise RuntimeError(tr('WSM sigue ocupado. Se mantienen los bloqueos hasta que termine la orden. Consulta Resumen y no repitas el arranque.')) from None
    if code:
        raise RuntimeError(tr('WSM no completó la orden. Consulta Resumen y el diagnóstico antes de reintentar.'))


def boot_command(mode, locks, previous=None, *, check_engine=no_progress):
    """Called under boot_lock. Never retry a command with an ambiguous outcome."""
    check_pending_restore()
    try:
        check_engine()
        run_boot(root/'scripts/mac.sh', mode, locks)
        check_engine()
        final = api('vm/status')
        pid = active_pid()
        phase = guest_phase(final, pid) if valid_reply(final) else ''
        if not phase or pid == previous:
            raise RuntimeError(tr('Arranque sin confirmar. Consulta Resumen antes de volver a intentarlo.'))
        display = api('settings/desktop-mode')
        if (not valid_reply(display) or display.get('gpu_desktop') is not (mode != 'apps')
                or (mode == 'apps' and display.get('enabled') is not False)
                or (mode != 'apps' and (root/'runtime/config/gpu-desktop-window').exists() != (mode == 'window'))):
            raise RuntimeError(tr('No se pudo confirmar el modo solicitado. Consulta Resumen antes de reintentar.'))
        if phase != 'ready' or active_pid() != pid:
            raise RuntimeError(tr('Sesión sin confirmar. Consulta Resumen antes de volver a arrancar.'))
        if mode == 'apps' and (optional_status('stream/status').get('watching') is not True or active_pid() != pid):
            raise RuntimeError(tr('Sesión sin confirmar. Consulta Resumen antes de volver a arrancar.'))
        check_engine()
    except (sp.TimeoutExpired, OSError) as exc:
        raise RuntimeError(tr('Arranque sin confirmar. Consulta Resumen antes de volver a intentarlo.')) from exc
    if mode == 'apps':
        return tr('WSM indica modo apps. Comprueba la imagen al abrir una aplicación.')
    return tr('WSM indica escritorio GPU. Comprueba la imagen. La preferencia de ventana se aplica al arrancar.')


def catalog():
    # Optional fallback only. A build without the UI source must still be
    # able to use the real guest scan, cached apps and desktop launchers.
    src = local_text(root/'src/wsm-manager/app.js', 2**20)
    block = re.search(r'\bconst\s+SYSTEM_APPS\s*=\s*\[(.*?)\]\s*;', src, re.S)
    if not block:
        return []
    apps = {}
    for obj in re.findall(r'\{([^{}]*)\}', block[1]):
        fields = dict(re.findall(r'\b(id|name|path)\s*:\s*"([^"\\\x00-\x1f\x7f]+)"', obj))
        if (len(fields) == 3 and re.fullmatch(r'[a-zA-Z0-9._-]+', fields['id'])
                and supported(fields['path'])):
            apps.setdefault(fields['id'].casefold(), (fields['id'], fields['name'], fields['path']))
    return list(apps.values())

def add(path, found=()):
    check()
    if running().get('running') is not True:
        raise RuntimeError(tr('Arranca macOS y espera a que esté listo.'))
    if not supported(path): raise ValueError(tr("Ruta desconocida"))
    if path not in [x[2] for x in found] and path not in [x[2] for x in catalog()]:
        raise ValueError(tr('Ruta desconocida'))
    with backup_lock(launch=True):
        response = api('apps/add-builtin', path)
        # wsmd accepts a background job. Acceptance does not mean installation.
        if (not isinstance(response, dict) or response.get('ok') is not True
                or type(response.get('job')) is not int or response['job'] <= 0):
            raise RuntimeError(tr('WSM no confirmó el alta. Actualiza la lista antes de volver a intentarlo.'))
    return tr('Solicitud aceptada. Actualiza la lista cuando WSM termine de añadir la aplicación.')

def probe_resources(*, timeout=2):
    """Return resources and positive evidence of shutdown from a single probe."""
    try:
        data = running(timeout=timeout)
    except RuntimeError as exc:
        raise RuntimeError(tr('No se pudo confirmar que WSM esté cerrado.')) from exc
    if data:
        return data, False
    # Only ENOENT is evidence of absence. A permission error is inconclusive.
    try:
        (vm/'qemu.pid').lstat()
    except FileNotFoundError:
        daemon = run('pgrep', '-u', str(os.getuid()), '-x', 'wsmd', ok=(0, 1), timeout=3)
        return {}, not daemon
    return {}, False


def offline():
    check()
    if not probe_resources()[1]:
        raise RuntimeError(tr('Cierra WSM y apaga macOS antes de continuar.'))


def no_follow(path, flags):
    return os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK)


def sha(p, progress=None):
    with open(p, 'rb', opener=no_follow) as f:
        if progress is None:
            return hashlib.file_digest(f, 'sha256').hexdigest()
        total = os.fstat(f.fileno()).st_size
        done, last = 0, -1
        digest = hashlib.sha256()
        while chunk := f.read(4 * 2**20):
            digest.update(chunk)
            done += len(chunk)
            fraction = min(1.0, done/total) if total else 1.0
            percent = int(fraction*100)
            if percent != last:
                progress(fraction)
                last = percent
        return digest.hexdigest()


def hash_files(folder, progress, phase):
    for name in files:
        message = phase + ' · ' + name
        progress(message)
        yield name, sha(folder/name, lambda value: progress(message, value))

def read_sums(folder):
    # Accept GNU sha256sum text and binary markers. No duplicate/partial lists.
    sums = {}
    with open(folder/'SHA256SUMS', 'rb', opener=no_follow) as stream:
        raw = stream.read(4097)
    if len(raw) <= 4096:
        for line in raw.splitlines():
            match = re.fullmatch(rb'([0-9a-f]{64}) [ *]([a-zA-Z0-9_.-]+)', line)
            if not match or match[2].decode() in sums:
                break
            sums[match[2].decode()] = match[1].decode()
        else:
            if set(sums) == set(files):
                return sums
    raise ValueError(tr('SHA256SUMS debe contener una suma por cada uno de los cinco archivos de la máquina.'))


def check_hashes(folder, sums, progress=None):
    hashes = (hash_files(folder, progress, tr('Verificando SHA-256')) if progress is not None
              else ((name, sha(folder/name)) for name in files))
    for name, digest in hashes:
        if digest != sums[name]:
            raise ValueError(tr('Firma SHA-256 incorrecta en ') + name)


def final_hashes(folder, sums, progress):
    """Measure one read of the five files. No UI calls during the commit checks."""
    phase = tr('Verificación final antes del intercambio')
    progress(phase)
    sizes = {name: (folder/name).lstat().st_size for name in files}
    total = sum(sizes.values())
    done = 0
    for name, size in sizes.items():
        def report(fraction):
            if total:
                progress(phase, (done + fraction * size) / total)
        if sha(folder/name, report) != sums[name]:
            raise ValueError(tr('Firma SHA-256 incorrecta en ') + name)
        done += size


def check_images(folder, progress):
    img = compact_image_tool()
    for name in files[:2]:
        progress(tr('Comprobando QCOW2') + ' · ' + name)
        require_independent(img, folder/name)
        run(img, 'check', '-f', 'qcow2', folder/name, timeout=1800)


def verify(folder, progress=no_progress, expected=None):
    check_location()
    check()
    folder = P(folder)
    before = check_selection(folder, expected)
    sums = read_sums(folder)
    check_hashes(folder/'wsm-default', sums, progress)
    check_images(folder/'wsm-default', progress)
    check_selection(folder, before)
    return tr('Verificados cinco SHA-256 y ambos discos QCOW2.')


def backup_identity(folder):
    st = P(folder).lstat()
    if not stat.S_ISDIR(st.st_mode):
        raise ValueError(tr('La copia no es una carpeta real.'))
    return (st.st_dev, st.st_ino, st.st_ctime_ns)



def location_settings():
    prefs = DesktopPreferences(perfil)
    prefs.path = prefs.path.with_name('copias-' + prefs.path.name)
    return prefs


def stored_location():
    prefs = location_settings()
    try:
        prefs.check_file()
    except FileNotFoundError:
        return None
    data = json.loads(prefs.path.read_text())
    if not isinstance(data, dict) or not isinstance(data.get('inode'), int):
        raise ValueError(tr('Ubicación incorrecta'))
    # One inode survives an atomic rename, even if the manager was interrupted.
    for key in ('target', 'source'):
        if not isinstance(data.get(key), str):
            raise ValueError(tr('Ubicación incorrecta'))
        path = P(data[key])
        if path.name != 'backups' or not path.is_absolute() or path.resolve() != path:
            continue
        try:
            if backup_identity(path)[1] == data['inode']:
                return path
        except (FileNotFoundError, NotADirectoryError):
            continue
    raise ValueError(tr('No se encuentra la carpeta de copias configurada. Comprueba el montaje y reinicia el gestor.'))


def check_location():
    saved = stored_location()
    if back == root/'.unavailable-backup-location' or (saved is not None and (saved != back or equipo.device(back) != perfil['uuid'])):
        raise RuntimeError(tr('La ubicación ha cambiado. Reinicia el gestor.'))


def move_backups(parent, progress=no_progress):
    global back
    offline()
    check_location()
    parent = P(parent)
    target = parent/'backups'
    source = back

    def validate():
        if (not parent.is_absolute() or parent.resolve(strict=True) != parent
                or source.resolve(strict=True) != source or equipo.is_under(parent, source)
                or (parent != root and equipo.is_under(parent, root))
                or 'backups' in parent.parts or not parent.is_dir()
                or parent.stat().st_uid != os.getuid() or parent.stat().st_mode & 0o022
                or source.stat().st_uid != os.getuid()
                or not os.access(parent, os.W_OK | os.X_OK)):
            raise ValueError(tr('Elige una carpeta propia sin enlaces ni escritura compartida, fuera de WSM o su raíz original.'))
        if target.exists() or target.is_symlink():
            raise ValueError(tr('Ya existe una carpeta backups en el destino. Elige otra carpeta.'))
        if (equipo.device(parent) != perfil['uuid'] or equipo.device(source) != perfil['uuid']
                or len({p.stat().st_dev for p in (parent, source, vm)}) != 1):
            raise ValueError(tr('Se requiere el mismo volumen'))
        backup_mounts(source)

    with backup_lock() as fd:
        prefs = location_settings()

        previous = prefs.revision()
        check_location()
        validate()
        identity = backup_identity(source)
        if identity[:2] != (os.fstat(fd).st_dev, os.fstat(fd).st_ino):
            raise RuntimeError(tr('La ubicación ha cambiado. Reinicia el gestor.'))
        candidates = [p for p in source.iterdir() if not p.is_symlink() and
                      not p.name.startswith('.') and (p/'SHA256SUMS').is_file()]
        if candidates:
            newest = max(candidates, key=lambda p: p.stat().st_mtime_ns)
            backup_inventory(newest)
            verify(newest, progress)
        elif any(source.iterdir()):
            raise ValueError(tr('Crea primero una copia verificada.'))
        offline()
        validate()
        if backup_identity(source) != identity:
            raise RuntimeError(tr('La ubicación ha cambiado. Reinicia el gestor.'))
        libc = ctypes.CDLL(None, use_errno=True)
        location = dict(source=str(source), target=str(target), inode=identity[1])
        if prefs.revision() != previous:
            raise RuntimeError(tr('La ubicación ha cambiado. Reinicia el gestor.'))
        prefs.write_json(location, revision=previous)
        published = prefs.revision()
        directory = os.open(prefs.directory, os.O_DIRECTORY | os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        # The saved inode resolves either location after an interruption.
        # Confirm the move only after both parent directories are durable.
        with directory_fd(source.parent) as src, directory_fd(parent) as dst:
            if (published is None or json.loads(local_text(prefs.path, 65536)) != location
                    or prefs.revision() != published
                    or not os.path.samestat(os.fstat(fd), os.stat(source.name, dir_fd=src, follow_symlinks=False))):
                raise RuntimeError(tr('La ubicación ha cambiado. Reinicia el gestor.'))
            if libc.renameat2(src, os.fsencode(source.name), dst, os.fsencode(target.name), 1):
                raise OSError(ctypes.get_errno(), tr('No se pudo mover la carpeta de copias.'))
            back = target
            try:
                try:
                    os.fsync(dst)
                finally:
                    os.fsync(src)
                if prefs.revision() != published:
                    raise RuntimeError(tr('La ubicación ha cambiado. Reinicia el gestor.'))
                check_location()
            except (OSError, RuntimeError, ValueError, sp.SubprocessError) as exc:
                raise RuntimeError(tr('Operación sin confirmar. No arranques WSM ni borres archivos. Revisa estas rutas: ')
                                   + '\n' + '\n'.join(map(str, (source, target, exc)))) from exc
    return tr('Directorio de copias') + '\n' + str(back)


def backup_mounts(folder, mounts=None):
    if mounts is None:
        mounts = equipo.mounts()
    if any(equipo.is_under(p, folder) for p in mounts):
        raise ValueError(tr('La copia contiene un punto de montaje.'))

def machine_inventory(path, *, stored=False, compact_stage=None):
    """Only these five files are portable. Never restore runtime state."""
    identity = backup_identity(path)
    if path.resolve(strict=True) != path.absolute() or path.lstat().st_uid != os.getuid():
        raise ValueError(tr('La ruta de la máquina no es segura.'))
    names = {p.name for p in path.iterdir()}
    for name in files:
        if name not in names:
            raise ValueError(tr('Falta un archivo de la máquina: ') + name)
    # WSM Linux-port f809034 and its reims-ctl keep generated state here.
    # Record its identity but never copy it into a prepared machine.
    allowed = set(files) | {'wsm-profile', 'wsm-welcome-restart', 'qemu.log',
                            'OVMF-License.txt', 'OVMF-OvmfPkg-License.txt'}
    if stored:
        allowed.add('qemu.pid')
    entries = {}

    def record(name, directory=False):
        st = (path/name).lstat()
        valid = stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode) and st.st_nlink == 1
        if not valid or st.st_dev != identity[0] or st.st_uid != os.getuid():
            raise ValueError(tr('Tipo de archivo no admitido en la copia: ') + name)
        entries[name] = file_identity(st)

    for name in sorted(names):
        if compact_stage is not None and path/name == compact_stage:
            continue
        if name in allowed or re.fullmatch(r'qemu\.pid\.stale-[0-9]+', name):
            record(name)
        elif name in ('snapshots', 'logs'):
            record(name, directory=True)
            for child in (path/name).iterdir():
                item = name + '/' + child.name
                if name != 'logs' or not re.fullmatch(r'(?:qemu|serial)(?:\.[1-4])?\.log', child.name):
                    raise ValueError(tr('La máquina contiene elementos no admitidos: ') + item)
                record(item)
        else:
            raise ValueError(tr('La máquina contiene elementos no admitidos: ') + name)
    return identity, entries


def file_identity(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def check_selection(folder, expected):
    current = backup_inventory(folder)
    if expected is not None and current != expected:
        raise RuntimeError(tr('La copia seleccionada ha cambiado. Actualiza la lista.'))
    return current


def dated_backup(folder):
    return bool(re.fullmatch(r'[\w .-]+-\d{8}-\d{6}', folder.name))


def list_backups(issues=None):
    """List complete layouts, not verified contents. Report excluded entries."""
    check_location()
    if back.is_symlink():
        raise ValueError(tr('Enlaces no admitidos'))
    try:
        current = back.lstat()
    except FileNotFoundError:
        if back == root/'backups':
            return [], False
        raise
    mounts = equipo.mounts()
    if not stat.S_ISDIR(current.st_mode) or back.resolve(strict=True) != back or back in mounts:
        raise ValueError(tr('Ubicación incorrecta'))
    copies = []
    excluded = False
    for path in back.iterdir():
        if path.name.startswith('.'):
            if (path.name.startswith(('.parcial-', '.pendiente-Anterior-', '.eliminando-')) or
                    (path.name.startswith('.restaurar-') and not legacy_restore_remnant(path, mounts))):
                excluded = True
                if issues is not None:
                    issues.append((path.name, tr('Operación pendiente o incompleta')))
            continue
        try:
            reason = tr('Revisa la estructura de la copia')
            backup_inventory(path, mounts=mounts)
            reason = tr('Revisa el contenido de SHA256SUMS')
            read_sums(path)
            reason = tr('No se pudo leer el elemento')
            copies.append((path.stat().st_mtime_ns, path))
        except (OSError, ValueError, RuntimeError) as exc:
            excluded = True
            if issues is not None:
                issues.append((path.name, tr('No se pudo leer el elemento') if isinstance(exc, OSError)
                               else reason))
    if not os.path.samestat(current, back.lstat()):
        raise RuntimeError(tr('La ubicación ha cambiado. Reinicia el gestor.'))
    return [p for _, p in sorted(copies, reverse=True)], excluded


def backup_inventory(folder, *, mounts=None):
    # Direct, visible, complete backups only; never follow links or mounts.
    folder = P(folder)
    if back.is_symlink():
        raise ValueError(tr('Enlaces no admitidos'))
    if folder.parent != back or folder.name.startswith('.') or folder.is_symlink() or not folder.is_dir():
        raise ValueError(tr('Ubicación incorrecta'))
    if not folder.name.isprintable() or not folder.name.strip():
        raise ValueError(tr('La copia debe ser una carpeta directa de backups con un nombre válido.'))
    identity = backup_identity(folder)
    if identity[0] != back.stat().st_dev or folder.lstat().st_uid != os.getuid():
        raise ValueError(tr('Ubicación incorrecta'))
    if (folder.resolve(strict=True) != folder.absolute()
            or folder.resolve() == vm.resolve()
            or equipo.is_under(vm.resolve(), folder.resolve())):
        raise ValueError(tr('La ruta de la copia no es segura o coincide con la máquina activa.'))
    backup_mounts(folder, mounts)
    # Older complete backups created outside the manager include WSM config
    # and version notes. Recognize only these known auxiliary entries.
    layout = {'SHA256SUMS': stat.S_ISREG, 'wsm-default': stat.S_ISDIR}
    legacy = {'config': stat.S_ISDIR, 'kernel.txt': stat.S_ISREG,
              'version-wsm.txt': stat.S_ISREG}
    names = {p.name for p in folder.iterdir()}
    missing = layout.keys() - names
    unexpected = names - (layout.keys() | legacy.keys())
    if missing:
        raise ValueError(tr('Faltan elementos de la copia: ') + ', '.join(sorted(missing)))
    if unexpected:
        raise ValueError(tr('La copia contiene elementos no reconocidos: ') + ', '.join(sorted(unexpected)))
    for name in sorted(names):
        valid_type = (layout | legacy)[name]
        if not valid_type((folder/name).lstat().st_mode):
            raise ValueError(tr('Tipo de archivo no admitido en la copia: ') + name)
    machine_inventory(folder/'wsm-default', stored=True)
    return identity, backup_entries(folder, identity[0])


def backup_entries(folder, device):
    # Reject unexpected objects, links and filesystem boundaries in the tree.
    def walk_error(exc):
        raise exc
    entries = []
    for current, dirs, names in os.walk(folder, followlinks=False, onerror=walk_error):
        for name in sorted(dirs+names):
            p = P(current)/name
            st = p.lstat()
            if (st.st_dev != device or not (stat.S_ISDIR(st.st_mode) or
                    (stat.S_ISREG(st.st_mode) and st.st_nlink == 1))):
                raise ValueError(tr('Enlaces no admitidos'))
            entries.append((str(p.relative_to(folder)), *file_identity(st)))
    return tuple(sorted(entries))


def legacy_restore_remnant(path, mounts):
    # A successful 2.9.6 restore left mkdtemp's eight-character suffix and
    # only a copy of the selected manifest. Never follow or remove this entry.
    if not re.fullmatch(r'\.restaurar-[a-z0-9_]{8}', path.name):
        return False
    try:
        backup_mounts(path, mounts)
        if not stat.S_ISDIR(path.lstat().st_mode) or {p.name for p in path.iterdir()} != {'SHA256SUMS'}:
            return False
        manifest = (path/'SHA256SUMS').lstat()
        if not stat.S_ISREG(manifest.st_mode) or manifest.st_nlink != 1:
            return False
        read_sums(path)
    except (OSError, ValueError, RuntimeError, sp.SubprocessError):
        return False
    return True


def check_pending_restore(fd=None):
    """Use the configured directory. A missing first-ever backups folder is normal."""
    # An interrupted exchange can leave the only original disk in this folder.
    try:
        stages = sorted(p for p in vm.iterdir() if p.name.startswith('.compactando-'))
    except FileNotFoundError:
        stages = []  # Installation presence is checked separately by check().
    if stages:
        raise RuntimeError(tr('Compactación pendiente. No arranques WSM ni borres archivos. Revisa las rutas en los detalles.')
                           + '\n' + '\n'.join(map(str, (vm, *stages))))
    try:
        check_location()
        try:
            current = back.lstat()
        except FileNotFoundError:
            if fd is None and back == root/'backups':
                return
            raise
        mounts = equipo.mounts()
        if (not stat.S_ISDIR(current.st_mode) or back.resolve(strict=True) != back
                or (fd is not None and not os.path.samestat(current, os.fstat(fd)))
                or back in mounts):
            raise ValueError(tr('Ubicación incorrecta'))
        paths = []
        for path in sorted(back.iterdir()):
            if path.name.startswith('.restaurar-') and not legacy_restore_remnant(path, mounts):
                paths.append(path)
            if path.name.startswith('.pendiente-Anterior-'):
                paths.extend((path, back/path.name.removeprefix('.pendiente-')))
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, sp.SubprocessError) as exc:
        raise RuntimeError(tr('No se pudo comprobar si hay una restauración pendiente. Revisa la ubicación de las copias.')
                           + '\n' + str(back) + '\n' + str(exc)) from exc
    if paths:
        raise RuntimeError(tr('Restauración pendiente. No arranques WSM ni borres archivos. Revisa las rutas en los detalles.')
                           + '\n' + '\n'.join(map(str, (vm, *paths))))


def lock_directory(stack, path, mode):
    # Each acquisition needs its own open file description, also within one
    # process. Closing it releases the flock even on exceptional exits.
    try:
        fd = stack.enter_context(directory_fd(path))
        fcntl.flock(fd, mode | fcntl.LOCK_NB)
        if path.resolve(strict=True) != path or not os.path.samestat(os.fstat(fd), path.lstat()):
            raise RuntimeError(tr('La ubicación ha cambiado. Reinicia el gestor.'))
        return fd
    except BlockingIOError:
        raise RuntimeError(tr('Hay una operación de copias, configuración o arranque en curso.')) from None
    except OSError as exc:
        raise RuntimeError(tr('No se pudo adquirir o comprobar el bloqueo. Revisa la carpeta y sus permisos.')
                           + '\n' + str(path) + '\n' + str(exc)) from exc


@contextlib.contextmanager
def backup_lock(*, launch=False, create=False, exclusive=False):
    """Lock the installation first, then its backups directory if present."""
    if launch and create:
        raise ValueError('launch and create are mutually exclusive')
    # Mode changes and restarts must also exclude indirect launches. Neither
    # a shared launch nor an exclusive one should create the backup folder.
    mode = fcntl.LOCK_SH if launch and not exclusive else fcntl.LOCK_EX
    with contextlib.ExitStack() as locks:
        installation = lock_directory(locks, root, mode)
        # Only the first backup can create this directory. A configured
        # location that disappeared must never be recreated implicitly.
        if create:
            check_location()
        missing = False
        if (launch or create) and back == root/'backups':
            try:
                os.stat(back.name, dir_fd=installation, follow_symlinks=False)
            except FileNotFoundError:
                if create:
                    os.mkdir(back.name, mode=0o700, dir_fd=installation)
                else:
                    missing = True
        fd = None if missing else lock_directory(locks, back, mode)
        check_pending_restore(fd)
        if not os.path.samestat(os.fstat(installation), root.lstat()):
            raise RuntimeError(tr('La ubicación ha cambiado. Reinicia el gestor.'))
        yield installation if missing else fd


def require_independent(img, path):
    info = json.loads(run(img, 'info', '--output=json', path))
    if (info.get('format') != 'qcow2' or 'backing-filename' in info
            or 'full-backing-filename' in info or info.get('data-file')
            or info.get('format-specific', {}).get('data', {}).get('data-file')):
        raise RuntimeError(tr('Imagen dependiente o formato inesperado'))


def independent_live_disks():
    img = compact_image_tool()
    for name in files[:2]:
        require_independent(img, vm/name)


def remove_backup_entries(fd, entries):
    # Only remove inventoried names, even if a late writer adds a file.
    children = {}
    for relative, *identity in entries:
        path = P(relative)
        children.setdefault(path.parent, {})[path.name] = tuple(identity)

    def remove(parent, relative):
        approved = children.get(relative, {})
        if set(os.listdir(parent)) != approved.keys():
            raise RuntimeError(tr('No se puede garantizar un borrado seguro.'))
        for name, expected in approved.items():
            st = os.stat(name, dir_fd=parent, follow_symlinks=False)
            unchanged(file_identity(st), expected)
            if stat.S_ISDIR(st.st_mode):
                with directory_fd(name, dir_fd=parent) as child:
                    unchanged(file_identity(os.fstat(child)), expected)
                    remove(child, relative/name)
                # Removing the children changes the directory's timestamps.
                unchanged(file_identity(os.stat(name, dir_fd=parent, follow_symlinks=False))[:2], expected[:2])
                os.rmdir(name, dir_fd=parent)
            else:
                os.unlink(name, dir_fd=parent)
    remove(fd, P())


def delete_backup(folder, expected, inventory=None):
    """Delete one explicitly selected backup only after verifying another."""
    folder = P(folder)
    offline()
    if back.is_symlink():
        raise ValueError(tr('Enlaces no admitidos'))
    if equipo.device(back) != perfil['uuid']:
        raise ValueError(tr('El volumen de copias no coincide con el volumen WSM registrado.'))
    if not dated_backup(folder):
        raise ValueError(tr('La copia debe ser una carpeta directa de backups con un nombre válido.'))
    with backup_lock() as fd:
        original = check_selection(folder, inventory)
        if original[0] != expected:
            raise RuntimeError(tr('La copia seleccionada ha cambiado. Actualiza la lista.'))
        independent_live_disks()
        remaining = None
        # Try the other backups until one can be independently verified.
        for candidate in sorted(back.iterdir(), reverse=True):
            if candidate == folder or not dated_backup(candidate):
                continue
            try:
                before = backup_inventory(candidate)
                if before[0][:2] == original[0][:2]:
                    continue
                verify(candidate)
                if backup_inventory(candidate) != before:
                    continue
            except (OSError, ValueError, RuntimeError, sp.SubprocessError):
                continue
            remaining = candidate, before
            break
        if remaining is None:
            raise RuntimeError(tr('No hay otra copia verificada. Se conserva la copia seleccionada.'))
        offline()
        if (equipo.device(back) != perfil['uuid']
                or (os.fstat(fd).st_dev, os.fstat(fd).st_ino) !=
                   (back.stat().st_dev, back.stat().st_ino)
                or backup_inventory(folder) != original
                or backup_inventory(remaining[0]) != remaining[1]):
            raise RuntimeError(tr('Las copias han cambiado durante la verificación. No se ha eliminado nada.'))
        if back.is_symlink():
            raise ValueError(tr('Enlaces no admitidos'))
        # Isolate the exact directory atomically before removing it. A failure
        # leaves an explicit hidden recovery directory, never another backup.
        staging = back/('.eliminando-' + secrets.token_hex(12))
        os.mkdir(staging.name, mode=0o700, dir_fd=fd)
        isolated = staging/folder.name
        try:
            with directory_fd(staging.name, dir_fd=fd) as temp:
                area = os.fstat(temp)
                backup_mounts(staging)
                unchanged(os.listdir(temp), [])
                rename_directory(fd, folder.name, temp, folder.name, 1)  # RENAME_NOREPLACE
                with directory_fd(folder.name, dir_fd=temp) as selected:
                    backup_mounts(staging)
                    unchanged(backup_inventory(remaining[0]), remaining[1])
                    unchanged(backup_identity(isolated)[:2], original[0][:2])
                    unchanged(file_identity(os.fstat(selected))[:2], original[0][:2])
                    unchanged(backup_entries(isolated, original[0][0]), original[1])
                    unchanged(os.listdir(temp), [folder.name])
                    remove_backup_entries(selected, original[1])
                unchanged(backup_identity(isolated)[:2], original[0][:2])
                os.rmdir(folder.name, dir_fd=temp)
                if not os.path.samestat(area, staging.lstat()):
                    raise RuntimeError(tr('Ha cambiado la carpeta temporal.'))
                os.rmdir(staging.name, dir_fd=fd)
        except Exception as exc:
            raise RuntimeError(tr('No se pudo completar el borrado. Revisa la carpeta: ') +
                               str(staging) + '\n' + str(exc)) from exc
    return tr('Copia eliminada: ') + folder.name + '\n' + tr('Copia verificada conservada: ') + remaining[0].name


def copy(src, dst, progress=no_progress):
    if shutil.disk_usage(dst.parent).free < sum((src/name).lstat().st_size for name in files) + 5 * 2 ** 30:
        raise RuntimeError(tr('Espacio insuficiente para la copia y el margen de 5 GiB.'))
    # Sparse copies do not expose reliable percentages through GNU cp.
    # Report the allocation actually observed in the destination QCOW2, without
    # inferring a percentage or treating metadata/holes as transferred bytes.
    last = -1
    def observe():
        nonlocal last
        try:
            st = (dst/'disk.qcow2').lstat()
            if not stat.S_ISREG(st.st_mode):
                return
            allocated = st.st_blocks*512
        except OSError:
            return
        if allocated != last:
            progress(tr('Copiando QCOW2 · Espacio asignado en destino: ') +
                     f'{allocated/2**30:.2f} GiB')
            last = allocated
    # Pin all inputs and outputs before the first progress callback. GNU cp
    # reopens these exact inodes, never a later occupant of a staging path.
    with contextlib.ExitStack() as stack:
        pairs = []
        for name in files:
            inp = stack.enter_context(open(src/name, 'rb', opener=no_follow))
            out = stack.enter_context(open(dst/name, 'r+b', opener=no_follow))
            for stream in (inp, out):
                st = os.fstat(stream.fileno())
                if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid != os.getuid():
                    raise ValueError(tr('Tipo de archivo no admitido en la copia: ') + name)
            destination = os.fstat(out.fileno())
            if destination.st_size or destination.st_mode & 0o077:
                raise RuntimeError(tr('Ha cambiado la carpeta temporal.'))
            pairs.append((inp.fileno(), out.fileno()))
        deadline = time.monotonic() + 7200
        for index, pair in enumerate(pairs):
            run('cp', '--sparse=always', '--reflink=never', '--',
                *(f'/proc/self/fd/{fd}' for fd in pair), pass_fds=pair,
                timeout=max(0, deadline-time.monotonic()), observe=observe if index == 0 else None)


def check_unused(paths):
    fuser = shutil.which('fuser')
    if not fuser:
        raise RuntimeError(tr('Instala psmisc para comprobar si el disco está en uso.'))
    message = tr('Hay archivos en uso o no se pudo comprobar. Cierra WSM y las aplicaciones que los utilizan.')
    try:
        result = sp.run([fuser, *map(str, paths)], capture_output=True, timeout=10)
    except (OSError, sp.SubprocessError) as exc:
        raise RuntimeError(message) from exc
    if result.returncode != 1 or result.stdout.strip() or result.stderr.strip():
        raise RuntimeError(message)


@contextlib.contextmanager
def idle_files(*folders):
    """Probe visible users first, then hold advisory locks through copy/exchange."""
    paths = [folder/name for folder in folders for name in files]
    check_unused(paths)
    with contextlib.ExitStack() as stack:
        for path in paths:
            stream = stack.enter_context(open(path, 'rb', opener=no_follow))
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise RuntimeError(tr('No se pudo bloquear el archivo: ') + path.name) from exc
        yield


def storage_guard(fd):
    offline()
    check_location()
    if (back.resolve(strict=True) != back.absolute() or not os.path.samestat(os.fstat(fd), back.lstat())
            or equipo.device(back) != perfil['uuid'] or back.stat().st_dev != vm.stat().st_dev):
        raise RuntimeError(tr('La máquina o el volumen de copias han cambiado. Comprueba el montaje.'))
    mounts = equipo.mounts()
    if back in mounts or any(equipo.is_under(p, vm) for p in mounts):
        raise ValueError(tr('No se admiten montajes dentro de la máquina ni en la carpeta de copias.'))
    # Bind mounts can have matching st_dev and UUID but cannot exchange names.
    def containing_mount(path):
        parents = (p for p in mounts if equipo.is_under(path, p))
        return max(parents, key=lambda p: len(p.parts), default=None)
    mount = containing_mount(vm)
    if mount is None or mount != containing_mount(back) or not equipo.local_mount(vm, mounts):
        raise ValueError(tr('La máquina y las copias deben compartir un único montaje local identificable.'))


def unchanged(actual, expected):
    if actual != expected:
        raise RuntimeError(tr('Los archivos han cambiado durante la operación. Revisa la máquina y la copia.'))


def rename_directory(src_fd, src, dst_fd, dst, flags):
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renameat2(src_fd, os.fsencode(src), dst_fd, os.fsencode(dst), flags):
        raise OSError(ctypes.get_errno(), tr('No se pudo completar el cambio atómico de directorios.'))


@contextlib.contextmanager
def directory_fd(path, *, dir_fd=None):
    fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW, dir_fd=dir_fd)
    try:
        yield fd
    finally:
        os.close(fd)


def sync_machine(folder):
    for name in files:
        compact_fsync(folder/name)
    compact_fsync(folder, True)


class BackupStage:
    """A private skeleton. Only remove the exact entries created here, before exchange."""
    def __init__(self, fd, prefix, target):
        self.fd = fd
        self.path = back/(prefix + secrets.token_hex(12))
        self.machine = self.path/'wsm-default'
        self.target = target
        self.marker = back/('.pendiente-' + target.name)
        self.owned = {}
        self.directories = {}
        self.committing = False

    def prepare(self):
        for path in (self.path, self.machine):
            path.mkdir(mode=0o700)
            self.owned[path] = path.lstat()
        for name in files:
            path = self.machine/name
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                self.owned[path] = os.fstat(fd)
            finally:
                os.close(fd)
        self.directories = {p: backup_identity(p) for p in (self.path, self.machine)}

    def write_sums(self, sums):
        self.check()
        path = self.path/'SHA256SUMS'
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='ascii') as stream:
            self.owned[path] = os.fstat(fd)
            self.directories[self.path] = backup_identity(self.path)
            for name in files:
                stream.write(sums[name] + '  ' + name + '\n')
            stream.flush()
            os.fsync(stream.fileno())

    def check(self):
        if not os.path.samestat(os.fstat(self.fd), back.lstat()):
            raise RuntimeError(tr('La ubicación ha cambiado. Reinicia el gestor.'))
        backup_mounts(self.path)
        for folder, identity in self.directories.items():
            unchanged(backup_identity(folder), identity)
        for path, original in self.owned.items():
            current = path.lstat()
            if (not os.path.samestat(original, current) or current.st_mode & 0o077
                    or (stat.S_ISREG(current.st_mode) and current.st_nlink != 1)):
                raise RuntimeError(tr('Ha cambiado la carpeta temporal.'))
        for folder in (self.path, self.machine):
            if folder in self.owned:
                unchanged(set(folder.iterdir()), {p for p in self.owned if p.parent == folder})

    def cleanup(self):
        self.check()
        # No recursive removal. Resolve names against their checked parent.
        with contextlib.ExitStack() as stack:
            parents = {back: self.fd}
            for path, original in self.owned.items():
                if stat.S_ISDIR(original.st_mode):
                    fd = stack.enter_context(directory_fd(path))
                    if not os.path.samestat(original, os.fstat(fd)):
                        raise RuntimeError(tr('Ha cambiado la carpeta temporal.'))
                    parents[path] = fd
            for path, original in reversed(self.owned.items()):
                parent = parents[path.parent]
                current = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
                if not os.path.samestat(original, current):
                    raise RuntimeError(tr('Ha cambiado la carpeta temporal.'))
                remove = os.rmdir if stat.S_ISDIR(original.st_mode) else os.unlink
                remove(path.name, dir_fd=parent)
        os.fsync(self.fd)

    def publish(self, machine, sums):
        # RENAME_NOREPLACE: never replace an existing backup, even an empty directory.
        self.committing = True
        rename_directory(self.fd, self.path.name, self.fd, self.target.name, 1)
        os.fsync(self.fd)
        storage_guard(self.fd)
        if not os.path.samestat(self.owned[self.path], self.target.lstat()):
            raise RuntimeError(tr('Ha cambiado la carpeta temporal.'))
        backup_inventory(self.target)
        unchanged(machine_inventory(self.target/'wsm-default'), machine)
        unchanged(read_sums(self.target), sums)

    def mark_pending(self):
        # Once the stage becomes Anterior-*, its name alone cannot warn a
        # different process that publication has not yet been confirmed.
        os.mkdir(self.marker.name, mode=0o700, dir_fd=self.fd)
        self.marker_identity = os.stat(self.marker.name, dir_fd=self.fd, follow_symlinks=False)
        os.fsync(self.fd)

    def confirm_restore(self):
        marker = os.stat(self.marker.name, dir_fd=self.fd, follow_symlinks=False)
        if (not os.path.samestat(marker, self.marker_identity)
                or marker.st_ctime_ns != self.marker_identity.st_ctime_ns):
            raise RuntimeError(tr('Ha cambiado la carpeta temporal.'))
        os.rmdir(self.marker.name, dir_fd=self.fd)
        try:
            os.fsync(self.fd)
        except OSError:
            # A failed sync leaves deletion uncertain. Restore the warning
            # exclusively, never replacing an entry created by somebody else.
            self.mark_pending()
            raise


@contextlib.contextmanager
def staging(fd, prefix, target):
    if os.path.lexists(target):
        raise RuntimeError(tr('Ya existe una copia con ese nombre. No se sobrescribirá.'))
    stage = BackupStage(fd, prefix, target)
    try:
        stage.prepare()
        yield stage
    except Exception as exc:
        if not stage.committing:
            try:
                stage.cleanup()
            except Exception as cleanup_error:
                raise RuntimeError(tr('Revisa la carpeta temporal. No borres su contenido: ') +
                                   str(stage.path) + '\n' + str(exc)) from cleanup_error
            raise
        # The exchange/publication may have succeeded even if a subsequent sync failed.
        paths = [vm, stage.path, target]
        if prefix.startswith('.restaurar-'):
            paths.append(stage.marker)
        raise RuntimeError(tr('Operación sin confirmar. No arranques WSM ni borres archivos. Revisa estas rutas: ')
                           + '\n' + '\n'.join(map(str, (*paths, exc)))) from exc


def backup(name='', progress=no_progress):
    name = re.sub(r'[^\w -]', '', name.strip())[:40].strip() or 'Tahoe'
    offline()
    if back.is_symlink():
        raise ValueError(tr('Enlaces no admitidos'))
    with backup_lock(create=True) as fd:
        storage_guard(fd)
        live = machine_inventory(vm)
        compact_fsync(back.parent, True)
        target = back / (name + time.strftime('-%Y%m%d-%H%M%S'))
        with staging(fd, '.parcial-', target) as stage:
            progress(tr('Copiando la máquina activa'))
            storage_guard(fd)
            with idle_files(vm):
                independent_live_disks()
                stage.check()
                unchanged(machine_inventory(vm), live)
                copy(vm, stage.machine, progress)
            sums = dict(hash_files(vm, progress, tr('Calculando SHA-256 del original')))
            stage.write_sums(sums)
            stage.check()
            copied = machine_inventory(stage.machine)
            check_hashes(stage.machine, sums, progress)
            check_images(stage.machine, progress)
            sync_machine(stage.machine)
            compact_fsync(stage.path, True)
            progress(tr('Guardando la copia verificada'))
            storage_guard(fd)
            with idle_files(vm, stage.machine):
                stage.check()
                unchanged(read_sums(stage.path), sums)
                unchanged(machine_inventory(vm), live)
                unchanged(machine_inventory(stage.machine), copied)
                stage.publish(copied, sums)
    return tr('Copia verificada en ') + str(target)


def restore(d, progress=no_progress, expected=None):
    d = P(d)
    offline()
    with backup_lock() as fd:
        storage_guard(fd)
        selected = check_selection(d, expected)
        live = machine_inventory(vm)
        source = d/'wsm-default'
        with idle_files(vm, source):
            independent_live_disks()
        verify(d, progress, selected)
        sums = read_sums(d)
        old = back / time.strftime('Anterior-%Y%m%d-%H%M%S')
        # After EXCHANGE the stage itself is the complete previous backup.
        # Its name records the previous VM directory inode for crash recovery.
        with staging(fd, f'.restaurar-{live[0][1]}-', old) as stage:
            progress(tr('Preparando la máquina restaurada'))
            storage_guard(fd)
            with idle_files(vm, source):
                stage.check()
                check_selection(d, selected)
                unchanged(machine_inventory(vm), live)
                copy(source, stage.machine, progress)
            stage.check()
            prepared = machine_inventory(stage.machine)
            check_hashes(stage.machine, sums, progress)
            check_images(stage.machine, progress)
            prior = dict(hash_files(vm, progress, tr('Calculando SHA-256 de la máquina anterior')))
            stage.write_sums(prior)
            sync_machine(stage.machine)
            sync_machine(vm)
            compact_fsync(stage.path, True)
            os.fsync(fd)
            stage.check()
            with directory_fd(vm.parent) as parent, directory_fd(stage.path) as temp:
                os.fsync(parent)
                # Rehash against the selected manifest, never a mutable staging manifest.
                final_hashes(stage.machine, sums, progress)
                progress(tr('Intercambiando la máquina activa'))
                # From here through exchange, no progress or other UI callbacks.
                storage_guard(fd)
                with idle_files(vm, source, stage.machine):
                    stage.check()
                    check_selection(d, selected)
                    unchanged(read_sums(stage.path), prior)
                    if (not os.path.samestat(os.fstat(parent), vm.parent.lstat())
                            or not os.path.samestat(os.fstat(temp), stage.path.lstat())):
                        raise RuntimeError(tr('La ubicación ha cambiado. Reinicia el gestor.'))
                    unchanged(machine_inventory(vm), live)
                    unchanged(machine_inventory(stage.machine), prepared)
                    stage.committing = True
                    rename_directory(parent, vm.name, temp, 'wsm-default', 2)  # RENAME_EXCHANGE
                    os.fsync(parent)
                    os.fsync(temp)
                    # Directory ctime changes on exchange. File identities must be exact.
                    active_id, active_files = machine_inventory(vm)
                    old_id, old_files = machine_inventory(stage.machine)
                    unchanged((active_id[:2], active_files), (prepared[0][:2], prepared[1]))
                    unchanged((old_id[:2], old_files), (live[0][:2], live[1]))
                    unchanged(read_sums(stage.path), prior)
                    check_selection(d, selected)
                    stage.mark_pending()
                    stage.publish((old_id, old_files), prior)
                    unchanged(machine_inventory(vm), (active_id, active_files))
                    check_selection(d, selected)
                    stage.confirm_restore()
    return tr('VM restaurada. La anterior se conserva en ') + str(old)


# Compact only the primary, independent image, with the VM fully stopped.
COMPACT_MARGIN = 2 * 2**30

def compact_image_tool():
    bundled = root/'runtime/reims-ctl/qemu/current/bin/qemu-img'
    return str(bundled) if bundled.is_file() else shutil.which('qemu-img') or 'qemu-img'

def compact_identity(path):
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1:
        raise ValueError(tr('El disco debe ser un archivo regular propio, sin enlaces.'))
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_blocks)

def compact_guard(stage=None):
    offline()
    if vm.resolve(strict=True) != vm.absolute():
        raise ValueError(tr('La ruta de la máquina no es segura.'))
    mounts = equipo.mounts()
    parents = [p for p in mounts if equipo.is_under(vm, p)]
    # Only known local Linux filesystems; no FAT, NTFS, network or FUSE.
    fs = mounts[max(parents, key=lambda p: len(p.parts))] if parents else None
    if (fs not in {'ext4','xfs','btrfs','f2fs','bcachefs','zfs'} or
            any(equipo.is_under(p, vm) for p in mounts)):
        raise ValueError(tr('La compactación requiere un volumen local sin montajes dentro de la máquina.'))
    if (vm/'qemu.pid').is_symlink():
        raise ValueError(tr('La ruta de la máquina no es segura.'))
    snapshots = vm/'snapshots'
    if snapshots.is_symlink() or (snapshots.exists() and
            (not snapshots.is_dir() or any(snapshots.iterdir()))):
        raise RuntimeError(tr('Hay instantáneas de WSM. No se compactará el disco.'))
    for p in vm.iterdir():
        if p == stage:
            continue
        if p.name.startswith('.compactando-') or (p.suffix == '.qcow2' and p.name not in files[:2]):
            raise RuntimeError(tr('Hay imágenes adicionales o una compactación anterior pendiente. Revisa la carpeta de la máquina.'))
    machine_inventory(vm, compact_stage=stage)
    disk = vm/'disk.qcow2'
    identity = compact_identity(disk)
    if identity[0] != vm.stat().st_dev:
        raise ValueError(tr('La compactación requiere un volumen local sin montajes dentro de la máquina.'))
    # Check same-user open file references as well as the WSM service and PID file.
    # Do not stop or kill any process, and never bypass QEMU's image locks.
    check_unused([vm/name for name in files])
    return identity

def compact_info(img, path):
    info = json.loads(run(img, 'info', '--output=json', path))
    specific = info.get('format-specific', {}).get('data', {})
    if (info.get('format') != 'qcow2' or any(info.get(k) for k in (
            'backing-filename', 'full-backing-filename', 'data-file', 'encrypted', 'snapshots',
            'dirty-flag')) or any(specific.get(k) for k in (
            'data-file', 'encrypt', 'corrupt', 'bitmaps', 'snapshots'))):
        raise RuntimeError(tr('Imagen dependiente, cifrada, con instantáneas o características no admitidas.'))
    size = info.get('virtual-size')
    if type(size) is not int or size <= 0:
        raise ValueError(tr('No se pudo determinar la capacidad del disco.'))
    return size

def compact_analysis():
    identity = compact_guard()
    img = compact_image_tool()
    disk = vm/'disk.qcow2'
    virtual = compact_info(img, disk)
    compact_identity(vm/'opencore.qcow2')
    compact_info(img, vm/'opencore.qcow2')
    measure = json.loads(run(img, 'measure', '--output=json', '-f', 'qcow2',
                             '-O', 'qcow2', disk, timeout=1800))
    required = measure.get('required')
    if type(required) is not int or required <= 0:
        raise ValueError(tr('No se pudo calcular el espacio temporal.'))
    if compact_guard() != identity:
        raise RuntimeError(tr('El disco ha cambiado. Vuelve a analizarlo.'))
    allocated = identity[-1]*512
    return dict(identity=identity, virtual=virtual, allocated=allocated,
                required=max(required, allocated)+COMPACT_MARGIN,
                free=shutil.disk_usage(vm).free)

def compact_fsync(path, directory=False):
    fd = no_follow(path, os.O_RDONLY | (os.O_DIRECTORY if directory else 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def compact_exchange(disk, new):
    # Atomic exchange keeps the original in staging until durability is confirmed.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renameat2(-100, os.fsencode(disk), -100, os.fsencode(new), 2):
        raise OSError(ctypes.get_errno(), tr('No se pudo intercambiar el disco. Se conserva el original.'))

def compact_disk(expected, backup_folder, progress=no_progress, expected_backup=None):
    """No guest commands, no repair, no resize; publish only a verified exact copy."""
    if back.is_symlink() or equipo.device(back) != perfil['uuid']:
        raise ValueError(tr('El volumen de copias no coincide con el volumen WSM registrado.'))
    with backup_lock() as fd:
        analysis = compact_analysis()
        if analysis['identity'] != expected:
            raise RuntimeError(tr('El disco ha cambiado. Vuelve a analizarlo.'))
        if analysis['free'] < analysis['required']:
            raise RuntimeError(tr('Espacio insuficiente para compactar con el margen de 2 GiB.'))
        candidate = P(backup_folder)
        original_backup = check_selection(candidate, expected_backup)
        progress(tr('Verificando la copia de seguridad'))
        verify(candidate, progress)
        if backup_inventory(candidate) != original_backup:
            raise RuntimeError(tr('La copia de seguridad ha cambiado.'))
        if compact_guard() != expected:
            raise RuntimeError(tr('El disco ha cambiado. Vuelve a analizarlo.'))
        img, disk = compact_image_tool(), vm/'disk.qcow2'
        progress(tr('Comprobando el disco original'))
        run(img, 'check', '-f', 'qcow2', disk, timeout=7200)
        if compact_guard() != expected:
            raise RuntimeError(tr('El disco ha cambiado. Vuelve a analizarlo.'))
        if shutil.disk_usage(vm).free < analysis['required']:
            raise RuntimeError(tr('Espacio insuficiente para compactar con el margen de 2 GiB.'))
        stage = P(tempfile.mkdtemp(prefix='.compactando-', dir=vm))
        new = stage/'disk.qcow2'
        retained = stage.with_suffix('.original')
        stage_id = backup_identity(stage)
        created = None
        swapped = False
        # If interrupted by power loss, the hidden staging directory remains for
        # inspection. Never resume or delete such a directory automatically.
        try:
            phase = tr('Compactando el disco QCOW2')
            # Pin a private destination before reporting progress. Never let
            # qemu-img truncate a replacement of the temporary path.
            with os.fdopen(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as stream:
                out = stream.fileno()
                created = os.fstat(out)
                stage_id = backup_identity(stage)
                progress(phase)
                run(img, 'convert', '-p', '-f', 'qcow2', '-O', 'qcow2', '-S', '4096',
                    disk, f'/proc/self/fd/{out}', pass_fds=(out,), timeout=14400,
                    progress=lambda value: progress(phase, value))
                src = disk.lstat()
                if created.st_gid != src.st_gid:
                    os.fchown(out, -1, src.st_gid)
                os.fchmod(out, stat.S_IMODE(src.st_mode))
                os.fsync(out)
            # Freeze the candidate before verification, including compare's
            # last progress report. Never refresh its identity after a callback.
            unchanged(backup_identity(stage), stage_id)
            new_identity = compact_identity(new)
            unchanged(new_identity[:2], (created.st_dev, created.st_ino))
            progress(tr('Verificando la imagen compactada'))
            if compact_info(img, new) != analysis['virtual']:
                raise RuntimeError(tr('La capacidad virtual ha cambiado.'))
            run(img, 'check', '-f', 'qcow2', new, timeout=7200)
            phase = tr('Comparando ambos discos')
            progress(phase)
            run(img, 'compare', '-p', '-f', 'qcow2', '-F', 'qcow2', disk, new, timeout=14400,
                progress=lambda value: progress(phase, value))
            recovered = analysis['allocated'] - new_identity[-1]*512
            if recovered > 0:
                compact_fsync(stage, True)
                compact_fsync(vm, True)
                progress(tr('Sustituyendo el disco comprobado'))
            if (compact_guard(stage) != expected or backup_inventory(candidate) != original_backup
                    or equipo.device(back) != perfil['uuid']
                    or (os.fstat(fd).st_dev, os.fstat(fd).st_ino) !=
                       (back.stat().st_dev, back.stat().st_ino)):
                raise RuntimeError(tr('La máquina o la copia han cambiado. Se conserva el disco original.'))
            check_unused([new])
            unchanged(backup_identity(stage), stage_id)
            unchanged(compact_identity(new), new_identity)
            if recovered <= 0:
                return dict(before=analysis['allocated'], after=analysis['allocated'],
                            virtual=analysis['virtual'], recovered=0, changed=False, candidate_allocated=new_identity[-1]*512)
            compact_exchange(disk, new)
            swapped = True
            compact_fsync(vm, True)
            compact_fsync(stage, True)
            # Exchange updates ctime. Compare inode, length and mtime before
            # retiring the original, even when a sync took a long time.
            # Exchange changes the directory ctime, but not its device/inode.
            # Keep the original if cleanup would encounter unexpected entries.
            active = compact_identity(disk)
            if (backup_identity(stage)[:2] != stage_id[:2] or
                    list(stage.iterdir()) != [new] or
                    active[:4] != new_identity[:4] or
                    compact_identity(new)[:4] != expected[:4]):
                raise RuntimeError(tr('No se pudo confirmar el intercambio del disco.'))
            # A late entry can still make rmdir fail after the listing above.
            # Keep the original under a pending name until rmdir has succeeded.
            with directory_fd(vm) as parent, directory_fd(stage) as temp:
                st = os.fstat(temp)
                unchanged((st.st_dev, st.st_ino), stage_id[:2])
                rename_directory(temp, new.name, parent, retained.name, 1)  # RENAME_NOREPLACE
                previous = compact_identity(retained)
                unchanged(previous[:4], expected[:4])
                os.fsync(parent)
                os.fsync(temp)
                unchanged(backup_identity(stage)[:2], stage_id[:2])
                os.rmdir(stage.name, dir_fd=parent)
                os.fsync(parent)
                # An exchange and the directory syncs can take time. Keep the
                # original if the verified backup is no longer the same.
                check_location()
                if equipo.device(back) != perfil['uuid'] or not os.path.samestat(os.fstat(fd), back.lstat()):
                    raise RuntimeError(tr('La ubicación ha cambiado. Reinicia el gestor.'))
                check_selection(candidate, original_backup)
                machine_inventory(vm, compact_stage=retained)
                unchanged(compact_identity(disk), active)
                unchanged(compact_identity(retained), previous)
                os.unlink(retained.name, dir_fd=parent)
            return dict(before=analysis['allocated'], after=new_identity[-1]*512,
                        virtual=analysis['virtual'], recovered=recovered, changed=True, candidate_allocated=new_identity[-1]*512)
        except Exception as exc:
            if swapped:
                raise RuntimeError(tr('Operación sin confirmar. No arranques WSM ni borres archivos. Revisa estas rutas: ')
                                   + '\n' + '\n'.join(map(str, (disk, stage, retained, candidate, exc)))) from exc
            raise
        finally:
            if not swapped:
                # A path may have changed owners, or an exchange may have
                # completed before an exception. Only discard our own file.
                try:
                    unchanged(backup_identity(stage), stage_id)
                    if created is not None:
                        if not os.path.samestat(new.lstat(), created):
                            raise RuntimeError(tr('Ha cambiado la carpeta temporal.'))
                        new.unlink()
                    stage.rmdir()
                except (OSError, ValueError, RuntimeError) as exc:
                    raise RuntimeError(tr('La sustitución requiere revisión. No borres la carpeta: ') +
                                       str(stage) + '\n' + str(exc)) from exc


def compare_code(path,local,remote):
    if local==remote:return 'same'
    for a,b,state in [(local,remote,'ahead'),(remote,local,'local')]:
        p=sp.run(['git','--no-lazy-fetch','-C',path,'merge-base','--is-ancestor',a,b],capture_output=True,timeout=8)
        if p.returncode==0:return state
        if p.returncode!=1:return 'different'
    return 'different'

def updates():
    result=[]
    for path,branch,repo in [(root,'linux-port','kekurttel/WSM'),(root/'upstream/reims-vgpu','HEAD','steelbrain/reims-vgpu')]:
        item=dict(repo=repo,branch=branch,state='unknown',local='—',remote='—',detail='',link='https://github.com/'+repo)
        result.append(item)
        try:
            if not path.is_dir() or P(run('git','-C',path,'rev-parse','--show-toplevel')).resolve()!=path.resolve():
                raise RuntimeError(tr('No se encontró un repositorio independiente.'))
            local=run('git','-C',path,'rev-parse','--verify','HEAD')
            item['local']=local
            remote=run('git','ls-remote','--exit-code',item['link']+'.git','refs/heads/'+branch if branch!='HEAD' else branch,timeout=18).split()[0]
            if not re.fullmatch('[a-f0-9]{40,64}',remote):raise ValueError(tr('Respuesta de Git no válida.'))
            item['remote']=remote
            item['link']+='/commits/'+remote
            item['state']=compare_code(path,local,remote)
        except Exception as e:item['detail']=str(e)
    return result

def diagnostics(text):
    clean=re.sub(r'\x1b\[[0-9;]*m','',text)
    return re.findall(r'^[ \t]*\[[ \t]*([\w!-]+)[ \t]*\][ \t]*(\S+)[ \t]*([^\n]*)',clean,re.M)

def copy_label(p):
    stamp = time.strftime('%d/%m/%Y · %H:%M', time.localtime(p.stat().st_mtime))
    size = sum((x.stat().st_blocks for x in (p / 'wsm-default').rglob('*') if x.is_file() and (not x.is_symlink()))) / 2 ** 21
    return f'{stamp}   ·   {size:.1f} GiB'

def icon_data(ident):
    from urllib.parse import quote
    url = 'http://127.0.0.1:17421/api/apps/icon?id=' + quote(ident, safe='')
    with local_http().open(url, timeout=2) as reply:
        data = reply.read(2 ** 21)
        if len(data) < 2 ** 21:
            return data
roots = ('/System/Applications', '/Applications', '/Users/wsm/Applications', '/System/Library/CoreServices/Applications')
scan_script = '\nset -e\nfor dir in /System/Applications /Applications "$HOME/Applications" /System/Library/CoreServices/Applications /System/Library/CoreServices/Finder.app; do\n [ -d "$dir" ] || continue\n /usr/bin/find "$dir" -type d -iname \'*.app\' -prune -exec /bin/sh -c \'\n for p do\n  id=$(/usr/bin/plutil -extract CFBundleIdentifier raw -o - "$p/Contents/Info.plist" 2>/dev/null) || id=""\n  printf "%s\\\\000%s\\\\000" "$p" "$id"\n done\' sh {} +\ndone\n'

def parse_scan(raw):
    if not raw.endswith(b'\x00'):
        raise ValueError(tr('El Mac no devolvió un listado completo.'))
    fields = raw[:-1].split(b'\x00')
    if len(fields) % 2:
        raise ValueError(tr('Respuesta incompleta al explorar macOS.'))
    paths = {}
    for raw_path, raw_id in zip(fields[::2], fields[1::2]):
        # A single malformed name must not make all other apps disappear.
        try:
            path = raw_path.decode()
        except UnicodeError:
            continue
        name = path.rpartition('/')[2]
        if ((path != '/System/Library/CoreServices/Finder.app'
                and not any(path.startswith(r + '/') for r in roots))
                or '//' in path or '/./' in path or '/../' in path
                or len(name) <= 4 or name[-4:].lower() != '.app'
                or re.search(r'[\x00-\x1f\x7f]', path)):
            continue
        if re.fullmatch(rb'[a-zA-Z0-9._-]+', raw_id):
            paths[path] = (raw_id.decode('ascii'), name[:-4], path)
        else:
            paths.setdefault(path, ('ruta:' + path, name[:-4], path))
    # The GTK cards, favorites and launchers share the bundle identifier.
    # Prefer an actionable copy over one hidden in the services filter.
    def priority(path):
        return supported(path), not service(path)

    items = {}
    for item in paths.values():
        key = item[0].casefold()
        if key not in items or priority(item[2]) > priority(items[key][2]):
            items[key] = item
    if not items:
        raise ValueError(tr('No se encontraron aplicaciones. Comprueba que Tahoe esté listo.'))
    return sorted(items.values(), key=lambda x: x[1].casefold())

def scan():
    import tomllib
    from archivos import host_file_option, trusted_host_file
    check()
    if running().get('running') is not True:
        raise RuntimeError(tr('Abre macOS, espera a que arranque y vuelve a explorar.'))
    port = tomllib.loads((vm / 'vm.toml').read_text()).get('ssh_port', 2222)
    key = root / 'runtime/config/guest/id_ed25519'
    if type(port) is not int or not 1 <= port <= 65535 or not key.is_file():
        raise RuntimeError(tr('Revisa el puerto y la clave SSH local de WSM.'))
    hosts = P(__file__).resolve().parent / 'known_hosts'
    try:
        hosts.lstat()
    except FileNotFoundError:
        policy = 'accept-new'
    else:
        if not trusted_host_file(hosts):
            raise RuntimeError(tr('La identidad SSH existente no es segura o está vacía. Revisa su propietario y permisos; no la sustituyas sin verificar la huella.'))
        policy = 'yes'
    args = ['ssh', '-F', '/dev/null', '-T', '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes',
            '-o', 'IdentityAgent=none', '-o', 'StrictHostKeyChecking=' + policy, '-o', 'UpdateHostKeys=no',
            '-o', 'GlobalKnownHostsFile=/dev/null', '-o', host_file_option(hosts),
            '-o', 'ConnectTimeout=5', '-p', str(port), '-i', str(key), 'wsm@127.0.0.1', '/bin/sh -s']
    r = sp.run(args, input=scan_script.encode(), capture_output=True, timeout=60)
    if r.returncode:
        raise RuntimeError(tr('No se pudo explorar Tahoe. Comprueba que haya terminado de arrancar.\n').strip())
    return parse_scan(r.stdout)

def supported(path):
    return (path.startswith(('/Applications/', '/System/Applications/')) or path == '/System/Library/CoreServices/Finder.app') and path.endswith('.app') and (not re.search('[\\x00-\\x1f\\x7f]', path)) and all((x not in ('', '.', '..') for x in path.split('/')[1:]))
cache_file = P(__file__).resolve().parent / 'catalogo.bin'
CATALOG_LIMIT = 16 * 2**20

def cached_apps():
    try:
        return parse_scan(local_data(cache_file, CATALOG_LIMIT))
    except (OSError, ValueError):
        return []

def scan_cached():
    items = scan()
    raw = b''.join(((p + '\x00' + i + '\x00').encode() for i, n, p in items))
    if len(raw) > CATALOG_LIMIT:
        return items  # Keep the last readable cache for the next offline start.
    created = None
    try:
        with tempfile.NamedTemporaryFile(dir=cache_file.parent, delete=False) as f:
            temp = P(f.name)
            created = os.fstat(f.fileno())
            f.write(raw)
        os.replace(temp, cache_file)
    except OSError:
        if created is not None:
            with contextlib.suppress(OSError):
                if os.path.samestat(created, temp.lstat()):
                    temp.unlink()
    return items

def service(path):
    return path.startswith('/System/Library/CoreServices/Applications/')

def section(path):
    if not path:
        return ''
    if service(path):
        return tr('Servicios del sistema')
    if any((part in ('Utilities', 'Utilidades') for part in P(path).parts[:-1])):
        return tr('Utilidades')
    return tr('Aplicaciones')
folderkey = 'org.gnome.desktop.app-folders.folder:/org/gnome/desktop/app-folders/folders/wsm-macos-apps/'

def members():
    import ast
    raw = run('gsettings', 'get', folderkey, 'apps').removeprefix('@as ')
    items = ast.literal_eval(raw)
    if not isinstance(items, list) or not all((isinstance(x, str) for x in items)):
        raise ValueError(tr('Revisa la carpeta macOS Apps.'))
    return items

def write_members(items):
    run('gsettings', 'set', folderkey, 'apps', repr(items))

def desktop_folder():
    path = P(run('xdg-user-dir', 'DESKTOP'))
    if path.is_absolute() and path.is_dir() and (path.resolve() != P.home().resolve()):
        return path

def command(p):
    if p.is_symlink() or not p.is_file() or p.stat().st_uid != os.getuid():
        return ''
    try:
        main = False
        for line in p.read_text().splitlines():
            if line.startswith('['):
                main = line.strip() == '[Desktop Entry]'
            if main and line.startswith('Exec='):
                return line[5:].strip()
    except (OSError, UnicodeError):
        pass
    return ''

def move_set(pairs, old, new):
    # A launcher can be recreated or edited while GNOME updates the folder.
    # A single no-replace rename avoids unlinking a different file after link().
    def move(a, b, expected):
        with directory_fd(a.parent) as source, directory_fd(b.parent) as target:
            if file_identity(os.stat(a.name, dir_fd=source, follow_symlinks=False)) != expected:
                raise RuntimeError(tr('El lanzador se ha modificado. No se sobrescribe.'))
            rename_directory(source, a.name, target, b.name, 1)
            moved = file_identity(os.stat(b.name, dir_fd=target, follow_symlinks=False))
            # rename changes ctime. Keep the new ctime for rollback.
            if moved[:4] != expected[:4]:
                raise RuntimeError(tr('El lanzador se ha modificado. No se sobrescribe.') + ' ' + str(b))
            return moved

    planned = []
    for a, b in pairs:
        st = a.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or os.path.lexists(b):
            raise ValueError(tr('No se puede mover el acceso sin riesgo de sobrescribir un archivo. Revisa ') + str(b))
        planned.append((a, b, file_identity(st)))
    done = []
    try:
        for a, b, expected in planned:
            done.append((a, b, move(a, b, expected)))
        if old != new:
            if members() != old:
                raise RuntimeError(tr('La carpeta ha cambiado. Vuelve a intentarlo.'))
            write_members(new)
    except Exception as original:
        conflicts = []
        for a, b, identity in reversed(done):
            try:
                move(b, a, identity)
            except (OSError, RuntimeError):
                conflicts.extend((str(a), str(b)))
        if conflicts:
            raise RuntimeError(tr('No se pudieron revertir todos los accesos. Revisa estas rutas.') +
                               '\n' + '\n'.join(conflicts)) from original
        raise

def shortcut(data, filename, restore=False, legacy=False):
    if P(filename).name != filename or not filename.startswith('WSM.App.') or (not filename.endswith('.desktop')) or (not filename[8:-8]):
        raise ValueError(tr('Acceso no válido.'))
    local = P(data) / 'applications' / filename
    saved = P(data) / 'wsm-accesos-retirados'
    saved.mkdir(mode=448, exist_ok=True)
    if saved.is_symlink() or saved.stat().st_uid != os.getuid():
        raise ValueError(tr('Revisa la carpeta de accesos retirados.'))
    other = saved / filename
    extras = saved / (filename + '.datos')
    if extras.is_symlink():
        raise ValueError(tr('Directorio de respaldo no válido.'))
    desktop = desktop_folder()
    old = members()
    new = old.copy()
    marker = extras / 'carpeta'
    files = extras / 'escritorio'
    if files.is_symlink() or marker.is_symlink():
        raise ValueError(tr('Respaldo no válido.'))
    if restore:
        pairs = [(other, local)]
        for p in files.glob('*.desktop'):
            if not desktop:
                raise ValueError(tr('El escritorio no está disponible.'))
            pairs.append((p, desktop / p.name))
        if marker.exists() and filename not in new:
            new.insert(int(marker.read_text()), filename)
        move_set(pairs, old, new)
        marker.unlink(missing_ok=True)
        return
    if legacy and (local.exists() or local.is_symlink()):
        return
    cmd = command(other if legacy else local)
    if not cmd:
        raise ValueError(tr('No se pudo identificar el lanzador.'))
    pairs = [] if legacy else [(local, other)]
    files.mkdir(mode=448, parents=True, exist_ok=True)
    if desktop:
        for p in desktop.glob('*.desktop'):
            if command(p) == cmd:
                pairs.append((p, files / p.name))
    if filename in old:
        if not marker.exists():
            marker.write_text(str(old.index(filename)))
        new = [x for x in old if x != filename]
    move_set(pairs, old, new)

def reconcile(data):
    for p in (P(data) / 'wsm-accesos-retirados').glob('WSM.App.*.desktop'):
        shortcut(data, p.name, legacy=True)


def share_status():
    check()
    data = api('share')
    if not valid_reply(data) or type(data.get('enabled')) is not bool or data.get('mac_path') != '~/Linux':
        raise RuntimeError(tr('Respuesta de WSM incompatible.'))
    return data['enabled']


def set_share(enabled):
    if type(enabled) is not bool:
        raise ValueError('enabled')
    check()
    result = api('share', 'on' if enabled else 'off')
    if not isinstance(result, dict) or result.get('ok') is not True or share_status() is not enabled:
        raise RuntimeError(tr('No se pudo confirmar el estado. Pulsa Actualizar.'))
    if (root / 'runtime/config/share-off').exists() == enabled:
        raise RuntimeError(tr('El cambio está activo, pero puede perderse al reiniciar WSM.'))
    return tr('Archivos compartidos con macOS.') if enabled else tr('Acceso desde macOS desactivado.')


def open_finder():
    if not share_status():
        raise RuntimeError(tr('Activa primero el acceso desde macOS.'))
    with backup_lock(launch=True):
        check_launch()
        try:
            response = api('fs/open', '')
        except OSError as exc:
            raise RuntimeError(tr('Solicitud sin confirmar. Comprueba Finder y Resumen antes de volver a intentarlo.')) from exc
        if not isinstance(response, dict) or response.get('ok') is not True:
            raise RuntimeError(tr('WSM no pudo abrir Finder.'))
    return tr('Solicitud enviada a Finder.')


try:
    back = stored_location() or back
except (OSError, RuntimeError, ValueError, TypeError, KeyError):
    # Keep the rest of the application usable. Fail closed on backup operations.
    back = root/'.unavailable-backup-location'

import idioma
from idioma import tr
import os, re, json, shutil, subprocess as sp, hashlib, time, urllib.request as web, urllib.error, tempfile, stat, fcntl, contextlib, secrets
from pathlib import Path as P
import equipo
perfil=equipo.profile()
root=P(perfil['root'])
vm = root / 'runtime/reims-ctl/vms/wsm-default'
back = root / 'backups'
base=vm
binario=equipo.binary(root)
files = ['disk.qcow2', 'opencore.qcow2', 'vm.toml', 'OVMF_CODE.fd', 'OVMF_VARS.fd']
os.umask(63)
os.environ['WSM_ROOT'] = str(root)

def run(*args, timeout=60, ok=(0,)):
    p = sp.run(args, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=timeout)
    if p.returncode not in ok:
        raise RuntimeError(p.stdout[-900:] or f"{tr('Error en ')}{args[0]}")
    return p.stdout.strip()

def check():
    if not binario or not binario.is_file() or not (vm/'vm.toml').is_file():
        raise RuntimeError(tr('Comprueba la instalación de WSM en ')+str(root))
    if equipo.device(root)!=perfil['uuid'] or equipo.device(vm)!=perfil['vm_uuid']:
        raise RuntimeError(tr('El volumen de WSM ha cambiado. Revisa el montaje.'))

def api(key, body=None):
    req = web.Request('http://127.0.0.1:17421/api/' + key, data=None if body is None else body.encode())
    try:
        with web.build_opener(web.ProxyHandler({})).open(req, timeout=125 if body else 2) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read(500).decode(errors='replace')) from e

def running():
    try:
        return api('settings/resources')
    except OSError:
        return {}

def resource_settings():
    # The daemon can read and write settings even when the VM is stopped.
    check()
    resources = api('settings/resources')
    display = api('settings/display')
    if (not isinstance(resources, dict) or type(resources.get('running')) is not bool
            or not isinstance(display, dict) or not isinstance(display.get('resolution'), str)
            or any(type(resources.get(k)) is not int or resources[k] <= 0
                   for k in ('cpus','memory_mib','max_cpus','max_mib'))):
        raise RuntimeError(tr('Respuesta de WSM incompatible.'))
    return resources, display['resolution']

def configure(cpu, ram, display):
    old, old_display = resource_settings()
    if (type(cpu) is not int or type(ram) is not int or not isinstance(display,str)
            or not 2 <= cpu <= old['max_cpus'] or not 4096 <= ram <= old['max_mib']
            or ram % 256):
        raise ValueError(tr('Supera el límite de este equipo.'))
    def post(path, value):
        response = api(path,value)
        if not isinstance(response,dict) or response.get('ok') is not True:
            raise RuntimeError(tr('WSM no confirmó el cambio.'))
    changed_resources = (cpu,ram) != (old['cpus'],old['memory_mib'])
    changed_display = display != old_display
    if changed_resources:
        post('settings/resources',f'{cpu} {ram}')
    try:
        if changed_display:
            post('settings/display',display)
    except Exception as original:
        # Keep the existing rollback behavior, but report an unconfirmed rollback.
        if changed_resources:
            try:
                post('settings/resources',f"{old['cpus']} {old['memory_mib']}")
            except Exception:
                raise RuntimeError(tr('No se pudo confirmar la reversión de los recursos. Lee los ajustes guardados.')) from original
        raise
    saved, saved_display = resource_settings()
    if (saved['cpus'],saved['memory_mib'],saved_display) != (cpu,ram,display):
        raise RuntimeError(tr('No se pudo confirmar la configuración guardada. Lee los ajustes de nuevo.'))
    if saved['running']:
        return tr('Ajustes guardados. Apaga y vuelve a arrancar macOS para aplicar los recursos.')
    return tr('Ajustes guardados. Se aplicarán al próximo arranque de macOS.')

def restart_vm(mode, disconnect):
    """Use WSM's normal guest shutdown, retaining the daemon for the selected boot."""
    if mode not in ('window', 'start', 'apps'):
        raise ValueError(tr('Modo de arranque desconocido.'))
    check()
    pidfile = vm/'qemu.pid'
    status = api('vm/status')
    pid = status.get('pid') if isinstance(status, dict) else None
    if type(pid) is not int or pid <= 0:
        raise RuntimeError(tr('macOS no está en marcha. Utiliza el botón de arranque.'))
    # Reject an endpoint referring to a different installation.
    try:
        local_pid = int(pidfile.read_text())
    except (OSError, ValueError):
        local_pid = None
    if pid != local_pid:
        raise RuntimeError(tr('No se pudo confirmar la identidad de la máquina en marcha.'))
    disconnect()
    check()
    current = api('vm/status')
    if not isinstance(current,dict) or current.get('pid') != pid:
        raise RuntimeError(tr('El estado de macOS ha cambiado. Vuelve a intentarlo.'))
    run(binario, 'stop', timeout=650)
    # The CLI can exit without a running service. Require positive evidence that
    # the original guest has stopped; an unavailable API is not proof.
    deadline = time.monotonic() + 30
    while True:
        check()
        stopped = api('vm/status')
        if not isinstance(stopped,dict) or type(stopped.get('pid')) is not int:
            raise RuntimeError(tr('No se pudo confirmar el apagado. No se iniciará otra máquina.'))
        if stopped['pid'] == 0 and not pidfile.exists():
            break
        if stopped['pid'] not in (0,pid) or time.monotonic() >= deadline:
            raise RuntimeError(tr('No se pudo confirmar el apagado. No se iniciará otra máquina.'))
        time.sleep(0.5)
    check()
    run(root/'scripts/mac.sh', mode, timeout=600)
    final = api('vm/status')
    if not isinstance(final,dict) or type(final.get('pid')) is not int or final['pid'] <= 0 or final['pid'] == pid:
        raise RuntimeError(tr('No se pudo confirmar el nuevo arranque. Comprueba el estado de macOS.'))
    try:
        local_pid = int(pidfile.read_text())
    except (OSError, ValueError):
        local_pid = None
    if final['pid'] != local_pid:
        raise RuntimeError(tr('No se pudo confirmar la identidad de la máquina en marcha.'))
    display = api('settings/desktop-mode')
    if (not isinstance(display,dict) or display.get('gpu_desktop') is not (mode != 'apps')
            or (mode != 'apps' and (root/'runtime/config/gpu-desktop-window').exists() != (mode == 'window'))):
        raise RuntimeError(tr('macOS ha arrancado, pero no se pudo confirmar el modo solicitado.'))
    return tr('Nuevo arranque confirmado. macOS puede tardar unos segundos en estar listo.')

def catalog():
    src = (root / 'src/wsm-manager/app.js').read_text().split('const SYSTEM_APPS = [', 1)[1].split('];', 1)[0]
    return re.findall('id: "([^"]+)", name: "([^"]+)", path: "([^"]+)"', src)

def add(path, found=()):
    check()
    if not running().get('running'):
        raise RuntimeError(tr('Arranca macOS y espera a que esté listo.'))
    if not supported(path): raise ValueError(tr("Ruta desconocida"))
    if path not in [x[2] for x in found] and path not in [x[2] for x in catalog()]:
        raise ValueError(tr('Ruta desconocida'))
    api('apps/add-builtin', path)
    return tr('Solicitud aceptada. Actualiza la lista cuando WSM termine de añadir la aplicación.')

def offline():
    check()
    if running() or (vm / 'qemu.pid').exists() or run('pgrep', '-u', str(os.getuid()), '-x', 'wsmd', ok=(0, 1)):
        raise RuntimeError(tr('Cierra WSM y apaga macOS antes de continuar.'))

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def verify(folder):
    if back.is_symlink(): raise ValueError(tr("Enlaces no admitidos"))
    check()
    folder = P(folder)
    if folder.resolve().parent != back.resolve() or folder.is_symlink():
        raise ValueError(tr('Ubicación incorrecta'))
    v = folder / 'wsm-default'
    if v.is_symlink() or any((p.is_symlink() for p in v.rglob('*'))):
        raise ValueError(tr('Enlaces no admitidos'))
    if any(not (v/n).is_file() for n in files) or (folder/"SHA256SUMS").is_symlink(): raise ValueError(tr("Ubicación incorrecta"))
    sums = {line[66:]: line[:64] for line in (folder / 'SHA256SUMS').read_text().splitlines()}
    for n in files:
        if sha(v / n) != sums.get(n):
            raise ValueError(tr('Firma SHA-256 incorrecta en ') + n)
    img = root / 'runtime/reims-ctl/qemu/current/bin/qemu-img'
    if not img.exists():
        img = 'qemu-img'
    for n in files[:2]:
        info = json.loads(run(img, 'info', '--output=json', v / n))
        if (info.get('format') != 'qcow2' or 'backing-filename' in info
                or 'full-backing-filename' in info or info.get('data-file')
                or info.get('format-specific', {}).get('data', {}).get('data-file')):
            raise ValueError(tr('Imagen dependiente o formato inesperado'))
        run(img, 'check', '-f', 'qcow2', v / n, timeout=1800)
    return tr('Verificados cinco SHA-256 y ambos discos QCOW2.')

def backup_identity(folder):
    st = P(folder).lstat()
    if not stat.S_ISDIR(st.st_mode):
        raise ValueError(tr('La copia no es una carpeta real.'))
    return (st.st_dev, st.st_ino, st.st_ctime_ns)

def backup_mounts(folder):
    if any(equipo.is_under(p, folder) for p in equipo.mounts()):
        raise ValueError(tr('La copia contiene un punto de montaje. No se puede eliminar.'))

def backup_inventory(folder):
    # Direct, visible, complete backups only; never follow links or mounts.
    folder = P(folder)
    if back.is_symlink():
        raise ValueError(tr('Enlaces no admitidos'))
    if (folder.parent != back or folder.name.startswith('.')
            or not re.fullmatch(r'[\w .-]+-\d{8}-\d{6}', folder.name)):
        raise ValueError(tr('La copia debe ser una carpeta directa de backups con un nombre válido.'))
    identity = backup_identity(folder)
    if (folder.resolve(strict=True) != folder.absolute()
            or folder.resolve() == vm.resolve()
            or equipo.is_under(vm.resolve(), folder.resolve())):
        raise ValueError(tr('La ruta de la copia no es segura o coincide con la máquina activa.'))
    backup_mounts(folder)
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
    v = folder/'wsm-default'
    for name in files:
        try:
            st = (v/name).lstat()
        except FileNotFoundError:
            raise ValueError(tr('Falta un archivo de la máquina: ') + name) from None
        if not stat.S_ISREG(st.st_mode):
            raise ValueError(tr('Tipo de archivo no admitido en la copia: ') + name)
    # Reject unexpected objects, links and filesystem boundaries in the tree.
    def walk_error(exc):
        raise exc
    entries = []
    for current, dirs, names in os.walk(folder, followlinks=False, onerror=walk_error):
        for name in sorted(dirs+names):
            p = P(current)/name
            st = p.lstat()
            if (st.st_dev != identity[0] or not
                    (stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode))):
                raise ValueError(tr('Enlaces no admitidos'))
            entries.append((str(p.relative_to(folder)), st.st_dev, st.st_ino,
                            st.st_size, st.st_mtime_ns, st.st_ctime_ns))
    return identity, tuple(sorted(entries))

@contextlib.contextmanager
def backup_lock():
    # The lock lives on the backups directory itself, without creating a file.
    fd = os.open(back, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError(tr('Hay otra operación de copias en curso.')) from None
        yield fd
    finally:
        os.close(fd)

def independent_live_disks():
    img = root/'runtime/reims-ctl/qemu/current/bin/qemu-img'
    if not img.exists():
        img = 'qemu-img'
    for name in files[:2]:
        info = json.loads(run(img, 'info', '--output=json', vm/name))
        if (info.get('format') != 'qcow2' or 'backing-filename' in info
                or 'full-backing-filename' in info or info.get('data-file')
                or info.get('format-specific', {}).get('data', {}).get('data-file')):
            raise RuntimeError(tr('La máquina activa tiene discos dependientes. No se eliminarán copias.'))

def delete_backup(folder, expected):
    """Delete one explicitly selected backup only after verifying another."""
    folder = P(folder)
    offline()
    if back.is_symlink():
        raise ValueError(tr('Enlaces no admitidos'))
    if equipo.device(back) != perfil['uuid']:
        raise ValueError(tr('El volumen de copias no coincide con el volumen WSM registrado.'))
    if not shutil.rmtree.avoids_symlink_attacks:
        raise RuntimeError(tr('No se puede garantizar un borrado seguro.'))
    with backup_lock() as fd:
        original = backup_inventory(folder)
        if original[0] != expected:
            raise RuntimeError(tr('La copia seleccionada ha cambiado. Actualiza la lista.'))
        independent_live_disks()
        remaining = None
        # Try the other backups until one can be independently verified.
        for candidate in sorted(back.iterdir(), reverse=True):
            if candidate == folder:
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
        isolated = staging.name + '/' + folder.name
        try:
            os.rename(folder.name, isolated, src_dir_fd=fd, dst_dir_fd=fd)
        except Exception:
            os.rmdir(staging.name, dir_fd=fd)
            raise
        try:
            st = os.stat(isolated, dir_fd=fd, follow_symlinks=False)
            if (not stat.S_ISDIR(st.st_mode)
                    or (st.st_dev, st.st_ino) != original[0][:2]
                    or backup_inventory(remaining[0]) != remaining[1]):
                raise RuntimeError(tr('Las copias han cambiado durante la verificación. No se ha eliminado nada.'))
            backup_mounts(staging)
            shutil.rmtree(staging.name, dir_fd=fd)
        except Exception as exc:
            raise RuntimeError(tr('No se pudo completar el borrado. Revisa la carpeta: ') +
                               str(staging) + '\n' + str(exc)) from exc
    return tr('Copia eliminada: ') + folder.name + '\n' + tr('Copia verificada conservada: ') + remaining[0].name


def copy(src, dst):
    if shutil.disk_usage(dst.parent).free < sum((p.stat().st_size for p in src.rglob('*') if p.is_file())) + 5 * 2 ** 30:
        raise RuntimeError(tr('Espacio insuficiente para la copia y el margen de 5 GiB.'))
    run('cp', '-a', '--sparse=always', '--reflink=never', src, dst, timeout=7200)

def backup(name=''):
    name = re.sub('[^\\w -]', '', name.strip())[:40].strip() or 'Tahoe'
    offline()
    if back.is_symlink(): raise ValueError(tr("Enlaces no admitidos"))
    back.mkdir(exist_ok=True)
    with backup_lock():
        return _backup_locked(name)

def _backup_locked(name):
    d = P(tempfile.mkdtemp(prefix='.parcial-', dir=back))
    copy(vm, d / 'wsm-default')
    (d / 'SHA256SUMS').write_text(''.join((sha(vm / n) + '  ' + n + '\n' for n in files)))
    offline()
    verify(d)
    offline()
    target = back / (name + time.strftime('-%Y%m%d-%H%M%S'))
    d.rename(target)
    return tr('Copia verificada en ') + str(target)

def restore(d):
    offline()
    with backup_lock():
        return _restore_locked(d)

def _restore_locked(d):
    verify(d)
    stage = P(tempfile.mkdtemp(prefix='.restaurar-', dir=back))
    copy(P(d) / 'wsm-default', stage / 'wsm-default')
    shutil.copyfile(P(d) / 'SHA256SUMS', stage / 'SHA256SUMS')
    verify(stage)
    old = back / time.strftime('Anterior-%Y%m%d-%H%M%S')
    old.mkdir()
    (old / 'SHA256SUMS').write_text(''.join((sha(vm / n) + '  ' + n + '\n' for n in files)))
    offline()
    if vm.stat().st_dev != old.stat().st_dev:
        raise RuntimeError(tr('Se requiere el mismo volumen'))
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    other = stage / 'wsm-default'
    if libc.renameat2(-100, os.fsencode(vm), -100, os.fsencode(other), 2):
        raise OSError(ctypes.get_errno(), tr('No se pudo intercambiar la VM. Se conserva la original.'))
    try:
        other.rename(old / 'wsm-default')
    except Exception:
        raise RuntimeError(tr('VM restaurada. La anterior está en ') + str(other))
    return tr('VM restaurada. La anterior se conserva en ') + str(old)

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
    return re.findall(r'^\s*\[\s*([\w!-]+)\s*\]\s*(\S+)\s*([^\n]*)',clean,re.M)

def copy_label(p):
    stamp = time.strftime('%d/%m/%Y · %H:%M', time.localtime(p.stat().st_mtime))
    size = sum((x.stat().st_blocks for x in (p / 'wsm-default').rglob('*') if x.is_file() and (not x.is_symlink()))) / 2 ** 21
    return f'{stamp}   ·   {size:.1f} GiB'

def icon_data(ident):
    from urllib.parse import quote
    url = 'http://127.0.0.1:17421/api/apps/icon?id=' + quote(ident, safe='')
    with web.build_opener(web.ProxyHandler({})).open(url, timeout=2) as reply:
        data = reply.read(2 ** 21)
        if len(data) < 2 ** 21:
            return data
roots = ('/System/Applications', '/Applications', '/Users/wsm/Applications', '/System/Library/CoreServices/Applications')
scan_script = '\nset -e\nfor dir in /System/Applications /Applications "$HOME/Applications" /System/Library/CoreServices/Applications /System/Library/CoreServices/Finder.app; do\n [ -d "$dir" ] || continue\n /usr/bin/find "$dir" -type d -iname \'*.app\' -prune -exec /bin/sh -c \'\n for p do\n  id=$(/usr/bin/plutil -extract CFBundleIdentifier raw -o - "$p/Contents/Info.plist" 2>/dev/null) || id=""\n  printf "%s\\\\000%s\\\\000" "$p" "$id"\n done\' sh {} +\ndone\n'

def parse_scan(raw):
    items = {}
    if not raw.endswith(b'\x00'):
        raise ValueError(tr('El Mac no devolvió un listado completo.'))
    fields = raw[:-1].decode().split('\x00')
    if len(fields) % 2:
        raise ValueError(tr('Respuesta incompleta al explorar macOS.'))
    for path, ident in zip(fields[::2], fields[1::2]):
        p = P(path)
        if path != '/System/Library/CoreServices/Finder.app' and (not any((path.startswith(r + '/') for r in roots))) or '..' in p.parts or p.suffix.lower() != '.app' or any((ord(c) < 32 for c in path)):
            continue
        if not re.fullmatch('[a-zA-Z0-9._-]+', ident):
            ident = 'ruta:' + path
        items.setdefault(ident.casefold(), (ident, p.stem, path))
    if not items:
        raise ValueError(tr('No se encontraron aplicaciones. Comprueba que Tahoe esté listo.'))
    return sorted(items.values(), key=lambda x: x[1].casefold())

def scan():
    import tomllib
    check()
    if not running().get('running'):
        raise RuntimeError(tr('Abre macOS, espera a que arranque y vuelve a explorar.'))
    port = int(tomllib.loads((vm / 'vm.toml').read_text()).get('ssh_port', 2222))
    key = root / 'runtime/config/guest/id_ed25519'
    if not key.is_file() or not 1 <= port <= 65535:
        raise RuntimeError(tr('Revisa el puerto y la clave SSH local de WSM.'))
    hosts = P(__file__).resolve().parent / 'known_hosts'
    args = ['ssh', '-F', '/dev/null', '-T', '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes', '-o', 'IdentityAgent=none', '-o', 'StrictHostKeyChecking=accept-new', '-o', 'UserKnownHostsFile=' + str(hosts), '-o', 'ConnectTimeout=5', '-p', str(port), '-i', str(key), 'wsm@127.0.0.1', '/bin/sh -s']
    r = sp.run(args, input=scan_script.encode(), capture_output=True, timeout=60)
    if r.returncode:
        raise RuntimeError(tr('No se pudo explorar Tahoe. Comprueba que haya terminado de arrancar.\n') + r.stderr.decode(errors='replace')[-700:])
    return parse_scan(r.stdout)

def supported(path):
    return (path.startswith(('/Applications/', '/System/Applications/')) or path == '/System/Library/CoreServices/Finder.app') and path.endswith('.app') and (not re.search('[\\x00-\\x1f\\x7f]', path)) and all((x not in ('', '.', '..') for x in path.split('/')[1:]))
cache_file = P(__file__).resolve().parent / 'catalogo.bin'

def cached_apps():
    try:
        return parse_scan(cache_file.read_bytes())
    except (OSError, ValueError):
        return []

def scan_cached():
    items = scan()
    raw = b''.join(((p + '\x00' + i + '\x00').encode() for i, n, p in items))
    try:
        with tempfile.NamedTemporaryFile(dir=cache_file.parent, delete=False) as f:
            f.write(raw)
        os.replace(f.name, cache_file)
    except OSError:
        pass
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
    for a, b in pairs:
        if a.is_symlink() or not a.is_file() or a.stat().st_uid != os.getuid() or b.is_symlink() or b.exists():
            raise ValueError(tr('No se puede mover el acceso sin riesgo de sobrescribir un archivo. Revisa ') + str(b))
    done = []
    try:
        for a, b in pairs:
            os.link(a, b, follow_symlinks=False)
            try:
                a.unlink()
            except Exception:
                b.unlink()
                raise
            done.append((a, b))
        if old != new:
            if members() != old:
                raise RuntimeError(tr('La carpeta ha cambiado. Vuelve a intentarlo.'))
            write_members(new)
    except Exception:
        for a, b in reversed(done):
            os.link(b, a, follow_symlinks=False)
            b.unlink()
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
    if not isinstance(data, dict) or type(data.get('enabled')) is not bool or data.get('mac_path') != '~/Linux':
        raise RuntimeError(tr('Respuesta de WSM incompatible.'))
    return data['enabled']


def set_share(enabled):
    if type(enabled) is not bool:
        raise ValueError('enabled')
    check()
    result = api('share', 'on' if enabled else 'off')
    if result.get('ok') is not True or share_status() is not enabled:
        raise RuntimeError(tr('No se pudo confirmar el estado. Pulsa Actualizar.'))
    if (root / 'runtime/config/share-off').exists() == enabled:
        raise RuntimeError(tr('El cambio está activo, pero puede perderse al reiniciar WSM.'))
    return tr('Archivos compartidos con macOS.') if enabled else tr('Acceso desde macOS desactivado.')


def open_finder():
    if not share_status():
        raise RuntimeError(tr('Activa primero el acceso desde macOS.'))
    if api('fs/open', '').get('ok') is not True:
        raise RuntimeError(tr('WSM no pudo abrir Finder.'))
    return tr('Solicitud enviada a Finder.')

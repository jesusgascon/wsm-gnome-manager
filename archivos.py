"""Authenticated macOS-to-Linux FUSE sharing, independent of the WSM scripts."""
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import subprocess as sp
import tempfile
import time
import tomllib

from idioma import tr

FOLDERS = ('Desktop', 'Documents', 'Downloads', 'Movies', 'Music', 'Pictures')
TOKEN = re.compile(r'wsm-gnome-[0-9a-f]{24}\Z')
KEY_TYPES = {'ssh-ed25519', 'ssh-rsa', 'ecdsa-sha2-nistp256',
             'ecdsa-sha2-nistp384', 'ecdsa-sha2-nistp521'}


def unescape(value):
    return re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), value)


def mounts_at(text, path):
    """Read kernel metadata without opening a potentially stale FUSE directory."""
    result = []
    for line in text.splitlines():
        left, sep, right = line.partition(' - ')
        if not sep:
            continue
        a, b = left.split(), right.split()
        if len(a) < 6 or len(b) < 3 or unescape(a[4]) != str(path):
            continue
        result.append(dict(id=a[0], fs=b[0], source=unescape(b[1]),
                           readonly='ro' in a[5].split(',')))
    return result


def keys_from_guest(text, port):
    result = []
    for line in text.splitlines():
        fields = line.split()
        if (len(fields) >= 2 and fields[0] in KEY_TYPES and
                re.fullmatch(r'[A-Za-z0-9+/]+={0,2}', fields[1])):
            host = '127.0.0.1' if port == 22 else f'[127.0.0.1]:{port}'
            result.append(f'{host} {fields[0]} {fields[1]}')
    if not result:
        raise RuntimeError(tr('No se obtuvieron las claves públicas de macOS.'))
    return '\n'.join(sorted(set(result))) + '\n'


def config_for(data, identity):
    # Invalid or foreign settings reset to read-only defaults; never auto-enable.
    if not isinstance(data, dict) or data.get('identity') != identity:
        return dict(auto=False, folders=list(FOLDERS))
    fs = data.get('folders')
    if not isinstance(fs, list) or not fs or any(x not in FOLDERS for x in fs):
        return dict(auto=False, folders=list(FOLDERS))
    return dict(auto=data.get('auto') is True, folders=[x for x in FOLDERS if x in fs])


def selected_folders(folders):
    # Keep the validated set for the marker and every --include. Consuming an
    # iterator twice would give rclone an unfiltered view of the guest home.
    selected = tuple(folders or ())
    if not selected or any(x not in FOLDERS for x in selected):
        raise ValueError(tr('Selecciona al menos una carpeta.'))
    return selected


def helper_environment(cmd):
    # --config /dev/null does not disable rclone's environment options.
    env = os.environ.copy()
    if cmd[0] == 'rclone':
        env = {k:v for k,v in env.items() if not k.startswith('RCLONE_')}
    env['LC_ALL'] = 'C'
    return env


def host_file_option(path):
    """Pass one literal path through OpenSSH's option and token expansion."""
    value = str(path)
    if '${' in value or any(c in value for c in ('\0','\r','\n')):
        raise ValueError(tr('La ruta del archivo known_hosts no es compatible con SSH.'))
    value = value.replace('\\','\\\\').replace('"','\\"').replace('%','%%')
    return f'UserKnownHostsFile="{value}"'


def _trusted_host_stat(st):
    return (stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and st.st_nlink == 1
            and 0 < st.st_size <= 65536 and not (st.st_mode & 0o022))


def trusted_host_file(path):
    """Shared checks for existing catalog and reverse-sharing host pins."""
    try:
        return _trusted_host_stat(Path(path).lstat())
    except OSError:
        return False


def migrate_trust(old, new, *, require_safe=False):
    """Copy public host pins only between installations of the same volume/root."""
    old, new = Path(old), Path(new)
    try:
        a = json.loads((old/'equipo.json').read_text())
        b = json.loads((new/'equipo.json').read_text())
        src = old/'known_hosts'
        dest = new/'known_hosts'
        if (not isinstance(a, dict) or not isinstance(b, dict)
                or not all(a.get(k) and a.get(k) == b.get(k) for k in ('root','uuid','vm_uuid'))):
            return False
    except (OSError, ValueError, TypeError):
        return False
    # A matched identity must transfer completely or stop the version change.
    # Publishing by hard link never replaces a pin added during the copy.
    try:
        try:
            existing = dest.lstat()
        except FileNotFoundError:
            pass
        else:
            if require_safe and not _trusted_host_stat(existing):
                raise OSError('unsafe destination')
            return False
        try:
            st = src.lstat()
        except FileNotFoundError:
            return False
        if not _trusted_host_stat(st):
            if require_safe:
                raise OSError('unsafe source')
            return False
        data = src.read_bytes()
        current = src.lstat()
        if (len(data) != st.st_size or not os.path.samestat(st, current)
                or current.st_ctime_ns != st.st_ctime_ns):
            raise OSError('changed')
        with tempfile.NamedTemporaryFile(dir=new, delete=False) as f:
            temp = Path(f.name)
            try:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
                os.link(temp, dest)
            finally:
                temp.unlink(missing_ok=True)
        return True
    except OSError as exc:
        raise RuntimeError(tr('No se pudo conservar la identidad SSH. Revisa los archivos known_hosts de ambas versiones.')) from exc


class MountBusy(RuntimeError):
    """The same owned mount remains busy after normal unmount attempts."""
    def __init__(self, mount, processes=(), diagnostic=''):
        self.mount = [dict(entry) for entry in mount]
        self.processes = tuple(processes)
        self.diagnostic = diagnostic
        super().__init__(tr('El volumen Mac está en uso. Cierra los archivos abiertos y vuelve a intentarlo.'))


class MacFiles:
    def __init__(self, root, profile, check, running, home=None, state=None, trust=None):
        self.root = Path(root)
        self.identity = {k: profile.get(k) for k in ('root','uuid','vm_uuid')}
        self.check, self.running = check, running
        self.home = Path(home) if home is not None else Path.home()
        self.target = self.home/'Mac'
        base = Path(os.environ.get('XDG_STATE_HOME') or self.home/'.local/state')
        self.state = Path(state) if state is not None else base/'wsm-mantenimiento'/'mac-files'
        self.trust = Path(trust) if trust is not None else Path(__file__).with_name('known_hosts')

    def read(self, name):
        try:
            path = self.state/name
            st = path.lstat()
            if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_size > 65536:
                return None
            return json.loads(path.read_text())
        except (OSError, ValueError):
            return None

    def write(self, name, data):
        self.state.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', dir=self.state, delete=False) as f:
            temp = Path(f.name)
            try:
                json.dump(data, f)
                f.flush()
                os.fsync(f.fileno())
                os.replace(temp, self.state/name)
            finally:
                temp.unlink(missing_ok=True)

    @contextlib.contextmanager
    def lock(self):
        self.state.mkdir(mode=0o700, parents=True, exist_ok=True)
        st = self.state.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
            raise RuntimeError(tr('Revisa los permisos de la carpeta de estado de archivos.'))
        fd = os.open(self.state/'lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError(tr('Hay otra operación de archivos en curso.')) from None
            yield
        finally:
            os.close(fd)

    def preferences(self):
        return config_for(self.read('preferences.json'), self.identity)

    def save_preferences(self, auto, folders):
        folders = selected_folders(folders)
        if type(auto) is not bool:
            raise ValueError(tr('Selecciona al menos una carpeta.'))
        with self.lock():
            self.write('preferences.json', dict(identity=self.identity, auto=auto,
                        folders=[x for x in FOLDERS if x in folders]))

    def mount_entries(self):
        return mounts_at(Path('/proc/self/mountinfo').read_text(), self.target)

    def trusted(self):
        return trusted_host_file(self.trust)

    def status(self):
        info = self.mount_entries()
        marker = self.read('mount.json')
        owned = (len(info) == 1 and isinstance(marker, dict) and
                 marker.get('identity') == self.identity and
                 isinstance(marker.get('token'), str) and TOKEN.fullmatch(marker['token']) and
                 isinstance(marker.get('folders'), list) and bool(marker['folders']) and
                 all(f in FOLDERS for f in marker['folders']) and
                 info[0]['fs'] == 'fuse.rclone' and info[0]['source'] == marker['token'])
        return dict(kind='owned' if owned else 'foreign' if info else 'off',
                    readonly=info[0]['readonly'] if owned else None,
                    # Keep ownership for safe disconnection, even on mode drift.
                    mode_mismatch=bool(owned and marker.get('readonly',True) is not info[0]['readonly']),
                    folders=marker.get('folders', list(FOLDERS)) if owned else [],
                    available=all(shutil.which(x) for x in ('rclone','fusermount3','ssh','ss')),
                    trusted=self.trusted(), trust_present=self.trust.exists() or self.trust.is_symlink())

    def call(self, cmd, timeout=20, ok=True, quiet=False):
        try:
            p = sp.run(cmd, stdin=sp.DEVNULL, stdout=sp.DEVNULL if quiet else sp.PIPE,
                       stderr=sp.PIPE, text=True, errors='replace', timeout=timeout,
                       env=helper_environment(cmd))
        except sp.TimeoutExpired:
            raise RuntimeError(tr('Tiempo de espera agotado. Comprueba macOS.')) from None
        if ok and p.returncode:
            # Helper output may contain private filenames or local host details.
            message = (tr('No se verificó la conexión SSH. Revisa WSM, el puerto local y la identidad.')
                       if cmd[0] == 'ssh' else tr('No se pudo completar la conexión de archivos.'))
            raise RuntimeError(f'{message} ({p.returncode})')
        return p

    def launch_mount(self, args):
        """Wait for the daemon launcher, not for pipes kept open by descendants."""
        # The long-lived daemon writes its own private mount.log.
        try:
            result = sp.run(args, stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL,
                            timeout=35, env=helper_environment(args))
        except sp.TimeoutExpired:
            raise RuntimeError(tr('El lanzador de rclone agotó el tiempo de espera.')) from None
        if result.returncode:
            raise RuntimeError(tr('rclone no pudo completar el montaje.') + f' ({result.returncode})')

    def confirm_mount(self, token, readonly, failure=None, grace=3):
        """Reconcile the launcher result with the exact mount observed by Linux."""
        deadline = time.monotonic() + grace
        while True:
            entries = self.mount_entries()
            if entries:
                verified = (len(entries) == 1 and entries[0]['fs'] == 'fuse.rclone' and
                            entries[0]['source'] == token and entries[0]['readonly'] is readonly)
                if not verified:
                    raise RuntimeError(tr('No se pudo confirmar el montaje y sus permisos.'))
                # When the launcher reported an error, ensure the mount is still present
                # after a short settling interval (the daemon can be shutting down).
                if failure is not None:
                    time.sleep(0.35)
                    if self.mount_entries() != entries:
                        raise RuntimeError(tr('El montaje cambió después de iniciar rclone.'))
                return
            if time.monotonic() >= deadline:
                if failure is not None:
                    raise RuntimeError(str(failure)+'\n'+tr('No se detectó el montaje en ~/Mac. Revisa el archivo mount.log antes de reintentar.'))
                raise RuntimeError(tr('No se pudo confirmar el montaje y sus permisos.'))
            time.sleep(0.1)

    def endpoint(self):
        self.check()
        status = self.running()
        if not isinstance(status, dict) or status.get('running') is not True:
            raise RuntimeError(tr('Arranca macOS y espera a que esté listo.'))
        port = tomllib.loads((self.root/'runtime/reims-ctl/vms/wsm-default/vm.toml').read_text()).get('ssh_port', 2222)
        key = self.root/'runtime/config/guest/id_ed25519'
        if type(port) is not int or not 1 <= port <= 65535 or not key.is_file():
            raise RuntimeError(tr('Revisa el puerto y la clave SSH local de WSM.'))
        # Refuse a host endpoint exposed beyond loopback. Do not change firewall settings.
        listeners = self.call(['ss','-H','-ltn','sport', '=', ':'+str(port)], 5).stdout
        hosts = [line.split()[3].rsplit(':',1)[0].strip('[]')
                 for line in listeners.splitlines() if len(line.split()) >= 5]
        if '127.0.0.1' not in hosts or any(h not in ('127.0.0.1','::1') for h in hosts):
            raise RuntimeError(tr('El puerto SSH de WSM no está limitado a la conexión local.'))
        if not self.trusted():
            if self.trust.exists() or self.trust.is_symlink():
                raise RuntimeError(tr('La identidad SSH existente no es segura o está vacía. Revisa su propietario y permisos; no la sustituyas sin verificar la huella.'))
            raise RuntimeError(tr('Actualiza primero el catálogo de aplicaciones para registrar la identidad SSH.'))
        return port, key

    def pins(self, port, key):
        # Obtain other public host keys over the already authenticated SSH session.
        # Never accept a new identity silently. -n also prevents consuming script input.
        args = ['ssh','-n','-F','/dev/null','-T','-o','BatchMode=yes',
                '-o','ConnectTimeout=5','-o','IdentitiesOnly=yes','-o','IdentityAgent=none',
                '-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no',
                '-o','GlobalKnownHostsFile=/dev/null','-o',host_file_option(self.trust),
                '-i',str(key),'-p',str(port),'wsm@127.0.0.1',
                'for f in /etc/ssh/ssh_host_*_key.pub; do if test -r "$f"; then cat "$f"; fi; done']
        return keys_from_guest(self.call(args, 15).stdout, port)

    def rclone_args(self, operation, remote, port, key, pin):
        return ['rclone', operation, ':sftp:/Users/wsm'+remote,
                '--config','/dev/null','--sftp-host','127.0.0.1',
                '--sftp-port',str(port),'--sftp-user','wsm','--sftp-key-file',str(key),
                '--sftp-known-hosts-file',str(pin),'--sftp-shell-type','unix']

    def connect(self, readonly=True, folders=FOLDERS):
        folders = selected_folders(folders)
        if type(readonly) is not bool:
            raise ValueError(tr('Selecciona al menos una carpeta.'))
        with self.lock():
            info = self.status()
            if info['kind'] != 'off':
                raise RuntimeError(tr('Ya existe un montaje en ~/Mac. No se modificará.'))
            if not info['available']:
                raise RuntimeError(tr('Instala rclone y fuse3 para acceder a los archivos de macOS.'))
            if self.target.is_symlink() or (self.target.exists() and not self.target.is_dir()):
                raise RuntimeError(tr('La ruta ~/Mac no es una carpeta segura.'))
            self.target.mkdir(mode=0o700, exist_ok=True)
            target = self.target.lstat()
            if not stat.S_ISDIR(target.st_mode):
                raise RuntimeError(tr('La ruta ~/Mac no es una carpeta segura.'))
            if any(self.target.iterdir()):
                raise RuntimeError(tr('La carpeta ~/Mac no está vacía. No se montará sobre tus archivos.'))
            port, key = self.endpoint()
            public = self.pins(port, key)
            token = 'wsm-gnome-'+secrets.token_hex(12)
            pin = self.state/(token+'.hosts')
            stream = pin.open('x')
            try:
                with stream:
                    stream.write(public)
                pin.chmod(0o600)
                # Validate SFTP without collecting private file names.
                self.call(self.rclone_args('lsf','',port,key,pin) +
                          ['--max-depth','1','--retries','1','--low-level-retries','1','--contimeout','5s'],
                          25, quiet=True)
                if (self.mount_entries() or not os.path.samestat(target, self.target.lstat())
                        or any(self.target.iterdir())):
                    raise RuntimeError(tr('La carpeta ~/Mac ha cambiado. Revisa antes de continuar.'))
                self.write('mount.json', dict(identity=self.identity, token=token,
                                              folders=list(folders), readonly=readonly))
            except Exception:
                pin.unlink(missing_ok=True)
                raise
            args = self.rclone_args('mount','',port,key,pin)+[
                str(self.target),'--daemon','--daemon-wait','20s','--devname',token,
                '--vfs-cache-mode','off','--log-file',str(self.state/'mount.log')]
            if readonly:
                args.append('--read-only')
            # Includes restrict the mount to selected top-level directories;
            # never expose ~/Linux, credentials or other top-level folders.
            for folder in folders:
                args += ['--include','/'+folder+'/**']
            failure = None
            try:
                self.launch_mount(args)
            except RuntimeError as exc:
                failure = exc
            # The daemon may have succeeded despite the launcher's timeout or error.
            # Only the exact token and requested mount mode count as success;
            # keep the marker/pin on ambiguous failures for later safe recovery.
            self.confirm_mount(token, readonly, failure)
            return tr('Archivos de macOS conectados en ~/Mac.')

    def busy_processes(self, expected):
        """Best-effort local PID/name lookup. No sudo, paths, command lines or signals."""
        if not shutil.which('fuser') or self.mount_entries() != expected:
            return ()
        try:
            result = self.call(['fuser','-m','-M','--',str(self.target)], 5, ok=False)
        except (RuntimeError, OSError):
            return ()
        if self.mount_entries() != expected:
            return ()
        # fuser writes PIDs to stdout, access flags and other details to stderr.
        pids = sorted({int(p) for p in (result.stdout or '').split()
                       if re.fullmatch(r'[1-9][0-9]{0,9}', p)})[:24]
        processes = []
        for pid in pids:
            try:
                raw = (Path('/proc')/str(pid)/'comm').read_text(errors='replace')[:128]
            except OSError:
                continue  # process exited or is not visible to this user
            name = ''.join(c for c in raw.strip() if c.isprintable())
            processes.append((pid, name or tr('Proceso')))
        return tuple(processes)

    @staticmethod
    def _state_revision(path):
        try:
            st = path.lstat()
        except FileNotFoundError:
            return None
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():
            return None  # Never clean up foreign entries or links.
        return st.st_dev, st.st_ino, st.st_ctime_ns, st.st_size

    def disconnect(self, foreign_error=True, expected=None):
        with self.lock():
            path = self.state/'mount.json'
            marker_id = self._state_revision(path)
            info = self.status()
            if info['kind'] == 'off':
                return tr('Archivos de macOS desconectados.')
            if info['kind'] != 'owned':
                if foreign_error or expected is not None:
                    raise RuntimeError(tr('~/Mac tiene un montaje ajeno. Desconéctalo manualmente antes de continuar.'))
                return None
            marker = self.read('mount.json')
            if marker_id is None or self._state_revision(path) != marker_id or not isinstance(marker, dict):
                raise RuntimeError(tr('Han cambiado los archivos de estado del montaje. Revisa la conexión antes de continuar.'))
            pin = self.state/(marker['token']+'.hosts')
            pin_id = self._state_revision(pin)
            # Never force, lazy-unmount, kill rclone, or remove the mount directory.
            before = self.mount_entries()
            if (len(before) != 1 or before[0]['source'] != marker['token'] or
                    before[0]['fs'] != 'fuse.rclone' or
                    (expected is not None and before != expected)):
                raise RuntimeError(tr('El montaje ha cambiado. No se desconectará.'))

            def check_remaining():
                remaining = self.mount_entries()
                if self._state_revision(path) != marker_id or self._state_revision(pin) != pin_id:
                    raise RuntimeError(tr('Han cambiado los archivos de estado del montaje. Revisa la conexión antes de continuar.'))
                if remaining and remaining != before:
                    raise RuntimeError(tr('El montaje ha cambiado. No se desconectará.'))
                return remaining

            # Three ordinary attempts, with brief delays only for EBUSY.
            # The legacy helper is only used for the known missing-mtab error.
            helper = 'fusermount3'
            for attempt, delay in enumerate((0, 0.6, 1.2)):
                if delay:
                    time.sleep(delay)
                if not check_remaining():
                    break
                result = self.call([helper,'-u',str(self.target)], 20, ok=False)
                remaining = check_remaining()
                if not remaining:
                    break
                error = result.stderr or result.stdout or str(result.returncode)
                if (result.returncode and helper == 'fusermount3' and
                        'not found in /etc/mtab' in error and shutil.which('fusermount')):
                    helper = 'fusermount'
                    if not check_remaining():
                        break
                    result = self.call([helper,'-u',str(self.target)], 20, ok=False)
                    remaining = check_remaining()
                    if not remaining:
                        break
                    error = result.stderr or result.stdout or str(result.returncode)
                if result.returncode and 'device or resource busy' in error.lower():
                    if attempt < 2:
                        continue
                    processes = self.busy_processes(before)
                    if not check_remaining():
                        break
                    raise MountBusy(before, processes, f'{helper} ({result.returncode})')
                if result.returncode:
                    raise RuntimeError(tr('No se pudo desmontar ~/Mac. Cierra los archivos abiertos y verifica el montaje con findmnt. No se forzará la desconexión.') + f'\n{helper} ({result.returncode})')
                raise RuntimeError(tr('El montaje sigue activo. Cierra los archivos abiertos y vuelve a intentarlo.'))
            if check_remaining():
                raise RuntimeError(tr('El montaje sigue activo. Cierra los archivos abiertos y vuelve a intentarlo.'))
            if pin_id is not None:
                pin.unlink()
            if self._state_revision(path) != marker_id:
                raise RuntimeError(tr('Han cambiado los archivos de estado del montaje. Revisa la conexión antes de continuar.'))
            path.unlink()
            return tr('Archivos de macOS desconectados.')

    def diagnose(self):
        with self.lock():
            info = self.status()
            if info['kind'] != 'owned':
                raise RuntimeError(tr('Conecta primero los archivos de macOS desde este gestor.'))
            port, key = self.endpoint()
            marker = self.read('mount.json')
            pin = self.state/(marker['token']+'.hosts')
            results = {}
            for folder in FOLDERS:
                if folder not in info['folders']:
                    results[folder] = 'excluded'
                    continue
                try:
                    p = self.call(self.rclone_args('lsf','/'+folder,port,key,pin)+[
                        '--max-depth','1','--retries','1','--low-level-retries','1',
                        '--contimeout','5s','--timeout','8s'], 15, ok=False, quiet=True)
                    detail = (p.stderr or '').lower()
                    denied = ('operation not permitted' in detail or 'permission denied' in detail
                              or re.search(r'\bos error (?:1|13)\b', detail))
                    results[folder] = 'ok' if not p.returncode else 'protected' if denied else 'error'
                except RuntimeError:
                    results[folder] = 'error'
            return results

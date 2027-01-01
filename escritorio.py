"""Desktop preferences, resource recommendations and non-destructive file checks."""
import contextlib
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile

from idioma import tr

PROFILES = ('eco', 'balanced', 'maximum')
MAX_FAVORITES = 128
MAX_FAVORITE_LENGTH = 512
# UTF-8 can use four bytes per character. Leave room for JSON and preferences.
MAX_PREFERENCES_BYTES = MAX_FAVORITES * MAX_FAVORITE_LENGTH * 4 + 2048
UPDATE_INTERVALS = (0, 30, 60, 360, 1440)
DEFAULT_UPDATE_INTERVAL = 60

# WSM accepts raw WIDTHxHEIGHT strings. Names are for the dropdown only.
RESOLUTION_NAMES = {
    '1280x720': 'HD', '1280x800': 'WXGA', '1440x900': 'WXGA+',
    '1600x900': 'HD+', '1680x1050': 'WSXGA+', '1920x1080': 'Full HD',
    '1920x1200': 'WUXGA', '2560x1440': 'QHD', '2560x1600': 'WQXGA',
    '2880x1800': '2.8K', '3200x1800': 'QHD+', '3840x2160': '4K UHD',
}

def valid_resolution(value):
    return isinstance(value, str) and bool(re.fullmatch(r'[1-9][0-9]{2,4}x[1-9][0-9]{2,4}', value))

def resolution_choices(current=None, confirmed=None):
    sizes = set(RESOLUTION_NAMES)
    sizes.update(size for size in (current, confirmed) if valid_resolution(size))
    return sorted(sizes, key=lambda size: tuple(map(int, size.split('x'))))

def resolution_label(size):
    dimensions = size.replace('x', ' × ')
    name = RESOLUTION_NAMES.get(size)
    return f'{dimensions} · {name}' if name else dimensions

def favorite_key(value):
    if (not isinstance(value, str) or not 1 <= len(value) <= MAX_FAVORITE_LENGTH
            or len(key := value.lower()) > MAX_FAVORITE_LENGTH
            or any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in value)):
        raise ValueError(tr('Identificador de aplicación no válido.'))
    return key

def normalize(data):
    if not isinstance(data, dict):
        data = {}
    favorites = []
    values = data.get('favorites', [])
    if isinstance(values, list):
        for value in values[:MAX_FAVORITES]:
            try:
                key = favorite_key(value)
            except ValueError:
                continue
            if key not in favorites:
                favorites.append(key)
    interval = data.get('update_interval', DEFAULT_UPDATE_INTERVAL)
    if type(interval) is not int or interval not in UPDATE_INTERVALS:
        interval = DEFAULT_UPDATE_INTERVAL
    selected = data.get('performance_profile')
    if selected not in ('custom', *PROFILES):
        selected = None
    resolution = data.get('working_resolution')
    if not valid_resolution(resolution):
        resolution = None
    # None means disabled. An empty selection keeps the opt-in, but cannot start a service.
    selection = data.get('lab06_selection')
    if not isinstance(selection, str) or not re.fullmatch(r'[01]{4}', selection):
        selection = None
    return dict(working_resolution=resolution, favorites=favorites, notifications=data.get('notifications', True) is True,
                update_interval=interval, performance_profile=selected, lab06_selection=selection)

class DesktopPreferences:
    """Profile-specific, version-independent preferences; no executable commands."""
    def __init__(self, profile, directory=None):
        identity = {k: profile.get(k) for k in ('root','uuid','vm_uuid')}
        digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:24]
        base = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')
        self.directory = Path(directory) if directory is not None else base/'wsm-mantenimiento'
        self.path = self.directory/('escritorio-'+digest+'.json')

    def check_file(self):
        st = self.path.lstat()
        if (not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid()
                or st.st_mode & 0o022 or st.st_size > MAX_PREFERENCES_BYTES):
            raise RuntimeError(tr('Las preferencias de escritorio no son seguras.'))
        return st.st_dev, st.st_ino, st.st_ctime_ns, st.st_size

    def revision(self):
        try:
            return self.check_file()
        except FileNotFoundError:
            return None

    def load(self):
        try:
            self.check_file()
            return normalize(json.loads(self.path.read_text()))
        except (OSError, ValueError, RuntimeError):
            return normalize(None)

    @contextlib.contextmanager
    def _edit(self):
        # Lock the stable parent, as each save replaces the JSON inode.
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError(tr('Las preferencias de escritorio han cambiado o están en uso. Vuelve a intentarlo.')) from None
            revision = self.revision()
            try:
                current = json.loads(self.path.read_text()) if revision else {}
            except ValueError:
                current = {}
            yield normalize(current), revision
        finally:
            os.close(fd)

    def save(self, data, *, expected=None):
        # Only the fields edited by this window may replace saved values.
        with self._edit() as (current, revision):
            if not isinstance(data, dict):
                data = normalize(data)
            if expected is not None and any(current.get(k) not in (expected.get(k), v) for k, v in data.items()):
                raise RuntimeError(tr('Las preferencias de escritorio han cambiado o están en uso. Vuelve a intentarlo.'))
            current.update(data)
            return self.write_json(normalize(current), revision=revision)

    def write_json(self, data, *, revision=...):
        self.directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        st = self.directory.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o022:
            raise RuntimeError(tr('Las preferencias de escritorio no son seguras.'))
        if self.path.exists() or self.path.is_symlink():
            self.check_file()
        with tempfile.NamedTemporaryFile(mode='w', dir=self.directory, delete=False) as f:
            temp = Path(f.name)
            try:
                json.dump(data, f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
                if (not os.path.samestat(temp.lstat(), os.fstat(f.fileno()))
                        or (revision is not ... and self.revision() != revision)):
                    raise RuntimeError(tr('Las preferencias de escritorio han cambiado o están en uso. Vuelve a intentarlo.'))
                os.replace(temp, self.path)
            finally:
                with contextlib.suppress(FileNotFoundError):
                    if os.path.samestat(temp.lstat(), os.fstat(f.fileno())):
                        temp.unlink()
        return data

    def toggle(self, ident):
        key = favorite_key(ident)
        with self._edit() as (data, revision):
            if key in data['favorites']:
                data['favorites'].remove(key)
            elif len(data['favorites']) >= MAX_FAVORITES:
                raise ValueError(tr('Se alcanzó el límite de aplicaciones favoritas.'))
            else:
                data['favorites'].append(key)
            return self.write_json(data, revision=revision)

def resource_profiles(max_cpus, max_mib, host_cpus, host_mib):
    """Conservative suggestions in whole GiB, always bounded by WSM and host."""
    if any(type(x) is not int or x <= 0 for x in (max_cpus,max_mib,host_cpus,host_mib)):
        raise ValueError(tr('No se pudieron obtener los límites de recursos.'))
    total = host_mib // 1024
    cpu_cap = min(max_cpus, host_cpus - (2 if host_cpus >= 4 else 0))
    reserve = max(4, (total + 3)//4)
    ram_cap = min(max_mib//1024, total-reserve)
    if cpu_cap < 2 or ram_cap < 4:
        return {}
    def limits(c, r):
        return min(cpu_cap,max(2,c)), min(ram_cap,max(4,r))
    return {'eco':limits(min(4,host_cpus//4), total//4),
            'balanced':limits(min(8,host_cpus//2), total*2//5),
            'maximum':limits(cpu_cap, total*7//10)}

def saved_resource_profile(options, cpu, memory_mib, preference=None):
    """Match actual saved settings, preserving an explicit choice on ties."""
    matching = [name for name in PROFILES if name in options and
                (options[name][0], options[name][1]*1024) == (cpu, memory_mib)]
    if preference == 'custom':
        return 'custom'
    if preference in matching:
        return preference
    # Older installs have no recorded choice: infer only an unambiguous match.
    if preference is None and len(matching) == 1:
        return matching[0]
    return 'custom'

def host_capacity():
    try:
        cpus = len(os.sched_getaffinity(0))
    except (OSError, AttributeError):
        cpus = os.cpu_count() or 1
    total = next(int(s.split()[1])//1024 for s in Path('/proc/meminfo').read_text().splitlines()
                 if s.startswith('MemTotal:'))
    return cpus,total

def notification_command(title, message, icon):
    path = shutil.which('notify-send')
    if not path:
        return None
    return [path, '--app-name', 'WSM GNOME Manager', '--icon', str(icon), '--', title, message]

def sharing_check(reverse, forward_status):
    """Read-only preflight. Never mount, change sharing, accept keys or run sudo."""
    check_errors = (OSError, RuntimeError, ValueError, subprocess.SubprocessError)
    result = dict(dependencies=False, kind='unknown', target='unknown', mode_mismatch=False,
                  trust='unknown', guest='unknown', ssh='unchecked', forward='unknown')
    try:
        info = reverse.status()
        result.update(dependencies=info['available'], kind=info['kind'],
                      mode_mismatch=info.get('mode_mismatch', False),
                      trust='registered' if info['trusted'] else
                            'unsafe' if info.get('trust_present') else 'missing')
        if info['kind'] == 'off':
            target = reverse.target
            if target.is_symlink() or (target.exists() and not target.is_dir()):
                result['target'] = 'unsafe'
            elif target.exists() and any(target.iterdir()):
                result['target'] = 'occupied'
            else:
                result['target'] = 'ready'
        elif info['kind'] == 'owned':
            result['target'] = 'mounted'
        else:
            result['target'] = 'foreign'
    except check_errors:
        pass
    try:
        reverse.check()
        running = reverse.running()
        if isinstance(running, dict):
            result['guest'] = ('running' if running.get('running') is True else
                               'stopped' if running.get('running') is False else
                               'offline' if not running else 'unknown')
    except check_errors:
        pass
    try:
        enabled = forward_status()
        if type(enabled) is bool:
            result['forward'] = 'on' if enabled else 'off'
    except check_errors:
        pass
    if (not result['mode_mismatch'] and result['dependencies'] and result['trust'] == 'registered'
            and result['guest'] == 'running' and result['kind'] in ('off','owned')):
        try:
            port, key = reverse.endpoint()
            reverse.pins(port, key)
            result['ssh'] = 'verified'
        except check_errors:
            result['ssh'] = 'failed'
    return result

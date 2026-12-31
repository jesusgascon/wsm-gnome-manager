"""Discover an existing WSM installation without modifying it."""
from pathlib import Path
import json
import os
import subprocess
import sys

VM_REL = Path('runtime/reims-ctl/vms/wsm-default')
MAX_DEPTH = 10
MAX_DIRS = 50_000
LOCAL_TYPES = {'ext2', 'ext3', 'ext4', 'btrfs', 'xfs', 'f2fs', 'jfs',
               'reiserfs', 'ntfs3', 'exfat', 'vfat', 'zfs', 'bcachefs'}
PRUNE = {'backups', 'backup', 'snapshots', 'runtime', 'node_modules',
         '__pycache__', 'lost+found', 'trash'}
OVERRIDE = 'Indica la ruta con WSM_ROOT=/ruta/a/WSM bash instalar.sh'


def binary(root):
    return next((root/d/'wsm' for d in ('build/main/bin', 'build/bin', 'bin')
                 if (root/d/'wsm').is_file() and os.access(root/d/'wsm', os.X_OK)), None)


def device(path):
    p = subprocess.run(['findmnt', '-rn', '-o', 'UUID', '--target', str(path)],
                       capture_output=True, text=True, timeout=10)
    if p.returncode or not p.stdout.strip():
        raise RuntimeError(f'No se pudo identificar el volumen de {path}. Comprueba el montaje.')
    return p.stdout.strip()


def mounts():
    """Read the kernel mount table, not a recursive filesystem probe."""
    try:
        p = subprocess.run(['findmnt', '--json', '--list', '-o', 'TARGET,FSTYPE'],
                           capture_output=True, text=True, check=True, timeout=10)
        return {Path(m['target']): m['fstype']
                for m in json.loads(p.stdout)['filesystems'] if m.get('target')}
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
        raise RuntimeError('No se pudo consultar la tabla de montajes.\n' + OVERRIDE) from e


def is_under(path, parent):
    return path == parent or parent in path.parents


def local_mount(path, table):
    """The deepest containing mount determines whether a path is local."""
    parents = [p for p in table if is_under(path, p)]
    return not parents or table[max(parents, key=lambda p: len(p.parts))] in LOCAL_TYPES


def search_roots(home, table):
    # The home directory plus mounted data volumes in standard locations.
    # Do not scan /, system directories or remote/cloud mounts.
    locations = (home, Path('/media'), Path('/run/media'), Path('/mnt'))
    result = [home] if local_mount(home, table) else []
    result.extend(p for p, fs in table.items()
                  if fs in LOCAL_TYPES and any(is_under(p, base) for base in locations))
    return sorted(set(result), key=str)


def valid(root):
    vm = root / VM_REL
    return (vm/'vm.toml').is_file() and (vm/'disk.qcow2').is_file() and binary(root) is not None


def discover(roots, table):
    candidates = set()
    seen = 0
    for base in roots:
        # Never follow symbolic links during discovery. Nested mounts are
        # either scanned separately as local roots or skipped altogether.
        pending = [(base, 0)]
        while pending:
            path, depth = pending.pop()
            seen += 1
            if seen > MAX_DIRS:
                raise RuntimeError('Se alcanzó el límite de búsqueda automática.\n' + OVERRIDE)
            try:
                if path.is_symlink() or not path.is_dir():
                    continue
                with os.scandir(path) as entries:
                    children = []
                    has_runtime = False
                    for entry in entries:
                        name = entry.name
                        child = path / name
                        if name == 'runtime':
                            has_runtime = True
                        if (depth >= MAX_DEPTH or name.startswith('.') or
                                name.casefold() in PRUNE or child in table):
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            children.append((child, depth + 1))
                if has_runtime and valid(path):
                    candidates.add(path.resolve())
                else:
                    pending.extend(children)
            except OSError:
                # A volume can disappear or a directory can be unreadable.
                # Explicit selection remains available for unusual layouts.
                continue
    return candidates


def detect():
    explicit = os.getenv('WSM_ROOT')
    if explicit:
        root = Path(explicit).expanduser().resolve()
        if not valid(root):
            raise RuntimeError(f'WSM_ROOT no contiene una instalación WSM válida: {root}\n' + OVERRIDE)
    else:
        table = mounts()
        home = Path.home().resolve()
        roots = search_roots(home, table)
        candidates = discover(roots, table)
        if not candidates:
            checked = ', '.join(map(str, roots)) or '(ninguna)'
            raise RuntimeError('No se encontró una instalación WSM válida. Monta el disco si es externo. '
                               'Ubicaciones comprobadas: ' + checked + '\n' + OVERRIDE)
        if len(candidates) != 1:
            raise RuntimeError('Se encontraron varias instalaciones WSM. Selecciona una mediante WSM_ROOT:\n'
                               + '\n'.join(map(str, sorted(candidates))) + '\n' + OVERRIDE)
        root = candidates.pop()
    vm = root / VM_REL
    return dict(root=str(root), uuid=device(root), vm_uuid=device(vm))


def profile():
    p = Path(__file__).with_name('equipo.json')
    return json.loads(p.read_text()) if p.is_file() else detect()


if __name__ == '__main__':
    os.umask(0o077)
    try:
        cfg = detect()
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        sys.exit(str(e))
    print('WSM:', cfg['root'])
    Path(sys.argv[1]).write_text(json.dumps(cfg))

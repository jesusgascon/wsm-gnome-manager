"""Discover an existing WSM installation without modifying it."""
from pathlib import Path
import json
import os
import subprocess
import sys
from idioma import tr

VM_REL = Path('runtime/reims-ctl/vms/wsm-default')
MAX_DEPTH = 10
MAX_DIRS = 50_000
LOCAL_TYPES = {'ext2', 'ext3', 'ext4', 'btrfs', 'xfs', 'f2fs', 'jfs',
               'reiserfs', 'ntfs3', 'exfat', 'vfat', 'zfs', 'bcachefs'}
PRUNE = {'backups', 'backup', 'snapshots', 'runtime', 'node_modules',
         '__pycache__', 'lost+found', 'trash'}
OVERRIDE = tr('Indica la ruta con WSM_ROOT=/ruta/a/WSM bash instalar.sh')


def discovery_path(root, path, table):
    """Apply the automatic search policy before probing each required file."""
    for part in path.relative_to(root).parts:
        root = root/part
        if (root in table and table[root] not in LOCAL_TYPES) or root.is_symlink():
            return False
    return True


def binary(root, table=None):
    for directory in ('build/main/bin', 'build/bin', 'bin'):
        path = root/directory/'wsm'
        # Runtime resolution would prefer this path. Do not silently select
        # a different executable during automatic discovery.
        if table is not None and not discovery_path(root, path, table):
            return None
        if path.is_file() and os.access(path, os.X_OK):
            return path
    return None


def device(path):
    p = subprocess.run(['findmnt', '-rn', '-o', 'UUID', '--target', str(path)],
                       capture_output=True, text=True, timeout=10)
    if p.returncode or len(p.stdout.strip().splitlines()) != 1:
        raise RuntimeError(tr('No se pudo identificar el volumen de {path}. Comprueba el montaje.').format(path=path))
    return p.stdout.strip()


def mounts():
    """Read the kernel mount table, not a recursive filesystem probe."""
    try:
        p = subprocess.run(['findmnt', '--json', '--list', '-o', 'TARGET,FSTYPE'],
                           capture_output=True, text=True, check=True, timeout=10)
        entries = json.loads(p.stdout)['filesystems']
        if not isinstance(entries, list) or not entries:
            raise ValueError()
        table = {}
        for entry in entries:
            target, fstype = entry['target'], entry['fstype']
            if (not isinstance(target, str) or not Path(target).is_absolute()
                    or not isinstance(fstype, str) or not fstype):
                raise ValueError()
            path = Path(target)
            # A stacked mount with conflicting types is not provably local.
            table[path] = fstype if table.get(path, fstype) == fstype else 'unknown'
        return table
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
        raise RuntimeError(tr('No se pudo consultar la tabla de montajes.') + '\n' + OVERRIDE) from e


def is_under(path, parent):
    return path == parent or parent in path.parents


def local_mount(path, table):
    """The deepest containing mount determines whether a path is local."""
    parents = [p for p in table if is_under(path, p)]
    return not parents or table[max(parents, key=lambda p: len(p.parts))] in LOCAL_TYPES


def excluded(name):
    return name.startswith('.') or name.casefold() in PRUNE


def search_roots(home, table):
    # The home directory plus mounted data volumes in standard locations.
    # Do not scan /, system directories or remote/cloud mounts.
    locations = (home, Path('/media'), Path('/run/media'), Path('/mnt'))
    result = [home] if local_mount(home, table) else []
    # A separate mount must not bypass exclusions applied during traversal.
    result.extend(p for p, fs in table.items()
                  if fs in LOCAL_TYPES and any(is_under(p, base) and
                      not any(excluded(name) for name in p.relative_to(base).parts)
                      for base in locations))
    return sorted(set(result), key=str)


def valid(root, table=None):
    vm = root / VM_REL
    for path in (vm/'vm.toml', vm/'disk.qcow2'):
        if table is not None and not discovery_path(root, path, table):
            return False
        if not path.is_file():
            return False
    return binary(root, table) is not None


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
                raise RuntimeError(tr('Se alcanzó el límite de búsqueda automática.') + '\n' + OVERRIDE)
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
                        if depth >= MAX_DEPTH or excluded(name) or child in table:
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            children.append((child, depth + 1))
                if has_runtime and valid(path, table):
                    candidates.add(path.resolve())
                # A nested checkout can be a second live installation.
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
            raise RuntimeError(tr('WSM_ROOT no contiene una instalación WSM válida: {root}').format(root=root) + '\n' + OVERRIDE)
    else:
        table = mounts()
        home = Path.home().resolve()
        roots = search_roots(home, table)
        candidates = discover(roots, table)
        if not candidates:
            checked = ', '.join(map(str, roots)) or tr('(ninguna)')
            raise RuntimeError(tr('No se encontró una instalación WSM válida. Monta el disco si es externo.') +
                               '\n' + tr('Ubicaciones comprobadas: ') + checked + '\n' + OVERRIDE)
        if len(candidates) != 1:
            raise RuntimeError(tr('Se encontraron varias instalaciones WSM. Selecciona una mediante WSM_ROOT.') +
                               '\n' + '\n'.join(map(str, sorted(candidates))) + '\n' + OVERRIDE)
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

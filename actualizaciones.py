"""Install explicitly approved versions from the project's stable GitHub channel."""
import contextlib
import ctypes
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess as sp
import tempfile
import urllib.request as web
import zipfile

from idioma import tr
from archivos import migrate_trust, mounts_at, trusted_host_file

VERSION = '2.9.15'
REPO = 'jesusgascon/wsm-gnome-manager'
CHANNEL = 'https://raw.githubusercontent.com/' + REPO + '/main/update.json'
ARCHIVE = 'https://codeload.github.com/' + REPO + '/zip/'
MAX_ARCHIVE = 16 * 1024 * 1024
MAX_FILE = 4 * 1024 * 1024
REQUIRED = {'experimentales.py','gestor.py','motor.py','equipo.py','idioma.py','archivos.py',
            'actualizaciones.py','escritorio.py','en.json','docs/gestor.png','README.md','GUIA.md',
            'SECURITY.md','CHANGELOG.md','LICENSE','THIRD_PARTY_NOTICES.md'}
TESTS = {'test_experimentales.py','comprobar.py','test_actualizaciones.py','test_archivos.py','test_equipo.py','test_manager.py','test_escritorio.py'}
SAFE_FILE = re.compile(r'(?:[A-Za-z0-9_-]+\.(?:py|json|md|sh|svg)|LICENSE|docs/[A-Za-z0-9_-]+\.(?:png|webp|svg|md))\Z')
FORBIDDEN = {'equipo.json','known_hosts','preferences.json','mount.json','update.json'}

def version_key(value):
    if not isinstance(value, str) or not re.fullmatch(r'(?:0|[1-9][0-9]{0,3})\.(?:0|[1-9][0-9]{0,3})\.(?:0|[1-9][0-9]{0,3})', value):
        raise ValueError(tr('Versión no válida.'))
    return tuple(map(int,value.split('.')))

def migrate_previous_trust(staged):
    """Bootstrap from the newest matching retained installation, never an archive."""
    candidates = []
    for place in Path(staged).parent.glob('wsm-gtk-*'):
        try:
            version = version_key(place.name.removeprefix('wsm-gtk-'))
            st = place.lstat()
        except (ValueError, OSError):
            continue
        if ((2,3,0) <= version < version_key(VERSION) and stat.S_ISDIR(st.st_mode)
                and st.st_uid == os.getuid() and not st.st_mode & 0o022):
            candidates.append((version, place))
    return any(migrate_trust(place, staged, require_safe=True) for _, place in sorted(candidates, reverse=True))


def transfer_trust(old, new):
    """An existing pin must not become a fresh enrollment on a version change."""
    if migrate_trust(old, new, require_safe=True) or trusted_host_file(new/'known_hosts'):
        return
    # A profile read failure is indistinguishable from no migration. Only
    # proceed without a trusted destination if neither version has a pin.
    for folder in (old, new):
        try:
            (folder/'known_hosts').lstat()
        except FileNotFoundError:
            continue
        raise RuntimeError(tr('No se pudo conservar la identidad SSH. Revisa los archivos known_hosts de ambas versiones.'))


class UpdateMonitor:
    """In-memory check scheduler; only requests the channel, never installs."""
    def __init__(self, interval, now, current=VERSION):
        self.current = current
        self.interval = interval
        self.due = now + 5
        self.pending = False
        self.available = None
        self.checked = None
        self.failed = False

    def change_interval(self, interval, now):
        if interval != self.interval:
            self.interval = interval
            self.due = now + 5

    def begin(self, now, manual=False):
        if self.pending or (not manual and (not self.interval or now < self.due)):
            return False
        self.pending = True
        return True

    def finish(self, release, error, now, wall_time):
        self.pending = False
        self.due = now + self.interval * 60
        self.failed = bool(error)
        if not error:
            latest = release['version']
            self.available = latest if version_key(latest) > version_key(self.current) else None
            self.checked = wall_time
        # A network failure does not invalidate the last known newer version or
        # masquerade as an up-to-date result.

def unique_object(pairs):
    result = {}
    for key,value in pairs:
        if key in result:
            raise ValueError(tr('El manifiesto de actualización no es válido.'))
        result[key] = value
    return result

def manifest(raw):
    try:
        data = json.loads(raw, object_pairs_hook=unique_object)
        if not isinstance(data, dict) or set(data) != {'schema','version','commit','files','install','notes'} or type(data['schema']) is not int or data['schema'] != 1:
            raise ValueError()
        version_key(data['version'])
        if not isinstance(data['commit'], str) or not re.fullmatch(r'[0-9a-f]{40}',data['commit']):
            raise ValueError()
        files,install,notes = data['files'],data['install'],data['notes']
        if not isinstance(files,dict) or not 1<=len(files)<=64 or not REQUIRED|TESTS <= files.keys():
            raise ValueError()
        for name,digest in files.items():
            if (not SAFE_FILE.fullmatch(name) or name in FORBIDDEN or
                not isinstance(digest,str) or not re.fullmatch(r'[0-9a-f]{64}',digest)):
                raise ValueError()
        if (not isinstance(install,list) or not all(isinstance(x,str) for x in install)
            or len(install)!=len(set(install)) or not REQUIRED <= set(install) <= files.keys()
            or any(x in TESTS or x.endswith('.sh') or x.startswith('test_') for x in install)):
            raise ValueError()
        if (not isinstance(notes,dict) or set(notes)!={'es','en'}
            or any(not isinstance(x,str) or len(x)>2000 for x in notes.values())):
            raise ValueError()
        return data
    except (ValueError,TypeError,KeyError,UnicodeError) as e:
        raise RuntimeError(tr('El manifiesto de actualización no es válido.')) from None

class NoRedirect(web.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def download(url, limit):
    # Fixed origin only; never use a URL supplied by the manifest.
    if url != CHANNEL and not re.fullmatch(re.escape(ARCHIVE)+r'[0-9a-f]{40}',url):
        raise ValueError(tr('Origen de descarga no permitido.'))
    req = web.Request(url,headers={'User-Agent':'WSM-GNOME-Manager/'+VERSION,'Accept':'application/octet-stream'})
    with web.build_opener(NoRedirect()).open(req,timeout=25) as response:
        raw = response.read(limit+1)
    if len(raw)>limit:
        raise RuntimeError(tr('La descarga supera el tamaño permitido.'))
    return raw

def check_channel():
    return manifest(download(CHANNEL,65536))

def stage_archive(raw, release, folder):
    """Read only explicitly hashed regular files, never extract arbitrary ZIP paths."""
    total = 0
    prefix = 'wsm-gnome-manager-'+release['commit']+'/'
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        listed = {}
        for entry in archive.infolist():
            if not entry.filename.startswith(prefix):
                raise RuntimeError(tr('El paquete de actualización no es válido.'))
            name = entry.filename[len(prefix):]
            if name in release['files']:
                if name in listed or entry.is_dir() or stat.S_IFMT(entry.external_attr>>16) not in (0,stat.S_IFREG):
                    raise RuntimeError(tr('El paquete de actualización no es válido.'))
                listed[name]=entry
        if set(listed)!=set(release['files']):
            raise RuntimeError(tr('El paquete de actualización no está completo.'))
        for name,entry in listed.items():
            total+=entry.file_size
            if entry.file_size>MAX_FILE or total>MAX_ARCHIVE:
                raise RuntimeError(tr('La descarga supera el tamaño permitido.'))
            payload=archive.read(entry)
            if hashlib.sha256(payload).hexdigest()!=release['files'][name]:
                raise RuntimeError(tr('La verificación SHA-256 del paquete ha fallado.'))
            dst=folder/name
            dst.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            dst.write_bytes(payload)
            dst.chmod(0o600)

def check_regular(st, maxsize):
    if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o022 or st.st_size>maxsize:
        raise RuntimeError(tr('La instalación local no es segura o ha cambiado.'))


def safe_regular(path, maxsize=MAX_FILE):
    check_regular(path.lstat(), maxsize)
    return path.read_bytes()

def desktop_bytes(place):
    # Exact launcher format used by the bootstrap installer since 2.4.x.
    if any(c in str(place) for c in ('"','\\','\n','\r','`','$','%')):
        raise RuntimeError(tr('La ruta local no es compatible con el lanzador.'))
    return ('[Desktop Entry]\nType=Application\nName=Mantenimiento WSM\n'
            'Name[en]=WSM Maintenance\nComment=Gestionar macOS Tahoe, aplicaciones y copias\n'
            f'Exec=/usr/bin/python3 "{place}/gestor.py"\nIcon={place}/docs/gestor.png\n'
            'Terminal=false\nCategories=System;\nKeywords=macOS;Tahoe;WSM;\n').encode()

def rename_launcher(src, dst, flags):
    # Linux renameat2. Never fall back to a blind replace.
    libc=ctypes.CDLL(None,use_errno=True)
    if libc.renameat2(-100,os.fsencode(src),-100,os.fsencode(dst),flags):
        code=ctypes.get_errno()
        raise OSError(code,os.strerror(code))


def matches_launcher(path, expected, identity):
    try:
        return os.path.samestat(path.lstat(),identity) and safe_regular(path)==expected
    except (OSError,RuntimeError):
        return False


def matches_first_launcher(path, fd, target):
    # Read the pinned file, then confirm the name still refers to this revision.
    try:
        before=path.lstat()
        check_regular(before, MAX_FILE)
        if not os.path.samestat(before,os.fstat(fd)) or os.pread(fd,len(target)+1,0)!=target:
            return False
        after=path.lstat()
        return os.path.samestat(before,after) and before.st_ctime_ns==after.st_ctime_ns
    except (OSError,RuntimeError):
        return False


def publish_launcher(launcher, temp, original, target):
    """Atomically publish, keeping both names until the displaced file is verified."""
    changed=tr('El lanzador se ha modificado. No se sobrescribe.')
    if original is None:
        # Keep the prepared inode alive across rename and verification, even if
        # an editor unlinks the launcher and recreates it with identical bytes.
        fd=os.open(temp,os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            if not matches_first_launcher(temp,fd,target):
                raise RuntimeError(changed)
            rename_launcher(temp,launcher,1)  # RENAME_NOREPLACE
            if not matches_first_launcher(launcher,fd,target):
                raise RuntimeError(tr('Cambio de lanzador sin confirmar. Conserva estos archivos y revísalos antes de continuar.')
                                   +'\n'+str(launcher))
        finally:
            os.close(fd)
        return
    if target is not None:
        prepared=temp.lstat()
        if safe_regular(temp)!=target:
            raise RuntimeError(changed)
    previous=launcher.lstat()
    if safe_regular(launcher)!=original:
        raise RuntimeError(changed)
    # No predecessor means removing our launcher, still retaining the displaced bytes.
    if target is None:
        temp=launcher.with_name('.wsm-launcher-'+os.urandom(12).hex())
        rename_launcher(launcher,temp,1)
    else:
        rename_launcher(temp,launcher,2)  # RENAME_EXCHANGE
    try:
        ours=(not os.path.lexists(launcher) if target is None
              else matches_launcher(launcher,target,prepared))
        if ours and matches_launcher(temp,original,previous):
            temp.unlink()
            return
        # An external editor did not take the update lock. Restore only if our
        # own launcher is still active. Never erase an unverified second edit.
        if ours:
            rename_launcher(temp,launcher,1 if target is None else 2)
            if target is None or matches_launcher(temp,target,prepared):
                if target is not None:
                    temp.unlink()
                raise RuntimeError(changed)
    except OSError:
        pass
    raise RuntimeError(tr('Cambio de lanzador sin confirmar. Conserva estos archivos y revísalos antes de continuar.')
                       +'\n'+str(launcher)+'\n'+str(temp))


def bootstrap_launcher(place, launcher, staged, revert):
    """Manual installer. The shell holds the same lock as ManagerUpdate."""
    current=desktop_bytes(place)
    if safe_regular(place/'nuevo.desktop')!=current:
        raise RuntimeError(tr('El lanzador se ha modificado. No se sobrescribe.'))
    saved=place/'antes.desktop'
    old=safe_regular(saved) if os.path.lexists(saved) else None
    if revert:
        if mounts_at(Path('/proc/self/mountinfo').read_text(),Path.home()/'Mac'):
            raise RuntimeError(tr('Desconecta primero los archivos de macOS desde el gestor.'))
        if (old is None)!=(staged is None):
            raise RuntimeError(tr('El lanzador se ha modificado. No se sobrescribe.'))
        if old is not None:
            if not old or sp.run(['desktop-file-validate',saved],capture_output=True).returncode:
                raise RuntimeError(tr('La instalación local no es segura o ha cambiado.'))
            # A custom launcher need not belong to an older version of this manager.
            match=re.search(rb'^Exec=/usr/bin/python3 "(.+/wsm-gtk-[0-9.]+)/gestor[.]py"$',old,re.M)
            if match:
                previous=Path(os.fsdecode(match[1]))
                if (previous==place or previous.is_symlink() or not safe_regular(previous/'gestor.py')):
                    raise RuntimeError(tr('La instalación local no es segura o ha cambiado.'))
        publish_launcher(launcher,staged,current,old)
    else:
        publish_launcher(launcher,staged,old,current)


class ManagerUpdate:
    def __init__(self, profile, current=None, home=None, data_home=None, version=VERSION):
        self.home=Path(home) if home is not None else Path.home()
        self.base=self.home/'.local/share'
        self.current=Path(current) if current is not None else Path(__file__).parent
        self.version=version
        self.launcher=Path(data_home or os.environ.get('XDG_DATA_HOME') or self.base)/'applications/wsm-mantenimiento-local.desktop'
        self.profile={k:profile.get(k) for k in ('root','uuid','vm_uuid')}

    def folder(self, version):
        version_key(version)
        return self.base/('wsm-gtk-'+version)

    def verify_local(self, place, version, snapshot=None):
        if place!=self.folder(version) or not all(self.profile.values()):
            raise RuntimeError(tr('El gestor debe estar instalado para actualizarse.'))
        st=place.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o022:
            raise RuntimeError(tr('La instalación local no es segura o ha cambiado.'))
        cfg=json.loads(safe_regular(place/'equipo.json'))
        if any(cfg.get(k)!=v for k,v in self.profile.items()):
            raise RuntimeError(tr('La versión corresponde a otra instalación de WSM.'))
        modules=['gestor.py','motor.py','equipo.py','archivos.py','idioma.py','en.json']
        if version_key(version)>=(2,5,0):
            modules.append('actualizaciones.py')
        if version_key(version)>=(2,8,0):
            modules.append('escritorio.py')
        if version_key(version)>=(2,9,11):
            modules.append('experimentales.py')
        for name in modules:
            data=safe_regular(place/name)
            if not data:
                raise RuntimeError(tr('La instalación local no es segura o ha cambiado.'))
            if snapshot is not None:
                snapshot[name]=hashlib.sha256(data).hexdigest()
        docs=place/'docs'
        if docs.is_symlink() or not docs.is_dir():
            raise RuntimeError(tr('La instalación local no es segura o ha cambiado.'))
        safe_regular(docs/'gestor.png')
        desktop=desktop_bytes(place)
        if safe_regular(place/'nuevo.desktop')!=desktop:
            raise RuntimeError(tr('El lanzador se ha modificado. No se sobrescribe.'))
        return desktop

    def current_launcher(self):
        expected=self.verify_local(self.current,self.version)
        if safe_regular(self.launcher)!=expected:
            raise RuntimeError(tr('El lanzador se ha modificado. No se sobrescribe.'))
        return expected

    def ensure_unmounted(self):
        if mounts_at(Path('/proc/self/mountinfo').read_text(),self.home/'Mac'):
            raise RuntimeError(tr('Desconecta primero los archivos de macOS desde el gestor.'))

    @contextlib.contextmanager
    def lock(self):
        fd=os.open(self.base/'.wsm-gnome-update.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
        try:
            st=os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o022:
                raise RuntimeError(tr('La instalación local no es segura o ha cambiado.'))
            try:
                fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError(tr('Ya hay una actualización en curso.')) from None
            yield
        finally:
            os.close(fd)

    def previous(self):
        choices=[]
        for p in self.base.glob('wsm-gtk-*'):
            v=p.name.removeprefix('wsm-gtk-')
            try:
                # Earlier versions did not use this compatible profile/launcher format.
                if (2,4,0)<=version_key(v)<version_key(self.version):
                    self.verify_local(p,v)
                    choices.append(v)
            except (OSError,ValueError,RuntimeError,TypeError,AttributeError):
                continue
        return sorted(choices,key=version_key,reverse=True)

    def switch(self, target, original, version, hashes):
        # A same-directory atomic replacement changes only the GNOME launcher.
        if self.current_launcher()!=original:
            raise RuntimeError(tr('El lanzador se ha modificado. No se sobrescribe.'))
        with tempfile.NamedTemporaryFile(dir=self.launcher.parent,prefix='.wsm-launcher-',delete=False) as f:
            temp=Path(f.name)
            prepared=os.fstat(f.fileno())
            publishing=False
            try:
                f.write(target)
                f.flush()
                os.fsync(f.fileno())
                # Revalidate immediately before activation.
                self.ensure_unmounted()
                place=self.folder(version)
                if self.verify_local(place,version)!=target or safe_regular(temp)!=target:
                    raise RuntimeError(tr('El lanzador se ha modificado. No se sobrescribe.'))
                for name,digest in hashes.items():
                    if hashlib.sha256(safe_regular(place/name)).hexdigest()!=digest:
                        raise RuntimeError(tr('La versión ya instalada no coincide con el paquete verificado.'))
                if self.current_launcher()!=original:
                    raise RuntimeError(tr('El lanzador se ha modificado. No se sobrescribe.'))
                publishing=True
                publish_launcher(self.launcher,temp,original,target)
            finally:
                if not publishing and matches_launcher(temp,target,prepared):
                    temp.unlink()

    def rollback(self,version):
        if version_key(version)<(2,4,0) or version_key(version)>=version_key(self.version):
            raise RuntimeError(tr('La versión anterior no es compatible.'))
        with self.lock():
            self.ensure_unmounted()
            original=self.current_launcher()
            place=self.folder(version)
            # Older installations have no separate manifest. Pin the local
            # modules across this operation as well as checking the profile.
            hashes={}
            target=self.verify_local(place,version,hashes)
            # Copy public pins only if the previous version has no pin already.
            transfer_trust(self.current,place)
            self.switch(target,original,version,hashes)
            return version

    def reactivate(self, source):
        """Recover the bootstrap version from the original trusted checkout."""
        target=self.verify_local(self.current,self.version)
        hashes={}
        for name in REQUIRED:
            trusted=safe_regular(Path(source)/name)
            if safe_regular(self.current/name)!=trusted:
                raise RuntimeError(tr('La versión ya instalada no coincide con el paquete verificado.'))
            hashes[name]=hashlib.sha256(trusted).hexdigest()
        with self.lock():
            self.ensure_unmounted()
            original=safe_regular(self.launcher)
            if original==target:
                return self.version
            for v in self.previous():
                place=self.folder(v)
                old=ManagerUpdate(self.profile,place,self.home,self.launcher.parent.parent,v)
                if old.verify_local(place,v)==original:
                    transfer_trust(place,self.current)
                    old.switch(target,original,self.version,hashes)
                    return self.version
            raise RuntimeError(tr('El lanzador se ha modificado. No se sobrescribe.'))

    def run_tests(self,folder):
        env={**os.environ,'WSM_ROOT':self.profile['root'],'PYTHONDONTWRITEBYTECODE':'1'}
        env.pop('PYTHONPATH',None)
        env['PYTHONNOUSERSITE']='1'
        for args in (['/usr/bin/python3','-B','-m','unittest','-q'],
                     ['/usr/bin/python3','-B','comprobar.py']):
            result=sp.run(args,cwd=folder,env=env,stdin=sp.DEVNULL,stdout=sp.PIPE,
                          stderr=sp.STDOUT,timeout=90,text=True,errors='replace')
            # PyGObject may print a callback exception and still exit zero.
            if result.returncode or 'Traceback (most recent call last):' in result.stdout:
                raise RuntimeError(tr('La comprobación de la nueva versión ha fallado.')+'\n'+result.stdout[-1500:])

    def install(self,release):
        # Revalidate the exact release selected in the confirmation dialog.
        release=manifest(json.dumps(release))
        v=release['version']
        if version_key(v)<=version_key(self.version):
            raise RuntimeError(tr('No hay una versión más reciente para instalar.'))
        with self.lock():
            self.ensure_unmounted()
            original=self.current_launcher()
            place=self.folder(v)
            with tempfile.TemporaryDirectory(prefix='.wsm-update-',dir=self.base) as tmp:
                source=Path(tmp)/'source'
                source.mkdir(mode=0o700)
                raw=download(ARCHIVE+release['commit'],MAX_ARCHIVE)
                stage_archive(raw,release,source)
                # Manifest and source version must agree, without importing candidate code.
                import ast
                tree=ast.parse((source/'actualizaciones.py').read_text())
                versions=[n.value.value for n in tree.body if isinstance(n,ast.Assign)
                          and any(isinstance(t,ast.Name) and t.id=='VERSION' for t in n.targets)
                          and isinstance(n.value,ast.Constant)]
                if versions!=[v]:
                    raise RuntimeError(tr('La versión del paquete no coincide con el manifiesto.'))
                (source/'equipo.json').write_text(json.dumps(self.profile))
                self.run_tests(source)
                # Our smoke tests must not have changed the files to be installed.
                hashes={name:release['files'][name] for name in release['install']}
                for name,digest in hashes.items():
                    if hashlib.sha256(safe_regular(source/name)).hexdigest()!=digest:
                        raise RuntimeError(tr('La verificación SHA-256 del paquete ha fallado.'))
                # Reinstalling after rollback: reuse only an identical verified package.
                if place.exists() or place.is_symlink():
                    target=self.verify_local(place,v)
                    for name in release['install']:
                        if hashlib.sha256(safe_regular(place/name)).hexdigest()!=release['files'][name]:
                            raise RuntimeError(tr('La versión ya instalada no coincide con el paquete verificado.'))
                    transfer_trust(self.current,place)
                else:
                    staged=Path(tmp)/'install'
                    staged.mkdir(mode=0o700)
                    for name in release['install']:
                        dst=staged/name
                        dst.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                        dst.write_bytes((source/name).read_bytes())
                        dst.chmod(0o600)
                    (staged/'equipo.json').write_text(json.dumps(self.profile))
                    (staged/'equipo.json').chmod(0o600)
                    transfer_trust(self.current,staged)
                    target=desktop_bytes(place)
                    (staged/'nuevo.desktop').write_bytes(target)
                    (staged/'antes.desktop').write_bytes(original)
                    (staged/'nuevo.desktop').chmod(0o600)
                    (staged/'antes.desktop').chmod(0o600)
                    # No candidate files are placed in the active directory.
                    if place.exists() or place.is_symlink():
                        raise RuntimeError(tr('La versión ya instalada no coincide con el paquete verificado.'))
                    os.rename(staged,place)
                self.switch(target,original,v,hashes)
            return v

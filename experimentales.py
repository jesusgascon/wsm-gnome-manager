"""One session only. Never replace the original daemon or start a guest."""
import hashlib, os, select, signal, subprocess, time
from pathlib import Path as P

import shutil, tempfile, zipfile
from idioma import tr
HERE = P.home()/'.local/share/wsm-experiments/f809034-lab03'
PREVIOUS = HERE.with_name('f809034-lab02')/'motor/wsmd'
BIN = HERE/'motor/wsmd'
REV = 'f809034e9d3e8ba63b997b84457502886d0101b6'
KEYS = ('WSM_LAB_GEOMETRY', 'WSM_LAB_RFB', 'WSM_LAB_OVERLAP')
MODES = ('100','010','001','110','101','011','111')
LEGACY = ('10','01','11')  # Lab02 may be running across a manager upgrade.
ENGINES = MODES + LEGACY

PORT = 17421

def require(test,es):
    if not test:
        raise RuntimeError(tr(es))

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def listeners():
    result = []
    for path in (P('/proc/net/tcp'),P('/proc/net/tcp6')):
        if path.name=='tcp6' and not path.exists():
            continue
        for line in path.read_text().splitlines()[1:]:
            a=line.split()
            if a[3]=='0A' and int(a[1].split(':')[1],16)==PORT:
                result.append((a[1].split(':')[0],a[9]))
    return result

def owner(pid):
    # /proc/net/tcp can change during enumeration. Retry only the read,
    # never the launch or a signal. Each pass must establish ownership.
    for attempt in range(3):
        if attempt:
            time.sleep(.04)
        if owns_listener(pid):
            return True
    return False


def owns_listener(pid):
    ports=listeners()
    if len(ports)!=1 or ports[0][0]!='0100007F':
        return False
    for fd in P(f'/proc/{pid}/fd').iterdir():
        try:
            if os.readlink(fd)=='socket:['+ports[0][1]+']':
                return True
        except FileNotFoundError:
            continue
    return False

def verify_binary():
    require(BIN.exists(), 'Prepara el motor primero.')
    require(BIN.resolve()==BIN and os.access(BIN,os.X_OK), 'Motor sin verificar.')
    for path in (BIN.parent,BIN,BIN.parent/'SHA256SUMS'):
        st=path.lstat()
        require(st.st_uid==os.getuid() and not path.is_symlink() and not st.st_mode & 0o022, 'Motor sin verificar.')
    require(BIN.is_file() and (BIN.parent/'SHA256SUMS').is_file() and (BIN.parent/'SHA256SUMS').stat().st_size==71 and (BIN.parent/'SHA256SUMS').read_text()==sha(BIN)+'  wsmd\n', 'La huella de wsmd ha cambiado.')

def engine_file(proc):
    for binary in (BIN, PREVIOUS):
        if binary.is_file() and binary.resolve()==binary and (proc/'exe').samefile(binary):
            return binary
    return None

def identify(m,pid):
    proc=P(f'/proc/{pid}')
    binary=engine_file(proc)
    require(binary and owner(pid), 'No se confirma el servicio experimental.')
    env=(proc/'environ').read_bytes().split(b'\0')
    require(b'WSM_ROOT='+os.fsencode(m.root) in env, 'Otro perfil activo.')
    keys=KEYS if binary==BIN else KEYS[:2]
    values=[]
    for key in keys:
        prefix=(key+'=').encode()
        matches=[entry[len(prefix):] for entry in env if entry.startswith(prefix)]
        require(matches in ([b'0'],[b'1']), 'Sin parches confirmados.')
        values.append(matches[0].decode('ascii'))
    bits=''.join(values)
    require(bits in ENGINES, 'Sin parches confirmados.')
    return bits

def find(m):
    raw=m.run('pgrep','-u',str(os.getuid()),'-x','wsmd',ok=(0,1),timeout=3).strip()
    if not raw and not listeners():
        return None
    require(raw.isdecimal() and engine_file(P('/proc',raw)), 'Servicio original, ajeno o sin confirmar. No se toca.')
    return int(raw)

def status(m):
    pid=find(m)
    if pid is None:
        m.offline()
        return tr('Sin servicio. El próximo arranque normal usará el original.')
    bits=identify(m,pid)
    return tr('Motor experimental activo')+' · '+describe(bits)

def describe(bits):
    labels=(tr('Geometría'),'RFB',tr('Ventanas duplicadas de Finder'))
    return ('Lab02 · ' if bits in LEGACY else '')+' + '.join(s for s,b in zip(labels,bits) if b=='1')

def unmounted():
    import archivos
    require(not archivos.mounts_at(P('/proc/self/mountinfo').read_text(),P.home()/'Mac'), 'Desconecta ~/Mac.')

def compatible(m):
    m.offline()
    unmounted()
    require(not listeners(), 'Puerto ocupado.')
    require(m.run('git','-C',m.root,'rev-parse','--verify','HEAD').strip()==REV, 'Se requiere WSM f809034.')
    require(m.sha(m.root/'src/wsm-runtime/src/window_streamer.cpp')==
            '20019ceb90be328278ec3f15592bc538780d9abc432eaa5be8652c86148729a2', 'Fuentes locales diferentes.')
    require(not os.path.lexists(m.root/'runtime/config/auto-start'), 'Arranque automático activado. Desactívalo en WSM.')
    m.check_launch()

def preflight(m):
    compatible(m)
    verify_binary()

def stopped(m):
    data=m.api('vm/status')
    return (m.valid_reply(data) and data.get('state')=='stopped' and
            type(data.get('pid')) is int and data['pid']==0 and not m.running().get('running',True)
            and not os.path.lexists(m.vm/'qemu.pid'))

def start(m,bits,progress=lambda *_:None):
    require(bits in MODES, 'Selecciona un parche.')
    with m.boot_lock():
        require(hasattr(os,'pidfd_open') and hasattr(signal,'pidfd_send_signal'), 'No hay cierre seguro disponible.')
        preflight(m)
        copies,_=m.list_backups()
        require(copies, 'Falta una copia completa.')
        progress(tr('Verificando la copia más reciente…'))
        m.verify(copies[0],progress)
        progress(tr('Iniciando el motor experimental…'))
        preflight(m)
        env=dict(os.environ,WSM_ROOT=str(m.root),WSM_PORT=str(PORT),**dict(zip(KEYS,bits)))
        proc=subprocess.Popen([str(BIN)],cwd=m.root,env=env,start_new_session=True,
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(100):
            require(proc.poll() is None, 'El motor salió. Comprueba el estado.')
            if owner(proc.pid):
                require(identify(m,proc.pid)==bits and stopped(m) and proc.poll() is None, 'Estado inesperado. No arranques macOS.')
                require(identify(m,proc.pid)==bits, 'No se confirma el servicio experimental.')
                return tr('Motor experimental activo')+' · '+describe(bits)+'\n'+tr('En Resumen pulsa Modo apps.')
            time.sleep(.15)
        raise RuntimeError(tr('Sin confirmar. Comprueba el servicio antes de arrancar.'))

def stop(m):
    with m.boot_lock():
        unmounted()
        pid=find(m)
        if pid is None:
            return status(m)
        fd=os.pidfd_open(pid)
        try:
            identify(m,pid)
            require(stopped(m), 'Apaga primero macOS de forma ordenada.')
            identify(m,pid)
            signal.pidfd_send_signal(fd,signal.SIGTERM)
            poll=select.poll()
            poll.register(fd,select.POLLIN)
            require(poll.poll(15000), 'Cierre sin confirmar.')
        finally:
            os.close(fd)
        m.offline()
        return status(m)


# WSM Linux port modifications. Attribution and terms in docs/WSM-LICENSE.md.
PATCH = '--- a/src/wsm-runtime/src/window_streamer.cpp\n+++ b/src/wsm-runtime/src/window_streamer.cpp\n@@ -100,9 +100,19 @@\n         std::chrono::steady_clock::now().time_since_epoch()).count();\n }\n \n-// Runtime-side window reporter. Prints "S <w> <h>" once, then "W <list>" whenever the set of\n+// Runtime-side window reporter. Reports screen changes with "S <w> <h>", then "W <list>" whenever the set of\n // windows or their geometry changes ("K" as a keepalive otherwise). Entries are\n // wid|pid|layer|x|y|w|h|owner|bundle, separated by \';\'. Runs until the SSH session closes.\n+// Only an explicit opt-in in the experimental daemon enables each trial.\n+bool experiment_enabled(const char* name) {\n+#ifdef __linux__\n+    const char* value = std::getenv(name);\n+    return value && std::strcmp(value, "1") == 0;\n+#else\n+    return false;\n+#endif\n+}\n+\n const char* kWindowScript = R"JXA(\n ObjC.import(\'CoreGraphics\'); ObjC.import(\'AppKit\');\n // Declared as returning an object, so the list can be released below: JXA never does, and the\n@@ -158,6 +168,21 @@\n         out("C " + ObjC.unwrap(t.dataUsingEncoding($.NSUTF8StringEncoding).base64EncodedStringWithOptions(0)));\n     }\n   }\n+  // Prototype. Check that AppKit actually updates the screen in a long-lived JXA task.\n+  if (typeof wsmRefreshSize !== "undefined" && wsmRefreshSize && iter > 0 && iter % 20 == 0) {\n+    try {\n+      var screenNow = $.NSScreen.mainScreen;\n+      var frameNow = screenNow.frame, visibleNow = screenNow.visibleFrame;\n+      var sw = Math.round(frameNow.size.width), sh = Math.round(frameNow.size.height);\n+      var menuNow = Math.round(frameNow.size.height - (visibleNow.origin.y + visibleNow.size.height));\n+      if (isFinite(sw) && isFinite(sh) && sw > 0 && sh > 0 &&\n+          (sw != Math.round(f.size.width) || sh != Math.round(f.size.height) || menuNow != mh)) {\n+        f = frameNow; mh = menuNow;\n+        out("S " + sw + " " + sh + (mh >= 18 && mh <= 44 ? " " + mh : ""));\n+        last = null;  // Send a fresh list even when the window bounds did not change.\n+      }\n+    } catch (e) {}  // Keep the previous sample until the next check.\n+  }\n   var info = $.CGWindowListCopyWindowInfo(1 | 16, 0), l = [];\n   if (info && !info.isNil()) { l = ObjC.deepUnwrap(info) || []; info.release; }\n   var r = [], setup = false;\n@@ -1119,7 +1144,12 @@\n #else\n         const Child p = spawn_guest(reporter, watch_);\n         if (!p) { sleep_ms(running_.load() ? 2000 : 0); continue; }\n-        p->write(kWindowScript, std::strlen(kWindowScript));\n+        if (experiment_enabled("WSM_LAB_GEOMETRY")) {\n+            const std::string script = std::string("var wsmRefreshSize = true;\\n") + kWindowScript;\n+            p->write(script.data(), script.size());\n+        } else {\n+            p->write(kWindowScript, std::strlen(kWindowScript));\n+        }\n         p->close_stdin();\n #endif\n \n@@ -1777,6 +1807,7 @@\n         ok = ok && sock_write(s, setfmt, sizeof(setfmt));\n         const uint8_t setenc[12] = {2, 0, 0, 2, 0, 0, 0, 0 /*raw*/, 0xFF, 0xFF, 0xFF, 0x21 /*DesktopSize*/};\n         ok = ok && sock_write(s, setenc, sizeof(setenc));\n+        const bool full_after_resize = experiment_enabled("WSM_LAB_RFB");\n         auto request = [&](bool incremental) {\n             uint8_t r[10] = {3, static_cast<uint8_t>(incremental ? 1 : 0), 0, 0, 0, 0,\n                              static_cast<uint8_t>(w >> 8), static_cast<uint8_t>(w), static_cast<uint8_t>(h >> 8), static_cast<uint8_t>(h)};\n@@ -1803,6 +1834,7 @@\n             if (type == 0) {                                   // FramebufferUpdate\n                 if (!sock_read(s, b, 3)) break;\n                 int n = be16(b + 1);\n+                bool resized = false;\n                 int dx0 = INT_MAX, dy0 = INT_MAX, dx1 = 0, dy1 = 0;\n                 for (int i = 0; i < n && ok; ++i) {\n                     if (!sock_read(s, b, 12)) { ok = false; break; }\n@@ -1824,6 +1856,7 @@\n                         dx0 = std::min(dx0, rx); dy0 = std::min(dy0, ry);\n                         dx1 = std::max(dx1, rx + rw); dy1 = std::max(dy1, ry + rh);\n                     } else if (enc == -223) {                  // DesktopSize: the screen was resized\n+                        resized = true;\n                         w = rw; h = rh;\n                         std::lock_guard<std::mutex> lk(fb_mu_);\n                         fb_w_ = w; fb_h_ = h;\n@@ -1839,7 +1872,8 @@\n                 }\n                 cap_kick_.store(true);\n                 cap_cv_.notify_one();\n-                ok = request(true);\n+                // DesktopSize discarded the old pixels. Resynchronise once at the new size.\n+                ok = request(!(full_after_resize && resized));\n             } else if (type == 1) {                            // SetColourMapEntries (unused)\n                 if (!sock_read(s, b, 5)) break;\n                 std::vector<uint8_t> skip(static_cast<size_t>(be16(b + 3)) * 6);\n@@ -1871,6 +1905,12 @@\n \n void WindowStreamer::capture_loop() {\n     raise_thread_priority();\n+    const bool finder_overlap = experiment_enabled("WSM_LAB_OVERLAP");\n+    auto finder_main = [](const GuestWin& w) {\n+        return w.pid && w.bundle == "com.apple.finder" && w.layer == 0 &&\n+               !w.menubar_child && !w.toolbar_popup && !w.popup_parent &&\n+               !w.popup_stays && !w.lights_unchecked;\n+    };\n     std::vector<uint8_t> shot, crop;                 // shot: screendump pixels (RGB)\n     uint64_t shot_seq = 0;                           // the dump_loop frame in `shot`\n     std::map<uint32_t, std::vector<uint8_t>> prev;   // last presented pixels per window\n@@ -2054,7 +2094,11 @@\n                 // around them, e.g. Safari\'s address bar above its Favorites dropdown.\n                 // Except menus opened from WSM\'s menu bar: on Windows they hang from the bar, so\n                 // their pixels inside the app\'s window would show as a second copy of the menu.\n-                if (w2.pid == g.pid && !w2.menubar_child) {\n+                // Two Finder document windows can be moved apart on the host while\n+                // still overlapping in macOS. Mask the upper one (including its shadow)\n+                // in the lower crop, like any other independent host window.\n+                const bool independent = finder_overlap && finder_main(g) && finder_main(w2);\n+                if (w2.pid == g.pid && !w2.menubar_child && !independent) {\n                     int ox0 = static_cast<int>(w2.x * sx) - px, oy0 = static_cast<int>(w2.y * sy) - py;\n                     int ox1 = static_cast<int>((w2.x + w2.w) * sx) - px, oy1 = static_cast<int>((w2.y + w2.h) * sy) - py;\n                     ox0 = std::max(ox0, 0); oy0 = std::max(oy0, 0); ox1 = std::min(ox1, pw); oy1 = std::min(oy1, ph);\n'

def unpack(archive, directory):
    require(sha(archive)=='804b637bc0b98de502eba71a22f9c45e3f75571e775fd680ed21baf6884c8a70', 'Fuentes de GitHub sin verificar.')
    with zipfile.ZipFile(archive) as z:
        z.extractall(directory)
    source=directory/('WSM-'+REV)
    subprocess.run(['git','apply','--no-index','-'],cwd=source,input=PATCH,text=True,check=True)
    cpp=source/'src/wsm-runtime/src'
    daemon=cpp/'wsmd.cpp'
    require(sha(cpp/'window_streamer.cpp')=='2d4a8e0d1b70268c81c394edb5a8d4709f1663cbefdf473303952f112c4448d5'
            and sha(daemon)=='9d516b77631dbe51fd0f00f9c946c90d757724a3c764bbcfe63b4b268677484a', 'Cambio de código inesperado.')
    lines=daemon.read_text().splitlines(keepends=True)
    lines[1503:1508]=['        // Experimental build: no auto-start or installer resume.\n']
    daemon.write_text(''.join(lines))
    return source

def prepare(m,progress=lambda *_:None):
    with m.boot_lock():
        compatible(m)
        require(os.getuid()!=0, 'Ejecuta sin sudo.')
        HERE.mkdir(mode=0o700,parents=True,exist_ok=True)
        require(HERE.resolve()==HERE and HERE.stat().st_uid==os.getuid() and not HERE.stat().st_mode & 0o077, 'La carpeta experimental debe ser privada.')
        if not BIN.parent.exists():
            missing=[name for name in ('cmake','ninja','git','curl','pkg-config','g++') if not shutil.which(name)]
            if missing:
                raise RuntimeError(tr('Faltan herramientas de compilación.')+' '+', '.join(missing))
            with tempfile.TemporaryDirectory(dir=HERE) as tmp:
                folder=P(tmp)
                archive=folder/'src.zip'
                progress(tr('Descargando las fuentes de WSM…'))
                subprocess.run(['curl','-q','--proto','=https','--fail','--silent','--max-time','300',
                                'https://codeload.github.com/kekurttel/WSM/zip/'+REV,'-o',archive],check=True)
                progress(tr("Verificando y aplicando parches…"))
                source=unpack(archive,folder)
                build=folder/'build'
                for command in (['cmake','-S',source,'-B',build,'-G','Ninja','-DCMAKE_BUILD_TYPE=Release','-DWSM_BUILD_MANAGER=OFF'],
                                ['cmake','--build',build,'--target','wsmd','-j2']):
                    progress(tr('Compilando el motor…') if '--build' in command else tr('Comprobando dependencias…'))
                    result=subprocess.run(command,cwd=source,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                          text=True,errors='replace',timeout=1800)
                    if result.returncode:
                        raise RuntimeError(tr('Error de compilación.')+'\n'+result.stdout[-850:])
                progress(tr("Guardando el motor…"))
                ready=folder/'ready'
                ready.mkdir(mode=0o700)
                exe=ready/'wsmd'
                shutil.copyfile(build/'bin/wsmd',exe)
                exe.chmod(0o700)
                (ready/'SHA256SUMS').write_text(sha(exe)+'  wsmd\n')
                compatible(m)
                ready.rename(BIN.parent)
        verify_binary()
        return tr('Motor preparado e inactivo. Selecciona un parche.')


def active_engine(m):
    """Only call the local API after matching the listening process."""
    raw=m.run('pgrep','-u',str(os.getuid()),'-x','wsmd',ok=(0,1),timeout=3).strip()
    if not raw and not listeners():
        return 'off'
    if raw.isdecimal() and owner(int(raw)):
        proc=P('/proc')/raw
        if engine_file(proc):
            return identify(m,int(raw))
        if (m.binario and (proc/'exe').samefile(m.binario.with_name('wsmd'))
                and b'WSM_ROOT='+os.fsencode(m.root) in (proc/'environ').read_bytes().split(b'\0')):
            return 'original'
    return 'unknown'


def inspect_session(m):
    engine=active_engine(m)
    result=dict(history=history(),engine=engine,guest='unknown',built=None,backup=None,problem='',compatible=None)
    if engine=='unknown':
        return result
    m.check()
    if engine=='off':
        m.offline()
        result['guest']='off'
    elif stopped(m):
        result['guest']='off'
    else:
        data=m.api('vm/status')
        if (m.valid_reply(data) and data.get('state')=='ready' and type(data.get('pid')) is int
                and data['pid']>0 and data['pid']==m.active_pid()):
            result['guest']='ready'
    result['compatible']=m.source_revision(m.root)==REV[:12]
    if engine!='off':
        if engine in MODES:
            result['built']=True
        return result
    try:
        if os.path.lexists(BIN.parent):
            verify_binary()
            result['built']=True
        else:
            result['built']=False
        compatible(m)
        result['compatible']=True
        if result['built']:
            result['backup']=bool(m.list_backups()[0])
    except (OSError,ValueError,RuntimeError) as exc:
        result['problem']=str(exc)
    return result


def next_action(info,bits):
    if not info or info['engine']=='unknown':
        return 'refresh'
    if info['engine'] in LEGACY:
        return 'legacy' if info['guest']=='off' else 'overview'
    if info['engine'] in MODES:
        return {'off':'apps','ready':'test'}.get(info['guest'],'overview')
    if info['engine']=='original':
        return 'overview'
    if info['problem'] or info['guest']!='off' or info['compatible'] is not True:
        return 'refresh'
    if info['built'] is False:
        return 'prepare'
    if not info['backup']:
        return 'copies'
    return 'start' if bits in MODES else 'choose'


def trash_engine(m):
    from gi.repository import Gio
    with m.boot_lock():
        m.offline()
        require(active_engine(m)=='off', 'Puerto ocupado.')
        verify_binary()
        require(set(p.name for p in BIN.parent.iterdir())=={'wsmd','SHA256SUMS'}
                and not os.path.ismount(BIN.parent), 'Motor sin verificar.')
        require(Gio.File.new_for_path(str(BIN.parent)).trash(None), 'No se pudo mover el motor a la papelera.')
        return tr('Motor experimental enviado a la papelera.')


def record(m,bits,ok):
    require(bits in MODES and active_engine(m)==bits, 'No se confirma el servicio experimental.')
    # Separate private records. Never retain profile, path, screenshot or API output.
    require(HERE.resolve()==HERE and HERE.stat().st_uid==os.getuid() and not HERE.stat().st_mode & 0o077, 'La carpeta experimental debe ser privada.')
    with tempfile.NamedTemporaryFile(dir=HERE,delete=False) as f:
        f.write((bits+('+' if ok else '-')).encode())
    os.replace(f.name,HERE/('result-'+bits))


def history():
    values=[]
    for bits in MODES:
        try:
            path=HERE/('result-'+bits)
            if path.is_symlink() or not path.is_file() or path.stat().st_size!=len(bits)+1:
                continue
            data=path.read_bytes()
            if data in ((bits+'+').encode(),(bits+'-').encode()):
                values.append(describe(bits)+' · '+(tr('Funciona') if data.endswith(b'+') else tr('Con fallos')))
        except OSError:
            continue
    return '\n'.join(values) or tr('Sin pruebas registradas')

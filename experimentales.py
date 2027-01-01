"""One session only. Never replace the original daemon or start a guest."""
import hashlib, os, select, signal, subprocess, time
from pathlib import Path as P

import shutil, tempfile, zipfile
from idioma import tr
HERE = P.home()/'.local/share/wsm-experiments/f809034-lab06'
PREVIOUS = HERE.with_name('f809034-lab02')/'motor/wsmd'
LAB03 = HERE.with_name('f809034-lab03')/'motor/wsmd'
LAB04 = HERE.with_name('f809034-lab04')/'motor/wsmd'
LAB05 = HERE.with_name('f809034-lab05')/'motor/wsmd'
BIN = HERE/'motor/wsmd'
REV = 'f809034e9d3e8ba63b997b84457502886d0101b6'
KEYS = ('WSM_LAB_GEOMETRY', 'WSM_LAB_RFB', 'WSM_LAB_OVERLAP', 'WSM_LAB_WALLPAPER')
MODES = tuple(format(i,'04b') for i in range(1,16))
# Lab02 used two switches. Lab03 through Lab05 share bit patterns, not results.
# Keep the path and build identity when recognizing a previous service.
LEGACY = {bits:'Lab02' for bits in ('10','01','11')}
LEGACY.update({f'{name}:{i:03b}':name for name in ('Lab03','Lab04','Lab05') for i in range(1,8)})
ENGINES = MODES + tuple(LEGACY)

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
    executable=proc/'exe'
    # Match the actual executable path too. Two hard links can share an inode.
    path=P(os.readlink(executable))
    for binary in (BIN, LAB05, LAB04, LAB03, PREVIOUS):
        if path==binary and binary.is_file() and binary.resolve()==binary and executable.samefile(binary):
            return binary
    return None

def identify(m,pid):
    proc=P(f'/proc/{pid}')
    binary=engine_file(proc)
    require(binary and owner(pid), 'No se confirma el servicio experimental.')
    env=(proc/'environ').read_bytes().split(b'\0')
    require([v for v in env if v.startswith(b'WSM_ROOT=')]==[b'WSM_ROOT='+os.fsencode(m.root)], 'Otro perfil activo.')
    keys=KEYS if binary==BIN else KEYS[:2] if binary==PREVIOUS else KEYS[:3]
    values=[]
    for key in keys:
        prefix=(key+'=').encode()
        matches=[entry[len(prefix):] for entry in env if entry.startswith(prefix)]
        require(matches in ([b'0'],[b'1']), 'Sin parches confirmados.')
        values.append(matches[0].decode('ascii'))
    prefix={LAB03:'Lab03:', LAB04:'Lab04:', LAB05:'Lab05:'}.get(binary,'')
    engine=prefix+''.join(values)
    require(engine in ENGINES, 'Sin parches confirmados.')
    return engine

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

def flags(engine):
    return engine.rpartition(':')[2] if engine in ENGINES else ''

def describe(engine):
    labels=(tr('Geometría'),'RFB',tr('Ventanas duplicadas de Finder'),tr('Fondo'))
    prefix=LEGACY.get(engine,'Lab06')+' · ' if engine in ENGINES else ''
    return prefix+' + '.join(s for s,b in zip(labels,flags(engine)) if b=='1')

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
                hint=tr('En Resumen pulsa En ventana o Pantalla completa.') if bits[3]=='1' else tr('En Resumen pulsa Modo apps.')
                return tr('Motor experimental activo')+' · '+describe(bits)+'\n'+hint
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
PATCH = 'diff --git a/src/wsm-runtime/include/wsm/window_streamer.hpp b/src/wsm-runtime/include/wsm/window_streamer.hpp\nindex 862f3a5..e7a3285 100644\n--- a/src/wsm-runtime/include/wsm/window_streamer.hpp\n+++ b/src/wsm-runtime/include/wsm/window_streamer.hpp\n@@ -191,11 +191,25 @@ private:\n     std::atomic<bool> setup_unhandled_{false};\n     void vnc_loop();\n     void input_loop();\n-    void apply_window_list(const std::string& line);\n+    // WSM GNOME Manager Lab04. Finder selection is keyed by window, not by process.\n+    // These fields are guarded by mu_ and are never written to disk.\n+    struct FinderRequest {\n+        uint32_t target = 0, pid = 0;\n+        int64_t deadline = 0;\n+        std::set<uint32_t> members, visited;\n+    } finder_request_;\n+    uint32_t finder_selected_ = 0, finder_front_ = 0;\n+    int64_t finder_sample_ms_ = 0, finder_sent_ms_ = 0;\n+    static bool finder_main(const GuestWin& g);\n+    bool finder_guard(const GuestWin& g, bool select = false, bool pointer = false, int x = 0, int y = 0);\n+    bool finder_ready() const; // mu_ held\n+    void finder_sample(uint32_t pid);   // mu_ held, one step per confirmed change\n+    struct DisplaySample { int w = 0, h = 0, menu = 0, source = 0; };\n+    void apply_window_list(const std::string& line, uint32_t front_pid = 0, const DisplaySample* display = nullptr);\n     void sync_host_window(GuestWin& g);\n     void restack_host_windows();   // (mu_ held)\n     bool lookup(uint64_t host_id, GuestWin& out) const;\n-    bool focus_guest_window(const GuestWin& window, bool pointer_click = false, int x = 0, int y = 0);\n+    bool focus_guest_window(const GuestWin& window, bool pointer_click = false, int x = 0, int y = 0, bool select = false);\n     void queue_events(const std::string& events_json, bool urgent = true);\n public:\n     // Files dropped from File Explorer onto a Mac app\'s window open in that app. Files on a\n@@ -246,7 +260,20 @@ private:\n     std::atomic<bool> diag_wait_{false};\n public:\n     std::string latency_json() const {\n-        return "{\\"dump_ms\\":" + std::to_string(diag_dump_ms_.load()) + ",\\"input_to_frame_ms\\":" + std::to_string(diag_lat_ms_.load()) + ",\\"cycle_ms\\":" + std::to_string(diag_cycle_ms_.load()) + "}";\n+        std::string data = "{\\"dump_ms\\":" + std::to_string(diag_dump_ms_.load()) + ",\\"input_to_frame_ms\\":" + std::to_string(diag_lat_ms_.load()) + ",\\"cycle_ms\\":" + std::to_string(diag_cycle_ms_.load());\n+        // Bounded numeric diagnostics. Never hold both locks at once.\n+        {\n+            std::lock_guard<std::mutex> lk(mu_);\n+            if (running_.load() && watching_.load() && display_source_ >= 0)\n+                data += ",\\"lab_sw\\":" + std::to_string(screen_w_) + ",\\"lab_sh\\":" + std::to_string(screen_h_) +\n+                        ",\\"lab_source\\":" + std::to_string(display_source_) + ",\\"lab_changes\\":" + std::to_string(display_changes_);\n+        }\n+        if (running_.load() && watching_.load() && vnc_live_.load()) {\n+            std::lock_guard<std::mutex> lk(fb_mu_);\n+            data += ",\\"lab_fw\\":" + std::to_string(fb_w_) + ",\\"lab_fh\\":" + std::to_string(fb_h_) +\n+                    ",\\"lab_resizes\\":" + std::to_string(desktop_sizes_.load());\n+        }\n+        return data + "}";\n     }\n private:\n     mutable std::atomic<int64_t> last_activity_ms_{0};\n@@ -332,6 +359,9 @@ private:\n     std::atomic<uint32_t> suppressed_buttons_{0};\n     float wheel_remainder_ = 0; // host UI thread; retain precise touchpad deltas\n     float hwheel_remainder_ = 0;  // the same for sideways scrolling\n+    int display_source_ = -1;  // 0 AppKit, 1 CoreGraphics (mu_)\n+    uint64_t display_changes_ = 0;\n+    std::atomic<uint64_t> desktop_sizes_{0};\n     int screen_w_ = 1920, screen_h_ = 1080;               // runtime screen, points\n \n     struct Frame { int w = 0, h = 0; std::vector<uint8_t> px; };\n@@ -341,7 +371,7 @@ private:\n     // VNC framebuffer (BGRX) and the area changed since the capture loop last looked.\n     std::atomic<bool> vnc_live_{false};\n     uintptr_t vnc_sock_ = static_cast<uintptr_t>(~0ULL);\n-    std::mutex fb_mu_;\n+    mutable std::mutex fb_mu_;\n     // Writes to the VNC socket come from two threads (update requests, input pokes).\n     std::mutex vnc_write_mu_;\n     std::vector<uint8_t> fb_;\n@@ -356,6 +386,7 @@ private:\n     std::mutex in_mu_;\n     std::condition_variable in_cv_;\n     std::deque<std::string> in_q_;\n+    bool finder_wakeup_ = false;  // in_mu_, a hint to recheck, never an input event\n \n #ifdef _WIN32\n     void* watch_proc_ = nullptr;  // HANDLE of the ssh process\ndiff --git a/src/wsm-runtime/src/window_streamer.cpp b/src/wsm-runtime/src/window_streamer.cpp\nindex a8a9dea..18a1784 100644\n--- a/src/wsm-runtime/src/window_streamer.cpp\n+++ b/src/wsm-runtime/src/window_streamer.cpp\n@@ -100,9 +100,19 @@ int64_t now_ms() {\n         std::chrono::steady_clock::now().time_since_epoch()).count();\n }\n \n-// Runtime-side window reporter. Prints "S <w> <h>" once, then "W <list>" whenever the set of\n+// Runtime-side window reporter. Reports screen changes with "S <w> <h>", then "W <list>" whenever the set of\n // windows or their geometry changes ("K" as a keepalive otherwise). Entries are\n // wid|pid|layer|x|y|w|h|owner|bundle, separated by \';\'. Runs until the SSH session closes.\n+// Only an explicit opt-in in the experimental daemon enables each trial.\n+bool experiment_enabled(const char* name) {\n+#ifdef __linux__\n+    const char* value = std::getenv(name);\n+    return value && std::strcmp(value, "1") == 0;\n+#else\n+    return false;\n+#endif\n+}\n+\n const char* kWindowScript = R"JXA(\n ObjC.import(\'CoreGraphics\'); ObjC.import(\'AppKit\');\n // Declared as returning an object, so the list can be released below: JXA never does, and the\n@@ -110,26 +120,76 @@ ObjC.import(\'CoreGraphics\'); ObjC.import(\'AppKit\');\n ObjC.bindFunction(\'CGWindowListCopyWindowInfo\', [\'id\', [\'unsigned int\', \'unsigned int\']]);\n var so = $.NSFileHandle.fileHandleWithStandardOutput;\n function out(s) { so.writeData($(s + "\\n").dataUsingEncoding($.NSUTF8StringEncoding)); }\n-// The runtime\'s desktop is one flat colour. Nothing else is ever shown, and the host turns\n-// that colour transparent where it shows through a window\'s rounded corners.\n-try {\n-  var dir = "/Users/wsm/Library/Application Support/WSM", png = dir + "/backdrop.png";\n-  var fm = $.NSFileManager.defaultManager;\n-  fm.createDirectoryAtPathWithIntermediateDirectoriesAttributesError(dir, true, $(), null);\n-  if (!fm.fileExistsAtPath(png)) {\n-    var rep = $.NSBitmapImageRep.alloc.initWithBitmapDataPlanesPixelsWidePixelsHighBitsPerSampleSamplesPerPixelHasAlphaIsPlanarColorSpaceNameBytesPerRowBitsPerPixel(\n-      null, 8, 8, 8, 3, false, false, "NSDeviceRGBColorSpace", 0, 0);\n-    var c = $.NSColor.colorWithDeviceRedGreenBlueAlpha(18/255, 20/255, 22/255, 1);\n-    for (var y = 0; y < 8; y++) for (var x = 0; x < 8; x++) rep.setColorAtXY(c, x, y);\n-    rep.representationUsingTypeProperties(4 /* PNG */, $()).writeToFileAtomically(png, true);\n-  }\n-  var u = $.NSURL.fileURLWithPath(png), ws = $.NSWorkspace.sharedWorkspace, sc = $.NSScreen.mainScreen;\n-  var cur = ws.desktopImageURLForScreen(sc);\n-  if (!cur || cur.isNil() || ObjC.unwrap(cur.path) != png) ws.setDesktopImageURLForScreenOptionsError(u, sc, $(), null);\n-} catch (e) {}\n-var f = $.NSScreen.mainScreen.frame, vf = $.NSScreen.mainScreen.visibleFrame;\n-var mh = Math.round(f.size.height - (vf.origin.y + vf.size.height));\n-out("S " + Math.round(f.size.width) + " " + Math.round(f.size.height) + (mh >= 18 && mh <= 44 ? " " + mh : ""));\n+// Lab06: leave wallpaper selection to macOS, including in apps mode.\n+// Changing the image in apps mode would also replace it on the next desktop.\n+if (typeof wsmKeepWallpaper === "undefined" || !wsmKeepWallpaper) {\n+  try {\n+    var dir = "/Users/wsm/Library/Application Support/WSM", png = dir + "/backdrop.png";\n+    var fm = $.NSFileManager.defaultManager;\n+    fm.createDirectoryAtPathWithIntermediateDirectoriesAttributesError(dir, true, $(), null);\n+    if (!fm.fileExistsAtPath(png)) {\n+      var rep = $.NSBitmapImageRep.alloc.initWithBitmapDataPlanesPixelsWidePixelsHighBitsPerSampleSamplesPerPixelHasAlphaIsPlanarColorSpaceNameBytesPerRowBitsPerPixel(\n+        null, 8, 8, 8, 3, false, false, "NSDeviceRGBColorSpace", 0, 0);\n+      var c = $.NSColor.colorWithDeviceRedGreenBlueAlpha(18/255, 20/255, 22/255, 1);\n+      for (var y = 0; y < 8; y++) for (var x = 0; x < 8; x++) rep.setColorAtXY(c, x, y);\n+      rep.representationUsingTypeProperties(4 /* PNG */, $()).writeToFileAtomically(png, true);\n+    }\n+    var u = $.NSURL.fileURLWithPath(png), ws = $.NSWorkspace.sharedWorkspace, sc = $.NSScreen.mainScreen;\n+    var cur = ws.desktopImageURLForScreen(sc);\n+    if (!cur || cur.isNil() || ObjC.unwrap(cur.path) != png) ws.setDesktopImageURLForScreenOptionsError(u, sc, $(), null);\n+  } catch (e) {}\n+}\n+// Lab05: use the same global coordinate space as CGWindowListCopyWindowInfo.\n+// A change of logical size need not change the VNC framebuffer at all.\n+var liveSize = typeof wsmRefreshSize !== "undefined" && wsmRefreshSize;\n+var f, mh = 0, sizeSource = -1;\n+function validFrame(rect) {\n+  if (!rect || !rect.size) return false;\n+  var w = rect.size.width, h = rect.size.height;\n+  return typeof w === "number" && typeof h === "number" &&\n+         w >= 2 && w <= 32768 && h >= 2 && h <= 32768;\n+}\n+function readDisplay() {\n+  var bounds = null, source = 0, menu = 0, screen, appFrame;\n+  try {\n+    var id = $.CGMainDisplayID();\n+    var rect = id ? $.CGDisplayBounds(id) : null;\n+    if (validFrame(rect) && rect.origin.x === 0 && rect.origin.y === 0) {\n+      bounds = rect; source = 1;\n+    }\n+  } catch (e) {}\n+  // Do not jump back to a possibly stale AppKit value during a mode switch.\n+  if (!bounds && sizeSource === 1) return;\n+  try { screen = $.NSScreen.screens.objectAtIndex(0); }\n+  catch (e) { try { screen = $.NSScreen.mainScreen; } catch (ignored) {} }\n+  try { appFrame = screen.frame; } catch (e) {}\n+  if (!bounds && validFrame(appFrame)) bounds = appFrame;\n+  if (!bounds) return;\n+  var width = Math.round(bounds.size.width), height = Math.round(bounds.size.height);\n+  // visibleFrame can lag or be unavailable. Never let it block the new size.\n+  try {\n+    if (validFrame(appFrame) && Math.round(appFrame.size.width) === width &&\n+        Math.round(appFrame.size.height) === height) {\n+      var visible = screen.visibleFrame;\n+      var top = Math.round(height - visible.origin.y - visible.size.height);\n+      if (top >= 18 && top <= 44) menu = top;\n+    }\n+  } catch (e) {}\n+  if (f && width === f.size.width && height === f.size.height && mh === menu && sizeSource === source) return;\n+  f = {size:{width:width, height:height}};\n+  mh = menu; sizeSource = source;\n+  out("S " + width + " " + height + " " + menu + " " + source);\n+  last = null; // publish a matching window list even when the bounds are unchanged\n+}\n+if (liveSize) {\n+  readDisplay();\n+  if (!f) throw new Error("Display bounds unavailable");\n+} else {\n+  f = $.NSScreen.mainScreen.frame;\n+  var vf = $.NSScreen.mainScreen.visibleFrame;\n+  mh = Math.round(f.size.height - (vf.origin.y + vf.size.height));\n+  out("S " + Math.round(f.size.width) + " " + Math.round(f.size.height) + (mh >= 18 && mh <= 44 ? " " + mh : ""));\n+}\n var skip = {"Window Server":1,"Dock":1,"SystemUIServer":1,"Control Center":1,"Spotlight":1,\n   "Notification Center":1,"NotificationCenter":1,"WindowManager":1,"Wallpaper":1,"loginwindow":1,\n   "TextInputMenuAgent":1,"TextInputSwitcher":1,"universalAccessAuthWarn":1,"CursorUIViewService":1,\n@@ -158,6 +218,7 @@ while (true) {\n         out("C " + ObjC.unwrap(t.dataUsingEncoding($.NSUTF8StringEncoding).base64EncodedStringWithOptions(0)));\n     }\n   }\n+  if (liveSize && iter > 0 && iter % 4 === 0) readDisplay();\n   var info = $.CGWindowListCopyWindowInfo(1 | 16, 0), l = [];\n   if (info && !info.isNil()) { l = ObjC.deepUnwrap(info) || []; info.release; }\n   var r = [], setup = false;\n@@ -178,12 +239,26 @@ while (true) {\n             Math.round(b.Width), Math.round(b.Height), o.replace(/[|;]/g, " "), bundle].join("|"));\n   }\n   if (setup !== lastSetup) { out("A " + (setup ? "1" : "0")); lastSetup = setup; }\n+  // Lab04: report the foreground Finder process for this list only.\n+  if (typeof wsmFinderFocus !== "undefined" && wsmFinderFocus) {\n+    var fp = 0;\n+    try {\n+      var front = $.NSWorkspace.sharedWorkspace.frontmostApplication;\n+      if (front && !front.isNil() && ObjC.unwrap(front.bundleIdentifier) === "com.apple.finder")\n+        fp = Number(front.processIdentifier);\n+    } catch (e) {}\n+    out("F " + (fp > 0 && isFinite(fp) ? fp : 0));\n+  }\n   var s = r.join(";");\n   if (s != last || ++n % 80 == 0) { out("W " + s); last = s; } else out("K");\n   // CGWindowListCopyWindowInfo\'s arrays are never freed in JXA (~3.5 MB a minute, #219): hand over to\n   // a fresh reporter every 10 minutes. WSM starts the next one without dropping any window.\n   if (++iter >= 12000) { out("R"); break; }\n-  delay(0.05);\n+  if (liveSize || (typeof wsmFinderFocus !== "undefined" && wsmFinderFocus)) {\n+    // Process display and application notifications between samples.\n+    try { $.NSRunLoop.currentRunLoop.runUntilDate($.NSDate.dateWithTimeIntervalSinceNow(0.05)); }\n+    catch (e) { delay(0.05); }\n+  } else delay(0.05);\n }\n )JXA";\n \n@@ -963,6 +1038,12 @@ void WindowStreamer::prewarm_apps() {\n void WindowStreamer::start() {\n     if (running_.exchange(true)) return;\n     stopping_.store(false);\n+    {\n+        std::lock_guard<std::mutex> lk(mu_);\n+        display_source_ = -1;\n+        display_changes_ = 0;\n+        desktop_sizes_ = 0;\n+    }\n     // Never the throwing overload: with cache (or cache\\tmp) a junction to a drive that is gone it\n     // threw, and wsmd ended at every start before it could say why (#148).\n     std::error_code dir_ec;\n@@ -1014,7 +1095,11 @@ std::string WindowStreamer::debug_json() const {\n     o << "[";\n     bool first = true;\n     for (auto& [wid, g] : wins_) {\n-        o << (first ? "" : ",") << "{\\"wid\\":" << wid << ",\\"pid\\":" << g.pid << ",\\"layer\\":" << g.layer << ",\\"z\\":" << g.z\n+        o << (first ? "" : ",") << "{\\"wid\\":" << wid << ",\\"pid\\":" << g.pid << ",\\"layer\\":" << g.layer << ",\\"z\\":" << g.z;\n+        if (experiment_enabled("WSM_LAB_OVERLAP") && finder_main(g))\n+            o << ",\\"finder_focus\\":" << ((finder_selected_ == wid ? 1 : 0) |\n+                 (finder_front_ == wid && now_ms() - finder_sample_ms_ <= 500 ? 2 : 0));\n+        o\n           << ",\\"x\\":" << g.x << ",\\"y\\":" << g.y << ",\\"w\\":" << g.w << ",\\"h\\":" << g.h << ",\\"missing\\":" << g.missing << ",\\"covered\\":" << g.covered_rects\n           << ",\\"menu\\":" << (g.menubar_child ? 1 : 0) << ",\\"trim\\":" << g.trim_l << ",\\"bundle\\":\\"" << g.bundle << "\\",\\"identity_sent\\":" << (g.created ? "true" : "false") << "}";\n         first = false;\n@@ -1119,10 +1204,22 @@ void WindowStreamer::watch_loop() {\n #else\n         const Child p = spawn_guest(reporter, watch_);\n         if (!p) { sleep_ms(running_.load() ? 2000 : 0); continue; }\n-        p->write(kWindowScript, std::strlen(kWindowScript));\n+        std::string flags;\n+        if (experiment_enabled("WSM_LAB_GEOMETRY")) flags += "var wsmRefreshSize = true;\\n";\n+        if (experiment_enabled("WSM_LAB_OVERLAP")) flags += "var wsmFinderFocus = true;\\n";\n+        if (experiment_enabled("WSM_LAB_WALLPAPER")) flags += "var wsmKeepWallpaper = true;\\n";\n+        if (!flags.empty()) {\n+            const std::string script = flags + kWindowScript;\n+            p->write(script.data(), script.size());\n+        } else {\n+            p->write(kWindowScript, std::strlen(kWindowScript));\n+        }\n         p->close_stdin();\n #endif\n \n+        uint32_t front_pid = 0;\n+        const bool live_size = experiment_enabled("WSM_LAB_GEOMETRY");\n+        DisplaySample pending;\n         std::string acc, last_list;\n         bool handover = false;   // the reporter asked to be replaced ("R"): keep the windows\n         char buf[8192];\n@@ -1164,12 +1261,19 @@ void WindowStreamer::watch_loop() {\n                 if (line == "K" || line.rfind("W ", 0) == 0) received_output = true;\n                 if (line == "R") { handover = true; continue; }\n                 if (line.rfind("S ", 0) == 0) {\n-                    int w = 0, h = 0, mh = 0;\n-                    const int got = std::sscanf(line.c_str() + 2, "%d %d %d", &w, &h, &mh);\n-                    if (got >= 2 && w > 0 && h > 0) {\n+                    DisplaySample sample;\n+                    std::istringstream input(line.substr(2));\n+                    if (!(input >> sample.w >> sample.h) || sample.w < 2 || sample.h < 2 ||\n+                        sample.w > 32768 || sample.h > 32768) continue;\n+                    if (!(input >> sample.menu) || sample.menu < 18 || sample.menu > 44) sample.menu = 0;\n+                    if (!(input >> sample.source) || sample.source != 1) sample.source = 0;\n+                    if (live_size) {\n+                        pending = sample; // pair the new size with the next W or K\n+                    } else {\n                         std::lock_guard<std::mutex> lk(mu_);\n-                        screen_w_ = w; screen_h_ = h;\n-                        if (got >= 3 && mh >= 18 && mh <= 44) { reported_menubar_h_ = mh; menubar_h_ = mh; }\n+                        screen_w_ = sample.w; screen_h_ = sample.h;\n+                        display_source_ = 0;\n+                        if (sample.menu) reported_menubar_h_ = menubar_h_ = sample.menu;\n                     }\n                     if (!watching_.exchange(true)) {\n                         background([this] {\n@@ -1220,13 +1324,19 @@ void WindowStreamer::watch_loop() {\n                     if (!setup_active_.exchange(true)) apply_window_list(kDisconnected);\n                 } else if (line == "A 0") {\n                     setup_detection_known_.store(true);\n-                    if (setup_active_.exchange(false) && !last_list.empty()) apply_window_list(last_list);\n-                } else if (line.rfind("W", 0) == 0) {\n-                    last_list = line.size() > 2 ? line.substr(2) : std::string();\n-                    if (!setup_active_ || setup_unhandled_) apply_window_list(last_list);\n-                } else if (line == "K") {\n-                    // Unchanged: apply it again so windows missing from it finish closing.\n-                    if (!setup_active_ || setup_unhandled_) apply_window_list(last_list);\n+                    if (setup_active_.exchange(false) && !last_list.empty() && !pending.w) apply_window_list(last_list);\n+                } else if (line.rfind("F ", 0) == 0) {\n+                    front_pid = 0;\n+                    if (line.size() > 2 && line.size() <= 11 &&\n+                        line.find_first_not_of("0123456789", 2) == std::string::npos)\n+                        front_pid = static_cast<uint32_t>(std::stoul(line.substr(2)));\n+                } else if (line.rfind("W", 0) == 0 || line == "K") {\n+                    if (line != "K") last_list = line.size() > 2 ? line.substr(2) : std::string();\n+                    if (!setup_active_ || setup_unhandled_) {\n+                        apply_window_list(last_list, front_pid, pending.w ? &pending : nullptr);\n+                        pending = {};\n+                    }\n+                    front_pid = 0;\n                 }\n             }\n         }\n@@ -1363,7 +1473,7 @@ void WindowStreamer::post_setup_cleanup() {\n     std::ofstream(cfg + "compact-pending") << "after setup\\n";\n }\n \n-void WindowStreamer::apply_window_list(const std::string& list) {\n+void WindowStreamer::apply_window_list(const std::string& list, uint32_t front_pid, const DisplaySample* display) {\n #ifndef _WIN32\n     // Every window goes: no release of what is held will reach WSM any more.\n     if (list == kDisconnected) release_held_input(true);\n@@ -1401,6 +1511,22 @@ void WindowStreamer::apply_window_list(const std::string& list) {\n \n     std::vector<uint32_t> gone;\n     std::lock_guard<std::mutex> lk(mu_);\n+    if (display) {\n+        if (screen_w_ != display->w || screen_h_ != display->h) {\n+            if (display_source_ >= 0) ++display_changes_;\n+            stack_changed_ms_.store(now_ms());\n+            finder_request_ = {};\n+        }\n+        screen_w_ = display->w; screen_h_ = display->h;\n+        display_source_ = display->source;\n+        reported_menubar_h_ = display->menu;\n+        if (display->menu) menubar_h_ = display->menu;\n+    }\n+    if (list == kDisconnected && !watching_.load()) display_source_ = -1;\n+    if (whole_desktop() || list == kDisconnected) {\n+        finder_request_ = {};\n+        finder_front_ = finder_selected_ = 0;\n+    }\n     if (whole_desktop()) {\n         desktop_apps_.clear();\n         for (const auto& [wid, g] : seen)\n@@ -1545,6 +1671,7 @@ void WindowStreamer::apply_window_list(const std::string& list) {\n #ifndef _WIN32\n     release_after_focus_gone();\n #endif\n+    if (!disconnected && experiment_enabled("WSM_LAB_OVERLAP")) finder_sample(front_pid);\n     if (!disconnected) restack_host_windows();\n     if (!disconnected) leave_native_fullscreen();\n }\n@@ -1671,8 +1798,96 @@ bool WindowStreamer::lookup(uint64_t host_id, GuestWin& out) const {\n     return true;\n }\n \n-bool WindowStreamer::focus_guest_window(const GuestWin& g, bool pointer_click, int x, int y) {\n+// Lab04 uses only the existing observer and QMP input path. Never replay a\n+// withheld click, never send a window-changing shortcut on hover or focus alone.\n+bool WindowStreamer::finder_main(const GuestWin& w) {\n+    return w.pid && w.bundle == "com.apple.finder" && w.layer == 0 &&\n+           !w.menubar_child && !w.toolbar_popup && !w.popup_parent &&\n+           !w.popup_stays && !w.lights_unchecked;\n+}\n+\n+bool WindowStreamer::finder_guard(const GuestWin& g, bool select, bool pointer, int x, int y) {\n+    if (!experiment_enabled("WSM_LAB_OVERLAP") || !finder_main(g) || whole_desktop()) return false;\n+    std::lock_guard<std::mutex> lk(mu_);\n+    auto it = wins_.find(g.wid);\n+    if (it == wins_.end() || it->second.pid != g.pid || it->second.missing) return true;\n+    const auto& target = it->second;\n+    if (select) finder_selected_ = target.wid;\n+    const auto now = now_ms();\n+    auto& req = finder_request_;\n+    if (req.target && now > req.deadline) req = {};\n+    if (req.target) {\n+        if (select && req.target != target.wid) req = {};\n+        return true;\n+    }\n+    bool behind = false, covered = false;\n+    std::set<uint32_t> ids;\n+    for (const auto& [id, w] : wins_) {\n+        if (w.pid != target.pid || !finder_main(w) || w.missing) continue;\n+        ids.insert(id);\n+        if (w.z <= target.z) continue;\n+        behind = true;\n+        if (x >= w.x && y >= w.y && x < w.x + w.w && y < w.y + w.h) covered = true;\n+    }\n+    if (ids.size() < 2) return false;\n+    if (now - finder_sample_ms_ > 500) return true;\n+    if (!pointer) return finder_front_ != target.wid;\n+    if (!behind) return false;\n+    // A genuinely exposed point can be clicked normally. The standard\n+    // title-bar helper must not raise by PID for a point behind a sibling.\n+    if (!covered) return false;\n+    if (select && finder_front_ && ids.count(finder_front_) && ids.size() <= 8 &&\n+        now - finder_sent_ms_ >= 250 && !resize_window_ && !place_busy_) {\n+        req = {target.wid, target.pid, now + 1600, std::move(ids), {}};\n+    }\n+    return true;\n+}\n+\n+void WindowStreamer::finder_sample(uint32_t pid) {\n+    const auto now = now_ms();\n+    finder_sample_ms_ = now;\n+    if (!wins_.count(finder_selected_)) finder_selected_ = 0;\n+    const GuestWin* top = nullptr;\n+    bool popup = false;\n+    std::set<uint32_t> ids;\n+    for (const auto& [id, w] : wins_) {\n+        if (id == kMenuBarWid || w.missing) continue;\n+        if (!top || w.z > top->z) top = &w;\n+        if (w.pid == pid && finder_main(w)) ids.insert(id);\n+        else if (w.pid == pid || w.menubar_child) popup = true;\n+    }\n+    finder_front_ = top && !popup && top->pid == pid && finder_main(*top) ? top->wid : 0;\n+    auto& req = finder_request_;\n+    if (!req.target) return;\n+    if (now > req.deadline || !running_.load() || !watching_.load() || whole_desktop() ||\n+        !finder_front_ || pid != req.pid || ids != req.members || resize_window_ || place_busy_ ||\n+        focused_host_id_.load() != (kIdBase | req.target) || finder_front_ == req.target) {\n+        req = {};\n+        return;\n+    }\n+    if (!finder_ready()) return;\n+    // Do not put an unconditional shortcut behind a slow QMP command.\n+    std::lock_guard<std::mutex> input(in_mu_);\n+    finder_wakeup_ = true;\n+    in_cv_.notify_one();\n+}\n+\n+bool WindowStreamer::finder_ready() const {\n+    const auto now = now_ms();\n+    const auto& req = finder_request_;\n+    // Recheck the latest observation on the sending thread. A repeated list\n+    // is not an acknowledgement and must never cause another shortcut.\n+    return req.target && running_.load() && watching_.load() && !whole_desktop() &&\n+           !resize_window_ && !place_busy_ && now <= req.deadline &&\n+           now - finder_sample_ms_ <= 200 && now - stack_changed_ms_.load() >= 75 &&\n+           focused_host_id_.load() == (kIdBase | req.target) && finder_front_ &&\n+           finder_front_ != req.target && !req.visited.count(finder_front_) &&\n+           now - finder_sent_ms_ >= 160;\n+}\n+\n+bool WindowStreamer::focus_guest_window(const GuestWin& g, bool pointer_click, int x, int y, bool select) {\n     if (!app_layer(g.layer) || g.wid == kDesktopWid) return true;\n+    if (finder_guard(g, select, pointer_click, x, y)) return false;\n     std::vector<FocusBounds> windows; int sw = 0, sh = 0;\n     {\n         std::lock_guard<std::mutex> lock(mu_);\n@@ -1682,7 +1897,8 @@ bool WindowStreamer::focus_guest_window(const GuestWin& g, bool pointer_click, i\n     if (pointer_click && !guest_point_covered(x, y, g.z, windows)) return true;\n     if (!pointer_click && std::none_of(windows.begin(), windows.end(), [&](const auto& w){return w.z > g.z;})) return true;\n     const auto now = now_ms();\n-    if (last_raise_pid_.load() == g.pid && now - last_raise_ms_.load() < 300) return true;\n+    if (last_raise_pid_.load() == g.pid && now - last_raise_ms_.load() < 300)\n+        return !(experiment_enabled("WSM_LAB_OVERLAP") && finder_main(g));\n     if (auto point = visible_title_point({g.x,g.y,g.w,g.h,g.z}, windows, sw, sh)) {\n         // This activates the real guest window in HID order before the actual\n         // click, rather than waiting behind a potentially slow SSH/open call.\n@@ -1777,6 +1993,7 @@ void WindowStreamer::vnc_loop() {\n         ok = ok && sock_write(s, setfmt, sizeof(setfmt));\n         const uint8_t setenc[12] = {2, 0, 0, 2, 0, 0, 0, 0 /*raw*/, 0xFF, 0xFF, 0xFF, 0x21 /*DesktopSize*/};\n         ok = ok && sock_write(s, setenc, sizeof(setenc));\n+        const bool full_after_resize = experiment_enabled("WSM_LAB_RFB");\n         auto request = [&](bool incremental) {\n             uint8_t r[10] = {3, static_cast<uint8_t>(incremental ? 1 : 0), 0, 0, 0, 0,\n                              static_cast<uint8_t>(w >> 8), static_cast<uint8_t>(w), static_cast<uint8_t>(h >> 8), static_cast<uint8_t>(h)};\n@@ -1803,6 +2020,7 @@ void WindowStreamer::vnc_loop() {\n             if (type == 0) {                                   // FramebufferUpdate\n                 if (!sock_read(s, b, 3)) break;\n                 int n = be16(b + 1);\n+                bool resized = false;\n                 int dx0 = INT_MAX, dy0 = INT_MAX, dx1 = 0, dy1 = 0;\n                 for (int i = 0; i < n && ok; ++i) {\n                     if (!sock_read(s, b, 12)) { ok = false; break; }\n@@ -1824,8 +2042,10 @@ void WindowStreamer::vnc_loop() {\n                         dx0 = std::min(dx0, rx); dy0 = std::min(dy0, ry);\n                         dx1 = std::max(dx1, rx + rw); dy1 = std::max(dy1, ry + rh);\n                     } else if (enc == -223) {                  // DesktopSize: the screen was resized\n+                        resized = true;\n                         w = rw; h = rh;\n                         std::lock_guard<std::mutex> lk(fb_mu_);\n+                        ++desktop_sizes_;\n                         fb_w_ = w; fb_h_ = h;\n                         fb_.assign(static_cast<size_t>(w) * h * 4, 0);\n                         dx0 = 0; dy0 = 0; dx1 = w; dy1 = h;\n@@ -1839,7 +2059,8 @@ void WindowStreamer::vnc_loop() {\n                 }\n                 cap_kick_.store(true);\n                 cap_cv_.notify_one();\n-                ok = request(true);\n+                // DesktopSize discarded the old pixels. Resynchronise once at the new size.\n+                ok = request(!(full_after_resize && resized));\n             } else if (type == 1) {                            // SetColourMapEntries (unused)\n                 if (!sock_read(s, b, 5)) break;\n                 std::vector<uint8_t> skip(static_cast<size_t>(be16(b + 3)) * 6);\n@@ -1871,6 +2092,7 @@ void WindowStreamer::vnc_loop() {\n \n void WindowStreamer::capture_loop() {\n     raise_thread_priority();\n+    const bool finder_overlap = experiment_enabled("WSM_LAB_OVERLAP");\n     std::vector<uint8_t> shot, crop;                 // shot: screendump pixels (RGB)\n     uint64_t shot_seq = 0;                           // the dump_loop frame in `shot`\n     std::map<uint32_t, std::vector<uint8_t>> prev;   // last presented pixels per window\n@@ -1887,12 +2109,17 @@ void WindowStreamer::capture_loop() {\n     int64_t seen_stack_change = 0;\n     std::set<uint32_t> redo;                          // shown while unsettled: render again once settled\n     int64_t last_full = 0;\n+    std::tuple<int, int, int, int> last_mapping{};\n+    const bool live_size = experiment_enabled("WSM_LAB_GEOMETRY");\n     while (running_.load()) {\n+        int sw, sh, reported_mh, mb_x0, mb_x1, mb_h;\n         std::vector<GuestWin> list;\n         uint64_t resizing = 0;\n         std::set<uint32_t> full;   // in Windows fullscreen: square corners\n         {\n             std::lock_guard<std::mutex> lk(mu_);\n+            sw = screen_w_; sh = screen_h_; reported_mh = reported_menubar_h_;\n+            mb_x0 = menubar_x0_; mb_x1 = menubar_x1_; mb_h = menubar_h_;\n             for (auto& [wid, g] : wins_) list.push_back(g);\n             resizing = resize_window_;\n             for (auto& [wid, saved] : host_fullscreen_) full.insert(wid);\n@@ -1975,8 +2202,14 @@ void WindowStreamer::capture_loop() {\n             dx0 = 0; dy0 = 0; dx1 = fw; dy1 = fh;\n         }\n \n-        int sw, sh, reported_mh = 0, mb_x0 = 0, mb_x1 = 0, mb_h = 0;\n-        { std::lock_guard<std::mutex> lk(mu_); sw = screen_w_; sh = screen_h_; reported_mh = reported_menubar_h_; mb_x0 = menubar_x0_; mb_x1 = menubar_x1_; mb_h = menubar_h_; }\n+        const auto mapping = std::make_tuple(sw, sh, fw, fh);\n+        if (live_size && mapping != last_mapping) {\n+            // Previous pixels, including covered areas, refer to a different\n+            // crop even if two windows happen to have the same byte count.\n+            prev.clear(); prev_geom.clear(); clean.clear(); pending_clean.clear(); redo.clear();\n+            dx0 = 0; dy0 = 0; dx1 = fw; dy1 = fh;\n+            last_mapping = mapping;\n+        }\n         double sx = static_cast<double>(fw) / sw, sy = static_cast<double>(fh) / sh;\n         compositor_.set_frame_density(static_cast<float>(sx));\n         if (dy0 < static_cast<int>(48 * sy) && fw > 200 && fh > 100) {\n@@ -2054,7 +2287,11 @@ void WindowStreamer::capture_loop() {\n                 // around them, e.g. Safari\'s address bar above its Favorites dropdown.\n                 // Except menus opened from WSM\'s menu bar: on Windows they hang from the bar, so\n                 // their pixels inside the app\'s window would show as a second copy of the menu.\n-                if (w2.pid == g.pid && !w2.menubar_child) {\n+                // Two Finder document windows can be moved apart on the host while\n+                // still overlapping in macOS. Mask the upper one (including its shadow)\n+                // in the lower crop, like any other independent host window.\n+                const bool independent = finder_overlap && finder_main(g) && finder_main(w2);\n+                if (w2.pid == g.pid && !w2.menubar_child && !independent) {\n                     int ox0 = static_cast<int>(w2.x * sx) - px, oy0 = static_cast<int>(w2.y * sy) - py;\n                     int ox1 = static_cast<int>((w2.x + w2.w) * sx) - px, oy1 = static_cast<int>((w2.y + w2.h) * sy) - py;\n                     ox0 = std::max(ox0, 0); oy0 = std::max(oy0, 0); ox1 = std::min(ox1, pw); oy1 = std::min(oy1, ph);\n@@ -2470,12 +2707,43 @@ void WindowStreamer::input_loop() {\n #endif\n     while (running_.load()) {\n         std::deque<std::string> batch;\n+        bool check_finder = false;\n+        uint32_t cycle_from = 0;\n         {\n             std::unique_lock<std::mutex> lk(in_mu_);\n-            in_cv_.wait_for(lk, std::chrono::milliseconds(200), [&] { return !in_q_.empty() || !running_.load(); });\n+            in_cv_.wait_for(lk, std::chrono::milliseconds(200), [&] { return finder_wakeup_ || !in_q_.empty() || !running_.load(); });\n             batch.swap(in_q_);\n+            check_finder = finder_wakeup_;\n+            finder_wakeup_ = false;\n+        }\n+#ifndef _WIN32\n+        if (batch.empty() && check_finder && held_keys.empty() && !button_held) {\n+            std::lock_guard<std::mutex> lock(mu_);\n+            if (!finder_ready()) continue;\n+            std::lock_guard<std::mutex> held(held_mu_);\n+            if (!held_keys_.empty() || !host_keys_.empty() || held_buttons_ || (host_buttons_ & ~1u)) {\n+                finder_request_ = {};\n+                continue;\n+            }\n+            if (host_buttons_) continue;  // Wait for the suppressed left button to go up.\n+            cycle_from = finder_front_;\n+            finder_request_.visited.insert(cycle_from);\n+            finder_sent_ms_ = now_ms();\n+            last_raise_ms_.store(finder_sent_ms_);\n+            last_raise_pid_.store(0);\n+            last_activity_ms_ = finder_sent_ms_;\n+            last_input_ms_ = finder_sent_ms_;\n+            last_press_ms_ = finder_sent_ms_;\n+            // One contiguous pair per key, no modifier held across observations.\n+            batch = {\n+                R"(E{"type":"key","data":{"down":true,"key":{"type":"qcode","data":"meta_l"}}})",\n+                R"(E{"type":"key","data":{"down":true,"key":{"type":"qcode","data":"grave_accent"}}})",\n+                R"(E{"type":"key","data":{"down":false,"key":{"type":"qcode","data":"grave_accent"}}})",\n+                R"(E{"type":"key","data":{"down":false,"key":{"type":"qcode","data":"meta_l"}}})"};\n         }\n+#endif\n         if (batch.empty()) continue;\n+        bool cycle_ok = true;\n         for (const auto& events : synchronized_input_batches(batch)) {\n             const auto delay = cadence.wait_ms(events, now_ms());\n             if (delay > 0) {\n@@ -2497,8 +2765,22 @@ void WindowStreamer::input_loop() {\n             // dropped: it used to be (break), together with the key releases queued in it, so\n             // letters went missing and keys stayed down in macOS ("the keyboard is stuck").\n             const std::string cmd = "{\\"execute\\":\\"input-send-event\\",\\"arguments\\":{\\"events\\":[" + events + "]}}";\n-            bool delivered = qmp.execute(cmd, resp, 3000);\n-            for (int retry = 0; !delivered && retry < 2 && running_.load(); ++retry) {\n+            const bool cycle_down = cycle_from && events.find("\\"down\\":true") != std::string::npos;\n+            if (cycle_down) {\n+                std::lock_guard<std::mutex> lock(mu_);\n+                const auto& req = finder_request_;\n+                const auto now = now_ms();\n+                if (!cycle_ok || !req.target || now > req.deadline || now - finder_sample_ms_ > 200 ||\n+                    !running_.load() || !watching_.load() || whole_desktop() || finder_front_ != cycle_from ||\n+                    focused_host_id_.load() != (kIdBase | req.target)) {\n+                    cycle_ok = false;\n+                    held_keys.erase(key);\n+                    continue;\n+                }\n+            } else if (cycle_from && !held_keys.count(key)) continue;\n+            bool delivered = qmp.execute(cmd, resp, cycle_down ? 250 : 3000);\n+            if (cycle_down && !delivered) cycle_ok = false;\n+            for (int retry = 0; !cycle_down && !delivered && retry < 2 && running_.load(); ++retry) {\n                 sleep_ms(50);\n                 delivered = qmp.execute(cmd, resp, 3000);\n             }\n@@ -2567,7 +2849,7 @@ bool WindowStreamer::on_mouse_button(const proto::InputMouseButtonEvent& ev) {\n         if (menubar_x1_ > menubar_x0_) gx = std::min(gx, menubar_x1_);\n     }\n     if (ev.pressed) suppressed_buttons_.fetch_and(~bit);   // of a press whose release never came\n-    if (ev.pressed && !focus_guest_window(g, true, gx, g.y + ev.y)) {\n+    if (ev.pressed && !focus_guest_window(g, true, gx, g.y + ev.y, ev.button == 0 && !ev.modifiers)) {\n         suppressed_buttons_.fetch_or(bit); return true;\n     }\n     if (ev.pressed && ev.button == 0 && app_layer(g.layer) && ev.x >= 0 && ev.x < 90 && ev.y >= 0 && ev.y < 44) {\n@@ -2670,6 +2952,11 @@ void WindowStreamer::on_focus_lost() {\n     // this): hide the hover bar immediately and dismiss any open macOS dropdown menu so it\n     // does not stay floating topmost over other Windows apps.\n     focused_host_id_.store(0);\n+    if (experiment_enabled("WSM_LAB_OVERLAP")) {\n+        pending_focus_.store(0);\n+        std::lock_guard<std::mutex> lk(mu_);\n+        finder_request_ = {};\n+    }\n     bool has_menu = false;\n     {\n         std::lock_guard<std::mutex> lk(mu_);\n@@ -2687,6 +2974,18 @@ bool WindowStreamer::on_key(const proto::InputKeyEvent& ev) {\n     if ((ev.window_id & kIdBase) == 0) return false;\n #ifndef _WIN32\n     note_host_key(ev);\n+    if (experiment_enabled("WSM_LAB_OVERLAP")) {\n+        GuestWin dest;\n+        const bool present = lookup(ev.window_id, dest);\n+        if (!present && ev.pressed && !is_desktop(ev.window_id)) return true;\n+        if (present && finder_main(dest)) {\n+            if (ev.pressed && (ev.repeat || finder_guard(dest))) return true;\n+            if (!ev.pressed) {\n+                std::lock_guard<std::mutex> held(held_mu_);\n+                if (!held_keys_.count(vk_to_qcode(ev.vk_code))) return true;\n+            }\n+        }\n+    }\n     if (ev.pressed) run_pending_focus();   // the app must be in front before it gets the key\n #endif\n     std::string q = vk_to_qcode(ev.vk_code);\n@@ -3021,6 +3320,7 @@ void WindowStreamer::on_resize_drag(uint64_t window_id, int phase, int side, int\n     // border.\n     GuestWin g;\n     if (is_desktop(window_id) || !lookup(window_id, g) || !app_layer(g.layer) || g.w <= 2 || g.h <= 2) return;\n+    if (phase == 0 && finder_guard(g)) return;\n     std::pair<int, int> off{0, 0};\n     {\n         std::lock_guard<std::mutex> lk(mu_);\n@@ -3086,6 +3386,11 @@ bool WindowStreamer::on_window_action(const proto::WindowActionEvent& ev) {\n     if (ev.action == static_cast<uint32_t>(proto::WindowActionKind::Focus)) {\n         release_held_input(false);\n         if (app_layer(g.layer)) { focused_host_id_.store(ev.window_id); host_focus_ms_.store(now_ms()); }\n+        if (experiment_enabled("WSM_LAB_OVERLAP")) {\n+            std::lock_guard<std::mutex> lk(mu_);\n+            if (finder_request_.target != g.wid) finder_request_ = {};\n+            if (finder_main(g)) finder_selected_ = g.wid;\n+        }\n     }\n     if (ev.action == static_cast<uint32_t>(proto::WindowActionKind::Focus) && app_layer(g.layer) && !g.bundle.empty()) {\n         // A real pointer press can focus naturally; injecting another click first\n@@ -3109,6 +3414,10 @@ bool WindowStreamer::on_window_action(const proto::WindowActionEvent& ev) {\n         }\n         return true;\n     }\n+    if ((ev.action == static_cast<uint32_t>(proto::WindowActionKind::Close) ||\n+         ev.action == static_cast<uint32_t>(proto::WindowActionKind::Maximize) ||\n+         ev.action == static_cast<uint32_t>(proto::WindowActionKind::Restore) ||\n+         ev.action == static_cast<uint32_t>(proto::WindowActionKind::Resize)) && finder_guard(g)) return true;\n     if (ev.action == static_cast<uint32_t>(proto::WindowActionKind::Maximize) ||\n         ev.action == static_cast<uint32_t>(proto::WindowActionKind::Restore)) {\n         // WSM\'s fullscreen (green button, F11) started or ended.\n'

def unpack(archive, directory):
    require(sha(archive)=='804b637bc0b98de502eba71a22f9c45e3f75571e775fd680ed21baf6884c8a70', 'Fuentes de GitHub sin verificar.')
    with zipfile.ZipFile(archive) as z:
        z.extractall(directory)
    source=directory/('WSM-'+REV)
    subprocess.run(['git','apply','--no-index','-'],cwd=source,input=PATCH,text=True,check=True)
    cpp=source/'src/wsm-runtime/src'
    daemon=cpp/'wsmd.cpp'
    require(sha(cpp/'window_streamer.cpp')=='9921d011592558dd6114910af445b8ab3f3d4bdbb43f72aefd3ce5e18fac4744'
            and sha(cpp.parent/'include/wsm/window_streamer.hpp')=='098499a7552068d614ec87dc199a782a95cc220d429bbe30c2dbe5eab2e3a4f8'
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


def boot_guard(m, observed):
    """Pin the experimental selection during one explicit boot or restart.

    All probes run on the worker under the boot lock. A saved preference is
    never proof of a running engine. mac.sh may start the original wsmd if
    its health request fails, so check both sides of that command.
    """
    expected=observed if observed in ENGINES + ('off','original') else None
    def verify():
        nonlocal expected
        try:
            current=active_engine(m)
            if expected is None:
                expected=current
            if expected in ('original','off') and current in ('original','off'):
                return
            if expected in ENGINES and current==expected:
                reply=m.api('health')
                if (m.valid_reply(reply) and reply.get('service')=='wsmd'
                        and reply.get('status')=='ok' and active_engine(m)==expected):
                    return
        except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired):
            pass
        raise RuntimeError(tr('No se pudo confirmar el mismo motor y sus correcciones. Comprueba Resumen y Experimentales antes de repetir la operación.'))
    return verify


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

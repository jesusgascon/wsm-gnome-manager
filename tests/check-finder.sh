#!/usr/bin/env bash
# Offline WindowStreamer lab. Usage: bash tests/check-finder.sh /path/to/WSM-f809034.zip
set -euo pipefail
umask 077
archive=$(realpath -- "${1:?Supply the local WSM f809034 source ZIP}")
cd -- "$(dirname -- "$0")/.."
suite=$PWD/tests
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
tmp=$(realpath -- "$tmp")
export HOME="$tmp" TMPDIR="$tmp"
python3 -B - "$archive" "$tmp" <<'PY'
import sys
from pathlib import Path
import experimentales

# Same pinned SHA-256, patch and post-application checks as the manager.
src = experimentales.unpack(Path(sys.argv[1]), Path(sys.argv[2]))
# Modify the temporary upstream FakeVnc fixture only. Give a synthetic title
# bar its red close button so WSM can promote a popup to an ordinary window.
test = src / 'tests/wsm_linux_streamer_tests.cpp'
data = test.read_text()
needle = 'const auto px = screen_.copy();'
if data.count(needle) != 1:
    raise RuntimeError('Unexpected FakeVnc fixture')
data = data.replace(needle, '''auto px = screen_.copy();
                for (size_t t = 0; t < px.size(); t += 4)
                    if (px[t] == 254) { px[t] = 84; px[t+1] = 81; px[t+2] = 240; }''')
# Hand off to a one-shot DesktopSize and a static frame for the live scale test.
needle = 'if (wants && (whole || screen_.take_dirty())) {'
if data.count(needle) != 1:
    raise RuntimeError('Unexpected FakeVnc request loop')
test.write_text(data.replace(needle, '''if (wants && large_screen.load()) {
                if (!serve_large_frame(s, b)) return;
                wants = whole = false;
                continue;
            }
            ''' + needle))
# Keep the real streamer, input queue, cadence and QMP JSON. Route commands to
# the fixture's recorder in memory, even on runners without Unix socket binds.
test = src / 'tests/wsm_linux_streamer_tests.cpp'
data = test.read_text()
a = data.index('    explicit FakeQmp(')
b = data.index('    // The input events', a)
data = data[:a] + '    explicit FakeQmp(const fs::path& = {}) {}\n    void record(const std::string& cmd) { answer(-1, cmd); }\n' + data[b:]
test.write_text(data.replace('        send(s, "{\\"return\\": {}}\\r\\n");', '        (void)s;'))
client = src / 'src/wsm-core/src/qmp_unix.cpp'
data = client.read_text()
client.write_text(data[:data.index('bool QmpSession::execute(')] +
                  data[data.index('bool QmpSession::capture_screendump_ppm('):])
src.rename(src.parent / 'source')
PY
cd "$tmp/source"
if command -v node >/dev/null; then node "$suite/check-geometry.cjs" src/wsm-runtime/src/window_streamer.cpp; fi
g++ -std=c++20 -O1 -ffunction-sections -fdata-sections -pthread -I. \
    -Isrc/wsm-{compositor,core,runtime,platform,services,proto}/include \
    src/wsm-runtime/src/{window_streamer,linux/window_streamer_linux,guest_bridge,webdav_server,setup_assistant}.cpp \
    src/wsm-core/src/{event_log,qmp_unix}.cpp src/wsm-platform/linux/{system,dirs,process}.cpp \
    "$suite/finder_overlap.cpp" -Wl,--gc-sections -o "$tmp/lab"

for flags in {0,1}{0,1}{0,1}{0,1}; do
    echo "Geometry / RFB / overlap / wallpaper: $flags"
    env -i HOME="$tmp" TMPDIR="$tmp" PATH=/usr/bin:/bin \
        WSM_LAB_GEOMETRY="${flags:0:1}" WSM_LAB_RFB="${flags:1:1}" WSM_LAB_OVERLAP="${flags:2:1}" \
        WSM_LAB_WALLPAPER="${flags:3:1}" \
        timeout 55 "$tmp/lab"
done

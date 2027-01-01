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
test.write_text(data.replace(needle, '''auto px = screen_.copy();
                for (size_t t = 0; t < px.size(); t += 4)
                    if (px[t] == 254) { px[t] = 84; px[t+1] = 81; px[t+2] = 240; }'''))
src.rename(src.parent / 'source')
PY
cd "$tmp/source"
g++ -std=c++20 -O1 -ffunction-sections -fdata-sections -pthread -I. \
    -Isrc/wsm-{compositor,core,runtime,platform,services,proto}/include \
    src/wsm-runtime/src/{window_streamer,linux/window_streamer_linux,guest_bridge,webdav_server,setup_assistant}.cpp \
    src/wsm-core/src/{event_log,qmp_unix}.cpp src/wsm-platform/linux/{system,dirs,process}.cpp \
    "$suite/finder_overlap.cpp" -Wl,--gc-sections -o "$tmp/lab"

for flags in 000 001 110 111; do
    echo "Geometry / RFB / overlap: $flags"
    env -i HOME="$tmp" TMPDIR="$tmp" PATH=/usr/bin:/bin \
        WSM_LAB_GEOMETRY="${flags:0:1}" WSM_LAB_RFB="${flags:1:1}" WSM_LAB_OVERLAP="${flags:2:1}" \
        timeout 55 "$tmp/lab"
done

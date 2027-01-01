#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Offline only. Run from a trusted copy of this evidence directory.
set -euo pipefail
umask 077
archive=$(realpath -- "${1:?Supply the local WSM f809034 source ZIP}")
suite=$(cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d)
tmp=$(realpath -- "$tmp")
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
export HOME="$tmp" TMPDIR="$tmp" GIT_CEILING_DIRECTORIES="$tmp"
printf '%s  %s\n' 804b637bc0b98de502eba71a22f9c45e3f75571e775fd680ed21baf6884c8a70 "$archive" | sha256sum --check --status
python3 -I -m zipfile -e "$archive" .
cd WSM-f809034e9d3e8ba63b997b84457502886d0101b6
patch="$suite/linux-port-finder.diff"
files=(src/wsm-runtime/{src/window_streamer.cpp,include/wsm/window_streamer.hpp})
sha256sum "${files[@]}" > "$tmp/original.sha256"
git apply --no-index --check "$patch"

# Test scaffolding in this private extraction only, identical for both builds.
python3 -I - <<'PY'
from pathlib import Path
src = Path.cwd()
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
# Keep the real streamer, input queue, cadence and QMP JSON. Route commands to
# the fixture's recorder in memory, even on runners without Unix socket binds.
data = test.read_text()
a = data.index('    explicit FakeQmp(')
b = data.index('    // The input events', a)
data = data[:a] + '    explicit FakeQmp(const fs::path& = {}) {}\n    void record(const std::string& cmd) { answer(-1, cmd); }\n' + data[b:]
test.write_text(data.replace('        send(s, "{\\"return\\": {}}\\r\\n");', '        (void)s;'))
client = src / 'src/wsm-core/src/qmp_unix.cpp'
data = client.read_text()
client.write_text(data[:data.index('bool QmpSession::execute(')] +
                  data[data.index('bool QmpSession::capture_screendump_ppm('):])
PY

build() {
    g++ -std=c++20 -O0 -ffunction-sections -fdata-sections -pthread -I. \
        -Isrc/wsm-{compositor,core,runtime,platform,services,proto}/include \
        src/wsm-runtime/src/{window_streamer,linux/window_streamer_linux,guest_bridge,webdav_server,setup_assistant}.cpp \
        src/wsm-core/src/{event_log,qmp_unix}.cpp src/wsm-platform/linux/{system,dirs,process}.cpp \
        "$suite/finder_overlap.cpp" -Wl,--gc-sections -o "$tmp/streamer"
}

run() {
    local label=$1 expected=$2
    shift 2
    printf '%s\n' "$label"
    env -i HOME="$tmp" TMPDIR="$tmp" PATH=/usr/bin:/bin "$@" \
        timeout 55 "$tmp/streamer" "$expected" "$tmp/reporter.js"
    node "$suite/check-reporter.cjs" "$tmp/reporter.js" "$expected"
}

build
run "Original Linux port (flag ignored)" off WSM_LAB_OVERLAP=1
git apply --no-index "$patch"
build
run "Standalone (unset)" off
cp "$tmp/reporter.js" "$tmp/default.js"
run "Standalone (0)" off WSM_LAB_OVERLAP=0
cmp "$tmp/default.js" "$tmp/reporter.js"
run "Standalone (10)" off WSM_LAB_OVERLAP=10
cmp "$tmp/default.js" "$tmp/reporter.js"
run "Standalone (1)" on WSM_LAB_OVERLAP=1
printf '%s\n' 'var wsmFinderFocus = true;' | cat - "$tmp/default.js" | cmp - "$tmp/reporter.js"
git apply --no-index --reverse --check "$patch"
git apply --no-index --reverse "$patch"
sha256sum --check "$tmp/original.sha256"
printf '%s\n' 'Original streamer sources restored byte for byte.'

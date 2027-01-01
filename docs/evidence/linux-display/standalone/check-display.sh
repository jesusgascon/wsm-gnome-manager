#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Offline WSM Linux display test. Run only a trusted copy of this directory.
set -euo pipefail
umask 077
archive=$(realpath -- "${1:?Supply the local WSM f809034 source ZIP}")
here=$(cd -- "$(dirname -- "$0")" && pwd)
node=$(realpath -- "$(command -v node)")
tmp=$(realpath -- "$(mktemp -d)")
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
export HOME="$tmp" TMPDIR="$tmp" GIT_CEILING_DIRECTORIES="$tmp"
printf '%s  %s\n' 804b637bc0b98de502eba71a22f9c45e3f75571e775fd680ed21baf6884c8a70 "$archive" | sha256sum --check --status
python3 -I -m zipfile -e "$archive" .
cd WSM-f809034e9d3e8ba63b997b84457502886d0101b6
patch="$here/linux-port-display.diff"
cpp=src/wsm-runtime/src/window_streamer.cpp
hpp=src/wsm-runtime/include/wsm/window_streamer.hpp
cp "$cpp" "$tmp/original.cpp"
cp "$hpp" "$tmp/original.hpp"
git apply --no-index --check "$patch"

# Prepare the same test doubles in both builds. Use a static 2560x1440
# framebuffer and record QMP input in memory instead of binding Unix sockets.
python3 -I - <<'PY'
from pathlib import Path
fixture = Path('tests/wsm_linux_streamer_tests.cpp')
data = fixture.read_text().replace('kW = 800, kH = 600;', 'kW = 2560, kH = 1440;')
a = data.index('    explicit FakeQmp(')
b = data.index('    // The input events', a)
data = data[:a] + '    explicit FakeQmp(const fs::path& = {}) {}\n    void record(const std::string& cmd) { answer(-1, cmd); }\n' + data[b:]
fixture.write_text(data.replace('        send(s, "{\\"return\\": {}}\\r\\n");', '        (void)s;'))
client = Path('src/wsm-core/src/qmp_unix.cpp').read_text()
Path('qmp_test.cpp').write_text(client[:client.index('bool QmpSession::execute(')] +
                                client[client.index('bool QmpSession::capture_screendump_ppm('):])
PY

build_streamer() {
    g++ -std=c++20 -O1 -ffunction-sections -fdata-sections -pthread -I. \
        -Isrc/wsm-{compositor,core,runtime,platform,services,proto}/include \
        src/wsm-runtime/src/{window_streamer,linux/window_streamer_linux,guest_bridge,webdav_server,setup_assistant}.cpp \
        src/wsm-core/src/event_log.cpp qmp_test.cpp src/wsm-platform/linux/{system,dirs,process}.cpp \
        "$here/display.cpp" -Wl,--gc-sections -o "$tmp/display"
}

run_display() {
    local -a flags=()
    if [[ $2 != unset ]]; then flags=("WSM_LAB_GEOMETRY=$2"); fi
    echo "$1, WSM_LAB_GEOMETRY=$2"
    env -i HOME="$tmp" TMPDIR="$tmp" PATH=/usr/bin:/bin WSM_TEST_NODE="$node" \
        WSM_TEST_SCRIPT="$here/check-display.cjs" WSM_TEST_MODE="$3" "${flags[@]}" timeout 45 "$tmp/display"
}

build_streamer
run_display Original 1 fixed
git apply --no-index "$patch"
build_streamer
run_display Standalone unset fixed
run_display Standalone 0 fixed
run_display Standalone 10 fixed
run_display Standalone 1 live
git apply --no-index --reverse --check "$patch"
git apply --no-index --reverse "$patch"
cmp "$cpp" "$tmp/original.cpp"
cmp "$hpp" "$tmp/original.hpp"
echo 'Both original streamer files restored byte for byte.'

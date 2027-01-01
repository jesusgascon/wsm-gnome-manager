#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Offline only. Run from a trusted copy of this evidence directory.
set -euo pipefail
umask 077
archive=$(realpath -- "${1:?Supply the local WSM f809034 source ZIP}")
here=$(cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d)
tmp=$(realpath -- "$tmp")
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
printf '%s  %s\n' 804b637bc0b98de502eba71a22f9c45e3f75571e775fd680ed21baf6884c8a70 "$archive" | sha256sum --check --status
python3 -m zipfile -e "$archive" .
cd WSM-f809034e9d3e8ba63b997b84457502886d0101b6
source_file=src/wsm-runtime/src/window_streamer.cpp
patch="$here/linux-port-wallpaper.diff"
cp "$source_file" "$tmp/original.cpp"

# Capture the reporter sent by the Linux write block. Substitute only its sink.
capture() {
    python3 - "$source_file" > "$tmp/capture.cpp" <<'PY'
from pathlib import Path
import sys
src = Path(sys.argv[1]).read_text()
a = src.index('const char* kWindowScript = R"JXA(')
b = src.index(')JXA";', a) + len(')JXA";')
c = src.index('const Child p = spawn_guest(reporter, watch_);')
d = src.index('\n', src.index('if (!p)', c))
e = src.index('p->close_stdin();', d)
print("""#include "wsm/platform/system.hpp"
#include <iostream>
#include <cstring>
using namespace wsm;
struct Sink {
    void write(const char* data, size_t n) { std::cout.write(data, n); }
};""")
print(src[a:b])
print("int main() { Sink sink; auto p = &sink;")
print(src[d:e])
print("}")
PY
    g++ -std=c++20 -pthread -Isrc/wsm-platform/include "$tmp/capture.cpp" \
        src/wsm-platform/linux/system.cpp -o "$tmp/capture"
    for value in unset 0 1 10; do
        if [[ $value == unset ]]; then
            env -u WSM_LAB_WALLPAPER "$tmp/capture"
        else
            WSM_LAB_WALLPAPER="$value" "$tmp/capture"
        fi > "$tmp/$value.js"
    done
    cmp "$tmp/unset.js" "$tmp/0.js"
    cmp "$tmp/unset.js" "$tmp/10.js"
}

git apply --no-index --check "$patch"
capture
cmp "$tmp/unset.js" "$tmp/1.js"
printf '%s\n' 'Original Linux port (flag ignored)'
node "$here/check-wallpaper.cjs" "$tmp/1.js" default

git apply --no-index "$patch"
g++ -std=c++20 -pthread -I. -Isrc/wsm-{compositor,core,runtime,platform,services,proto}/include \
    -c "$source_file" -o "$tmp/streamer.o"
capture
printf '%s\n' 'Standalone variant (flag unset, 0 and 10 give identical scripts)'
node "$here/check-wallpaper.cjs" "$tmp/unset.js" default
printf '%s\n' 'Standalone variant (flag set to 1)'
printf '%s\n' 'var wsmKeepWallpaper = true;' | cat - "$tmp/unset.js" | cmp - "$tmp/1.js"
node "$here/check-wallpaper.cjs" "$tmp/1.js" keep
git apply --no-index --reverse --check "$patch"
git apply --no-index --reverse "$patch"
cmp "$source_file" "$tmp/original.cpp"
printf '%s\n' 'Original source restored byte for byte.'

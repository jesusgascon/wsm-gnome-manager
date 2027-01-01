# Live changes of logical display size in Linux app mode

[Issue #3](https://github.com/kekurttel/WSM/issues/3) · [Standalone diff](linux-port-display.diff) · [Offline results](results.txt) · [Earlier Lab05 evidence](../README.md)

Apply only [linux-port-display.diff](linux-port-display.diff) to a clean [linux-port f809034](https://github.com/kekurttel/WSM/tree/f809034e9d3e8ba63b997b84457502886d0101b6) checkout. It isolates the geometry change from [Lab05](https://github.com/jesusgascon/wsm-gnome-manager/tree/4ba85e0c84fc68d24df5fc42a649f16324b6e0f6). It touches `window_streamer.cpp` (+109/−22) and `window_streamer.hpp` (+3/−1). It does not include the manager, Finder changes, extra RFB repaint, lab counters or daemon startup changes. Do not stack this diff with the incremental diffs or any other standalone variant.

Only the exact value `WSM_LAB_GEOMETRY=1` in the patched Linux daemon's environment enables the experiment. Set it before starting a fresh test daemon. Leave it unset for the control. Changing the environment of a client will not switch an existing daemon.

## Behavior and limits

The original reporter sends its initial screen size. If macOS changes its logical size while the VNC image keeps the same pixel dimensions, the streamer may keep cropping windows and translating clicks with the old ratio.

The modified reporter reads `CGDisplayBounds(CGMainDisplayID())` every fourth iteration, starting at launch. It can fall back to AppKit at startup. After a successful Core Graphics reading it retains the last valid size through a transient failure. The reporter emits a matching window list after a change even when individual window bounds stay the same. The host applies the new size and list under one lock and invalidates cached crops when either the logical or framebuffer size changes.

The target is the main display at origin (0, 0). This does not set a display mode or change the saved startup resolution. Multiple displays, native macOS notifications and simultaneous changes of both sizes remain unverified.

## Offline check

Keep the [runner](check-display.sh), [fixture](display.cpp), [reporter check](check-display.cjs) and diff together. Run from this directory.

```sh
bash check-display.sh /path/to/WSM-f809034.zip
```

The runner builds the original and modified C++ streamer separately. For each run, Node.js executes the reporter captured from the Linux writer with simulated macOS APIs. The fixture feeds its output at the three stages back to the real C++ reader. The main test freezes `NSScreen`, changes the simulated Core Graphics bounds and keeps one VNC connection with a static 2560 × 1440 framebuffer. The test window stays at (1344, 756) with size 1008 × 630 in logical points. The fixture checks sampled pixels, crop dimensions and the QMP coordinates of a center click.

The original streamer with the flag set and the patched streamer with the variable unset, `0` or `10` retain the first row's mapping throughout. These controls deliberately reproduce the stale size. With the value `1` the observed mapping follows both transitions.

| Logical size in points | Crop origin in pixels | Crop in pixels | Absolute QMP coordinates |
| --- | --- | --- | --- |
| 3360 × 1890 | 1024, 576 | 768 × 480 | 18027, 18577 |
| 3840 × 2160 | 896, 504 | 672 × 420 | 15773, 16254 |
| 3360 × 1890 | 1024, 576 | 768 × 480 | 18027, 18577 |

The enabled case also checks three invalid size records. Separate reporter runs cover AppKit fallback, an interruption of Core Graphics and a missing visible frame. Only the frozen-screen sequence goes through the C++ mapping check.

## Hardware follow-up

I saw cropped windows on Lab04. On the same Ubuntu GNOME Wayland PC, Lab05 worked with Geometry and Finder enabled and RFB repaint off. I did not measure the live VNC dimensions or isolate Geometry on hardware. Neither this standalone diff nor the exact cause of the original failure has been verified on a real guest.

On an isolated installation with a known recovery path, compare stock, disabled and enabled. Keep the host scale and WSM startup settings fixed. In app mode, put Finder and System Settings side by side. Switch macOS Displays from 3360 × 1890 to 3840 × 2160 and back. Check title bars, all edges, center and edge clicks, scrolling and resizing after each change. Record the logical and framebuffer dimensions separately when available. Stop if the controls are inaccessible.

## Reproduction details and build check

The offline runner needs Bash, GNU coreutils, Git, Python 3.12+, Node.js, a C++20 g++ toolchain, loopback TCP and a temporary directory that permits executables. Save the [pinned source ZIP](https://codeload.github.com/kekurttel/WSM/zip/f809034e9d3e8ba63b997b84457502886d0101b6) locally. The script checks its SHA-256 before extraction and works in a temporary directory. The SSH and SCP tools, guest, VNC server and compositor are test doubles. The runner adapts the upstream streamer fixture and QMP client in that directory to record input in memory. Those test changes are outside the diff.

| File | SHA-256 |
| --- | --- |
| Source ZIP | `804b637bc0b98de502eba71a22f9c45e3f75571e775fd680ed21baf6884c8a70` |
| linux-port-display.diff | `8198e75d0d1772a6ccfbc789872c676e4a9c7c9895c56807d8e79fdb52f7b3d9` |

Two runs of the five cases produced identical [output](results.txt). Reverse application restored the two source files byte for byte. The runs used Debian 13, g++ 14.2.0, Python 3.12.16 and Node.js 24.24.0.

Separately, I checked the full Linux daemon build with the upstream dependencies, CMake 3.31.6 and Ninja 1.12.1. Use a disposable clean checkout at the pinned revision and an out-of-tree build directory. These commands build the target without installing or starting it.

```sh
set -eu
patch=/absolute/path/to/linux-port-display.diff
build=$(mktemp -d)
git apply --check --index --whitespace=error-all "$patch"
git apply --index --whitespace=error-all "$patch"
git diff --cached --check
cmake -S . -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DWSM_BUILD_MANAGER=OFF
cmake --build "$build" --target wsmd wsm_graphics_fallback_tests
ctest --test-dir "$build" -R '^wsm_graphics_fallback_tests$' --output-on-failure
git apply --reverse --check --index "$patch"
git apply --reverse --index "$patch"
git diff --exit-code HEAD
```

The daemon built and the graphics fallback test passed. Reversing the source changes leaves the build directory in place. The unmodified upstream `wsm_qmp_input_tests` and `wsm_linux_streamer_tests` could not run successfully here because the environment denied Unix-domain sockets, including on the original code. The focused checks cover the streamer and recorded input, not the native socket transport, Apple JavaScript bridge or a live desktop. [Real WSM validation is required before merging](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/CONTRIBUTING.md).

## Attribution

WSM, copyright 2026 mxhm11cr and WSM contributors. [Original project](https://github.com/mxhm11cr/WSM) · [Linux port by kekurttel](https://github.com/kekurttel/WSM/tree/f809034e9d3e8ba63b997b84457502886d0101b6) · [Notice and Apache-2.0 license](../../../WSM-LICENSE.md). The modified streamer and these tests are provided under Apache-2.0. The runner adapts [the upstream fixture](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/tests/wsm_linux_streamer_tests.cpp) and [QMP client](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/src/wsm-core/src/qmp_unix.cpp) only for the offline test.

I tested the earlier experimental builds on my Ubuntu PC. I used OpenAI ChatGPT and Codex to help investigate the code, prepare the standalone change and tests, run the offline checks and publish this evidence.

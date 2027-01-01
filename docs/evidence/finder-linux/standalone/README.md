# Finder overlap and focus in Linux app mode

[Issue #2](https://github.com/kekurttel/WSM/issues/2) · [Standalone diff](linux-port-finder.diff) · [Offline results](results.txt) · [Earlier Lab03 and Lab04 evidence](../README.md)

Apply only [linux-port-finder.diff](linux-port-finder.diff) to a clean [linux-port f809034](https://github.com/kekurttel/WSM/tree/f809034e9d3e8ba63b997b84457502886d0101b6) checkout. It combines the Finder rendering and focus changes from [Lab04](https://github.com/jesusgascon/wsm-gnome-manager/tree/ba581318358cfb5a1804a2976f4a1df3c0eecd49) for review. It touches `window_streamer.cpp` (+227/−13) and `window_streamer.hpp` (+16/−2). No manager, other experiments or startup changes are needed. Do not stack this diff with the incremental diffs or any other standalone variant.

Only the exact value `WSM_LAB_OVERLAP=1` in the patched Linux daemon's environment enables the experiment. Set it before starting a fresh test daemon. Leave it unset for the control. Changing the environment of a client will not switch an existing daemon.

## Behavior and limits

Finder windows that are separate on the host can overlap in the guest. The experiment masks the upper main Finder window and its shadow in the lower crop. The existing handling for toolbar pop-ups stays in place. Masking cannot recover hidden content from the framebuffer. A covered area can show earlier pixels or a fill.

The reporter also samples the foreground Finder process. The host checks it against the window order. For an unmodified left click covered by another main Finder window in the guest, the prototype can request Command + grave accent over QMP to cycle the windows. Focus alone sends no shortcut. The host waits for a new front window before another attempt and limits the request to 1.6 seconds. It never replays the intercepted click. A second click may be needed. The optional `finder_focus` diagnostic uses bit 0 for host selection and bit 1 for a recent guest front-window observation.

This is a workaround. A keyboard layout or a custom shortcut can change what the guest does. Foreground information can also change between an observation and input delivery. A native way to select the guest window by ID would be worth investigating.

## Offline check

Keep the [runner](check-finder.sh), [fixture](finder_overlap.cpp), [reporter check](check-reporter.cjs) and diff together. Run from this directory.

```sh
bash check-finder.sh /path/to/WSM-f809034.zip
```

The runner builds the original and modified C++ streamer separately. It checks the original with the flag set, then the patched streamer with the variable unset, `0`, `10` and `1`. The unmodified streamer ignores this flag. In the first four cases the test expects to reproduce the duplicate. The values below are samples of a single pixel channel.

| Sample | Original and three disabled controls | Enabled |
| --- | ---: | ---: |
| Lower window A when B opens | 224 | 155 |
| A when B changes content | 191 | 155 |
| A at the edge under B's shadow | 79 | 155 |
| B before and after navigation | 224 → 191 | 224 → 191 |
| Toolbar pop-up in A | 121 | 121 |
| Other application above A | 155 | 155 |

The input fixture supplies controlled two- and three-window orders and records the outgoing commands. It checks normal clicks, a covered click, a fresh click after the target reaches the front, pop-ups, unavailable foreground information, modified clicks, a delayed sender, cancellation and timeout. The fixture controls the order independently of QMP. A matching command trace cannot demonstrate that Finder accepted the shortcut.

Node.js separately runs the actual reporter script captured from the Linux writer. With the feature enabled, it checks 12,000 foreground samples, including a different app and missing or failed foreground queries. All three disabled runs emit byte-identical scripts.

## Hardware follow-up

On my Ubuntu GNOME Wayland PC I could switch between three Finder windows with Lab04. I have not tried this standalone diff on a real guest. On an isolated installation, compare stock, disabled and enabled with the same scale, keyboard layout and resolution. Open A and B, separate them with Super+drag, navigate in B, then switch B → A → B. Check for a live copy in A and try sidebar clicks, typing, scrolling, resizing and a toolbar pop-up. Repeat with three windows. Record whether a fresh click was needed and whether another app received input. Stop if actions reach the wrong window.

## Reproduction details and build check

The offline runner needs Bash, GNU coreutils, Git, Python 3.12+, Node.js, a C++20 g++ toolchain, loopback TCP and a temporary directory that permits executables. Save the [pinned source ZIP](https://codeload.github.com/kekurttel/WSM/zip/f809034e9d3e8ba63b997b84457502886d0101b6) locally. The script checks its SHA-256 before extraction and works in a temporary directory. The SSH and SCP tools, guest, VNC server and compositor are test doubles. The runner adapts the upstream streamer fixture and QMP client in that directory to record input in memory. Those test changes are outside the diff.

| File | SHA-256 |
| --- | --- |
| Source ZIP | `804b637bc0b98de502eba71a22f9c45e3f75571e775fd680ed21baf6884c8a70` |
| linux-port-finder.diff | `1d0651442618ca5676436199f5159d607f1ba143fef22071da43d379daae0792` |

Two runs of the five cases produced identical [output](results.txt). Reverse application restored the two source files byte for byte. The runs used Debian 13, g++ 14.2.0, Python 3.12.16 and Node.js 24.24.0.

Separately, I checked the full Linux daemon build with the upstream dependencies, CMake 3.31.6 and Ninja 1.12.1. Use a disposable clean checkout at the pinned revision and an out-of-tree build directory. These commands build the target without installing or starting it.

```sh
set -eu
patch=/absolute/path/to/linux-port-finder.diff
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

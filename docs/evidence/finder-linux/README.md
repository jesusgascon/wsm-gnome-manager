# Finder window overlap and focus on GNOME Wayland

**For a clean Linux checkout at `f809034`**, use the [standalone Finder overlap and focus patch and tests](standalone/README.md). Apply that patch on its own.

## Earlier Lab03 and Lab04 evidence

These are incremental diffs for review. Both depend on my experimental build of [WSM Linux f809034](https://github.com/kekurttel/WSM/tree/f809034e9d3e8ba63b997b84457502886d0101b6). Applying either file directly to a clean upstream checkout will miss prerequisites.

| Change | Baseline → result (manager versions) | Scope |
| --- | --- | --- |
| [Lab03 rendering](Lab03-rendering.diff) | [2.9.12](https://github.com/jesusgascon/wsm-gnome-manager/tree/1a4f1c5d0c9c020b7438a11d2a48e1fc980413ad) → [2.9.13](https://github.com/jesusgascon/wsm-gnome-manager/tree/ffe30381cc847b8654d9b80651f0d528d9076a0a) | `window_streamer.cpp` (+11/−1). Mask an overlapping main Finder window and its shadow in the lower crop. Uses Lab02's `experiment_enabled` helper. |
| [Lab04 input](Lab04-focus.diff) | 2.9.13 → [2.9.14](https://github.com/jesusgascon/wsm-gnome-manager/tree/ba581318358cfb5a1804a2976f4a1df3c0eecd49) | `window_streamer.cpp` (+208/−18) and `window_streamer.hpp` (+16/−2). Observe the frontmost app and track the selected window. Includes diagnostics and input guards. |

I checked that the two diffs applied in sequence reproduce the Lab04 streamer files and that reversing them restores Lab02. The diffs exclude the manager UI and the common daemon startup change. The full experimental build also has separate geometry and RFB switches.

## Reproducing the offline check

Use a disposable Linux workspace with Bash, Git, Python 3.12+, GNU coreutils and a C++20-capable g++. From the root of [the manager checkout at ba58131](https://github.com/jesusgascon/wsm-gnome-manager/tree/ba581318358cfb5a1804a2976f4a1df3c0eecd49), give the [test runner](https://github.com/jesusgascon/wsm-gnome-manager/blob/ba581318358cfb5a1804a2976f4a1df3c0eecd49/tests/check-finder.sh) the local path to the [pinned WSM source archive](https://codeload.github.com/kekurttel/WSM/zip/f809034e9d3e8ba63b997b84457502886d0101b6).

```sh
bash tests/check-finder.sh /path/to/WSM-f809034.zip
```

The runner checks the source archive, prepares Lab04 in a temporary directory, builds the C++ streamer and runs the [test fixture](https://github.com/jesusgascon/wsm-gnome-manager/blob/ba581318358cfb5a1804a2976f4a1df3c0eecd49/tests/finder_overlap.cpp). No installed manager or macOS VM is needed. VNC and the guest are simulated. The fixture records QMP commands in memory.

[Recorded output](offline-results.txt) covers all eight combinations. Bits from left to right select geometry, RFB repaint and Finder overlap/focus. The off cases deliberately check for the observed duplication. For example, in `000` the sampled channel in A follows B from 224 to 191. In `001`, it stays at A's original 155. Neither case constitutes a stock-binary test. Keyboard layout, actual macOS focus changes and GNOME interactions require manual testing.

## Scope and attribution

One physical Ubuntu GNOME Wayland machine was used for manual tests. After the focus experiment I could use three Finder windows. I have yet to run a controlled comparison with unmodified WSM. A covered click may be consumed. The focus experiment relies on the macOS window cycling shortcut and may not suit all keyboard layouts.

I used OpenAI ChatGPT and Codex to assist with analysis, implementation, automated checks and documentation. I personally tested the window behaviour on Ubuntu.

The diffs modify WSM code by mxhm11cr and WSM contributors (copyright 2026), including the Linux port by kekurttel. See [Apache-2.0 and modification notices](../../WSM-LICENSE.md) and [third-party notices](../../../THIRD_PARTY_NOTICES.md).

## Redacted screenshots

[Embedded view](01-inside.png) · [Second window moved](02-recents.png) · [Both views update](03-navigation.png) · [Three windows in Lab04](04-three.png)


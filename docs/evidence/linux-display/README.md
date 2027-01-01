# Live display changes in WSM for Linux, app mode

**For a clean Linux checkout at `f809034`**, use the [standalone display geometry patch and tests](standalone/README.md). Apply that patch on its own.

## What I observed with Lab04 and Lab05

With Finder and System Settings open in app mode on Ubuntu GNOME Wayland, switching the macOS Displays setting from 3360 × 1890 to 3840 × 2160 cropped both windows. The host could still move them. Switching back restored the image. I saw this on Lab04. On the same computer, I could make the change with Lab05, Geometry and Finder enabled, and RFB repaint off (101).

This was a manual test on one machine with an AMD Radeon RX 580 2048SP. I have no synchronized display or RFB measurements from the failed run. I did not repeat the test on stock WSM or isolate Geometry on hardware. The dimensions above refer to guest display choices. They do not establish the size of the transmitted image.

## Reviewing the changes

[Lab05-display.diff](Lab05-display.diff) is an incremental review diff between the experimental streamer sources embedded in [Lab04, manager 2.9.14](https://github.com/jesusgascon/wsm-gnome-manager/blob/ba581318358cfb5a1804a2976f4a1df3c0eecd49/experimentales.py) and [Lab05, manager 2.9.15](https://github.com/jesusgascon/wsm-gnome-manager/blob/4ba85e0c84fc68d24df5fc42a649f16324b6e0f6/experimentales.py). Both use the [Linux port at f809034](https://github.com/kekurttel/WSM/tree/f809034e9d3e8ba63b997b84457502886d0101b6). The diff requires Lab04 helpers. Applying it to the Lab04 source reproduced the Lab05 files byte for byte. Reversing it restored Lab04.

- `src/wsm-runtime/src/window_streamer.cpp` (+108/−36) contains the guest reporter and the host-side changes. With Geometry enabled the reporter periodically reads the main display bounds via Core Graphics, falls back to AppKit at startup, and retains the last valid Core Graphics sample across transient errors. The host pairs a new size with the next window list update and discards cached crops when the logical or framebuffer size changes.
- `src/wsm-runtime/include/wsm/window_streamer.hpp` (+20/−3) holds the display sample and exposes numeric measurements for diagnosis. The added measurements include the source of the logical size and counts of logical changes and RFB DesktopSize events.

The diff excludes the manager UI and the common experimental daemon startup modification. The correct way to integrate the geometry change into stock WSM would need review.

## Reproducing the tests

Use a disposable Linux workspace with Git, Bash, Python 3.12+, GNU coreutils, Node.js and a C++20 compiler. The recorded run used g++ 14.2.0 and Node.js 24.24.0. Use the [pinned WSM source ZIP](https://codeload.github.com/kekurttel/WSM/zip/f809034e9d3e8ba63b997b84457502886d0101b6) and run from [the manager checkout at 2413673](https://github.com/jesusgascon/wsm-gnome-manager/tree/2413673c57955c4c4ef76cba4ef5c13cf7ef2af9). Its experimental patch and three test files are identical to the ones in 2.9.15.

```sh
bash tests/check-finder.sh /path/to/WSM-f809034.zip
```

[Recorded output](offline-results.txt) includes the seven Node.js reporter cases and all eight C++ switch combinations. No VM is required. The runner verifies the source ZIP, applies the experimental patch in a temporary directory, builds the streamer and uses simulated guest, VNC and QMP endpoints.

**Reporter comparison.** The first case in [check-geometry.cjs](../../../tests/check-geometry.cjs) holds NSScreen at its original size while the simulated Core Graphics bounds change twice. To compare, run the same checker against each extracted experimental source tree.

```sh
node tests/check-geometry.cjs /path/to/Lab04/src/wsm-runtime/src/window_streamer.cpp
node tests/check-geometry.cjs /path/to/Lab05/src/wsm-runtime/src/window_streamer.cpp
```

Lab04 failed the first assertion, reporting only 3360 × 1890. Lab05 reported 3360 × 1890 → 3840 × 2160 → 3360 × 1890 and passed all seven cases. This demonstrates the effect of a stale simulated value. The test does not run Apple's native JavaScript bridge.

**C++ comparison.** The bits are Geometry, RFB repaint and Finder overlap/focus, in that order. The [fixture](../../../tests/finder_overlap.cpp#L275-L322) checks the first update request after a simulated DesktopSize for all eight combinations. Only the four Geometry-enabled cases exercise the following logical changes. They use a single VNC connection and a static 2560 × 1440 test image after that initial resize.

| Logical size in points | Crop origin in pixels | Crop size in pixels | Absolute QMP coordinates for a center click |
| --- | --- | --- | --- |
| 3360 × 1890 | 1024, 576 | 768 × 480 | 18027, 18577 |
| 3840 × 2160 | 896, 504 | 672 × 420 | 15773, 16254 |
| 3360 × 1890 | 1024, 576 | 768 × 480 | 18027, 18577 |

The four cases passed. The two test layers exercise the reporter and the C++ mapping separately. A real guest may change its logical size, its framebuffer size, or both.

## Attribution

WSM, copyright 2026 mxhm11cr and WSM contributors. [Original project](https://github.com/mxhm11cr/WSM) · [Linux port](https://github.com/kekurttel/WSM/tree/f809034e9d3e8ba63b997b84457502886d0101b6) · [Notice and Apache-2.0 terms](../../WSM-LICENSE.md). The modified WSM code in this review diff is provided under Apache-2.0.

I used OpenAI ChatGPT and Codex to help analyze the source, develop the prototype and fixtures, run offline checks and prepare the report. I performed the real-host tests myself.

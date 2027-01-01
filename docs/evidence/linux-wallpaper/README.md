# Preserving a macOS wallpaper with the WSM Linux port

The [Linux window reporter](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/src/wsm-runtime/src/window_streamer.cpp#L113-L129) creates an 8 × 8 dark image if needed. On startup it sets that image as the main screen wallpaper if the current URL is missing or different. This helps the host make the corners of app windows transparent. A user who chooses a wallpaper in a full desktop session can lose that choice when the reporter starts again, including in app mode.

The [handover](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/src/wsm-runtime/src/window_streamer.cpp#L183-L186) is requested after 12,000 iterations. The nominal delay is about ten minutes plus processing time. A restart of the guest and a reporter handover are different events. I did not trace a handover on the real machine.

## Two ways to review the same change

Both diffs modify only `src/wsm-runtime/src/window_streamer.cpp`. Choose the one for the source tree you are reading. Do not stack them.

| Diff | Base | Git additions / deletions | Ignoring whitespace with -w |
| --- | --- | --- | --- |
| [Standalone Linux variant](linux-port-wallpaper.diff) | [Unmodified linux-port f809034](https://github.com/kekurttel/WSM/tree/f809034e9d3e8ba63b997b84457502886d0101b6) | +25 / −18 | +9 / −2 |
| [Exact Lab05 to Lab06 change](Lab06-wallpaper.diff) | [Lab05 in manager 2.9.16](https://github.com/jesusgascon/wsm-gnome-manager/blob/2413673c57955c4c4ef76cba4ef5c13cf7ef2af9/experimentales.py) | +20 / −17 | +5 / −2 |

**Standalone.** This review variant uses the port's existing `platform::env` in the Linux writer. Only the exact value `WSM_LAB_WALLPAPER=1` adds a fixed JavaScript declaration to the reporter. The environment value itself is never interpolated. The other three experiments, manager and daemon startup modifications are absent. It compiles and passed the isolated tests below. It has not been used on a real guest.

**Lab06.** The experimental build already has a flag helper and a prefix buffer. The runtime change adds one C++ line to that buffer and two JavaScript lines around the existing wallpaper block, including the closing brace. Two comments were replaced and the body reindented. The tests in the manager changed by +58 / −11 across three files. The counts exclude the UI and the extra review scripts in this directory.

When enabled the reporter skips the entire backdrop block on each launch, in every mode. macOS remains responsible for the wallpaper. No image, path or wallpaper preference is saved by this change. If the dark image was already applied, the user will need to choose a wallpaper again. Display resolution and remembering experiment selections are separate concerns.

Related Windows work by bbisgoren in [mxhm11cr/WSM PR 321](https://github.com/mxhm11cr/WSM/pull/321) uses a [mode-dependent policy](https://github.com/mxhm11cr/WSM/blob/48205ae2d843dc671c8a9fc8835622d227672b55/src/wsm-runtime/src/window_streamer.cpp#L114-L125). It retains the flat backdrop behind individual apps and can select Apple's default when returning to the desktop. Skipping the backdrop even in app mode trades that behavior for preserving the user's choice across modes. Please check rounded corners and translucent menus against both light and dark wallpapers.

## Offline reproduction

Use a disposable Linux workspace with Bash, Git, GNU coreutils, Python 3.12+, Node.js and g++ with C++20. This run used Debian 13, Python 3.12.16, g++ 14.2.0 and Node.js 24.24.0. Download the [pinned WSM source ZIP](https://codeload.github.com/kekurttel/WSM/zip/f809034e9d3e8ba63b997b84457502886d0101b6) separately. Both scripts check its SHA-256 before extraction and use temporary directories. Run from the root of this evidence checkout.

```sh
bash docs/evidence/linux-wallpaper/check-wallpaper.sh /path/to/WSM-f809034.zip
bash tests/check-finder.sh /path/to/WSM-f809034.zip
```

The first command needs only [the shell script](check-wallpaper.sh), [the Node.js test](check-wallpaper.cjs) and the standalone diff together in one directory, plus the source ZIP. It compiles the patched translation unit and separately captures the script emitted by the original and modified Linux writer blocks using a C++ output sink and the upstream environment reader. It checks that an unset value, `0` and `10` send identical scripts. The enabled script must match the disabled one with just the flag declaration prepended. After testing, reverse application must restore the original source byte for byte.

[Standalone results](standalone-results.txt) use seven fresh JavaScript contexts per row. The simulated desktop and backdrop file survive the handovers. Set image A, launch twice, change to B, launch twice, unset the image, launch once, set the flat backdrop, launch twice. Every launch must reach the handover marker after 12,000 samples.

| Reporter | Wallpaper reads | Backdrop files created | Wallpaper setter calls |
| --- | ---: | ---: | ---: |
| Unmodified Linux port | 7 | 1 | 3 |
| Standalone, default | 7 | 1 | 3 |
| Standalone, enabled | 0 | 0 | 0 |

The three writes represent the first launch with A, the first with B and the launch with no current image. The test counts calls, not successful native macOS writes.

The second command uses [the full Lab06 runner](../../../tests/check-finder.sh). In the [recorded run](lab06-results.txt) Node ran [seven cases per flag state](../../../tests/check-geometry.cjs#L134-L155) and checked the same counters. The C++ test exercised all 16 combinations of Geometry, RFB, Finder and Wallpaper with simulated guest, VNC and QMP endpoints. It [checks flag delivery](../../../tests/finder_overlap.cpp#L135-L141) independently of the JavaScript test. Neither test runs a VM, native JXA, AppKit or a real compositor.

## Real-host observation and follow-up

I used one Ubuntu GNOME Wayland PC with an AMD Radeon RX 580 2048SP, 6 vCPUs and 30 GiB assigned to macOS. WSM displayed 3840 × 2160 as the configured resolution. The macOS logical size, exact build and scaling were not recorded for the failed transition.

With [Lab06 in manager 2.9.17](https://github.com/jesusgascon/wsm-gnome-manager/blob/d1d7e1f99de54932c1f8a75acc97a57bfaec137e/experimentales.py), all four switches were active and the desktop still showed the wallpaper at 21 minutes in windowed mode. An early restart into fullscreen showed a different wallpaper and resolution. I could not verify the active engine at the time. After selecting the fixes again, the wallpaper persisted on later switches between windowed, fullscreen and app modes, including a return to the desktop after shutdown. This is one observation with multiple fixes enabled. I have no controlled hardware comparison with stock WSM or with only option 4 enabled.

A useful follow-up would be to use a disposable profile, keep the same display settings and confirm the running build at every step. Choose a static local image in windowed mode, record any reporter handover, restart cleanly into fullscreen, then app mode, then windowed mode again. Repeat with only the wallpaper option changed. Check window edges, popovers and transparency. Multiple displays, Spaces and dynamic wallpapers remain untested.

## Source and attribution

The [2.9.18 source](https://github.com/jesusgascon/wsm-gnome-manager/tree/44cc708c4883881185245180a39f5b7c47958322) has the same embedded streamer patch and three lab test files as 2.9.17. Applying the incremental diff to Lab05 reproduced the Lab06 source exactly. Reverse application restored Lab05.

| SHA-256 input | Digest |
| --- | --- |
| Linux port ZIP | `804b637bc0b98de502eba71a22f9c45e3f75571e775fd680ed21baf6884c8a70` |
| Lab05 window_streamer.cpp | `d47dab44c5c583b42b88b7ae4778d97355afe0872b4813c9674b6ebef28b13a3` |
| Lab06 window_streamer.cpp | `9921d011592558dd6114910af445b8ab3f3d4bdbb43f72aefd3ce5e18fac4744` |
| Full embedded Lab06 PATCH string, UTF-8 | `4a621d8051281479930327fd56637c3a3b6111451d63560e30c880f9549e49c4` |

WSM, copyright 2026 mxhm11cr and WSM contributors. [Original project](https://github.com/mxhm11cr/WSM) · [Linux port by kekurttel](https://github.com/kekurttel/WSM/tree/f809034e9d3e8ba63b997b84457502886d0101b6) · [Notice and Apache-2.0 license](../../WSM-LICENSE.md). The modified WSM code and the standalone review tests here are provided under Apache-2.0.

I performed the real-host tests myself. I used OpenAI ChatGPT and Codex to investigate the code, develop the prototype and fixtures, run the offline checks and prepare and publish the report.

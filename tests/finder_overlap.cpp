// SPDX-License-Identifier: Apache-2.0
// Uses tests/wsm_linux_streamer_tests.cpp from kekurttel/WSM f809034.
// Copyright 2026 mxhm11cr and WSM contributors. See upstream LICENSE and NOTICE.
// Adapted for synthetic Finder overlap with a recording compositor and fake SSH/VNC.
// No VM, QMP or host desktop required.
#define main unused_suite
#include "tests/wsm_linux_streamer_tests.cpp"
#undef main
namespace wsm::core { bool runtime_emulated() { return false; } }
#include "wsm/share_fs.hpp"
namespace wsm::services::share {
std::shared_ptr<const Shares> current(const std::vector<std::filesystem::path>&) { return std::make_shared<const Shares>(); }
std::string guest_path(const std::filesystem::path&, const Shares&) { return {}; }
}

int main() {
    auto dir = (fs::temp_directory_path() / "wsm-overlap-XXXXXX").string();
    if (!::mkdtemp(dir.data())) return 2;
    g_dir = dir;
    auto root = g_dir / "root", vm = root / "runtime/reims-ctl/vms/wsm-default", cfg = root / "runtime/config";
    for (auto d : {g_dir/"bin", g_dir/"run", g_dir/"home", vm, cfg/"guest"}) fs::create_directories(d);
    script(g_dir/"bin/ssh", kSsh);
    script(g_dir/"bin/scp", kScp);
    platform::set_env("PATH", (g_dir/"bin").string()+":/usr/bin");
    platform::set_env("WSM_FAKE_DIR", g_dir.string());
    platform::set_env("HOME", (g_dir/"home").string());
    platform::set_env("XDG_RUNTIME_DIR", (g_dir/"run").string());
    write_file(cfg/"runtime-ready.json", "{}");
    write_file(cfg/"guest/id_ed25519", "fake");
    write_file(vm/"vm.toml", "[network]\nssh_port = 2345\n");
    const bool mask = platform::env("WSM_LAB_OVERLAP") == "1";
    const std::string base = "10|100|0|40|42|560|420|Finder|com.apple.finder";
    const std::string upper = "11|100|0|180|135|440|324|Finder|com.apple.finder";
    Screen screen;
    auto paint = [&](int top) {
        screen.fill(40,42,560,420,155);
        if (top) {
            screen.fill(170,125,460,344,79);  // Shadow
            screen.fill(180,135,440,324,top);
        }
    };
    auto pixel = [](const Shown& w, int x, int y) {
        return x < w.w && y < w.h ? int(w.px[(y*w.w+x)*4]) : -1;
    };
    auto sample = [&](const char* name, int under, int over, int edge) {
        // Same screen coordinate (260,262) in both crops; sample a shadow pixel too.
        bool ok = until([&]{
            auto a = window(A), b = window(B);
            return pixel(a,220,220) == under && pixel(b,80,127) == over && pixel(a,135,220) == edge;
        });
        auto a = window(A), b = window(B);
        std::printf("%s: under=%d over=%d edge=%d ok=%d\n", name,
                    pixel(a,220,220), pixel(b,80,127), pixel(a,135,220), ok);
        CHECK(ok);
    };
    auto reset = [&] {
        list(base);
        paint(0);
        CHECK(until([&]{return !shown(B) && pixel(window(A),220,220) == 155;}));
        platform::sleep_ms(450);
    };
    paint(0);
    list(base);
    wsm::compositor::RootlessCompositor compositor;
    FakeVnc vnc(screen);
    WindowStreamer s(compositor, root.string());
    s.set_vnc_port(vnc.port());
    s.start();
    CHECK(until([&]{return s.watching() && s.vnc_live() && pixel(window(A),220,220)==155;}));
    reset();
    reset();
    list(base+";"+upper);
    paint(224);
    platform::sleep_ms(500);
    sample("open", mask ? 155 : 224, 224, mask ? 155 : 79);
    paint(191);
    platform::sleep_ms(200);
    sample("navigate", mask ? 155 : 191, 191, mask ? 155 : 79);

    reset();
    list(base+";11|100|0|180|135|170|148|Finder|com.apple.finder");
    screen.fill(180,135,170,148,121);
    platform::sleep_ms(500);
    sample("toolbar-popup",121,121,155);

    reset();
    list(base+";11|100|8|180|135|440|324|Finder|com.apple.finder");
    paint(176);
    platform::sleep_ms(500);
    sample("layer8",176,176,79);

    reset();
    list(base+";11|102|0|180|135|440|324|Notes|com.apple.Notes");
    paint(220);
    platform::sleep_ms(500);
    sample("foreign",155,220,155);

    reset();
    screen.fill(180,200,170,148,148);
    screen.fill(194,216,12,12,254); // Synthetic red button, see check-finder.sh.
    list(base+";11|100|0|180|200|170|148|Finder|com.apple.finder");
    platform::sleep_ms(550);
    sample("promoted",mask ? 155 : 148,148,155);
    s.stop();
    fs::remove_all(g_dir);
    return g_failed ? 1 : 0;
}

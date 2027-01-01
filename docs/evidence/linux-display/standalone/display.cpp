// SPDX-License-Identifier: Apache-2.0
// Uses tests/wsm_linux_streamer_tests.cpp from kekurttel/WSM f809034.
// Copyright 2026 mxhm11cr and WSM contributors. See upstream LICENSE and NOTICE.
// Adapted for logical screen changes with a static framebuffer and recorded QMP.
#define main unused_suite
#include "tests/wsm_linux_streamer_tests.cpp"
#undef main
namespace wsm::core { bool runtime_emulated() { return false; } }
#include "wsm/share_fs.hpp"
namespace wsm::services::share {
std::shared_ptr<const Shares> current(const std::vector<std::filesystem::path>&) { return std::make_shared<const Shares>(); }
std::string guest_path(const std::filesystem::path&, const Shares&) { return {}; }
}
#include "wsm/ssh_tools.hpp"
#include "wsm/qmp_unix.hpp"
static FakeQmp in;
bool wsm::core::QmpSession::execute(const std::string& cmd, std::string& response, uint32_t) {
    if (cmd.find("input-send-event") == std::string::npos) return false;
    in.record(cmd);
    response = R"({"return":{}})";
    return true;
}

int main() {
    auto dir = (fs::temp_directory_path() / "wsm-display-XXXXXX").string();
    if (!::mkdtemp(dir.data())) return 2;
    g_dir = dir;
    auto root = g_dir / "root", vm = root / "runtime/reims-ctl/vms/wsm-default", cfg = root / "runtime/config";
    for (auto d : {g_dir/"bin", g_dir/"run", g_dir/"home", vm, cfg/"guest"}) fs::create_directories(d);
    // Run the script sent by the real Linux writer against simulated macOS APIs.
    // Feed the resulting lines to the watcher one transition at a time.
    std::string fake(kSsh);
    auto a = fake.find("    echo \"S 800");
    auto b = fake.find("    done ;;", a);
    if (a == std::string::npos || b == std::string::npos) return 2;
    fake.replace(a, b - a, R"SH(    "$WSM_TEST_NODE" "$WSM_TEST_SCRIPT" "$d" > "$d/check.log" 2>&1 || exit 1
    cat "$d/phase0"
    while [ ! -e "$d/down" ]; do
      if [ -e "$d/say" ]; then cat "$d/say"; rm "$d/say"; fi
      echo K
      sleep 0.05
)SH");
    script(g_dir/"bin/ssh", fake.c_str());
    script(g_dir/"bin/scp", kScp);
    platform::set_env("PATH", (g_dir/"bin").string()+":/usr/bin");
    for (auto tool : {"ssh", "scp"})
        if (wsm::runtime::find_ssh_tool(tool, wsm::runtime::ssh_tool_directories()) != g_dir/"bin"/tool) return 2;
    platform::set_env("WSM_FAKE_DIR", g_dir.string());
    platform::set_env("HOME", (g_dir/"home").string());
    platform::set_env("XDG_RUNTIME_DIR", (g_dir/"run").string());
    write_file(cfg/"runtime-ready.json", "{}");
    write_file(cfg/"guest/id_ed25519", "fake");
    write_file(vm/"vm.toml", "[network]\nssh_port = 2345\n");
    Screen screen;
    wsm::compositor::RootlessCompositor compositor;
    FakeVnc vnc(screen);
    WindowStreamer s(compositor, root.string());
    s.set_vnc_port(vnc.port());
    s.start();
    const bool ready = until([&]{return s.watching() && s.vnc_live() && shown(A);}, 15000);
    std::printf("%s", read_file(g_dir/"check.log").c_str());
    if (!ready) { s.stop(); std::fprintf(stderr, "Streamer not ready\n"); return 1; }
    const bool live = platform::env("WSM_TEST_MODE") == "live";
    auto send = [&](const std::string& lines) {
        CHECK(!lines.empty());
        write_file(g_dir/"say", lines);
        CHECK(until([] { return !fs::exists(g_dir/"say"); }));
    };
    auto sample = [&](const char* phase, bool big) {
        const int sw = big ? 3840 : 3360, sh = big ? 2160 : 1890;
        const int x = big ? 896 : 1024, y = big ? 504 : 576;
        const int w = big ? 672 : 768, h = big ? 420 : 480;
        CHECK(until([&] {
            const auto view = window(A);
            if (view.w != w || view.h != h) return false;
            auto matches = [&](int col, int row) {
                uint8_t want[3];
                place_colour(x + col, y + row, want);
                return std::memcmp(view.px.data() + (row * w + col) * 4, want, 3) == 0;
            };
            return matches(w/2, 0) && matches(w/2, h/2) && matches(w-1, h/2) && matches(w/2, h-1);
        }));
        settle(in);
        focus(s,A);
        CHECK(button(s,A,504,315,true));
        CHECK(button(s,A,504,315,false));
        const auto abs = "abs " + std::to_string(1848L * 32767 / (sw - 1)) + "," +
                         std::to_string(1071L * 32767 / (sh - 1));
        CHECK(expect(in,abs+" left+ "+abs+" left-"));
        const auto view = window(A);
        CHECK(view.w == w && view.h == h);
        std::printf("%s: crop %dx%d at %d,%d, %s, failures=%d\n",
                    phase, view.w, view.h, x, y, abs.c_str(), g_failed);
    };
    sample("3360x1890", false);
    send(read_file(g_dir/"phase1"));
    sample("3840x2160", live);  // Stock and disabled controls retain the original mapping.
    if (live) {
        send("S 1 1 31\nS 50000 50000 31\nS bad 2160 31\n");
        sample("invalid reports ignored", true);
    }
    send(read_file(g_dir/"phase2"));
    sample("3360x1890", false);
    CHECK(s.vnc_live() && vnc.clients.load() == 1);
    s.stop();
    fs::remove_all(g_dir);
    return g_failed ? 1 : 0;
}

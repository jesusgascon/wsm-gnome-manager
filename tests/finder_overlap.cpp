// SPDX-License-Identifier: Apache-2.0
// Uses tests/wsm_linux_streamer_tests.cpp from kekurttel/WSM f809034.
// Copyright 2026 mxhm11cr and WSM contributors. See upstream LICENSE and NOTICE.
// Adapted for synthetic Finder overlap with a recording compositor and fake SSH/VNC.
// No VM, QMP or host desktop required.
#include "wsm/platform/socket.hpp"
#include <atomic>
#include <cstdint>
static std::atomic<bool> large_screen{false};
static std::atomic<int> resize_request{-1};
static bool serve_large_frame(wsm::platform::Socket, const uint8_t*);
#define main unused_suite
#include "tests/wsm_linux_streamer_tests.cpp"
#undef main
namespace wsm::core { bool runtime_emulated() { return false; } }
#include "wsm/share_fs.hpp"
namespace wsm::services::share {
std::shared_ptr<const Shares> current(const std::vector<std::filesystem::path>&) { return std::make_shared<const Shares>(); }
std::string guest_path(const std::filesystem::path&, const Shares&) { return {}; }
}

#include "wsm/qmp_unix.hpp"
static FakeQmp in;
static std::atomic<bool> stall{false}, blocked{false};

// FakeVnc calls this on its server thread. Send exactly one DesktopSize, then
// one coordinate-coded image. Logical changes after that have no new RFB data.
static bool serve_large_frame(platform::Socket socket, const uint8_t* request) {
    constexpr int width = 2560, height = 1440;
    static bool announced = false;
    if (resize_request.load() >= 0) return true;
    std::vector<uint8_t> msg{0,0,0,1, 0,0,0,0, width >> 8,width & 255,height >> 8,height & 255};
    if (!announced) {
        announced = true;
        msg.insert(msg.end(), {0xff,0xff,0xff,0x21});  // -223
        return platform::send_all(socket, msg.data(), msg.size());
    }
    // FakeVnc already consumed the message type. Check origin, size and
    // incremental bit of the very next FramebufferUpdateRequest.
    const bool region = std::memcmp(request + 1, msg.data() + 4, 8) == 0;
    msg.resize(16 + width * height * 4);  // Raw, BGRA
    for (int y = 0; y < height; ++y)
        for (int x = 0; x < width; ++x)
            place_colour(x, y, msg.data() + 16 + (y * width + x) * 4);
    if (!platform::send_all(socket, msg.data(), msg.size())) return false;
    resize_request = region ? request[0] : 2;
    return true;
}

bool wsm::core::QmpSession::execute(const std::string& cmd, std::string& response, uint32_t) {
    if (cmd.find("input-send-event") == std::string::npos) return false;
    if (stall.load()) {
        blocked = true;
        until([]{ return !stall.load(); },1500);
        blocked = false;
    }
    in.record(cmd);
    response = R"({"return":{}})";
    return true;
}

int main() {
    auto dir = (fs::temp_directory_path() / "wsm-overlap-XXXXXX").string();
    if (!::mkdtemp(dir.data())) return 2;
    g_dir = dir;
    auto root = g_dir / "root", vm = root / "runtime/reims-ctl/vms/wsm-default", cfg = root / "runtime/config";
    for (auto d : {g_dir/"bin", g_dir/"run", g_dir/"home", vm, cfg/"guest"}) fs::create_directories(d);
    std::string fake(kSsh);
    auto pos = fake.find("echo \"W ");
    if (pos == std::string::npos) return 2;
    fake.replace(pos, fake.find('\n', pos)-pos, R"SH(echo "F $(cat "$d/front")"
      current=$(cat "$d/list")
      if [[ "$current" == "$previous" ]]; then echo K; else echo "W $current"; fi
      previous=$current)SH");
    write_file(g_dir/"front", "100");
    script(g_dir/"bin/ssh", fake.c_str());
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
        CHECK(until([&]{
            const auto a = window(A);
            return !shown(B) && pixel(a,220,220) == 155 && pixel(a,135,220) == 155;
        }));
        // A static VNC fixture may send no more pixels between two scenarios.
        // Confirm two fresh paints on the settled stack so the clean backing
        // image is promoted before the next test covers its shadow region.
        platform::sleep_ms(400);
        for (int mark : {152, 155}) {
            screen.fill(100,300,4,4,mark);
            CHECK(until([&]{return pixel(window(A),60,258) == mark;}));
            if (mark == 152) platform::sleep_ms(200);
        }
    };
    paint(0);
    list(base);
    wsm::compositor::RootlessCompositor compositor;
    FakeVnc vnc(screen);
    WindowStreamer s(compositor, root.string());
    s.set_vnc_port(vnc.port());
    s.start();
    CHECK(until([&]{return s.watching() && s.vnc_live() && pixel(window(A),220,220)==155;}));
    // Verify the exact reporter sent to the fake guest, independently of the
    // Node tests that supply the JS option directly. No live SSH connection.
    const auto reporter = read_file(g_dir / "reporter.js");
    const auto body = reporter.find("ObjC.import('CoreGraphics')");
    CHECK(body != std::string::npos);
    CHECK((reporter.find("var wsmKeepWallpaper = true;") < body) ==
          (platform::env("WSM_LAB_WALLPAPER") == "1"));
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
    // The host windows are separate. B is entirely behind A on the guest.
    // The mock reporter controls the stack independently of the QMP trace.
    const std::string other = "11|100|0|130|110|430|310|Finder|com.apple.finder";
    const std::string third = "12|100|0|115|120|420|308|Finder|com.apple.finder";
    const std::string cycle = "meta_l+ grave_accent+ grave_accent- meta_l-";
    auto click = [&](uint64_t id, int x, int y) {
        CHECK(button(s,id,x,y,true));
        CHECK(button(s,id,x,y,false));
    };
    reset();
    list(base+";"+other);
    settle(in);
    focus(s,B);
    click(B,150,150);
    CHECK(expect(in,at(280,260)+" left+ "+at(280,260)+" left-"));
    focus(s,A);
    click(A,20,100);
    CHECK(expect(in,at(60,142)+" left+ "+at(60,142)+" left-"));
    list(other+";"+base);
    settle(in);
    focus(s,B);
    CHECK(quiet(in,140));  // Focusing alone must not trigger the shortcut.
    click(B,150,150);
    if (!mask) {
        CHECK(quiet(in));
        CHECK(s.debug_json().find("finder_focus") == std::string::npos);
    } else {
        CHECK(expect(in,cycle));
        CHECK(quiet(in,225));  // Same front WID, no blind retries.
        CHECK(s.debug_json().find("\"finder_focus\":1") != std::string::npos);
        CHECK(s.debug_json().find("\"finder_focus\":2") != std::string::npos);
        key(s,'Z',true,0,B);
        key(s,'Z',false,0,B);
        CHECK(quiet(in,120));
        list(base+";"+other);
        settle(in);
        CHECK(s.debug_json().find("\"finder_focus\":3") != std::string::npos);
        click(B,150,150);
        CHECK(expect(in,at(280,260)+" left+ "+at(280,260)+" left-"));
        key(s,'Z',true,0,B);
        key(s,'Z',false,0,B);
        CHECK(expect(in,"z+ z-"));

        list(other+";"+third+";"+base);
        settle(in);
        focus(s,B);
        click(B,150,150);
        CHECK(expect(in,cycle));
        CHECK(quiet(in,200));
        list(other+";"+base+";"+third);
        CHECK(expect(in,cycle));
        list(base+";"+third+";"+other);
        CHECK(quiet(in,400));
        click(B,150,150);
        CHECK(expect(in,at(280,260)+" left+ "+at(280,260)+" left-"));

        // A different foreground process, a sheet or a change of host
        // selection cancels recovery. A delayed response cannot replay a click.
        list(other+";"+third+";"+base);
        write_file(g_dir/"front","0");
        settle(in);
        focus(s,B);
        click(B,150,150);
        CHECK(quiet(in));
        focus(s,A);
        key(s,'Z',true,0,A);
        key(s,'Z',false,0,A);
        proto::WindowActionEvent close{};
        close.window_id = A;
        close.action = static_cast<uint32_t>(proto::WindowActionKind::Close);
        CHECK(s.on_window_action(close));
        CHECK(quiet(in));
        write_file(g_dir/"front","100");
        list(other+";"+third+";"+base+";13|100|8|180|135|166|80|Finder|com.apple.finder");
        settle(in);
        focus(s,B);
        click(B,150,150);
        CHECK(quiet(in));
        list(other+";"+third+";"+base);
        settle(in);
        // Hold the sender inside an older QMP call. A click followed by
        // a different host selection must not leave a queued shortcut.
        stall = true;
        CHECK(move(s,A,40,120));
        CHECK(until([]{return blocked.load();},800));
        click(B,150,150);
        platform::sleep_ms(230);
        focus(s,A);
        stall = false;
        CHECK(expect(in,at(80,162)));
        CHECK(quiet(in,250));
        focus(s,B);
        click(B,150,150);
        CHECK(expect(in,cycle));
        focus(s,A);
        CHECK(quiet(in,190));
        list(other+";"+base+";"+third);
        CHECK(quiet(in,350));
        focus(s,B);
        click(B,150,150);
        CHECK(expect(in,cycle));
        CHECK(quiet(in,1700));
        list(other+";"+third+";"+base);
        CHECK(quiet(in,350));
    }
    std::printf("Finder focus and QMP trace: mask=%d failures=%d\n", int(mask), int(g_failed));
    reset();
    const int clients = vnc.clients.load();
    large_screen = true;
    CHECK(until([] { return resize_request.load() >= 0; }));
    CHECK(resize_request.load() == (platform::env("WSM_LAB_RFB") == "1" ? 0 : 1));
    std::printf("DesktopSize 2560x1440: incremental=%d\n", resize_request.load());
    if (platform::env("WSM_LAB_GEOMETRY") == "1") {
        // Same window, static pixels, same VNC connection. Only the logical
        // screen changes. Exercise the real reporter parser, crop and QMP path.
        int changes = 0;
        auto check_scale = [&](int sw, int sh, int x, int y, int w, int h) {
            write_file(g_dir/"say", "S " + std::to_string(sw) + " " + std::to_string(sh) + " 31 1");
            CHECK(until([] { return !fs::exists(g_dir/"say"); }));
            list("10|100|0|1344|756|1008|630|Finder|com.apple.finder");
            CHECK(until([&] {
                const auto a = window(A);
                if (a.w != w || a.h != h) return false;
                auto matches = [&](int col, int row) {
                    uint8_t want[3];
                    place_colour(x + col, y + row, want);
                    return std::memcmp(a.px.data() + (row * w + col) * 4, want, 3) == 0;
                };
                return matches(w/2, 0) && matches(w/2, h/2) && matches(w-1, h/2) && matches(w/2, h-1);
            }));
            const auto stats = s.latency_json();
            CHECK(stats.find("\"lab_sw\":" + std::to_string(sw) + ",\"lab_sh\":" + std::to_string(sh) + ",") != std::string::npos);
            ++changes;
            CHECK(stats.find("\"lab_source\":1,\"lab_changes\":" + std::to_string(changes) + ",") != std::string::npos);
            CHECK(stats.find("\"lab_fw\":2560,\"lab_fh\":1440,\"lab_resizes\":1}") != std::string::npos);
            settle(in);
            focus(s,A);
            click(A,504,315);
            const auto abs = "abs " + std::to_string(1848L * 32767 / (sw - 1)) + "," +
                             std::to_string(1071L * 32767 / (sh - 1));
            CHECK(expect(in,abs+" left+ "+abs+" left-"));
            std::printf("Logical %dx%d: crop %dx%d at %d,%d, %s, failures=%d\n",
                        sw, sh, w, h, x, y, abs.c_str(), g_failed);
        };
        check_scale(3360,1890,1024,576,768,480);
        write_file(g_dir/"say", "S 1 1 31 1");
        CHECK(until([] { return !fs::exists(g_dir/"say"); }));
        platform::sleep_ms(150);
        CHECK(s.latency_json().find("\"lab_sw\":3360,\"lab_sh\":1890,") != std::string::npos);
        check_scale(3840,2160,896,504,672,420);
        check_scale(3360,1890,1024,576,768,480);
    }
    CHECK(s.vnc_live() && vnc.clients.load() == clients);
    s.stop();
    CHECK(s.latency_json().find("lab_") == std::string::npos);
    fs::remove_all(g_dir);
    return g_failed ? 1 : 0;
}

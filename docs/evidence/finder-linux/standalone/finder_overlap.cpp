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

#include "wsm/ssh_tools.hpp"
#include "wsm/qmp_unix.hpp"
static FakeQmp in;
static std::atomic<bool> stall{false}, blocked{false};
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

int main(int argc, char** argv) {
    if (argc != 3) return 2;
    const bool mask = std::string(argv[1]) == "on";
    auto dir = (fs::temp_directory_path() / "wsm-overlap-XXXXXX").string();
    if (!::mkdtemp(dir.data())) return 2;
    g_dir = dir;
    auto root = g_dir / "root", vm = root / "runtime/reims-ctl/vms/wsm-default", cfg = root / "runtime/config";
    for (auto d : {g_dir/"bin", g_dir/"run", g_dir/"home", vm, cfg/"guest"}) fs::create_directories(d);
    std::string fake(kSsh);
    auto pos = fake.find("echo \"W ");
    if (pos == std::string::npos) return 2;
    fake.replace(pos, fake.find('\n', pos)-pos, R"SH(if grep -qxF 'var wsmFinderFocus = true;' "$d/reporter.js"; then echo "F $(cat "$d/front")"; fi
      current=$(cat "$d/list")
      if [[ "$current" == "$previous" ]]; then echo K; else echo "W $current"; fi
      previous=$current)SH");
    write_file(g_dir/"front", "100");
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
    const auto reporter = read_file(g_dir/"reporter.js");
    CHECK(!reporter.empty());
    CHECK((reporter.rfind("var wsmFinderFocus = true;\n",0) == 0) == mask);
    write_file(argv[2], reporter);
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
        CHECK(button(s,B,150,150,true,1));
        CHECK(button(s,B,150,150,false,1));
        CHECK(quiet(in,300));  // A covered right click cannot start recovery.
        CHECK(button(s,B,150,150,true,0,1));
        CHECK(button(s,B,150,150,false,0,1));
        CHECK(quiet(in,300));  // Neither can a modified left click.
        click(B,150,150);
        CHECK(expect(in,cycle));
        CHECK(quiet(in,1700));
        list(other+";"+third+";"+base);
        CHECK(quiet(in,350));
    }
    std::printf("Finder focus and QMP trace: mask=%d failures=%d\n", int(mask), int(g_failed));
    s.stop();
    fs::remove_all(g_dir);
    return g_failed ? 1 : 0;
}

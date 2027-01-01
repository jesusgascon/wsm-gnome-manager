'use strict';
// Run the actual reporter from the pinned, patched source with simulated macOS APIs.
// Node does not exercise the native JXA bridge or the real display server.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(process.argv[2], 'utf8');
const match = source.match(/kWindowScript = R"JXA\(([\s\S]*?)\)JXA"/);
assert.ok(match, 'Missing window reporter');
const reporter = new vm.Script(match[1], {filename: 'reporter.js'});

function run(desktop, {geometry = true, focus = false, cg = 'live', frozen = true, noVisible = false} = {}) {
    let tick = 0, dispatches = 0, cgReads = 0, failures = 0;
    const output = [];
    const original = {width: 3360, height: 1890};
    const enlarged = {width: 3840, height: 2160};
    const current = () => tick >= 40 && tick < 80 ? enlarged : original;
    const rect = size => ({origin: {x: 0, y: 0}, size: {...size}});
    const screen = {
        get frame() { return rect(frozen ? original : current()); },
        get visibleFrame() {
            if (noVisible) throw new Error('visibleFrame unavailable');
            const visible = this.frame;
            visible.size.height -= 31;
            return visible;
        }
    };
    const finder = 'com.apple.finder';
    const app = bundle => ({
        isNil: () => false, processIdentifier: 99,
        bundleIdentifier: {v: bundle, isNil: () => false}
    });
    const workspace = {
        desktopImageURLForScreen() {
            desktop.reads++;
            return desktop.image && {isNil: () => false, path: {v: desktop.image}};
        },
        setDesktopImageURLForScreenOptionsError(url) {
            desktop.writes++;
            desktop.image = url;
        },
        get frontmostApplication() {
            if (tick === 2) return null;
            if (tick === 3) throw new Error('frontmostApplication unavailable');
            return app(tick === 1 ? 'com.apple.notes' : finder);
        }
    };
    const $ = text => ({dataUsingEncoding: () => text});
    Object.assign($, {
        NSFileManager: {defaultManager: {
            createDirectoryAtPathWithIntermediateDirectoriesAttributesError() { desktop.dirs++; },
            fileExistsAtPath(path) { desktop.probes++; return desktop.file === path; }
        }},
        NSBitmapImageRep: {alloc: {
            initWithBitmapDataPlanesPixelsWidePixelsHighBitsPerSampleSamplesPerPixelHasAlphaIsPlanarColorSpaceNameBytesPerRowBitsPerPixel: () => ({
                setColorAtXY() {},
                representationUsingTypeProperties: () => ({
                    writeToFileAtomically(path) { desktop.creations++; desktop.file = path; }
                })
            })
        }},
        NSColor: {colorWithDeviceRedGreenBlueAlpha() {}},
        NSURL: {fileURLWithPath: path => path},
        NSFileHandle: {fileHandleWithStandardOutput: {writeData: line => output.push({tick, line: line.trim()})}},
        NSWorkspace: {sharedWorkspace: workspace},
        NSRunningApplication: {runningApplicationWithProcessIdentifier: () => app(finder)},
        NSPasteboard: {generalPasteboard: {stringForType: () => null}},
        NSDate: {dateWithTimeIntervalSinceNow: n => n},
        NSRunLoop: {currentRunLoop: {runUntilDate() { tick++; dispatches++; }}},
        NSScreen: {mainScreen: screen, screens: {objectAtIndex: index => index === 0 ? screen : null}},
        CGMainDisplayID: () => 1,
        CGDisplayBounds(id) {
            cgReads++;
            if (cg === 'missing' || (cg === 'interrupted' && tick >= 60 && tick < 80)) {
                failures++;
                throw new Error('CGDisplayBounds unavailable');
            }
            return id === 1 ? rect(current()) : null;
        },
        CGWindowListCopyWindowInfo: () => ({
            isNil: () => false,
            // Same windows across both transitions. A size change must force a fresh list.
            v: (tick < 4 ? [1, 2] : [2, 1]).map(n => ({
                kCGWindowNumber: n, kCGWindowOwnerPID: 99, kCGWindowOwnerName: 'Finder',
                kCGWindowLayer: 0, kCGWindowAlpha: 1,
                kCGWindowBounds: {X: 1, Y: 1, Width: 500, Height: 500}
            }))
        })
    });
    const globals = {
        ObjC: {import() {}, bindFunction() {}, unwrap: x => x.v, deepUnwrap: x => x.v},
        $, delay() { tick++; }
    };
    if (geometry) globals.wsmRefreshSize = true;
    if (focus) globals.wsmFinderFocus = true;
    if (desktop.keep) globals.wsmKeepWallpaper = true;
    reporter.runInNewContext(globals, {timeout: 10000});

    const sizes = output.filter(e => e.line.startsWith('S '));
    if (geometry) {
        const transitions = sizes.filter(({line}, i) =>
            !i || line.split(' ').slice(1, 3).join(' ') !== sizes[i-1].line.split(' ').slice(1, 3).join(' '));
        assert.deepEqual(transitions.map(e => e.line.split(' ').slice(1, 3).map(Number)),
                         [[3360, 1890], [3840, 2160], [3360, 1890]], 'Live size change and recovery');
        for (const [phase, event] of transitions.entries()) {
            assert.ok(event.tick >= 40 * phase && event.tick < 40 * (phase + 1), 'Late or premature size change');
            const next = output.find(e => e.tick === event.tick && (e.line === 'K' || e.line.startsWith('W ')));
            assert.ok(next && next.line.startsWith('W ') && output.indexOf(next) > output.indexOf(event),
                      'Missing fresh window list after size change');
        }
        for (const {line} of sizes) {
            assert.match(line, /^S \d+ \d+ \d+ [01]$/);
            assert.equal(line.at(-1), cg === 'missing' ? '0' : '1', 'Unexpected geometry source');
        }
        assert.ok(cgReads > 1);
        if (cg !== 'live') assert.ok(failures > 0, 'Missing CG exception coverage');
    } else {
        assert.deepEqual(sizes.map(e => e.line), ['S 3360 1890 31']);
        assert.equal(cgReads, 0);
    }

    assert.equal(tick, 11999);
    assert.equal(dispatches, geometry || focus ? 11999 : 0);
    const flags = output.filter(e => e.line.startsWith('F '));
    assert.equal(flags.length, focus ? 12000 : 0);
    if (focus) assert.deepEqual(flags.slice(0, 5).map(e => e.line), ['F 99', 'F 0', 'F 0', 'F 0', 'F 99']);
    for (const [i, {line}] of output.entries()) {
        if (line === 'K' || line.startsWith('W ')) assert.equal(output[i-1].line.startsWith('F '), focus);
    }
    assert.equal(output.at(-1).line, 'R');
    console.log('Reporter OK', {geometry, focus, cg, frozen, noVisible, keep: desktop.keep});
}

// Each run starts a new reporter, as on a handover or reconnection. Keep the
// simulated desktop across runs and change the user's choice between them.
for (const keep of [false, true]) {
    const flat = '/Users/wsm/Library/Application Support/WSM/backdrop.png';
    const desktop = {keep, image: 'A', dirs: 0, probes: 0, creations: 0, reads: 0, writes: 0};
    run(desktop);
    assert.equal(desktop.image, keep ? 'A' : flat);
    run(desktop, {focus: true});
    assert.equal(desktop.image, keep ? 'A' : flat);
    desktop.image = 'B';
    run(desktop, {cg: 'interrupted', focus: true});
    run(desktop, {cg: 'missing', frozen: false});
    assert.equal(desktop.image, keep ? 'B' : flat);
    desktop.image = null;
    run(desktop, {noVisible: true});
    assert.equal(desktop.image, keep ? null : flat);
    desktop.image = flat;
    run(desktop, {geometry: false, frozen: false});
    run(desktop, {geometry: false, focus: true, frozen: false});
    assert.equal(desktop.image, flat);  // An earlier selection cannot be recovered.
    assert.deepEqual([desktop.dirs, desktop.probes, desktop.creations, desktop.reads, desktop.writes],
                     keep ? [0, 0, 0, 0, 0] : [7, 7, 1, 7, 3]);
}

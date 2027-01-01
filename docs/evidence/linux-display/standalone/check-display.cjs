// SPDX-License-Identifier: Apache-2.0
// Test the exact script received by fake ssh. Node simulates the macOS APIs.
'use strict';
const fs = require('node:fs');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const dir = process.argv[2];
const live = process.env.WSM_TEST_MODE === 'live';
const reporter = new vm.Script(fs.readFileSync(dir+'/reporter.js', 'utf8'));
function run(mode) {
    let tick = 0, cgReads = 0, dispatches = 0;
    const sizes = [], phases = [[], [], []];
    const rect = big => ({origin: {x: 0, y: 0},
        size: big ? {width: 3840, height: 2160} : {width: 3360, height: 1890}});
    const enlarged = () => tick >= 40 && tick < 80;
    const screen = {
        get frame() { return rect(mode === 'fallback' && enlarged()); },
        get visibleFrame() {
            if (mode === 'no-visible') throw new Error('visibleFrame unavailable');
            const visible = this.frame;
            visible.size.height -= 31;
            return visible;
        }
    };
    let last;
    function writeData(line) {
        last = line.trim();
        if (last.startsWith('S ')) sizes.push([tick, last]);
        if ([0,40,80].includes(tick)) phases[tick/40].push(last);
    }
    const $ = text => ({dataUsingEncoding: () => text});
    Object.assign($, {
        NSFileHandle: {fileHandleWithStandardOutput: {writeData}},
        NSRunningApplication: {runningApplicationWithProcessIdentifier: () =>
            ({bundleIdentifier: {v:'com.apple.finder', isNil: () => false}})},
        NSPasteboard: {generalPasteboard: {stringForType: () => null}},
        NSDate: {dateWithTimeIntervalSinceNow: n => n},
        NSRunLoop: {currentRunLoop: {runUntilDate() { tick++; dispatches++; }}},
        NSScreen: {mainScreen: screen, screens: {objectAtIndex: () => screen}},
        CGMainDisplayID: () => 1,
        CGDisplayBounds() {
            cgReads++;
            if (mode === 'fallback' || (mode === 'interrupted' && tick >= 60 && tick < 80))
                throw new Error('Core Graphics unavailable');
            return rect(enlarged());
        },
        CGWindowListCopyWindowInfo: () => ({
            isNil: () => false,
            v: [{kCGWindowNumber: 10, kCGWindowOwnerPID: 100, kCGWindowOwnerName: 'Finder',
                 kCGWindowLayer: 0, kCGWindowAlpha: 1,
                 kCGWindowBounds: {X:1344, Y:756, Width:1008, Height:630}}]
        })
    });
    reporter.runInNewContext({
        ObjC: {import() {}, bindFunction() {}, unwrap: x => x.v, deepUnwrap: x => x.v},
        $, delay() { tick++; }
    }, {timeout: 10000});
    const menu = mode === 'no-visible' ? 0 : 31;
    const start = 'S 3360 1890 '+menu;
    assert.deepEqual(sizes, live ? [[0, start], [40, 'S 3840 2160 '+(mode === 'fallback' ? 31 : 0)], [80, start]]
                                 : [[0, start]]);
    assert.equal(tick, 11999);
    assert.equal(last, 'R');
    assert.equal(dispatches, live ? 11999 : 0);
    assert.equal(cgReads, live ? 3000 : 0);
    if (live) for (const phase of phases) {
        assert.match(phase[0], /^S /);
        assert.match(phase.at(-1), /^W /);
    }
    if (mode === 'frozen') phases.forEach((lines, index) =>
        fs.writeFileSync(dir+'/phase'+index, lines.join('\n')+'\n'));
    console.log(mode+' OK, size reports: '+sizes.map(pair => pair[1]).join(' / '));
}
run('frozen');
if (live) {
    run('fallback');
    run('interrupted');
    run('no-visible');
}

// SPDX-License-Identifier: Apache-2.0
// Check the exact script captured by fake SSH. AppKit / JXA are simulated.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const enabled = process.argv[3] === 'on';
const lines = [];
let tick = 0, dispatches = 0;
const finder = 'com.apple.finder';
const app = bundle => ({
    isNil: () => false, processIdentifier: 100,
    bundleIdentifier: {v: bundle, isNil: () => false}
});
const screen = {
    frame: {size: {width: 800, height: 600}},
    visibleFrame: {origin: {y: 0}, size: {height: 576}}
};
const $ = text => ({dataUsingEncoding: () => text});
Object.assign($, {
    NSFileHandle: {fileHandleWithStandardOutput: {writeData: line => lines.push(line.trim())}},
    NSWorkspace: {sharedWorkspace: {
        get frontmostApplication() {
            if (tick === 2) return null;
            if (tick === 3) throw new Error('Foreground unavailable');
            return app(tick === 1 ? 'com.apple.notes' : finder);
        }
    }},
    NSRunningApplication: {runningApplicationWithProcessIdentifier: () => app(finder)},
    NSPasteboard: {generalPasteboard: {stringForType: () => null}},
    NSDate: {dateWithTimeIntervalSinceNow: n => n},
    NSRunLoop: {currentRunLoop: {runUntilDate() { tick++; dispatches++; }}},
    NSScreen: {mainScreen: screen},
    CGWindowListCopyWindowInfo: () => ({
        isNil: () => false,
        v: (tick < 4 ? [10, 11] : [11, 10]).map(n => ({
            kCGWindowNumber: n, kCGWindowOwnerPID: 100, kCGWindowOwnerName: 'Finder',
            kCGWindowLayer: 0, kCGWindowAlpha: 1,
            kCGWindowBounds: {X: 40, Y: 42, Width: 560, Height: 420}
        }))
    })
});
const script = new vm.Script(fs.readFileSync(process.argv[2], 'utf8'));
script.runInNewContext({
    ObjC: {import() {}, bindFunction() {}, unwrap: x => x.v, deepUnwrap: x => x.v},
    $, delay() { tick++; }
}, {timeout: 10000});
assert.equal(tick, 11999);
assert.equal(dispatches, enabled ? 11999 : 0);
const samples = lines.filter(line => line.startsWith('F '));
assert.equal(samples.length, enabled ? 12000 : 0);
if (enabled) assert.deepEqual(samples.slice(0, 5), ['F 100', 'F 0', 'F 0', 'F 0', 'F 100']);
const windows = lines.filter(line => line.startsWith('W '));
assert.match(windows[0], /^W 11\|100\|.*;10\|100\|/);
assert.match(windows[1], /^W 10\|100\|.*;11\|100\|/);
for (const [i, line] of lines.entries()) {
    if (line === 'K' || line.startsWith('W ')) assert.equal(lines[i-1].startsWith('F '), enabled);
}
assert.equal(lines.at(-1), 'R');
console.log('Reporter passed, Finder samples:', samples.length);

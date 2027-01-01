// SPDX-License-Identifier: Apache-2.0
'use strict';
// Run only a trusted WSM reporter. Node's vm module is not a security sandbox.
// The script includes any flags sent by the host. The test only mocks macOS APIs.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const [file, mode] = process.argv.slice(2);
assert.ok(file && ['keep', 'default'].includes(mode),
          'Usage: node check-wallpaper.cjs reporter.js keep|default');
const reporter = new vm.Script(fs.readFileSync(file, 'utf8'), {filename: file});
const keep = mode === 'keep';
const flat = '/Users/wsm/Library/Application Support/WSM/backdrop.png';
const calls = {dirs: 0, probes: 0, creations: 0, reads: 0, writes: 0};
let image, png;

const files = {
    createDirectoryAtPathWithIntermediateDirectoriesAttributesError() { calls.dirs++; },
    fileExistsAtPath(path) { calls.probes++; return path === png; }
};
const bitmap = {
    setColorAtXY() {},
    representationUsingTypeProperties() {
        return {writeToFileAtomically(path) { calls.creations++; png = path; }};
    }
};
const workspace = {
    desktopImageURLForScreen() {
        calls.reads++;
        return image && {isNil: () => false, path: image};
    },
    setDesktopImageURLForScreenOptionsError(url) {
        calls.writes++;
        image = url;
    }
};

// Each handover gets a fresh JS context but retains the simulated desktop.
function launch() {
    const before = image;
    let samples = 0, last;
    const $ = text => ({dataUsingEncoding: () => text});
    Object.assign($, {
        NSFileManager: {defaultManager: files},
        NSBitmapImageRep: {alloc: {
            initWithBitmapDataPlanesPixelsWidePixelsHighBitsPerSampleSamplesPerPixelHasAlphaIsPlanarColorSpaceNameBytesPerRowBitsPerPixel: () => bitmap
        }},
        NSColor: {colorWithDeviceRedGreenBlueAlpha() {}},
        NSURL: {fileURLWithPath: path => path},
        NSWorkspace: {sharedWorkspace: workspace},
        NSScreen: {mainScreen: {
            frame: {size: {width: 1920, height: 1080}},
            visibleFrame: {origin: {y: 0}, size: {height: 1049}}
        }},
        NSFileHandle: {fileHandleWithStandardOutput: {writeData(line) { last = line.trim(); }}},
        NSPasteboard: {generalPasteboard: {stringForType: () => null}},
        CGWindowListCopyWindowInfo() { samples++; return null; }
    });
    const ObjC = {import() {}, bindFunction() {}, unwrap: x => x};
    reporter.runInNewContext({$, ObjC, delay() {}}, {timeout: 10000});
    assert.equal(samples, 12000);
    assert.equal(last, 'R');
    assert.equal(image, keep ? before : flat);
}

// A and B span two launches each. Also cover an unset image and a backdrop
// already applied by WSM. The opt-in cannot recover a previously lost image.
for (const choice of ['A', 'B', null, flat]) {
    image = choice;
    launch();
    if (choice !== null) launch();
}
assert.equal(png, keep ? undefined : flat);
assert.deepEqual(calls, keep
    ? {dirs: 0, probes: 0, creations: 0, reads: 0, writes: 0}
    : {dirs: 7, probes: 7, creations: 1, reads: 7, writes: 3});
console.log(mode, '7 reporter launches passed', calls);

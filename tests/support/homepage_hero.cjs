// Drive the shipped animation's controls without a browser or a real clock.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const effects = [];
let intersect, click, change;
const motion = {matches: false, addEventListener(type, fn) { change = fn; }};
const button = {hidden: true, dataset: {}, setAttribute() {}, addEventListener(type, fn) { click = fn; }};
const scene = {
  querySelector() { return this; },
  getTotalLength() { return 1; },
  getPointAtLength(x) { return {x, y: 0}; },
  animate(frames, timing) {
    assert.ok(timing.easing, 'the first visit may still have the previous shared stylesheet');
    if (Array.isArray(frames)) {
      for (const frame of frames) if ('easing' in frame) assert.ok(frame.easing);
    }
    const animation = {
      timing, currentTime: 0,
      pause() { this.running = false; },
      play() { this.running = true; },
      cancel() { this.running = false; this.currentTime = null; }
    };
    effects.push(animation);
    return animation;
  }
};
class IntersectionObserver {
  constructor(fn) { intersect = ratio => fn([{intersectionRatio: ratio}]); }
  observe(target) { assert.equal(target, scene); }
}
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), {
  window: {IntersectionObserver}, IntersectionObserver,
  document: {querySelector: s => s === '.transport' ? button : scene, addEventListener() {}},
  getComputedStyle: () => ({getPropertyValue: () => ''}),
  matchMedia: () => motion
});
const camera = effects.find(a => a.onfinish);
assert.equal(camera.running, false);
intersect(1); // No scroll event is needed.
assert.equal(button.textContent, 'Pause');
assert.equal(camera.timing.duration, 4800);
camera.currentTime = 1200;
intersect(0);
assert.equal(camera.running, false);
intersect(1);
assert.equal(camera.running, true);
assert.equal(camera.currentTime, 1200);
click();
intersect(0);
intersect(1);
assert.equal(camera.running, false, 'manual pause survives leaving the hero');
click();
camera.onfinish();
intersect(0);
intersect(1);
assert.equal(button.textContent, 'Replay');
click();
assert.equal(camera.currentTime, 0);
motion.matches = true;
change();
intersect(1);
assert.ok(effects.every(a => !a.running));

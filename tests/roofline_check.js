// SPDX-License-Identifier: MIT
// Checks for eaveluxos/static/roofline.js, run by tests/test_roofline.py with Node.
'use strict';
const assert = require('assert');
const RL = require('../eaveluxos/static/roofline.js');

// A synthetic gable: bright sky above a dark house whose roofline peaks in the middle.
const w = 200, h = 150, data = new Uint8ClampedArray(w * h * 4);
const roofY = x => 40 + Math.abs(x - w / 2) * 0.5;               // 40 at the peak, 90 at the edges
for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
  const i = (y * w + x) * 4, v = y < roofY(x) ? 210 : 40;
  data[i] = data[i + 1] = data[i + 2] = v; data[i + 3] = 255;
}
const res = RL.detectRoofline({ data, width: w, height: h });
assert.strictEqual(res.quality, 'strong', res.message);
assert(res.points.length >= 3 && res.points.length <= 60, 'simplified to a few points');
for (const [px, py] of res.points) {
  const x = px / 100 * (w - 1), y = py / 100 * (h - 1);
  assert(Math.abs(y - roofY(x)) <= 4, `point ${px},${py} is on the roofline`);
}
const peak = res.points.reduce((a, b) => (b[1] < a[1] ? b : a));
assert(Math.abs(peak[0] - 50) < 5, 'peak near the middle');

// A blank photo gives no suggestion; bad input is refused.
const flat = new Uint8ClampedArray(w * h * 4).fill(128);
assert.deepStrictEqual(RL.detectRoofline({ data: flat, width: w, height: h }).points, []);
assert.throws(() => RL.detectRoofline({ data, width: w, height: h }, { top: 50, bottom: 55 }), /10%/);
assert.throws(() => RL.detectRoofline({ data: new Uint8ClampedArray(16), width: 2, height: 2 }), /Unsupported/);

// 4.45.9: the topmost clear edge, not the strongest one; thin lines don't count.
{
  const W = 320, H = 214, roof = x => 40 + Math.abs(x - W / 2) * 54 / (W / 2);      // 18.7% to 43.9% down
  const draw = f => { const d = new Uint8ClampedArray(W * H * 4);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const v = f(x, y); d.set([v, v, v, 255], (y * W + x) * 4); }
    return { data: d, width: W, height: H }; };
  const house = (sky, rf, wall, lawn) => (x, y) => y < roof(x) ? sky : y < 100 ? rf : y < 154 ? wall : lawn;
  const noisy = (f, a) => (x, y) => f(x, y) + ((x * 7919 + y * 104729) % (2 * a + 1)) - a;
  const scenes = {
    'a darker lawn below (the strongest edge)': house(200, 120, 150, 40),
    'night: dark sky, lit house, dark lawn': house(15, 110, 140, 20),
    'a wire across the sky': (x, y) => (y === 20 || y === 21) ? 60 : house(200, 120, 150, 40)(x, y),
    'a noisy photo': noisy(house(200, 120, 150, 40), 12),
    'a bright porch roof below': (x, y) => (y >= 128 && y < 134) ? 250 : house(200, 120, 150, 60)(x, y),
    'nothing else in the photo': house(200, 120, 150, 150),
  };
  for (const [name, f] of Object.entries(scenes)) {
    const r = RL.detectRoofline(draw(f)), ys = r.points.map(p => p[1]);
    assert.strictEqual(r.quality, 'strong', name);
    assert(Math.min(...ys) > 17 && Math.min(...ys) < 21 && Math.max(...ys) > 42 && Math.max(...ys) < 46, `${name}: traced ${Math.min(...ys)}..${Math.max(...ys)}, the roof is 18.7..43.9`);
  }
  // a flat roof low in the band, with nothing above it, is still found
  const flatRoof = RL.detectRoofline(draw((x, y) => y < 120 ? 200 : y < 150 ? 90 : 40)).points.map(p => p[1]);
  assert(flatRoof.every(y => Math.abs(y - 56.1) < 1.5), 'flat roof at 56%');
  // only a wire in the sky: no roof edge to suggest (it was traced, "strong")
  assert.deepStrictEqual(RL.detectRoofline(draw((x, y) => (y === 60 || y === 61) ? 40 : 200)).points, []);
}

// 4.45.9: validSection checks the wire-only list and the bulbs, as the server does.
{
  const sec = extra => ({ id: 'a', kind: 'edge', points: [[0, 0], [50, 10], [100, 0]], ...extra });
  for (const good of [{}, { wire: [] }, { wire: [0, 1] }, { bulbs: { from: 1, to: 92 } }, { bulbs: null }]) assert(RL.validSection(sec(good)), JSON.stringify(good));
  for (const bad of [{ wire: [2] }, { wire: [-1] }, { wire: [0, 0] }, { wire: ['0'] }, { wire: [0.5] }, { wire: 'x' },
    { bulbs: { from: 1 } }, { bulbs: { from: 0, to: 5 } }, { bulbs: { from: 1, to: 10001 } }, { bulbs: { from: 1, to: 2, x: 1 } }, { bulbs: [1, 2] }])
    assert(!RL.validSection(sec(bad)), JSON.stringify(bad));
}

// Wire-only marks follow inserted and deleted points.
assert.deepStrictEqual(RL.insertWirePoint([1], 2, 4), [1, 2]);   // split a wire-only stretch: both halves stay wire
assert.deepStrictEqual(RL.insertWirePoint([2], 1, 4), [3]);
assert.deepStrictEqual(RL.deleteWirePoint([0, 2], 1, 4), [0, 1]);
assert.deepStrictEqual(RL.roofSegments({ points: [[0, 0], [1, 1], [2, 2]], wire: [1] }).map(s => s.lit), [true, false]);

// Flat diagram: every side, escaped names, pins with bulb numbers.
const svg = RL.flatHouseSvg([{ id: 'front', name: 'Front <&>' }, { id: 'shed', name: 'Shed' }],
  { front: [{ id: 'a', kind: 'ridge', points: [[0, 50], [50, 10], [100, 50]], wire: [1] }] },
  [{ name: 'Peak "A"', bulb: 42, side: 'front', x: .5, y: .1 }]);
assert(svg.startsWith('<svg') && svg.includes('Front &lt;&amp;&gt;') && !svg.includes('<&>'));
assert(svg.includes('Peak &quot;A&quot; · 42') && svg.includes('No roofline traced yet') && svg.includes('stroke-dasharray'));
assert(RL.validSection({ id: 'a', kind: 'edge', points: [[0, 0], [100, 100]] }));
assert(!RL.validSection({ id: 'a', kind: 'edge', points: [[0, 0], [101, 0]] }));
console.log('roofline ok');

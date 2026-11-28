/* SPDX-License-Identifier: MIT
   Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)

   Colors from a photo (4.33): the main colors of a picture (a sunset, a team
   jersey, your front door), ready for a pattern. Everything happens in the
   browser: the photo is never uploaded or kept. Plain logic, tested with
   Node: pixels in, 2 to 8 colors out (k-means, seeded the same way every
   time, so the same photo always gives the same colors). Works as a plain
   <script> (window.Palette) and as a Node module (tests). */
(function (root) {
  'use strict';

  const hex = ([r, g, b]) => '#' + [r, g, b].map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('').toUpperCase();
  const d2 = (a, b) => (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2;

  /* Every `step`-th pixel of RGBA data, without the nearly black ones (a dark
     gap on the lights, not a color) and the see-through ones. */
  function sample(rgba, max = 6000) {
    const n = Math.floor(rgba.length / 4), step = Math.max(1, Math.ceil(n / max)), out = [];
    for (let i = 0; i < n; i += step) {
      const r = rgba[i * 4], g = rgba[i * 4 + 1], b = rgba[i * 4 + 2], a = rgba[i * 4 + 3];
      if (a < 128 || Math.max(r, g, b) < 40) continue;
      out.push([r, g, b]);
    }
    return out;
  }

  /* k groups of alike colors: [{c: [r, g, b], n}] biggest first. */
  function kmeans(px, k, rounds = 12) {
    if (!px.length) return [];
    k = Math.max(1, Math.min(k, px.length));
    // Seeds: the mean, then each time the pixel farthest from every seed so
    // far (no randomness: the same photo, the same colors).
    const mean = [0, 1, 2].map(j => px.reduce((s, p) => s + p[j], 0) / px.length);
    let cs = [px.reduce((best, p) => d2(p, mean) < d2(best, mean) ? p : best, px[0]).slice()];
    while (cs.length < k) {
      let far = null, fd = -1;
      for (const p of px) { const d = Math.min(...cs.map(c => d2(p, c))); if (d > fd) { fd = d; far = p; } }
      if (fd <= 0) break;
      cs.push(far.slice());
    }
    let groups = [];
    for (let r = 0; r < rounds; r++) {
      groups = cs.map(() => ({ s: [0, 0, 0], n: 0 }));
      for (const p of px) {
        let bi = 0, bd = Infinity;
        for (let i = 0; i < cs.length; i++) { const d = d2(p, cs[i]); if (d < bd) { bd = d; bi = i; } }
        const g = groups[bi]; g.s[0] += p[0]; g.s[1] += p[1]; g.s[2] += p[2]; g.n++;
      }
      let moved = false;
      cs = cs.map((c, i) => {
        const g = groups[i]; if (!g.n) return c;
        const m = g.s.map(v => v / g.n);
        if (d2(m, c) > 1) moved = true;
        return m;
      });
      if (!moved) break;
    }
    return cs.map((c, i) => ({ c, n: groups[i] ? groups[i].n : 0 })).filter(g => g.n).sort((a, b) => b.n - a.n);
  }

  /* Groups that look alike are one color (their shares added, the color
     between them), so a jersey's green in light and shadow is one green.
     Colors stay as in the photo: a dark team green stays that green. */
  function merge(groups, total) {
    const out = [];
    for (const g of groups) {
      const o = out.find(x => d2(x.c, g.c) < 45 ** 2);
      if (o) { o.c = o.c.map((v, j) => (v * o.n + g.c[j] * g.n) / (o.n + g.n)); o.n += g.n; }
      else out.push({ c: g.c.slice(), n: g.n });
    }
    return out.sort((a, b) => b.n - a.n).map(x => ({ c: x.c, share: total ? x.n / total : 0 }));
  }

  /* The main colors of RGBA pixel data: [{hex, share}], 2 to 8 (fewer for a
     plain picture), the most used first. */
  function colors(rgba, k = 4) {
    k = Math.max(2, Math.min(8, Math.round(k) || 4));
    const px = sample(rgba);
    if (!px.length) return [];
    // A few extra groups, then the ones that look alike are merged away.
    const groups = kmeans(px, Math.min(k + 2, 10));
    return merge(groups, px.length).slice(0, k).map(x => ({ hex: hex(x.c), share: Math.round(x.share * 100) / 100 }));
  }

  /* A pattern from the colors: each color's bulbs by how much of the photo
     it is (1 to 10 bulbs, at least 2 each), standing still. */
  function pattern(cols, label = 'From a photo') {
    const counts = cols.map(c => Math.max(2, Math.min(10, Math.round((c.share || 0) * 16))));
    return { label: String(label).slice(0, 40), colors: cols.map(c => c.hex), counts, custom_mode: 0, brightness: 200, speed: 100 };
  }

  const api = { colors, pattern, sample, kmeans, hex };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.Palette = api;
})(typeof window !== 'undefined' ? window : globalThis);

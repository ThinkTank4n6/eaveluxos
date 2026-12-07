/* SPDX-License-Identifier: MIT
   Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)

   Combine patterns by zone (4.7): one pattern that lays a different pattern's
   colors along each zone of the house, for example Christmas on the garage,
   Thanksgiving on the main roof and American Flag on the porch.

   A controller shows one pattern at a time: at most 30 color blocks (each up
   to 90 bulbs here, as everywhere in the designer) with one motion and speed.
   So each zone's pattern is repeated along that zone only, and when the whole
   would need more than 30 blocks, the busiest zone's colors are made longer
   (each color 2, 3, ... times as many bulbs) until it fits. The colors and
   their order stay; a pattern with many small colors gets chunkier.

   A controller also has one brightness. A zone whose pattern is dimmer than
   the brightest one is darkened to match its own brightness, as Paint by
   zone does.

   Plain logic, tested with Node. Works as a plain <script> (window.ZoneMix)
   and as a Node module (tests). */
(function (root) {
  'use strict';

  const OFF = 'off';

  function dim(hex, factor) {
    if (hex === OFF || factor >= 1) return hex;
    const n = parseInt(hex.slice(1), 16);
    const ch = s => Math.round(((n >> s) & 255) * factor);
    return '#' + [16, 8, 0].map(s => ch(s).toString(16).padStart(2, '0')).join('').toUpperCase();
  }

  /* [color, count] runs that repeat a pattern's colors along len bulbs, each
     color k times as long. */
  function tile(pick, len, k) {
    const seq = pick.colors.map((c, i) => [c, (Number(pick.counts[i]) || 0) * k]).filter(([, n]) => n > 0);
    if (!seq.length) return [[OFF, len]];
    const out = [];
    for (let left = len, i = 0; left > 0; i = (i + 1) % seq.length) {
      const n = Math.min(left, seq[i][1]);
      out.push([seq[i][0], n]);
      left -= n;
    }
    return out;
  }

  function merge(runs) {
    const out = [];
    for (const [c, n] of runs) {
      if (out.length && out[out.length - 1][0] === c) out[out.length - 1][1] += n;
      else out.push([c, n]);
    }
    return out;
  }

  const blocks = (runs, perSlot) => runs.reduce((t, [, n]) => t + Math.ceil(n / perSlot), 0);

  /* zones: [{start, end}] (later ones win where they overlap); picks: one per
     zone, {colors, counts, brightness} or null (that zone shows the rest);
     base: 'off' or a color for everything else. Returns {segs, brightness,
     stretched: {zoneIndex: k}}; throws when even one block per zone is too
     many. */
  function combine({ zones, picks, base = OFF, total, maxSlots = 30, perSlot = 90 }) {
    if (!(total >= 1)) throw new Error('No bulbs to combine on.');
    const owner = new Array(total).fill(-1);
    zones.forEach((z, i) => {
      if (!picks[i]) return;
      for (let b = Math.max(1, z.start); b <= Math.min(total, z.end); b++) owner[b - 1] = i;
    });
    if (!owner.some(o => o >= 0)) {
      // Review #4 (4.7): zones saved when the house had more bulbs
      throw new Error(picks.some(Boolean) ? `The chosen zones are outside the ${total} bulbs the lights have now. Check them on the House tab.`
        : 'Choose a pattern for at least one zone.');
    }
    const regions = [];
    owner.forEach((o, b) => {
      const r = regions[regions.length - 1];
      if (r && r.owner === o) r.len++;
      else regions.push({ owner: o, start: b + 1, len: 1 });
    });
    const used = [...new Set(owner.filter(o => o >= 0))];
    const top = Math.max(...used.map(i => Number(picks[i].brightness ?? 255)), 1);
    const shaded = {};
    for (const i of used) {
      const f = Number(picks[i].brightness ?? 255) / top;
      shaded[i] = { ...picks[i], colors: picks[i].colors.map(c => c === OFF ? OFF : dim(String(c).toUpperCase(), f)) };
    }
    const k = Object.fromEntries(used.map(i => [i, 1]));
    // 4.12: a zone that runs the other way starts its pattern from its last bulb
    const run = (r) => { const t = tile(shaded[r.owner], r.len, k[r.owner]); return zones[r.owner].reverse ? t.reverse() : t; };
    const build = () => merge(regions.flatMap(r => r.owner < 0 ? [[base, r.len]] : run(r)));
    const zoneBlocks = i => regions.filter(r => r.owner === i).reduce((t, r) => t + blocks(merge(tile(shaded[i], r.len, k[i])), perSlot), 0);
    const floor = i => regions.filter(r => r.owner === i).reduce((t, r) => t + Math.ceil(r.len / perSlot), 0);
    let runs = build();
    while (blocks(runs, perSlot) > maxSlots) {
      // Stretch the zone using the most blocks that can still give some up.
      const can = used.filter(i => zoneBlocks(i) > floor(i));
      if (!can.length) {
        throw new Error(`That needs ${blocks(runs, perSlot)} color blocks even with one color per zone, but a controller ` +
          `allows ${maxSlots}. Use fewer zones, or let some show the rest.`);
      }
      const i = can.reduce((a, b) => zoneBlocks(b) > zoneBlocks(a) ? b : a);
      k[i]++;
      runs = build();
    }
    const segs = [];
    for (const [c, n] of runs) for (let left = n; left > 0; left -= perSlot) segs.push({ c, n: Math.min(perSlot, left) });
    const stretched = Object.fromEntries(Object.entries(k).filter(([, v]) => v > 1).map(([i, v]) => [i, v]));
    return { segs, brightness: top, stretched };
  }

  /* 4.43: a zone for each port ("Port 1", "Port 2", ...) from the bulb
     numbers each controller's ports already have (Setup › Lights &
     controller), so Combine patterns by zone can give each port its own
     pattern. devices: [{id, name, ports: [{id 0-3, start, end, unused,
     set_here}]}]. owned: give each zone its controller (two or more
     controllers); with one, zones are the house's, as saved by hand.
     zones: the zones already saved. Returns {add, skipped}: add is new
     zones, in port order; skipped says which ports weren't added and why
     (kind: empty, unset, big, named or same).
     Never replaces or renames a zone that is already there. */
  function portZones({ devices, zones = [], owned = false, maxBulb = 10000 }) {
    const add = [], skipped = [];
    const all = () => [...zones, ...add];
    const key = z => `${String(z.name).trim().toLowerCase()}\u0000${z.device || ''}`;
    for (const d of devices || []) {
      const ports = (d.ports || []).filter(p => Number.isInteger(p.id) && p.id >= 0 && p.id <= 3)
        .slice().sort((a, b) => a.id - b.id);
      const live = p => !p.unused && Number.isInteger(p.start) && Number.isInteger(p.end) && p.start > 0 && p.end >= p.start;
      const who = owned ? ` on ${d.name || 'a controller'}` : '';
      for (const p of ports) {
        const label = `Port ${p.id + 1}`;
        if (!live(p)) {
          skipped.push({ device: d.id, port: p.id + 1, kind: 'empty', why: `${label}${who} ${p.unused ? 'is marked Not connected' : 'has no bulb numbers'}` });
          continue;
        }
        // A port that was never set up reads 1-600 (as Setup › Lights & controller says)
        if (p.start === 1 && p.end === 600 && !p.set_here && ports.some(q => q !== p && live(q) && q.end < 600)) {
          skipped.push({ device: d.id, port: p.id + 1, kind: 'unset', why: `${label}${who} reads bulbs 1–600, which usually means it was never set up` });
          continue;
        }
        if (p.end > maxBulb) { skipped.push({ device: d.id, port: p.id + 1, kind: 'big', why: `${label}${who} goes past bulb ${maxBulb}` }); continue; }
        const z = { name: label, start: p.start, end: p.end, ...(owned ? { device: d.id } : {}) };
        // Zones for every controller (no device) cover this controller too
        const mine = x => !x.device || !z.device || x.device === z.device;
        const named = all().find(x => key(x) === key(z));
        if (named) {
          skipped.push({ device: d.id, port: p.id + 1, kind: 'named', why: named.start === z.start && named.end === z.end
            ? `${label}${who} already has a zone` : `there's already a zone named “${named.name}”${who} (bulbs ${named.start}–${named.end})` });
          continue;
        }
        const same = all().find(x => mine(x) && x.start === z.start && x.end === z.end && (x.device || '') === (z.device || ''));
        if (same) {
          skipped.push({ device: d.id, port: p.id + 1, kind: 'same', why: `${label}${who} has the same bulbs as “${same.name}”` });
          continue;
        }
        add.push(z);
      }
    }
    return { add, skipped };
  }

  const api = { combine, tile, dim, portZones, OFF };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.ZoneMix = api;
})(typeof window !== 'undefined' ? window : globalThis);

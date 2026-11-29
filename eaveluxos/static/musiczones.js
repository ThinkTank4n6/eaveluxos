/* SPDX-License-Identifier: MIT
   Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)

   Music sync 2.0 (4.13): zones that follow the music. Each zone of the house
   follows the bass, the mids, the treble or the beat, in its own color,
   shown as a glow (the whole zone brightens with it) or a meter (it fills
   along the zone, from its first bulb, or its last if it runs the other
   way). Everything else is dark or a color of your choice.

   frame() turns the music now into one pattern (at most 30 color blocks of
   up to perSlot bulbs, like any pattern of your own colors), which the app
   shows live on the controller. Levels are rounded to a few steps, so a
   frame only differs from the last when something visible changed.

   Plain logic, tested with Node. Works as a plain <script> (window.MusicZones)
   and as a Node module (tests). */
(function (root) {
  'use strict';

  const FOLLOWS = ['bass', 'mid', 'treble', 'beat', 'off'];
  const SHOWS = ['glow', 'meter'];
  const GLOW_STEPS = 8, METER_STEPS = 10;

  const hex = c => /^#[0-9A-Fa-f]{6}$/.test(String(c)) ? String(c).toUpperCase() : '#000000';
  function dim(c, k) {
    const n = parseInt(hex(c).slice(1), 16);
    return '#' + [16, 8, 0].map(s => Math.round(((n >> s) & 255) * k).toString(16).padStart(2, '0')).join('').toUpperCase();
  }

  /* zones: the House tab's zones (for one controller); maps: [{zone (its
     index), follows, shows, color}]; base: '#000000' or a color for the rest;
     music: {bass, mid, treble, pulse} (0-1). Returns {colors, counts, key}. */
  function frame({ zones, maps, base = '#000000', total, music, perSlot = 90, maxSlots = 30 }) {
    if (!(total >= 1)) throw new Error('The number of bulbs isn’t known yet.');
    const px = new Array(total).fill(hex(base));
    for (const m of maps || []) {
      const z = zones[m.zone];
      if (!z || !FOLLOWS.includes(m.follows) || m.follows === 'off') continue;
      const a = Math.max(1, z.start), b = Math.min(total, z.end);
      if (a > b) continue;
      const v = Math.max(0, Math.min(1, m.follows === 'beat' ? +music.pulse || 0 : +music[m.follows] || 0));
      if (m.shows === 'meter') {
        const len = b - a + 1, lit = Math.round(Math.round(v * METER_STEPS) / METER_STEPS * len);
        for (let i = 0; i < len; i++) {
          const on = z.reverse ? i >= len - lit : i < lit;
          px[a - 1 + i] = on ? hex(m.color) : '#000000';
        }
      } else {
        const c = dim(m.color, Math.round(v * GLOW_STEPS) / GLOW_STEPS);
        for (let i = a; i <= b; i++) px[i - 1] = c;
      }
    }
    const colors = [], counts = [];
    for (const c of px) {
      const k = colors.length - 1;
      if (k >= 0 && colors[k] === c && counts[k] < perSlot) counts[k]++;
      else { colors.push(c); counts.push(1); }
    }
    if (colors.length > maxSlots) throw new Error(`That needs ${colors.length} color blocks; a controller takes ${maxSlots}. Use fewer zones or fewer meters.`);
    return { colors, counts, key: colors.map((c, i) => c + counts[i]).join('') };
  }

  /* The most color blocks these choices can need (each meter half full, each
     glow lit), to say before a show whether it fits. */
  function worst({ zones, maps, base, total, perSlot = 90 }) {
    const half = { bass: 0.5, mid: 0.5, treble: 0.5, pulse: 0.5 };
    try { return frame({ zones, maps, base, total, music: half, perSlot, maxSlots: Infinity }).colors.length; }
    catch { return Infinity; }
  }

  /* 4.34: one of your own patterns, to the music. Its colors and bulb counts
     as saved (repeating along the roofline, as always); its brightness
     follows how loud the music is (never below `floor`, so it doesn't go
     dark in a quiet bit; 4.34.1: half, as a quarter looked off in daylight
     on Chris's lights), and `offset` (bulbs) moves it along the roofline:
     the page adds a step on each beat. colors/counts as in the pattern;
     music as above. Returns {colors, counts, key}. */
  const LEVEL_STEPS = 8;
  function level(music, floor = 0.5) {
    const m = music || {};
    const v = Math.max(0, Math.min(1, Math.max(+m.bass || 0, +m.mid || 0, (+m.treble || 0) * 0.8, +m.pulse || 0)));
    return floor + (1 - floor) * Math.round(v * LEVEL_STEPS) / LEVEL_STEPS;
  }
  function patternFrame({ colors, counts, music, offset = 0, floor = 0.5, maxSlots = 30 }) {
    if (!Array.isArray(colors) || !colors.length || !Array.isArray(counts) || counts.length !== colors.length)
      throw new Error('Choose one of your patterns first.');
    const cs = colors.map(hex), ns = counts.map(n => Math.max(1, Math.min(90, Math.round(+n) || 1)));
    const period = ns.reduce((a, b) => a + b, 0);
    let off = ((Math.round(+offset) || 0) % period + period) % period;
    // Where the roofline starts in the pattern: block i, `into` bulbs in.
    let i = 0, into = off;
    while (into >= ns[i]) { into -= ns[i]; i = (i + 1) % ns.length; }
    // Splitting a block in two needs one more slot: with a full pattern, move by whole blocks instead.
    if (into && cs.length >= maxSlots) into = 0;
    const outC = [], outN = [];
    const add = (c, n) => { const k = outC.length - 1; if (k >= 0 && outC[k] === c) outN[k] += n; else { outC.push(c); outN.push(n); } };
    const k = level(music, floor);
    for (let j = 0; j < ns.length; j++) {
      const b = (i + j) % ns.length;
      add(dim(cs[b], k), j === 0 ? ns[b] - into : ns[b]);
    }
    if (into) add(dim(cs[i], k), into);
    // A block may now be longer than a slot holds (two of the same color met): split it again.
    const fc = [], fn = [];
    outC.forEach((c, j) => { let n = outN[j]; while (n > 0) { const take = Math.min(90, n); fc.push(c); fn.push(take); n -= take; } });
    if (fc.length > maxSlots) throw new Error(`That pattern needs ${fc.length} color blocks; a controller takes ${maxSlots}.`);
    return { colors: fc, counts: fn, key: fc.map((c, j) => c + fn[j]).join('') };
  }
  /* 4.34.1: the brightness to send. A show goes out as about 4 to 8 still
     pictures a second, so brightness that simply follows the loudness looked
     still (Chris, Nov 29: "the lights weren't dancing"): steady music keeps
     the loudness high, and a beat's flash fades in a tenth of a second,
     between two pictures. So each beat is a full-brightness picture
     (`beat`: a beat since the last picture) and between beats it rests at
     40% to 75% with the loudness: a pump on every beat. While nothing has
     been heard for `quietMs` (the sound isn't reaching the page, or a gap
     between songs) it's full, so the pattern always shows. heardAt: when
     the music last had any level. Returns [brightness, heardAt]. */
  function showLevel(music, now, heardAt, beat = false, quietMs = 3000) {
    const v = level(music, 0), heard = v > 0 || beat ? now : heardAt;
    if (beat || heard === null || now - heard > quietMs) return [1, heard];
    return [Math.round((0.4 + 0.35 * v) * 1000) / 1000, heard];
  }
  /* How far a beat moves the pattern: its shortest block, so each beat
     visibly steps it along by one color. */
  const beatStep = counts => (Array.isArray(counts) && counts.length ? Math.min(...counts.map(n => Math.max(1, Math.round(+n) || 1))) : 1);

  const api = { FOLLOWS, SHOWS, frame, worst, dim, patternFrame, beatStep, level, showLevel };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.MusicZones = api;
})(typeof window !== 'undefined' ? window : globalThis);

/* SPDX-License-Identifier: MIT
   Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)

   Team patterns (4.32): two ready-made patterns for every team in the
   leagues game day follows (pro and college), from the team's own colors
   as ESPN lists them: one standing still and one that chases along the
   roofline. Plain logic, tested with Node. Works as a plain <script>
   (window.Teams) and as a Node module (tests). */
(function (root) {
  'use strict';

  const HEX = /^#[0-9A-F]{6}$/;
  // How strongly a bulb lights for a color (0 dark to 1 full), to drop
  // black: on the lights a black slot is a dark gap, not a team color. A bulb
  // is as bright as its strongest channel (pure blue is bright, #111111 isn't).
  function light(hex) {
    const n = parseInt(hex.slice(1), 16);
    return Math.max((n >> 16) & 255, (n >> 8) & 255, n & 255) / 255;
  }
  const near = (a, b) => {
    const x = parseInt(a.slice(1), 16), y = parseInt(b.slice(1), 16);
    return Math.abs(((x >> 16) & 255) - ((y >> 16) & 255)) + Math.abs(((x >> 8) & 255) - ((y >> 8) & 255)) + Math.abs((x & 255) - (y & 255)) < 60;
  };

  /* The colors for the lights: the team's (upper case, no black, no two
     alike), with white added when only one is left, at most three. */
  function colors(list) {
    const out = [];
    for (const c of Array.isArray(list) ? list : []) {
      const h = String(c || '').trim().toUpperCase();
      if (!HEX.test(h) || light(h) < 0.16 || out.some(o => near(o, h))) continue;
      out.push(h);
    }
    if (out.length < 2 && !out.some(o => light(o) > 0.9)) out.push('#FFFFFF');
    return out.slice(0, 3);
  }

  /* A team's two patterns, as saved under Patterns: the key is the one game
     day uses for the team's colors (team_nfl_phi), so adding one there and
     here never makes two. */
  function looks(league, team) {
    const code = String(team.team || '').toLowerCase();
    const base = `team_${league}_${code}`.replace(/[^a-z0-9_]/g, '_');
    const cs = colors(team.colors);
    const name = String(team.name || code.toUpperCase()).slice(0, 30);
    return [
      { key: base, def: { label: `${name} colors`, colors: cs, counts: cs.map(() => 4), custom_mode: 0, brightness: 220, folder: 'Teams' } },
      { key: `${base}_chase`, def: { label: `${name} chase`, colors: cs, counts: cs.map(() => 4), custom_mode: 1, speed: 120, brightness: 220, folder: 'Teams' } },
    ];
  }

  const api = { colors, looks, light };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.Teams = api;
})(typeof window !== 'undefined' ? window : globalThis);

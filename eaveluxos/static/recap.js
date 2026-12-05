/* SPDX-License-Identifier: MIT
   Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)

   The season recap (4.42): the season so far, night by night, on the house
   photo with the lights in each night's colors and motion. Nights showing
   the same pattern in a row are one chapter. Played in the page; "Save as a
   video" records the same canvas with the browser's own recorder (no extra
   software: WebM, or MP4 where the browser makes it). Nothing is uploaded. */
(function () {
  'use strict';
  const W = 1280, H = 720, INTRO = 3.5, OUTRO = 5;
  const WARM = { segs: [{ c: '#FFB070', n: 3 }], mode: 0, speed: 0, brightness: 200 };
  const FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';

  function chapters(nights) {
    const out = [];
    for (const n of nights) {
      const top = n.items[0], last = out[out.length - 1];
      const prevDay = last && new Date(new Date(last.to + 'T12:00').getTime() + 864e5).toISOString().slice(0, 10);
      if (last && last.label === top.label && prevDay === n.date) { last.to = n.date; last.nights++; last.minutes += top.minutes; }
      else out.push({ label: top.label, key: top.key, colors: top.colors || [], from: n.date, to: n.date, nights: 1, minutes: top.minutes });
    }
    return out;
  }
  function defFor(ch) {
    const e = (S.settings.effects || {})[ch.key];
    const d = typeof effectDef === 'function' ? effectDef(e) : null;
    if (d) return d;
    if (ch.colors && ch.colors.length) return { segs: ch.colors.map(c => ({ c, n: 3 })), mode: 1, speed: 90, brightness: 220 };
    return WARM;
  }
  const day = iso => new Date(iso + 'T12:00').toLocaleDateString([], { month: 'short', day: 'numeric' });
  const span = ch => ch.from === ch.to ? day(ch.from) : `${day(ch.from)} – ${day(ch.to)}`;

  /* Where the bulbs are: the traced roofline on the house photo, or a drawn house. */
  async function scene(T) {
    const md = typeof mapData === 'function' ? mapData() : { rooflines: {} };
    const sides = Object.keys(md.rooflines || {}).filter(k => (md.rooflines[k] || []).length);
    const side = sides.includes('front') ? 'front' : sides[0];
    let bulbs = side ? HouseFX.sideBulbs(md.rooflines[side]) : [], img = null;
    if (side && bulbs.length && typeof loadPhoto === 'function') {
      try {
        const url = await loadPhoto(side);
        img = await new Promise((ok, no) => { const im = new Image(); im.onload = () => ok(im); im.onerror = no; im.src = url; });
      } catch { img = null; }
    }
    if (!img || !bulbs.length) {
      // a drawn house: eaves, two gables, a garage
      const path = [[8, 70], [8, 50], [28, 30], [48, 50], [48, 46], [66, 28], [86, 46], [92, 46], [92, 70]];
      bulbs = HouseFX.lineBulbs(path, [], 1, Math.max(2, T), []);      // every bulb the lights have, along the drawn eaves
      img = null;
    }
    return { bulbs, img };
  }

  function drawHouse(ctx) {
    ctx.fillStyle = '#0b1022';
    ctx.beginPath();
    for (const [x, y] of [[8, 70], [8, 50], [28, 30], [48, 50], [48, 46], [66, 28], [86, 46], [92, 46], [92, 70], [8, 70]]) ctx.lineTo(x / 100 * W, y / 100 * H);
    ctx.fill();
    ctx.fillStyle = 'rgba(255,200,120,.08)';
    for (const [x, y, w, h] of [[16, 54, 8, 8], [33, 54, 8, 8], [58, 52, 7, 7], [72, 52, 12, 18]]) ctx.fillRect(x / 100 * W, y / 100 * H, w / 100 * W, h / 100 * H);
  }

  function frameAt(ctx, sc, plan, T, t) {
    const g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, '#05070f'); g.addColorStop(1, '#141a33');
    ctx.globalCompositeOperation = 'source-over';
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    if (sc.img) {
      const r = Math.max(W / sc.img.naturalWidth, H / sc.img.naturalHeight), iw = sc.img.naturalWidth * r, ih = sc.img.naturalHeight * r;
      ctx.drawImage(sc.img, (W - iw) / 2, (H - ih) / 2, iw, ih);
      ctx.fillStyle = 'rgba(4,6,16,.66)'; ctx.fillRect(0, 0, W, H);
      sc.ox = (W - iw) / 2; sc.oy = (H - ih) / 2; sc.iw = iw; sc.ih = ih;
    } else { drawHouse(ctx); sc.ox = 0; sc.oy = 0; sc.iw = W; sc.ih = H; }
    const seg = plan.at(t);
    if (seg.ch) {
      const cols = HouseFX.colorsAt(seg.def, T, t - seg.start);
      ctx.globalCompositeOperation = 'lighter';
      const rad = Math.max(3, W / 300);
      for (const p of sc.bulbs) {
        if (p.b > T) continue;
        const q = cols[(p.b - 1) % cols.length];             // {c: [r, g, b], a, off}
        if (!q || q.off || q.a <= 0.02) continue;
        const [r, g2, b] = q.c, rgba = al => `rgba(${r},${g2},${b},${(al * q.a).toFixed(3)})`;
        const x = sc.ox + p.x / 100 * sc.iw, y = sc.oy + p.y / 100 * sc.ih;
        const gr = ctx.createRadialGradient(x, y, 0, x, y, rad * 4);
        gr.addColorStop(0, rgba(1)); gr.addColorStop(0.25, rgba(0.66)); gr.addColorStop(1, rgba(0));
        ctx.fillStyle = gr; ctx.fillRect(x - rad * 4, y - rad * 4, rad * 8, rad * 8);
      }
      ctx.globalCompositeOperation = 'source-over';
    }
    // the words
    const fade = Math.min(1, (t - seg.start) / 0.4, (seg.end - t) / 0.4);
    ctx.globalAlpha = Math.max(0, fade);
    ctx.fillStyle = '#fff'; ctx.textAlign = 'left';
    ctx.shadowColor = 'rgba(0,0,0,.7)'; ctx.shadowBlur = 12;
    for (const [txt, size, y, weight] of seg.lines) { ctx.font = `${weight || 600} ${size}px ${FONT}`; ctx.fillText(txt, 64, y); }
    ctx.shadowBlur = 0; ctx.globalAlpha = 1;
    ctx.fillStyle = 'rgba(255,255,255,.18)'; ctx.fillRect(64, H - 40, W - 128, 4);
    ctx.fillStyle = '#e8a33d'; ctx.fillRect(64, H - 40, (W - 128) * Math.min(1, t / plan.total), 4);
    ctx.font = `500 16px ${FONT}`; ctx.fillStyle = 'rgba(255,255,255,.55)'; ctx.textAlign = 'right';
    ctx.fillText('EaveLuxOS', W - 64, H - 56);
  }

  function makePlan(data) {
    const chs = chapters(data.nights);
    const each = Math.max(1.6, Math.min(3, 60 / Math.max(1, chs.length)));
    const segs = [];
    let t = 0;
    const s = data.stats;
    segs.push({ start: t, end: t += INTRO, ch: chs[0] || null, def: chs[0] ? defFor(chs[0]) : WARM,
      lines: [[data.title, 64, 140, 750], [`${s.nights} night${s.nights === 1 ? '' : 's'} lit · ${s.hours} hours of light · ${s.patterns} looks`, 30, 196, 500]] });
    for (const ch of chs) segs.push({ start: t, end: t += each, ch, def: defFor(ch),
      lines: [[ch.label, 54, H - 120, 700], [`${span(ch)}${ch.nights > 1 ? ` · ${ch.nights} nights` : ''}`, 28, H - 76, 500]] });
    const top = (s.top || [])[0];
    const tch = top ? chs.find(c => c.label === top.label) : chs[chs.length - 1];
    segs.push({ start: t, end: t += OUTRO, ch: tch || null, def: tch ? defFor(tch) : WARM,
      lines: [[top ? `Most loved: ${top.label}` : 'Thank you for watching', 52, 140, 750],
        [top ? `${top.nights} night${top.nights === 1 ? '' : 's'}${(s.top || [])[1] ? ` · then ${s.top.slice(1).map(x => x.label).join(' and ')}` : ''}` : '', 28, 192, 500]] });
    return { segs, total: t, at: tt => segs.find(g => tt < g.end) || segs[segs.length - 1] };
  }

  function bestType() {
    const types = ['video/mp4;codecs=avc1', 'video/mp4', 'video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'];
    return typeof MediaRecorder === 'undefined' ? null : types.find(x => MediaRecorder.isTypeSupported(x)) || null;
  }

  async function open() {
    let data;
    try { data = await api('recap'); } catch (e) { return toast(e.message, true); }
    if (!data.nights.length) return toast('Nothing to show yet: the recap fills in as the lights come on.', true);
    const canRecord = !!(bestType() && HTMLCanvasElement.prototype.captureStream);
    dialog(`<h2>${esc(data.title)}</h2>
      <canvas id="rccv" width="${W}" height="${H}" style="width:100%;border-radius:12px;background:#05070f;display:block"></canvas>
      <div class="row" style="margin-top:8px"><button type="button" class="small" data-rcplay>Play again</button>
        ${canRecord ? '<button type="button" class="small primary" data-rcsave>Save as a video</button>' : ''}
        <span class="small muted" id="rcmsg" aria-live="polite"></span></div>
      <p class="note">${data.recorded_from ? `What the lights showed (kept since ${esc(day(data.recorded_from))})` : 'What the schedule planned'}${data.recorded_from && data.recorded_from > data.from ? ', and before that, what the schedule planned' : ''}. Nothing is uploaded: ${canRecord ? 'the video is made by this browser, on this device.' : 'this browser can’t save it as a video (Chrome, Edge and Safari can).'}</p>`, null);
    const T = typeof addressSpace === 'function' ? addressSpace('') || 100 : 100;
    const cv = $('#rccv'), ctx = cv.getContext('2d'), sc = await scene(T), plan = makePlan(data);
    let run = 0;
    const play = (onEnd) => {
      const me = ++run, t0 = performance.now();
      const step = now => {
        if (me !== run || !cv.isConnected) return;
        const t = (now - t0) / 1000;
        frameAt(ctx, sc, plan, T, Math.min(t, plan.total));
        if (t < plan.total) requestAnimationFrame(step); else if (onEnd) onEnd();
      };
      requestAnimationFrame(step);
    };
    play();
    const f = $('#dlg form');
    f.addEventListener('click', e => {
      const b = e.target.closest('button'); if (!b) return;
      if (b.dataset.rcplay !== undefined) play();
      if (b.dataset.rcsave !== undefined) {
        const type = bestType(), chunks = [], msg = $('#rcmsg');
        const rec = new MediaRecorder(cv.captureStream(30), { mimeType: type, videoBitsPerSecond: 8_000_000 });
        rec.ondataavailable = ev => { if (ev.data && ev.data.size) chunks.push(ev.data); };
        rec.onstop = () => {
          const blob = new Blob(chunks, { type: type.split(';')[0] });
          const a = document.createElement('a');
          a.href = URL.createObjectURL(blob);
          a.download = `eaveluxos-${data.title.replace(/[^A-Za-z0-9]+/g, '-').replace(/^-|-$/g, '').toLowerCase()}.${type.startsWith('video/mp4') ? 'mp4' : 'webm'}`;
          document.body.appendChild(a); a.click(); a.remove();
          setTimeout(() => URL.revokeObjectURL(a.href), 60000);
          msg.textContent = 'Saved to your downloads.'; b.disabled = false;
        };
        b.disabled = true; msg.textContent = `Recording (${Math.round(plan.total)} seconds)…`;
        rec.start(1000);
        play(() => setTimeout(() => rec.state !== 'inactive' && rec.stop(), 300));
      }
    });
  }

  window.Recap = { open, chapters, makePlan };
})();

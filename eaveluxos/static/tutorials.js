/* SPDX-License-Identifier: MIT
   Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)

   Video tutorials and What's new (4.30). The one-minute tutorials are a
   YouTube playlist, in this order (00 to 52); each opens on YouTube in a new
   tab (nothing is embedded or loaded from YouTube by this page). After an
   update, each phone or computer is told once what's new since it last
   looked, with a "Watch how" for each change that has a tutorial.
   Plain logic first (tested with Node), then the page. Works as a plain
   <script> (window.Tutorials) and as a Node module (tests). */
(function (root) {
  'use strict';

  // The playlist, in order: change this if the videos move.
  const PLAYLIST = 'PLCBJvcrvb6B0';
  const LIST = [
    'Set up EaveLuxOS', 'Home', 'Patterns', 'Lightning and Snowflake', 'Describe a pattern in words',
    'Design a pattern', 'Paint single bulbs', 'Patterns by zone', 'Studio', 'Your house photo and roofline',
    'Find a bulb, landmarks and zones', 'Calibrate with the camera', 'House view and scenes', 'Schedule rules', 'Night curve',
    'A morning schedule', 'Import timers from the Trimlight app', 'Away mode', 'Holidays', 'Birthdays and anniversaries',
    'Game-time lights', 'Celebrate scores', 'Fades between patterns', 'Coming up and Who wins tonight', 'Pause or run the schedule',
    'Automations', "Who's home", 'Templates and motion lights', 'Weather rules', 'The weather on the lights',
    'Severe weather alerts', 'Security flash', 'Phone alerts', 'Webhooks and Home Assistant', 'Siri, Alexa and Google',
    'Music shows', 'Music from this computer', 'Mood follow', 'Backup timer', 'Lights, controller and health',
    'Local mode', 'Pattern backups', 'Color correction', 'Location and time', 'Accounts and access',
    'Phones and tablets', 'Away from home with Tailscale', 'Share a pattern', 'Share to the community library', 'Updates, backups and starting up',
    'Update on a Mac', 'Update on Windows', 'Music from this computer on a Mac',
  ];
  // Where in the app each one is (the tab it shows), for the list's headings.
  const GROUPS = [[0, 'Getting started'], [2, 'Patterns'], [9, 'House'], [13, 'Schedule'], [25, 'Alerts'], [35, 'Music'],
    [38, 'Setup'], [47, 'Sharing'], [49, 'Updates']];

  // What's new, newest first. tut: the tutorial that shows it (or null).
  const NEWS = [
    { v: '4.45.41', items: [['Lights that stayed dark when a pattern was pressed soon after Off: the pattern is now sent first and \u201con\u201d last, and neither \u201con\u201d nor \u201coff\u201d goes within 5 seconds of a question to the controller; the page says \u201cChecking\u201d until the controller itself says the lights are on or off', null]] },
    { v: '4.45.40', items: [['The header says \u201cNot confirmed\u201d when the controller answers otherwise, and the log keeps what it reported; what you are typing survives the page redrawing itself', null]] },
    { v: '4.45.39', items: [['After a music show that ends with the lights going off, a pattern shows for a second before \u201coff\u201d, so Trimlight\u2019s cloud can still read the controller; a second new device within a minute gets its own alert', null]] },
    { v: '4.45.38', items: [['Music from this computer switches the lights on for the show when they are off; a sign-in from a new device is reported; Editors and Viewers can be given hours (Setup \u203a Accounts & access)', null]] },
    { v: '4.45.37', items: [['Changing your own password no longer undoes an Administrator\u2019s change to your account made at the same moment; a house photo can\u2019t be changed while a backup is still being cleared up', null]] },
    { v: '4.45.36', items: [['Tidying from the first code scan on GitHub (11 points, none usable against the app); nothing looks or works differently', null]] },
    { v: '4.45.35', items: [['When a controller keeps refusing \u201con\u201d, the log now says what the controller reports about itself; nothing else is sent to a controller during a Music zones show', null]] },
    { v: '4.45.34', items: [['The on/off check no longer runs during a Music zones show (it could interrupt one and switch to Trimlight\u2019s cloud for five minutes)', null]] },
    { v: '4.45.33', items: [['After every on or off over your home network, the app asks the controller whether it worked, and sends it again (then through Trimlight\u2019s cloud) if it didn\u2019t', null]] },
    { v: '4.45.32', items: [['After Quit and a later start, the scheduled lights come on and stay on (they could stay off until Run the schedule)', null]] },
    { v: '4.45.31', items: [['Updates are signed: Install now installs a release only if the project signed it with a key kept off GitHub', null]] },
    { v: '4.45.30', items: [['An error from Trimlight\u2019s cloud whose text can\u2019t be read is still reported as that error', null]] },
    { v: '4.45.29', items: [['The downloads and the Docker image are built with current image and encryption libraries (the old ones have published security faults)', null]] },
    { v: '4.45.28', items: [['While \u201cWelcome home\u201d runs, a Viewer sees \u201cAn automation\u201d, not who it was for', null], ['The report for support leaves out more: every kind of address, and this computer\u2019s folders and user name', null]] },
    { v: '4.45.27', items: [['A house photo changed after you looked at what a backup would replace is no longer written over by it', null]] },
    { v: '4.45.26', items: [['A sign-in started with an old password just before it was changed is no longer let in; two passwords are checked at a time, so many sign-ins at once can\u2019t use up a small computer\u2019s memory', null]] },
    { v: '4.45.25', items: [['In Create, the moving preview of a Solid fade pattern could stay blank; it runs now', null]] },
    { v: '4.45.24', items: [['With the backup timer paused, nothing sets timers through Trimlight\u2019s cloud any more (one button still did)', null]] },
    { v: '4.45.23', items: [['Updates can be checked against the project\u2019s own signature (it starts once the project has made its key)', null], ['A request holding NaN is refused; it used to be saved, and no screen opened after it', null]] },
    { v: '4.45.22', items: [['Security audit: another website\u2019s page can no longer ask this app anything; the setup code is replaced after 20 wrong tries', null]] },
    { v: '4.45.21', items: [['A button pressed while the app waits to ask the controller again goes out at once (it waited up to 12 seconds)', null], ['A slow screen no longer appears over the one opened after it; one that can\u2019t be opened says so', null]] },
    { v: '4.45.20', items: [['A box ticked and unticked quickly is saved the way it shows', null], ['A button pressed during a fade, or while another controller is being sent to, wins at once', null]] },
    { v: '4.45.19', items: [['A button press no longer waits behind a failing send or the scheduler\u2019s read-back', null], ['Putting a backup back first shows what it holds and what it replaces', null], ['Download a report for support, with keys, addresses and names left out (Setup \u203a Controller health)', null]] },
    { v: '4.45.18', items: [['The network check also starts when the list of controllers can\u2019t be read, and says what it saw as clues', null], ['A backup put back can\u2019t write over a save made meanwhile, and a restore cut off by a power failure is finished or undone at the next start', null]] },
    { v: '4.45.17', items: [['Deleting your last pattern is refused while the schedule runs: add the new one first', null], ['When everything times out, the app checks whether it\u2019s this computer\u2019s network, the internet, Trimlight or the app (Setup \u203a Controller health)', null]] },
    { v: '4.45.16', items: [['Viewer accounts are no longer sent who\u2019s home, away mode or arrivals', null], ['A backup that\u2019s refused changes nothing, and brings back the camera and Home Assistant passwords', null], ['Importing patterns no longer changes your own split patterns', null], ['Fixed \u201cnot a gzip file\u201d when updating a Linux or Raspberry Pi copy from the .tar.gz', null], ['A controller with dated timers and a pattern count that\u2019s off can be read over the home network', null]] },
    { v: '4.45.15', items: [['No change to your lights: fixes to the app\u2019s own tests on Windows and the Mac', null]] },
    { v: '4.45.14', items: [['Fixed \u201cInvalid parameter [mode]\u201d with Twinkle, Firework and the other newer animations', null], ['A restored backup keeps which controllers this app runs', null]] },
    { v: '4.45.13', items: [['Raspberry Pi: install updates from the app, even with Start automatically on', null]] },
    { v: '4.45.12', items: [['The newer firmware is 1.17.79 (the manual said 4.17.79)', null]] },
    { v: '4.45.11', items: [['Five more holidays: Advent, Election Day, Epiphany, Lent, Pentecost', null], ['A day inside a season wins: St. Patrick\u2019s Day over Lent', null]] },
    { v: '4.45.10', items: [['Game-time lights can ask first: answer on Home', null], ['Game-time lights end with the final score again', null]] },
    { v: '4.45.9', items: [['Auto-detect roofline traces the roof, not a porch, lawn or wire', null]] },
    { v: '4.45.8', items: [['Landmarks: type the bulb number beside the name', null]] },
    { v: '4.45.7', items: [['A quieter log on Windows when a phone or browser closes the page', null]] },
    { v: '4.45.6', items: [['Score celebrations show your team pattern as you saved it, so every controller shows them', null]] },
    { v: '4.45.5', items: [['Snowflake can be set on controllers 4.45.4 wrongly kept it from', null]] },
    { v: '4.45.4', items: [['Lightning read on controllers that offer only Lightning', null]] },
    { v: '4.45.3', items: [['A controller that counts one more pattern than it holds is read (and left unchanged)', null]] },
    { v: '4.45.2', items: [['Start automatically works on a Raspberry Pi', null]] },
    { v: '4.45.1', items: [['More newer controllers read in full: Lightning, Snowflake and Local mode work on them', 3]] },
    { v: '4.45.0', items: [['Backup timer: your controllers\u2019 own timers, read over the home network, and tonight\u2019s plan', null]] },
    { v: '4.44.0', items: [['Soccer on game day: MLS, the NWSL, the Premier League, the Champions League, the World Cup and more', null]] },
    { v: '4.43.4', items: [['The manual says what EaveLuxOS was tested on, and what to send when something doesn\u2019t work', null]] },
    { v: '4.43.3', items: [['Newer controllers with built-in effects saved are read in full: Lightning, Snowflake and backups work on them', 3]] },
    { v: '4.43.2', items: [['"The device is offline" says what it means and what to try', null],
      ['Docker: a ready-made image with every release (ghcr.io/thinktank4n6/eaveluxos)', null]] },
    { v: '4.43.1', items: [['A controller that sends fewer patterns than it says: the right advice', null]] },
    { v: '4.43.0', items: [['House \u203a Zones: make a zone for each port, then give each port its own pattern', null]] },
    { v: '4.42.0', items: [['Home \u203a Your season: a recap of the season on your house, to save as a video', null]] },
    { v: '4.41.0', items: [['Countdowns: a New Year\u2019s Eve countdown that builds to midnight', null],
      ['Calendar: birthdays and anniversaries light up too', null]] },
    { v: '4.40.0', items: [['Welcome home: the porch lights up when someone arrives, the rest of the house as it was', null]] },
    { v: '4.39.0', items: [['Street shows: share a Studio show and every house plays it in step', null]] },
    { v: '4.38.0', items: [['Camera check: a camera that sees the lights says when they look off, dark in places, or the wrong colors', null]] },
    { v: '4.37.0', items: [['Home Assistant: your lights in Home Assistant, and through it Alexa, Google Home and Apple Home', null]] },
    { v: '4.36.0', items: [['With the internet down, the app asks the controllers themselves whether the lights are on', null]] },
    { v: '4.35.0', items: [['Describe it with AI can design for your house: its zones, landmarks and, if you like, its photo', 4]] },
    { v: '4.34.8', items: [['Pattern cards: Folder, Share and Delete are under More', 2],
      ['Coming up \u203a Month: one bar per rule, named once a week', 23],
      ['Who wins tonight shows tonight\u2019s game and lights on its row', 23],
      ['Setup\u2019s sections in two groups (a list on a phone)', null],
      ['Local mode: Delete shows after Edit list', 40]] },
    { v: '4.34.7', items: [['Music from this computer and Mood follow say why Start is grayed out', 36],
      ['The Music tab says when the schedule is paused or a pattern is set by hand', null]] },
    { v: '4.34.6', items: [['Game-time lights come on for every game, whatever its start time', 20]] },
    { v: '4.34.5', items: [['At sunset the lights show your scheduled pattern, not the one from the morning', null]] },
    { v: '4.34.4', items: [['A controller answer that comes back cut short is kept, so it can be looked at', null]] },
    { v: '4.34.3', items: [['A shared calendar is read again after a failure, instead of not until a restart', null]] },
    { v: '4.34.2', items: [['Music from this computer on a Mac: Safari says up front that it can\u2019t share a tab\u2019s sound, and what works instead', 52],
      ['Share to the community library: a GitHub issue, filled in for you (no fork or pull request)', null]] },
    { v: '4.34.1', items: [['My pattern: the lights come on for the show, and it stays bright enough to see in a quiet bit', 36],
      ['Video tutorials: updating on a Mac and on Windows, step by step', 51]] },
    { v: '4.34.0', items: [['Music from this computer \u203a My pattern: your own pattern to the music, brightening and stepping with the beat', 36]] },
    { v: '4.33.1', items: [['Lights no longer come back on at night after EaveLuxOS was quit (the cloud is told when they go off)', null]] },
    { v: '4.33.0', items: [['Patterns \u203a Create \u203a From a photo: the main colors of a picture as a pattern', 5]] },
    { v: '4.32.0', items: [['Patterns \u203a Teams: two ready-made patterns for every team, in its own colors', 20]] },
    { v: '4.31.0', items: [['Calendar: an event titled \u201cLights: Eagles colors\u201d in a shared Google, iCloud or Outlook calendar shows that pattern', null]] },
    { v: '4.30.0', items: [['Video tutorials: a one-minute video for every feature, from the Manual or the search box', null],
      ['After an update, this note says what’s new, with a video for each change', null]] },
    { v: '4.29.1', items: [['The lights no longer come on late at night after EaveLuxOS was quit', null]] },
    { v: '4.29.0', items: [['Invite someone with a link: they choose their own user name and password', 44]] },
    { v: '4.28.2', items: [['No more needless re-sends about 7 minutes after every change', null]] },
    { v: '4.28.0', items: [['Your teams’ games on Schedule › Coming up', 23],
      ['Game time by default: team colors from 15 minutes before a game to 15 minutes after', 20]] },
    { v: '4.27.0', items: [['Control your lights from anywhere with Tailscale, set up step by step', 46],
      ['A phone alert when EaveLuxOS was off (a power cut or restart), and Sent lately', 32]] },
    { v: '4.26.0', items: [['Share a pattern to the community library with one button', 48]] },
    { v: '4.25.0', items: [['Game-time lights: team colors only while the game is on', 20]] },
    { v: '4.24.0', items: [['College sports and the WNBA on game day', 20]] },
    { v: '4.23.0', items: [['All 23 Trimlight animations', 5]] },
    { v: '4.22.0', items: [['Lightning and Snowflake on patterns saved on your controller', 3]] },
  ];

  const parse = v => String(v || '').split('.').map(n => parseInt(n, 10) || 0);
  function cmp(a, b) {                       // -1, 0, 1, comparing versions like 4.29.1
    const x = parse(a), y = parse(b);
    for (let i = 0; i < Math.max(x.length, y.length); i++) {
      const d = (x[i] || 0) - (y[i] || 0);
      if (d) return d < 0 ? -1 : 1;
    }
    return 0;
  }
  const url = n => `https://www.youtube.com/watch?list=${encodeURIComponent(PLAYLIST)}&index=${n + 1}`;
  const playlistUrl = () => `https://www.youtube.com/playlist?list=${encodeURIComponent(PLAYLIST)}`;

  /* The changes after `seen` up to and including `now`, newest first: what a
     device that last looked at `seen` hasn't been told. Nothing for a device
     that never looked (it's new, not updated) or that looked at a newer one. */
  function since(seen, now, news = NEWS) {
    if (!seen || cmp(seen, now) >= 0) return [];
    return news.filter(n => cmp(n.v, seen) > 0 && cmp(n.v, now) <= 0);
  }

  /* The tutorials whose title or group matches the words typed (all of them). */
  function find(q) {
    const words = String(q || '').toLowerCase().split(/\s+/).filter(Boolean);
    return LIST.map((t, n) => ({ n, t, g: groupOf(n) })).filter(x => words.every(w => (x.t + ' ' + x.g).toLowerCase().includes(w)));
  }
  function groupOf(n) {
    let g = GROUPS[0][1];
    for (const [at, name] of GROUPS) if (n >= at) g = name;
    return g;
  }

  const api = { PLAYLIST, LIST, GROUPS, NEWS, cmp, url, playlistUrl, since, find, groupOf };
  if (typeof module === 'object' && module.exports) { module.exports = api; return; }
  root.Tutorials = api;

  /* ---------------------------------------------------------------- the page */
  const KEY = 'elx.seen';
  const num = n => String(n).padStart(2, '0');
  const watch = (n, label = 'Watch') => `<a class="btn small ghost" style="white-space:nowrap" href="${esc(url(n))}" target="_blank" rel="noopener noreferrer" title="Opens on YouTube">▶ ${label}</a>`;

  /* Setup's Manual button and the search box lead here (#tutorials). */
  VIEWS.tutorials = async () => {
    const m = $('#main');
    m.innerHTML = `<div class="view">
      <div class="panel-head"><h2>Video tutorials</h2><span class="row"><input type="search" id="tq" placeholder="Find a video" aria-label="Find a video" style="max-width:260px">
        <a class="btn small ghost" href="${esc(playlistUrl())}" target="_blank" rel="noopener noreferrer">All on YouTube</a><button class="small ghost" data-man>Manual</button></span></div>
      <p class="note">One minute each, for every feature. They open on YouTube.</p>
      <div id="tlist"></div><p class="note" id="tnone" hidden>No video matches that. Try fewer words, or the Manual.</p></div>`;
    const draw = q => {
      const hits = find(q);
      let g = null, out = '';
      for (const x of hits) {
        if (x.g !== g) { if (g !== null) out += '</div></div>'; g = x.g; out += `<div class="panel stack"><h3 style="margin:0">${esc(g)}</h3><div class="list">`; }
        out += `<div class="item"><div class="grow"><div class="name"><span class="muted">${num(x.n)}</span> ${esc(x.t)}</div></div>${watch(x.n)}</div>`;
      }
      if (g !== null) out += '</div></div>';
      $('#tlist').innerHTML = out;
      $('#tnone').hidden = hits.length > 0;
    };
    draw('');
    m.oninput = e => { if (e.target.id === 'tq') draw(e.target.value); };
    m.onclick = e => { if (e.target.closest('[data-man]')) go('manual'); };
  };

  /* After an update: once per device. A new device starts from here, quietly. */
  function seen() { try { return localStorage.getItem(KEY); } catch { return null; } }
  function remember(v) { try { localStorage.setItem(KEY, v); } catch { /* private window */ } }
  function whatsNew(now) {
    const bar = $('#newbar');
    if (!bar || !now) return;
    const last = seen();
    if (!last) { remember(now); bar.hidden = true; return; }
    const news = since(last, now);
    if (!news.length) { if (cmp(last, now) !== 0) remember(now); bar.hidden = true; return; }
    bar.innerHTML = `<span class="grow"><b>EaveLuxOS ${esc(now)} is installed.</b> See what’s new since ${esc(last)}.</span>
      <button class="small primary" data-newshow>What’s new</button><button class="small ghost" data-newok>Got it</button>`;
    bar.hidden = false;
    bar.onclick = e => {
      const b = e.target.closest('button'); if (!b) return;
      if (b.dataset.newok !== undefined) { remember(now); bar.hidden = true; }
      if (b.dataset.newshow !== undefined) {
        dialog(`<h2>What’s new</h2>${news.map(n => `<h3 style="margin:.6em 0 .2em">${esc(n.v)}</h3><div class="list">${n.items.map(([text, tut]) =>
          `<div class="item"><div class="grow">${esc(text)}</div>${tut === null || tut === undefined ? '' : watch(tut, 'Watch how')}</div>`).join('')}</div>`).join('')}
          <p class="note">Every change is in the Manual (What’s new) and in CHANGELOG.md.</p>`,
        () => { remember(now); bar.hidden = true; },
        { ok: 'Got it', extraFoot: '<button type="button" class="ghost" data-alltut>All video tutorials</button>' });
        const d = $('#dlg');
        const all = $('[data-alltut]', d);
        if (all) all.onclick = () => { d.close(); remember(now); bar.hidden = true; go('tutorials'); };
      }
    };
  }
  root.Tutorials.whatsNew = whatsNew;
})(typeof window !== 'undefined' ? window : globalThis);

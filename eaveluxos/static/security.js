/* SPDX-License-Identifier: MIT
   Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)

   Local-first and security (4.17): API tokens, the audit log, encrypted
   backups and the away-from-home check, on Setup › Accounts & access and
   Setup › App. Loaded after app.js and uses its helpers (api, esc, busy,
   toast, confirmBox, $). */
'use strict';

const SEC_ROLE = { viewer: 'Viewer (look only)', editor: 'Editor (control the lights and change designs)', admin: 'Administrator' };
const secWhen = t => t ? new Date(t * 1000).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) : '';
const secSave = (name, text, type) => {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement('a'); a.href = url; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(url), 5000);
};

/* ---------------------------------------------------------------- API tokens */
async function tokenPanel(box) {
  const list = await api('tokens').catch(e => { box.innerHTML = `<p class="callout warn small">${esc(e.message)}</p>`; return null; });
  if (!list) return;
  box.innerHTML = `<h2>API tokens</h2>
    <p class="note">For programs that control the lights, such as Home Assistant or a script: each gets its own token instead of a person’s password. Send it as <code>Authorization: Bearer elx_…</code>. A token never manages accounts, tokens or updates, and you can revoke it any time. Every use is in the audit log.</p>
    <div class="list">${list.length ? list.map(t => `<div class="item"><div class="grow"><div class="name">${esc(t.name)} <span class="small muted">…${esc(t.hint || '')}</span></div>
      <div class="sub">${esc(SEC_ROLE[t.role] || t.role)} · made ${esc(secWhen(t.created))}${t.expires ? ` · ${t.expired ? '<b>expired</b>' : 'until ' + esc(secWhen(t.expires))}` : ''}${t.last_used ? ` · last used ${esc(secWhen(t.last_used))}${t.last_from ? ' from ' + esc(t.last_from) : ''}` : ' · not used yet'}</div></div>
      <button class="small ghost danger" data-tokrevoke="${esc(t.id)}">Revoke</button></div>`).join('') : '<p class="muted small">No tokens yet.</p>'}</div>
    <details><summary>Make a token</summary><div class="stack" style="margin-top:10px">
      <label class="field">Who uses it<input type="text" id="tokname" maxlength="60" placeholder="e.g. Home Assistant"></label>
      <label class="field">What it can do<select id="tokrole"><option value="viewer">${SEC_ROLE.viewer}</option><option value="editor" selected>${SEC_ROLE.editor}</option><option value="admin">${SEC_ROLE.admin}</option></select></label>
      <label class="field">Lasts<select id="tokdays"><option value="30">30 days</option><option value="365" selected>1 year</option><option value="">Until revoked</option></select></label>
      <div><button data-tokmake>Make token</button></div><div id="toknew"></div></div></details>`;
  box.onclick = async e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.tokmake !== undefined) {
      const days = $('#tokdays', box).value;
      return busy(b, () => api('tokens', { body: { name: $('#tokname', box).value.trim(), role: $('#tokrole', box).value, days: days ? +days : null } }))
        .then(r => {
          tokenPanel(box).then(() => {
            const n = $('#toknew', box); const d = $('details', box); if (d) d.open = true;
            if (n) n.innerHTML = `<p class="callout ok small">Copy it now: it isn’t shown again.<br><code style="word-break:break-all">${esc(r.token)}</code></p>`;
          });
        }).catch(() => {});
    }
    if (b.dataset.tokrevoke) {
      if (!await confirmBox('Revoke this token?', 'Whatever uses it stops working at once.', 'Revoke', true)) return;
      return busy(b, () => api('tokens/revoke', { body: { id: b.dataset.tokrevoke } })).then(() => { toast('Revoked'); tokenPanel(box); }).catch(() => {});
    }
  };
}

/* ---------------------------------------------------------------- invite links (4.29) */
const INV_ROLE = { viewer: 'Viewer (look only)', editor: 'Editor (control the lights and change designs)' };
async function invitePanel(box, made) {
  const list = await api('invites').catch(e => { box.innerHTML = `<p class="callout warn small">${esc(e.message)}</p>`; return null; });
  if (!list) return;
  // 4.34.8: an invite needs an Administrator account to exist; said up front
  // (asked fresh: the first account may have been added since the page loaded)
  const ses = await api('session').catch(() => null);
  const noAdmin = !!ses && ses.password_set === false;
  const where = { home: 'At home, on your Wi-Fi', anywhere: 'Anywhere, with Tailscale', here: 'The address you use now' };
  // Review #2 (4.29): no home-network address found: the address this page is on
  if (made && !made.links.length) made.links = [{ where: 'here', url: `${location.origin}${location.pathname}#invite=${made.token}` }];
  let qr = '';
  if (made && made.links.length) { try { qr = QR.svg(made.links[0].url, 'M', 4); } catch { qr = ''; } }
  box.innerHTML = `<p class="note">Send someone a link instead of making up a password for them. They open it, choose their own user name and password, and they're in. A link works <b>once</b>, runs out after the time you choose, and stops working if you cancel it. An Administrator is always made by hand, below.</p>
    ${made ? `<div class="callout ok stack small"><b>Send this link${made.note ? ' to ' + esc(made.note) : ''}</b> (by text or email). It isn’t shown again; if it gets lost, cancel it and make another.
      ${made.links.map(l => `<div><div class="small muted">${esc(where[l.where] || l.where)}</div>
        <div class="row" style="align-items:center"><code class="grow" style="word-break:break-all">${esc(l.url)}</code><button class="small ghost" data-invcopy="${esc(l.url)}">Copy</button></div></div>`).join('')}
      ${made.links.some(l => l.where === 'anywhere') ? '<span class="note">The Anywhere link works only on a phone or computer signed in to your Tailscale network: invite them there too (Tailscale’s admin page, Share or Invite users).</span>'
        : '<span class="note">The link works on your home Wi-Fi. To use it from anywhere, set up Away from home (Tailscale) first.</span>'}
      ${qr ? `<div class="qrbox" style="max-width:200px;background:#fff;padding:8px;border-radius:8px">${qr}</div><span class="note">Or they scan this with their phone’s camera.</span>` : ''}
      <span class="note">Their phone may warn about the connection the first time, as it did for yours: the Manual, section 8, <i>Phones and tablets</i>, shows what to do.</span></div>` : ''}
    <label class="field">Who it’s for (optional, shown to them)<input type="text" id="invnote" maxlength="60" placeholder="e.g. Mom"></label>
    <label class="field">What they can do<select id="invrole"><option value="viewer">${INV_ROLE.viewer}</option><option value="editor">${INV_ROLE.editor}</option></select></label>
    <label class="field">The link works for<select id="invdays"><option value="1">1 day</option><option value="2" selected>2 days</option><option value="7">7 days</option></select></label>
    ${noAdmin ? '<p class="callout warn small">Make your own Administrator account first (under <b>Accounts</b> on this page): an invite needs someone in charge, so the first account is never a Viewer\u2019s.</p>' : ''}
    <div><button data-invmake ${noAdmin ? 'disabled' : ''}>Make invite link</button></div>
    ${list.length ? `<h3 style="margin:.4em 0 0">Waiting</h3><div class="list">${list.map(i => `<div class="item"><div class="grow"><div class="name">${esc(i.note || 'Invite')} · ${esc(INV_ROLE[i.role] || i.role)}</div>
      <div class="sub">made ${esc(secWhen(i.created))}${i.by ? ' by ' + esc(i.by) : ''} · works until ${esc(secWhen(i.expires))}</div></div>
      <button class="small ghost danger" data-invcancel="${esc(i.id)}">Cancel</button></div>`).join('')}</div>` : ''}`;
  box.onclick = async e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.invmake !== undefined) {
      return busy(b, () => api('invites', { body: { role: $('#invrole', box).value, days: +$('#invdays', box).value, note: $('#invnote', box).value.trim() } }))
        .then(r => invitePanel(box, r)).catch(() => {});
    }
    if (b.dataset.invcopy) {
      const url = b.dataset.invcopy;
      try { await navigator.clipboard.writeText(url); toast('Copied'); }
      catch { const c = b.previousElementSibling; const r = document.createRange(); r.selectNodeContents(c); const s = getSelection(); s.removeAllRanges(); s.addRange(r); toast('Selected. Copy it with Ctrl+C (⌘C on a Mac).'); }
      return;
    }
    if (b.dataset.invcancel) {
      if (!await confirmBox('Cancel this invite?', 'The link stops working at once.', 'Cancel invite', true)) return;
      return busy(b, () => api('invites/cancel', { body: { id: b.dataset.invcancel } })).then(() => { toast('Invite canceled'); invitePanel(box); }).catch(() => {});
    }
  };
}

/* ---------------------------------------------------------------- audit log */
async function auditPanel(box, q = '') {
  const r = await api('audit?limit=300' + (q ? '&q=' + encodeURIComponent(q) : '')).catch(e => { box.innerHTML = `<p class="callout warn small">${esc(e.message)}</p>`; return null; });
  if (!r) return;
  const rows = r.rows;
  box.innerHTML = `<h2>Audit log</h2>
    <p class="note">Who changed what, from where: people (by account), API tokens, webhooks and automations. Kept for a year. Looking around isn’t listed, only changes.</p>
    <div class="row"><label class="field grow">Search<input type="search" id="audq" value="${esc(q)}" placeholder="e.g. settings, Christmas, token"></label>
      <button class="small ghost" data-audcsv style="align-self:end">Download (CSV)</button></div>
    <div class="list">${rows.length ? rows.map(x => `<div class="item"><div class="grow"><div class="name">${esc(x.what)}${x.ok ? '' : ' <span class="pill bad">refused</span>'}</div>
      <div class="sub">${esc(secWhen(x.at))} · ${esc(x.who)}${x.via ? ' · ' + esc(x.via) : ''}${x.detail ? ' · ' + esc(x.detail) : ''}</div></div></div>`).join('')
      : '<p class="muted small">Nothing yet.</p>'}</div>`;
  const s = $('#audq', box);
  s.onchange = () => auditPanel(box, s.value.trim());
  box.onclick = e => {
    if (!e.target.closest('[data-audcsv]')) return;
    const cell = v => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const csv = ['when,who,role,from,what,detail,ok', ...rows.map(x => [new Date(x.at * 1000).toISOString(), x.who, x.role, x.via, x.what, x.detail, x.ok ? 'yes' : 'refused'].map(cell).join(','))].join('\r\n');
    secSave('eaveluxos-audit.csv', '﻿' + csv, 'text/csv');
  };
}

/* ---------------------------------------------------------------- encrypted backups */
function vaultPanel(box) {
  box.innerHTML = `<h2>Encrypted backup</h2>
    <p class="note">Everything needed to set EaveLuxOS up again on another computer: settings, the Trimlight account details, accounts and (if you like) the house photos, locked with a passphrase. Keep the passphrase somewhere safe: without it the backup can’t be opened, by you or anyone else.</p>
    <label class="field">Passphrase<input type="password" id="vpw" autocomplete="new-password" placeholder="At least 10 characters"></label>
    <label class="field">Passphrase again<input type="password" id="vpw2" autocomplete="new-password"></label>
    <label class="check"><input type="checkbox" id="vphotos"> Include the house photos (a bigger file)</label>
    <div class="row"><button data-vmake>Download encrypted backup</button></div>
    <details><summary>Put a backup back</summary><div class="stack" style="margin-top:10px">
      <p class="note">Replaces the settings on this computer with the backup’s (the app’s own address and port stay). With accounts, everyone signs in again.</p>
      <label class="field">Backup file<input type="file" id="vfile" accept=".elxbackup,.json,application/json"></label>
      <label class="field">Its passphrase<input type="password" id="vopen" autocomplete="off"></label>
      <label class="check"><input type="checkbox" id="vaccts" checked> Also put back the accounts</label>
      <div><button class="danger" data-vrestore>Put it back</button></div></div></details>`;
  box.onclick = async e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.vmake !== undefined) {
      const pw = $('#vpw', box).value;
      if (pw.length < 10) return toast('Use a passphrase of at least 10 characters.', true);
      if (pw !== $('#vpw2', box).value) return toast('The two passphrases are different.', true);
      return busy(b, () => api('backup/encrypted', { body: { passphrase: pw, photos: $('#vphotos', box).checked } })).then(r => {
        const day = new Date().toISOString().slice(0, 10);
        secSave(`eaveluxos-${day}.elxbackup`, JSON.stringify(r), 'application/json');
        $('#vpw', box).value = $('#vpw2', box).value = '';
        toast('Encrypted backup downloaded');
      }).catch(() => {});
    }
    if (b.dataset.vrestore !== undefined) {
      const f = $('#vfile', box).files[0];
      if (!f) return toast('Choose the backup file.', true);
      let blob;
      try { blob = JSON.parse(await f.text()); } catch { return toast('That isn’t an EaveLuxOS encrypted backup.', true); }
      // 4.45.19: what it would replace, before anything is replaced. The app
      // computer opens and checks the backup exactly as it will for the real
      // thing and answers with counts only.
      const body = { backup: blob, passphrase: $('#vopen', box).value, accounts: $('#vaccts', box).checked };
      let pv;
      try { pv = await busy(b, () => api('backup/preview', { body })); } catch { return; }
      const was = (a, z, one, many) => `<li>${z} ${z === 1 ? one : many} (now ${a})</li>`;
      const lines = [was(pv.now.effects, pv.then.effects, 'pattern', 'patterns'), was(pv.now.rules, pv.then.rules, 'schedule rule', 'schedule rules'),
        was(pv.now.automations, pv.then.automations, 'automation', 'automations'),
        pv.accounts ? `<li><b>${pv.accounts} ${pv.accounts === 1 ? 'account replaces' : 'accounts replace'} the ${pv.accounts_now} here</b>: everyone signs in again, with the backup\u2019s passwords</li>` : '<li>The accounts here stay as they are</li>',
        pv.photos ? `<li>${pv.photos} house ${pv.photos === 1 ? 'photo' : 'photos'}${pv.photos_replaced ? ` (${pv.photos_replaced} replacing ${pv.photos_replaced === 1 ? 'one' : 'ones'} here)` : ''}</li>` : '<li>No house photos in it</li>',
        `<li>${pv.trimlight_keys ? 'The Trimlight keys in it replace the ones here' : 'No Trimlight keys in it: the ones here stay'}</li>`];
      const when = pv.created ? new Date(pv.created).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : 'an unknown date';
      if (!await confirmBox('Put this backup back?', `Made ${esc(when)}${pv.version ? ` by EaveLuxOS ${esc(pv.version)}` : ''}. It holds:<ul style="margin:8px 0 8px 18px">${lines.join('')}</ul>The settings on this computer are replaced with the backup\u2019s (the app\u2019s own address and port stay). The current ones stay in Version history.`, 'Put it back', true)) return;
      return busy(b, () => api('backup/restore', { body: { ...body, expect_rev: pv.rev } })).then(r => {
        toast(`Put back the backup from ${r.created ? new Date(r.created).toLocaleDateString() : 'earlier'}${r.photos ? `, ${r.photos} photos` : ''}.`);
        setTimeout(() => location.reload(), 1200);
      }).catch(() => {});
    }
  };
}

/* ---------------------------------------------------------------- away from home */
/* 4.27: with Tailscale, a step-by-step setup that checks itself: installed,
   connected, Serve pointed at this app, then the address and a QR code for
   the phone. Any VPN to the home network still works the usual way. */
function remotePanel(box, a) {
  const yes = (ok, text, fix) => `<li class="${ok ? 'ok' : 'warn'}"><b>${ok ? '✓' : '!'}</b> ${text}${!ok && fix ? ` <span class="small muted">${fix}</span>` : ''}</li>`;
  const https = (a.scheme || 'http') === 'https';
  box.innerHTML = `<h2>Away from home</h2>
    <p class="note">Use EaveLuxOS from anywhere without opening it to the internet. The easiest way is <b>Tailscale</b> (free for personal use): it connects this computer and your phone privately and encrypted, with nothing to change on your router. Never forward a port on your router to this app.</p>
    <div id="tsbox" class="stack"><p class="muted small">Checking for Tailscale…</p></div>
    <details><summary class="small">Safety checklist</summary>
    <ul class="checklist">
      ${yes(a.password_set, 'Every person has an account with a password', 'Setup › Accounts & access › Accounts.')}
      ${yes(https, 'HTTPS is on at home (the address starts with https://)', 'See the manual: “HTTPS on your home network” (mkcert). Tailscale’s own address is always https.')}
      ${'local_login' in a ? yes(!!a.local_login || !a.password_set, 'Programs on this computer sign in too', 'Optional: “Require signing in on this computer too” above.') : ''}
    </ul></details>
    <details><summary class="small">Your router’s VPN instead</summary>
    <p class="note">A VPN to your home network (WireGuard on a Firewalla, UniFi or ASUS router, for example) works too: connect the phone to it, then use the usual home address.</p></details>
    <p class="note">Programs (Home Assistant, scripts) use an <b>API token</b> instead of a password; webhooks keep their own link. Changes made away from home ask for your password again, and every change is in the audit log.</p>`;
  tailscalePanel($('#tsbox', box));
}

async function tailscalePanel(el, fresh) {
  if (!el) return;
  let t;
  try { t = await api('remote' + (fresh ? '?fresh=1' : '')); } catch (e) { el.innerHTML = `<p class="muted small">${esc(e.message)}</p>`; return; }
  const step = (n, done, title, body) => `<div class="tsstep"><b>${done ? '✓' : n + '.'}</b> <span><b>${title}</b>${body ? `<br><span class="small">${body}</span>` : ''}</span></div>`;
  const s1 = !!t.installed, s2 = s1 && !!t.running, s3 = s2 && !!t.serve;
  let qr = '';
  if (s3 && t.address) { try { qr = QR.svg(t.address, 'M', 5); } catch { qr = ''; } }
  el.innerHTML = `
    ${step(1, s1, 'Install Tailscale on this computer', s1 ? 'Installed.' : 'Download it from <b>tailscale.com/download</b>, install it, and sign in (Google, Microsoft or Apple account).')}
    ${step(2, s2, 'Connect it', s2 ? `Connected as <code>${esc(t.name || t.ip || 'this computer')}</code>.` : esc(t.error || 'Open Tailscale and sign in.'))}
    ${step(3, s3, 'Point Tailscale at EaveLuxOS (once)', s3 ? 'Done: Tailscale passes requests to this app.' : `${s2 ? '' : 'After step 2: '}open ${navigator.platform && /Win/.test(navigator.platform) ? 'a <b>Command Prompt</b>' : 'a <b>Terminal</b>'} on this computer and run:
       <div class="row" style="margin:6px 0"><code id="tscmd">${esc(t.command)}</code><button class="small ghost" data-tscopy>Copy</button></div>
       It keeps running after restarts. If it asks you to turn on HTTPS for your tailnet, follow the link it prints and choose <b>Enable</b>, then run it again.`)}
    ${step(4, false, 'On your phone', `Install <b>Tailscale</b> from the App Store or Google Play and sign in with the <b>same account</b>.${s3 && t.address ? ` Then open <a href="${esc(t.address)}" target="_blank" rel="noopener"><code>${esc(t.address)}</code></a>, or scan this code, sign in, and use <b>Add to Home Screen</b> to keep it. It works at home too.` : ''}`)}
    ${qr ? `<div class="qr" style="max-width:200px">${qr}</div>` : ''}
    <div class="row"><button class="small ghost" data-tscheck>Check again</button></div>
    ${!s3 && t.direct ? `<p class="note">Without step 3, <code>${esc(t.direct)}</code> may work from the phone too${t.https ? ', but the browser warns about the certificate there' : ''}, and Windows Firewall may block it. Step 3 avoids both.</p>` : ''}`;
  el.onclick = e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.tscopy !== undefined) copyText(t.command, 'Copied', 'Select the command and copy it.');
    if (b.dataset.tscheck !== undefined) busy(b, () => tailscalePanel(el, true)).catch(() => {});
  };
}

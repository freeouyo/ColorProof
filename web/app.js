(function () {
  'use strict';
  const CP = ColorProofCore(COLORPROOF_WORDLIST);
  const $ = (id) => document.getElementById(id);
  const PROFILES = ['ISO Coated v2 300% (ECI)', 'PSO Coated v3', 'FOGRA39L', 'ISO Uncoated'];
  let userImage = null;
  let lastProof = null;

  $('ver').textContent = CP.VERSION;
  if (location.protocol !== 'file:') $('online-warning').hidden = false;

  // -------------------------------------------------------------- network indicator (passive)
  function netStatus() {
    const el = $('netstatus');
    if (navigator.onLine) { el.className = 'online'; el.textContent = 'Network detected — use an offline computer for real seeds'; }
    else { el.className = 'offline'; el.textContent = 'Offline'; }
  }
  window.addEventListener('online', netStatus);
  window.addEventListener('offline', netStatus);
  netStatus();

  // -------------------------------------------------------------- tabs
  document.querySelectorAll('nav.tabs button').forEach((b) => b.addEventListener('click', () => {
    document.querySelectorAll('nav.tabs button').forEach((x) => x.classList.toggle('active', x === b));
    document.querySelectorAll('section.tab').forEach((s) => s.classList.toggle('active', s.id === 'tab-' + b.dataset.tab));
  }));

  function msg(id, text, kind) { const el = $(id); el.textContent = text; el.className = 'msg ' + (text ? kind : ''); }
  const defer = (fn) => new Promise((res, rej) => setTimeout(() => { try { res(fn()); } catch (e) { rej(e); } }, 30));

  // -------------------------------------------------------------- picture
  $('image').addEventListener('change', (e) => {
    const f = e.target.files[0];
    if (!f) { userImage = null; return; }
    const url = URL.createObjectURL(f);
    const img = new Image();
    img.onload = () => { userImage = img; };
    img.onerror = () => { userImage = null; msg('enc-msg', 'This picture could not be read.', 'err'); };
    img.src = url;
  });

  function hsv(h, s, v) {
    h = ((h % 1) + 1) % 1; s = Math.max(0, Math.min(1, s)); v = Math.max(0, Math.min(1, v));
    const i = Math.floor(h * 6), f = h * 6 - i, p = v * (1 - s), q = v * (1 - f * s), t = v * (1 - (1 - f) * s);
    const [r, g, b] = [[v, t, p], [q, v, p], [p, v, t], [p, q, v], [t, p, v], [v, p, q]][i % 6];
    return `rgb(${Math.round(r * 255)},${Math.round(g * 255)},${Math.round(b * 255)})`;
  }
  const rnd = () => { const a = new Uint32Array(1); crypto.getRandomValues(a); return a[0] / 4294967296; };

  function drawLandscape(ctx, W, H) {
    const hue = rnd();
    const sky = ctx.createLinearGradient(0, 0, 0, H);
    sky.addColorStop(0, hsv(hue + 0.55, 0.45, 0.55)); sky.addColorStop(1, hsv(hue + 0.08, 0.35, 0.98));
    ctx.fillStyle = sky; ctx.fillRect(0, 0, W, H);
    const sx = (0.2 + 0.6 * rnd()) * W, sy = (0.2 + 0.2 * rnd()) * H, sr = H * 0.09;
    const sun = ctx.createRadialGradient(sx, sy, sr * 0.6, sx, sy, sr * 1.4);
    sun.addColorStop(0, hsv(hue + 0.1, 0.25, 1)); sun.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = sun; ctx.fillRect(0, 0, W, H);
    const layers = 4 + Math.floor(rnd() * 3);
    for (let i = 0; i < layers; i++) {
      const t = (i + 1) / layers, base = H * (0.45 + 0.42 * t);
      const waves = [0, 1, 2].map(() => [0.5 + 3 * rnd(), 6.28 * rnd(), 0.02 + 0.05 * rnd()]);
      ctx.beginPath(); ctx.moveTo(0, H);
      for (let x = 0; x <= W + 10; x += 10) {
        ctx.lineTo(x, base - waves.reduce((s, [f, p, a]) => s + a * H * Math.sin(x / W * f * 6.28 + p), 0));
      }
      ctx.lineTo(W, H); ctx.closePath();
      ctx.fillStyle = hsv(hue + 0.3 + 0.05 * i, 0.35 + 0.1 * t, 0.85 - 0.55 * t); ctx.fill();
    }
  }

  function drawCover(ctx, img, W, H) {
    const s = Math.max(W / img.naturalWidth, H / img.naturalHeight);
    const w = img.naturalWidth * s, h = img.naturalHeight * s;
    ctx.drawImage(img, (W - w) / 2, (H - h) / 2, w, h);
  }

  // -------------------------------------------------------------- sheet rendering
  function el(tag, cls, style, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (style) Object.assign(e.style, style);
    if (text !== undefined) e.textContent = text;
    return e;
  }

  function renderSheet(proof, title) {
    const sheet = $('sheet');
    sheet.replaceChildren();
    const T = 14, L = 6, G = 2; // trim (mm), crop mark length, gap
    const marks = [];
    for (const [x, y, dx, dy] of [[T, T, -1, -1], [210 - T, T, 1, -1], [T, 297 - T, -1, 1], [210 - T, 297 - T, 1, 1]]) {
      const hx = dx < 0 ? x - G - L : x + G, vy = dy < 0 ? y - G - L : y + G;
      marks.push({ left: hx + 'mm', top: (y - 0.05) + 'mm', width: L + 'mm', height: '0.1mm' });
      marks.push({ left: (x - 0.05) + 'mm', top: vy + 'mm', width: '0.1mm', height: L + 'mm' });
    }
    marks.forEach((m) => sheet.appendChild(el('div', 'crop', m)));
    const regSvg = '<svg viewBox="0 0 44 44" width="100%" height="100%"><circle cx="22" cy="22" r="13" fill="none" stroke="#000" stroke-width="1"/><path d="M0 22H44M22 0V44" stroke="#000" stroke-width="1"/></svg>';
    for (const [x, y] of [[105, T - 9], [105, 297 - T + 9], [T - 6, 148.5], [210 - T + 6, 148.5]]) {
      const r = el('div', 'reg', { left: (x - 2.2) + 'mm', top: (y - 2.2) + 'mm' });
      r.innerHTML = regSvg; sheet.appendChild(r);
    }
    const now = new Date();
    const stamp = now.getFullYear() + '-' + String(now.getMonth() + 1).padStart(2, '0') + '-' + String(now.getDate()).padStart(2, '0') +
      ' ' + String(now.getHours()).padStart(2, '0') + ':' + String(now.getMinutes()).padStart(2, '0');
    const profile = PROFILES[parseInt(proof.jobId, 16) % PROFILES.length];
    sheet.appendChild(el('div', 'slug', { left: (T + 10) + 'mm', top: (T - 4.5) + 'mm' },
      `COLOUR PROOF   ·   Job ${CP.formatJobId(proof.jobId)}   ·   ${profile}   ·   ${stamp}   ·   1/1`));
    sheet.appendChild(el('div', 'slug', { right: (T + 10) + 'mm', top: (297 - T + 1.5) + 'mm' },
      'Control strip CS-3   ·   Tolerance dE00 < 3.0   ·   Viewing D50'));

    const trim = el('div', 'trim'); const inner = el('div', 'inner'); trim.appendChild(inner); sheet.appendChild(trim);
    if (title) inner.appendChild(el('h2', null, null, title));
    const cv = el('canvas'); cv.width = 1800; cv.height = 1200; inner.appendChild(cv);
    const ctx = cv.getContext('2d');
    if (userImage) drawCover(ctx, userImage, 1800, 1200); else drawLandscape(ctx, 1800, 1200);

    const head = el('div', 'strip-head');
    head.appendChild(el('b', null, null, 'CONTROL STRIP'));
    head.appendChild(el('span', null, null, `${proof.patches.length} patches   ·   values in %`));
    inner.appendChild(head);
    const strip = el('div', 'strip');
    for (const p of proof.patches) {
      const cell = el('div');
      const [r, g, b] = CP.cmykToRgb(p.cmyk);
      cell.appendChild(el('div', 'patch', { background: `rgb(${r},${g},${b})` }));
      const [c, m, y, k] = p.cmyk;
      const lbl = el('div', 'lbl');
      lbl.appendChild(document.createTextNode(`C${c} M${m}`)); lbl.appendChild(el('br'));
      lbl.appendChild(document.createTextNode(`Y${y} K${k}`));
      cell.appendChild(lbl); strip.appendChild(cell);
    }
    inner.appendChild(strip);
    const ap = el('div', 'approve');
    ap.appendChild(document.createTextNode('Approved for print   [  ] as is     [  ] with corrections')); ap.appendChild(el('br'));
    ap.appendChild(document.createTextNode('Date: ____________      Signature: ______________________________'));
    inner.appendChild(ap);
  }

  // -------------------------------------------------------------- actions
  $('gen12').addEventListener('click', () => { $('mnemonic').value = CP.generateMnemonic(12); });
  $('gen24').addEventListener('click', () => { $('mnemonic').value = CP.generateMnemonic(24); });

  $('btn-encode').addEventListener('click', async () => {
    msg('enc-msg', '', '');
    const pw = $('pw1').value;
    if (pw !== $('pw2').value) { msg('enc-msg', 'Passwords do not match.', 'err'); return; }
    const decoys = Math.max(0, Math.min(40, parseInt($('decoys').value, 10) || 0));
    $('btn-encode').disabled = true;
    msg('enc-msg', pw ? 'Deriving key with scrypt (a few seconds)…' : 'Checking…', 'info');
    try {
      const proof = await defer(() => CP.encode($('mnemonic').value, {
        password: pw, decoys, parity: $('parity').checked, references: $('refs').checked }));
      lastProof = proof;
      renderSheet(proof, $('title').value.trim());
      msg('enc-msg', '', '');
      $('proof-info').textContent = `Proof ready · Job ID ${CP.formatJobId(proof.jobId)} · ${proof.nWords} words · ${proof.patches.length} patches` +
        (proof.protected ? ' · password layer ON: without the password this proof opens a different, valid decoy wallet.' : ' · no password: obfuscation only.');
      $('codes-text').style.display = 'none';
      $('preview-wrap').classList.add('show');
      $('preview-wrap').scrollIntoView({ behavior: 'smooth' });
    } catch (e) {
      msg('enc-msg', e.message || String(e), 'err');
    } finally { $('btn-encode').disabled = false; }
  });

  $('btn-print').addEventListener('click', () => window.print());
  $('btn-codes').addEventListener('click', () => {
    if (!lastProof) return;
    const box = $('codes-text');
    box.textContent = 'Job ' + CP.formatJobId(lastProof.jobId) + '\n' + lastProof.patches.map((p, i) => `${String(i + 1).padStart(2)}. ${p.label}`).join('\n');
    box.style.display = box.style.display === 'none' ? 'block' : 'none';
  });

  $('btn-decode').addEventListener('click', async () => {
    msg('dec-msg', '', ''); $('dec-out').replaceChildren();
    const text = $('codes').value, pw = $('pw3').value, job = $('job').value.trim();
    $('btn-decode').disabled = true;
    try {
      const n = CP.parseCodes(text).length;
      if (!n) throw new Error('No CMYK or #RRGGBB value found.');
      if (pw && !job) throw new Error('With a password, the Job ID printed on the proof is required.');
      msg('dec-msg', `${n} values read${pw ? ' · deriving key…' : ''}`, 'info');
      const results = await defer(() => CP.decode(text, { password: pw, jobId: job || undefined }));
      if (!results.length) throw new Error('No valid BIP39 mnemonic found. Check the values: one missing patch can only be rebuilt if the parity patch is present.');
      msg('dec-msg', results.length > 1 ? `${results.length} possible mnemonics — check each against your wallet.`
        : `Mnemonic recovered (${results[0].words.length} words${pw ? ', password layer removed' : ''}).`, results.length > 1 ? 'info' : 'ok');
      for (const r of results) {
        const box = el('div', 'result', null, r.mnemonic);
        if (r.note) box.appendChild(el('span', 'note', null, r.note));
        $('dec-out').appendChild(box);
      }
      if (pw) {
        $('dec-out').appendChild(el('p', 'hint', null, 'If the restored wallet is empty, first suspect a typo in the password or the Job ID: a wrong password also gives a valid mnemonic (decoy behaviour, by design).'));
      }
    } catch (e) {
      msg('dec-msg', e.message || String(e), 'err');
    } finally { $('btn-decode').disabled = false; }
  });

  function clearAll() {
    ['mnemonic', 'pw1', 'pw2', 'pw3', 'codes', 'job', 'title', 'image'].forEach((id) => { $(id).value = ''; });
    userImage = null; lastProof = null;
    $('sheet').replaceChildren(); $('codes-text').textContent = ''; $('dec-out').replaceChildren();
    $('preview-wrap').classList.remove('show');
    msg('enc-msg', '', ''); msg('dec-msg', '', '');
  }
  $('btn-clear').addEventListener('click', clearAll);
  $('btn-clear2').addEventListener('click', clearAll);
}());

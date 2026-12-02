(function () {
  'use strict';
  const CP = ColorProofCore(COLORPROOF_WORDLIST);
  const TPL = ColorProofTemplates;
  const $ = (id) => document.getElementById(id);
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

  function el(tag, cls, style, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (style) Object.assign(e.style, style);
    if (text !== undefined) e.textContent = text;
    return e;
  }

  // -------------------------------------------------------------- sheet rendering (page model -> SVG)
  const SVGNS = 'http://www.w3.org/2000/svg';
  const PT = 25.4 / 72; // 1 point in mm
  const FONT = {
    sans: ['Helvetica, Arial, sans-serif', '400'], 'sans-bold': ['Helvetica, Arial, sans-serif', '700'],
    mono: ['"Courier New", Courier, monospace', '400'], 'mono-bold': ['"Courier New", Courier, monospace', '700'],
  };
  const ANCHOR = { left: 'start', center: 'middle', right: 'end' };
  // Approximate on-screen colour of a CMYK fraction tuple (what is printed are the values, not the colour)
  const rgb = (cmyk) => (cmyk ? `rgb(${cmyk.slice(0, 3).map((v) => Math.round(255 * (1 - v) * (1 - cmyk[3]))).join(',')})` : 'none');

  function svgEl(tag, attrs) {
    const e = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, typeof v === 'number' ? +v.toFixed(3) : v);
    return e;
  }

  function artwork(w, h) {
    const cv = document.createElement('canvas');
    cv.width = 1800; cv.height = Math.max(1, Math.round(1800 * h / w));
    const ctx = cv.getContext('2d');
    if (userImage) drawCover(ctx, userImage, cv.width, cv.height); else drawLandscape(ctx, cv.width, cv.height);
    return cv.toDataURL('image/jpeg', 0.9);
  }

  function setPageSize(page) {
    let st = $('page-size-style');
    if (!st) { st = document.createElement('style'); st.id = 'page-size-style'; document.head.appendChild(st); }
    st.textContent = `@page { size: ${page.width}mm ${page.height}mm; margin: 0; }`;
  }

  function renderSheet(page) {
    const sheet = $('sheet');
    sheet.replaceChildren();
    sheet.style.width = page.width + 'mm';
    sheet.style.height = page.height + 'mm';
    const svg = svgEl('svg', { viewBox: `0 0 ${page.width} ${page.height}`, width: '100%', height: '100%' });
    for (const it of page.items) {
      let e;
      if (it.t === 'rect') {
        e = svgEl('rect', { x: it.x, y: it.y, width: it.w, height: it.h, fill: rgb(it.fill) });
      } else if (it.t === 'circle') {
        e = svgEl('circle', { cx: it.cx, cy: it.cy, r: it.r, fill: rgb(it.fill) });
      } else if (it.t === 'line') {
        e = svgEl('line', { x1: it.x1, y1: it.y1, x2: it.x2, y2: it.y2 });
      } else if (it.t === 'text') {
        const [family, weight] = FONT[it.font];
        e = svgEl('text', { x: it.x, y: it.y, 'font-family': family, 'font-weight': weight,
          'font-size': it.size * PT, 'text-anchor': ANCHOR[it.align], fill: rgb(it.fill) });
        e.textContent = it.s;
      } else if (it.t === 'image') {
        e = svgEl('image', { x: it.x, y: it.y, width: it.w, height: it.h, preserveAspectRatio: 'none' });
        e.setAttribute('href', artwork(it.w, it.h));
      }
      if (it.stroke && it.t !== 'text') { e.setAttribute('stroke', rgb(it.stroke)); e.setAttribute('stroke-width', +it.lw.toFixed(3)); }
      svg.appendChild(e);
    }
    sheet.appendChild(svg);
    setPageSize(page);
  }

  // -------------------------------------------------------------- template options
  function syncTemplateOptions() {
    const t = $('template').value;
    $('artwork-opts').hidden = t !== 'color-proof';
    $('refs').checked = t !== 'usage-report';
  }
  $('template').addEventListener('change', syncTemplateOptions);
  syncTemplateOptions();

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
      const template = $('template').value, paper = $('paper').value;
      const page = TPL.build(proof, { template, paper, title: template === 'color-proof' ? $('title').value.trim() : '' });
      lastProof = proof;
      renderSheet(page);
      $('print-hint-paper').textContent = TPL.PAPER_NAMES[paper];
      msg('enc-msg', '', '');
      const where = { 'color-proof': 'top slug, "Job"', 'usage-report': 'header, "Report ID"', 'test-page': 'header, "Page ID"' }[template];
      $('proof-info').textContent = `Proof ready · Job ID ${CP.formatJobId(proof.jobId)} (${where}) · ${proof.nWords} words · ${proof.patches.length} patches` +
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

/*
 * ColorProof print templates — rendering only, format v1 unchanged.
 * Mirrors python/colorproof/templates.py (same layouts, same use of the random source);
 * both are cross-tested. A template turns a proof into a page model:
 *   { width, height, paper, title, items: [...], labels: [[x, y, w, h], ...] }
 * in millimetres from the top-left corner. Colours are CMYK fractions. Font sizes in points.
 * Discretion rule: nothing printed mentions the project, seeds, mnemonics, backups or crypto.
 * The Job ID is always the only "XXXX-XXXX" hexadecimal group on the page.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.ColorProofTemplates = factory();
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const PAPERS = { a4: [210.0, 297.0], letter: [215.9, 279.4] };
  const PAPER_NAMES = { a4: 'A4', letter: 'Letter' };
  const TEMPLATE_NAMES = {
    'color-proof': 'Colour proof (picture + control strip)',
    'usage-report': 'Print usage report (job log, no picture)',
    'test-page': 'Printer diagnostic page (test patterns + patch grid)',
  };
  const PROFILES = ['ISO Coated v2 300% (ECI)', 'PSO Coated v3', 'FOGRA39L', 'ISO Uncoated'];
  const MODELS = ['Colour MFP 4300 Series', 'Colour Laser C520dn', 'Inkjet Pro 7200 Series',
    'Office Colour MFP 3610', 'Colour Laser CP2450'];
  const USERS = ['reception', 'admin', 'j.smith', 'm.garcia', 'l.chen', 'k.novak', 's.martin',
    'a.rossi', 'guest', 'accounting', 't.walker', 'front-desk'];
  const DOCUMENTS = ['Invoice_1042.pdf', 'Meeting notes.docx', 'Photo_0213.jpg', 'Quarterly figures.xlsx',
    'Boarding pass.pdf', 'Flyer draft v3.pdf', 'Untitled', 'Scan_0087.pdf',
    'Lease agreement.pdf', 'Recipe.pdf', 'Holiday photos.jpg', 'Timesheet.xlsx',
    'Map.png', 'Brochure v2.pdf', 'Letter.docx', 'School form.pdf', 'Price list.pdf',
    'Delivery note 5521.pdf', 'Poster A3.pdf', 'Minutes 14-11.docx', 'Label sheet.pdf',
    'Seating plan.xlsx', 'Train tickets.pdf', 'Newsletter.pdf'];

  const BLACK = [0, 0, 0, 1];
  const REG = [1, 1, 1, 1];
  const C = [1, 0, 0, 0], M = [0, 1, 0, 0], Y = [0, 0, 1, 0];
  const gray = (k) => [0, 0, 0, k];

  class TemplateError extends Error {}

  const pad = (n, w = 2) => String(n).padStart(w, '0');
  const fmtJob = (j) => `${j.slice(0, 4)}-${j.slice(4)}`;
  // Dates are handled as UTC Date objects holding local wall-clock time.
  const fmtDate = (t) => `${t.getUTCFullYear()}-${pad(t.getUTCMonth() + 1)}-${pad(t.getUTCDate())}`;
  const fmtTime = (t) => `${pad(t.getUTCHours())}:${pad(t.getUTCMinutes())}`;
  const fmtStamp = (t) => `${fmtDate(t)} ${fmtTime(t)}`;

  function Page(paper, title) {
    if (!PAPERS[paper]) throw new TemplateError(`Unknown paper size ${paper}`);
    const [width, height] = PAPERS[paper];
    const items = [], labels = [];
    return {
      width, height, paper, title, items, labels,
      rect(x, y, w, h, fill = null, stroke = null, lw = 0.1) { items.push({ t: 'rect', x, y, w, h, fill, stroke, lw }); },
      line(x1, y1, x2, y2, stroke = BLACK, lw = 0.1) { items.push({ t: 'line', x1, y1, x2, y2, stroke, lw }); },
      circle(cx, cy, r, fill = null, stroke = BLACK, lw = 0.1) { items.push({ t: 'circle', cx, cy, r, fill, stroke, lw }); },
      text(x, y, s, size = 7.0, font = 'sans', align = 'left', fill = BLACK) { items.push({ t: 'text', x, y, s, size, font, align, fill }); },
      image(x, y, w, h) { items.push({ t: 'image', x, y, w, h }); },
      done() { return { width, height, paper, title, items, labels }; },
    };
  }

  const pick = (rand, seq) => seq[Math.floor(rand() * seq.length)];
  const cmykOf = (p) => p.cmyk.map((v) => v / 100);
  const labelLines = (p) => { const [c, m, y, k] = p.cmyk; return [`C${c} M${m}`, `Y${y} K${k}`]; };

  // ------------------------------------------------------------------ shared marks
  function cropMarks(pg, x0, y0, x1, y1, length = 6.0, gap = 2.0, lw = 0.1) {
    for (const [x, y, dx, dy] of [[x0, y0, -1, -1], [x1, y0, 1, -1], [x0, y1, -1, 1], [x1, y1, 1, 1]]) {
      pg.line(x + dx * gap, y, x + dx * (gap + length), y, REG, lw);
      pg.line(x, y + dy * gap, x, y + dy * (gap + length), REG, lw);
    }
  }

  function regMark(pg, x, y, r = 2.2, lw = 0.1) {
    pg.circle(x, y, r * 0.6, null, REG, lw);
    pg.line(x - r, y, x + r, y, REG, lw);
    pg.line(x, y - r, x, y + r, REG, lw);
  }

  function target(pg, x, y, r = 3.0, lw = 0.15) {
    pg.circle(x, y, r, null, BLACK, lw);
    pg.circle(x, y, r * 0.45, BLACK, null, 0);
    pg.line(x - r * 1.5, y, x + r * 1.5, y, BLACK, lw);
    pg.line(x, y - r * 1.5, x, y + r * 1.5, BLACK, lw);
  }

  function patchGrid(pg, patches, left, top, width, perRow, gap, ph, pitch, labelSize = 6.2) {
    const pw = (width - gap * (perRow - 1)) / perRow;
    patches.forEach((p, i) => {
      const row = Math.floor(i / perRow), col = i % perRow;
      const px = left + col * (pw + gap), py = top + row * pitch;
      pg.rect(px, py, pw, ph, cmykOf(p), gray(0.5), 0.07);
      const [l1, l2] = labelLines(p);
      pg.text(px + pw / 2, py + ph + 2.8, l1, labelSize, 'sans', 'center');
      pg.text(px + pw / 2, py + ph + 5.4, l2, labelSize, 'sans', 'center');
      pg.labels.push([px - 0.5, py + ph + 0.4, pw + 1.0, 6.2]);
    });
    return Math.ceil(patches.length / perRow);
  }

  // ------------------------------------------------------------------ template 1: colour proof
  function colorProof(proof, paper, rand, now, title) {
    const pg = Page(paper, 'Colour proof');
    const W = pg.width, H = pg.height, T = 14.0;
    cropMarks(pg, T, T, W - T, H - T);
    for (const [x, y] of [[W / 2, T - 9], [W / 2, H - T + 9], [T - 6, H / 2], [W - T + 6, H / 2]]) regMark(pg, x, y);

    const profile = PROFILES[parseInt(proof.jobId, 16) % PROFILES.length];
    pg.text(T + 10, T - 3, `COLOUR PROOF   ·   Job ${fmtJob(proof.jobId)}   ·   ${profile}   ·   ` +
      `${fmtStamp(now)}   ·   1/1`, 6);
    pg.text(W - T - 10, H - T + 3.5, 'Control strip CS-3   ·   Tolerance dE00 < 3.0   ·   Viewing D50', 6, 'sans', 'right');

    const left = T + 4, innerW = W - 2 * T - 8;
    let top = T + 6;
    if (title) { pg.text(left, top + 4, title, 13, 'sans-bold'); top += 10; }

    const patches = proof.patches, perRow = 12, pitch = 20.0;
    const rows = Math.ceil(patches.length / perRow);
    const below = 12 + 3 + rows * pitch + 8 + 16;
    const imgH = Math.min(innerW * 2 / 3, (H - T - 4) - top - below);
    if (imgH < 40) throw new TemplateError('Too many patches for this template and paper size: use fewer decoys');
    pg.image(left, top, innerW, imgH);
    pg.rect(left, top, innerW, imgH, null, gray(0.6), 0.09);

    let y = top + imgH + 12;
    pg.text(left, y, 'CONTROL STRIP', 7, 'sans-bold');
    pg.text(left + innerW, y, `${patches.length} patches   ·   values in %`, 6, 'sans', 'right');
    y += 3;
    patchGrid(pg, patches, left, y, innerW, perRow, 1.4, 10.0, pitch);

    const by = y + rows * pitch + 8;
    pg.rect(left, by, innerW, 16, null, gray(0.6), 0.09);
    pg.text(left + 3, by + 5, 'Approved for print   [  ] as is     [  ] with corrections', 6.5);
    pg.text(left + 3, by + 12, 'Date: ____________      Signature: ______________________________', 6.5);
    return pg.done();
  }

  // ------------------------------------------------------------------ template 2: usage report
  function serial(rand) {
    const letters = 'ABCDEFGHJKLMNPRSTUVWXYZ';
    let s = '';
    for (let i = 0; i < 3; i++) s += pick(rand, letters);
    for (let i = 0; i < 7; i++) s += String(Math.floor(rand() * 10));
    return s;
  }

  function jobTimes(rand, n, now) {
    const DAY = 86400000;
    let day = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()) - DAY;
    const days = [];
    while (days.length < 20) {
      const wd = new Date(day).getUTCDay();
      if (wd >= 1 && wd <= 5) days.push(day);
      day -= DAY;
    }
    days.reverse();
    const out = [];
    for (let i = 0; i < n; i++) {
      const d = days[Math.floor(rand() * days.length)];
      const minute = 8 * 60 + 5 + Math.floor(rand() * (10 * 60 + 25));
      out.push(new Date(d + minute * 60000));
    }
    return out.sort((a, b) => a - b);
  }

  function usageReport(proof, paper, rand, now) {
    const pg = Page(paper, 'Print usage report');
    const W = pg.width, H = pg.height, Mg = 16.0, R = W - Mg;
    const model = pick(rand, MODELS);
    const ser = serial(rand);
    const patches = proof.patches;
    const times = jobTimes(rand, patches.length, now);

    pg.text(Mg, Mg + 8, 'Print Usage Report', 16, 'sans-bold');
    pg.text(Mg, Mg + 14, `${model}   ·   Job accounting log`, 8);
    const info = [`Report ID   ${fmtJob(proof.jobId)}`, `Serial No.   ${ser}`,
      `Period   ${fmtDate(times[0])} to ${fmtDate(times[times.length - 1])}`, `Printed   ${fmtStamp(now)}`];
    info.forEach((s, i) => pg.text(R, Mg + 3 + i * 3.8, s, 7, 'sans', 'right'));
    pg.line(Mg, Mg + 19, R, Mg + 19, BLACK, 0.3);

    const cols = [['No.', Mg + 1, 'left'], ['Date', Mg + 13, 'left'], ['Time', Mg + 33, 'left'],
      ['User', Mg + 46, 'left'], ['Document', Mg + 68, 'left'], ['Pages', Mg + 119, 'right'],
      ['Mode', Mg + 122, 'left'], ['Ink coverage (%)', Mg + 137, 'left']];
    const hy = Mg + 26;
    for (const [name, x, al] of cols) pg.text(x, hy, name, 7, 'sans-bold', al);
    pg.line(Mg, hy + 1.8, R, hy + 1.8, BLACK, 0.2);

    const footerH = 16;
    const avail = (H - Mg - footerH) - (hy + 2.5);
    const rh = Math.min(6.0, avail / patches.length);
    if (rh < 4.2) throw new TemplateError('Too many patches for this template and paper size: use fewer decoys');

    let jobNo = 10000 + Math.floor(rand() * 70000);
    let total = 0, colourPages = 0;
    let y = hy + 2.5;
    patches.forEach((p, i) => {
      const t = times[i];
      if (i % 2) pg.rect(Mg, y, R - Mg, rh, gray(0.06), null, 0);
      const base = y + rh * 0.68;
      const pages = 1 + Math.floor(rand() ** 2 * 12);
      const [c, m, yy, k] = p.cmyk;
      const mono = c === 0 && m === 0 && yy === 0;
      total += pages;
      colourPages += mono ? 0 : pages;
      const user = pick(rand, USERS);
      const doc = pick(rand, DOCUMENTS);
      const cells = [String(jobNo), fmtDate(t), fmtTime(t), user, doc, String(pages), mono ? 'Mono' : 'Colour'];
      cols.slice(0, cells.length).forEach(([, x, al], j) => pg.text(x, base, cells[j], 7, 'sans', al));
      pg.text(Mg + 137, base, `C${c}  M${m}  Y${yy}  K${k}`, 7.5, 'sans-bold');
      pg.labels.push([Mg + 136, y, R - (Mg + 136), rh]);
      jobNo += 1 + Math.floor(rand() * 4);
      y += rh;
    });
    pg.line(Mg, y + 0.5, R, y + 0.5, BLACK, 0.2);

    const fy = y + 6;
    pg.text(Mg + 1, fy, `Jobs: ${patches.length}     Pages: ${total}     Colour pages: ${colourPages}     ` +
      `Mono pages: ${total - colourPages}`, 7, 'sans-bold');
    pg.text(Mg + 1, fy + 4.5, 'Coverage is estimated per job from the rendered pages (5 % reference page).', 6);
    pg.text(Mg, H - Mg + 4, 'Exported from the device web interface', 6);
    pg.text(R, H - Mg + 4, 'Page 1 of 1', 6, 'sans', 'right');
    return pg.done();
  }

  // ------------------------------------------------------------------ template 3: diagnostic page
  function testPage(proof, paper, rand, now) {
    const pg = Page(paper, 'Printer diagnostic page');
    const W = pg.width, H = pg.height, Mg = 14.0;
    const L = Mg + 4, R = W - Mg - 4, CW = R - L;
    const model = pick(rand, MODELS);
    const ser = serial(rand);
    const f1 = 2 + Math.floor(rand() * 3), f2 = Math.floor(rand() * 60), f3 = Math.floor(rand() * 10);
    const firmware = `${f1}.${f2}.${f3}`;
    const counter = 1000 + Math.floor(rand() * 48000);
    const levels = [0, 1, 2, 3].map(() => 5 + Math.floor(rand() * 90));

    for (const [x, y, dx, dy] of [[Mg, Mg, 1, 1], [W - Mg, Mg, -1, 1], [Mg, H - Mg, 1, -1], [W - Mg, H - Mg, -1, -1]]) {
      pg.line(x, y, x + dx * 8, y, BLACK, 0.3);
      pg.line(x, y, x, y + dy * 8, BLACK, 0.3);
    }
    for (const [x, y] of [[Mg + 7, Mg + 7], [W - Mg - 7, Mg + 7], [Mg + 7, H - Mg - 7], [W - Mg - 7, H - Mg - 7]]) target(pg, x, y);

    let y = Mg + 14;
    pg.text(L, y + 6, 'Printer Diagnostic Page', 15, 'sans-bold');
    pg.text(L, y + 11, 'Print quality and alignment check', 8);
    const info = [`Model   ${model}`, `Serial No.   ${ser}`, `Page ID   ${fmtJob(proof.jobId)}`,
      `${fmtStamp(now)}   ·   Firmware ${firmware}`];
    info.forEach((s, i) => pg.text(R, y + 1.5 + i * 3.6, s, 6.5, 'sans', 'right'));
    pg.line(L, y + 15, R, y + 15, BLACK, 0.25);
    y += 19;

    const patches = proof.patches, perRow = 8, pitch = 18.0;
    const rows = Math.ceil(patches.length / perRow);
    const gridH = 5 + rows * pitch;
    const bottom = H - Mg - 16;
    const fixed = 13 + 3 + 7 + 7;
    const showLines = y + fixed + 32 + 16 + gridH <= bottom;
    const showHatch = y + fixed + (showLines ? 32 : 0) + 16 + gridH <= bottom;
    if (y + fixed + gridH > bottom) throw new TemplateError('Too many patches for this template and paper size: use fewer decoys');

    const bw = CW * 0.62;
    [C, M, Y, BLACK].forEach((col, i) => pg.rect(L + i * bw / 4, y, bw / 4, 13, col, null, 0));
    const lx = L + CW * 0.68;
    pg.text(lx, y + 2, 'Supply levels', 6.5, 'sans-bold');
    ['Cyan', 'Magenta', 'Yellow', 'Black'].forEach((name, i) => {
      const lv = levels[i], yy = y + 4.5 + i * 2.6;
      pg.text(lx, yy + 1.6, name, 5.5);
      const bx = lx + 11, bwid = R - lx - 20;
      pg.rect(bx, yy, bwid, 1.8, null, BLACK, 0.08);
      pg.rect(bx, yy, bwid * lv / 100, 1.8, gray(0.55), null, 0);
      pg.text(R, yy + 1.6, `${lv} %`, 5.5, 'sans', 'right');
    });
    y += 13 + 3;

    const steps = 11, sw = CW / steps;
    for (let i = 0; i < steps; i++) {
      pg.rect(L + i * sw, y, sw, 7, gray(i / (steps - 1)), null, 0);
      pg.text(L + i * sw + sw / 2, y + 10, String(i * 10), 5.5, 'sans', 'center');
    }
    pg.rect(L, y, CW, 7, null, BLACK, 0.08);
    y += 7 + 7;

    if (showLines) {
      const gap = 4, cell = (CW - 4 * 4) / 5, h = 24;
      let x = L;
      for (let i = 0; i < 10; i++) {
        const lw = 0.08 + i * 0.07;
        pg.line(x + 1 + i * (cell - 2) / 9, y, x + 1 + i * (cell - 2) / 9, y + h, BLACK, lw);
      }
      pg.text(x + cell / 2, y + h + 4, 'Line width', 5.5, 'sans', 'center');
      x += cell + gap;
      let xx = x + 1;
      for (const sp of [0.9, 0.7, 0.5, 0.4]) {
        for (let j = 0; j < 6; j++) {
          if (xx <= x + cell - 1) pg.line(xx, y, xx, y + h, BLACK, 0.12);
          xx += sp;
        }
        xx += 1.6;
      }
      pg.text(x + cell / 2, y + h + 4, 'Line spacing', 5.5, 'sans', 'center');
      x += cell + gap;
      const step = 2.0;
      const nx = Math.floor(cell / step), ny = Math.floor(h / step);
      for (let i = 0; i <= nx; i++) pg.line(x + i * step, y, x + i * step, y + ny * step, BLACK, 0.08);
      for (let j = 0; j <= ny; j++) pg.line(x, y + j * step, x + nx * step, y + j * step, BLACK, 0.08);
      pg.text(x + cell / 2, y + h + 4, 'Grid 2 mm', 5.5, 'sans', 'center');
      x += cell + gap;
      let cx = x + cell / 2;
      const cy = y + h / 2;
      for (let i = 1; i < 9; i++) pg.circle(cx, cy, i * Math.min(cell, h) / 17, null, BLACK, 0.15);
      pg.text(cx, y + h + 4, 'Concentric', 5.5, 'sans', 'center');
      x += cell + gap;
      cx = x + cell / 2;
      pg.circle(cx, cy, h * 0.3, null, BLACK, 0.2);
      pg.line(cx - h * 0.48, cy, cx + h * 0.48, cy, BLACK, 0.2);
      pg.line(cx, cy - h * 0.48, cx, cy + h * 0.48, BLACK, 0.2);
      pg.text(cx, y + h + 4, 'Registration', 5.5, 'sans', 'center');
      y += h + 8;
    }

    if (showHatch) {
      const gw = (CW - 30 - 4 * 4) / 4;
      [C, M, Y, BLACK].forEach((col, g) => {
        const gx = L + g * (gw + 4);
        for (let r = 0; r < 2; r++) {
          const ry = y + r * 5;
          for (let k = 0; gx + k * 0.7 <= gx + gw; k++) pg.line(gx + k * 0.7, ry, gx + k * 0.7, ry + 3.6, col, 0.3);
        }
      });
      const cb = 1.6, cx0 = R - 6 * cb * 2;
      for (let i = 0; i < 12; i++) {
        for (let j = 0; j < 6; j++) if ((i + j) % 2 === 0) pg.rect(cx0 + i * cb, y + j * cb * 0.9, cb, cb * 0.9, BLACK, null, 0);
      }
      y += 10 + 6;
    }

    pg.text(L, y, 'COLOUR PATCH REFERENCE', 7, 'sans-bold');
    pg.text(R, y, `${patches.length} patches   ·   values in %`, 6, 'sans', 'right');
    patchGrid(pg, patches, L, y + 3, CW, perRow, 3.0, 9.0, pitch, 7.0);
    y += 3 + rows * pitch;

    const fy = H - Mg - 12;
    if (y + 4 + 5 <= fy - 6) {
      const n = 20, sw2 = CW / n, sy = fy - 11;
      for (let i = 0; i < n; i++) {
        pg.rect(L + i * sw2 + 0.3, sy, sw2 - 0.6, 5, gray(0.05 + 0.9 * Math.abs(i - (n - 1) / 2) / ((n - 1) / 2)),
          gray(0.4), 0.05);
      }
    }
    pg.rect(L + 12, fy, 34, 6, null, BLACK, 0.15);
    pg.text(L + 12 + 17, fy + 4.1, 'Test page', 7, 'sans', 'center');
    pg.rect(R - 12 - 44, fy, 44, 6, null, BLACK, 0.15);
    pg.text(R - 12 - 22, fy + 4.1, 'Alignment / Calibration', 7, 'sans', 'center');
    pg.text(W / 2, fy + 4.1, `Pages printed: ${counter}   ·   ${PAPER_NAMES[paper]}`, 6, 'sans', 'center');
    return pg.done();
  }

  const BUILDERS = { 'color-proof': colorProof, 'usage-report': usageReport, 'test-page': testPage };

  function randomUnit() {
    const a = new Uint32Array(1);
    crypto.getRandomValues(a);
    return a[0] / 4294967296;
  }

  function localNow() {
    const n = new Date();
    return new Date(Date.UTC(n.getFullYear(), n.getMonth(), n.getDate(), n.getHours(), n.getMinutes()));
  }

  // proof: { jobId, patches: [{ cmyk: [c, m, y, k] }] }. opts: { template, paper, rand, now (UTC wall clock), title }
  function build(proof, opts = {}) {
    const template = opts.template || 'color-proof', paper = opts.paper || 'a4';
    if (!BUILDERS[template]) throw new TemplateError(`Unknown template ${template}`);
    if (!PAPERS[paper]) throw new TemplateError(`Unknown paper size ${paper}`);
    const jobId = String(proof.jobId || '').replace(/[^0-9a-f]/gi, '').toUpperCase();
    if (jobId.length !== 8) throw new TemplateError('Job ID must contain 8 hexadecimal characters');
    return BUILDERS[template]({ jobId, patches: proof.patches }, paper, opts.rand || randomUnit, opts.now || localNow(), opts.title || '');
  }

  const pageText = (page) => page.items.filter((it) => it.t === 'text').map((it) => it.s).join('\n');

  return { PAPERS, PAPER_NAMES, TEMPLATE_NAMES, TEMPLATES: Object.keys(BUILDERS), TemplateError, build, pageText };
}));

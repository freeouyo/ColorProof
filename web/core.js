/*
 * ColorProof core — format v1 (see SPEC.md). Pure JavaScript, no dependency, no network.
 * Mirrors python/colorproof/codec.py; both are cross-tested.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory;
  else root.ColorProofCore = factory;
}(typeof self !== 'undefined' ? self : this, function (WORDLIST) {
  'use strict';

  // ------------------------------------------------------------------ SHA-256 / HMAC / PBKDF2 / scrypt
  const K256 = new Uint32Array([
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2]);

  function sha256(data) {
    const len = data.length;
    const bitLenHi = Math.floor(len / 0x20000000), bitLenLo = (len << 3) >>> 0;
    const padded = new Uint8Array(((len + 9 + 63) >> 6) << 6);
    padded.set(data); padded[len] = 0x80;
    const dv = new DataView(padded.buffer);
    dv.setUint32(padded.length - 8, bitLenHi); dv.setUint32(padded.length - 4, bitLenLo);
    const h = new Uint32Array([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
      0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]);
    const w = new Uint32Array(64);
    for (let off = 0; off < padded.length; off += 64) {
      for (let i = 0; i < 16; i++) w[i] = dv.getUint32(off + i * 4);
      for (let i = 16; i < 64; i++) {
        const a = w[i - 15], b = w[i - 2];
        const s0 = ((a >>> 7) | (a << 25)) ^ ((a >>> 18) | (a << 14)) ^ (a >>> 3);
        const s1 = ((b >>> 17) | (b << 15)) ^ ((b >>> 19) | (b << 13)) ^ (b >>> 10);
        w[i] = (w[i - 16] + s0 + w[i - 7] + s1) | 0;
      }
      let [a, b, c, d, e, f, g, hh] = h;
      for (let i = 0; i < 64; i++) {
        const S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
        const t1 = (hh + S1 + ((e & f) ^ (~e & g)) + K256[i] + w[i]) | 0;
        const S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
        const t2 = (S0 + ((a & b) ^ (a & c) ^ (b & c))) | 0;
        hh = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0;
      }
      h[0] += a; h[1] += b; h[2] += c; h[3] += d; h[4] += e; h[5] += f; h[6] += g; h[7] += hh;
    }
    const out = new Uint8Array(32);
    const odv = new DataView(out.buffer);
    for (let i = 0; i < 8; i++) odv.setUint32(i * 4, h[i]);
    return out;
  }

  function hmacSha256(key, msg) {
    if (key.length > 64) key = sha256(key);
    const k = new Uint8Array(64); k.set(key);
    const ipad = new Uint8Array(64 + msg.length), opad = new Uint8Array(64 + 32);
    for (let i = 0; i < 64; i++) { ipad[i] = k[i] ^ 0x36; opad[i] = k[i] ^ 0x5c; }
    ipad.set(msg, 64);
    opad.set(sha256(ipad), 64);
    return sha256(opad);
  }

  function pbkdf2Sha256(password, salt, iterations, dkLen) {
    const out = new Uint8Array(dkLen);
    const block = new Uint8Array(salt.length + 4); block.set(salt);
    for (let i = 1, pos = 0; pos < dkLen; i++) {
      block[salt.length] = i >>> 24; block[salt.length + 1] = i >>> 16;
      block[salt.length + 2] = i >>> 8; block[salt.length + 3] = i;
      let u = hmacSha256(password, block);
      const t = u.slice();
      for (let j = 1; j < iterations; j++) {
        u = hmacSha256(password, u);
        for (let x = 0; x < 32; x++) t[x] ^= u[x];
      }
      out.set(t.subarray(0, Math.min(32, dkLen - pos)), pos);
      pos += 32;
    }
    return out;
  }

  function salsa208(B) { // B: Uint32Array(16), in place
    const x = B.slice();
    const R = (a, b) => (a << b) | (a >>> (32 - b));
    for (let i = 0; i < 8; i += 2) {
      x[4] ^= R(x[0] + x[12], 7); x[8] ^= R(x[4] + x[0], 9);
      x[12] ^= R(x[8] + x[4], 13); x[0] ^= R(x[12] + x[8], 18);
      x[9] ^= R(x[5] + x[1], 7); x[13] ^= R(x[9] + x[5], 9);
      x[1] ^= R(x[13] + x[9], 13); x[5] ^= R(x[1] + x[13], 18);
      x[14] ^= R(x[10] + x[6], 7); x[2] ^= R(x[14] + x[10], 9);
      x[6] ^= R(x[2] + x[14], 13); x[10] ^= R(x[6] + x[2], 18);
      x[3] ^= R(x[15] + x[11], 7); x[7] ^= R(x[3] + x[15], 9);
      x[11] ^= R(x[7] + x[3], 13); x[15] ^= R(x[11] + x[7], 18);
      x[1] ^= R(x[0] + x[3], 7); x[2] ^= R(x[1] + x[0], 9);
      x[3] ^= R(x[2] + x[1], 13); x[0] ^= R(x[3] + x[2], 18);
      x[6] ^= R(x[5] + x[4], 7); x[7] ^= R(x[6] + x[5], 9);
      x[4] ^= R(x[7] + x[6], 13); x[5] ^= R(x[4] + x[7], 18);
      x[11] ^= R(x[10] + x[9], 7); x[8] ^= R(x[11] + x[10], 9);
      x[9] ^= R(x[8] + x[11], 13); x[10] ^= R(x[9] + x[8], 18);
      x[12] ^= R(x[15] + x[14], 7); x[13] ^= R(x[12] + x[15], 9);
      x[14] ^= R(x[13] + x[12], 13); x[15] ^= R(x[14] + x[13], 18);
    }
    for (let i = 0; i < 16; i++) B[i] = (B[i] + x[i]) | 0;
  }

  function blockMix(B, Y, r) { // B, Y: Uint32Array(32r)
    const X = B.slice((2 * r - 1) * 16, 2 * r * 16);
    for (let i = 0; i < 2 * r; i++) {
      for (let j = 0; j < 16; j++) X[j] ^= B[i * 16 + j];
      salsa208(X);
      Y.set(X, (i & 1) ? (r + (i >> 1)) * 16 : (i >> 1) * 16);
    }
    B.set(Y);
  }

  function scrypt(password, salt, N, r, p, dkLen) {
    const blockWords = 32 * r;
    const B = pbkdf2Sha256(password, salt, 1, p * 128 * r);
    const V = new Uint32Array(blockWords * N), X = new Uint32Array(blockWords), Y = new Uint32Array(blockWords);
    const dv = new DataView(B.buffer);
    for (let k = 0; k < p; k++) {
      const off = k * 128 * r;
      for (let i = 0; i < blockWords; i++) X[i] = dv.getUint32(off + i * 4, true);
      for (let i = 0; i < N; i++) { V.set(X, i * blockWords); blockMix(X, Y, r); }
      for (let i = 0; i < N; i++) {
        const j = X[(2 * r - 1) * 16] & (N - 1);
        for (let t = 0; t < blockWords; t++) X[t] ^= V[j * blockWords + t];
        blockMix(X, Y, r);
      }
      for (let i = 0; i < blockWords; i++) dv.setUint32(off + i * 4, X[i], true);
    }
    return pbkdf2Sha256(password, B, 1, dkLen);
  }

  const utf8 = (s) => new TextEncoder().encode(s);
  const toHex = (b) => Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('');

  // ------------------------------------------------------------------ BIP39
  const WORDLIST_SHA256 = '2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda';
  if (!Array.isArray(WORDLIST) || WORDLIST.length !== 2048 ||
      toHex(sha256(utf8(WORDLIST.join('\n') + '\n'))) !== WORDLIST_SHA256) {
    throw new Error('BIP39 wordlist missing or corrupted');
  }
  const INDEX = new Map(WORDLIST.map((w, i) => [w, i]));
  const PREFIX4 = new Map(WORDLIST.map((w, i) => [w.slice(0, 4), i]));

  class ColorProofError extends Error {}

  function normalizeWords(text) {
    return String(text).replace(/[,;]/g, ' ').toLowerCase().split(/\s+/).filter(Boolean).map((tok) => {
      if (INDEX.has(tok)) return tok;
      if (tok.length >= 4 && PREFIX4.has(tok.slice(0, 4))) {
        const w = WORDLIST[PREFIX4.get(tok.slice(0, 4))];
        if (w.startsWith(tok)) return w;
      }
      throw new ColorProofError(`'${tok}' is not a BIP39 English word`);
    });
  }

  function mnemonicToEntropy(words) {
    const n = words.length;
    if (n !== 12 && n !== 24) throw new ColorProofError(`Mnemonic must have 12 or 24 words (got ${n})`);
    let bits = '';
    for (const w of words) {
      if (!INDEX.has(w)) throw new ColorProofError(`'${w}' is not a BIP39 English word`);
      bits += INDEX.get(w).toString(2).padStart(11, '0');
    }
    const csLen = n / 3;
    const ent = new Uint8Array((bits.length - csLen) / 8);
    for (let i = 0; i < ent.length; i++) ent[i] = parseInt(bits.slice(i * 8, i * 8 + 8), 2);
    const expected = sha256(ent)[0].toString(2).padStart(8, '0').slice(0, csLen);
    if (bits.slice(-csLen) !== expected) throw new ColorProofError('Invalid BIP39 checksum (a word is wrong or misplaced)');
    return ent;
  }

  function entropyToMnemonic(ent) {
    if (ent.length !== 16 && ent.length !== 32) throw new ColorProofError('Entropy must be 16 or 32 bytes');
    let bits = Array.from(ent, (b) => b.toString(2).padStart(8, '0')).join('');
    bits += sha256(ent)[0].toString(2).padStart(8, '0').slice(0, ent.length / 4);
    const out = [];
    for (let i = 0; i < bits.length; i += 11) out.push(WORDLIST[parseInt(bits.slice(i, i + 11), 2)]);
    return out;
  }

  function isValid(words) { try { mnemonicToEntropy(words); return true; } catch (e) { return false; } }

  // ------------------------------------------------------------------ randomness
  function randomBytes(n) { const b = new Uint8Array(n); globalThis.crypto.getRandomValues(b); return b; }
  function randBelow(n) { // unbiased, n <= 2^32
    const lim = Math.floor(0x100000000 / n) * n;
    const buf = new Uint32Array(1);
    for (;;) { globalThis.crypto.getRandomValues(buf); if (buf[0] < lim) return buf[0] % n; }
  }
  function shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = randBelow(i + 1); [a[i], a[j]] = [a[j], a[i]]; } return a; }

  // ------------------------------------------------------------------ format v1
  const CMYK_BASE = 101, CODE_SPACE = 101 ** 4, PAYLOAD_MOD = 1e6, DECOY_MIN = 17e6;
  const SCRYPT = { N: 1 << 17, r: 8, p: 1 };
  const SALT_PREFIX = 'ColorProof-v1:';
  const MAX_COMBINATIONS = 4096;
  const REFERENCE_PATCHES = [[0, 0, 0, 100], [0, 0, 0, 50], [0, 0, 0, 25], [100, 100, 100, 100], [40, 40, 40, 100]];

  function layout(nWords) {
    if (nWords === 12) return { data: [0, 2, 4, 6, 8, 10, 12, 14], parity: 15 };
    if (nWords === 24) return { data: Array.from({ length: 16 }, (_, i) => i), parity: 16 };
    throw new ColorProofError('Only 12 and 24 word mnemonics are supported');
  }

  function newJobId() { return toHex(randomBytes(4)).toUpperCase(); }
  function normalizeJobId(job) {
    const j = String(job || '').replace(/[^0-9a-f]/gi, '').toUpperCase();
    if (j.length !== 8) throw new ColorProofError('Job ID must contain 8 hexadecimal characters, e.g. 3F9A-21C7');
    return j;
  }
  function formatJobId(job) { const j = normalizeJobId(job); return `${j.slice(0, 4)}-${j.slice(4)}`; }

  function deriveKey(password, jobId, length) {
    return scrypt(utf8(password.normalize('NFKD')), utf8(SALT_PREFIX + normalizeJobId(jobId)),
      SCRYPT.N, SCRYPT.r, SCRYPT.p, length);
  }

  function applyPassword(words, password, jobId) {
    if (!password) return words.slice();
    const ent = mnemonicToEntropy(words);
    const key = deriveKey(password, jobId, ent.length);
    return entropyToMnemonic(ent.map((b, i) => b ^ key[i]));
  }

  function wordsToCodes(words) {
    const { data } = layout(words.length);
    const digits = words.map((w) => String(INDEX.get(w) + 1).padStart(4, '0')).join('');
    return data.map((p, i) => p * PAYLOAD_MOD + parseInt(digits.slice(i * 6, i * 6 + 6), 10));
  }

  function parityCode(codes, nWords) {
    return layout(nWords).parity * PAYLOAD_MOD + codes.reduce((s, c) => s + (c % PAYLOAD_MOD), 0) % PAYLOAD_MOD;
  }

  function chunksToWords(chunks) {
    const digits = chunks.map((c) => String(c).padStart(6, '0')).join('');
    const out = [];
    for (let i = 0; i < digits.length; i += 4) {
      const idx = parseInt(digits.slice(i, i + 4), 10);
      if (idx < 1 || idx > 2048) return null;
      out.push(WORDLIST[idx - 1]);
    }
    return out;
  }

  function codeToCmyk(n) {
    if (!(n >= 0 && n < CODE_SPACE)) throw new ColorProofError('Code out of range');
    return [Math.floor(n / CMYK_BASE ** 2) % CMYK_BASE, Math.floor(n / CMYK_BASE) % CMYK_BASE,
      n % CMYK_BASE, Math.floor(n / CMYK_BASE ** 3)];
  }
  function cmykToCode(c, m, y, k) {
    for (const v of [c, m, y, k]) if (!(v >= 0 && v <= 100)) throw new ColorProofError('CMYK values must be between 0 and 100');
    return ((k * CMYK_BASE + c) * CMYK_BASE + m) * CMYK_BASE + y;
  }
  const cmykLabel = ([c, m, y, k]) => `C${c} M${m} Y${y} K${k}`;
  const codeToHex = (n) => '#' + n.toString(16).toUpperCase().padStart(6, '0');
  // Approximate on-screen colour (the printed values are what matter, not the colour)
  function cmykToRgb([c, m, y, k]) {
    return [c, m, y].map((v) => Math.round(255 * (1 - v / 100) * (1 - k / 100)));
  }

  // opts.jobId is for tests only: reusing a Job ID with the same password reuses the XOR mask.
  function encode(mnemonic, opts = {}) {
    const password = opts.password || '';
    const decoys = opts.decoys === undefined ? 6 : opts.decoys;
    const words = normalizeWords(mnemonic);
    mnemonicToEntropy(words);
    const jobId = opts.jobId ? normalizeJobId(opts.jobId) : newJobId();
    const printed = applyPassword(words, password, jobId);
    const codes = wordsToCodes(printed);
    const patches = codes.map((c) => ({ cmyk: codeToCmyk(c), kind: 'data' }));
    if (opts.parity !== false) patches.push({ cmyk: codeToCmyk(parityCode(codes, words.length)), kind: 'parity' });
    if (opts.references !== false) REFERENCE_PATCHES.forEach((p) => patches.push({ cmyk: p.slice(), kind: 'decoy' }));
    for (let i = 0; i < decoys; i++) patches.push({ cmyk: codeToCmyk(DECOY_MIN + randBelow(CODE_SPACE - DECOY_MIN)), kind: 'decoy' });
    shuffle(patches);
    patches.forEach((p) => { p.label = cmykLabel(p.cmyk); });
    const proof = { jobId, nWords: words.length, protected: !!password, patches, hexCodes: codes.map(codeToHex) };

    const check = decode(patches.map((p) => p.label).join(' '), { password, jobId });
    if (check.length !== 1 || check[0].words.join(' ') !== words.join(' ')) {
      throw new ColorProofError('Internal self-check failed — nothing was produced');
    }
    return proof;
  }

  const CMYK_RE = /C\s*[:=]?\s*(\d{1,3})\s*%?[\s,;/]*M\s*[:=]?\s*(\d{1,3})\s*%?[\s,;/]*[YJ]\s*[:=]?\s*(\d{1,3})\s*%?[\s,;/]*[KN]\s*[:=]?\s*(\d{1,3})\s*%?/gi;
  const HEX_RE = /#([0-9A-Fa-f]{6})\b/g;

  function parseCodes(text) {
    const codes = [];
    for (const m of text.matchAll(CMYK_RE)) codes.push(cmykToCode(+m[1], +m[2], +m[3], +m[4]));
    const rest = text.replace(CMYK_RE, ' ');
    for (const m of rest.matchAll(HEX_RE)) codes.push(parseInt(m[1], 16));
    return codes;
  }

  function* product(lists) {
    if (!lists.length) { yield []; return; }
    const [head, ...tail] = lists;
    for (const h of head) for (const t of product(tail)) yield [h, ...t];
  }

  function candidates(codes, nWords) {
    const { data, parity } = layout(nWords);
    const buckets = new Map();
    for (const c of codes) {
      const p = Math.floor(c / PAYLOAD_MOD);
      if (!buckets.has(p)) buckets.set(p, new Set());
      buckets.get(p).add(c % PAYLOAD_MOD);
    }
    if (nWords === 12 && [1, 3, 5, 7, 9, 11, 13].some((p) => buckets.has(p))) return [];
    const parities = [...(buckets.get(parity) || [])].sort((a, b) => a - b);
    const missing = data.filter((p) => !buckets.has(p));
    if (missing.length > 1 || (missing.length && !parities.length)) return [];
    const present = data.map((p) => (buckets.has(p) ? [...buckets.get(p)].sort((a, b) => a - b) : [null]));
    const out = [];
    let n = 0;
    for (const combo of product(present)) {
      if (n++ >= MAX_COMBINATIONS) break;
      if (missing.length) {
        const i = data.indexOf(missing[0]);
        const known = combo.reduce((s, c) => s + (c || 0), 0);
        for (const par of parities) {
          const filled = combo.slice();
          filled[i] = (((par - known) % PAYLOAD_MOD) + PAYLOAD_MOD) % PAYLOAD_MOD;
          out.push([filled, 'recovered', `patch #${missing[0]} rebuilt from parity`]);
        }
        continue;
      }
      const total = combo.reduce((s, c) => s + c, 0) % PAYLOAD_MOD;
      if (!parities.length) out.push([combo, 'absent', '']);
      else if (parities.includes(total)) out.push([combo, 'ok', '']);
      else {
        out.push([combo, 'mismatch', 'parity mismatch']);
        for (let i = 0; i < combo.length; i++) {
          for (const par of parities) {
            const fixed = combo.slice();
            fixed[i] = (((par - (total - combo[i])) % PAYLOAD_MOD) + PAYLOAD_MOD) % PAYLOAD_MOD;
            out.push([fixed, 'corrected', `patch #${data[i]} looked wrong and was corrected from parity`]);
          }
        }
      }
    }
    return out;
  }

  const RANK = { ok: 0, absent: 0, recovered: 1, corrected: 2, mismatch: 3 };

  function decode(textOrCodes, opts = {}) {
    const codes = typeof textOrCodes === 'string' ? parseCodes(textOrCodes) : textOrCodes.slice();
    const password = opts.password || '';
    if (password && !opts.jobId) throw new ColorProofError('The Job ID printed on the proof is required with a password');
    const found = new Map();
    for (const nWords of [24, 12]) {
      for (const [chunks, status, note] of candidates(codes, nWords)) {
        const words = chunksToWords(chunks);
        if (!words || !isValid(words)) continue;
        const finalWords = password ? applyPassword(words, password, opts.jobId) : words;
        const key = finalWords.join(' ');
        if (!found.has(key) || RANK[status] < RANK[found.get(key).parity]) {
          found.set(key, { words: finalWords, printedWords: words, parity: status, note, mnemonic: key });
        }
      }
    }
    const results = [...found.values()];
    const clean = results.filter((r) => r.parity === 'ok' || r.parity === 'absent');
    return clean.length ? clean : results;
  }

  function generateMnemonic(nWords) {
    return entropyToMnemonic(randomBytes(nWords === 24 ? 32 : 16)).join(' ');
  }

  return {
    VERSION: '1.1.0', ColorProofError,
    sha256, hmacSha256, pbkdf2Sha256, scrypt, toHex, utf8,
    normalizeWords, mnemonicToEntropy, entropyToMnemonic, isValid, generateMnemonic,
    newJobId, normalizeJobId, formatJobId, deriveKey, applyPassword,
    wordsToCodes, parityCode, chunksToWords, codeToCmyk, cmykToCode, cmykLabel, codeToHex, cmykToRgb,
    encode, decode, parseCodes, REFERENCE_PATCHES,
  };
}));

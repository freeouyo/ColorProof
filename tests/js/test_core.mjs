// Run: node --test tests/js/test_core.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const root = new URL('../../', import.meta.url).pathname;
const C = require(root + 'web/core.js')(
  readFileSync(root + 'python/colorproof/data/english.txt', 'utf8').trim().split('\n'));

test('sha256 / pbkdf2 / scrypt vectors', () => {
  assert.equal(C.toHex(C.sha256(C.utf8('abc'))), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
  assert.equal(C.toHex(C.pbkdf2Sha256(C.utf8('passwd'), C.utf8('salt'), 1, 64)),
    '55ac046e56e3089fec1691c22544b605f94185216dde0465e68b9d57c20dacbc49ca9cccf179b645991664b39d77ef317c71b845b1e30bd509112041d3a19783');
  // RFC 7914 section 12
  assert.equal(C.toHex(C.scrypt(C.utf8(''), C.utf8(''), 16, 1, 1, 64)),
    '77d6576238657b203b19ca42c18a0497f16b4844e3074ae8dfdffa3fede21442fcd0069ded0948f8326a753a0fc81f17e8d3e0fb2e0d3628cf35e20c38d18906');
  assert.equal(C.toHex(C.scrypt(C.utf8('password'), C.utf8('NaCl'), 1024, 8, 16, 64)),
    'fdbabe1c9d3472007856e7190d01e9fe7c6ad7cbc8237830e77376634b3731622eaf30d92e22a3886ff109279d9830dac727afb94a83ee6d8360cbdfa2cc0640');
});

test('BIP39 roundtrip and checksum', () => {
  for (let i = 0; i < 50; i++) {
    const m = C.generateMnemonic(i % 2 ? 24 : 12);
    const ent = C.mnemonicToEntropy(m.split(' '));
    assert.equal(C.entropyToMnemonic(ent).join(' '), m);
  }
  assert.throws(() => C.mnemonicToEntropy(Array(12).fill('abandon')));
});

test('encode/decode with decoys, shuffling, password and a lost patch', () => {
  for (const n of [12, 24]) {
    const m = C.generateMnemonic(n);
    const p = C.encode(m, { password: 'pw', jobId: '0123-abcd', decoys: 8 });
    const data = p.patches.filter((x) => x.kind === 'data');
    const text = p.patches.filter((x) => x !== data[1]).map((x) => x.label).reverse().join('\n');
    const r = C.decode(text, { password: 'pw', jobId: '0123ABCD' });
    assert.equal(r.length, 1);
    assert.equal(r[0].mnemonic, m);
    assert.equal(r[0].parity, 'recovered');
    const decoy = C.decode(text);
    assert.notEqual(decoy[0].mnemonic, m);
    assert.ok(C.isValid(decoy[0].words));
  }
});

test('contradictory value for one position is resolved by parity', () => {
  const m = C.generateMnemonic(24);
  const p = C.encode(m, { decoys: 0, references: false });
  const d = p.patches.find((x) => x.kind === 'data');
  const [c, mm, y, k] = d.cmyk;
  const text = p.patches.map((x) => x.label).join(' ') + ` C${c} M${mm} Y${(y + 37) % 101} K${k}`;
  const r = C.decode(text);
  assert.equal(r.length, 1);
  assert.equal(r[0].mnemonic, m);
  assert.equal(r[0].parity, 'ok');
});

// v1.2 print templates
import './test_templates.mjs';

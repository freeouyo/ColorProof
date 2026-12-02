// Print templates (v1.2). Imported by test_core.mjs, or run alone: node --test tests/js/test_templates.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const root = new URL('../../', import.meta.url).pathname;
const C = require(root + 'web/core.js')(
  readFileSync(root + 'python/colorproof/data/english.txt', 'utf8').trim().split('\n'));
const T = require(root + 'web/templates.js');

const FORBIDDEN = /\b(?:seed|mnemonic|backup|crypto\w*|bip-?39|wallet|bitcoin|recovery|password|passphrase|ledger|trezor)\b/i;
const JOB_RE = /\b[0-9A-F]{4}-[0-9A-F]{4}\b/gi;

test('every template holds all patches, decodes, and stays discreet', () => {
  for (const n of [12, 24]) {
    const m = C.generateMnemonic(n);
    const proof = C.encode(m, { password: 'pw', decoys: 8 });
    for (const template of T.TEMPLATES) {
      for (const paper of Object.keys(T.PAPERS)) {
        const page = T.build(proof, { template, paper, title: 'Lake Annecy' });
        assert.equal(page.labels.length, proof.patches.length);
        assert.deepEqual([page.width, page.height], T.PAPERS[paper]);
        const text = T.pageText(page);
        assert.deepEqual(C.parseCodes(text).sort(), proof.patches.map((p) => C.cmykToCode(...p.cmyk)).sort());
        assert.equal(C.decode(text, { password: 'pw', jobId: proof.jobId })[0].mnemonic, m);
        assert.ok(!FORBIDDEN.test(text + page.title), `${template}: ${text.match(FORBIDDEN)}`);
        assert.ok(!text.toLowerCase().replace(/\s/g, '').includes('colorproof'));
        assert.deepEqual(text.match(JOB_RE), [C.formatJobId(proof.jobId)]);
      }
    }
  }
});

test('too many patches and unknown options are explicit errors', () => {
  const proof = C.encode(C.generateMnemonic(24), { decoys: 120 });
  for (const template of T.TEMPLATES) assert.throws(() => T.build(proof, { template, paper: 'letter' }), T.TemplateError);
  assert.throws(() => T.build(proof, { template: 'poster' }), T.TemplateError);
  assert.throws(() => T.build(proof, { paper: 'a3' }), T.TemplateError);
});

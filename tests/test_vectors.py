"""Frozen v1 test vectors, checked against the package, the JS core and the minimal decoder."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "python"))

from colorproof import codec  # noqa: E402

with open(os.path.join(ROOT, "vectors.json"), encoding="utf-8") as f:
    DATA = json.load(f)
VECTORS = DATA["vectors"]
IDS = [v["name"] for v in VECTORS]

spec = importlib.util.spec_from_file_location("recover", os.path.join(ROOT, "recovery", "colorproof_recover.py"))
recover = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recover)


def test_vectors_file_is_frozen():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_vectors.py"), "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_recovery_kit_wordlist_identical():
    a = open(os.path.join(ROOT, "recovery", "english.txt"), "rb").read()
    b = open(os.path.join(ROOT, "python", "colorproof", "data", "english.txt"), "rb").read()
    assert a == b


@pytest.mark.parametrize("v", VECTORS, ids=IDS)
def test_package_matches_vector(v):
    words = v["mnemonic"].split()
    printed = codec.apply_password(words, v["password"], v["job_id"])
    assert " ".join(printed) == v["printed_mnemonic"]
    codes = codec.words_to_codes(printed)
    assert codes == v["data_codes"]
    assert codec.parity_code(codes, len(words)) == v["parity_code"]
    assert [codec.cmyk_label(codec.code_to_cmyk(c)) for c in codes] == v["data_labels"]
    assert [codec.code_to_hex(c) for c in codes] == v["bip39colors_hex"]
    for key in ("strip", "strip_missing_one"):
        text = " ".join(v[key])
        assert [r.mnemonic for r in codec.decode(text, password=v["password"], job_id=v["job_id"])] == [v["mnemonic"]]
        assert [r.mnemonic for r in codec.decode(text)] == [v["printed_mnemonic"]]


@pytest.mark.parametrize("v", VECTORS, ids=IDS)
def test_minimal_decoder_matches_vector(v):
    for key in ("strip", "strip_missing_one"):
        codes = recover.read_codes(" ".join(v[key]))
        assert [" ".join(w) for w in recover.recover(codes, v["password"], v["job_id"])] == [v["mnemonic"]]


NODE = shutil.which("node")
JS = """
const fs = require('fs');
const root = process.argv[1];
const C = require(root + '/web/core.js')(
  fs.readFileSync(root + '/python/colorproof/data/english.txt', 'utf8').trim().split('\\n'));
const data = JSON.parse(fs.readFileSync(root + '/vectors.json', 'utf8'));
const out = data.vectors.map((v) => {
  const printed = C.applyPassword(v.mnemonic.split(' '), v.password, v.job_id).join(' ');
  const codes = C.wordsToCodes(printed.split(' '));
  return {
    printed, codes, parity: C.parityCode(codes, codes.length === 8 ? 12 : 24),
    full: C.decode(v.strip.join(' '), { password: v.password, jobId: v.job_id }).map((r) => r.mnemonic),
    missing: C.decode(v.strip_missing_one.join(' '), { password: v.password, jobId: v.job_id }).map((r) => r.mnemonic),
  };
});
process.stdout.write(JSON.stringify(out));
"""


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_js_matches_vectors():
    out = json.loads(subprocess.run([NODE, "-e", JS, ROOT], capture_output=True, text=True, check=True).stdout)
    for v, o in zip(VECTORS, out):
        assert o["printed"] == v["printed_mnemonic"], v["name"]
        assert o["codes"] == v["data_codes"], v["name"]
        assert o["parity"] == v["parity_code"], v["name"]
        assert o["full"] == [v["mnemonic"]] and o["missing"] == [v["mnemonic"]], v["name"]


def test_spec_listing_matches_recovery_script():
    spec_text = open(os.path.join(ROOT, "SPEC.md"), encoding="utf-8").read()
    listing = spec_text.split("## Appendix B", 1)[1].split("```python\n", 1)[1].rsplit("```", 1)[0]
    assert listing == open(os.path.join(ROOT, "recovery", "colorproof_recover.py"), encoding="utf-8").read()

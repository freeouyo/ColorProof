import json
import os
import random
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "python"))

from colorproof import bip39, codec  # noqa: E402

PW, JOB = "correct horse battery", "3F9A-21C7"


def rand_mnemonic(n_words=12):
    return " ".join(bip39.entropy_to_mnemonic(os.urandom(16 if n_words == 12 else 32)))


def labels(proof, kinds=("data", "parity", "decoy")):
    return [p.label for p in proof.patches if p.kind in kinds]


# ------------------------------------------------------------------ BIP39
def test_wordlist_integrity():
    assert len(bip39.WORDLIST) == 2048 and bip39.WORDLIST[0] == "abandon" and bip39.WORDLIST[-1] == "zoo"


@pytest.mark.parametrize("size", [16, 32])
def test_bip39_matches_reference(size):
    mnemonic_lib = pytest.importorskip("mnemonic")
    ref = mnemonic_lib.Mnemonic("english")
    for _ in range(50):
        ent = os.urandom(size)
        words = bip39.entropy_to_mnemonic(ent)
        assert " ".join(words) == ref.to_mnemonic(ent)
        assert bip39.mnemonic_to_entropy(words) == ent


def test_bip39_rejects_bad_checksum_and_abbreviations():
    with pytest.raises(bip39.BIP39Error):
        bip39.mnemonic_to_entropy(["abandon"] * 12)
    m = rand_mnemonic()
    short = " ".join(w[:4] for w in m.split())
    assert bip39.normalize_words(short) == m.split()


# ------------------------------------------------------------------ BIP39Colors compatibility
def test_bip39colors_digit_scheme():
    # Example from the BIP39Colors README (its checksum is not valid, so test the raw scheme only)
    words = "master milk advice kid insect siege riot arrive alcohol mutual mask stay".split()
    hexes = sorted(codec.code_to_hex(c) for c in codec.words_to_codes(words))
    assert hexes == sorted(["#01AB63", "#225531", "#3E8775", "#613911", "#7C5809", "#98BDC1", "#B8E412", "#E3AFE8"])


def test_decode_bip39colors_hex_input():
    m = rand_mnemonic(24)
    hexes = [codec.code_to_hex(c) for c in codec.words_to_codes(m.split())]
    random.shuffle(hexes)
    assert [r.mnemonic for r in codec.decode(" ".join(hexes))] == [m]


# ------------------------------------------------------------------ CMYK
def test_cmyk_bijection():
    for n in [0, 1, 100, 101, codec.CODE_SPACE - 1] + [random.randrange(codec.CODE_SPACE) for _ in range(500)]:
        cmyk = codec.code_to_cmyk(n)
        assert all(0 <= v <= 100 for v in cmyk)
        assert codec.cmyk_to_code(*cmyk) == n
    assert codec.parse_codes("c 12 m 0 j 99 n 3, C:1% M:2% Y:3% K:4%") == [
        codec.cmyk_to_code(12, 0, 99, 3), codec.cmyk_to_code(1, 2, 3, 4)]


def test_reference_patches_are_decoys():
    for p in codec.REFERENCE_PATCHES:
        assert codec.cmyk_to_code(*p) >= codec.DECOY_MIN


# ------------------------------------------------------------------ encode / decode
@pytest.mark.parametrize("n_words", [12, 24])
def test_roundtrip_any_order_with_decoys(n_words):
    m = rand_mnemonic(n_words)
    proof = codec.encode(m, decoys=10)
    lab = labels(proof)
    random.shuffle(lab)
    res = codec.decode("\n".join(lab))
    assert [r.mnemonic for r in res] == [m] and res[0].parity == "ok"


@pytest.mark.parametrize("n_words", [12, 24])
def test_password_layer_gives_valid_decoy(n_words):
    m = rand_mnemonic(n_words)
    proof = codec.encode(m, password=PW, job_id=JOB)
    text = " ".join(labels(proof))
    decoy = codec.decode(text)
    assert len(decoy) == 1 and decoy[0].mnemonic != m and bip39.is_valid(decoy[0].words)
    assert codec.decode(text, password=PW, job_id="3f9a21c7")[0].mnemonic == m
    assert codec.decode(text, password="wrong", job_id=JOB)[0].mnemonic != m
    with pytest.raises(codec.ColorProofError):
        codec.decode(text, password=PW)


@pytest.mark.parametrize("n_words", [12, 24])
def test_missing_patch_rebuilt_from_parity(n_words):
    m = rand_mnemonic(n_words)
    proof = codec.encode(m)
    data = [p for p in proof.patches if p.kind == "data"]
    for lost in data:
        text = " ".join(p.label for p in proof.patches if p is not lost)
        res = codec.decode(text)
        assert [r.mnemonic for r in res] == [m] and res[0].parity == "recovered"
    two_lost = " ".join(p.label for p in proof.patches if p not in data[:2])
    assert codec.decode(two_lost) == []


def test_mistyped_patch_is_corrected():
    hits = 0
    for _ in range(20):
        m = rand_mnemonic(24)
        proof = codec.encode(m, decoys=0, references=False)
        data = [p for p in proof.patches if p.kind == "data"]
        bad = data[5]
        c, mm, y, k = bad.cmyk
        typo = (c, mm, (y + 1) % 101, k)
        text = " ".join(codec.cmyk_label(typo) if p is bad else p.label for p in proof.patches)
        res = codec.decode(text)
        assert m in [r.mnemonic for r in res]
        hits += len(res) == 1
    assert hits >= 15  # nearly always a unique answer for 24 words


def test_encode_rejects_invalid_input():
    with pytest.raises(bip39.BIP39Error):
        codec.encode("abandon " * 12)
    with pytest.raises(codec.ColorProofError):
        codec.encode(rand_mnemonic(), job_id="XYZ")


# ------------------------------------------------------------------ Python <-> JavaScript
NODE = shutil.which("node")
JS = """
const fs = require('fs');
const C = require(process.argv[1] + '/web/core.js')(
  fs.readFileSync(process.argv[1] + '/python/colorproof/data/english.txt', 'utf8').trim().split('\\n'));
const req = JSON.parse(fs.readFileSync(0, 'utf8'));
let out;
if (req.op === 'encode') {
  const p = C.encode(req.mnemonic, { password: req.password, jobId: req.job });
  out = { labels: p.patches.map(x => x.label), job: p.jobId };
} else if (req.op === 'decode') {
  out = { mnemonics: C.decode(req.text, { password: req.password, jobId: req.job }).map(r => r.mnemonic) };
} else {
  out = { key: C.toHex(C.deriveKey(req.password, req.job, 32)) };
}
process.stdout.write(JSON.stringify(out));
"""


def node(req):
    r = subprocess.run([NODE, "-e", JS, ROOT], input=json.dumps(req), capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_js_python_same_key():
    assert node({"op": "key", "password": "pâté ß 🔑", "job": JOB})["key"] == \
        codec.derive_key("pâté ß 🔑", JOB, 32).hex()


@pytest.mark.skipif(not NODE, reason="node not installed")
@pytest.mark.parametrize("n_words", [12, 24])
def test_js_encode_python_decode(n_words):
    m = rand_mnemonic(n_words)
    out = node({"op": "encode", "mnemonic": m, "password": PW, "job": JOB})
    assert codec.decode(" ".join(out["labels"]), password=PW, job_id=out["job"])[0].mnemonic == m


@pytest.mark.skipif(not NODE, reason="node not installed")
@pytest.mark.parametrize("n_words", [12, 24])
def test_python_encode_js_decode(n_words):
    m = rand_mnemonic(n_words)
    proof = codec.encode(m, password=PW)
    out = node({"op": "decode", "text": " ".join(labels(proof)), "password": PW, "job": proof.job_id})
    assert out["mnemonics"] == [m]


# ------------------------------------------------------------------ robustness (v1.1)
def test_duplicated_patches_are_harmless():
    m = rand_mnemonic(24)
    lab = labels(codec.encode(m))
    assert [r.mnemonic for r in codec.decode(" ".join(lab + lab[:5]))] == [m]


@pytest.mark.parametrize("n_words", [12, 24])
def test_contradictory_values_resolved_by_parity(n_words):
    m = rand_mnemonic(n_words)
    proof = codec.encode(m, decoys=0, references=False)
    data = [p for p in proof.patches if p.kind == "data"]
    c, mm, y, k = data[2].cmyk
    intruder = codec.cmyk_label((c, mm, (y + 37) % 101, k))  # same position, other value
    res = codec.decode(" ".join(labels(proof) + [intruder]))
    assert [r.mnemonic for r in res] == [m] and res[0].parity == "ok"


@pytest.mark.parametrize("n_words", [12, 24])
def test_without_parity_patch(n_words):
    m = rand_mnemonic(n_words)
    proof = codec.encode(m, parity=False)
    assert not [p for p in proof.patches if p.kind == "parity"]
    res = codec.decode(" ".join(labels(proof)))
    assert [r.mnemonic for r in res] == [m] and res[0].parity == "absent"
    data = [p for p in proof.patches if p.kind == "data"]
    assert codec.decode(" ".join(p.label for p in proof.patches if p is not data[0])) == []


def test_invalid_and_garbage_input():
    assert codec.decode("") == []
    assert codec.decode("hello world #GGGGGG C1 M2") == []
    with pytest.raises(codec.ColorProofError):
        codec.parse_codes("C101 M0 Y0 K0")
    m = rand_mnemonic(12)
    lab = labels(codec.encode(m, parity=False, decoys=0, references=False))
    assert codec.decode(" ".join(lab[:-1])) == []  # one data patch missing, no parity: explicit failure


def test_cli_has_no_job_option_for_encode():
    from colorproof import cli
    with pytest.raises(SystemExit):
        cli.main(["encode", "--job", "00000000", "--no-password"])

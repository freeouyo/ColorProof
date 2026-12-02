"""Print templates (v1.2): discretion, Job ID, data integrity, Python<->JS mirror, PDF output,
and a restore from a simulated black and white photocopy (OCR)."""
import datetime as dt
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "python"))

from colorproof import bip39, codec, templates  # noqa: E402

with open(os.path.join(ROOT, "vectors.json"), encoding="utf-8") as f:
    VECTORS = {v["name"]: v for v in json.load(f)["vectors"]}

CASES = [(t, p) for t in templates.TEMPLATES for p in templates.PAPERS]
IDS = [f"{t}-{p}" for t, p in CASES]
NOW = dt.datetime(2026, 12, 2, 8, 28)
FORBIDDEN = re.compile(r"\b(?:seed|mnemonic|backup|crypto\w*|bip-?39|wallet|bitcoin|"
                       r"recovery|password|passphrase|ledger|trezor)\b", re.I)
JOB_RE = re.compile(r"\b[0-9A-F]{4}-[0-9A-F]{4}\b", re.I)


def rand_mnemonic(n_words=24):
    return " ".join(bip39.entropy_to_mnemonic(os.urandom(16 if n_words == 12 else 32)))


def vector_proof(name):
    """Deterministic proof dict from a frozen vector (same patches, same order every run)."""
    v = VECTORS[name]
    codes = codec.parse_codes(" ".join(v["strip"]))
    return v, {"job_id": v["job_id"], "patches": [{"cmyk": codec.code_to_cmyk(c)} for c in codes]}


def seeded(seed=1):
    return random.Random(seed).random


# ------------------------------------------------------------------ data integrity and discretion
@pytest.mark.parametrize("template,paper", CASES, ids=IDS)
@pytest.mark.parametrize("n_words", [12, 24])
def test_page_holds_every_patch_and_decodes(template, paper, n_words):
    m = rand_mnemonic(n_words)
    proof = codec.encode(m, password="pw", decoys=8)
    page = templates.build(proof, template, paper)
    assert len(page["labels"]) == len(proof.patches)
    text = templates.page_text(page)
    # Every CMYK value on the page is a patch value, and nothing else parses as one.
    assert sorted(codec.parse_codes(text)) == sorted(codec.cmyk_to_code(*p.cmyk) for p in proof.patches)
    assert codec.decode(text, password="pw", job_id=proof.job_id)[0].mnemonic == m


@pytest.mark.parametrize("template,paper", CASES, ids=IDS)
def test_page_is_discreet(template, paper):
    proof = codec.encode(rand_mnemonic(), password="pw")
    for _ in range(5):
        page = templates.build(proof, template, paper)
        text = templates.page_text(page) + "\n" + page["title"]
        assert not FORBIDDEN.search(text), FORBIDDEN.search(text)
        assert "colorproof" not in text.lower().replace(" ", "")  # "COLOUR PROOF" itself is the disguise


@pytest.mark.parametrize("template,paper", CASES, ids=IDS)
def test_job_id_is_the_only_hex_group(template, paper):
    for _ in range(10):
        proof = codec.encode(rand_mnemonic(12))
        page = templates.build(proof, template, paper)
        found = JOB_RE.findall(templates.page_text(page))
        assert found == [codec.format_job_id(proof.job_id)]


@pytest.mark.parametrize("template,paper", CASES, ids=IDS)
def test_layout_stays_on_the_paper(template, paper):
    proof = codec.encode(rand_mnemonic(24), decoys=24)  # 16 + 1 + 5 + 24 = 46 patches
    page = templates.build(proof, template, paper)
    W, H = page["width"], page["height"]
    for it in page["items"]:
        xs = [it[k] for k in ("x", "x1", "x2", "cx") if k in it]
        ys = [it[k] for k in ("y", "y1", "y2", "cy") if k in it]
        assert all(0 <= x <= W for x in xs) and all(0 <= y <= H for y in ys), it
        if it["t"] in ("rect", "image"):
            assert it["x"] + it["w"] <= W and it["y"] + it["h"] <= H, it
    boxes = page["labels"]
    for i, a in enumerate(boxes):  # label boxes never overlap
        for b in boxes[i + 1:]:
            assert a[0] + a[2] <= b[0] + 1e-6 or b[0] + b[2] <= a[0] + 1e-6 or \
                a[1] + a[3] <= b[1] + 1e-6 or b[1] + b[3] <= a[1] + 1e-6


def test_too_many_patches_is_an_explicit_error():
    proof = codec.encode(rand_mnemonic(24), decoys=120)
    for t in templates.TEMPLATES:
        with pytest.raises(templates.TemplateError):
            templates.build(proof, t, "letter")
    with pytest.raises(templates.TemplateError):
        templates.build(proof, "poster", "a4")
    with pytest.raises(templates.TemplateError):
        templates.build(codec.encode(rand_mnemonic(12)), "color-proof", "a3")


# ------------------------------------------------------------------ PDF output
@pytest.mark.parametrize("template,paper", CASES, ids=IDS)
def test_pdf_text_and_metadata(template, paper):
    pypdf = pytest.importorskip("pypdf")
    from colorproof.render_pdf import render
    m = rand_mnemonic(24)
    proof = codec.encode(m, password="pw")
    buf = io.BytesIO()
    render(proof, buf, template=template, paper=paper, title="Lake Annecy")
    reader = pypdf.PdfReader(io.BytesIO(buf.getvalue()))
    assert len(reader.pages) == 1
    w, h = (float(v) / 72 * 25.4 for v in reader.pages[0].mediabox.upper_right)
    assert (round(w, 1), round(h, 1)) == templates.PAPERS[paper]
    meta = " ".join(str(v) for v in (reader.metadata or {}).values())
    assert not FORBIDDEN.search(meta) and "colorproof" not in meta.lower()
    raw = buf.getvalue().lower()
    assert b"colorproof" not in raw and b"mnemonic" not in raw
    text = reader.pages[0].extract_text()
    assert JOB_RE.findall(text) == [codec.format_job_id(proof.job_id)]


# ------------------------------------------------------------------ Python <-> JavaScript mirror
NODE = shutil.which("node")
JS = """
const fs = require('fs');
const T = require(process.argv[1] + '/web/templates.js');
const req = JSON.parse(fs.readFileSync(0, 'utf8'));
const out = req.cases.map((c) => {
  let i = 0;
  const rand = () => req.rand[i++];
  const [y, mo, d, h, mi] = req.now;
  return T.build({ jobId: req.job, patches: req.patches.map((p) => ({ cmyk: p })) },
    { template: c[0], paper: c[1], rand, now: new Date(Date.UTC(y, mo - 1, d, h, mi)), title: req.title });
});
process.stdout.write(JSON.stringify(out));
"""


def _same(a, b, path="page"):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        assert abs(a - b) < 1e-6, f"{path}: {a} != {b}"
    elif isinstance(a, (list, tuple)):
        assert isinstance(b, list) and len(a) == len(b), f"{path}: {a} != {b}"
        for i, (x, y) in enumerate(zip(a, b)):
            _same(x, y, f"{path}[{i}]")
    elif isinstance(a, dict):
        assert set(a) == set(b), f"{path}: keys {set(a) ^ set(b)}"
        for k in a:
            _same(a[k], b[k], f"{path}.{k}")
    else:
        assert a == b, f"{path}: {a!r} != {b!r}"


@pytest.mark.skipif(not NODE, reason="node not installed")
@pytest.mark.parametrize("n_words", [12, 24])
def test_js_templates_mirror_python(n_words):
    proof = codec.encode(rand_mnemonic(n_words), decoys=7)
    rs = [random.random() for _ in range(4000)]
    req = {"rand": rs, "now": [2026, 12, 2, 8, 28], "job": proof.job_id, "title": "Lake Annecy",
           "patches": [list(p.cmyk) for p in proof.patches], "cases": CASES}
    out = json.loads(subprocess.run([NODE, "-e", JS, ROOT], input=json.dumps(req), capture_output=True,
                                    text=True, check=True).stdout)
    for (t, p), js_page in zip(CASES, out):
        it = iter(rs)
        py_page = templates.build(proof, t, p, rand=lambda: next(it), now=NOW, title="Lake Annecy")
        _same(py_page, js_page, f"{t}/{p}")


# ------------------------------------------------------------------ black and white photocopy restore
TESSERACT = shutil.which("tesseract")
DPI = 300


def photocopy(img):
    """Grey-only copy of a cheap office copier: contrast boost, faded toner, blur, 1-bit threshold."""
    from PIL import Image, ImageEnhance, ImageFilter
    g = img.convert("L")
    g = ImageEnhance.Contrast(g).enhance(1.6)
    g = g.point(lambda v: min(255, int(v * 0.92 + 30)))
    g = g.resize((g.width * 2 // 3, g.height * 2 // 3), Image.BILINEAR)   # 200 dpi copier
    g = g.resize((g.width * 3 // 2, g.height * 3 // 2), Image.BILINEAR)
    g = g.filter(ImageFilter.GaussianBlur(0.8))
    return g.point(lambda v: 255 if v > 150 else 0, "1").convert("L")


def read_labels(img, boxes):
    """OCR each label box like a person reading the values one patch at a time."""
    from PIL import Image
    px = DPI / 25.4
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for i, (x, y, w, h) in enumerate(boxes):
            c = img.crop((int((x - 0.6) * px), int((y - 0.2) * px), int((x + w + 0.6) * px), int((y + h + 0.3) * px)))
            c = c.resize((c.width * 2, c.height * 2), Image.LANCZOS)
            framed = Image.new("L", (c.width + 60, c.height + 60), 255)
            framed.paste(c, (30, 30))
            paths.append(os.path.join(d, f"{i:03d}.png"))
            framed.save(paths[-1])
        listing = os.path.join(d, "list.txt")
        with open(listing, "w") as f:
            f.write("\n".join(paths) + "\n")
        r = subprocess.run([TESSERACT, listing, "stdout", "--psm", "6",
                            "-c", "tessedit_char_whitelist=CMYKO0123456789 "], capture_output=True, check=True)
    return [" ".join(p.split()) for p in r.stdout.decode().replace("O", "0").split("\f")][:len(boxes)]


@pytest.mark.skipif(not TESSERACT, reason="tesseract not installed")
@pytest.mark.parametrize("template,paper", CASES, ids=IDS)
@pytest.mark.parametrize("vector", ["24w-long-passphrase", "12w-unicode-pass"])
def test_restore_from_black_and_white_photocopy(template, paper, vector):
    pdfium = pytest.importorskip("pypdfium2")
    from colorproof.render_pdf import draw_page
    v, proof = vector_proof(vector)
    page = templates.build(proof, template, paper, rand=seeded(7), now=NOW, title="Lake Annecy")
    buf = io.BytesIO()
    draw_page(page, buf)
    img = pdfium.PdfDocument(buf.getvalue())[0].render(scale=DPI / 72).to_pil()
    lines = read_labels(photocopy(img), page["labels"])

    readings = []
    for line in lines:  # a value read out of range is simply a misread patch
        m = codec._CMYK_RE.search(line)
        if m and all(int(g) <= 100 for g in m.groups()):
            readings.append(codec.cmyk_label(tuple(int(g) for g in m.groups())))
    expected = [codec.cmyk_label(p["cmyk"]) for p in proof["patches"]]
    accuracy = sum(e in readings for e in expected) / len(expected)
    assert accuracy >= 0.9, (accuracy, lines)
    res = codec.decode(" ".join(readings), password=v["password"], job_id=v["job_id"])
    assert v["mnemonic"] in [r.mnemonic for r in res], (lines, [r.parity for r in res])

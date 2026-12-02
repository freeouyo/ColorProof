#!/usr/bin/env python3
"""Render the README sample images (one per print template) from a random TEST mnemonic.

    python3 tools/make_samples.py        # needs reportlab, Pillow and pypdfium2
"""
import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "python"))

import pypdfium2 as pdfium  # noqa: E402

from colorproof import bip39, codec, templates  # noqa: E402
from colorproof.render_pdf import render  # noqa: E402

NAMES = {"color-proof": "sample-proof.png", "usage-report": "sample-usage-report.png",
         "test-page": "sample-test-page.png"}

mnemonic = " ".join(bip39.entropy_to_mnemonic(os.urandom(32)))  # throwaway test seed, never printed
proof = codec.encode(mnemonic, password="sample", decoys=6)
for template, name in NAMES.items():
    buf = io.BytesIO()
    render(proof, buf, template=template, paper="a4", title="Lake Annecy — print 30x40" if template == "color-proof" else "")
    page = pdfium.PdfDocument(buf.getvalue())[0]
    img = page.render(scale=745 / page.get_width()).to_pil().convert("RGB")
    img.save(os.path.join(ROOT, "docs", name), optimize=True)
    print(name, img.size)

"""PDF backend: draw a page model (see templates.py) with reportlab, in real CMYK."""
from __future__ import annotations

import datetime as _dt
import io

from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from . import templates
from .codec import Proof
from .image import generate_landscape, load_cover

FONTS = {"sans": "Helvetica", "sans-bold": "Helvetica-Bold", "mono": "Courier", "mono-bold": "Courier-Bold"}


def _artwork(image_path: str | None, w_mm: float, h_mm: float):
    px_w = 1800
    px_h = max(1, round(px_w * h_mm / w_mm))
    pic = load_cover(image_path, px_w, px_h) if image_path else generate_landscape(px_w, px_h)
    buf = io.BytesIO()
    pic.save(buf, format="JPEG", quality=88)
    buf.seek(0)
    return ImageReader(buf)


def draw_page(page: dict, out, image_path: str | None = None) -> None:
    """Write a one-page PDF. `out` is a path or a binary file object."""
    W, H = page["width"] * mm, page["height"] * mm
    c = canvas.Canvas(out, pagesize=(W, H))
    c.setTitle(page["title"])
    c.setAuthor("")
    c.setCreator("")
    c.setProducer("")
    c.setSubject("")
    c.setKeywords("")

    def X(v):
        return v * mm

    def Yf(v):
        return H - v * mm

    for it in page["items"]:
        t = it["t"]
        if t in ("rect", "circle"):
            fill, stroke = it["fill"], it["stroke"]
            if fill:
                c.setFillColorCMYK(*fill)
            if stroke:
                c.setStrokeColorCMYK(*stroke)
                c.setLineWidth(it["lw"] * mm)
            if t == "rect":
                c.rect(X(it["x"]), Yf(it["y"] + it["h"]), X(it["w"]), X(it["h"]),
                       fill=1 if fill else 0, stroke=1 if stroke else 0)
            else:
                c.circle(X(it["cx"]), Yf(it["cy"]), X(it["r"]), fill=1 if fill else 0, stroke=1 if stroke else 0)
        elif t == "line":
            c.setStrokeColorCMYK(*it["stroke"])
            c.setLineWidth(it["lw"] * mm)
            c.line(X(it["x1"]), Yf(it["y1"]), X(it["x2"]), Yf(it["y2"]))
        elif t == "text":
            c.setFillColorCMYK(*it["fill"])
            c.setFont(FONTS[it["font"]], it["size"])
            draw = {"left": c.drawString, "center": c.drawCentredString, "right": c.drawRightString}[it["align"]]
            draw(X(it["x"]), Yf(it["y"]), it["s"])
        elif t == "image":
            c.drawImage(_artwork(image_path, it["w"], it["h"]), X(it["x"]), Yf(it["y"] + it["h"]),
                        X(it["w"]), X(it["h"]))
        else:
            raise ValueError(f"unknown page item {t!r}")
    c.showPage()
    c.save()


def render(proof: Proof, out_path, image_path: str | None = None, title: str = "",
           template: str = "color-proof", paper: str = "a4", rand=None,
           now: _dt.datetime | None = None) -> dict:
    """Build the page for `template` and write it as a PDF. Returns the page model."""
    page = templates.build(proof, template=template, paper=paper, rand=rand, now=now, title=title)
    draw_page(page, out_path, image_path=image_path)
    return page

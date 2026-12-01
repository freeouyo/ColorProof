"""Render a Proof as an A4 'colour proof' PDF with a CMYK control strip."""
from __future__ import annotations

import datetime as _dt
import io

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from .codec import Proof, format_job_id
from .image import generate_landscape, load_cover

PROFILES = ["ISO Coated v2 300% (ECI)", "PSO Coated v3", "FOGRA39L", "ISO Uncoated"]


def _crop_marks(c: canvas.Canvas, x0, y0, x1, y1, length=6 * mm, gap=2 * mm):
    c.setLineWidth(0.3)
    c.setStrokeColorCMYK(1, 1, 1, 1)  # registration black
    for x, y, dx, dy in ((x0, y0, -1, -1), (x1, y0, 1, -1), (x0, y1, -1, 1), (x1, y1, 1, 1)):
        c.line(x + dx * gap, y, x + dx * (gap + length), y)
        c.line(x, y + dy * gap, x, y + dy * (gap + length))


def _reg_mark(c: canvas.Canvas, x, y, r=2.2 * mm):
    c.setLineWidth(0.3)
    c.setStrokeColorCMYK(1, 1, 1, 1)
    c.circle(x, y, r * 0.6)
    c.line(x - r, y, x + r, y)
    c.line(x, y - r, x, y + r)


def render(proof: Proof, out_path: str, image_path: str | None = None, title: str = "") -> None:
    W, H = A4
    margin = 14 * mm
    x0, y0, x1, y1 = margin, margin, W - margin, H - margin
    inner_w = x1 - x0 - 8 * mm
    left = x0 + 4 * mm

    c = canvas.Canvas(out_path, pagesize=A4)
    c.setTitle(title or "Colour proof")
    c.setAuthor("")
    c.setCreator("")
    c.setProducer("")
    c.setSubject("")

    _crop_marks(c, x0, y0, x1, y1)
    for x, y in (((x0 + x1) / 2, y1 + 9 * mm), ((x0 + x1) / 2, y0 - 9 * mm),
                 (x0 - 6 * mm, (y0 + y1) / 2), (x1 + 6 * mm, (y0 + y1) / 2)):
        _reg_mark(c, x, y)

    # Slug lines (outside the trim, like a real proof)
    now = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    profile = PROFILES[int(proof.job_id, 16) % len(PROFILES)]
    c.setFont("Helvetica", 6)
    c.setFillColorCMYK(0, 0, 0, 1)
    c.drawString(x0 + 10 * mm, y1 + 3 * mm, f"COLOUR PROOF   ·   Job {format_job_id(proof.job_id)}   ·   {profile}   ·   {now}   ·   1/1")
    c.drawRightString(x1 - 10 * mm, y0 - 3.5 * mm, "Control strip CS-3   ·   Tolerance dE00 < 3.0   ·   Viewing D50")

    # Title
    top = y1 - 6 * mm
    if title:
        c.setFont("Helvetica-Bold", 13)
        c.drawString(left, top - 4 * mm, title)
        top -= 10 * mm

    # Artwork (3:2)
    img_h = inner_w * 2 / 3
    px_w, px_h = 1800, 1200
    pic = load_cover(image_path, px_w, px_h) if image_path else generate_landscape(px_w, px_h)
    buf = io.BytesIO()
    pic.save(buf, format="JPEG", quality=88)
    buf.seek(0)
    c.drawImage(ImageReader(buf), left, top - img_h, inner_w, img_h)
    c.setLineWidth(0.25)
    c.setStrokeColorCMYK(0, 0, 0, 0.6)
    c.rect(left, top - img_h, inner_w, img_h)

    # Control strip
    per_row = 12
    gap = 1.4 * mm
    pw = (inner_w - gap * (per_row - 1)) / per_row
    ph = 10 * mm
    label_h = 7 * mm
    y = top - img_h - 12 * mm
    c.setFont("Helvetica-Bold", 7)
    c.setFillColorCMYK(0, 0, 0, 1)
    c.drawString(left, y, "CONTROL STRIP")
    c.setFont("Helvetica", 6)
    c.drawRightString(left + inner_w, y, f"{len(proof.patches)} patches   ·   values in %")
    y -= 3 * mm

    for i, patch in enumerate(proof.patches):
        row, col = divmod(i, per_row)
        px = left + col * (pw + gap)
        py = y - ph - row * (ph + label_h + 3 * mm)
        cc, mm_, yy, kk = patch.cmyk
        c.setFillColorCMYK(cc / 100, mm_ / 100, yy / 100, kk / 100)
        c.setStrokeColorCMYK(0, 0, 0, 0.5)
        c.setLineWidth(0.2)
        c.rect(px, py, pw, ph, fill=1, stroke=1)
        c.setFillColorCMYK(0, 0, 0, 1)
        c.setFont("Helvetica", 6.2)
        c.drawCentredString(px + pw / 2, py - 2.8 * mm, f"C{cc} M{mm_}")
        c.drawCentredString(px + pw / 2, py - 5.4 * mm, f"Y{yy} K{kk}")

    # Approval box, as on real contract proofs
    rows = (len(proof.patches) + per_row - 1) // per_row
    by = y - rows * (ph + label_h + 3 * mm) - 8 * mm
    c.setFont("Helvetica", 6.5)
    c.setStrokeColorCMYK(0, 0, 0, 0.6)
    c.rect(left, by - 16 * mm, inner_w, 16 * mm)
    c.drawString(left + 3 * mm, by - 5 * mm, "Approved for print   [  ] as is     [  ] with corrections")
    c.drawString(left + 3 * mm, by - 12 * mm, "Date: ____________      Signature: ______________________________")
    c.showPage()
    c.save()

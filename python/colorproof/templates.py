"""Print templates: turn a Proof into a page model (rendering only, format v1 unchanged).

A page model is a plain dict, independent of any output library:

    {"width": mm, "height": mm, "title": str, "items": [...], "labels": [(x, y, w, h), ...]}

Coordinates are in millimetres from the TOP-LEFT corner of the paper (y grows downwards).
Colours are CMYK tuples of fractions (0..1). Line widths are in mm, font sizes in points.

    rect    {"t": "rect", "x", "y", "w", "h", "fill", "stroke", "lw"}
    line    {"t": "line", "x1", "y1", "x2", "y2", "stroke", "lw"}
    circle  {"t": "circle", "cx", "cy", "r", "fill", "stroke", "lw"}
    text    {"t": "text", "x", "y" (baseline), "s", "size", "font", "align", "fill"}
            font: "sans" | "sans-bold" | "mono" | "mono-bold"; align: "left" | "center" | "right"
    image   {"t": "image", "x", "y", "w", "h"}   (the artwork, supplied by the backend)

`labels` lists, for every patch in print order, the box that holds its printed values
(used by the photocopy restore test).

This file is mirrored by web/templates.js: same templates, same layout, same use of the
random source. Both are cross-tested (tests/test_templates.py).

Discretion rule: nothing printed may mention the project, seeds, mnemonics, backups or crypto.
The Job ID is always the only "XXXX-XXXX" hexadecimal group on the page.
"""
from __future__ import annotations

import datetime as _dt
import math
import secrets

from .codec import normalize_job_id

PAPERS = {"a4": (210.0, 297.0), "letter": (215.9, 279.4)}
PAPER_NAMES = {"a4": "A4", "letter": "Letter"}
TEMPLATE_NAMES = {
    "color-proof": "Colour proof (picture + control strip)",
    "usage-report": "Print usage report (job log, no picture)",
    "test-page": "Printer diagnostic page (test patterns + patch grid)",
}
TEMPLATES = list(TEMPLATE_NAMES)

PROFILES = ["ISO Coated v2 300% (ECI)", "PSO Coated v3", "FOGRA39L", "ISO Uncoated"]
MODELS = ["Colour MFP 4300 Series", "Colour Laser C520dn", "Inkjet Pro 7200 Series",
          "Office Colour MFP 3610", "Colour Laser CP2450"]
USERS = ["reception", "admin", "j.smith", "m.garcia", "l.chen", "k.novak", "s.martin",
         "a.rossi", "guest", "accounting", "t.walker", "front-desk"]
DOCUMENTS = ["Invoice_1042.pdf", "Meeting notes.docx", "Photo_0213.jpg", "Quarterly figures.xlsx",
             "Boarding pass.pdf", "Flyer draft v3.pdf", "Untitled", "Scan_0087.pdf",
             "Lease agreement.pdf", "Recipe.pdf", "Holiday photos.jpg", "Timesheet.xlsx",
             "Map.png", "Brochure v2.pdf", "Letter.docx", "School form.pdf", "Price list.pdf",
             "Delivery note 5521.pdf", "Poster A3.pdf", "Minutes 14-11.docx", "Label sheet.pdf",
             "Seating plan.xlsx", "Train tickets.pdf", "Newsletter.pdf"]

BLACK = (0, 0, 0, 1)
REG = (1, 1, 1, 1)          # registration black
C, M, Y = (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0)


def gray(k: float) -> tuple:
    return (0, 0, 0, k)


def fmt_job(job_id: str) -> str:
    return f"{job_id[:4]}-{job_id[4:]}"


def fmt_stamp(t: _dt.datetime) -> str:
    return t.strftime("%Y-%m-%d %H:%M")


class TemplateError(ValueError):
    pass


class Page:
    def __init__(self, paper: str, title: str):
        if paper not in PAPERS:
            raise TemplateError(f"Unknown paper size {paper!r} (use: {', '.join(PAPERS)})")
        self.width, self.height = PAPERS[paper]
        self.paper = paper
        self.title = title
        self.items: list[dict] = []
        self.labels: list[tuple] = []

    def rect(self, x, y, w, h, fill=None, stroke=None, lw=0.1):
        self.items.append({"t": "rect", "x": x, "y": y, "w": w, "h": h, "fill": fill, "stroke": stroke, "lw": lw})

    def line(self, x1, y1, x2, y2, stroke=BLACK, lw=0.1):
        self.items.append({"t": "line", "x1": x1, "y1": y1, "x2": x2, "y2": y2, "stroke": stroke, "lw": lw})

    def circle(self, cx, cy, r, fill=None, stroke=BLACK, lw=0.1):
        self.items.append({"t": "circle", "cx": cx, "cy": cy, "r": r, "fill": fill, "stroke": stroke, "lw": lw})

    def text(self, x, y, s, size=7.0, font="sans", align="left", fill=BLACK):
        self.items.append({"t": "text", "x": x, "y": y, "s": s, "size": size, "font": font, "align": align, "fill": fill})

    def image(self, x, y, w, h):
        self.items.append({"t": "image", "x": x, "y": y, "w": w, "h": h})

    def as_dict(self) -> dict:
        return {"width": self.width, "height": self.height, "paper": self.paper, "title": self.title,
                "items": self.items, "labels": self.labels}


def _pick(rand, seq):
    return seq[int(rand() * len(seq))]


def _cmyk(patch) -> tuple:
    c, m, y, k = patch["cmyk"]
    return (c / 100, m / 100, y / 100, k / 100)


def _label_lines(patch) -> tuple[str, str]:
    c, m, y, k = patch["cmyk"]
    return f"C{c} M{m}", f"Y{y} K{k}"


# --------------------------------------------------------------------------- shared marks
def crop_marks(pg: Page, x0, y0, x1, y1, length=6.0, gap=2.0, lw=0.1):
    for x, y, dx, dy in ((x0, y0, -1, -1), (x1, y0, 1, -1), (x0, y1, -1, 1), (x1, y1, 1, 1)):
        pg.line(x + dx * gap, y, x + dx * (gap + length), y, REG, lw)
        pg.line(x, y + dy * gap, x, y + dy * (gap + length), REG, lw)


def reg_mark(pg: Page, x, y, r=2.2, lw=0.1):
    pg.circle(x, y, r * 0.6, None, REG, lw)
    pg.line(x - r, y, x + r, y, REG, lw)
    pg.line(x, y - r, x, y + r, REG, lw)


def target(pg: Page, x, y, r=3.0, lw=0.15):
    """Crosshair target with a filled quarter pattern, as on printer test pages."""
    pg.circle(x, y, r, None, BLACK, lw)
    pg.circle(x, y, r * 0.45, BLACK, None, 0)
    pg.line(x - r * 1.5, y, x + r * 1.5, y, BLACK, lw)
    pg.line(x, y - r * 1.5, x, y + r * 1.5, BLACK, lw)


def patch_grid(pg: Page, patches, left, top, width, per_row, gap, ph, pitch, label_size=6.2):
    """Patches with their values printed underneath on two lines. Records label boxes."""
    pw = (width - gap * (per_row - 1)) / per_row
    for i, p in enumerate(patches):
        row, col = divmod(i, per_row)
        px, py = left + col * (pw + gap), top + row * pitch
        pg.rect(px, py, pw, ph, _cmyk(p), gray(0.5), 0.07)
        l1, l2 = _label_lines(p)
        pg.text(px + pw / 2, py + ph + 2.8, l1, label_size, "sans", "center")
        pg.text(px + pw / 2, py + ph + 5.4, l2, label_size, "sans", "center")
        pg.labels.append((px - 0.5, py + ph + 0.4, pw + 1.0, 6.2))
    return math.ceil(len(patches) / per_row)


# --------------------------------------------------------------------------- template 1: colour proof
def color_proof(proof: dict, paper: str, rand, now: _dt.datetime, title: str = "") -> dict:
    pg = Page(paper, "Colour proof")
    W, H = pg.width, pg.height
    T = 14.0
    crop_marks(pg, T, T, W - T, H - T)
    for x, y in ((W / 2, T - 9), (W / 2, H - T + 9), (T - 6, H / 2), (W - T + 6, H / 2)):
        reg_mark(pg, x, y)

    profile = PROFILES[int(proof["job_id"], 16) % len(PROFILES)]
    pg.text(T + 10, T - 3, f"COLOUR PROOF   ·   Job {fmt_job(proof['job_id'])}   ·   {profile}   ·   "
                           f"{fmt_stamp(now)}   ·   1/1", 6)
    pg.text(W - T - 10, H - T + 3.5, "Control strip CS-3   ·   Tolerance dE00 < 3.0   ·   Viewing D50", 6,
            align="right")

    left, inner_w = T + 4, W - 2 * T - 8
    top = T + 6
    if title:
        pg.text(left, top + 4, title, 13, "sans-bold")
        top += 10

    patches = proof["patches"]
    per_row, pitch = 12, 20.0
    rows = math.ceil(len(patches) / per_row)
    below = 12 + 3 + rows * pitch + 8 + 16          # strip header, strip, approval box
    img_h = min(inner_w * 2 / 3, (H - T - 4) - top - below)
    if img_h < 40:
        raise TemplateError("Too many patches for this template and paper size: use fewer decoys")
    pg.image(left, top, inner_w, img_h)
    pg.rect(left, top, inner_w, img_h, None, gray(0.6), 0.09)

    y = top + img_h + 12
    pg.text(left, y, "CONTROL STRIP", 7, "sans-bold")
    pg.text(left + inner_w, y, f"{len(patches)} patches   ·   values in %", 6, align="right")
    y += 3
    patch_grid(pg, patches, left, y, inner_w, per_row, 1.4, 10.0, pitch)

    by = y + rows * pitch + 8
    pg.rect(left, by, inner_w, 16, None, gray(0.6), 0.09)
    pg.text(left + 3, by + 5, "Approved for print   [  ] as is     [  ] with corrections", 6.5)
    pg.text(left + 3, by + 12, "Date: ____________      Signature: ______________________________", 6.5)
    return pg.as_dict()


# --------------------------------------------------------------------------- template 2: usage report
def _serial(rand) -> str:
    letters = "ABCDEFGHJKLMNPRSTUVWXYZ"
    return "".join(_pick(rand, letters) for _ in range(3)) + "".join(str(int(rand() * 10)) for _ in range(7))


def _job_times(rand, n: int, now: _dt.datetime) -> list[_dt.datetime]:
    """n increasing working-day timestamps over the weeks before `now`."""
    day = _dt.date(now.year, now.month, now.day) - _dt.timedelta(days=1)
    days = []
    while len(days) < 20:
        if day.weekday() < 5:
            days.append(day)
        day -= _dt.timedelta(days=1)
    days.reverse()
    out = []
    for _ in range(n):
        d = days[int(rand() * len(days))]
        minute = 8 * 60 + 5 + int(rand() * (10 * 60 + 25))
        out.append(_dt.datetime(d.year, d.month, d.day, minute // 60, minute % 60))
    return sorted(out)


def usage_report(proof: dict, paper: str, rand, now: _dt.datetime, title: str = "") -> dict:
    pg = Page(paper, "Print usage report")
    W, H = pg.width, pg.height
    Mg = 16.0
    R = W - Mg
    model = _pick(rand, MODELS)
    serial = _serial(rand)
    patches = proof["patches"]
    times = _job_times(rand, len(patches), now)

    pg.text(Mg, Mg + 8, "Print Usage Report", 16, "sans-bold")
    pg.text(Mg, Mg + 14, f"{model}   ·   Job accounting log", 8)
    info = [f"Report ID   {fmt_job(proof['job_id'])}", f"Serial No.   {serial}",
            f"Period   {times[0]:%Y-%m-%d} to {times[-1]:%Y-%m-%d}", f"Printed   {fmt_stamp(now)}"]
    for i, s in enumerate(info):
        pg.text(R, Mg + 3 + i * 3.8, s, 7, align="right")
    pg.line(Mg, Mg + 19, R, Mg + 19, BLACK, 0.3)

    cols = [("No.", Mg + 1, "left"), ("Date", Mg + 13, "left"), ("Time", Mg + 33, "left"),
            ("User", Mg + 46, "left"), ("Document", Mg + 68, "left"), ("Pages", Mg + 119, "right"),
            ("Mode", Mg + 122, "left"), ("Ink coverage (%)", Mg + 137, "left")]
    hy = Mg + 26
    for name, x, al in cols:
        pg.text(x, hy, name, 7, "sans-bold", al)
    pg.line(Mg, hy + 1.8, R, hy + 1.8, BLACK, 0.2)

    footer_h = 16
    avail = (H - Mg - footer_h) - (hy + 2.5)
    rh = min(6.0, avail / len(patches))
    if rh < 4.2:
        raise TemplateError("Too many patches for this template and paper size: use fewer decoys")

    job_no = 10000 + int(rand() * 70000)
    total = colour_pages = 0
    y = hy + 2.5
    for i, (p, t) in enumerate(zip(patches, times)):
        if i % 2:
            pg.rect(Mg, y, R - Mg, rh, gray(0.06), None, 0)
        base = y + rh * 0.68
        pages = 1 + int(rand() ** 2 * 12)
        c, m, yy, k = p["cmyk"]
        mono = c == 0 and m == 0 and yy == 0
        total += pages
        colour_pages += 0 if mono else pages
        cells = [str(job_no), f"{t:%Y-%m-%d}", f"{t:%H:%M}", _pick(rand, USERS), _pick(rand, DOCUMENTS),
                 str(pages), "Mono" if mono else "Colour"]
        for (name, x, al), s in zip(cols, cells):
            pg.text(x, base, s, 7, "sans", al)
        pg.text(Mg + 137, base, f"C{c}  M{m}  Y{yy}  K{k}", 7.5, "sans-bold")
        pg.labels.append((Mg + 136, y, R - (Mg + 136), rh))
        job_no += 1 + int(rand() * 4)
        y += rh
    pg.line(Mg, y + 0.5, R, y + 0.5, BLACK, 0.2)

    fy = y + 6
    pg.text(Mg + 1, fy, f"Jobs: {len(patches)}     Pages: {total}     Colour pages: {colour_pages}     "
                        f"Mono pages: {total - colour_pages}", 7, "sans-bold")
    pg.text(Mg + 1, fy + 4.5, "Coverage is estimated per job from the rendered pages (5 % reference page).", 6)
    pg.text(Mg, H - Mg + 4, "Exported from the device web interface", 6)
    pg.text(R, H - Mg + 4, "Page 1 of 1", 6, align="right")
    return pg.as_dict()


# --------------------------------------------------------------------------- template 3: diagnostic page
def test_page(proof: dict, paper: str, rand, now: _dt.datetime, title: str = "") -> dict:
    pg = Page(paper, "Printer diagnostic page")
    W, H = pg.width, pg.height
    Mg = 14.0
    L, R = Mg + 4, W - Mg - 4
    CW = R - L
    model = _pick(rand, MODELS)
    serial = _serial(rand)
    firmware = f"{2 + int(rand() * 3)}.{int(rand() * 60)}.{int(rand() * 10)}"
    counter = 1000 + int(rand() * 48000)
    levels = [5 + int(rand() * 90) for _ in range(4)]

    # Frame corners and targets
    for x, y, dx, dy in ((Mg, Mg, 1, 1), (W - Mg, Mg, -1, 1), (Mg, H - Mg, 1, -1), (W - Mg, H - Mg, -1, -1)):
        pg.line(x, y, x + dx * 8, y, BLACK, 0.3)
        pg.line(x, y, x, y + dy * 8, BLACK, 0.3)
    for x, y in ((Mg + 7, Mg + 7), (W - Mg - 7, Mg + 7), (Mg + 7, H - Mg - 7), (W - Mg - 7, H - Mg - 7)):
        target(pg, x, y)

    # Title block
    y = Mg + 14
    pg.text(L, y + 6, "Printer Diagnostic Page", 15, "sans-bold")
    pg.text(L, y + 11, "Print quality and alignment check", 8)
    info = [f"Model   {model}", f"Serial No.   {serial}", f"Page ID   {fmt_job(proof['job_id'])}",
            f"{fmt_stamp(now)}   ·   Firmware {firmware}"]
    for i, s in enumerate(info):
        pg.text(R, y + 1.5 + i * 3.6, s, 6.5, align="right")
    pg.line(L, y + 15, R, y + 15, BLACK, 0.25)
    y += 19

    patches = proof["patches"]
    per_row, pitch = 8, 18.0
    rows = math.ceil(len(patches) / per_row)
    grid_h = 5 + rows * pitch
    bottom = H - Mg - 16
    fixed = 13 + 3 + 7 + 7                       # solid bars, ramp and captions
    show_lines = y + fixed + 32 + 16 + grid_h <= bottom
    show_hatch = y + fixed + (32 if show_lines else 0) + 16 + grid_h <= bottom
    if y + fixed + grid_h > bottom:
        raise TemplateError("Too many patches for this template and paper size: use fewer decoys")

    # Solid primaries + ink levels
    bw = CW * 0.62
    for i, (col, name) in enumerate(zip((C, M, Y, BLACK), ("C", "M", "Y", "K"))):
        pg.rect(L + i * bw / 4, y, bw / 4, 13, col, None, 0)
    lx = L + CW * 0.68
    pg.text(lx, y + 2, "Supply levels", 6.5, "sans-bold")
    for i, (name, lv) in enumerate(zip(("Cyan", "Magenta", "Yellow", "Black"), levels)):
        yy = y + 4.5 + i * 2.6
        pg.text(lx, yy + 1.6, name, 5.5)
        bx, bwid = lx + 11, R - lx - 20
        pg.rect(bx, yy, bwid, 1.8, None, BLACK, 0.08)
        pg.rect(bx, yy, bwid * lv / 100, 1.8, gray(0.55), None, 0)
        pg.text(R, yy + 1.6, f"{lv} %", 5.5, align="right")
    y += 13 + 3

    # Grey ramp
    steps = 11
    sw = CW / steps
    for i in range(steps):
        pg.rect(L + i * sw, y, sw, 7, gray(i / (steps - 1)), None, 0)
        pg.text(L + i * sw + sw / 2, y + 10, str(i * 10), 5.5, align="center")
    pg.rect(L, y, CW, 7, None, BLACK, 0.08)
    y += 7 + 7

    if show_lines:
        cell, gap = (CW - 4 * 4) / 5, 4
        h = 24
        x = L
        # 1. line widths
        for i in range(10):
            lw = 0.08 + i * 0.07
            pg.line(x + 1 + i * (cell - 2) / 9, y, x + 1 + i * (cell - 2) / 9, y + h, BLACK, lw)
        pg.text(x + cell / 2, y + h + 4, "Line width", 5.5, align="center")
        x += cell + gap
        # 2. line spacing
        xx = x + 1
        for sp in (0.9, 0.7, 0.5, 0.4):
            for _ in range(6):
                if xx <= x + cell - 1:
                    pg.line(xx, y, xx, y + h, BLACK, 0.12)
                xx += sp
            xx += 1.6
        pg.text(x + cell / 2, y + h + 4, "Line spacing", 5.5, align="center")
        x += cell + gap
        # 3. grid
        step = 2.0
        nx, ny = int(cell // step), int(h // step)
        for i in range(nx + 1):
            pg.line(x + i * step, y, x + i * step, y + ny * step, BLACK, 0.08)
        for j in range(ny + 1):
            pg.line(x, y + j * step, x + nx * step, y + j * step, BLACK, 0.08)
        pg.text(x + cell / 2, y + h + 4, "Grid 2 mm", 5.5, align="center")
        x += cell + gap
        # 4. concentric circles
        cx, cy = x + cell / 2, y + h / 2
        for i in range(1, 9):
            pg.circle(cx, cy, i * min(cell, h) / 17, None, BLACK, 0.15)
        pg.text(cx, y + h + 4, "Concentric", 5.5, align="center")
        x += cell + gap
        # 5. registration cross
        cx = x + cell / 2
        pg.circle(cx, cy, h * 0.3, None, BLACK, 0.2)
        pg.line(cx - h * 0.48, cy, cx + h * 0.48, cy, BLACK, 0.2)
        pg.line(cx, cy - h * 0.48, cx, cy + h * 0.48, BLACK, 0.2)
        pg.text(cx, y + h + 4, "Registration", 5.5, align="center")
        y += h + 8

    if show_hatch:
        gw = (CW - 30 - 4 * 4) / 4
        for g, col in enumerate((C, M, Y, BLACK)):
            gx = L + g * (gw + 4)
            for r in range(2):
                ry = y + r * 5
                k = 0
                while gx + k * 0.7 <= gx + gw:
                    pg.line(gx + k * 0.7, ry, gx + k * 0.7, ry + 3.6, col, 0.3)
                    k += 1
        cb = 1.6
        cx0 = R - 6 * cb * 2
        for i in range(12):
            for j in range(6):
                if (i + j) % 2 == 0:
                    pg.rect(cx0 + i * cb, y + j * cb * 0.9, cb, cb * 0.9, BLACK, None, 0)
        y += 10 + 6

    # Patch grid (the values)
    pg.text(L, y, "COLOUR PATCH REFERENCE", 7, "sans-bold")
    pg.text(R, y, f"{len(patches)} patches   ·   values in %", 6, align="right")
    patch_grid(pg, patches, L, y + 3, CW, per_row, 3.0, 9.0, pitch, 7.0)
    y += 3 + rows * pitch

    # Footer (with a grey step strip when there is room)
    fy = H - Mg - 12
    if y + 4 + 5 <= fy - 6:
        n = 20
        sw = CW / n
        sy = fy - 11
        for i in range(n):
            pg.rect(L + i * sw + 0.3, sy, sw - 0.6, 5, gray(0.05 + 0.9 * abs(i - (n - 1) / 2) / ((n - 1) / 2)),
                    gray(0.4), 0.05)
    pg.rect(L + 12, fy, 34, 6, None, BLACK, 0.15)
    pg.text(L + 12 + 17, fy + 4.1, "Test page", 7, align="center")
    pg.rect(R - 12 - 44, fy, 44, 6, None, BLACK, 0.15)
    pg.text(R - 12 - 22, fy + 4.1, "Alignment / Calibration", 7, align="center")
    pg.text(W / 2, fy + 4.1, f"Pages printed: {counter}   ·   {PAPER_NAMES[paper]}", 6, align="center")
    return pg.as_dict()


BUILDERS = {"color-proof": color_proof, "usage-report": usage_report, "test-page": test_page}


def build(proof, template: str = "color-proof", paper: str = "a4", rand=None,
          now: _dt.datetime | None = None, title: str = "") -> dict:
    """Page model for a codec.Proof (or an equivalent dict with job_id and patches)."""
    if template not in BUILDERS:
        raise TemplateError(f"Unknown template {template!r} (use: {', '.join(BUILDERS)})")
    if paper not in PAPERS:
        raise TemplateError(f"Unknown paper size {paper!r} (use: {', '.join(PAPERS)})")
    if not isinstance(proof, dict):
        proof = {"job_id": proof.job_id, "patches": [{"cmyk": tuple(p.cmyk)} for p in proof.patches]}
    proof = {"job_id": normalize_job_id(proof["job_id"]), "patches": proof["patches"]}
    rand = rand or secrets.SystemRandom().random
    now = now or _dt.datetime.now().replace(second=0, microsecond=0)
    return BUILDERS[template](proof, paper, rand, now, title)


def page_text(page: dict) -> str:
    """Every string printed on the page, one per line (for checks)."""
    return "\n".join(it["s"] for it in page["items"] if it["t"] == "text")

# Changelog

All versions use **format v1** (frozen). Every release decodes proofs made by earlier releases.

## 1.2.0 — 2026-12-02 — Print templates

Format v1 is unchanged: proofs made with any release decode with any other.

### Added
- Three print templates, in the HTML page (*Print template* selector) and the CLI (`encode --template`):
  - `color-proof` (default): the existing colour proof with picture and control strip.
  - `usage-report`: a printer *job accounting log*, one job per row; the values are the *Ink coverage (%)*
    column and the decoys are the other jobs. No picture, designed for black and white.
  - `test-page`: a printer *diagnostic page* with CMYK bars, grey ramp, line, grid and circle targets,
    crosshairs and a patch grid carrying the values.
- A4 and US Letter paper (`encode --paper a4|letter`, *Paper* selector). The browser print size follows.
- Black and white photocopy restore test: every template and paper size is rendered, turned into a harsh
  1-bit copy, read back by OCR (tesseract) and decoded. README procedure to do the same by hand.
- Tests: discretion (no project, seed, mnemonic, backup or crypto word on the sheet or in the PDF metadata),
  the Job ID is the only `XXXX-XXXX` group on every template, every value on the page is a patch value,
  layouts stay on the paper, Python and JavaScript templates produce identical pages.
- `SPEC.md` section 9: where the values and the Job ID are on each layout.
- `tools/make_samples.py`: README sample images.
- README banner (illustration only: the printed sheet never carries the project name or logo).

### Changed
- The rendering is separated from the engine. `templates.py` / `templates.js` (mirrored and cross-tested)
  turn a proof into a page model; `render_pdf.py` draws it as a CMYK PDF and the HTML page as SVG.
- `encode`: reference patches are off by default for the usage report (`--references` to force them).

## 1.1.0 — 2026-12-01 — Reliability & documentation

### Added
- `vectors.json`: frozen public test vectors (12/24 words, with and without password, Unicode password,
  missing patch), checked by the Python package, the JavaScript core and the recovery script.
- `recovery/`: standalone recovery kit — `colorproof_recover.py` (Python standard library only) and the
  official BIP39 wordlist. Its full listing is also printed in `SPEC.md` (Appendix B).
- README chapters: *Cryptographic limits*, *Operational security: printing and storage*,
  *Recovery without this repository*.
- `SPEC.md`: frozen status, properties and limits, wordlist and recovery script appendices.
- Reminder after decoding with a password: an empty wallet usually means a typo in the password or Job ID.
- Tests: duplicated patches, contradictory values, proofs without parity, invalid input, vectors,
  recovery script, SPEC listing in sync with the script.

### Changed
- The Job ID can no longer be chosen from the CLI (`encode --job` removed): reusing a Job ID with the same
  password would reuse the XOR mask. The library parameter remains for tests only.
- When the same mnemonic is reached by several decoding paths, the cleanest status (`ok`) is reported
  instead of a parity-based guess.

## 1.0.0 — 2026-12-01 — First release

- Order-free codes (BIP39Colors digit scheme) printed as CMYK patch values on an A4 colour proof.
- Parity patch, decoy and reference patches.
- Optional password layer: scrypt (N=2^17, r=8, p=1) XOR on the entropy, giving a valid decoy wallet.
- Standalone offline `colorproof.html` (no network, CSP) and Python CLI producing a CMYK PDF.
- GitHub Pages live demo with an online warning banner.

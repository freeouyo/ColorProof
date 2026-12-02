# ColorProof

<p align="center"><img src="docs/banner.jpg" alt="ColorProof — crypto backup hidden in plain sight"></p>

[![tests](https://github.com/freeouyo/ColorProof/actions/workflows/tests.yml/badge.svg)](https://github.com/freeouyo/ColorProof/actions/workflows/tests.yml) [![pages](https://github.com/freeouyo/ColorProof/actions/workflows/pages.yml/badge.svg)](https://freeouyo.github.io/ColorProof/)

**Hide a BIP39 seed in plain sight, as the colour control strip of a printer's proof.**

**Live demo:** https://freeouyo.github.io/ColorProof/ (for testing only: never type a real seed in a page served from the internet)

<p align="center">
  <img src="docs/sample-proof.png" width="260" alt="Colour proof template">
  <img src="docs/sample-usage-report.png" width="260" alt="Print usage report template">
  <img src="docs/sample-test-page.png" width="260" alt="Printer diagnostic page template">
</p>

A colour proof with a control strip is a dull, common object: it lives in a binder, a drawer or on a workshop wall and nobody reads the numbers under the patches. ColorProof writes your seed **into those numbers**. Since v1.2 the same data can also be printed as a **print usage report** (a printer job log) or a **printer diagnostic page** — see [Print templates](#print-templates).

- **Order-free** – every patch carries its own position, so the patches can be read, copied or stored in any order.
- **Parity patch** – one lost or mistyped patch can be rebuilt.
- **Decoy and reference patches** – K100, K50, random values… they are ignored when decoding.
- **Password layer (optional, recommended)** – the proof then stores a *different but valid* BIP39 mnemonic: a **decoy wallet**. Only the password + the Job ID printed on the proof give back the real seed.
- **Checksum-safe** – BIP39 checksum is verified when encoding and decoding, and every proof is decoded again before it is produced.
- **Offline** – a single HTML file with no network access, plus a Python CLI that produces a print-ready PDF in real CMYK.

> ⚠️ **Without a password, ColorProof is obfuscation, not encryption.** Anyone who knows the scheme can decode the strip. Read the [threat model](#threat-model) before using it with real funds.

---

## Credits and inspiration

ColorProof stands on the shoulders of two projects:

| Project | What ColorProof takes from it |
|---|---|
| **[BIP39Colors](https://github.com/enteropositivo/bip39colors)** by [@EnteroPositivo](https://twitter.com/EnteroPositivo) | The original idea: turning a mnemonic into **order-free colour codes** (each word becomes its 4-digit BIP39 index, digits are cut into 6-digit chunks, each chunk is tagged with its position). ColorProof keeps this exact digit scheme and **decodes BIP39Colors `#RRGGBB` codes** directly. |
| **[Ian Coleman's BIP39 tool](https://iancoleman.io/bip39/)** ([source](https://github.com/iancoleman/bip39)) | The model of a **single, self-contained HTML file** meant to be downloaded, verified and used on an offline computer, built from sources by a small compile script. |

Also based on [BIP-0039](https://github.com/bitcoin/bips/blob/master/bip-0039.mediawiki) (official English wordlist, bundled and hash-checked) and [scrypt / RFC 7914](https://www.rfc-editor.org/rfc/rfc7914) by Colin Percival.

### What ColorProof adds to BIP39Colors

| | BIP39Colors | ColorProof |
|---|---|---|
| Order-free codes | ✅ | ✅ (same scheme) |
| Secret / password | ❌ encoding only | ✅ optional scrypt layer → valid decoy wallet |
| BIP39 checksum check | ❌ | ✅ on encode and decode |
| Lost / mistyped code | ❌ seed lost | ✅ rebuilt from the parity patch |
| Detectable signature | obvious (`#RRGGBB` with sequential prefixes) | hidden among decoys, shown as plausible CMYK values |
| Physical format | colour palette | A4 or US Letter sheet (PDF / print): colour proof, print usage report or printer diagnostic page |

---

## Quick start

### 1. Offline HTML page (portable, no install)

Try it first with random test seeds on the [live demo](https://freeouyo.github.io/ColorProof/), then for real use:

1. Download `colorproof.html` and `colorproof.html.sha256` from the [latest release](https://github.com/freeouyo/ColorProof/releases/latest) (or from this repository).
2. Check the hash: `sha256sum -c colorproof.html.sha256`
3. Copy it to an **offline** computer and open it in a browser.
4. **Seed → Proof**: enter the mnemonic and (recommended) a password, choose a [print template](#print-templates) and the paper (A4 or US Letter), then *Print / Save as PDF* (100 %, no headers/footers).
5. **Proof → Seed**: type the patch values in any order, plus the Job ID and password if one was used.

The page contains everything inline (wordlist, SHA-256, scrypt, UI). A `Content-Security-Policy` blocks every outgoing request, and the build script refuses any external reference.

### 2. Python CLI (Linux)

```bash
git clone https://github.com/freeouyo/ColorProof.git && cd ColorProof
pip install .                      # or: pip install -r requirements.txt
colorproof encode -o proof.pdf --title "Lake Annecy — print 30x40" [--image photo.jpg]
colorproof encode -o report.pdf --template usage-report --paper letter
colorproof encode -o testpage.pdf --template test-page
colorproof decode                  # paste the values, empty line to finish
```

`encode` asks for the mnemonic and the password with hidden prompts. Useful options: `--template color-proof|usage-report|test-page`, `--paper a4|letter`, `--decoys N`, `--no-parity`, `--no-references`, `--show-codes` (also print the values in the terminal), `--mnemonic-file`. `decode --input values.txt --job 3F9A-21C7` reads the values from a file. There is deliberately no option to choose the Job ID when encoding (see [Cryptographic limits](#cryptographic-limits)). The PDF uses real CMYK fills, so a print shop would see a normal proof.

Both tools implement the same format and are cross-tested: a proof made with one decodes with the other.

---

## How it works

```
mnemonic ──[optional: entropy XOR scrypt(password, Job ID)]──► printed mnemonic (valid BIP39)
         ──[BIP39Colors digits]──► 8 or 16 codes  "PP DDDDDD"  (PP = position, D = 6 digits)
         ──[+ parity code]──► sum of chunks mod 10^6
         ──[base 101]──► CMYK labels  C, M, Y, K ∈ 0..100   + decoy / reference patches, shuffled
```

The full format, including how to decode **by hand with a calculator**, is in [SPEC.md](SPEC.md).

---

## Print templates

The format is the same for every template (format v1, unchanged): only the look of the sheet changes.
Decoding never needs to know which template was used: type the values, in any order.

| Template | Looks like | Where the values are | Where the Job ID is |
|---|---|---|---|
| `color-proof` (default) | A print shop colour proof: picture, crop marks, control strip, approval box | Under each patch of the control strip (`C.. M..` / `Y.. K..`) | Top slug line, after `Job` |
| `usage-report` | A printer *job accounting log*: one row per job (date, user, document, pages) | *Ink coverage (%)* column, one job per row; decoys are the other jobs | Header, `Report ID` |
| `test-page` | A printer *diagnostic page*: CMYK bars, grey ramp, line and grid targets, crosshairs | Under each patch of the *Colour patch reference* grid | Header, `Page ID` |

- **The Job ID is always the only `XXXX-XXXX` group of hexadecimal characters on the page.** Dates, serial numbers and job numbers never have that shape.
- Nothing printed mentions ColorProof, seeds, mnemonics, wallets or backups. The models, serial numbers, users and file names are random and generic.
- A4 and US Letter, in the HTML page and the CLI. If there are too many decoys for the chosen paper, you get an explicit error instead of a cut-off sheet.
- The usage report has no picture and is designed for black and white. Its reference patches are off by default (a `C100 M100 Y100 K100` ink coverage would look odd in a job log); random decoys stay.
- All the values are printed in pure black on white, never on top of a colour.

### Test a restore from a black and white photocopy

Colours do not matter, only the printed values do. Before relying on a sheet:

1. Print it, then make a **black and white photocopy** of the print (or print it in greyscale on a laser printer).
2. On the offline computer, type the values **from the copy**, in any order, then the Job ID and the password.
3. Check that the restored wallet shows the expected first receive address.

The test suite does the same automatically for every template and both paper sizes: it renders the PDF, turns it into a harsh 1-bit photocopy (contrast boost, faded toner, 200 dpi blur), reads each value with OCR (`tesseract`) and decodes the result (`tests/test_templates.py`).

---

## Threat model

**What it protects against**
- A casual burglar or visitor: a colour proof is not something people look at twice.
- Losing the order of the patches, or one patch.
- With a password: a finder who *does* know ColorProof only gets a **valid decoy wallet**. Keep a small amount on it, so if it is emptied you know the proof was found.

**What it does not protect against**
- **No password = no secret.** The scheme is public, so the strip can be decoded by anyone who recognises it, including by OCR and automated scanning. Real data patches always have K ≤ 15, which a knowledgeable attacker can use to filter out decoys.
- **A weak password.** scrypt (N=2¹⁷, r=8, p=1, 128 MiB, about 1 s per guess on a laptop) slows brute force but cannot save a short or common password. Use a long passphrase.
- **A compromised computer.** Typing a seed into any device exposes it to that device.
- **The loss or destruction of the sheet.** Keep two copies in two places.
- **Losing the password or the Job ID** (with a password): the seed is then gone for good.

---

## Cryptographic limits

These are design trade-offs, stated plainly so you can decide if they fit your use.

| Mechanism | What it does | What it does **not** do |
|---|---|---|
| BIP39 checksum | Rejects most transcription errors (4 bits for 12 words, 8 bits for 24) | Prove that it is *your* wallet |
| Parity patch | Rebuilds **one** missing patch, or fixes **one** wrong patch (possibly with a few candidates for 12 words) | Handle two problems at once; nothing at all if the parity patch itself is lost |
| scrypt + XOR | Confidentiality, as strong as the password | Authentication or integrity (see below) |

- **No authentication, on purpose.** Any password, including a wrong one, gives a *valid* BIP39 mnemonic. This is what makes the decoy wallet possible, and adding a password check (MAC) would hand an attacker a way to test guesses offline. The flip side: **if the restored wallet is empty, first suspect a typo in the password or the Job ID.** Both tools remind you of this when decoding.
- **Malleability.** The XOR layer does not detect a modified proof. Someone who can alter your sheet can make it decode to another valid mnemonic. Keep the proof where it cannot be swapped without you noticing, and check the restored wallet.
- **Never reuse a Job ID with the same password.** The key stream depends only on (password, Job ID). Two different seeds encrypted with the same pair leak the XOR of the two seeds. Job IDs are random (32 bits) and cannot be chosen from the CLI or the page; the option only exists in the library for tests.
- **32-bit Job ID.** It is a salt and a per-proof nonce. Collisions only matter for the same person reusing the same password on tens of thousands of proofs. A 64-bit Job ID is planned for format v2.
- **Manual decoding** works without a password (calculator only). With a password, scrypt is required; the [recovery kit](#recovery-without-this-repository) does it with the Python standard library.

---

## Operational security: printing and storage

The weakest point is usually not the cryptography but the computer and the printer used to make the sheet.

**Producing the PDF**
- Use an offline computer, ideally a live system (Tails, a Linux live USB) that you shut down afterwards.
- Browsers save "Print to PDF" files in *Downloads* by default. Save to RAM instead (`/dev/shm` on Linux), or delete the file securely right after printing.
- Make sure no folder is synced to a cloud (OneDrive, iCloud Desktop/Documents, Dropbox, Google Drive) and that no backup tool is running.

**Printing**
- Use a printer connected by **USB**, not a cloud, Wi-Fi Direct or "print anywhere" service.
- Office and multifunction printers often keep jobs in memory or on an internal disk ("job retention", "stored jobs"). Avoid them, or clear their storage.
- Print queues can keep spool files: `/var/spool/cups` (Linux/macOS), `%SystemRoot%\System32\spool\PRINTERS` (Windows). Check they are empty.
- Never use a print shop, a library or a work printer.

**Storing**
- Laser toner lasts much longer than inkjet ink. Keep the sheet in a sleeve, away from light and moisture.
- Colours do not matter: a faded print or a black and white photocopy still works as long as the **values** are readable.
- Keep **two copies** in two places, and write down how to recover it for your heirs (without the password).
- Do not photograph the proof with a phone that syncs photos to a cloud.
- When you replace a proof, destroy the old one (cross-cut shredder).

**Testing**
- Restore from the **paper**, on the offline computer, before you rely on the backup. Check that the first receive address matches your wallet.

---

## Recovery without this repository

ColorProof must stay usable if this repository, its author or GitHub disappear.

- [`SPEC.md`](SPEC.md) describes format v1 completely, including a worked example and the full listing of the recovery script. Print it and keep it with your instructions.
- [`recovery/`](recovery) is a self-contained kit: `colorproof_recover.py` (about 100 lines, Python standard library only) and `english.txt` (official BIP39 wordlist).
  ```bash
  python3 recovery/colorproof_recover.py values.txt 3F9A-21C7   # Job ID only needed with a password
  ```
- [`vectors.json`](vectors.json) contains frozen public test vectors (12/24 words, with and without passwords, Unicode passwords, a missing patch). Any re-implementation can check itself against them.
- Each [release](https://github.com/freeouyo/ColorProof/releases) ships `colorproof.html`, its SHA-256 and the recovery kit.
- **Format v1 is frozen**: future versions will keep decoding v1 proofs.

---

## Development

```bash
pip install -r requirements.txt pytest mnemonic pypdf pypdfium2
sudo apt install tesseract-ocr                # optional: black and white photocopy restore test (OCR)
python3 -m pytest tests                       # Python, vectors, minimal decoder, templates, Python↔JS cross tests (needs node)
node --test tests/js/test_core.mjs            # JS core (SHA-256, PBKDF2, scrypt RFC vectors, roundtrips) and templates
python3 tools/build_html.py                   # rebuild colorproof.html from web/
python3 tools/make_vectors.py --check         # vectors.json must never change in format v1
```

Releases: bump the version in `pyproject.toml`, `python/colorproof/__init__.py` and `web/core.js`, add a `CHANGELOG.md` entry, then run **Actions → release → Run workflow** with the version number. The workflow runs the tests, builds the assets (page, SHA-256, recovery kit) and publishes the tag and release.

```
web/                  sources of the offline page: core.js (engine), templates.js (print templates),
                      app.js (UI + SVG rendering), style.css, template.html
colorproof.html       built standalone page (do not edit by hand)
python/colorproof/    Python package: bip39, codec (engine), templates (print templates, mirror of
                      templates.js), render_pdf (CMYK PDF backend), image, CLI
recovery/             standalone recovery kit (stdlib-only decoder + wordlist)
vectors.json          frozen test vectors for format v1
tools/                build_html.py, make_vectors.py, make_samples.py (README images)
SPEC.md               format v1 and manual decoding
CHANGELOG.md          release notes
```

## License

[MIT](LICENSE). Use at your own risk: this is a personal project with no independent audit. Test your backup before you trust it.

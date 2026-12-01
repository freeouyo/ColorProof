# ColorProof

[![tests](https://github.com/freeouyo/ColorProof/actions/workflows/tests.yml/badge.svg)](https://github.com/freeouyo/ColorProof/actions/workflows/tests.yml) [![pages](https://github.com/freeouyo/ColorProof/actions/workflows/pages.yml/badge.svg)](https://freeouyo.github.io/ColorProof/)

**Hide a BIP39 seed in plain sight, as the colour control strip of a printer's proof.**

**Live demo:** https://freeouyo.github.io/ColorProof/ (for testing only: never type a real seed in a page served from the internet)

<p align="center"><img src="docs/sample-proof.png" width="520" alt="Sample ColorProof sheet"></p>

A colour proof with a control strip is a dull, common object: it lives in a binder, a drawer or on a workshop wall and nobody reads the numbers under the patches. ColorProof writes your seed **into those numbers**.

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
| Physical format | colour palette | A4 colour proof (PDF / print) with crop marks and control strip |

---

## Quick start

### 1. Offline HTML page (portable, no install)

Try it first with random test seeds on the [live demo](https://freeouyo.github.io/ColorProof/), then for real use:

1. Download [`colorproof.html`](colorproof.html) and [`colorproof.html.sha256`](colorproof.html.sha256) (or the files attached to a release).
2. Check the hash: `sha256sum -c colorproof.html.sha256`
3. Copy it to an **offline** computer and open it in a browser.
4. **Seed → Proof**: enter the mnemonic and (recommended) a password, then *Print / Save as PDF* (A4, 100 %, no headers/footers).
5. **Proof → Seed**: type the patch values in any order, plus the Job ID and password if one was used.

The page contains everything inline (wordlist, SHA-256, scrypt, UI). A `Content-Security-Policy` blocks every outgoing request, and the build script refuses any external reference.

### 2. Python CLI (Linux)

```bash
git clone https://github.com/freeouyo/ColorProof.git && cd ColorProof
pip install .                      # or: pip install -r requirements.txt
colorproof encode -o proof.pdf --title "Lake Annecy — print 30x40" [--image photo.jpg]
colorproof decode                  # paste the values, empty line to finish
```

`encode` asks for the mnemonic and the password with hidden prompts. Useful options: `--decoys N`, `--no-parity`, `--no-references`, `--show-codes` (also print the values in the terminal), `--mnemonic-file`. `decode --input values.txt --job 3F9A-21C7` reads the values from a file. The PDF uses real CMYK fills, so a print shop would see a normal proof.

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

## Threat model

**What it protects against**
- A casual burglar or visitor: a colour proof is not something people look at twice.
- Losing order or one patch: order is irrelevant and one patch can be rebuilt.
- With a password: a finder who *does* know ColorProof only gets a **valid decoy wallet**. Keep a small amount on it, so if it is emptied you know the proof was found.

**What it does not protect against**
- **No password = no secret.** The scheme is public, so the strip can be decoded by anyone who recognises it, including by OCR and automated scanning. Real data patches always have K ≤ 15, which a knowledgeable attacker can use to filter out decoys.
- **A weak password.** scrypt (N=2¹⁷, r=8, p=1, about 1 s per guess on a laptop) slows brute force but cannot save a short or common password. Use a long passphrase.
- **A compromised computer.** Typing a seed into any device exposes it to that device. Use an offline machine, ideally a live system you wipe afterwards.
- **Photos and cloud sync.** A picture of the proof on a synced phone is a copy of your backup.
- **Losing the Job ID** (with a password): it is the salt; keep it legible on the proof.

**Good practice:** test a full restore from the paper (on the offline computer) before relying on it. You can stack ColorProof on top of a standard [BIP39 passphrase](https://github.com/bitcoin/bips/blob/master/bip-0039.mediawiki#from-mnemonic-to-seed) or use it for one share of a Seed XOR / SLIP-39 split.

---

## Development

```bash
pip install -r requirements.txt pytest mnemonic
python3 -m pytest tests                       # Python + Python↔JS cross tests (needs node)
node --test tests/js/test_core.mjs            # JS core: SHA-256, PBKDF2, scrypt RFC vectors, roundtrips
python3 tools/build_html.py                   # rebuild colorproof.html from web/
```

```
web/                 sources of the offline page (core.js, app.js, style.css, template.html)
colorproof.html      built standalone page (do not edit by hand)
python/colorproof/   Python package: bip39, codec, PDF renderer, CLI
tools/build_html.py  builder (inlines everything, rejects any network reference)
SPEC.md              format v1 and manual decoding
```

## License

[MIT](LICENSE). Use at your own risk: this is a personal project with no audit. Test your backup before you trust it.

# Changelog

All versions use **format v1** (frozen). Every release decodes proofs made by earlier releases.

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

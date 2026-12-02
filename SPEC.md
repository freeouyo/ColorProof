# ColorProof format v1

**Status: frozen.** Format v1 will not change. Future formats will carry an explicit version and
every ColorProof release will keep decoding v1 proofs. Test vectors: [`vectors.json`](vectors.json).

This document is enough to re-implement ColorProof or to decode a proof **by hand**.
Print it and keep it with your recovery instructions.

## 1. Input

A valid BIP39 English mnemonic of **12 or 24 words** (checksum verified).

## 2. Password layer (optional)

```
job_id  = 4 random bytes, written as 8 uppercase hex chars, printed as "XXXX-XXXX"
salt    = ASCII "ColorProof-v1:" + job_id            e.g. "ColorProof-v1:3F9A21C7"
key     = scrypt(NFKD(password) as UTF-8, salt, N = 2^17, r = 8, p = 1, dkLen = len(entropy))
entropy'= entropy XOR key
printed = BIP39 mnemonic of entropy' (checksum recomputed)
```

Without a password, `printed = mnemonic` and the Job ID is decorative.
The operation is symmetric: applying it to `printed` with the same password and Job ID gives back the mnemonic.

## 3. Data codes (BIP39Colors scheme)

1. Replace each word with its **1-based** position in the wordlist, written on 4 digits (`abandon` = `0001`, `zoo` = `2048`).
2. Concatenate: 48 digits (12 words) or 96 digits (24 words).
3. Cut into 6-digit chunks: 8 or 16 chunks.
4. Give each chunk a position prefix `P`:
   - 12 words: `P = 0, 2, 4, …, 14`
   - 24 words: `P = 0, 1, 2, …, 15`
5. `code = P × 1 000 000 + chunk`.

These codes are identical to BIP39Colors (`#RRGGBB` = code in hexadecimal).

## 4. Parity code

```
parity = Pp × 1 000 000 + (sum of the chunks) mod 1 000 000
Pp     = 15 (12 words) or 16 (24 words)
```

If exactly one data code is missing, it is `(parity − sum of the other chunks) mod 1 000 000`.

## 5. Decoys

- Reference patches: `C0 M0 Y0 K100`, `K50`, `K25`, `C100 M100 Y100 K100`, `C40 M40 Y40 K100`.
- Random decoys: codes in `[17 000 000, 101^4 − 1]`.

Every decoy has a prefix ≥ 17, so it can never be mistaken for a data or parity code.

## 6. CMYK labels

Each code `n` (0 ≤ n < 101⁴ = 104 060 401) is written in base 101:

```
K = n div 101³
C = (n div 101²) mod 101
M = (n div 101) mod 101
Y = n mod 101
n = ((K × 101 + C) × 101 + M) × 101 + Y
```

All patches are shuffled before printing. The alternative letters `J`/`N` (CMJN notation) are accepted for `Y`/`K` when decoding.

## 7. Decoding

1. Convert each label to `n`, then split it into `P = n div 1 000 000` and `chunk = n mod 1 000 000`.
2. Drop everything with `P ≥ 17`.
3. Data prefixes 0..15 with parity 16 → 24 words. Even prefixes 0..14 with parity 15 → 12 words.
4. Rebuild at most one missing chunk from the parity.
5. Sort the chunks by `P`, write each on 6 digits, concatenate, cut into 4-digit indexes and look up the words.
6. Check the BIP39 checksum.
7. If a password was used, apply step 2 again with the printed Job ID.

### Worked example (by hand)

Label `C0 M23 Y63 K1`:
`n = ((1 × 101 + 0) × 101 + 23) × 101 + 63 = 1 032 687` → `P = 01`, chunk `032687`.
With 24 words, this chunk goes in position 1, right after chunk 0. Once all chunks are concatenated
(`chunk0 chunk1 chunk2 …`), the 96 digits are read 4 by 4: `0327` would be word #327 = `churn`, and so on.

The password layer needs scrypt, so with a password, step 7 requires the tool (HTML or Python). Steps 1-6 only need a calculator.

## 8. Properties and limits

- The parity code rebuilds one missing data code, or corrects one wrong data code. It cannot handle two problems.
- There is no authentication: any password gives a valid mnemonic (decoy behaviour). A wrong password is only detected by an empty wallet.
- The key stream depends only on (password, Job ID): never encrypt two seeds with the same pair.

## 9. Printed layouts (informative, not part of the format)

The format only defines the **labels**. The sheet around them is decoration and may change between
releases without affecting decoding. Since v1.2 there are three layouts, in A4 or US Letter:

| Layout | Values | Job ID |
|---|---|---|
| Colour proof | under each control strip patch, on two lines: `C.. M..` then `Y.. K..` | top line, after `Job` |
| Print usage report | *Ink coverage (%)* column, one row per job: `C.. M.. Y.. K..` | header, `Report ID` |
| Printer diagnostic page | under each patch of the patch grid, on two lines | header, `Page ID` |

Rules that hold for every layout:

- **The Job ID is the only group of 4 + 4 hexadecimal characters joined by a hyphen** (`XXXX-XXXX`) on the page.
- Each value is printed in black on white, as `C`, `M`, `Y`, `K` followed by an integer from 0 to 100.
  Read the four numbers of one patch (or one row) together; the order of patches and rows does not matter.
- Every other number on the page (dates, times, job numbers, page counts, grey ramp steps, supply levels)
  is decoration and is never written with the `C`/`M`/`Y`/`K` letters.

## Appendix A — Wordlist

The official BIP-0039 English wordlist (2048 words, `abandon` … `zoo`), file SHA-256
`2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda`.
A copy is in `recovery/english.txt`; the list is also published in the BIP-0039 document.

## Appendix B — Reference recovery script

Python 3.6+ standard library only (`recovery/colorproof_recover.py`). Save it next to `english.txt`, put the
patch values in a text file (any order, decoys included) and run
`python3 colorproof_recover.py values.txt JOB-ID`.

```python
#!/usr/bin/env python3
"""ColorProof v1 — minimal, standalone recovery script.

Python 3.6+ standard library only. Needs english.txt (official BIP39 wordlist) in the
same folder. Implements SPEC.md section 7, nothing else.

    python3 colorproof_recover.py values.txt [JOB-ID]
    (asks for the password; press Enter if the proof was made without one)
"""
import getpass, hashlib, itertools, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
WORDS = open(os.path.join(HERE, "english.txt"), encoding="utf-8").read().split()
assert len(WORDS) == 2048, "english.txt must contain the 2048 BIP39 words"

CMYK = re.compile(r"C\s*[:=]?\s*(\d+)\s*%?[\s,;/]*M\s*[:=]?\s*(\d+)\s*%?[\s,;/]*[YJ]\s*[:=]?\s*(\d+)"
                  r"\s*%?[\s,;/]*[KN]\s*[:=]?\s*(\d+)", re.I)
HEX = re.compile(r"#([0-9A-Fa-f]{6})\b")


def read_codes(text):
    codes = [((int(k) * 101 + int(c)) * 101 + int(m)) * 101 + int(y) for c, m, y, k in CMYK.findall(text)]
    return codes + [int(h, 16) for h in HEX.findall(CMYK.sub(" ", text))]


def checksum_ok(words):
    n = len(words)
    bits = "".join(format(WORDS.index(w), "011b") for w in words)
    cs = n // 3
    ent = int(bits[:-cs], 2).to_bytes((len(bits) - cs) // 8, "big")
    return bits[-cs:] == format(hashlib.sha256(ent).digest()[0], "08b")[:cs], ent


def to_words(ent):
    cs = len(ent) * 8 // 32
    bits = format(int.from_bytes(ent, "big"), "0%db" % (len(ent) * 8))
    bits += format(hashlib.sha256(ent).digest()[0], "08b")[:cs]
    return [WORDS[int(bits[i:i + 11], 2)] for i in range(0, len(bits), 11)]


def candidates(codes):
    buckets = {}
    for c in codes:
        buckets.setdefault(c // 10**6, set()).add(c % 10**6)
    layouts = [(list(range(16)), 16)]                        # 24 words
    if not any(p in buckets for p in range(1, 15, 2)):
        layouts.append((list(range(0, 16, 2)), 15))          # 12 words
    for data, parity in layouts:
        missing = [p for p in data if p not in buckets]
        pars = sorted(buckets.get(parity, ()))
        if len(missing) > 1 or (missing and not pars):
            continue
        for combo in itertools.product(*[sorted(buckets.get(p, {None})) for p in data]):
            chunks = list(combo)
            for par in (pars if missing else [None]):
                if missing:   # rebuild the one missing chunk from the parity code
                    i = data.index(missing[0])
                    chunks[i] = (par - sum(c for j, c in enumerate(chunks) if j != i)) % 10**6
                digits = "".join("%06d" % c for c in chunks)
                idx = [int(digits[i:i + 4]) for i in range(0, len(digits), 4)]
                if all(1 <= i <= 2048 for i in idx):
                    words = [WORDS[i - 1] for i in idx]
                    ok, ent = checksum_ok(words)
                    if ok:
                        yield words, ent


def recover(codes, password="", job=""):
    """Return every valid mnemonic (list of words) found in the codes."""
    job = re.sub(r"[^0-9A-Fa-f]", "", job).upper()
    found = []
    for words, ent in candidates(codes):
        if password:
            key = hashlib.scrypt(unicodedata.normalize("NFKD", password).encode(),
                                 salt=("ColorProof-v1:" + job).encode(), n=2**17, r=8, p=1,
                                 maxmem=2**28, dklen=len(ent))
            words = to_words(bytes(a ^ b for a, b in zip(ent, key)))
        if words not in found:
            found.append(words)
    return found


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    codes = read_codes(open(sys.argv[1], encoding="utf-8").read())
    password = getpass.getpass("Password (Enter if none): ")
    job = sys.argv[2] if len(sys.argv) > 2 else ""
    if password and len(re.sub(r"[^0-9A-Fa-f]", "", job)) != 8:
        job = input("Job ID printed on the proof: ")
    found = recover(codes, password, job)
    if not found:
        sys.exit("No valid mnemonic found (check the values; only one missing patch can be rebuilt).")
    for words in found:
        print(" ".join(words))


if __name__ == "__main__":
    main()
```

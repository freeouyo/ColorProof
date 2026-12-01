# ColorProof format v1

This document is enough to re-implement ColorProof or to decode a proof **by hand**.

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

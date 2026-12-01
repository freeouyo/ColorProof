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

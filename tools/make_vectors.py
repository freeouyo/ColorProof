#!/usr/bin/env python3
"""Generate (or check) the frozen public test vectors `vectors.json` for format v1.

    python3 tools/make_vectors.py          # write vectors.json
    python3 tools/make_vectors.py --check  # fail if vectors.json differs from a fresh build

Everything is deterministic: decoys and patch order are derived from SHA-256 of the
vector name, so the file never changes unless the format changes (it must not in v1).
"""
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "python"))

from colorproof import bip39, codec  # noqa: E402

OUT = os.path.join(ROOT, "vectors.json")

CASES = [
    # name, entropy (hex), password, job id
    ("12w-zero-nopass", "00" * 16, "", "00000000"),
    ("12w-ff-nopass", "ff" * 16, "", "00000000"),
    ("12w-trezor-vector-pass", "7f" * 16, "TREZOR", "3F9A21C7"),
    ("12w-unicode-pass", "80808080808080808080808080808080", "pâté ß 🔑 Ωmega", "DEADBEEF"),
    ("24w-zero-nopass", "00" * 32, "", "00000000"),
    ("24w-trezor-vector-nopass", "68a79eaca2324873eacc50cb9c6eca8cc68ea5d936f98787c60c7ebc74e6ce7c", "", "12345678"),
    ("24w-long-passphrase", "f585c11aec520db57dd353c69554b21a89b20fb0650966fa0a9d6f74fd989d8f",
     "correct horse battery staple, but much longer than that!", "0BADC0DE"),
    ("24w-ff-pass", "ff" * 32, "x", "FFFFFFFF"),
]


class DetRandom:
    """Deterministic stream from SHA-256(name || counter)."""

    def __init__(self, name):
        self.name, self.n = name.encode(), 0

    def below(self, k):
        self.n += 1
        return int.from_bytes(hashlib.sha256(self.name + self.n.to_bytes(4, "big")).digest(), "big") % k


def build():
    vectors = []
    for name, ent_hex, password, job in CASES:
        words = bip39.entropy_to_mnemonic(bytes.fromhex(ent_hex))
        printed = codec.apply_password(words, password, job)
        codes = codec.words_to_codes(printed)
        parity = codec.parity_code(codes, len(words))

        rnd = DetRandom(name)
        decoys = [codec.cmyk_to_code(*p) for p in codec.REFERENCE_PATCHES]
        decoys += [codec.DECOY_MIN + rnd.below(codec.CODE_SPACE - codec.DECOY_MIN) for _ in range(6)]
        strip = codes + [parity] + decoys
        for i in range(len(strip) - 1, 0, -1):
            j = rnd.below(i + 1)
            strip[i], strip[j] = strip[j], strip[i]
        lost = codes[rnd.below(len(codes))]

        vectors.append({
            "name": name,
            "entropy": ent_hex,
            "mnemonic": " ".join(words),
            "password": password,
            "job_id": codec.format_job_id(job),
            "printed_mnemonic": " ".join(printed),
            "data_codes": codes,
            "parity_code": parity,
            "data_labels": [codec.cmyk_label(codec.code_to_cmyk(c)) for c in codes],
            "parity_label": codec.cmyk_label(codec.code_to_cmyk(parity)),
            "bip39colors_hex": [codec.code_to_hex(c) for c in codes],
            "strip": [codec.cmyk_label(codec.code_to_cmyk(c)) for c in strip],
            "strip_missing_one": [codec.cmyk_label(codec.code_to_cmyk(c)) for c in strip if c != lost],
        })
    return {
        "format": "ColorProof v1",
        "spec": "SPEC.md",
        "notes": "Decoding 'strip' or 'strip_missing_one' with 'password' and 'job_id' must give 'mnemonic'. "
                 "Without the password it must give 'printed_mnemonic'.",
        "scrypt": {"N": codec.SCRYPT_N, "r": codec.SCRYPT_R, "p": codec.SCRYPT_P, "salt_prefix": codec.SALT_PREFIX},
        "vectors": vectors,
    }


def main():
    data = json.dumps(build(), ensure_ascii=False, indent=2) + "\n"
    if "--check" in sys.argv:
        with open(OUT, encoding="utf-8") as f:
            if f.read() != data:
                sys.exit("vectors.json differs from a fresh build: format v1 must not change")
        print("vectors.json OK")
        return
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(data)
    print(f"wrote {OUT} ({len(CASES)} vectors)")


if __name__ == "__main__":
    main()

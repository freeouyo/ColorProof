"""ColorProof format v1 — see SPEC.md.

Pipeline (encode):
  mnemonic --[optional password layer]--> printed mnemonic
           --[BIP39Colors digits]-------> 8/16 numbered codes (+ parity)
           --[base-101]----------------> CMYK patch labels (+ decoys)
"""
from __future__ import annotations

import hashlib
import itertools
import re
import secrets
import unicodedata
from dataclasses import dataclass, field

from . import bip39

FORMAT_VERSION = 1
CMYK_BASE = 101
CODE_SPACE = CMYK_BASE ** 4          # 104 060 401 possible CMYK labels
PAYLOAD_MOD = 10 ** 6                # 6 decimal digits per code
DECOY_MIN = 17 * PAYLOAD_MOD         # decoys never collide with data/parity prefixes
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2 ** 17, 8, 1
SALT_PREFIX = "ColorProof-v1:"
MAX_COMBINATIONS = 4096

# Reference patches found on real control strips (all decode as decoys).
REFERENCE_PATCHES = [(0, 0, 0, 100), (0, 0, 0, 50), (0, 0, 0, 25),
                     (100, 100, 100, 100), (40, 40, 40, 100)]


class ColorProofError(ValueError):
    pass


# --------------------------------------------------------------------------- layout
def layout(n_words: int) -> tuple[list[int], int]:
    """Data prefixes and parity prefix for a mnemonic length."""
    if n_words == 12:
        return list(range(0, 16, 2)), 15     # BIP39Colors: 0,2,...,14
    if n_words == 24:
        return list(range(16)), 16           # BIP39Colors: 0..15
    raise ColorProofError("Only 12 and 24 word mnemonics are supported")


# --------------------------------------------------------------------------- job id / password layer
def new_job_id() -> str:
    return secrets.token_hex(4).upper()


def normalize_job_id(job: str) -> str:
    j = re.sub(r"[^0-9A-Fa-f]", "", job or "").upper()
    if len(j) != 8:
        raise ColorProofError("Job ID must contain 8 hexadecimal characters, e.g. 3F9A-21C7")
    return j


def format_job_id(job: str) -> str:
    j = normalize_job_id(job)
    return f"{j[:4]}-{j[4:]}"


def derive_key(password: str, job_id: str, length: int) -> bytes:
    pw = unicodedata.normalize("NFKD", password).encode("utf-8")
    salt = (SALT_PREFIX + normalize_job_id(job_id)).encode("ascii")
    return hashlib.scrypt(pw, salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P,
                          maxmem=256 * 1024 * 1024, dklen=length)


def apply_password(words: list[str], password: str, job_id: str) -> list[str]:
    """XOR the entropy with a scrypt keystream. Symmetric: same call hides and reveals.
    The output is always a valid BIP39 mnemonic (checksum recomputed)."""
    if not password:
        return list(words)
    entropy = bip39.mnemonic_to_entropy(words)
    key = derive_key(password, job_id, len(entropy))
    return bip39.entropy_to_mnemonic(bytes(a ^ b for a, b in zip(entropy, key)))


# --------------------------------------------------------------------------- words <-> codes
def words_to_codes(words: list[str]) -> list[int]:
    """BIP39Colors-compatible numbered codes (prefix * 10^6 + 6-digit chunk)."""
    prefixes, _ = layout(len(words))
    digits = "".join(f"{bip39.word_index(w) + 1:04d}" for w in words)
    chunks = [int(digits[i:i + 6]) for i in range(0, len(digits), 6)]
    return [p * PAYLOAD_MOD + c for p, c in zip(prefixes, chunks)]


def parity_code(codes: list[int], n_words: int) -> int:
    _, parity_prefix = layout(n_words)
    return parity_prefix * PAYLOAD_MOD + sum(c % PAYLOAD_MOD for c in codes) % PAYLOAD_MOD


def chunks_to_words(chunks: list[int]) -> list[str] | None:
    digits = "".join(f"{c:06d}" for c in chunks)
    idx = [int(digits[i:i + 4]) for i in range(0, len(digits), 4)]
    if not all(1 <= i <= 2048 for i in idx):
        return None
    return [bip39.WORDLIST[i - 1] for i in idx]


# --------------------------------------------------------------------------- CMYK labels
def code_to_cmyk(n: int) -> tuple[int, int, int, int]:
    if not 0 <= n < CODE_SPACE:
        raise ColorProofError("Code out of range")
    return ((n // CMYK_BASE ** 2) % CMYK_BASE, (n // CMYK_BASE) % CMYK_BASE,
            n % CMYK_BASE, n // CMYK_BASE ** 3)


def cmyk_to_code(c: int, m: int, y: int, k: int) -> int:
    for v in (c, m, y, k):
        if not 0 <= v <= 100:
            raise ColorProofError("CMYK values must be between 0 and 100")
    return ((k * CMYK_BASE + c) * CMYK_BASE + m) * CMYK_BASE + y


def cmyk_label(cmyk: tuple[int, int, int, int]) -> str:
    c, m, y, k = cmyk
    return f"C{c} M{m} Y{y} K{k}"


def code_to_hex(n: int) -> str:
    """BIP39Colors representation (only for data codes)."""
    if n > 0xFFFFFF:
        raise ColorProofError("Code does not fit in a #RRGGBB color")
    return f"#{n:06X}"


# --------------------------------------------------------------------------- encode
@dataclass
class Patch:
    cmyk: tuple[int, int, int, int]
    kind: str  # "data" | "parity" | "decoy"

    @property
    def label(self) -> str:
        return cmyk_label(self.cmyk)


@dataclass
class Proof:
    job_id: str
    n_words: int
    protected: bool
    patches: list[Patch] = field(default_factory=list)
    hex_codes: list[str] = field(default_factory=list)  # BIP39Colors view of the printed mnemonic


def encode(mnemonic: str, password: str = "", job_id: str | None = None,
           decoys: int = 6, parity: bool = True, references: bool = True) -> Proof:
    """Build a proof. `job_id` is for tests only: leave it to None in real use.
    Reusing a Job ID with the same password on two different seeds reuses the XOR mask
    and leaks the XOR of the two seeds."""
    words = bip39.normalize_words(mnemonic)
    bip39.mnemonic_to_entropy(words)  # validates length + checksum
    job = normalize_job_id(job_id) if job_id else new_job_id()
    printed = apply_password(words, password, job)
    codes = words_to_codes(printed)

    patches = [Patch(code_to_cmyk(c), "data") for c in codes]
    if parity:
        patches.append(Patch(code_to_cmyk(parity_code(codes, len(words))), "parity"))
    if references:
        patches += [Patch(p, "decoy") for p in REFERENCE_PATCHES]
    for _ in range(max(0, decoys)):
        n = DECOY_MIN + secrets.randbelow(CODE_SPACE - DECOY_MIN)
        patches.append(Patch(code_to_cmyk(n), "decoy"))

    rng = secrets.SystemRandom()
    rng.shuffle(patches)
    proof = Proof(job, len(words), bool(password), patches, [code_to_hex(c) for c in codes])

    # Self-check before anything gets printed.
    labels = " ".join(p.label for p in patches)
    results = decode(labels, password=password, job_id=job)
    if [r.words for r in results] != [words]:
        raise ColorProofError("Internal self-check failed — nothing was produced")
    return proof


# --------------------------------------------------------------------------- decode
_CMYK_RE = re.compile(
    r"C\s*[:=]?\s*(\d{1,3})\s*%?[\s,;/]*M\s*[:=]?\s*(\d{1,3})\s*%?[\s,;/]*[YJ]\s*[:=]?\s*(\d{1,3})"
    r"\s*%?[\s,;/]*[KN]\s*[:=]?\s*(\d{1,3})\s*%?", re.IGNORECASE)
_HEX_RE = re.compile(r"#([0-9A-Fa-f]{6})\b")


def parse_codes(text: str) -> list[int]:
    """Extract codes from free text: CMYK labels (C/M/Y|J/K|N) and/or BIP39Colors #RRGGBB."""
    codes = []
    for m in _CMYK_RE.finditer(text):
        codes.append(cmyk_to_code(*(int(g) for g in m.groups())))
    rest = _CMYK_RE.sub(" ", text)
    for m in _HEX_RE.finditer(rest):
        codes.append(int(m.group(1), 16))
    return codes


@dataclass
class DecodeResult:
    words: list[str]           # final mnemonic (password layer removed if a password was given)
    printed_words: list[str]   # mnemonic actually stored on the proof
    parity: str                # "ok" | "absent" | "recovered" | "corrected" | "mismatch"
    note: str = ""

    @property
    def mnemonic(self) -> str:
        return " ".join(self.words)


def _candidates(codes: list[int], n_words: int) -> list[tuple[list[int], str, str]]:
    data_prefixes, parity_prefix = layout(n_words)
    buckets: dict[int, set[int]] = {}
    for c in codes:
        buckets.setdefault(c // PAYLOAD_MOD, set()).add(c % PAYLOAD_MOD)

    if n_words == 12 and any(p in buckets for p in range(1, 15, 2)):
        return []  # odd prefixes 1..13 only exist in 24-word proofs
    parities = sorted(buckets.get(parity_prefix, set()))
    missing = [p for p in data_prefixes if p not in buckets]
    if len(missing) > 1 or (missing and not parities):
        return []

    present = [sorted(buckets[p]) if p in buckets else [None] for p in data_prefixes]
    combos = list(itertools.islice(itertools.product(*present), MAX_COMBINATIONS))
    out = []
    for combo in combos:
        chunks = list(combo)
        if missing:
            i = data_prefixes.index(missing[0])
            known = sum(c for c in chunks if c is not None)
            for par in parities:
                filled = chunks.copy()
                filled[i] = (par - known) % PAYLOAD_MOD
                out.append((filled, "recovered", f"patch #{missing[0]} rebuilt from parity"))
            continue
        total = sum(chunks) % PAYLOAD_MOD
        if not parities:
            out.append((chunks, "absent", ""))
        elif total in parities:
            out.append((chunks, "ok", ""))
        else:
            # One code was mistyped: keep the raw reading, and try a single-patch correction.
            out.append((chunks, "mismatch", "parity mismatch"))
            for i in range(len(chunks)):
                for par in parities:
                    fixed = chunks.copy()
                    fixed[i] = (par - (total - chunks[i])) % PAYLOAD_MOD
                    out.append((fixed, "corrected",
                                f"patch #{data_prefixes[i]} looked wrong and was corrected from parity"))
    return out


_RANK = {"ok": 0, "absent": 0, "recovered": 1, "corrected": 2, "mismatch": 3}


def decode(text_or_codes, password: str = "", job_id: str | None = None) -> list[DecodeResult]:
    codes = parse_codes(text_or_codes) if isinstance(text_or_codes, str) else list(text_or_codes)
    if password and not job_id:
        raise ColorProofError("The Job ID printed on the proof is required with a password")
    found: dict[str, DecodeResult] = {}
    for n_words in (24, 12):
        for chunks, status, note in _candidates(codes, n_words):
            words = chunks_to_words(chunks)
            if not words or not bip39.is_valid(words):
                continue
            final = apply_password(words, password, job_id) if password else words
            key = " ".join(final)
            if key not in found or _RANK[status] < _RANK[found[key].parity]:
                found[key] = DecodeResult(final, words, status, note)
    results = list(found.values())
    # A clean reading wins over guesses built on the parity patch.
    clean = [r for r in results if r.parity in ("ok", "absent")]
    return clean or results

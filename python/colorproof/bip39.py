"""Minimal, dependency-free BIP39 (English) helpers.

Only what ColorProof needs: wordlist, mnemonic <-> entropy, checksum.
The bundled wordlist is the official English list
(SHA-256 2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda).
"""
from __future__ import annotations

import hashlib
from importlib import resources

WORDLIST_SHA256 = "2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda"


def _load_wordlist() -> list[str]:
    raw = resources.files("colorproof").joinpath("data/english.txt").read_bytes()
    if hashlib.sha256(raw).hexdigest() != WORDLIST_SHA256:
        raise RuntimeError("Bundled BIP39 wordlist is corrupted (hash mismatch)")
    words = raw.decode("utf-8").split()
    if len(words) != 2048:
        raise RuntimeError("Bundled BIP39 wordlist must contain 2048 words")
    return words


WORDLIST: list[str] = _load_wordlist()
_INDEX = {w: i for i, w in enumerate(WORDLIST)}
_PREFIX4 = {w[:4]: i for i, w in enumerate(WORDLIST)}  # BIP39 words are unique on 4 letters

SUPPORTED_LENGTHS = (12, 24)


class BIP39Error(ValueError):
    pass


def normalize_words(text: str) -> list[str]:
    """Split a mnemonic, accept full words or 4-letter abbreviations, return full words."""
    out = []
    for tok in text.replace(",", " ").replace(";", " ").lower().split():
        if tok in _INDEX:
            out.append(tok)
        elif len(tok) >= 4 and tok[:4] in _PREFIX4 and WORDLIST[_PREFIX4[tok[:4]]].startswith(tok):
            out.append(WORDLIST[_PREFIX4[tok[:4]]])
        else:
            raise BIP39Error(f"'{tok}' is not a BIP39 English word")
    return out


def mnemonic_to_entropy(words: list[str]) -> bytes:
    n = len(words)
    if n not in SUPPORTED_LENGTHS:
        raise BIP39Error(f"Mnemonic must have 12 or 24 words (got {n})")
    bits = "".join(format(_INDEX[w], "011b") for w in words)
    cs_len = n // 3  # 4 bits for 12 words, 8 bits for 24 words
    ent_bits, cs_bits = bits[:-cs_len], bits[-cs_len:]
    entropy = int(ent_bits, 2).to_bytes(len(ent_bits) // 8, "big")
    expected = format(hashlib.sha256(entropy).digest()[0], "08b")[:cs_len]
    if cs_bits != expected:
        raise BIP39Error("Invalid BIP39 checksum (a word is wrong or misplaced)")
    return entropy


def entropy_to_mnemonic(entropy: bytes) -> list[str]:
    if len(entropy) not in (16, 32):
        raise BIP39Error("Entropy must be 16 or 32 bytes")
    cs_len = len(entropy) * 8 // 32
    bits = format(int.from_bytes(entropy, "big"), f"0{len(entropy) * 8}b")
    bits += format(hashlib.sha256(entropy).digest()[0], "08b")[:cs_len]
    return [WORDLIST[int(bits[i:i + 11], 2)] for i in range(0, len(bits), 11)]


def is_valid(words: list[str]) -> bool:
    try:
        mnemonic_to_entropy(words)
        return True
    except (BIP39Error, KeyError):
        return False


def word_index(word: str) -> int:
    """0-based index in the wordlist."""
    return _INDEX[word]

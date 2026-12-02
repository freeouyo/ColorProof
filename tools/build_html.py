#!/usr/bin/env python3
"""Build the standalone offline page `colorproof.html` from web/ sources.

Usage:  python3 tools/build_html.py
Inspired by Ian Coleman's compile.py: one self-contained file, no external resource.
"""
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
WORDLIST = ROOT / "python" / "colorproof" / "data" / "english.txt"
OUT = ROOT / "colorproof.html"
WORDLIST_SHA256 = "2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda"


def main() -> None:
    raw = WORDLIST.read_bytes()
    if hashlib.sha256(raw).hexdigest() != WORDLIST_SHA256:
        raise SystemExit("english.txt hash mismatch")
    words = raw.decode().split()

    html = (WEB / "template.html").read_text(encoding="utf-8")
    parts = {
        "/*__STYLE__*/": (WEB / "style.css").read_text(encoding="utf-8"),
        "/*__WORDLIST__*/": "const COLORPROOF_WORDLIST = " + json.dumps(words, separators=(",", ":")) + ";",
        "/*__CORE__*/": (WEB / "core.js").read_text(encoding="utf-8"),
        "/*__TEMPLATES__*/": (WEB / "templates.js").read_text(encoding="utf-8"),
        "/*__APP__*/": (WEB / "app.js").read_text(encoding="utf-8"),
    }
    for marker, content in parts.items():
        if html.count(marker) != 1:
            raise SystemExit(f"marker {marker} not found exactly once")
        html = html.replace(marker, content)

    # Guard: no resource may be loaded from outside the file.
    forbidden = re.findall(r'(?:src|href)\s*=\s*["\']?(?:https?:)?//', html, re.I)
    forbidden += re.findall(r"\b(?:fetch|XMLHttpRequest|WebSocket|EventSource|sendBeacon|importScripts)\s*\(", html)
    if forbidden:
        raise SystemExit(f"network reference found: {forbidden}")

    OUT.write_text(html, encoding="utf-8")
    digest = hashlib.sha256(OUT.read_bytes()).hexdigest()
    (ROOT / "colorproof.html.sha256").write_text(f"{digest}  colorproof.html\n")
    print(f"{OUT.name}  {len(html):,} bytes  sha256 {digest}")


if __name__ == "__main__":
    main()

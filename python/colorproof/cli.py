"""ColorProof command line.

  colorproof encode -o proof.pdf [--template color-proof|usage-report|test-page] [--paper a4|letter]
                    [--image photo.jpg] [--title "..."]
  colorproof decode [--input codes.txt] [--job 3F9A-21C7]
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys

from . import __version__, codec
from .bip39 import BIP39Error
from .templates import PAPERS, TEMPLATES, TemplateError

TEMPLATE_LABELS = {"color-proof": "Colour proof", "usage-report": "Print usage report",
                   "test-page": "Printer diagnostic page"}
JOB_FIELD = {"color-proof": "Job", "usage-report": "Report ID", "test-page": "Page ID"}


def _network_route_present() -> bool:
    """Passive check (no traffic sent): is there a default route on Linux?"""
    try:
        with open("/proc/net/route") as f:
            next(f)
            return any(line.split()[1] == "00000000" for line in f if len(line.split()) > 1)
    except OSError:
        return False


def _warn_online() -> None:
    if _network_route_present():
        print("WARNING: this machine has a network route. Use an offline / air-gapped computer "
              "for real seeds.\n", file=sys.stderr)


def _ask_password(confirm: bool) -> str:
    pw = getpass.getpass("Password layer (leave empty for none): ")
    if pw and confirm and getpass.getpass("Confirm password: ") != pw:
        sys.exit("Passwords do not match.")
    return pw


def cmd_encode(a: argparse.Namespace) -> None:
    _warn_online()
    if a.mnemonic_file:
        with open(a.mnemonic_file, encoding="utf-8") as f:
            mnemonic = f.read()
    else:
        mnemonic = getpass.getpass("BIP39 mnemonic (hidden input): ")
    password = "" if a.no_password else _ask_password(confirm=True)
    if a.template != "color-proof" and (a.image or a.title):
        print("Note: --image and --title are only used by the color-proof template.", file=sys.stderr)
    # Reference patches (K100, C100 M100 Y100 K100, ...) look odd as ink coverage in a job log.
    references = a.references if a.references is not None else a.template != "usage-report"

    print("Deriving key and checking..." if password else "Checking...", file=sys.stderr)
    proof = codec.encode(mnemonic, password=password, decoys=a.decoys,
                         parity=not a.no_parity, references=references)

    from .render_pdf import render  # imported late: reportlab/Pillow only needed here
    render(proof, a.output, image_path=a.image, title=a.title, template=a.template, paper=a.paper)

    print(f"{TEMPLATE_LABELS[a.template]} written to {a.output} ({a.paper.upper() if a.paper == 'a4' else 'Letter'})")
    print(f"Job ID: {codec.format_job_id(proof.job_id)}   printed as \"{JOB_FIELD[a.template]}\"   "
          f"({proof.n_words} words, {len(proof.patches)} patches"
          f"{', password layer ON' if proof.protected else ''})")
    if proof.protected:
        print("Without the password, this proof decodes to a different, valid DECOY wallet.")
    if a.show_codes:
        print("\nStrip (print order):")
        for i, p in enumerate(proof.patches, 1):
            print(f"  {i:2d}. {p.label}")
        print("\nBIP39Colors view of the printed mnemonic:", " ".join(proof.hex_codes))


def cmd_decode(a: argparse.Namespace) -> None:
    _warn_online()
    if a.input:
        with open(a.input, encoding="utf-8") as f:
            text = f.read()
    else:
        print("Type or paste the patch values in any order (e.g. C76 M87 Y92 K7 or #7C5809).")
        print("Decoys and reference patches can be included. Empty line to finish:")
        lines = []
        for line in sys.stdin:
            if not line.strip():
                break
            lines.append(line)
        text = "".join(lines)

    codes = codec.parse_codes(text)
    print(f"{len(codes)} values read.", file=sys.stderr)
    password = "" if a.no_password else _ask_password(confirm=False)
    job = a.job
    if password and not job:
        job = input("Job ID printed on the proof (e.g. 3F9A-21C7): ")

    results = codec.decode(codes, password=password, job_id=job)
    if not results:
        sys.exit("No valid BIP39 mnemonic found. Check the values (one missing patch can be rebuilt "
                 "only if the parity patch is present).")
    if len(results) > 1:
        print(f"{len(results)} possible mnemonics — check each one against your wallet:")
    for r in results:
        if r.note:
            print(f"  note: {r.note}")
        print(r.mnemonic)
    if password:
        print("(password layer removed)", file=sys.stderr)
    print("\nIf the restored wallet is empty, first suspect a typo in the password or the Job ID:\n"
          "a wrong password also gives a valid mnemonic (by design, see README > Cryptographic limits).",
          file=sys.stderr)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="colorproof", description="Hide a BIP39 seed in a colour proof.")
    p.add_argument("--version", action="version", version=f"colorproof {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("encode", help="create a colour proof PDF from a mnemonic")
    e.add_argument("-o", "--output", default="proof.pdf")
    e.add_argument("--template", choices=TEMPLATES, default="color-proof",
                   help="look of the sheet: color-proof (picture + control strip, default), usage-report "
                        "(printer job log, no picture) or test-page (printer diagnostic page)")
    e.add_argument("--paper", choices=list(PAPERS), default="a4", help="paper size (default a4)")
    e.add_argument("--image", help="color-proof only: your own picture (otherwise a random landscape)")
    e.add_argument("--title", default="", help="color-proof only: title printed above the picture")
    e.add_argument("--decoys", type=int, default=6, help="number of random decoy patches (default 6)")
    e.add_argument("--no-parity", action="store_true", help="do not add the parity patch")
    e.add_argument("--references", dest="references", action="store_true", default=None,
                   help="add the K100/K50/... reference patches (default, except for usage-report)")
    e.add_argument("--no-references", dest="references", action="store_false",
                   help="do not add the reference patches")
    e.add_argument("--no-password", action="store_true", help="skip the password prompt")
    e.add_argument("--mnemonic-file", help="read the mnemonic from a file instead of a hidden prompt")
    e.add_argument("--show-codes", action="store_true", help="also print the patch values to the terminal")
    e.set_defaults(func=cmd_encode)

    d = sub.add_parser("decode", help="recover the mnemonic from patch values")
    d.add_argument("--input", help="text file with the values (any order, any layout)")
    d.add_argument("--job", help="Job ID printed on the proof (needed with a password)")
    d.add_argument("--no-password", action="store_true", help="skip the password prompt")
    d.set_defaults(func=cmd_decode)

    a = p.parse_args(argv)
    try:
        a.func(a)
    except (codec.ColorProofError, BIP39Error, TemplateError, OSError) as exc:
        sys.exit(f"Error: {exc}")


if __name__ == "__main__":
    main()

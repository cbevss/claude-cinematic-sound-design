#!/usr/bin/env python3
"""Check that every effect in a cue sheet has a recorded source and a licence that fits the use.

The ledger (templates/sound-ledger.json) lists each file with its source, licence,
author and SHA-256. The check fails on unlisted files, changed files, unknown licences,
non-commercial licences in commercial work and missing attribution details, and prints
the credit lines the licences require. It records facts; it is not legal advice.

Examples:
    python licence_check.py --cues cues.json --ledger ledger.json --use commercial
    python licence_check.py --hash sfx/impact_body.wav
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import sdlib
from sdlib import SoundError

# commercial: may the sound be used in paid work. credit: is a credit line required.
LICENCES = {
    "original": {"commercial": True, "credit": False},
    "CC0-1.0": {"commercial": True, "credit": False},
    "CC-BY-3.0": {"commercial": True, "credit": True},
    "CC-BY-4.0": {"commercial": True, "credit": True},
    "CC-BY-NC-3.0": {"commercial": False, "credit": True},
    "CC-BY-NC-4.0": {"commercial": False, "credit": True},
    "Sampling-Plus-1.0": {"commercial": False, "credit": True},
    "Sonniss-GDC": {"commercial": True, "credit": False},
    "Pixabay": {"commercial": True, "credit": False},
    "library-paid": {"commercial": True, "credit": False, "needs": "licence_ref"},
    "client-supplied": {"commercial": True, "credit": False, "needs": "licence_ref"},
}


LICENCE_URLS = {  # CC BY 4.0 section 3(a)(1)(C): the credit carries the licence text or a link to it
    "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC-BY-NC-3.0": "https://creativecommons.org/licenses/by-nc/3.0/",
    "CC-BY-NC-4.0": "https://creativecommons.org/licenses/by-nc/4.0/",
    "Sampling-Plus-1.0": "https://creativecommons.org/licenses/sampling+/1.0/",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(files: dict[str, Path], ledger: dict, use: str) -> tuple[list[str], list[str]]:
    """files maps the name used in the cue sheet to its path. Returns (problems, credit lines)."""
    entries = {e.get("file"): e for e in ledger.get("sounds", [])}
    problems, credits = [], []
    for name, path in sorted(files.items()):
        entry = entries.get(name)
        if entry is None:
            problems.append(f"{name}: not in the ledger")
            continue
        licence = entry.get("licence", "")
        terms = LICENCES.get(licence)
        if terms is None:
            problems.append(f"{name}: unknown licence {licence!r}; read the terms and record one of {sorted(LICENCES)}")
            continue
        if use == "commercial" and not terms["commercial"]:
            problems.append(f"{name}: {licence} does not permit commercial use")
        if not path.is_file():
            problems.append(f"{name}: file not found")
        elif entry.get("sha256") and entry["sha256"] != sha256(path):
            problems.append(f"{name}: file differs from the one recorded (sha256 mismatch)")
        elif not entry.get("sha256"):
            problems.append(f"{name}: no sha256 recorded")
        needed = terms.get("needs")
        if needed and not entry.get(needed):
            problems.append(f"{name}: {licence} needs '{needed}' (invoice, order or agreement reference)")
        if licence != "original" and not entry.get("source_url"):
            problems.append(f"{name}: no source_url")
        if terms["credit"]:
            if not all(entry.get(k) for k in ("title", "author", "source_url")):
                problems.append(f"{name}: {licence} needs title, author and source_url for the credit")
            else:
                changed = ", modified" if entry.get("modified", True) else ""
                credits.append(f"\"{entry['title']}\" by {entry['author']} ({entry['source_url']}), "
                               f"{licence} ({LICENCE_URLS[licence]}){changed}")
    return problems, sorted(set(credits))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check effect sources and licences against a cue sheet.")
    parser.add_argument("--cues", help="cue sheet JSON")
    parser.add_argument("--ledger", help="licence ledger JSON")
    parser.add_argument("--use", choices=("commercial", "noncommercial"), default="commercial")
    parser.add_argument("--credits", help="write the required credit lines to this file")
    parser.add_argument("--hash", nargs="+", help="print SHA-256 of files for the ledger and exit")
    args = parser.parse_args(argv)
    try:
        if args.hash:
            for item in args.hash:
                path = Path(item)
                if not path.is_file():
                    raise SoundError(f"file not found: {path}")
                print(f"{sha256(path)}  {path.name}")
            return 0
        if not args.cues or not args.ledger:
            raise SoundError("give --cues and --ledger, or --hash")
        sheet = sdlib.load_json(args.cues)
        library = Path(args.cues).resolve().parent / sheet.get("library", ".")
        files = {c["file"]: library / c["file"] for c in sheet.get("cues", [])
                 if not str(c.get("stem", "")).startswith("ref_")}  # guides are not delivered
        problems, credits = check(files, sdlib.load_json(args.ledger), args.use)
    except SoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except (KeyError, TypeError, ValueError) as exc:
        print(f"error: missing or wrongly typed value in the input: {exc!r}", file=sys.stderr)
        return 2
    for problem in problems:
        print(f"FAIL  {problem}")
    print(f"{len(files)} files checked for {args.use} use: {len(problems)} problem(s)")
    if credits:
        print("Credits required:")
        for line in credits:
            print(f"  {line}")
    if args.credits:
        Path(args.credits).write_text("\n".join(credits) + ("\n" if credits else ""), encoding="utf-8")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

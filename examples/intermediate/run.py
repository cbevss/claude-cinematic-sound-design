#!/usr/bin/env python3
"""A 10 second spot for a fictional desk lamp: shot list to spotting sheet, stems and masking report."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "scripts"))

import demo_sfx  # noqa: E402
import licence_check  # noqa: E402
import masking  # noqa: E402
import mix_layers  # noqa: E402
import sdlib  # noqa: E402
import spotting  # noqa: E402

OUT = HERE / "out"


def step(name: str, code: int) -> None:
    print(f"--- {name}: exit {code}")
    if code:
        sys.exit(code)


def main() -> int:
    step("effects", demo_sfx.main(["--out", str(OUT / "sfx"), "--ledger", str(OUT / "ledger.json")]))
    cues = OUT / "cues.json"
    step("spotting", spotting.main(["--input", str(HERE / "shots.csv"), "--fps", "25", "--title", "desk lamp 10s",
                                    "--library", str(OUT / "sfx"), "--cue-sheet", str(cues), "--out", str(OUT)]))
    # Add the temp music as a reference stem: it is checked for masking but not delivered.
    sheet = sdlib.load_json(cues)
    sheet["cues"].append({"id": "temp_music", "file": "drone_pad.wav", "stem": "ref_music", "at": 0,
                          "anchor": "start", "gain_db": -12, "loop_to": sheet["duration"]})
    sdlib.write_json(cues, sheet)
    step("mix", mix_layers.main([str(cues), "--out", str(OUT / "mix")]))
    step("masking", masking.main(["--cues", str(cues), "--json", str(OUT / "masking.json")]))
    step("licences", licence_check.main(["--cues", str(cues), "--ledger", str(OUT / "ledger.json")]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""A 15 second 29.97 drop-frame spot for a fictional e-scooter, from markers to a verified delivery file.

Spot from a marker EDL, check the first cue sheet for masking, render the corrected one,
check the licence ledger, then (if FFmpeg is present) mux onto a test picture with a white
flash on each hit and measure the offset of the delivered audio against the stem.
"""
from __future__ import annotations

import os
import shutil
import subprocess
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
import sync_offset  # noqa: E402

OUT = HERE / "out"
FPS = "29.97"
START = "01:00:00;00"


def step(name: str, code: int) -> None:
    print(f"--- {name}: exit {code}")
    if code:
        sys.exit(code)


def conform(sheet_path: Path) -> int:
    """Every spotted event except the bed needs at least one cue on exactly its frame."""
    spotted = sdlib.load_json(OUT / "spotting.json")["events"]
    sheet = mix_layers.load_sheet(sheet_path)
    frames = {sheet.frame(c["at"]) for c in sheet.cues}
    missing = [e for e in spotted if e["type"] != "ambience" and e["frame"] not in frames]
    for event in missing:
        print(f"no cue on {event['timecode']} for {event['type']}")
    return 1 if missing else 0


def picture_and_verify(ffmpeg: str) -> int:
    sheet = mix_layers.load_sheet(HERE / "mix_v2.json")
    hits = sorted({sheet.frame(c["at"]) for c in sheet.cues if c.get("anchor") == "transient"})
    flashes = "+".join(f"eq(n\\,{n})" for n in hits)
    video = OUT / "spot.mp4"
    stem = OUT / "mix" / "sfx_stem.wav"
    subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", f"color=c=0x202020:s=640x360:r=30000/1001:d={450 * 1001 / 30000:.6f}",
                    "-i", str(stem), "-vf", f"drawbox=c=white:t=fill:enable='{flashes}'",
                    "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "256k", str(video)], check=True)
    print(f"wrote {video.name} with flashes on frames {hits}")
    return sync_offset.main(["verify", str(stem), str(video), "--fps", FPS, "--ffmpeg", ffmpeg])


def main() -> int:
    step("effects", demo_sfx.main(["--out", str(OUT / "sfx"), "--ledger", str(OUT / "ledger.json")]))
    step("spotting", spotting.main(["--input", str(HERE / "markers.edl"), "--fps", FPS, "--drop-frame",
                                    "--start-timecode", START, "--title", "e-scooter 15s", "--out", str(OUT)]))
    print("=== first pass (mix_v1.json)")
    step("masking v1", masking.main(["--cues", str(HERE / "mix_v1.json"), "--json", str(OUT / "masking_v1.json")]))
    print("=== corrected (mix_v2.json)")
    step("masking v2", masking.main(["--cues", str(HERE / "mix_v2.json"), "--json", str(OUT / "masking_v2.json"),
                                     "--fail-on-masked"]))
    step("conform", conform(HERE / "mix_v2.json"))
    step("mix", mix_layers.main([str(HERE / "mix_v2.json"), "--out", str(OUT / "mix")]))
    step("licences", licence_check.main(["--cues", str(HERE / "mix_v2.json"), "--ledger", str(OUT / "ledger.json")]))
    ffmpeg = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if ffmpeg:
        step("delivery check", picture_and_verify(ffmpeg))
    else:
        print("ffmpeg not found: skipped the mux and delivery check")
    return 0


if __name__ == "__main__":
    sys.exit(main())

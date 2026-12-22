#!/usr/bin/env python3
"""Turn a shot list or marker file into a spotting sheet and a starting cue sheet.

Inputs (--input), chosen by extension:
    .csv   shot list (columns shot,in,out,description,events) or markers (time,name,notes)
    .edl   marker EDL as exported by DaVinci Resolve (|C:colour |M:name |D:frames)
    .txt   Audacity label track (start<TAB>end<TAB>label, seconds)
    .json  {"shots": [...]} and/or {"markers": [{"time": ..., "name": ...}]}

A marker name or shot event is "type: description" (in a shot list's events column,
"type@time description; type@time description"). Types come from the rules file
(templates/spotting-rules.json). Outputs: spotting.csv, spotting.md, spotting.json and,
with --cue-sheet, a cue sheet for mix_layers.py.

Example:
    python spotting.py --input shots.csv --fps 25 --rules rules.json --library sfx --cue-sheet cues.json --out out
"""
from __future__ import annotations

import argparse
import csv
import io
import os
import re
import sys
from pathlib import Path

import sdlib
from sdlib import SoundError

DEFAULT_RULES = Path(__file__).resolve().parent.parent / "templates" / "spotting-rules.json"
EDL_EVENT = re.compile(r"^\s*\d+\s+\S+\s+\S+\s+\S+.*?(\d\d:\d\d:\d\d[:;]\d\d)\s+\d\d:\d\d:\d\d[:;]\d\d\s+"
                       r"(\d\d:\d\d:\d\d[:;]\d\d)\s+\d\d:\d\d:\d\d[:;]\d\d\s*$")
EDL_NOTE = re.compile(r"\|C:(\S+)\s+\|M:(.*?)\s+\|D:(\d+)")


# ';' separates events, but it is also part of a drop-frame timecode: split only where a new event starts
EVENT_SPLIT = re.compile(r";(?=\s*(?:[A-Za-z_]|$))")


def split_name(name: str) -> tuple[str, str]:
    """'impact: logo lands' -> ('impact', 'logo lands'). A name with no colon is a type only if one word."""
    head, sep, tail = name.partition(":")
    if sep:
        return head.strip().lower().replace(" ", "_"), tail.strip()
    text = name.strip()
    return (text.lower(), "") if text and " " not in text else ("unassigned", text)


def parse_edl(text: str) -> list[dict]:
    markers, record_in, drop = [], None, False
    for line in text.splitlines():
        if line.strip().upper().startswith("FCM:"):
            drop = "NON" not in line.upper()
        event = EDL_EVENT.match(line)
        if event:
            record_in = event.group(2)
            if drop:  # some systems declare drop-frame in the header and still write ':'
                record_in = record_in[:-3] + ";" + record_in[-2:]
            continue
        note = EDL_NOTE.search(line)
        if note and record_in:
            markers.append({"time": record_in, "name": note.group(2).strip(), "colour": note.group(1),
                            "frames": int(note.group(3))})
            record_in = None
    return markers


def parse_audacity(text: str) -> list[dict]:
    markers = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("\\"):  # "\" lines carry a spectral selection
            continue
        parts = line.split("\t")
        try:
            start = float(parts[0])
            float(parts[1])
        except (ValueError, IndexError) as exc:
            raise SoundError(f"label line {number}: expected start<TAB>end<TAB>label") from exc
        markers.append({"time": f"{start:.6f}s", "name": parts[2] if len(parts) > 2 else ""})
    return markers


def parse_csv(text: str) -> tuple[list[dict], list[dict]]:
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows:
        raise SoundError("CSV has no data rows")
    columns = {c.strip().lower() for c in rows[0] if c}
    rows = [{k.strip().lower(): (v or "").strip() for k, v in r.items() if k} for r in rows]
    if {"shot", "in", "out"} <= columns:
        return rows, []
    if {"time", "name"} <= columns:
        return [], rows
    raise SoundError("CSV needs columns shot,in,out[,description,events] or time,name[,notes]")


def read_input(path: Path) -> tuple[list[dict], list[dict]]:
    if not path.is_file():
        raise SoundError(f"file not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = sdlib.load_json(path)
        return data.get("shots", []), data.get("markers", [])
    text = path.read_text(encoding="utf-8-sig")
    if suffix == ".edl":
        return [], parse_edl(text)
    if suffix == ".txt":
        return [], parse_audacity(text)
    if suffix == ".csv":
        return parse_csv(text)
    raise SoundError("input must be .csv, .edl, .txt or .json")


def shot_events(shot: dict) -> list[dict]:
    events = []
    raw = shot.get("events", "")
    items = raw if isinstance(raw, list) else [p for p in EVENT_SPLIT.split(str(raw)) if p.strip()]
    for item in items:
        if isinstance(item, dict):
            events.append({"type": item["type"], "time": item.get("at", shot["in"]),
                           "description": item.get("description", "")})
            continue
        match = re.fullmatch(r"\s*([A-Za-z_]+)(?:\s*@\s*(\S+))?(?:\s+(.*?))?\s*", item)
        if not match:
            raise SoundError(f"shot {shot['shot']}: cannot read event {item!r} (use type@time description)")
        events.append({"type": match.group(1).lower(), "time": match.group(2) or shot["in"],
                       "description": match.group(3) or ""})
    return events


def build(shots: list[dict], markers: list[dict], rules: dict, fps, start_frame: int = 0,
          drop: bool = False, cut_sounds: str | None = None) -> tuple[list[dict], list[str]]:
    """Spotting rows sorted by frame, plus notes a supervising sound editor would raise."""
    types = rules.get("types", {})
    rows, notes, ranges, listed = [], [], [], set()

    def add(kind, frame, description, source, status="spotted"):
        rule = types.get(kind)
        if rule is None:
            notes.append(f"{kind!r} at frame {frame} is not in the rules file; decide what it sounds like")
            rule = {"category": "unassigned", "stem": "sfx", "priority": 2, "layers": []}
        shot = next((s for s, a, b in ranges if a <= frame < b), "")
        rows.append({
            "shot": shot, "frame": frame, "timecode": sdlib.frame_to_timecode(frame + start_frame, fps, drop),
            "type": kind, "category": rule.get("category", ""), "stem": rule.get("stem", "sfx"),
            "priority": int(rule.get("priority", 2)), "description": description,
            "layers": " + ".join(layer["role"] for layer in rule.get("layers", [])),
            "design_note": rule.get("note", ""), "source": source, "status": status,
        })

    for shot in shots:
        a, b = (sdlib.to_frame(shot[k], fps, start_frame, drop) for k in ("in", "out"))
        if b <= a:
            raise SoundError(f"shot {shot['shot']}: out must be after in (out is exclusive)")
        ranges.append((str(shot["shot"]), a, b))
    for shot in shots:
        for event in shot_events(shot):
            listed.add(str(shot["shot"]))
            frame = sdlib.to_frame(event["time"], fps, start_frame, drop)
            if not sdlib.to_frame(shot["in"], fps, start_frame) <= frame <= sdlib.to_frame(shot["out"], fps, start_frame):
                notes.append(f"{event['type']} at frame {frame} is outside shot {shot['shot']}; "
                             "event times count from the start of the programme, not of the shot")
            add(event["type"], frame, event["description"] or shot.get("description", ""), "shot list")
    for marker in markers:
        kind, description = split_name(marker.get("name", ""))
        extra = marker.get("notes", "")
        add(kind, sdlib.to_frame(marker["time"], fps, start_frame, drop),
            f"{description} {extra}".strip(), "marker")
    if cut_sounds:
        for shot, a, _ in sorted(ranges, key=lambda r: r[1])[1:]:
            if not any(abs(row["frame"] - a) <= 3 for row in rows):
                add(cut_sounds, a, f"cut into shot {shot}", "cut", "suggested")
    rows.sort(key=lambda r: (r["frame"], r["priority"], r["type"]))
    notes += review(rows, ranges, fps, listed)
    return rows, notes


def review(rows: list[dict], ranges, fps, listed=frozenset()) -> list[str]:
    notes = []
    window = sdlib.round_half_up(fps / 2)
    reported = -1
    for i, row in enumerate(rows):
        if row["priority"] != 1 or i <= reported:
            continue
        group = [r for r in rows[i:] if r["priority"] == 1 and r["frame"] - row["frame"] < window]
        if len(group) > 2:
            names = ", ".join(r["type"] for r in group)
            notes.append(f"{len(group)} foreground events within half a second at {row['timecode']} "
                         f"({names}); choose which one leads")
            reported = rows.index(group[-1])
    if ranges and not any(r["category"] == "background" for r in rows):
        notes.append("no background or room tone is spotted; decide whether silence between effects is intended")
    for shot, a, b in ranges:
        # an event listed under a shot may sync on its out frame, such as a riser into the next cut
        if shot not in listed and not any(a <= r["frame"] < b for r in rows):
            notes.append(f"shot {shot} has no spotted sound")
    return notes


def library_index(folder: Path) -> list[Path]:
    if not folder.is_dir():
        raise SoundError(f"library folder not found: {folder}")
    return sorted(p for p in folder.rglob("*") if p.suffix.lower() in (".wav", ".flac", ".ogg", ".aif", ".aiff"))


def cue_sheet(rows: list[dict], rules: dict, fps, frames: int, library: Path | None, sheet_dir: Path,
              start_timecode: str | None = None, drop: bool = False) -> tuple[dict, list[str]]:
    """Expand each row into its layers. Files named <type>_<role>[_take].wav are taken in turn."""
    files = library_index(library) if library else []
    used, missing, cues, counts, holes = {}, [], [], {}, []
    start_frame = sdlib.timecode_to_frame(start_timecode, fps) if start_timecode else 0
    for row in rows:
        rule = rules.get("types", {}).get(row["type"])
        if not rule:
            continue
        counts[row["type"]] = counts.get(row["type"], 0) + 1
        gap = int(rule.get("stop_down_frames", 0))
        if gap and row["frame"] >= gap:
            holes.append({"before": row["frame"], "frames": gap, "stems": rule.get("stop_down_stems", ["design"])})
        for layer in rule.get("layers", []):
            key = f"{row['type']}_{layer['role']}"
            matches = [p for p in files if p.stem == key or p.stem.startswith(key + "_")]
            if matches:
                take = matches[used.get(key, 0) % len(matches)]
                used[key] = used.get(key, 0) + 1
                name = Path(os.path.relpath(take, library)).as_posix()
            else:
                if library:
                    missing.append(key)
                name = f"{key}.wav"
            cue = {"id": f"{row['type']}{counts[row['type']]}_{layer['role']}", "file": name,
                   "stem": rule.get("stem", "sfx"), "at": row["frame"], "type": row["type"], "role": layer["role"]}
            for field in ("anchor", "offset_frames", "gain_db", "hpf_hz", "lpf_hz", "fade_in_ms",
                          "fade_out_ms", "pan", "reverb"):
                if field in layer:
                    cue[field] = layer[field]
            if layer.get("loop"):
                cue["loop_to"] = frames
            cues.append(cue)
    # A build that ends on a stop-down must end where the hole opens, or the hole cuts off its climax.
    for cue in cues:
        for hole in holes:
            if cue.get("anchor") == "end" and cue["at"] == hole["before"] and cue["stem"] in hole["stems"]:
                cue["offset_frames"] = cue.get("offset_frames", 0) - hole["frames"]
    sheet = {"title": "spotted cue sheet", "fps": str(fps), "drop_frame": drop, "duration": frames, "cues": cues}
    if holes:
        sheet["holes"] = holes
    if start_frame:
        sheet["start_timecode"] = start_timecode
    if library:
        sheet["library"] = Path(os.path.relpath(library, sheet_dir)).as_posix()
    return sheet, sorted(set(missing))


FIELDS = ("shot", "timecode", "frame", "type", "category", "stem", "priority", "description", "layers",
          "design_note", "source", "status")


def write_outputs(rows, notes, out: Path, fps, title: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with (out / "spotting.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    cell = lambda v: str(v).replace("|", "/")  # noqa: E731
    lines = [f"# Spotting sheet: {title}", "", f"Frame rate {float(fps):.3f}. {len(rows)} events.", "",
             "| Timecode | Shot | Type | Category | Pri | Description | Layers | Status |",
             "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append("| " + " | ".join(cell(r[k]) for k in
                     ("timecode", "shot", "type", "category", "priority", "description", "layers", "status")) + " |")
    if notes:
        lines += ["", "## Questions for the spotting session", ""] + [f"- {n}" for n in notes]
    (out / "spotting.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    sdlib.write_json(out / "spotting.json", {"title": title, "fps": str(fps), "events": rows, "notes": notes})


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Spotting sheet and cue sheet from a shot list or markers.")
    parser.add_argument("--input", required=True, action="append", help="shot list or marker file; repeatable")
    parser.add_argument("--fps", required=True, help="24, 25, 23.976, 29.97, 30000/1001 ...")
    parser.add_argument("--out", required=True, help="output folder")
    parser.add_argument("--rules", default=str(DEFAULT_RULES), help="rules JSON (default: bundled template)")
    parser.add_argument("--title", default="untitled")
    parser.add_argument("--start-timecode", help="timecode of the first programme frame, e.g. 01:00:00:00")
    parser.add_argument("--drop-frame", action="store_true")
    parser.add_argument("--suggest-cut-sounds", metavar="TYPE",
                        help="add an event of TYPE at every cut with nothing spotted near it")
    parser.add_argument("--duration", help="programme length (frames or seconds) for the cue sheet")
    parser.add_argument("--library", help="folder of effects named <type>_<role>[_take].wav")
    parser.add_argument("--cue-sheet", help="also write a cue sheet for mix_layers.py")
    args = parser.parse_args(argv)
    try:
        fps = sdlib.parse_fps(args.fps)
        start = sdlib.timecode_to_frame(args.start_timecode, fps) if args.start_timecode else 0
        if args.start_timecode:
            sdlib.check_separator(args.start_timecode, args.drop_frame)
        shots, markers = [], []
        for item in args.input:
            s, m = read_input(Path(item))
            shots += s
            markers += m
        if not shots and not markers:
            raise SoundError("no shots or markers found in the input")
        rules = sdlib.load_json(args.rules)
        rows, notes = build(shots, markers, rules, fps, start, args.drop_frame, args.suggest_cut_sounds)
        write_outputs(rows, notes, Path(args.out), fps, args.title)
        print(f"{len(rows)} events -> {Path(args.out) / 'spotting.md'}")
        for note in notes:
            print(f"note: {note}")
        if args.cue_sheet:
            if args.duration:
                frames = sdlib.to_frame(args.duration, fps, 0, args.drop_frame)
            elif shots:
                frames = max(sdlib.to_frame(s["out"], fps, start) for s in shots)
            else:
                raise SoundError("--duration is required with --cue-sheet when there is no shot list")
            target = Path(args.cue_sheet)
            sheet, missing = cue_sheet(rows, rules, fps, frames, Path(args.library) if args.library else None,
                                       target.resolve().parent, args.start_timecode, args.drop_frame)
            sdlib.write_json(target, sheet)
            print(f"{len(sheet['cues'])} cues -> {target}")
            bare = sorted({r["type"] for r in rows if not rules.get("types", {}).get(r["type"], {}).get("layers")})
            if bare:
                print("no cue written (type has no layers in the rules; add the cue by hand): " + ", ".join(bare))
            if missing:
                print("missing from the library: " + ", ".join(missing))
                return 1
    except SoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except (KeyError, TypeError, ValueError) as exc:
        print(f"error: missing or wrongly typed value in the input: {exc!r}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

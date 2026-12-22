#!/usr/bin/env python3
"""Sync arithmetic and verification.

    convert   one time as frame, timecode, seconds and sample
    place     where to start an effect file so that its sync point lands on a frame
    distance  acoustic travel time over a distance, in ms and frames
    judge     an audio offset against published tolerances (positive = sound early)
    verify    measure the offset of a delivered file against the stem that went into it

Examples:
    python sync_offset.py convert 00:00:02:12 --fps 23.976
    python sync_offset.py place impact.wav --at 00:00:04:00 --fps 25 --anchor transient
    python sync_offset.py verify out/sfx_stem.wav out/spot.mp4 --fps 25
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import os
import tempfile
from pathlib import Path

import mix_layers
import sdlib
from sdlib import SoundError

# Offsets in ms. Positive = sound ahead of picture (the sign convention of ITU-R BT.1359).
TOLERANCES = (
    ("EBU R37, one production stage", 5.0, -15.0),
    ("ITU-R BT.1359 detectability (mean)", 45.0, -125.0),
    ("ITU-R BT.1359 acceptability (mean)", 90.0, -185.0),
    ("EBU R37, end to end at emission", 40.0, -60.0),
)


def judge(offset_ms: float) -> list[tuple[str, float, float, bool]]:
    return [(name, early, late, late <= offset_ms <= early) for name, early, late in TOLERANCES]


def find_offset(reference, delivered, sr: int, max_ms: float = 500.0) -> tuple[int, float]:
    """Lag of `delivered` behind `reference` in samples (positive = late), and correlation 0..1."""
    np = sdlib.np_module()
    signal = sdlib.scipy_signal()
    ref = reference.mean(axis=1) if reference.ndim == 2 else reference
    got = delivered.mean(axis=1) if delivered.ndim == 2 else delivered
    if not np.any(ref) or not np.any(got):
        raise SoundError("cannot measure the offset of silence")
    corr = signal.correlate(got, ref, mode="full", method="fft")
    zero = len(ref) - 1
    reach = int(max_ms * sr / 1000)
    low, high = max(0, zero - reach), min(len(corr), zero + reach + 1)
    best = low + int(np.argmax(corr[low:high]))
    norm = float(np.sqrt(np.sum(ref ** 2) * np.sum(got ** 2)))
    return best - zero, float(corr[best]) / norm


def decode_with_ffmpeg(path: Path, sr: int, ffmpeg: str | None):
    """First audio stream as float stereo at sr, placed on the file's presentation timeline."""
    tool = ffmpeg or os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if not tool or not (Path(tool).is_file() or shutil.which(tool)):
        raise SoundError("ffmpeg not found: add it to PATH, set FFMPEG, or pass --ffmpeg")
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "decoded.wav"
        # aresample first_pts=0 pads or trims so that sample 0 is presentation time 0.
        done = subprocess.run(
            [tool, "-hide_banner", "-loglevel", "error", "-y", "-i", str(path), "-map", "0:a:0",
             "-af", f"aresample={sr}:first_pts=0", "-ac", "2", "-c:a", "pcm_f32le", str(out)],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        if done.returncode:
            raise SoundError(f"ffmpeg could not decode {path.name}: {done.stderr.strip()[-300:]}")
        return sdlib.read_audio(out, sr)


def _print_judgement(offset_ms: float) -> None:
    direction = "in sync" if offset_ms == 0 else "sound early" if offset_ms > 0 else "sound late"
    print(f"offset {offset_ms:+.3f} ms ({direction})")
    for name, early, late, ok in judge(offset_ms):
        print(f"  {'within ' if ok else 'OUTSIDE'} {name}: +{early:g} / {late:g} ms")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Sync arithmetic and verification for sound to picture.")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_time(p, drop=True):
        p.add_argument("--fps", required=True, help="24, 25, 23.976, 29.97, 30000/1001 ...")
        p.add_argument("--sr", type=int, default=sdlib.DEFAULT_SR, help="sample rate (default 48000)")
        if drop:
            p.add_argument("--drop-frame", action="store_true", help="print drop-frame timecode")

    p = sub.add_parser("convert", help="frame, timecode, seconds and sample for one time")
    p.add_argument("time", help="frame number, HH:MM:SS:FF, HH:MM:SS;FF or seconds like 2.5s")
    add_time(p)

    p = sub.add_parser("place", help="start position that puts an effect's sync point on a frame")
    p.add_argument("file")
    p.add_argument("--at", required=True, help="frame or timecode the sync point must hit")
    p.add_argument("--anchor", help="start, onset, transient, peak, end, or seconds into the file")
    p.add_argument("--offset-frames", type=int, default=0, help="negative places the sound early")
    add_time(p)

    p = sub.add_parser("distance", help="acoustic travel time")
    p.add_argument("metres", type=float)
    p.add_argument("--temperature", type=float, default=20.0, help="air temperature in C (default 20)")
    add_time(p, drop=False)

    p = sub.add_parser("judge", help="compare an offset with published tolerances")
    p.add_argument("--ms", type=float, required=True, help="positive = sound ahead of picture")

    p = sub.add_parser("verify", help="measure a delivered file against its source stem")
    p.add_argument("reference", help="the stem as mixed (WAV)")
    p.add_argument("delivered", help="the encoded or muxed result (needs ffmpeg)")
    p.add_argument("--ffmpeg", help="path to ffmpeg if it is not on PATH")
    p.add_argument("--max-ms", type=float, default=500.0, help="search range (default 500)")
    p.add_argument("--tolerance-samples", type=int, default=48, help="exit 1 beyond this (default 48 = 1 ms)")
    add_time(p, drop=False)
    return parser


def run(args) -> int:
    if args.command == "judge":
        _print_judgement(args.ms)
        return 0
    fps = sdlib.parse_fps(args.fps)
    if args.command == "convert":
        frame = sdlib.to_frame(args.time, fps)
        print(f"frame     {frame}")
        print(f"timecode  {sdlib.frame_to_timecode(frame, fps, args.drop_frame)}")
        print(f"seconds   {float(frame / fps):.6f}")
        print(f"sample    {sdlib.frame_to_sample(frame, fps, args.sr)} at {args.sr} Hz")
        print(f"one frame {float(1000 / fps):.3f} ms = {float(args.sr / fps):.2f} samples")
    elif args.command == "place":
        data = sdlib.read_audio(args.file, args.sr)
        anchor = args.anchor
        if anchor is not None and anchor not in sdlib.ANCHOR_MODES:
            try:
                anchor = float(anchor)
            except ValueError as exc:
                raise SoundError(f"--anchor must be seconds or one of {sdlib.ANCHOR_MODES}") from exc
        index, origin = sdlib.resolve_anchor(anchor, data, args.sr, args.file)
        frame = sdlib.to_frame(args.at, fps) + args.offset_frames
        start = sdlib.frame_to_sample(frame, fps, args.sr) - index
        print(f"anchor     {index} samples = {index * 1000 / args.sr:.3f} ms into the file ({origin})")
        print(f"start      sample {start} = {start / args.sr:.6f} s")
        if start < 0:
            print(f"warning    trim {-start} samples from the head: the effect begins before time zero")
        else:
            first = sdlib.sample_to_frame(start, fps, args.sr)
            into = start - sdlib.frame_to_sample(first, fps, args.sr)
            print(f"starts in  frame {first} ({sdlib.frame_to_timecode(first, fps, args.drop_frame)}) "
                  f"+ {into} samples")
            print(f"ffmpeg     adelay=delays={start}S:all=1")
    elif args.command == "distance":
        seconds = args.metres / mix_layers.speed_of_sound(args.temperature)
        print(f"speed of sound {mix_layers.speed_of_sound(args.temperature):.2f} m/s")
        print(f"travel time    {seconds * 1000:.2f} ms = {seconds * float(fps):.2f} frames")
        print(f"level vs 1 m   {mix_layers.distance_gain_db(args.metres):.1f} dB (free field)")
    elif args.command == "verify":
        reference = sdlib.read_audio(args.reference, args.sr)
        delivered = decode_with_ffmpeg(Path(args.delivered), args.sr, args.ffmpeg)
        lag, score = find_offset(reference, delivered, args.sr, args.max_ms)
        print(f"lag {lag:+d} samples ({lag * float(fps) / args.sr:+.3f} frames), correlation {score:.3f}")
        _print_judgement(-lag * 1000 / args.sr)
        if score < 0.5:
            print("error: correlation below 0.5; the two files do not appear to hold the same sound",
                  file=sys.stderr)
            return 1
        if abs(lag) > args.tolerance_samples:
            print(f"error: lag exceeds {args.tolerance_samples} samples", file=sys.stderr)
            return 1
    return 0


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except SoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except (KeyError, TypeError, ValueError) as exc:
        print(f"error: missing or wrongly typed value in the input: {exc!r}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

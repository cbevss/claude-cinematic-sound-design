#!/usr/bin/env python3
"""Generate the small set of placeholder effects the examples and tests place.

These are stand-ins for licensed or designed sounds, synthesised here so that the
repository ships no recordings. For synthesis as a craft, use procedural-sound-generation.

Example:
    python demo_sfx.py --out out/sfx --ledger out/ledger.json
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import licence_check
import sdlib
from mix_layers import butter_filter, fade
from sdlib import SoundError

SR = sdlib.DEFAULT_SR


def _noise(n: int, seed: int):
    np = sdlib.np_module()
    return np.random.Generator(np.random.PCG64(seed)).standard_normal((n, 1))


def _t(seconds: float):
    np = sdlib.np_module()
    return (np.arange(int(seconds * SR)) / SR)[:, None]


def _norm(data, peak_db: float):
    np = sdlib.np_module()
    return data * sdlib.db_to_gain(peak_db) / np.max(np.abs(data))


def click(seed: int):
    t = _t(0.030)
    np = sdlib.np_module()
    data = butter_filter(_noise(len(t), seed), SR, 2500, "highpass") * np.exp(-t / 0.004)
    return _norm(fade(data, SR, 0.2, 5), -3), {"hit_s": 0.0}


def body(seed: int):
    np = sdlib.np_module()
    t = _t(0.7)
    freq = 70 + 110 * np.exp(-t / 0.035)
    tone = np.sin(2 * math.pi * np.cumsum(freq, axis=0) / SR) * np.exp(-t / 0.13)
    debris = butter_filter(butter_filter(_noise(len(t), seed), SR, 250, "highpass"), SR, 3500, "lowpass")
    data = tone + 0.25 * debris * np.exp(-t / 0.08)
    return _norm(fade(data, SR, 0.3, 60), -3), {"hit_s": 0.0}


def sub(seed: int):
    np = sdlib.np_module()
    t = _t(1.4)
    freq = 34 + 30 * np.exp(-t / 0.2)
    data = np.sin(2 * math.pi * np.cumsum(freq, axis=0) / SR) * np.exp(-t / 0.35)
    return _norm(fade(data, SR, 4, 150), -3), {"hit_s": 0.0}


def whoosh(seed: int):
    np = sdlib.np_module()
    signal = sdlib.scipy_signal()
    duration, peak_at = 0.8, 0.5
    t = _t(duration)
    source = _noise(len(t), seed)
    # Crossfade fixed band-passes to sweep the centre frequency up to the pass and back down.
    centres = np.array([300.0, 600.0, 1200.0, 2400.0, 4800.0])
    position = 4.0 * np.exp(-((t[:, 0] - peak_at) / 0.22) ** 2)
    data = np.zeros_like(source)
    for i, centre in enumerate(centres):
        sos = signal.butter(2, [centre / 1.5, centre * 1.5], "bandpass", fs=SR, output="sos")
        weight = np.clip(1.0 - np.abs(position - i), 0.0, 1.0)[:, None]
        data += signal.sosfilt(sos, source, axis=0) * weight
    data *= np.exp(-((t - peak_at) / 0.13) ** 2)
    return _norm(fade(data, SR, 10, 60), -6), {"pass_s": peak_at}


def riser(seed: int):
    np = sdlib.np_module()
    t = _t(1.6)
    u = t / t[-1]
    freq = 180 * (8.0 ** u)
    tone = np.sin(2 * math.pi * np.cumsum(freq, axis=0) / SR)
    air = butter_filter(_noise(len(t), seed), SR, 1500, "highpass")
    data = (0.6 * tone + 0.5 * air) * u ** 2.5
    return _norm(fade(data, SR, 20, 4), -6), {"end_s": round(len(t) / SR, 6)}


def tick(seed: int):
    np = sdlib.np_module()
    t = _t(0.070)
    freq = 1900.0 if seed % 2 == 0 else 2100.0
    data = (np.sin(2 * math.pi * freq * t) + 0.3 * np.sin(2 * math.pi * 2.76 * freq * t)) * np.exp(-t / 0.012)
    return _norm(fade(data, SR, 0.5, 8), -9), {"hit_s": 0.0}


def roomtone(seed: int):
    np = sdlib.np_module()
    signal = sdlib.scipy_signal()
    n = int(4.0 * SR)
    channels = []
    for c in range(2):
        raw = signal.lfilter([1.0], [1.0, -0.98], _noise(n, seed + c), axis=0)
        channels.append(butter_filter(butter_filter(raw, SR, 60, "highpass"), SR, 4000, "lowpass"))
    data = np.concatenate(channels, axis=1)
    return _norm(data, -18), {"start_s": 0.0}


def drone(seed: int):
    """A dense mid-range pad: the thing that masks detail in a real mix."""
    np = sdlib.np_module()
    t = _t(4.0)
    data = sum(np.sin(2 * math.pi * f * t + i) for i, f in enumerate((110, 165, 220, 277, 330, 440, 554, 660)))
    hiss = butter_filter(butter_filter(_noise(len(t), seed), SR, 200, "highpass"), SR, 2500, "lowpass")
    return _norm(fade(data / 8 + 0.25 * hiss, SR, 100, 200), -9), {"start_s": 0.0}


# file name -> (generator, seed)
SOUNDS = {
    "impact_click": (click, 11), "impact_body": (body, 12), "impact_sub": (sub, 13),
    "whoosh_air_1": (whoosh, 21), "whoosh_air_2": (whoosh, 22), "riser_build": (riser, 31),
    "reveal_click": (click, 14), "reveal_body": (body, 15), "reveal_sub": (sub, 16),
    "ui_tick_1": (tick, 40), "ui_tick_2": (tick, 41), "ambience_bed": (roomtone, 51), "drone_pad": (drone, 61),
}


def generate(out: Path) -> list[Path]:
    paths = []
    for name, (make, seed) in SOUNDS.items():
        data, anchors = make(seed)
        path = out / f"{name}.wav"
        sdlib.write_wav(path, data, SR)
        sdlib.write_json(path.with_suffix(".sound.json"),
                         {"generator": f"demo_sfx.{make.__name__}", "seed": seed, "anchors": anchors})
        paths.append(path)
    return paths


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Generate placeholder effects for the examples.")
    parser.add_argument("--out", required=True, help="folder to write into")
    parser.add_argument("--ledger", help="also write a licence ledger for the generated files")
    args = parser.parse_args(argv)
    try:
        paths = generate(Path(args.out))
        if args.ledger:
            sdlib.write_json(args.ledger, {"sounds": [
                {"file": p.name, "licence": "original", "source": "synthesised by demo_sfx.py",
                 "sha256": licence_check.sha256(p)} for p in paths]})
    except SoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"wrote {len(paths)} effects to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

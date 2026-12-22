#!/usr/bin/env python3
"""Flag layers that are hidden by other layers in the same critical bands at the same time.

A screening model of simultaneous masking: short-time spectra are grouped into 1-Bark
bands, the other layers' energy is spread across bands with the Schroeder spreading
function, and a band of the target counts as audible only if it is within --smr dB of
that spread energy or above it. It ignores temporal (forward and backward) masking,
level dependence of the spread, absolute hearing threshold and the unmasking that
panning gives. Use it to find layers worth listening to, not to replace listening.

Examples:
    python masking.py --cues cues.json
    python masking.py --files impact.wav music.wav
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import mix_layers
import sdlib
from sdlib import SoundError

N_FFT = 2048
HOP = 512
BANDS = 24
MASKED_BELOW = 0.25
CLEAR_FROM = 0.60


def bark(freq_hz):
    """Critical-band rate (arctan approximation of the Bark scale)."""
    np = sdlib.np_module()
    f = np.asarray(freq_hz, dtype=float)
    return 13.0 * np.arctan(0.00076 * f) + 3.5 * np.arctan((f / 7500.0) ** 2)


def spreading_db(dz):
    """Schroeder spreading function; dz = maskee Bark minus masker Bark. About 0 dB at dz = 0."""
    np = sdlib.np_module()
    x = np.asarray(dz, dtype=float) + 0.474
    return 15.81 + 7.5 * x - 17.5 * np.sqrt(1.0 + x * x)


def band_edges_hz(sr: int):
    """Lower and upper frequency of each 1-Bark band, found by inverting bark() numerically."""
    np = sdlib.np_module()
    freqs = np.linspace(0.0, sr / 2, 48001)
    z = bark(freqs)
    return [(float(np.interp(b, z, freqs)), float(np.interp(b + 1, z, freqs))) for b in range(BANDS)]


def band_energy(data, sr: int):
    """(frames, bands) power. Stereo is summed by power, so panned content is not cancelled."""
    np = sdlib.np_module()
    signal = data if data.ndim == 2 else data[:, None]
    signal = np.concatenate([np.zeros((N_FFT // 2, signal.shape[1])), signal,
                             np.zeros((N_FFT, signal.shape[1]))])
    window = np.hanning(N_FFT)
    scale = 1.0 / np.sum(window ** 2)
    count = (len(signal) - N_FFT) // HOP + 1
    index = np.minimum(bark(np.fft.rfftfreq(N_FFT, 1.0 / sr)).astype(int), BANDS - 1)
    matrix = np.zeros((len(index), BANDS))
    matrix[np.arange(len(index)), index] = 1.0
    out = np.zeros((count, BANDS))
    for channel in range(signal.shape[1]):
        frames = np.lib.stride_tricks.sliding_window_view(signal[:, channel], N_FFT)[::HOP][:count]
        power = np.abs(np.fft.rfft(frames * window, axis=1)) ** 2 * scale * 2.0 / N_FFT
        out += power @ matrix
    return out


def spread_matrix():
    """M[maskee, masker] as a power ratio."""
    np = sdlib.np_module()
    z = np.arange(BANDS, dtype=float)
    return 10.0 ** (spreading_db(z[:, None] - z[None, :]) / 10.0)


# milliseconds analysed before and after the sync point
WINDOWS = {"hit": (50.0, 200.0), "pass": (100.0, 100.0), "end": (200.0, 0.0)}


def window_kind(anchor_from: str) -> str:
    if "end" in anchor_from:
        return "end"
    return "pass" if "peak" in anchor_from or "pass" in anchor_from else "hit"


def analyse(layers: dict, sr: int, anchors: dict | None = None, smr_db: float = 5.0,
            floor_db: float = -70.0) -> list[dict]:
    """Report how much of each layer stays audible against the sum of the others.

    anchors maps layer name to (sync sample, "hit" | "pass" | "end"); the verdict then uses the
    window around it (see WINDOWS), because that is the moment the layer exists to mark.
    Without an anchor the whole layer is used.
    """
    np = sdlib.np_module()
    if len(layers) < 2:
        raise SoundError("masking needs at least two layers")
    length = max(len(a) for a in layers.values())
    energies = {}
    for name, audio in layers.items():
        if audio.ndim == 1:
            audio = audio[:, None]
        padded = np.zeros((length, audio.shape[1]))
        padded[: len(audio)] = audio
        energies[name] = band_energy(padded, sr)
    spread = spread_matrix()
    excitation = {name: e @ spread.T for name, e in energies.items()}
    total = sum(excitation.values())
    floor = 10.0 ** (floor_db / 10.0)
    edges = band_edges_hz(sr)
    reports = []
    for name, target in energies.items():
        others = np.maximum(total - excitation[name], 0.0)
        audible = (target > floor) & (target > others * 10.0 ** (-smr_db / 10.0))
        present = target > floor
        frames = np.arange(len(target))
        if anchors and name in anchors:
            sample, kind = anchors[name]
            pre_ms, post_ms = WINDOWS[kind]
            centre = frames * HOP
            window = (centre >= sample - pre_ms * sr / 1000) & (centre <= sample + post_ms * sr / 1000)
        else:
            window = np.ones(len(target), dtype=bool)
        energy = float(np.sum(target[window] * present[window]))
        whole = float(np.sum(target * present))
        if whole <= 0.0:
            reports.append({"layer": name, "verdict": "silent", "audible_at_sync": 0.0,
                            "audible_overall": 0.0, "maskers": [], "masked_bands": []})
            continue
        at_sync = float(np.sum(target[window] * audible[window])) / energy if energy > 0 else 0.0
        lost = target * (present & ~audible) * window[:, None]
        verdict = "masked" if at_sync < MASKED_BELOW else "clear" if at_sync >= CLEAR_FROM else "partial"
        shares = {}
        for other, exc in excitation.items():
            if other != name:
                shares[other] = float(np.sum(lost * (exc / np.maximum(others, 1e-30))))
        lost_total = float(np.sum(lost))
        maskers = [{"layer": k, "share": round(v / lost_total, 2)}
                   for k, v in sorted(shares.items(), key=lambda kv: -kv[1])[:3] if lost_total > 0 and v > 0]
        per_band = lost.sum(axis=0)
        worst = [b for b in np.argsort(per_band)[::-1][:4] if lost_total > 0 and per_band[b] > 0.05 * lost_total]
        reports.append({
            "layer": name, "verdict": verdict, "audible_at_sync": round(at_sync, 3),
            "audible_overall": round(float(np.sum(target * audible)) / whole, 3), "maskers": maskers,
            "masked_bands": [{"low_hz": int(round(edges[b][0])), "high_hz": int(round(edges[b][1])),
                              "share": round(float(per_band[b] / lost_total), 2)} for b in sorted(worst)],
        })
    return reports


def suggestion(report: dict) -> str:
    if report["verdict"] in ("clear", "silent") or not report["maskers"]:
        return ""
    masker = report["maskers"][0]["layer"]
    bands = report["masked_bands"]
    where = f"{bands[0]['low_hz']}-{bands[-1]['high_hz']} Hz" if bands else "the shared bands"
    if report.get("masker_stem", "").startswith("ref_vo"):  # words win: never carve the voice for an effect
        first = f"keep '{masker}' as it is"
    else:
        first = f"clear {where} in '{masker}' (filter or lower it)"
    second = "raise or delete the bed" if report.get("bed") else "move one of the two by 2-6 frames"
    return f"{first}, {second}, or give '{report['layer']}' energy in a free band"


def analyse_sheet(sheet, smr_db: float = 5.0, **kwargs):
    """Every cue as a layer. Looped beds have no single sync moment, so they are judged whole."""
    stems, placement, layers = mix_layers.render(sheet, keep_layers=True)
    beds = {c["id"] for c in sheet.cues if "loop_to" in c}
    anchors = {r["id"]: (r["anchor_sample"], window_kind(r["anchor_from"])) for r in placement if r["id"] not in beds}
    reports = analyse(layers, sheet.sr, anchors, smr_db, **kwargs)
    stem_of = {r["id"]: r["stem"] for r in placement}
    for report in reports:
        report["bed"] = report["layer"] in beds
        if report["maskers"]:
            report["masker_stem"] = stem_of[report["maskers"][0]["layer"]]
    return reports


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Flag masking between layers by critical band.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--cues", help="cue sheet JSON; every cue is analysed as a layer")
    source.add_argument("--files", nargs="+", help="time-aligned audio files, for example stems")
    parser.add_argument("--smr", type=float, default=5.0,
                        help="dB below the spread masker energy at which a band is still audible (default 5)")
    parser.add_argument("--floor-db", type=float, default=-70.0, help="ignore band levels below this (dBFS)")
    parser.add_argument("--json", help="write the report to this file")
    parser.add_argument("--fail-on-masked", action="store_true", help="exit 1 if any layer is masked at sync")
    args = parser.parse_args(argv)
    try:
        if args.cues:
            reports = analyse_sheet(mix_layers.load_sheet(args.cues), args.smr, floor_db=args.floor_db)
        else:
            layers = {Path(f).stem: sdlib.read_audio(f) for f in args.files}
            if len(layers) != len(args.files):
                raise SoundError("file names must be unique")
            reports = analyse(layers, sdlib.DEFAULT_SR, None, args.smr, args.floor_db)
    except SoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except (KeyError, TypeError, ValueError) as exc:
        print(f"error: missing or wrongly typed value in the input: {exc!r}", file=sys.stderr)
        return 2
    print(f"{'layer':<22}{'verdict':<9}{'at sync':>8}{'overall':>9}  main masker")
    for r in reports:
        main_masker = f"{r['maskers'][0]['layer']} ({r['maskers'][0]['share']:.0%})" if r["maskers"] else "-"
        print(f"{r['layer']:<22}{r['verdict']:<9}{r['audible_at_sync']:>8.0%}{r['audible_overall']:>9.0%}  {main_masker}")
        if suggestion(r):
            print(f"    fix: {suggestion(r)}")
    if args.json:
        sdlib.write_json(args.json, {"smr_db": args.smr, "layers": reports})
    if args.fail_on_masked and any(r["verdict"] == "masked" for r in reports):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Place effects on picture at frame-accurate offsets and render stems.

The cue sheet (templates/cue-sheet.schema.json) says which frame each effect's sync
point must land on. Each cue is trimmed, filtered, placed in space, panned and summed
into its stem. Outputs: stem_<name>.wav, sfx_stem.wav (the sum) and placement.json.
Stems named ref_* (temp music, voice guide) are written but left out of sfx_stem.wav.

Example:
    python mix_layers.py cues.json --out out/mix
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import sdlib
from sdlib import SoundError

CUE_KEYS = {
    "id", "file", "stem", "at", "offset_frames", "offset_ms", "anchor", "gain_db", "pan", "trim_in_s",
    "trim_out_s", "fade_in_ms", "fade_out_ms", "hpf_hz", "lpf_hz", "reverb", "perspective", "loop_to",
    "loop_xfade_ms", "gain_points", "note", "type", "role",
}
SHEET_KEYS = {"$schema", "title", "fps", "drop_frame", "start_timecode", "sample_rate", "duration",
              "library", "stems_gain_db", "holes", "cues"}


# ---------------------------------------------------------------- acoustics

def speed_of_sound(temperature_c: float) -> float:
    """Ideal-gas speed of sound in dry air, m/s."""
    return 331.32 * math.sqrt(1.0 + temperature_c / 273.15)


def air_absorption_db_per_m(freq_hz: float, temperature_c: float = 20.0, humidity_pct: float = 50.0,
                            pressure_kpa: float = 101.325) -> float:
    """Atmospheric absorption coefficient after ISO 9613-1:1993."""
    t = temperature_c + 273.15
    t_ref = 293.15
    p_rel = pressure_kpa / 101.325
    p_sat_rel = 10.0 ** (-6.8346 * (273.16 / t) ** 1.261 + 4.6151)
    h = humidity_pct * p_sat_rel / p_rel
    f_o = p_rel * (24.0 + 4.04e4 * h * (0.02 + h) / (0.391 + h))
    f_n = p_rel * (t / t_ref) ** -0.5 * (9.0 + 280.0 * h * math.exp(-4.170 * ((t / t_ref) ** (-1 / 3) - 1.0)))
    f2 = freq_hz * freq_hz
    return 8.686 * f2 * (
        1.84e-11 / p_rel * (t / t_ref) ** 0.5
        + (t / t_ref) ** -2.5 * (
            0.01275 * math.exp(-2239.1 / t) / (f_o + f2 / f_o)
            + 0.1068 * math.exp(-3352.0 / t) / (f_n + f2 / f_n)
        )
    )


def distance_gain_db(distance_m: float, ref_m: float = 1.0) -> float:
    """Inverse distance law for a point source in free field: -6 dB per doubling."""
    if distance_m <= 0 or ref_m <= 0:
        raise SoundError("distances must be positive")
    return 20.0 * math.log10(ref_m / distance_m)


def air_filter(data, sr: int, distance_m: float, temperature_c: float, humidity_pct: float):
    """Linear-phase FIR that applies ISO 9613-1 absorption over distance_m, latency removed."""
    np = sdlib.np_module()
    signal = sdlib.scipy_signal()
    taps = 511
    freqs = np.linspace(0.0, sr / 2, 256)
    loss = np.array([air_absorption_db_per_m(float(f), temperature_c, humidity_pct) for f in freqs]) * distance_m
    fir = signal.firwin2(taps, freqs, 10.0 ** (-loss / 20.0), fs=sr)
    padded = np.concatenate([data, np.zeros((taps // 2, data.shape[1]))])
    return signal.lfilter(fir, [1.0], padded, axis=0)[taps // 2:]


# ---------------------------------------------------------------- processing

def butter_filter(data, sr: int, cutoff_hz: float, kind: str, order: int = 4):
    """Causal (minimum-phase) Butterworth, so nothing is smeared ahead of a transient."""
    signal = sdlib.scipy_signal()
    if not 5.0 <= cutoff_hz <= 0.45 * sr:
        raise SoundError(f"filter cutoff {cutoff_hz} Hz is outside 5..{int(0.45 * sr)} Hz")
    sos = signal.butter(order, cutoff_hz, kind, fs=sr, output="sos")
    return signal.sosfilt(sos, data, axis=0)


def pan_stereo(data, pan: float):
    """Mono: constant-power pan (-3 dB each side at centre). Stereo: balance."""
    np = sdlib.np_module()
    if not -1.0 <= pan <= 1.0:
        raise SoundError(f"pan {pan} is outside -1..1")
    if data.shape[1] == 1:
        theta = (pan + 1.0) * math.pi / 4.0
        return np.concatenate([data * math.cos(theta), data * math.sin(theta)], axis=1)
    out = data.copy()
    out[:, 0] *= math.cos(max(pan, 0.0) * math.pi / 2.0)
    out[:, 1] *= math.cos(max(-pan, 0.0) * math.pi / 2.0)
    return out


def reverb_ir(sr: int, rt60_s: float, predelay_ms: float, hpf_hz: float, lpf_hz: float, seed: int):
    """Stereo decaying-noise impulse response, unit energy per channel, after the predelay."""
    np = sdlib.np_module()
    if not 0.05 <= rt60_s <= 10.0:
        raise SoundError("reverb rt60_s must be 0.05..10")
    n = int(rt60_s * sr)
    rng = np.random.Generator(np.random.PCG64(seed))
    noise = rng.standard_normal((n, 2))
    noise *= np.exp(-6.907755 * np.arange(n) / (rt60_s * sr))[:, None]  # -60 dB at rt60
    noise = butter_filter(noise, sr, hpf_hz, "highpass", 2)
    noise = butter_filter(noise, sr, lpf_hz, "lowpass", 2)
    noise /= np.sqrt(np.sum(noise ** 2, axis=0, keepdims=True))
    return np.concatenate([np.zeros((int(predelay_ms / 1000.0 * sr), 2)), noise])


def apply_reverb(data, sr: int, spec: dict):
    np = sdlib.np_module()
    signal = sdlib.scipy_signal()
    ir = reverb_ir(sr, float(spec.get("rt60_s", 0.8)), float(spec.get("predelay_ms", 15)),
                   float(spec.get("hpf_hz", 250)), float(spec.get("lpf_hz", 9000)), int(spec.get("seed", 1)))
    send = data if data.shape[1] == 2 else np.repeat(data, 2, axis=1) * math.sqrt(0.5)
    wet = np.stack([signal.fftconvolve(send[:, c], ir[:, c]) for c in (0, 1)], axis=1)
    wet *= sdlib.db_to_gain(float(spec.get("wet_db", -12)))
    wet[: len(send)] += send * sdlib.db_to_gain(float(spec.get("dry_db", 0)))
    return wet


def fade(data, sr: int, in_ms: float, out_ms: float):
    np = sdlib.np_module()
    out = data.copy()
    for ms, head in ((in_ms, True), (out_ms, False)):
        n = min(len(out), int(round(ms / 1000.0 * sr)))
        if n:
            ramp = np.sin(np.linspace(0.0, math.pi / 2, n))[:, None]
            if head:
                out[:n] *= ramp
            else:
                out[-n:] *= ramp[::-1]
    return out


def loop_to_length(data, length: int, xfade: int):
    """Repeat a bed with equal-power crossfades until it is `length` samples long."""
    np = sdlib.np_module()
    if len(data) >= length:
        return data[:length].copy()
    xfade = max(1, min(xfade, len(data) // 2))
    angle = np.linspace(0.0, math.pi / 2, xfade)[:, None]
    out = data.copy()
    while len(out) < length:
        joined = out[-xfade:] * np.cos(angle) + data[:xfade] * np.sin(angle)
        out = np.concatenate([out[:-xfade], joined, data[xfade:]])
    return out[:length]


# ---------------------------------------------------------------- sheet

class Sheet:
    def __init__(self, data: dict, base: Path):
        unknown = set(data) - SHEET_KEYS
        if unknown:
            raise SoundError(f"unknown cue sheet keys: {sorted(unknown)}")
        for key in ("fps", "duration", "cues"):
            if key not in data:
                raise SoundError(f"cue sheet needs '{key}'")
        self.base = base
        self.title = data.get("title", "")
        self.fps = sdlib.parse_fps(data["fps"])
        self.drop = bool(data.get("drop_frame", False))
        self.sr = int(data.get("sample_rate", sdlib.DEFAULT_SR))
        start = data.get("start_timecode")
        if start:
            sdlib.check_separator(start, self.drop)
        self.start_frame = sdlib.timecode_to_frame(start, self.fps) if start else 0
        duration = data["duration"]
        if isinstance(duration, str) and sdlib.TC_RE.fullmatch(duration):
            sdlib.check_separator(duration, self.drop)
            self.frames = sdlib.timecode_to_frame(duration, self.fps)  # a length, not a position
        else:
            self.frames = sdlib.to_frame(duration, self.fps)
        if self.frames <= 0:
            raise SoundError("duration must be at least one frame")
        self.length = sdlib.frame_to_sample(self.frames, self.fps, self.sr)
        self.library = base / data.get("library", ".")
        self.stems_gain = data.get("stems_gain_db", {})
        self.holes = data.get("holes", [])
        self.cues = data["cues"]
        seen = set()
        for number, cue in enumerate(self.cues, 1):
            bad = set(cue) - CUE_KEYS
            if bad:
                raise SoundError(f"cue {number}: unknown keys {sorted(bad)}")
            for key in ("id", "file", "at"):
                if key not in cue:
                    raise SoundError(f"cue {number}: missing '{key}'")
            if cue["id"] in seen:
                raise SoundError(f"duplicate cue id {cue['id']!r}")
            seen.add(cue["id"])

    def frame(self, value) -> int:
        return sdlib.to_frame(value, self.fps, self.start_frame, self.drop)


def load_sheet(path) -> Sheet:
    path = Path(path)
    return Sheet(sdlib.load_json(path), path.resolve().parent)


def render_cue(sheet: Sheet, cue: dict):
    """Render one cue to a full-length stereo array. Returns (array, placement record)."""
    np = sdlib.np_module()
    sr = sheet.sr
    path = sheet.library / cue["file"]
    data = sdlib.read_audio(path, sr)
    head = int(round(float(cue.get("trim_in_s", 0.0)) * sr))
    tail = int(round(float(cue["trim_out_s"]) * sr)) if "trim_out_s" in cue else len(data)
    if not 0 <= head < tail:
        raise SoundError(f"cue {cue['id']}: trim_in_s/trim_out_s leave no audio")
    anchor, origin = sdlib.resolve_anchor(cue.get("anchor"), data, sr, path)
    data = data[head:tail]
    if origin in sdlib.ANCHOR_MODES:  # detected inside the part that is used, not elsewhere in the recording
        anchor = sdlib.find_anchor(data, sr, origin)
    else:  # seconds and sidecar anchors count from the start of the source file
        anchor -= head
        if not 0 <= anchor <= len(data):
            raise SoundError(f"cue {cue['id']}: the anchor ({origin}) lies outside trim_in_s/trim_out_s")

    if "loop_to" in cue:
        wanted = (sdlib.frame_to_sample(sheet.frame(cue["loop_to"]), sheet.fps, sr)
                  - sdlib.frame_to_sample(sheet.frame(cue["at"]), sheet.fps, sr))
        if wanted <= 0:
            raise SoundError(f"cue {cue['id']}: loop_to must be after 'at'")
        data = loop_to_length(data, wanted + max(anchor, 0), int(float(cue.get("loop_xfade_ms", 250)) * sr / 1000))

    if "hpf_hz" in cue:
        data = butter_filter(data, sr, float(cue["hpf_hz"]), "highpass")
    if "lpf_hz" in cue:
        data = butter_filter(data, sr, float(cue["lpf_hz"]), "lowpass")

    gain_db = float(cue.get("gain_db", 0.0))
    delay = 0
    persp = cue.get("perspective")
    if persp:
        distance, ref = float(persp["distance_m"]), float(persp.get("ref_m", 1.0))
        temp, humidity = float(persp.get("temperature_c", 20.0)), float(persp.get("humidity_pct", 50.0))
        gain_db += distance_gain_db(distance, ref)
        if persp.get("air", True) and distance > ref:
            data = air_filter(data, sr, distance - ref, temp, humidity)
        if persp.get("delay", False):
            delay = int(round(distance / speed_of_sound(temp) * sr))

    data = fade(data, sr, float(cue.get("fade_in_ms", 0.0)), float(cue.get("fade_out_ms", 5.0)))
    data = data * sdlib.db_to_gain(gain_db)
    data = pan_stereo(data, float(cue.get("pan", 0.0)))
    if cue.get("reverb"):
        data = apply_reverb(data, sr, cue["reverb"])

    frame = sheet.frame(cue["at"])
    target = sdlib.frame_to_sample(frame + int(cue.get("offset_frames", 0)), sheet.fps, sr)
    target += int(round(float(cue.get("offset_ms", 0.0)) * sr / 1000.0))
    start = target - anchor + delay

    record = {
        "id": cue["id"], "stem": cue.get("stem", "sfx"), "file": cue["file"], "frame": frame,
        "timecode": sdlib.frame_to_timecode(frame + sheet.start_frame, sheet.fps, sheet.drop),
        "anchor_from": origin, "anchor_in_source_samples": anchor + head,
        "anchor_sample": target + delay, "start_sample": start,
        "offset_from_frame_ms": round((target + delay - sdlib.frame_to_sample(frame, sheet.fps, sr)) * 1000 / sr, 3),
        "gain_db": round(gain_db, 2), "warnings": [],
    }
    full = np.zeros((sheet.length, 2))
    first = max(0, start)
    cut = first - start
    if cut > 0:
        record["warnings"].append(f"head clipped by {cut * 1000 / sr:.1f} ms: effect starts before programme start")
    count = min(len(data) - cut, sheet.length - first)
    if count <= 0:
        record["warnings"].append("entirely outside the programme; nothing placed")
        return full, record
    piece = data[cut:cut + count]
    if cut + count < len(data):
        lost = data[cut + count:]
        if np.max(np.abs(lost)) > sdlib.db_to_gain(-60):
            record["warnings"].append("tail cut at programme end; faded over 10 ms")
        piece = fade(piece, sr, 0.0, 10.0)
    full[first:first + count] = piece
    if "gain_points" in cue:
        points = sorted((sdlib.frame_to_sample(sheet.frame(t), sheet.fps, sr), float(db))
                        for t, db in cue["gain_points"])
        curve = np.interp(np.arange(sheet.length), [p[0] for p in points], [p[1] for p in points])
        full *= (10.0 ** (curve / 20.0))[:, None]
    return full, record


def hole_envelope(sheet: Sheet, hole: dict):
    """Gain curve for a stop-down: silence for `frames` frames ending on the frame `before`."""
    np = sdlib.np_module()
    sr = sheet.sr
    end_frame = sheet.frame(hole["before"])
    frames = int(hole.get("frames", 3))
    if frames < 1 or end_frame - frames < 0:
        raise SoundError("hole needs frames >= 1 that fit after programme start")
    start = sdlib.frame_to_sample(end_frame - frames, sheet.fps, sr)
    end = sdlib.frame_to_sample(end_frame, sheet.fps, sr)
    ramp = max(1, int(float(hole.get("fade_ms", 8.0)) * sr / 1000))
    floor = sdlib.db_to_gain(float(hole.get("floor_db", -90)))
    env = np.ones(sheet.length)
    down = max(0, start - ramp)
    env[down:start] = np.linspace(1.0, floor, start - down)
    env[start:end] = floor
    back = min(48, end - start)  # 1 ms return before the frame: a bed does not click, the hit is untouched
    env[end - back:end] = np.linspace(floor, 1.0, back)
    return env[:, None]


def render(sheet: Sheet, keep_layers: bool = False):
    """Render every cue. Returns (stems dict, placement list, layers dict)."""
    np = sdlib.np_module()
    stems, placement, layers = {}, [], {}
    for cue in sheet.cues:
        audio, record = render_cue(sheet, cue)
        audio *= sdlib.db_to_gain(float(sheet.stems_gain.get(record["stem"], 0.0)))
        for hole in sheet.holes:
            stems_hit = hole.get("stems")
            applies = not is_reference(record["stem"]) if stems_hit is None else record["stem"] in stems_hit
            if applies and cue["id"] not in hole.get("except", []):
                audio *= hole_envelope(sheet, hole)
                before = sheet.frame(hole["before"])
                opens = sdlib.frame_to_sample(before - int(hole.get("frames", 3)), sheet.fps, sheet.sr)
                if "end" in record["anchor_from"] and (
                        opens < record["anchor_sample"] <= sdlib.frame_to_sample(before, sheet.fps, sheet.sr)):
                    record["warnings"].append("the hole cuts off the last frames of this build; "
                                              "use offset_frames so that it ends where the hole opens")
        stems.setdefault(record["stem"], np.zeros((sheet.length, 2)))
        stems[record["stem"]] += audio
        placement.append(record)
        if keep_layers:
            layers[cue["id"]] = audio
    return stems, placement, layers


def is_reference(stem: str) -> bool:
    """Stems named ref_* (music, voice guide) are heard by the masking check but never delivered as effects."""
    return stem.startswith("ref_")


def mix(sheet: Sheet, out_dir: Path, ceiling_db: float = -1.0, trim: bool = True) -> dict:
    np = sdlib.np_module()
    stems, placement, _ = render(sheet)
    total = sum((s for n, s in stems.items() if not is_reference(n)), np.zeros((sheet.length, 2)))
    peak = sdlib.true_peak_db(total)
    worst = max([peak] + [sdlib.true_peak_db(s) for n, s in stems.items() if not is_reference(n)])
    trim_db = 0.0
    if worst > ceiling_db:
        if not trim:
            raise SoundError(f"peak estimate {worst:.2f} dBTP exceeds {ceiling_db} dBTP; lower cue gains")
        trim_db = math.floor((ceiling_db - worst) * 100) / 100
    factor = sdlib.db_to_gain(trim_db)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, data in sorted(stems.items()):
        sdlib.write_wav(out_dir / f"stem_{name}.wav", data * (1.0 if is_reference(name) else factor), sheet.sr)
    sdlib.write_wav(out_dir / "sfx_stem.wav", total * factor, sheet.sr)
    report = {
        "title": sheet.title, "fps": str(sheet.fps), "drop_frame": sheet.drop, "sample_rate": sheet.sr,
        "frames": sheet.frames, "samples": sheet.length, "stems": sorted(stems),
        "trim_applied_db": trim_db, "true_peak_estimate_dbtp": round(peak + trim_db, 2), "cues": placement,
    }
    sdlib.write_json(out_dir / "placement.json", report)
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Place effects at frame-accurate offsets and render stems.")
    parser.add_argument("cue_sheet", help="cue sheet JSON (see templates/cue-sheet.schema.json)")
    parser.add_argument("--out", required=True, help="output folder for stems and placement.json")
    parser.add_argument("--ceiling-db", type=float, default=-1.0, help="true-peak ceiling in dBTP (default -1)")
    parser.add_argument("--no-trim", action="store_true", help="fail instead of trimming all stems to the ceiling")
    args = parser.parse_args(argv)
    try:
        report = mix(load_sheet(args.cue_sheet), Path(args.out), args.ceiling_db, not args.no_trim)
    except SoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except (KeyError, TypeError, ValueError) as exc:
        print(f"error: missing or wrongly typed value in the input: {exc!r}", file=sys.stderr)
        return 2
    print(f"{len(report['cues'])} cues, stems: {', '.join(report['stems'])}")
    print(f"{'cue':<18}{'stem':<11}{'timecode':<13}{'anchor sample':>14}{'vs frame ms':>13}  anchor")
    for cue in report["cues"]:
        print(f"{cue['id']:<18}{cue['stem']:<11}{cue['timecode']:<13}{cue['anchor_sample']:>14}"
              f"{cue['offset_from_frame_ms']:>13.2f}  {cue['anchor_from']}")
        for warning in cue["warnings"]:
            print(f"  warning: {warning}")
    print(f"true-peak estimate {report['true_peak_estimate_dbtp']} dBTP, "
          f"static trim applied {report['trim_applied_db']} dB")
    return 0


if __name__ == "__main__":
    sys.exit(main())

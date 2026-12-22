"""Shared logic for the sound design scripts: timebases, audio files and small DSP helpers.

Time is exact: frame rates are Fractions, and a frame is converted to a sample index
with integer arithmetic, so no rounding error accumulates along a timeline.
"""
from __future__ import annotations

import json
import math
import re
from fractions import Fraction
from pathlib import Path

DEFAULT_SR = 48000

# Decimal names that mean an NTSC rate (nominal * 1000/1001).
_NTSC = {"23.976": 24, "23.98": 24, "29.97": 30, "47.952": 48, "59.94": 60, "119.88": 120}


class SoundError(Exception):
    """A problem the user can fix; the message says how."""


def np_module():
    try:
        import numpy
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise SoundError("NumPy is required: python -m pip install numpy scipy soundfile") from exc
    return numpy


def scipy_signal():
    try:
        from scipy import signal
    except ImportError as exc:  # pragma: no cover
        raise SoundError("SciPy is required: python -m pip install numpy scipy soundfile") from exc
    return signal


def soundfile_module():
    try:
        import soundfile
    except ImportError as exc:  # pragma: no cover
        raise SoundError("soundfile is required: python -m pip install soundfile") from exc
    return soundfile


# ---------------------------------------------------------------- timebase

def parse_fps(value) -> Fraction:
    """'24', 25, '23.976', '30000/1001' -> Fraction of frames per second."""
    text = str(value).strip()
    try:
        if text in _NTSC:
            rate = Fraction(_NTSC[text] * 1000, 1001)
        elif "/" in text:
            rate = Fraction(text)
        else:
            number = Fraction(text)
            if number.denominator != 1:
                raise SoundError(f"frame rate {text!r} is ambiguous; write it as a ratio such as 30000/1001")
            rate = number
    except (ValueError, ZeroDivisionError) as exc:
        raise SoundError(f"cannot read frame rate {value!r}") from exc
    if not 1 <= rate <= 1000:
        raise SoundError(f"frame rate {value!r} is outside 1..1000")
    return rate


def nominal_fps(fps: Fraction) -> int:
    """The counting rate used in timecode: 30 for 30000/1001."""
    return int(math.floor(fps + Fraction(1, 2)))


def _drop_count(fps: Fraction) -> int:
    nominal = nominal_fps(fps)
    if fps.denominator != 1001 or nominal % 30:
        raise SoundError("drop-frame timecode exists only for 30000/1001 and 60000/1001")
    return nominal // 15  # 2 labels at 29.97, 4 at 59.94


TC_RE = re.compile(r"(\d{1,2}):(\d{2}):(\d{2})([:;])(\d{2,3})")


def timecode_to_frame(tc: str, fps: Fraction) -> int:
    """HH:MM:SS:FF (non-drop) or HH:MM:SS;FF (drop-frame) to a frame count from zero."""
    match = TC_RE.fullmatch(tc.strip())
    if not match:
        raise SoundError(f"not a timecode: {tc!r} (use HH:MM:SS:FF, or ;FF for drop-frame)")
    hours, minutes, seconds, sep, frames = match.groups()
    h, m, s, f = int(hours), int(minutes), int(seconds), int(frames)
    nominal = nominal_fps(fps)
    if m > 59 or s > 59 or f >= nominal:
        raise SoundError(f"timecode {tc!r} is out of range for {nominal} fps counting")
    number = ((h * 60 + m) * 60 + s) * nominal + f
    if sep == ";":
        drop = _drop_count(fps)
        if s == 0 and f < drop and m % 10:
            raise SoundError(f"timecode {tc!r} does not exist in drop-frame counting")
        total_minutes = h * 60 + m
        number -= drop * (total_minutes - total_minutes // 10)
    return number


def frame_to_timecode(frame: int, fps: Fraction, drop: bool = False) -> str:
    if frame < 0:
        raise SoundError("negative frame has no timecode")
    nominal = nominal_fps(fps)
    sep = ":"
    if drop:
        count = _drop_count(fps)
        per_minute = nominal * 60 - count
        per_ten = per_minute * 10 + count
        tens, rest = divmod(frame, per_ten)
        frame += count * 9 * tens
        if rest >= nominal * 60:
            frame += count * (1 + (rest - nominal * 60) // per_minute)
        sep = ";"
    seconds, f = divmod(frame, nominal)
    minutes, s = divmod(seconds, 60)
    h, m = divmod(minutes, 60)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{f:02d}"


def round_half_up(value: Fraction) -> int:
    return math.floor(value + Fraction(1, 2))


def frame_to_sample(frame, fps: Fraction, sr: int = DEFAULT_SR) -> int:
    """Sample index nearest to the start of a frame."""
    return round_half_up(Fraction(frame) * sr / fps)


def sample_to_frame(sample: int, fps: Fraction, sr: int = DEFAULT_SR) -> int:
    """The frame on screen when this sample plays (inverse of frame_to_sample)."""
    frame = math.floor(Fraction(sample) * fps / sr)
    while frame_to_sample(frame + 1, fps, sr) <= sample:
        frame += 1
    return frame


def check_separator(tc: str, drop: bool | None) -> None:
    """Refuse a timecode whose separator disagrees with the declared counting: the error is 108 frames an hour."""
    if drop is True and ";" not in tc:
        raise SoundError(f"timecode {tc!r} uses ':' but the timeline is drop-frame; write HH:MM:SS;FF")
    if drop is False and ";" in tc:
        raise SoundError(f"timecode {tc!r} is drop-frame but the timeline is not declared so; "
                         "set drop_frame (or --drop-frame)")


def to_frame(value, fps: Fraction, start_frame: int = 0, drop: bool | None = None) -> int:
    """A time from a cue sheet as a frame number on the programme timeline.

    int            frame number counted from the start of the programme
    'HH:MM:SS:FF'  timecode; start_frame (the programme's first timecode) is subtracted
    '2.5s'         seconds from the start of the programme, rounded to the nearest frame

    drop declares the counting; True or False rejects timecodes written the other way, None accepts both.
    """
    if isinstance(value, bool) or isinstance(value, float):
        raise SoundError(f"time {value!r}: use an integer frame, a timecode string or seconds as '2.5s'")
    if isinstance(value, int):
        frame = value
    else:
        text = str(value).strip()
        if TC_RE.fullmatch(text):
            check_separator(text, drop)
            frame = timecode_to_frame(text, fps) - start_frame
        elif re.fullmatch(r"-?\d+(\.\d+)?s", text):
            frame = round_half_up(Fraction(text[:-1]) * fps)
        elif re.fullmatch(r"-?\d+", text):
            frame = int(text)
        else:
            raise SoundError(f"cannot read time {value!r}: use frame, HH:MM:SS:FF or seconds such as '2.5s'")
    if frame < 0:
        raise SoundError(f"time {value!r} is before the start of the programme")
    return frame


# ---------------------------------------------------------------- files

def load_json(path) -> dict:
    path = Path(path)
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise SoundError(f"file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SoundError(f"{path.name}: invalid JSON at line {exc.lineno}: {exc.msg}") from exc


def write_json(path, data) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def read_audio(path, sr: int = DEFAULT_SR):
    """Read an audio file as float64 (samples, channels) at the project rate."""
    np = np_module()
    sf = soundfile_module()
    path = Path(path)
    if not path.is_file():
        raise SoundError(f"audio file not found: {path}")
    try:
        data, file_sr = sf.read(path, dtype="float64", always_2d=True)
    except RuntimeError as exc:
        raise SoundError(f"cannot decode {path.name}: convert it to WAV first ({exc})") from exc
    if len(data) == 0:
        raise SoundError(f"{path.name} contains no samples")
    if data.shape[1] > 2:
        raise SoundError(f"{path.name} has {data.shape[1]} channels; provide mono or stereo")
    if file_sr != sr:
        common = math.gcd(sr, file_sr)
        data = scipy_signal().resample_poly(data, sr // common, file_sr // common, axis=0)
    return np.asarray(data)


def write_wav(path, data, sr: int = DEFAULT_SR, subtype: str = "PCM_24") -> None:
    sf = soundfile_module()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, data, sr, subtype=subtype)


# ---------------------------------------------------------------- DSP

def db_to_gain(db: float) -> float:
    return 10.0 ** (db / 20.0)


def gain_to_db(gain: float) -> float:
    return 20.0 * math.log10(max(gain, 1e-12))


def true_peak_db(data) -> float:
    """Peak of a 4x oversampled copy: an estimate of true peak, not a certified BS.1770 meter."""
    np = np_module()
    if not len(data):
        return -240.0
    up = scipy_signal().resample_poly(data, 4, 1, axis=0)
    return gain_to_db(float(np.max(np.abs(up))))


def find_anchor(data, sr: int, mode: str) -> int:
    """Sample index of the sync point inside an effect.

    start      first sample of the file
    onset      first sample within 40 dB of the peak (slow or soft beginnings)
    transient  first sample within 12 dB of the peak (hits, clicks, contacts)
    peak       centre of the loudest 20 ms (passes, whooshes)
    end        last sample within 40 dB of the peak (risers, reverses, suck-backs)
    """
    np = np_module()
    mono = np.abs(data if data.ndim == 1 else np.max(np.abs(data), axis=1))
    top = float(mono.max()) if len(mono) else 0.0
    if mode == "start":
        return 0
    if top <= 0.0:
        raise SoundError("cannot find an anchor in a silent file")
    if mode == "onset":
        return int(np.argmax(mono >= top * 0.01))
    if mode == "transient":
        return int(np.argmax(mono >= top * db_to_gain(-12)))
    if mode == "end":
        return int(len(mono) - 1 - np.argmax(mono[::-1] >= top * 0.01))
    if mode == "peak":
        width = max(1, int(0.020 * sr))
        power = np.concatenate([[0.0], np.cumsum(mono ** 2)])
        if len(mono) <= width:
            return len(mono) // 2
        windows = power[width:] - power[:-width]
        return int(np.argmax(windows)) + width // 2
    raise SoundError(f"unknown anchor mode {mode!r}")


ANCHOR_MODES = ("start", "onset", "transient", "peak", "end")
SIDECAR_KEYS = {"hit_s": "transient", "pass_s": "peak", "end_s": "end", "start_s": "start"}


def resolve_anchor(anchor, data, sr: int, path=None) -> tuple[int, str]:
    """Turn a cue's anchor (mode name, seconds or nothing) into a sample index and its origin.

    With no anchor given, a <name>.sound.json sidecar (as written by procedural-sound-generation)
    is used when present, otherwise 'transient'.
    """
    if anchor is None:
        if path is not None:
            side = Path(path).with_suffix(".sound.json")
            if side.is_file():
                anchors = load_json(side).get("anchors", {})
                for key in SIDECAR_KEYS:
                    if key in anchors:
                        return int(round(float(anchors[key]) * sr)), f"sidecar {key}"
        anchor = "transient"
    if isinstance(anchor, (int, float)) and not isinstance(anchor, bool):
        index = int(round(float(anchor) * sr))
        if not 0 <= index <= len(data):
            raise SoundError(f"anchor {anchor} s is outside the file")
        return index, "seconds"
    return find_anchor(data, sr, str(anchor)), str(anchor)

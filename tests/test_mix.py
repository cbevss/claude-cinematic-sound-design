import json
import math

import numpy as np
import pytest

import mix_layers
import sdlib
from sdlib import SoundError

SR = 48000


def impulse(path, offset=100, level=0.5, length=4800):
    data = np.zeros(length)
    data[offset] = level
    sdlib.write_wav(path, data, SR)
    return path.name


def sheet(tmp_path, cues, fps="23.976", duration=120, **extra):
    return mix_layers.Sheet({"fps": fps, "duration": duration, "cues": cues, **extra}, tmp_path)


@pytest.mark.parametrize("fps,frame,sample", [("23.976", 48, 96096), ("29.97", 231, 369970), ("25", 74, 142080)])
def test_anchor_lands_on_exact_sample(tmp_path, fps, frame, sample):
    name = impulse(tmp_path / "i.wav")
    s = sheet(tmp_path, [{"id": "a", "file": name, "at": frame, "anchor": "transient", "fade_out_ms": 0}],
              fps=fps, duration=300)
    stems, placement, _ = mix_layers.render(s)
    assert int(np.argmax(np.abs(stems["sfx"][:, 0]))) == sample == placement[0]["anchor_sample"]
    assert placement[0]["offset_from_frame_ms"] == 0


def test_offsets_and_head_clip(tmp_path):
    name = impulse(tmp_path / "i.wav", offset=2000)
    s = sheet(tmp_path, [{"id": "a", "file": name, "at": 10, "offset_frames": -2, "offset_ms": 1.0,
                          "anchor": "transient"},
                         {"id": "b", "file": name, "at": 0, "anchor": "transient"}], fps="25")
    _, placement, _ = mix_layers.render(s)
    assert placement[0]["anchor_sample"] == 8 * 1920 + 48
    assert "head clipped" in placement[1]["warnings"][0]


def test_constant_power_pan():
    mono = np.ones((4, 1))
    for pan in (-1.0, -0.3, 0.0, 0.7, 1.0):
        out = mix_layers.pan_stereo(mono, pan)
        assert np.allclose(np.sum(out ** 2, axis=1), 1.0)
    assert np.allclose(mix_layers.pan_stereo(mono, 0.0)[0], [math.sqrt(0.5)] * 2)
    with pytest.raises(SoundError):
        mix_layers.pan_stereo(mono, 2)


def test_distance_and_speed_of_sound():
    assert mix_layers.distance_gain_db(2) == pytest.approx(-6.0206, abs=1e-3)
    assert mix_layers.speed_of_sound(20) == pytest.approx(343.24, abs=0.05)


def test_air_absorption_regression_values():
    # ISO 9613-1 at 20 C, 70 % RH, 101.325 kPa, in dB/km
    expected = {1000: 5.0, 4000: 23.1, 8000: 77.6}
    for freq, value in expected.items():
        assert mix_layers.air_absorption_db_per_m(freq, 20, 70) * 1000 == pytest.approx(value, abs=0.15)


def test_air_filter_matches_formula_and_has_no_latency():
    data = np.zeros((SR, 2))
    data[1000] = 1.0
    out = mix_layers.air_filter(data, SR, 100.0, 20.0, 50.0)
    assert int(np.argmax(np.abs(out[:, 0]))) == 1000
    spectrum = np.abs(np.fft.rfft(out[:, 0]))
    wanted = -mix_layers.air_absorption_db_per_m(8000, 20, 50) * 100
    assert 20 * math.log10(spectrum[8000]) == pytest.approx(wanted, abs=0.3)


def test_reverb_is_unit_energy_delayed_and_seeded():
    ir = mix_layers.reverb_ir(SR, 0.5, 20, 250, 9000, 5)
    assert np.all(ir[:960] == 0)
    assert np.allclose(np.sum(ir ** 2, axis=0), 1.0)
    assert np.array_equal(ir, mix_layers.reverb_ir(SR, 0.5, 20, 250, 9000, 5))


def test_loop_reaches_length_without_step():
    bed = np.random.default_rng(1).standard_normal((4800, 2))
    out = mix_layers.loop_to_length(bed, 20000, 480)
    assert len(out) == 20000


def test_hole_silences_layers_but_not_the_hit_or_reference(tmp_path):
    sdlib.write_wav(tmp_path / "bed.wav", np.full(SR, 0.25), SR)
    s = sheet(tmp_path, [{"id": "bed", "file": "bed.wav", "stem": "amb", "at": 0, "anchor": "start",
                          "loop_to": 100},
                         {"id": "music", "file": "bed.wav", "stem": "ref_music", "at": 0, "anchor": "start",
                          "loop_to": 100}],
              fps="25", duration=100, holes=[{"before": 50, "frames": 3}])
    stems, _, _ = mix_layers.render(s)
    hit = 50 * 1920
    assert np.max(np.abs(stems["amb"][hit - 3 * 1920:hit - 48])) < 1e-4
    assert np.max(np.abs(np.diff(stems["amb"][hit - 100:hit + 100, 0]))) < 0.01  # returns on a ramp, no click
    assert np.max(np.abs(stems["amb"][hit + 100:hit + 200])) > 0.1
    assert np.max(np.abs(stems["ref_music"][hit - 3 * 1920:hit])) > 0.1


def test_hole_over_a_riser_warns_until_the_riser_ends_at_the_hole(tmp_path):
    sdlib.write_wav(tmp_path / "r.wav", np.linspace(0, 0.5, SR), SR)
    cue = {"id": "r", "file": "r.wav", "stem": "design", "at": 50, "anchor": "end"}
    hole = [{"before": 50, "frames": 3}]
    _, placement, _ = mix_layers.render(sheet(tmp_path, [cue], fps="25", holes=hole))
    assert "cuts off" in placement[0]["warnings"][0]
    stems, placement, _ = mix_layers.render(sheet(tmp_path, [{**cue, "offset_frames": -3}], fps="25", holes=hole))
    assert placement[0]["warnings"] == [] and placement[0]["anchor_sample"] == 47 * 1920


def test_anchor_is_found_inside_the_trimmed_part(tmp_path):
    data = np.zeros(SR)
    data[4800], data[24000] = 0.9, 0.5  # a louder event outside the part that is used
    sdlib.write_wav(tmp_path / "t.wav", data, SR)
    base = {"file": "t.wav", "at": 25, "trim_in_s": 0.4, "fade_out_ms": 0}
    cues = [{"id": "a", "anchor": "transient", **base}, {"id": "b", "anchor": 0.5, **base},
            {"id": "c", "anchor": "start", **base}]
    _, placement, layers = mix_layers.render(sheet(tmp_path, cues, fps="25"), keep_layers=True)
    assert [int(np.argmax(np.abs(layers[k][:, 0]))) for k in "abc"] == [48000, 48000, 48000 + 4800]
    with pytest.raises(SoundError):
        mix_layers.render(sheet(tmp_path, [{"id": "d", "anchor": 0.1, **base}], fps="25"))


def test_loop_ends_on_the_exact_frame(tmp_path):
    sdlib.write_wav(tmp_path / "b.wav", np.full(9600, 0.25), SR)
    cue = {"id": "b", "file": "b.wav", "at": 1, "anchor": "start", "loop_to": 3, "fade_out_ms": 0}
    stems, _, _ = mix_layers.render(sheet(tmp_path, [cue], fps="29.97"))
    used = np.flatnonzero(stems["sfx"][:, 0])
    assert (used[0], used[-1] + 1) == (1602, 4805)  # round(1601.6), round(4804.8)


@pytest.mark.parametrize("drop,at", [(True, "00:00:01:00"), (False, "00:00:01;00")])
def test_mixed_timecode_counting_is_rejected(tmp_path, drop, at):
    with pytest.raises(SoundError):
        sheet(tmp_path, [], fps="29.97", drop_frame=drop).frame(at)


def test_mix_writes_stems_trims_to_ceiling_and_excludes_reference(tmp_path):
    name = impulse(tmp_path / "i.wav", level=0.999)
    cues = [{"id": "a", "file": name, "stem": "hard", "at": 1, "pan": -1, "gain_db": 0, "fade_out_ms": 0},
            {"id": "m", "file": name, "stem": "ref_music", "at": 2, "pan": -1, "fade_out_ms": 0}]
    report = mix_layers.mix(sheet(tmp_path, cues, fps="25"), tmp_path / "out", ceiling_db=-6)
    total = sdlib.read_audio(tmp_path / "out" / "sfx_stem.wav")
    assert report["trim_applied_db"] < -5
    assert sdlib.true_peak_db(total) <= -5.95
    assert np.max(np.abs(total[2 * 1920 - 10:2 * 1920 + 10])) == 0
    assert (tmp_path / "out" / "stem_ref_music.wav").is_file()
    with pytest.raises(SoundError):
        mix_layers.mix(sheet(tmp_path, cues, fps="25"), tmp_path / "out2", ceiling_db=-6, trim=False)


def test_mix_is_deterministic(tmp_path):
    name = impulse(tmp_path / "i.wav")
    cues = [{"id": "a", "file": name, "at": 5, "reverb": {"rt60_s": 0.3}, "hpf_hz": 200}]
    for folder in ("a", "b"):
        mix_layers.mix(sheet(tmp_path, cues), tmp_path / folder)
    assert (tmp_path / "a" / "sfx_stem.wav").read_bytes() == (tmp_path / "b" / "sfx_stem.wav").read_bytes()


def test_sidecar_anchor_is_used(tmp_path):
    path = tmp_path / "w.wav"
    sdlib.write_wav(path, np.random.default_rng(0).standard_normal(4800) * 0.1, SR)
    path.with_suffix(".sound.json").write_text(json.dumps({"anchors": {"pass_s": 0.05}}))
    index, origin = sdlib.resolve_anchor(None, sdlib.read_audio(path), SR, path)
    assert (index, origin) == (2400, "sidecar pass_s")


def test_other_sample_rates_are_resampled(tmp_path):
    sdlib.write_wav(tmp_path / "x.wav", np.zeros(44100) + 0.1, 44100)
    assert len(sdlib.read_audio(tmp_path / "x.wav")) == 48000


@pytest.mark.parametrize("cue", [{"id": "a", "file": "x.wav"}, {"id": "a", "file": "x.wav", "at": 1, "gian": 2}])
def test_sheet_errors(tmp_path, cue):
    with pytest.raises(SoundError):
        sheet(tmp_path, [cue])

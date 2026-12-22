import numpy as np
import pytest
from scipy import signal

import masking
from sdlib import SoundError

SR = 48000


def tone(freq, level_db, seconds=0.5):
    t = np.arange(int(seconds * SR)) / SR
    return (10 ** (level_db / 20) * np.sin(2 * np.pi * freq * t))[:, None]


def noise(low, high, level_db, seed=1, seconds=0.5):
    raw = np.random.default_rng(seed).standard_normal(int(seconds * SR))
    band = signal.sosfiltfilt(signal.butter(8, [low, high], "bandpass", fs=SR, output="sos"), raw)
    return (band / np.sqrt(np.mean(band ** 2)) * 10 ** (level_db / 20))[:, None]


def verdict(layers, name):
    return next(r for r in masking.analyse(layers, SR) if r["layer"] == name)


def test_spreading_function_shape():
    assert abs(masking.spreading_db(0.0)) < 0.01
    # masking spreads further upward in frequency than downward
    assert masking.spreading_db(3.0) > masking.spreading_db(-3.0) + 20
    assert float(masking.bark(1000)) == pytest.approx(8.5, abs=0.1)


def test_quiet_tone_inside_loud_noise_is_masked():
    result = verdict({"tone": tone(1000, -40), "noise": noise(900, 1100, -10)}, "tone")
    assert result["verdict"] == "masked"
    assert result["maskers"][0]["layer"] == "noise"
    assert result["masked_bands"][0]["low_hz"] < 1000 < result["masked_bands"][0]["high_hz"]


def test_same_tone_clear_when_noise_is_far_above_it():
    assert verdict({"tone": tone(1000, -40), "noise": noise(7000, 9000, -10)}, "tone")["verdict"] == "clear"


def test_upward_spread_low_masks_high_more_than_high_masks_low():
    low_over_high = verdict({"probe": tone(1600, -45), "m": noise(900, 1100, -10)}, "probe")
    high_over_low = verdict({"probe": tone(630, -45), "m": noise(900, 1100, -10)}, "probe")
    assert low_over_high["audible_overall"] < high_over_low["audible_overall"]


def test_equal_level_layers_do_not_count_as_masked():
    layers = {"a": noise(900, 1100, -20, 1), "b": noise(900, 1100, -20, 2)}
    assert verdict(layers, "a")["verdict"] == "clear"


def test_separation_in_time_removes_masking():
    early = np.concatenate([tone(1000, -40, 0.2), np.zeros((SR // 2, 1))])
    late = np.concatenate([np.zeros((SR // 2, 1)), noise(900, 1100, -10, seconds=0.2)])
    assert verdict({"tone": early, "noise": late}, "tone")["verdict"] == "clear"


def test_panned_content_is_not_cancelled():
    stereo = np.concatenate([tone(1000, -20), -tone(1000, -20)], axis=1)
    assert masking.band_energy(stereo, SR).sum() > 0


def test_suggestion_never_carves_the_voice():
    report = {"layer": "tick", "verdict": "masked", "maskers": [{"layer": "vo", "share": 1.0}],
              "masked_bands": [{"low_hz": 900, "high_hz": 1700, "share": 1.0}]}
    assert "filter or lower" in masking.suggestion(report)
    assert "keep 'vo'" in masking.suggestion({**report, "masker_stem": "ref_vo"})


def test_one_layer_is_an_error():
    with pytest.raises(SoundError):
        masking.analyse({"a": tone(100, -20)}, SR)

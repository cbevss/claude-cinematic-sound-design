from fractions import Fraction

import pytest

import sdlib

F2997 = sdlib.parse_fps("29.97")
F5994 = sdlib.parse_fps("59.94")
F23976 = sdlib.parse_fps("23.976")


def test_ntsc_rates_are_exact_ratios():
    assert F23976 == Fraction(24000, 1001)
    assert F2997 == Fraction(30000, 1001)


@pytest.mark.parametrize("bad", ["29.5", "abc", "0", "1/0"])
def test_bad_frame_rates_rejected(bad):
    with pytest.raises(sdlib.SoundError):
        sdlib.parse_fps(bad)


def test_samples_per_frame():
    assert sdlib.frame_to_sample(48, F23976) == 96096  # 2002 samples per frame exactly
    assert sdlib.frame_to_sample(231, F2997) == 369970  # 1601.6 per frame: 369969.6 rounds up
    assert sdlib.frame_to_sample(30000, F2997) == 48_048_000  # no drift after 1001 s
    assert sdlib.frame_to_sample(25, sdlib.parse_fps(25), 44100) == 44100


@pytest.mark.parametrize("fps", [F23976, F2997, F5994, Fraction(25)])
def test_sample_to_frame_inverts(fps):
    for frame in range(0, 5000, 7):
        sample = sdlib.frame_to_sample(frame, fps)
        assert sdlib.sample_to_frame(sample, fps) == frame
        if frame:
            assert sdlib.sample_to_frame(sample - 1, fps) == frame - 1


def test_drop_frame_known_values():
    assert sdlib.timecode_to_frame("00:01:00;02", F2997) == 1800
    assert sdlib.frame_to_timecode(1799, F2997, True) == "00:00:59;29"
    assert sdlib.timecode_to_frame("00:10:00;00", F2997) == 17982
    assert sdlib.timecode_to_frame("01:00:00;00", F2997) == 107892
    assert sdlib.timecode_to_frame("00:01:00;04", F5994) == 3600
    assert sdlib.timecode_to_frame("00:01:00:00", F2997) == 1800  # non-drop counts straight


@pytest.mark.parametrize("fps", [F2997, F5994])
def test_drop_frame_round_trip(fps):
    for frame in range(0, sdlib.nominal_fps(fps) * 60 * 21, 13):
        assert sdlib.timecode_to_frame(sdlib.frame_to_timecode(frame, fps, True), fps) == frame


@pytest.mark.parametrize("tc,fps", [("00:01:00;00", F2997), ("00:00:00;00", F23976),
                                    ("00:00:00:25", Fraction(25)), ("00:61:00:00", Fraction(25))])
def test_impossible_timecodes_rejected(tc, fps):
    with pytest.raises(sdlib.SoundError):
        sdlib.timecode_to_frame(tc, fps)


def test_time_specs():
    fps = Fraction(25)
    assert sdlib.to_frame(10, fps) == 10
    assert sdlib.to_frame("2.5s", fps) == 63  # 62.5 rounds up
    assert sdlib.to_frame("01:00:01:00", fps, start_frame=90000) == 25
    with pytest.raises(sdlib.SoundError):
        sdlib.to_frame(2.5, fps)
    with pytest.raises(sdlib.SoundError):
        sdlib.to_frame("00:00:00:00", fps, start_frame=10)

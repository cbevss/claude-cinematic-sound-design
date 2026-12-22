import csv
import json
import shutil
import subprocess
import sys

import numpy as np
import pytest

import demo_sfx
import licence_check
import mix_layers
import sdlib
import spotting
import sync_offset
from conftest import ROOT

SCRIPTS = sorted(p for p in (ROOT / "scripts").glob("*.py") if p.name not in ("sdlib.py",))


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_help_exits_zero(script):
    done = subprocess.run([sys.executable, str(script), "--help"], capture_output=True, text=True)
    assert done.returncode == 0 and "usage" in done.stdout.lower()


def rules():
    return sdlib.load_json(ROOT / "templates" / "spotting-rules.json")


def test_edl_markers_use_record_in():
    shots, markers = spotting.read_input(ROOT / "examples" / "advanced" / "markers.edl")
    assert shots == [] and len(markers) == 6
    assert markers[1]["time"] == "01:00:02;15" and markers[1]["name"].startswith("whoosh:")


def test_edl_header_decides_drop_frame():
    line = "001  001      V     C        01:01:00:02 01:01:00:03 01:01:00:02 01:01:00:03  \n |C:Blue |M:ui: a |D:1\n"
    assert spotting.parse_edl("FCM: DROP FRAME\n" + line)[0]["time"] == "01:01:00;02"
    assert spotting.parse_edl("FCM: NON-DROP FRAME\n" + line)[0]["time"] == "01:01:00:02"


def test_shot_events_accept_drop_frame_timecode():
    shot = {"shot": "1", "in": "01:00:00;00", "out": "01:00:04;00",
            "events": "impact@01:00:01;10 lid; ui@01:00:02;00 press"}
    fps = sdlib.parse_fps("29.97")
    start = sdlib.timecode_to_frame("01:00:00;00", fps)
    rows, _ = spotting.build([shot], [], rules(), fps, start, True)
    assert [(r["frame"], r["description"]) for r in rows] == [(40, "lid"), (60, "press")]


def test_event_outside_its_shot_is_questioned():
    shots = [{"shot": "2", "in": "100", "out": "200", "events": "impact@10 lid"}]
    _, notes = spotting.build(shots, [], rules(), sdlib.parse_fps(25))
    assert any("outside shot 2" in n for n in notes)


def test_audacity_labels():
    markers = spotting.parse_audacity("1.500000\t1.500000\timpact: door\n\\\t100.0\t200.0\n")
    assert markers == [{"time": "1.500000s", "name": "impact: door"}]


def test_spotting_flags_unknown_types_crowding_and_empty_shots():
    shots = [{"shot": "1", "in": "0", "out": "50", "events": "impact@10; reveal@14; impact@18; splash@20"},
             {"shot": "2", "in": "50", "out": "100", "events": ""}]
    rows, notes = spotting.build(shots, [], rules(), sdlib.parse_fps(25))
    assert [r["frame"] for r in rows] == [10, 14, 18, 20]
    text = " ".join(notes)
    assert "splash" in text and "half a second" in text and "shot 2" in text and "room tone" in text


def test_cut_sounds_are_only_suggested():
    shots = [{"shot": "1", "in": "0", "out": "50", "events": ""}, {"shot": "2", "in": "50", "out": "90"}]
    rows, _ = spotting.build(shots, [], rules(), sdlib.parse_fps(25), cut_sounds="cut")
    assert [(r["frame"], r["status"]) for r in rows] == [(50, "suggested")]


def test_spot_to_mix_round_trip(tmp_path):
    demo_sfx.generate(tmp_path / "sfx")
    code = spotting.main(["--input", str(ROOT / "templates" / "shot-list.csv"), "--fps", "25",
                          "--library", str(tmp_path / "sfx"), "--cue-sheet", str(tmp_path / "cues.json"),
                          "--out", str(tmp_path / "out")])
    assert code == 0
    with (tmp_path / "out" / "spotting.csv").open(encoding="utf-8") as handle:
        assert [r["type"] for r in csv.DictReader(handle)] == ["ambience", "whoosh", "impact", "reveal", "riser"]
    report = mix_layers.mix(mix_layers.load_sheet(tmp_path / "cues.json"), tmp_path / "mix")
    offsets = {c["id"]: c["offset_from_frame_ms"] for c in report["cues"]}
    assert offsets.pop("riser1_build") == -120  # ends where the three-frame hole before the reveal opens
    assert set(offsets.values()) == {0} and not any(c["warnings"] for c in report["cues"])
    assert report["samples"] == 250 * 1920


def test_variations_are_rotated(tmp_path):
    demo_sfx.generate(tmp_path)
    rows, _ = spotting.build([], [{"time": 10, "name": "ui: a"}, {"time": 40, "name": "ui: b"}],
                             rules(), sdlib.parse_fps(25))
    sheet, missing = spotting.cue_sheet(rows, rules(), sdlib.parse_fps(25), 100, tmp_path, tmp_path)
    assert not missing and [c["file"] for c in sheet["cues"]] == ["ui_tick_1.wav", "ui_tick_2.wav"]


def test_licence_rules(tmp_path):
    path = tmp_path / "a.wav"
    path.write_bytes(b"abc")
    good = {"file": "a.wav", "licence": "CC-BY-4.0", "title": "A", "author": "B",
            "source_url": "https://example.com/1", "sha256": licence_check.sha256(path)}
    problems, credits = licence_check.check({"a.wav": path}, {"sounds": [good]}, "commercial")
    assert not problems and credits[0].startswith('"A" by B')
    assert "creativecommons.org/licenses/by/4.0" in credits[0]
    for change, expected in (({"licence": "CC-BY-NC-4.0"}, "commercial use"), ({"sha256": "0" * 64}, "mismatch"),
                             ({"author": ""}, "credit"), ({"licence": "found online"}, "unknown licence"),
                             ({"licence": "library-paid"}, "licence_ref")):
        problems, _ = licence_check.check({"a.wav": path}, {"sounds": [{**good, **change}]}, "commercial")
        assert any(expected in p for p in problems), change
    assert licence_check.check({"b.wav": path}, {"sounds": [good]}, "commercial")[0] == ["b.wav: not in the ledger"]


def test_reference_guides_need_no_ledger_entry(tmp_path):
    (tmp_path / "c.json").write_text(json.dumps({"cues": [{"file": "temp.wav", "stem": "ref_music"}]}))
    (tmp_path / "l.json").write_text('{"sounds": []}')
    assert licence_check.main(["--cues", str(tmp_path / "c.json"), "--ledger", str(tmp_path / "l.json")]) == 0


def test_judge_signs():
    by_name = {name: ok for name, _, _, ok in sync_offset.judge(-80)}
    assert by_name["ITU-R BT.1359 detectability (mean)"] and not by_name["EBU R37, end to end at emission"]
    assert not sync_offset.judge(50)[1][3]  # 50 ms early is detectable


def test_find_offset_recovers_known_lag():
    ref = np.random.default_rng(3).standard_normal(48000)
    late = np.concatenate([np.zeros(1024), ref])
    lag, score = sync_offset.find_offset(ref, late, 48000)
    assert lag == 1024 and score > 0.98
    assert sync_offset.find_offset(late, ref, 48000)[0] == -1024


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not on PATH")
@pytest.mark.parametrize("name,expected", [("a.m4a", 0), ("a.aac", 1024)])
def test_verify_against_ffmpeg_encodes(tmp_path, name, expected):
    stem = tmp_path / "stem.wav"
    rng = np.random.default_rng(4)
    data = rng.standard_normal((96000, 2)) * 0.1 * np.repeat(np.linspace(0, 1, 96000)[:, None], 2, axis=1)
    sdlib.write_wav(stem, data)
    subprocess.run([shutil.which("ffmpeg"), "-loglevel", "error", "-i", str(stem), "-c:a", "aac",
                    "-b:a", "256k", str(tmp_path / name)], check=True)
    delivered = sync_offset.decode_with_ffmpeg(tmp_path / name, 48000, None)
    lag, _ = sync_offset.find_offset(sdlib.read_audio(stem), delivered, 48000)
    assert lag == expected


def test_templates_are_consistent():
    schema = sdlib.load_json(ROOT / "templates" / "cue-sheet.schema.json")
    assert set(schema["$defs"]["cue"]["properties"]) == mix_layers.CUE_KEYS
    assert set(schema["properties"]) == mix_layers.SHEET_KEYS
    for rule in rules()["types"].values():
        for layer in rule["layers"]:
            assert layer["anchor"] in sdlib.ANCHOR_MODES
            assert set(layer) - {"role", "loop"} <= mix_layers.CUE_KEYS
    for entry in sdlib.load_json(ROOT / "templates" / "sound-ledger.json")["sounds"]:
        assert entry["licence"] in licence_check.LICENCES


EXAMPLE_SHEETS = sorted(p for p in (ROOT / "examples").glob("*/*.json"))


@pytest.mark.parametrize("path", EXAMPLE_SHEETS, ids=lambda p: p.name)
def test_example_cue_sheets_parse(path):
    mix_layers.load_sheet(path)


@pytest.mark.parametrize("example", ["intermediate", "advanced"])
def test_examples_run(tmp_path, example):
    target = tmp_path / "skill"
    for folder in ("scripts", "templates", "examples"):
        shutil.copytree(ROOT / folder, target / folder, ignore=shutil.ignore_patterns("out", "__pycache__"))
    done = subprocess.run([sys.executable, str(target / "examples" / example / "run.py")],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert done.returncode == 0, done.stdout + done.stderr


def test_previews_render(tmp_path):
    pytest.importorskip("matplotlib")
    import render_previews

    demo_sfx.generate(tmp_path / "out" / "sfx")
    cues = tmp_path / "hit.json"
    cues.write_text(json.dumps(sdlib.load_json(ROOT / "examples" / "basic" / "hit.json")))
    assert render_previews.main(["layers", str(cues), "--out", str(tmp_path / "a.png")]) == 0
    assert render_previews.main(["masking", str(cues), "--layer", "click", "--out", str(tmp_path / "b.png")]) == 0
    stem = tmp_path / "out" / "sfx" / "ambience_bed.wav"
    assert render_previews.main(["audio", str(stem), "--out", str(tmp_path / "c.ogg")]) == 0
    assert len(sdlib.read_audio(tmp_path / "c.ogg")) == len(sdlib.read_audio(stem))


def test_wrongly_typed_values_exit_2_without_traceback(tmp_path, capsys):
    sdlib.write_wav(tmp_path / "a.wav", np.ones(100) * 0.1)
    cues = tmp_path / "c.json"
    cues.write_text(json.dumps({"fps": "25", "duration": 10,
                                "cues": [{"id": "a", "file": "a.wav", "at": 1, "gain_db": "loud"}]}))
    assert mix_layers.main([str(cues), "--out", str(tmp_path / "o")]) == 2
    assert "wrongly typed" in capsys.readouterr().err


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not on PATH")
def test_verify_sees_a_container_offset(tmp_path):
    stem = tmp_path / "stem.wav"
    sdlib.write_wav(stem, np.random.default_rng(5).standard_normal((48000, 2)) * 0.1)
    # a second stream starting at zero keeps the audio stream's later start in the file
    subprocess.run([shutil.which("ffmpeg"), "-loglevel", "error", "-f", "lavfi", "-i", "color=s=64x64:r=25:d=1",
                    "-itsoffset", "0.1", "-i", str(stem), "-c:v", "mpeg4", "-c:a", "pcm_s24le",
                    str(tmp_path / "late.mov")], check=True)
    delivered = sync_offset.decode_with_ffmpeg(tmp_path / "late.mov", 48000, None)
    assert sync_offset.find_offset(sdlib.read_audio(stem), delivered, 48000)[0] == 4800

# Basic: one hit on an exact frame

Demonstrates a three-layer hit (click, body, sub) landing on frame 48 of a 23.976 fps programme, with a different anchor rule per layer.

Run from the skill folder:

```bash
python scripts/demo_sfx.py --out examples/basic/out/sfx
python scripts/mix_layers.py examples/basic/hit.json --out examples/basic/out/mix
python scripts/sync_offset.py convert 48 --fps 23.976
```

Expected: three cues, each with anchor sample 96096 (48 frames of 2002 samples) and `0.00` ms from the frame; `stem_hard.wav`, `sfx_stem.wav` (240240 samples) and `placement.json` in `examples/basic/out/mix`; true-peak estimate near -8 dBTP with no trim.

Status: Tested with Python 3.13, NumPy 2.5.5, SciPy 1.18.1, soundfile 0.14.0.

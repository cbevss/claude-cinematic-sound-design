# Intermediate: a 10 second desk-lamp spot

A fictional desk lamp. `shots.csv` lists four shots and their events; `run.py` generates placeholder effects, writes the spotting sheet and cue sheet, adds a temp-music pad on a `ref_music` stem, renders stems, checks masking and checks the licence ledger.

```bash
python examples/intermediate/run.py
```

Expected output in `examples/intermediate/out`: `spotting.md` with 7 events; `cues.json` with 12 cues; stems `amb`, `design`, `hard`, `ui`, `ref_music` and `sfx_stem.wav`; `masking.json`; every step exit 0.

What to read in the result: the masking table reports the room tone (`ambience1_bed`) as `masked` by the temp music. That is the intended lesson: a quiet bed under a continuous pad does nothing. Either delete it or raise it and have the music leave its band, as the advanced example does.

Status: Tested with Python 3.13, NumPy 2.5.5, SciPy 1.18.1, soundfile 0.14.0.

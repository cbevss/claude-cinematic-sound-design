# Advanced: 15 second drop-frame commercial with a masking fix

A fictional e-scooter at 29.97 drop-frame, timecode starting at 01:00:00;00.

| File | Purpose |
|---|---|
| `markers.edl` | Six markers in the DaVinci Resolve marker EDL layout (written by hand for this repository) |
| `mix_v1.json` | First cue sheet, with two real faults |
| `mix_v2.json` | Corrected cue sheet |
| `run.py` | The whole chain |

```bash
python examples/advanced/run.py
```

FFmpeg is used for the last step if it is on PATH or named by the `FFMPEG` environment variable; otherwise that step is skipped.

The cue sheet combines: a near and a far pass six frames apart (the far one with 12 m perspective and a short reverb), a two-layer contact, a riser that ends where a four-frame hole opens before the reveal, a three-layer reveal with a room, and temp music on a reference stem.

The faults in `mix_v1.json`, both reported by `masking.py`:

| Layer | v1 | Change in v2 | v2 |
|---|---|---|---|
| `unlock` (UI tick) | masked, 0 % at sync, buried by the `swish` sweetener on the same frame | swish moved 12 frames earlier and lowered 3 dB; tick up 14 dB, from -44 to -30 dBFS peak | clear, 97 % |
| `bed` | masked by the temp music, 0 % | bed up 14 dB; music high-passed at 250 Hz (a request to the music editor) | clear, 70 % |

The placement table shows `charge` at -133.46 ms: that is the deliberate four-frame offset.

Expected from the last step: `wrote spot.mp4 with flashes on frames [150, 231, 390]`, then `lag +0 samples` with correlation above 0.99. The white flashes mark the hits for a visual check in any player.

Status: Tested with Python 3.13, NumPy 2.5.5, SciPy 1.18.1, soundfile 0.14.0, FFmpeg 9.1. The EDL was not exported from Resolve.

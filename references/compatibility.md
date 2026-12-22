# Compatibility

Status words: **Tested** (run here), **Documented, not tested** (from documentation), **Conceptual** (reasoned).

Machine used: Windows 11, Python 3.13.

| Item | Version | Status | Notes |
|---|---|---|---|
| All scripts | Python 3.13 | Tested | Syntax targets 3.10+ |
| Python 3.10 to 3.12 | - | Documented, not tested | |
| Linux, macOS | - | Conceptual | pathlib and no shell calls; CI runs on Ubuntu once published |
| NumPy | 2.5.5 | Tested | |
| SciPy | 1.18.1 | Tested | `butter(output='sos', fs=)`, `sosfilt`, `resample_poly`, `firwin2` |
| soundfile (libsndfile 1.2.2) | 0.14.0 | Tested | WAV 24-bit, resampled input, OGG Vorbis in blocks |
| matplotlib, Pillow | 3.11.2, 13.0.0 | Tested | Previews only |
| FFmpeg | 9.1 | Tested | `verify` decode, mux, AAC, MP3, Opus |
| Older FFmpeg (4.x to 8.x) | - | Documented, not tested | Uses only `aresample first_pts` and PCM output |
| Frame rates 23.976, 25, 29.97 DF | - | Tested | Placement in examples |
| 59.94 drop-frame | - | Tested against the scripts' own rule only | Round trip tested; not compared with an edit system |
| Shot list and marker CSV, JSON | - | Tested | |
| DaVinci Resolve marker EDL | - | Documented, not tested | Parser tested on an EDL written for this repository in the reported layout; no Resolve export was available |
| Audacity label track | - | Documented, not tested | Parser tested on a constructed string in the documented layout |
| `.sound.json` sidecars from procedural-sound-generation | 1.0.0 | Tested with sidecars written here | Keys `hit_s`, `pass_s`, `end_s`, `start_s` |
| Surround (5.1 and up) | - | Not supported | Stereo stems only |

## Measured encoder offsets

Stem of 15 s encoded with FFmpeg 9.1 and decoded again by `sync_offset.py verify` (48 kHz stereo).

| Delivery | Lag | Status |
|---|---|---|
| AAC in MP4 or M4A | 0 samples | Tested (container records the 1024-sample priming) |
| AAC as raw ADTS `.aac` | +1024 samples, 21.3 ms late | Tested |
| MP3 (libmp3lame, 320k) | 0 samples | Tested |
| Opus (libopus, 192k) | 0 samples | Tested |
| Audio stream deliberately muxed 100 ms late (PCM in MOV, AAC in MP4) | reported as +4800 samples | Tested |

This shows what FFmpeg does with its own files. Another player or platform may ignore edit lists or priming information, and other encoders use other delays (Apple's historical AAC assumption is 2112 samples). Check the file that the platform actually serves when sync is critical.

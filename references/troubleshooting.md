# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `error: NumPy is required` or `soundfile is required` | Libraries missing | `python -m pip install numpy scipy soundfile` |
| `cannot decode x.mp3` | libsndfile build cannot read the file | Convert first: `ffmpeg -i x.m4a -c:a pcm_s24le x.wav` |
| `frame rate '29.5' is ambiguous` | Decimal that is not a known NTSC name | Give a ratio such as `30000/1001` |
| `timecode ... does not exist in drop-frame counting` | `;00` or `;01` in a dropped minute | Check the list came from a drop-frame timeline |
| `time 2.5: use an integer frame...` | A float in JSON | Write `"2.5s"`, a frame number or a timecode |
| `... is before the start of the programme` | Marker timecodes start at 01:00:00:00 | Pass `--start-timecode`, or set `start_timecode` in the cue sheet |
| `timecode ... uses ':' but the timeline is drop-frame`, or the reverse | List written in one counting, project declared in the other | Correct the separators or the flag; do not just swap them if the source really counted the other way |
| `the hole cuts off the last frames of this build` | Riser runs to the hit while a hole on its stem precedes the hit | `offset_frames` of minus the hole length |
| `spotting.py` exits 1 with `missing from the library` | No file named `<type>_<role>` | Add the files or edit the rules |
| EDL gives no events | Not a marker EDL, or comment lines lack `\|M:` | Export markers, not the cut list |
| `head clipped by N ms` | Anchor is deeper into the file than the frame is into the programme (risers early in a spot) | `trim_in_s`, a shorter riser, or move the event |
| Anchor lands on a pre-event, so the real hit is late | `transient` found an earlier sound within 12 dB of the peak | Give `anchor` in seconds |
| Low-passed layer reads a few ms after its frame | The anchor is measured on the source; the causal low-pass then adds group delay | Negligible at frame scale; `offset_ms` if it matters |
| Placement 0.00 ms but sounds late against picture | Spotted on the wrong frame, or the video has its own offset | Step through frames; check the video's start time |
| `verify` reports a round number of samples late, such as +4800 | The audio stream starts later than the video in the container (an input offset or edit) | Check `ffprobe -show_entries stream=start_time`; re-mux without the offset |
| `verify` reports +1024 samples late | Raw ADTS `.aac` has nowhere to record encoder priming; players keep it | Mux into MP4 or MOV, or deliver WAV |
| `verify` correlation below 0.5 | Delivered file holds a full mix, processed audio or a different version | Verify against the mix that was muxed, not one stem of it |
| `peak estimate ... exceeds` with `--no-trim` | Layers sum too high | Lower `gain_db`; remove low-frequency doubling |
| Every stem came out quieter | Static trim applied to hold the ceiling | See `trim_applied_db`; lower the loudest cue instead |
| `masking.py` says `clear` but you cannot hear it | Model omits temporal masking and level effects; tonal maskers | Trust the ear; raise `--smr` cautiously, move the sound |
| Bed reported `masked` | Music covers it | Raise it and carve the music, or delete it |
| OGG written from Python is empty or the interpreter exits | A single large Vorbis write failed with libsndfile 1.2.2 | Write in blocks (as `render_previews.py audio` does) |
| Clicks every few seconds in a bed | Loop without crossfade or file with a fade inside | `loop_xfade_ms` 250 or more; trim the file's own fades |
| Sound disappears on phone | All energy under 200 Hz | Add harmonics or a 150 to 300 Hz layer |

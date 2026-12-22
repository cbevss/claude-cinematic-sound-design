# Workflows

## Contents

- Spotting
- Building the stem
- Conforming to a new cut
- Sourcing and clearance
- Handoff

## Spotting

1. Watch the cut once without stopping and without sound. Note only the moments you remember: these are the candidates for the hero and supporting events.
2. Watch again with guide music and voice. Cross out anything they already mark.
3. Mark the rest frame by frame: in the editing software as markers, or in a shot list.
4. Run the generator:

```bash
python scripts/spotting.py --input markers.edl --fps 29.97 --drop-frame --start-timecode "01:00:00;00" --title "spot v3" --out spot
```

Input forms:

| Form | Columns or syntax | Times |
|---|---|---|
| Shot list `.csv` | `shot,in,out,description,events`; events are `type@time description` joined by `;` | frame, timecode or `2.5s`; `out` is exclusive |
| Marker `.csv` | `time,name[,notes]`; name is `type: description` | same |
| `.edl` | DaVinci Resolve marker EDL (`\|C:colour \|M:name \|D:frames` under each event) | record-in timecode |
| `.txt` | Audacity label track | seconds |
| `.json` | `shots` and `markers` arrays | any of the above |

In a shot list, event times count from the start of the programme, not of the shot. For drop-frame material write every timecode as `HH:MM:SS;FF` and pass `--drop-frame`; a list that mixes `:` and `;` is refused, because the two differ by 108 frames an hour. A marker EDL headed `FCM: DROP FRAME` is read as drop-frame either way.

5. Read the printed notes. They flag events outside their shot, types with no rule, more than two priority 1 events within half a second, shots with no sound, and a missing background.
6. Decide for each row: keep, merge, or make it silence. A marker that only says "nice moment" is not an event.

Spot a riser on the frame where it **stops**, a whoosh on the frame where the object **passes**, an impact on the frame of **contact**.

`--suggest-cut-sounds cut` adds quiet `suggested` rows at unaccompanied cuts. Treat them as questions; most cuts need nothing.

## Building the stem

1. Gather files named `<type>_<role>[_take].wav` in one folder (roles come from the rules file: `impact_click`, `impact_body`, `impact_sub`, `ui_tick_1`, `ui_tick_2`). Takes are used in turn.
2. Generate the cue sheet with `--library` and `--cue-sheet`. A missing file is listed and the exit code is 1. A type without layers in the rules (say `pour`) gets no cue; add that cue by hand or extend the rules.
3. Render and read the placement table:

```bash
python scripts/mix_layers.py cues.json --out mix
```

4. Balance in this order: the hero moment alone, then supporting events against it, then beds. Change `gain_db` per cue or `stems_gain_db` per stem.
5. Add temporary music and voice as cues on `ref_music` and `ref_vo` stems, then:

```bash
python scripts/masking.py --cues cues.json
```

6. For each `masked` or `partial` layer, in order of preference: move it a few frames; give it a band the masker does not use; carve the masker; lower the masker; raise the layer. Raising level first is how mixes get loud and unclear.
7. Add stop-downs as `holes`: `{"before": frame, "frames": 3, "stems": ["design", "amb"]}`. List cues that must continue in `except`. A riser on a stem with a hole should end where the hole opens: give it `offset_frames` of minus the hole length (`spotting.py` does this; `mix_layers.py` warns when it is missing). Holes never touch `ref_` stems unless named: a stop in the music is a music edit.

Cue fields that do the most work:

| Field | Effect |
|---|---|
| `anchor` | `transient`, `peak`, `end`, `onset`, `start`, or seconds into the file. Without it, a `.sound.json` sidecar is used, else `transient` |
| `offset_frames`, `offset_ms` | Deliberate shift; negative is early |
| `trim_in_s`, `trim_out_s` | Use part of a long recording. `transient`, `peak` and the other named anchors are then searched inside that part; an anchor in seconds still counts from the start of the file |
| `perspective` | `{"distance_m": 12}` plus optional temperature, humidity, `delay` |
| `reverb` | `rt60_s`, `predelay_ms`, `wet_db`, filters, `seed` |
| `gain_points` | `[[time, dB], ...]` rides on programme time |
| `loop_to` | Loop a bed with equal-power crossfades to this frame |

`transient` takes the first sample within 12 dB of the file's peak. If a file has a loud pre-event before the real hit (a debris fall before a slam), give the anchor in seconds.

## Conforming to a new cut

1. Get the new EDL or markers and re-run `spotting.py` into a new folder.
2. Compare the two `spotting.csv` files by type and frame.
3. Move cues by changing `at`; do not regenerate a hand-tuned cue sheet over your work.
4. Check that every spotted event has a cue on its frame (`examples/advanced/run.py` shows this check).
5. Re-check holes and `loop_to`, which are tied to frames and do not follow cues.
6. Re-run masking and verification. A moved cut changes what overlaps.

## Sourcing and clearance

1. Choose per sound: record it (cheap for hands, cloth, doors, product handling; original recordings of the real product are often the best layer available), synthesise it, or license it.
2. Before downloading, read the licence. Common cases:

| Licence | Commercial advert | Condition |
|---|---|---|
| CC0 | Yes | None; do not claim authorship |
| CC BY | Yes | Credit author, title, link to the sound, licence with its link, note changes |
| CC BY-NC | No | Non-commercial only |
| Freesound legacy Sampling+ | Not for advertising | Retired licence on older uploads |
| Sonniss GDC bundle | Yes, no credit needed | No redistribution as sounds or library; no AI training |
| Pixabay content licence | Yes, no credit needed | No standalone redistribution; not as a trademark, which rules out a sonic logo |
| Paid library | Per its terms | Often per user or per seat; keep the invoice reference |

3. Record the file in the ledger with its hash: `python scripts/licence_check.py --hash sfx/*.wav`.
4. Run the check with `--use commercial --credits credits.txt`. Cues on `ref_` stems are skipped because they are not delivered; clear the final music separately. Decide where credits will appear before using attribution material; a 6 second advert has nowhere to put them.

Terms change. Re-read them at the time of use; the script records a decision, it does not make one. Naming files by the Universal Category System makes a growing library searchable.

## Handoff

Deliver:

- `sfx_stem.wav` and per-type stems, 48 kHz 24-bit, full programme length, starting at the first frame.
- `placement.json`, the cue sheet and the effects folder (or a list with hashes) so the stem can be rebuilt.
- `spotting.md`, the ledger and `credits.txt`.
- A note of the ceiling, any `trim_applied_db`, frame rate, start timecode, and what has not been listened to.

Do not limit or loudness-normalise the effects stem: that removes the mix engineer's choices. Where the picture tool cannot take 24-bit WAV, convert at the end, not in the middle.

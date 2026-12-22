---
name: cinematic-sound-design
description: "Sound design for picture: spot a cut, layer whooshes, impacts, risers, UI sounds and ambience, place them frame-accurately and render an effects stem, check masking, perspective, sync and licences. Use when a video or advert needs sound effects, hits land late, sound thin or muddy, or an SFX stem is due. Not for synthesising effects (procedural-sound-generation), loudness (audio-mastering) or music (music-supervision)."
license: MIT
compatibility: "Scripts need Python 3.10+ with NumPy, SciPy and soundfile; matplotlib and Pillow for preview images; FFmpeg only for delivery verification."
metadata:
  author: cbevss
  version: "1.0.0"
  collection: cinematic-production-skills
  category: audio
---

# Cinematic sound design

Take a cut from "no sound" to a mix-ready effects stem: decide which moments need a sound, build each from layers with separate jobs, put every sync point on its frame, place it in a space, prove nothing important is buried, and hand over stems with their sources recorded. The core principle: one thing leads at any moment. Every other sound either supports it or gets out of its way.

## Settle first

Inspect before asking: frame rate (read it from the file, do not assume), drop-frame or not, first-frame timecode, duration, existing audio tracks, music and voice guides, any marker file or shot list, and any effects folder already in the project.

Ask only what changes the result:

1. Where will it be heard, and is it usually watched muted? A phone speaker reproduces little below about 200 Hz, so weight must be implied by harmonics, not sub.
2. Is there music and voice-over, and do they exist yet? Effects designed without them are usually too many and too loud.
3. Which libraries or recordings may be used, and is the work commercial?

Defaults when nothing is said: 48 kHz, 24-bit stereo WAV, stems by type, -1 dBTP ceiling, no loudness processing (that is audio-mastering).

## Choose the approach

| Need | Use | Avoid |
|---|---|---|
| Know what to make | `scripts/spotting.py` from a shot list or markers | Dragging in sounds while scrubbing |
| Contact, slam, logo | Three layers: click (sync), body (material), sub (weight) | One full-range "boom" sample |
| Pass or camera move | Whoosh with its loudest point on the pass frame | Placing the file's start on the move |
| Build into a moment | Riser that ends where a 2 to 6 frame hole opens, then the hit | A riser that rings over the hit |
| Small interface action | 30 to 120 ms tick, several takes, well under the hits | The same file on every press |
| Distance | Level, then early reflections and reverb ratio, then low-pass by choice | Relying on air absorption under 30 m |
| Original synthetic effect | procedural-sound-generation, then place it here | Stretching an unsuitable sample |
| Real, recognisable source | Recorded or licensed material, listed in a ledger | Files of unknown origin |
| Exact placement | `scripts/mix_layers.py` (samples from rational frame rates) | Millisecond nudging by eye |

## Workflow

1. **Lock the picture reference.** Note fps, drop-frame, start timecode, length, version. Exit: written down; a later picture change means re-conforming.
2. **Spot.** Run `spotting.py`, then edit: one hero moment, few supporting ones, chosen silences. Exit: `spotting.md` where every row has a frame and a purpose, and its questions are answered.
3. **Source.** Fill `<type>_<role>` files from recordings, a licensed library or synthesis. Record each in the ledger as it arrives, not at the end. Exit: `licence_check.py` passes.
4. **Set anchors.** For each file decide which instant syncs: `transient` (hit), `peak` (pass), `end` (riser), `start` (bed). Verify odd files with `sync_offset.py place`. Exit: no cue relies on the file's first sample by accident.
5. **Layer and place.** Build the cue sheet; give each layer its own band (`hpf_hz`, `lpf_hz`), level and reason. Render with `mix_layers.py`. Exit: no warnings, and every row reads 0.00 ms from its frame unless the offset is deliberate (a riser before a hole ends early by the hole's length; `spotting.py` writes that offset).
6. **Place in space.** `pan` follows screen position; `perspective` sets level and travel; one reverb character per location; keep sub layers dry and centred. Exit: nothing sounds closer than it looks.
7. **Check masking** with music and voice guides added on `ref_` stems: `masking.py --cues`. Exit: no hero or supporting layer is `masked`; each `partial` has been decided.
8. **Listen, or say you have not.** At low level, on the target device, against picture. A script cannot judge weight or taste. If you cannot hear audio, name the files and frames that need the user's ears.
9. **Verify the delivery.** After muxing or encoding: `sync_offset.py verify <what was muxed>.wav delivered.mp4`. Compare like with like: if the delivery holds music and voice, use the full mix as the reference, not the effects stem. Exit: within 1 ms.
10. **Hand off.** Stems, `placement.json`, cue sheet, spotting sheet, ledger and credit lines. Loudness and limiting go to audio-mastering.

## Rules and reasons

- **Sync the event, not the file.** A whoosh peaks half a second in; a riser ends on the hit. The anchor goes on the frame.
- **Compute in frames and samples.** At 29.97 a frame is 1601.6 samples at 48 kHz; rounding per cue from the timeline start stays exact, adding rounded lengths drifts.
- **Late is safer than early.** ITU-R BT.1359 detects sound ahead of picture from about 45 ms but behind only from about 125 ms: light arrives first in life.
- **No distance delay by default.** 34 m is 99 ms, over two frames at 24 fps; audiences accept synchronous sound at a distance. Use `delay` only when the gap is the point.
- **One lead at a time.** Walter Murch's working limit: about two and a half sounds of one kind stay distinct, about five when spread across different kinds. Beyond that, cut layers.
- **Each layer one job and one band.** If muting it changes nothing, delete it.
- **Make a hole before the biggest hit.** A few frames without beds and risers buys contrast that extra level cannot, and costs no headroom.
- **Harmonics carry weight on small speakers.** A 40 Hz sine vanishes on a phone; saturation or a 120 to 250 Hz body layer does not.
- **High-pass what is not low.** Beds, whooshes and ticks each leave rumble that adds up and eats headroom.
- **Never repeat a take on consecutive events.** Rotate files; the ear hears the copy.
- **Do not normalise layers to full scale.** Set each by role, hits above passes above ticks above beds, then judge against voice and music.
- **Licence before love.** Non-commercial material cannot ship in an advert; finding out after approval costs the edit.

## Failure, cause, fix

| Symptom | Cause | Fix |
|---|---|---|
| Hit feels late although "on the frame" | File starts before its transient | Anchor `transient`, not `start` |
| Whoosh feels late | Its start was spotted | Anchor `peak` on the pass or cut frame |
| Sound late only after export | Encoder priming or a container without edit list (raw AAC: 1024 samples here) | Deliver WAV or MP4/MOV; run `verify` |
| Muddy, big but indistinct | Several layers in 100 to 500 Hz | One owner for the band; high-pass the rest |
| Hit is weak | Competing tail or bed, no contrast | Hole before it; lower what surrounds it |
| Detail vanishes with music | Masked in its bands | `masking.py`; move in time or frequency before adding level |
| Sounds pasted on | Dry, centred, full-band | Pan to position, shared reverb, filter by distance |
| Clicks at joins | Cut with no fade, loop without crossfade | `fade_in_ms`, `fade_out_ms`, `loop_to` |
| Riser has no climax | A hole on its stem starts before the riser ends | `offset_frames` of minus the hole length |
| Drift over a long programme | 29.97 treated as 30, or DF and NDF confused | Set `fps` as a ratio and `drop_frame` |

## Acceptance criteria

- Every hard sync point within half a frame of its spotted frame (scripted placement: 0 samples).
- Delivered file within 48 samples of the mix that was muxed (`verify` exit 0).
- No clipped samples; true-peak estimate at or below the ceiling; any `trim_applied_db` noted.
- No hero or supporting layer reported `masked`.
- Every delivered file (guides on `ref_` stems are exempt) in the ledger with a licence that permits the use; credit lines produced.
- Effects stem contains no music or voice.
- A listening pass is done, or explicitly listed as outstanding.

## Scripts

Run with `--help` for all flags. Exit codes: 0 pass, 1 a check failed, 2 bad input.

Spotting sheet and starting cue sheet:

```bash
python "${CLAUDE_SKILL_DIR}/scripts/spotting.py" --input shots.csv --fps 25 --out spot --library sfx --cue-sheet cues.json
```

Render stems and `placement.json`:

```bash
python "${CLAUDE_SKILL_DIR}/scripts/mix_layers.py" cues.json --out mix
```

Masking between layers:

```bash
python "${CLAUDE_SKILL_DIR}/scripts/masking.py" --cues cues.json
```

Sync arithmetic (`convert`, `place`, `distance`, `judge`) and delivery check:

```bash
python "${CLAUDE_SKILL_DIR}/scripts/sync_offset.py" verify mix/sfx_stem.wav final.mp4 --fps 25
```

Licence ledger and credits:

```bash
python "${CLAUDE_SKILL_DIR}/scripts/licence_check.py" --cues cues.json --ledger ledger.json --use commercial
```

`scripts/demo_sfx.py` writes synthetic placeholder effects for trying the chain; `scripts/render_previews.py` draws the spotting sheet, layer waveforms, masking map and an OGG listening copy. `scripts/sdlib.py` holds the shared timebase and audio functions.

## Read when

| File | Open it when |
|---|---|
| `references/fundamentals.md` | You need timebase, level, frequency, perspective or masking numbers |
| `references/workflows.md` | Running a spot, a build, a picture change or a handoff step by step |
| `references/advanced-techniques.md` | The stem is correct but ordinary: design of impacts, whooshes, risers, UI, beds, space, silence |
| `references/quality-control.md` | Before calling the stem finished |
| `references/troubleshooting.md` | A script fails or something sounds or syncs wrong |
| `references/compatibility.md` | Checking versions, formats, marker sources and what was tested |
| `references/sources.md` | Citing or re-checking a claim |
| `templates/spotting-rules.json` | Changing what a spotted type expands into |
| `templates/cue-sheet.schema.json` | Writing or editing a cue sheet by hand |
| `templates/sound-ledger.json` | Recording sources and licences |
| `templates/shot-list.csv`, `templates/spotting-brief.md` | Starting a project or a spotting session |
| `examples/basic/`, `examples/intermediate/`, `examples/advanced/` | Seeing one hit, a shot-list spot, or a drop-frame commercial with a masking fix |

## Related skills

- **procedural-sound-generation**: synthesising the effects themselves. Its `.sound.json` sidecars are read here as anchors.
- **audio-mastering**: programme loudness, limiting, platform targets, voice-to-music balance.
- **commercial-music-editing**: cutting music, stop-downs in the track, ducking.
- **seamless-transitions**: the picture side of the transition a whoosh accompanies.
- **cinematic-trailer-editing**: trailer structure, where risers and stop-downs are placed.

If a neighbour is not installed, state the boundary, do the basics with sensible defaults, and say what was not done.

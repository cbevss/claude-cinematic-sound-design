<p align="center">
  <img src="assets/banner.svg" alt="Cinematic Sound Design: Give every cut, move and click a sound that belongs to it" width="100%">
</p>

# Cinematic Sound Design

> With this skill installed, Claude can spot a cut, build and place effects on exact frames, check that they can be heard, and hand over an effects stem with its sources recorded.

[![Validate](https://github.com/cbevss/claude-cinematic-sound-design/actions/workflows/validate.yml/badge.svg)](https://github.com/cbevss/claude-cinematic-sound-design/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/cbevss/claude-cinematic-sound-design?sort=semver)](https://github.com/cbevss/claude-cinematic-sound-design/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-compatible-informational)](https://agentskills.io)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-skill-8A63D2)](https://code.claude.com/docs/en/skills)

This is sound design against picture: what deserves a sound, how to layer it, where exactly it lands, how far away it seems, whether anything buries it, and whether you are allowed to use it. It does the arithmetic in frames and samples and checks the delivered file, and it states what only ears can judge.

![Waveform of each cue on its own row against the timeline, with sync points marked](assets/previews/layered-stem.png)

The layers of the advanced example, drawn by `scripts/render_previews.py layers` (matplotlib 3.11.2) from effects synthesised by `scripts/demo_sfx.py`. A [listening copy of the effects stem](assets/previews/scooter-sfx-stem.ogg) is included. The sounds are synthetic placeholders, not a demonstration of finished sound design.

## What it does

- Builds a spotting sheet from a shot list, marker CSV, marker EDL or Audacity labels, and raises the questions a spotting session would.
- Expands each spotted event into layers with separate roles and writes a cue sheet.
- Places each sound by its sync point (hit, pass, end of a rise) at the exact sample of a frame, at integer, NTSC and drop-frame rates.
- Applies filtering, pan, distance level, ISO 9613-1 air absorption, reverb, loops and stop-downs, and renders stems.
- Screens for masking between layers, music and voice guides in one-Bark bands.
- Verifies the sync of an encoded or muxed delivery against the stem.
- Checks each file against a licence ledger and prints the credits owed.

## Use cases

- A product advert with picture locked and no effects yet.
- A software or app demo that needs interface sounds which survive the music.
- Effects that "feel late" after export.
- A 29.97 drop-frame broadcast spot whose markers start at 01:00:00;00.
- Clearing a folder of downloaded effects before a commercial delivery.

## Install

Requires [Claude Code](https://code.claude.com/docs/en/setup). The commands use the [`skills` CLI](https://github.com/vercel-labs/skills), which needs Node.js 22.20 or newer.

Every project on this machine:

```bash
npx skills add cbevss/claude-cinematic-sound-design --agent claude-code --global --yes
```

One project (run in the project root):

```bash
npx skills add cbevss/claude-cinematic-sound-design --agent claude-code --yes
```

Without Node.js, clone the repository into your skills folder under the skill's name:

```bash
git clone https://github.com/cbevss/claude-cinematic-sound-design.git ~/.claude/skills/cinematic-sound-design
```

On Windows PowerShell use `git clone https://github.com/cbevss/claude-cinematic-sound-design.git "$HOME\.claude\skills\cinematic-sound-design"`. For a single project, clone into `.claude/skills/cinematic-sound-design` inside it.

Start a new Claude Code session, or run `/reload-skills`, then type `/cinematic-sound-design`.

To update: `npx skills update cinematic-sound-design --global`. To remove: `npx skills remove cinematic-sound-design --global --agent claude-code`.

To install the whole collection, see [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Use

Claude loads the skill when a request is about sound for picture, or you can call it with `/cinematic-sound-design`.

```text
Spot this 30 second cut and give me a spotting sheet with one clear hero moment.
These markers came out of my edit at 29.97 drop-frame. Build the effects stem.
The impact feels late in the exported MP4. Find out why and fix it.
Layer a lid-closing sound that reads as precise and expensive on a phone speaker.
The UI ticks disappear under the music. Which layers are masking them?
Put these two scooter passes at different distances.
Check whether every file in this cue sheet is cleared for a paid advert and write the credits.
```

## Example output

From `python examples/advanced/run.py`, first cue sheet against the corrected one:

| Layer | First pass | Corrected |
|---|---|---|
| `unlock` | masked, 0 % audible at sync | clear, 97 % |
| `bed` | masked, 0 % audible | clear, 70 % |

![Two maps of critical bands against time: the tick is hidden in every band before; after, its two strongest bands are audible](assets/previews/masking-before-after.png)

Drawn by `scripts/render_previews.py masking` (matplotlib 3.11.2) using the same model as `scripts/masking.py`. The percentage is the share of the layer's energy that stays audible, so quiet red cells count for little.

![Spotting sheet table with timecode, type, category, priority, description and layers](assets/previews/spotting-sheet.png)

Drawn by `scripts/render_previews.py sheet` from the spotting output of the same example.

Delivery offsets measured with `scripts/sync_offset.py verify` on FFmpeg 9.1 encodes of that stem: AAC in MP4/M4A, MP3 and Opus, 0 samples; AAC as raw `.aac`, 1024 samples (21.3 ms) late.

## Compatibility

| Item | Status |
|---|---|
| Python 3.13, NumPy 2.5.5, SciPy 1.18.1, soundfile 0.14.0 on Windows 11 | Tested |
| FFmpeg 9.1: decode, mux and delivery check | Tested |
| Python 3.10 to 3.12, older FFmpeg | Documented, not tested |
| DaVinci Resolve marker EDL, Audacity labels | Documented, not tested |
| Linux and macOS | Conceptual |

Details in [references/compatibility.md](references/compatibility.md).

## Requirements

To use the guidance: nothing beyond Claude Code.

To run the scripts: Python 3.10 or newer with `numpy`, `scipy` and `soundfile`; `matplotlib` and `pillow` for preview images; FFmpeg for `sync_offset.py verify` and the last step of the advanced example.

```bash
python -m pip install numpy scipy soundfile
```

## Repository structure

```text
SKILL.md                      the working instructions Claude loads
references/
    fundamentals.md           timebase, tolerances, levels, frequency, masking, space
    workflows.md              spotting, building, conforming, clearance, handoff
    advanced-techniques.md    impacts, whooshes, risers, UI, beds, space, density
    quality-control.md        sign-off checklists and thresholds
    troubleshooting.md        symptom, cause, fix
    compatibility.md          tested versions and measured encoder offsets
    sources.md                research record
scripts/
    spotting.py               shot list or markers to spotting sheet and cue sheet
    mix_layers.py             frame-accurate layer mixer and stem renderer
    masking.py                critical-band masking screen
    sync_offset.py            timebase sums, tolerances, delivery verification
    licence_check.py          ledger check and credit lines
    demo_sfx.py               synthetic placeholder effects
    render_previews.py        spotting sheet, layer and masking images, OGG copy
    sdlib.py                  shared timebase, audio files, anchors
    validate.py               repository structure check
templates/                    rules, cue sheet schema, ledger, shot list, spotting brief
examples/                     basic, intermediate, advanced
tests/                        pytest suite
assets/previews/              output of the scripts above
```

## Testing and validation

The tests cover frame, sample and drop-frame arithmetic with known values and round trips; exact-sample placement measured on impulses; pan, distance, air absorption, reverb and stop-downs; masking on constructed cases; the marker parsers, spotting notes and licence rules; templates against the code; every script's `--help`; both `run.py` examples; and delivery verification against real FFmpeg encodes (skipped when FFmpeg is absent).

```bash
python -m pip install -r tests/requirements.txt
python scripts/validate.py
python -m pytest tests -q
```

CI runs the same two checks on Ubuntu; without FFmpeg the delivery tests skip. Local result on Windows 11, Python 3.13, FFmpeg 9.1 on PATH: 81 passed, 0 failed, 0 skipped. The same suite without FFmpeg on PATH: 78 passed, 3 skipped. Validator: 0 errors, 0 warnings.

Not tested: listening judgements of any kind, a marker export from a real edit system, other operating systems, and the masking model against listeners.

## Troubleshooting

- **Sound is late only in the exported file.** Run `sync_offset.py verify`. Raw `.aac` carries 1024 samples of priming; use MP4, MOV or WAV.
- **A hit sounds late although placed at 0.00 ms.** Check the anchor (`start` on a file with silence at its head) and the spotted frame.
- **`timecode does not exist in drop-frame counting`.** The list is not from a drop-frame timeline, or uses `;` wrongly. Lists that disagree with the declared counting are refused rather than guessed.
- **`missing from the library`.** Name files `<type>_<role>.wav` or edit the rules file.
- **All stems quieter than expected.** The mixer trimmed to hold the ceiling; see `trim_applied_db`.

More in [references/troubleshooting.md](references/troubleshooting.md).

## FAQ

**Does it come with sound effects?** No. It synthesises placeholders so the chain can be tried. Use recordings, a library you are licensed for, or procedural-sound-generation.

**Can Claude hear the result?** No. It can measure placement, peaks and overlap. Taste and weight need a person listening to picture.

**Does it replace a DAW?** No. It produces placed stems and the data to rebuild them; fine editing and the final mix happen elsewhere.

**Why are temp music and voice on `ref_` stems?** So masking is judged against them without their ending up in the effects stem.

**Surround?** Not supported; stems are stereo.

## Known limitations

- The masking screen ignores forward and backward masking, level dependence and spatial release, and has not been validated against listening tests.
- Pan is fixed per cue; no automated movement.
- Reverb is decaying noise, useful for placing sounds, not a model of a room.
- Air absorption equations were taken from secondary transcriptions of ISO 9613-1.
- Drop-frame at 59.94 follows the 29.97 rule scaled; verify against your edit system.
- Preview audio is synthetic.

## Related skills

- [procedural-sound-generation](https://github.com/cbevss/claude-procedural-sound-generation): synthesising effects from code.
- [audio-mastering](https://github.com/cbevss/claude-audio-mastering): loudness, limiting and delivery targets.
- [music-supervision](https://github.com/cbevss/claude-music-supervision): choosing and clearing music.
- [commercial-music-editing](https://github.com/cbevss/claude-commercial-music-editing): cutting and ducking music.
- [seamless-transitions](https://github.com/cbevss/claude-seamless-transitions): the picture side of transitions.
- [cinematic-trailer-editing](https://github.com/cbevss/claude-cinematic-trailer-editing): trailer structure and pacing.

Collection hub: [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Contributing

Corrections and tested improvements are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).

If this skill saves you time, a star helps other people find it.

## License

[MIT](LICENSE). No third-party audio, images or fonts are included.

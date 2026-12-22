# Fundamentals

## Contents

- Timebase
- Sync and its tolerances
- Levels
- Frequency and roles
- Masking
- Space and perspective
- Vocabulary of a spot

## Timebase

A frame rate is a ratio. NTSC-family rates are nominal x 1000/1001.

| Rate | Frame length (ms) | Samples per frame at 48 kHz |
|---|---|---|
| 23.976 (24000/1001) | 41.708 | 2002 |
| 24 | 41.667 | 2000 |
| 25 | 40.000 | 1920 |
| 29.97 (30000/1001) | 33.367 | 1601.6 |
| 30 | 33.333 | 1600 |
| 50 | 20.000 | 960 |
| 59.94 (60000/1001) | 16.683 | 800.8 |
| 60 | 16.667 | 800 |

Sample of a frame: `round(frame * sample_rate / fps)`, computed from the start of the timeline with exact fractions. Never accumulate rounded durations. Ties round up.

**Drop-frame timecode** drops labels, not pictures. At 29.97, labels `;00` and `;01` are skipped at the start of every minute except minutes 0, 10, 20, 30, 40 and 50 (18 per ten minutes); this keeps timecode close to clock time. So 00:00:59;29 is followed by 00:01:00;02, and 01:00:00;00 is frame 107892, not 108000. At 59.94 the scripts skip four labels (`;00` to `;03`) by the same rule; the cited article covers only 29.97, so check 59.94 material against the edit system.

Programme timecode often starts at 01:00:00:00. A marker's frame is its timecode minus the first-frame timecode.

## Sync and its tolerances

Positive offset means sound ahead of picture (the ITU-R sign convention).

| Criterion | Sound early | Sound late | Source |
|---|---|---|---|
| Detectability, mean of viewers | 45 ms | 125 ms | ITU-R BT.1359-1 |
| Acceptability, mean | 90 ms | 185 ms | ITU-R BT.1359-1 |
| Each production stage | 5 ms | 15 ms | EBU R37 |
| End to end at emission | 40 ms | 60 ms | EBU R37 |

These come from broadcast lip-sync and chain tolerances. A sound editor's target is tighter: the designed offset, zero unless chosen, and no added error. BT.1359 also notes that film practice locates sound within half a frame.

Deliberate offsets worth knowing as working habits (not standards): a hard effect on the frame where contact is first visible; with motion blur, the first frame where the object has stopped; if two neighbouring frames both look like contact, take the later.

**Speed of sound** (dry air): `c = 331.32 * sqrt(1 + T/273.15)` m/s, 343.2 m/s at 20 C.

## Levels

- dBFS is relative to digital full scale. +6 dB doubles amplitude; -6 dB halves it. Uncorrelated sounds of equal level add +3 dB, identical ones +6 dB.
- True peak is the reconstructed waveform's peak and can exceed the largest sample. The scripts estimate it by 4x oversampling; that is an estimate, not a certified ITU-R BS.1770 meter.
- Peak is not loudness. A click and a sustained drone at the same peak differ greatly in loudness. Balance by ear; meter the finished mix in audio-mastering.

Starting peak levels for a stem that will sit with music and voice (house values to begin from, adjust by ear):

| Role | Peak (dBFS) |
|---|---|
| Hero hit (sum of layers) | -6 to -3 |
| Supporting hit | -12 to -8 |
| Whoosh, riser | -16 to -9 |
| Interface tick | -30 to -18 |
| Ambience bed | -36 to -24 |

## Frequency and roles

| Region | Holds | Note |
|---|---|---|
| 20 to 60 Hz | Sub drops, chest weight | Absent on phones and most laptops |
| 60 to 120 Hz | Thump of impacts | Keep one owner at a time |
| 120 to 500 Hz | Body, material, warmth | Where mud accumulates |
| 500 Hz to 2 kHz | Character, most of the voice | Leave room under voice-over |
| 2 to 6 kHz | Attack, clicks, presence | The sync cue; fatiguing in excess |
| 6 to 16 kHz | Air, fizz, sheen | Lost first with distance |

The default filters in `templates/spotting-rules.json` follow this: click high-passed at 1.8 kHz, sub low-passed at 120 Hz, beds high-passed at 80 Hz.

## Masking

A loud sound raises the threshold for quieter sounds near it in frequency and time. Simultaneous masking is strongest within a critical band and spreads further upward in frequency than downward, so low, loud material hides more above itself than high material hides below.

- Bark (critical-band rate), arctan form: `z = 13 atan(0.00076 f) + 3.5 atan((f/7500)^2)`.
- ERB of the auditory filter (Glasberg and Moore 1990): `24.7 * (4.37 f_kHz + 1)` Hz, an alternative band scale; the analyser uses Bark.
- Spreading (Schroeder), dz = maskee minus masker in Bark: `15.81 + 7.5 (dz + 0.474) - 17.5 sqrt(1 + (dz + 0.474)^2)` dB.
- How far below the spread masker energy a signal can still be heard depends on the masker: about 5 dB for noise-like maskers, much lower (of the order of 14.5 + z dB) for tonal ones. `masking.py` uses 5 dB by default, the cautious choice for noisy effects; raise `--smr` for tonal maskers such as sustained pads.

The model is a screen. It leaves out forward masking (a loud hit hides detail for some tens of milliseconds after it), backward masking, level dependence, and the release that stereo separation gives.

## Space and perspective

- Point source in free field: `level change = 20 log10(ref / distance)`, -6 dB per doubling. Indoors the fall is smaller beyond the room's critical distance, because reverberation stays roughly constant.
- Air absorption (ISO 9613-1), dB at 20 C and 50 % humidity:

| Distance | Level (re 1 m) | Travel time | 1 kHz | 4 kHz | 8 kHz | 16 kHz |
|---|---|---|---|---|---|---|
| 3 m | -9.5 | 8.7 ms | 0.01 | 0.09 | 0.32 | 1.1 |
| 10 m | -20 | 29 ms | 0.05 | 0.30 | 1.05 | 3.7 |
| 30 m | -29.5 | 87 ms | 0.14 | 0.89 | 3.2 | 11 |
| 100 m | -40 | 291 ms | 0.47 | 3.0 | 11 | 36 |

Indoors and at advert scales, air absorbs almost nothing. What reads as distance is lower level, more reverberant sound relative to direct, a longer gap between picture events and reflections, narrower width, and a low-pass chosen for effect. The standard states 50 Hz to 10 kHz as its range; values above that are extrapolation.

- Reverb time (RT60) is the time to fall 60 dB. Starting points: small dry interior 0.3 to 0.5 s, living room 0.4 to 0.7 s, hall 1.5 to 2.5 s; "trailer" tails longer than any real room. Predelay of 10 to 30 ms keeps the attack clean.
- Constant-power pan: `L = cos(theta)`, `R = sin(theta)`, `theta = (pan + 1) pi/4`, so a centred mono source is -3 dB per side.

## Vocabulary of a spot

| Category | Meaning | Stem |
|---|---|---|
| Hard effect | Synced to a visible action | hard |
| Design effect | Has no literal source: whoosh, riser, braam | design |
| Background | Continuous sound of a place | amb |
| Foley | Performed to picture: cloth, hands, footsteps | foley |
| Interface | Feedback for on-screen UI | ui |

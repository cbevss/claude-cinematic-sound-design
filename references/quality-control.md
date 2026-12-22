# Quality control

Sign off each line or record why not.

## Spotting

- [ ] Picture version, frame rate, drop-frame flag and first-frame timecode written on the sheet.
- [ ] One hero moment named.
- [ ] No more than two priority 1 events within any half second, or the overlap is intentional.
- [ ] Silences listed with a reason.
- [ ] Every shot considered; shots without sound are deliberate.

## Sync

| Check | Threshold |
|---|---|
| Sync point to spotted frame | 0 samples by script; at most half a frame for a deliberate choice |
| Delivered file against stem (`sync_offset.py verify`) | lag within 48 samples (1 ms), correlation at least 0.5 |
| Head clipping warnings from `mix_layers.py` | none, or the loss is inaudible |
| Spot check against picture | first, middle and last hit viewed frame by frame |

## Signal

- [ ] Stems are the full programme length (`frames * sample_rate / fps` samples) and start at frame 0.
- [ ] True-peak estimate at or below -1 dBTP; `trim_applied_db` is 0, or noted.
- [ ] No clicks at cue starts, ends or loop joins (zoom in or listen at each).
- [ ] No DC offset or sub rumble outside sub layers.
- [ ] Mono sum: no element drops noticeably.
- [ ] Sub layers centred and without reverb.

## Clarity

- [ ] `masking.py` run with music and voice guides present.
- [ ] No hero or supporting layer `masked`; every `partial` accepted on purpose.
- [ ] Each layer can be justified by muting it.
- [ ] Repeated events use different takes.

## Rights

- [ ] `licence_check.py --use commercial` (or the true use) exits 0.
- [ ] Credit lines placed where the licence requires, or the sound replaced.
- [ ] No effects stem or library files redistributed where terms forbid it.

## Listening (cannot be scripted)

- [ ] Heard against picture on the target device (phone speaker if that is the audience).
- [ ] Heard at low volume: the hero moment still reads.
- [ ] Heard with voice: no word is covered.
- [ ] Watched by someone who has not seen it: they can say what made each prominent sound.

## Handoff

- [ ] Stems, `placement.json`, cue sheet, spotting sheet, ledger, credits.
- [ ] No music or voice inside `sfx_stem.wav`.
- [ ] Outstanding listening or clearance items written down.

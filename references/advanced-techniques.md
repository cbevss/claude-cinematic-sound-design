# Advanced techniques

Working practice for making a correct stem a good one. Numbers here are starting values to judge by ear, not standards.

## Contents

- Impacts
- Whooshes and passes
- Risers, holes and releases
- Interface sounds
- Beds and location
- Space
- Arranging density

## Impacts

- Build three parts with different sources: **click** (under 30 ms, above 2 kHz: the sync cue), **body** (the material: wood, metal, plastic, glass), **sub** (under 120 Hz, for weight). Add a **tail** only if the shot has room for it.
- Sum the attacks deliberately. All three starting on one sample gives the sharpest hit; delaying body and sub by 5 to 15 ms lets the click read first and sounds heavier.
- Check the sum's polarity at the bottom: two low layers can cancel. Render each alone and together; if the sum is weaker below 120 Hz, offset one by a few milliseconds or drop it.
- Material comes from the body. A luxury product closing is rarely a boom: a short, damped, low-mid "thock" with a quiet click reads as precise; a long ringing tail reads as cheap or enormous.
- For phones, saturate the sub or add an octave above so the pitch is implied by harmonics.
- Pre-lap with a suck-back (a reversed tail ending on the hit) when the picture anticipates; anchor it `end`.

## Whooshes and passes

- Length follows the visible motion: from the frame the movement becomes legible to the frame it leaves or stops. A fast whip is 6 to 12 frames; a heavy camera drift can be two seconds.
- Peak on the frame of closest pass or of the cut. For a transition, the outgoing half carries energy up, the incoming half lets it fall.
- Pan with the object: start on the side it comes from. `pan` in the cue sheet is static, so for a travelling pan render two cues (approach and departure) at different positions with `trim_in_s`/`trim_out_s` and short fades (give both the same `at` and the same `anchor` in seconds, so the halves join on the pass), or pan in the DAW.
- Two passes at different distances and a few frames apart sound like a volume of air; two on the same frame sound like one louder pass.
- End on something when the object arrives: a short soft contact gives the whoosh a destination.

## Risers, holes and releases

- A riser promises an event. No event, no riser.
- Anchor its `end` on the frame where the hole opens, not on the hit, and give it a fast fade (3 ms). If the hole is cut out of a riser that runs to the hit, the loudest frames are lost. Keep it at least 6 dB under the hit's peak.
- Follow with a hole of 2 to 6 frames (80 to 250 ms) across design and ambience. In a voice-led spot keep the hole out of the voice.
- The hit is perceived by contrast. If it must be bigger, first lower the second before it.
- After the hit, let one element decay (sub drop or room tail) and remove the rest, so the next moment starts clean.

## Interface sounds

- Short (30 to 120 ms), quiet, with a definite attack and no reverb unless the interface is shown inside a room.
- Give related actions related pitches: rising for on or forward, falling for off or back.
- Several takes per action, rotated. A tick heard eight times in ten seconds must not be identical.
- Score the important press, not every cursor move.
- Tonal ticks survive under broadband beds; noisy ticks do not. Test against the music, where a pad at 1 to 4 kHz is the usual burial.

## Beds and location

- A bed says where and when. Change it on a location change, and cross-fade over the cut or switch on it; choose, do not drift.
- Silence is a choice to make, not an omission: digital zero between effects sounds like a fault on headphones. A room tone at -36 dBFS removes it.
- Beds in stereo, hard effects mostly narrow: width contrast keeps them apart.
- Under continuous music a subtle bed is inaudible and only adds noise floor. Either raise it and ask the music to leave its band, or delete it. The advanced example shows the first choice.

## Space

- One reverb character per location, shared by everything in it (same `rt60_s`, `predelay_ms`, `seed`), with `wet_db` varying by distance: -18 to -15 close, -12 to -6 far.
- Keep the low end out of the send (`hpf_hz` 250 to 400) or the tail turns to rumble.
- Screen size is not distance. In a macro shot, a 2 cm mechanism should sound close and large: proximity is the point, so keep it dry and give it body.
- Off-screen sounds may be wider, darker and wetter than anything seen.
- Check mono (sum the channels). Phones often play mono or near it; widening tricks can cancel.

## Arranging density

- Murch's observation: about two and a half sounds from the same region of the spectrum can be followed as separate things; around five if they are different in kind. Above that the ear fuses them into texture.
- So assign, per second of picture: one lead, one support, one bed. Rotate who leads.
- Density should move. Ten seconds of constant maximum is heard as noise and leaves nothing for the end card.
- Cut with the music: put designed hits on beats where the picture cut allows, and where it does not, let picture win and move the music edit (commercial-music-editing).

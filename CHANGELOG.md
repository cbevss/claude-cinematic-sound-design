# Changelog

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/).

## [1.0.0] - 2026-12-22

### Added

- SKILL.md with a ten-step spot-to-delivery workflow, rules with reasons, failure table and acceptance criteria.
- `spotting.py`: spotting sheet and cue sheet from shot lists (CSV, JSON) and markers (CSV, marker EDL, Audacity labels).
- `mix_layers.py`: frame-accurate placement by sync anchor, filters, panning, distance and air absorption, reverb, loops, stop-downs, stems and reference stems.
- `masking.py`: critical-band masking screen between layers.
- `sync_offset.py`: timebase conversion, placement, travel time, tolerance judgement and delivery verification.
- `licence_check.py`, `demo_sfx.py`, `render_previews.py` and the shared `sdlib.py`.
- References, templates, three example tiers, previews and tests.

# Sources

| Source | URL | Version or date of the source | Used for | Checked |
|---|---|---|---|---|
| ITU-R BT.1359-1, Relative timing of sound and vision | https://www.itu.int/dms_pubrec/itu-r/rec/bt/R-REC-BT.1359-1-199811-I!!PDF-E.pdf | 1998 | Detectability and acceptability thresholds, sign convention | 2026-12-22 |
| EBU R37, Relative timing of sound and vision | https://tech.ebu.ch/docs/r/r037.pdf | 2007 | Production and emission limits | 2026-12-22 |
| Painter and Spanias, Perceptual coding of digital audio, Proc. IEEE 88(4) | https://www.ee.columbia.edu/~dpwe/e6820/papers/PaintS00-pcpcod.pdf | 2000 | Simultaneous masking, spread of masking, 14.5 + z and about 5 dB offsets | 2026-12-22 |
| J. O. Smith, Bark-scale spreading function as implemented | https://ccrma.stanford.edu/~jos/bosse/Implemented_Model_Spreading_Function.html | Online book | Spreading function formula | 2026-12-22 |
| Bark scale | https://en.wikipedia.org/wiki/Bark_scale | Current page | Arctan Bark formula | 2026-12-22 |
| Equivalent rectangular bandwidth | https://en.wikipedia.org/wiki/Equivalent_rectangular_bandwidth | Current page | Glasberg and Moore ERB formula | 2026-12-22 |
| ISO 9613-1 formulas, sengpielaudio | https://sengpielaudio.com/AirdampingFormula.htm | Current page | Air absorption equations and constants | 2026-12-22 |
| ISO 9613-1 formulas, SonarDocs | https://gorbatschow.github.io/SonarDocs/sound_absorption_air_iso.en | Current page | Cross-check of the same equations | 2026-12-22 |
| Speed of sound | https://en.wikipedia.org/wiki/Speed_of_sound | Current page | Temperature formula | 2026-12-22 |
| SMPTE timecode | https://en.wikipedia.org/wiki/SMPTE_timecode | Current page | Drop-frame rule at 29.97 | 2026-12-22 |
| SciPy, scipy.signal.butter | https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.butter.html | 1.18 | Filter design call | 2026-12-22 |
| SciPy, scipy.signal.resample_poly | https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.resample_poly.html | 1.18 | Resampling and peak estimate | 2026-12-22 |
| FFmpeg filters | https://ffmpeg.org/ffmpeg-filters.html | Current page (9.x) | `adelay` sample syntax | 2026-12-22 |
| Walter Murch, Dense Clarity - Clear Density, Transom Review | https://transom.org/2005/walter-murch/ | 2005 | Density limits and layering | 2026-12-22 |
| Ableton, high-impact sounds for movies and trailers | https://www.ableton.com/en/blog/learn-how-to-make-high-impact-sounds-for-movies-and-trailers/ | Current page | Impact, riser and whoosh practice | 2026-12-22 |
| Freesound help and FAQ | https://freesound.org/help/faq/ | Current page | CC0, BY, BY-NC, Sampling+ terms | 2026-12-22 |
| Creative Commons BY 4.0 legal code | https://creativecommons.org/licenses/by/4.0/legalcode.en | 4.0 | Section 3(a): what a credit must contain | 2026-12-22 |
| Creative Commons CC0 1.0 deed | https://creativecommons.org/publicdomain/zero/1.0/ | 1.0 | CC0 permissions | 2026-12-22 |
| Sonniss GameAudioGDC bundle licence | https://sonniss.com/gdc-bundle-license/ | 2.0 | Library terms | 2026-12-22 |
| Pixabay content licence summary | https://pixabay.com/service/license-summary/ | Current page | Library terms | 2026-12-22 |
| Universal Category System | https://universalcategorysystem.com/ | 8.2.1 | Library naming | 2026-12-22 |
| Audacity manual, importing and exporting labels | https://manual.audacityteam.org/man/importing_and_exporting_labels.html | Current page | Label file format | 2026-12-22 |
| Apple QuickTime File Format, audio priming and encoder delay in AAC | https://developer.apple.com/documentation/quicktime-file-format/appendix_g_audio_priming_handling_encoder_delay_in_aac.md | Current page | AAC priming, 2112-sample historical figure, edit lists | 2026-12-22 |
| chapterize, converter for DaVinci Resolve marker EDL | https://github.com/shellshape/chapterize | Current README | Marker EDL line layout | 2026-12-22 |

## Notes on confidence

- The ISO 9613-1 equations were taken from two secondary transcriptions and agree with each other in structure; the standard itself was not consulted, and computed values were not checked against its tables.
- Spreading function: the cited page gives the formula for a distance in Bark without naming its sign; the direction used here (positive above the masker) follows Painter and Spanias and is what makes masking spread upward.
- The Resolve EDL layout comes from a third-party tool's example, not from Blackmagic documentation; see compatibility.md.

#!/usr/bin/env python3
"""Draw a spotting sheet, a layered stem view and a masking map from real project files.

    sheet    spotting.json  -> table image
    layers   cue sheet      -> one waveform per cue against the frame timeline, plus the summed stem
    masking  cue sheets     -> for one layer, which critical bands stay audible around its sync point
    audio    a WAV stem     -> an OGG Vorbis listening copy

Example:
    python render_previews.py layers cues.json --out stem.png
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import masking
import mix_layers
import sdlib
from sdlib import SoundError

COLOURS = {"hard": "#c2410c", "design": "#1d4ed8", "amb": "#15803d", "ui": "#7e22ce", "sfx": "#334155"}


def _pyplot():
    try:
        import matplotlib
    except ImportError as exc:
        raise SoundError("matplotlib is required for previews: python -m pip install matplotlib") from exc
    matplotlib.use("Agg")
    from matplotlib import pyplot
    return pyplot


def _save(figure, out: Path, plt) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(out, dpi=100, metadata={"Software": None})
    plt.close(figure)
    try:  # palette PNG: a third of the size, no visible change in flat graphics
        from PIL import Image
        with Image.open(out) as image:
            image.convert("RGB").quantize(colors=128).save(out, optimize=True)
    except ImportError:
        pass


def draw_sheet(spotting_json: Path, out: Path) -> None:
    plt = _pyplot()
    data = sdlib.load_json(spotting_json)
    columns = ("timecode", "type", "category", "priority", "description", "layers")
    widths = (0.12, 0.09, 0.11, 0.07, 0.40, 0.21)
    rows = [[str(e[c]) for c in columns] for e in data["events"]]
    figure = plt.figure(figsize=(9.6, 1.1 + 0.36 * (len(rows) + 1)))
    axis = figure.add_axes([0.01, 0.01, 0.98, 0.86])
    axis.axis("off")
    table = axis.table(cellText=rows, colLabels=[c.title() for c in columns], colWidths=widths,
                       cellLoc="left", bbox=[0, 0, 1, 1])
    table.auto_set_font_size(False)
    table.set_fontsize(8.5)
    for (row, _), cell in table.get_celld().items():
        cell.set_edgecolor("#cbd5e1")
        if row == 0:
            cell.set_facecolor("#0f172a")
            cell.get_text().set_color("white")
        elif data["events"][row - 1]["priority"] == 1:
            cell.set_facecolor("#ffedd5")
    figure.text(0.01, 0.93, f"Spotting sheet: {data['title']}  (frame rate {float(sdlib.parse_fps(data['fps'])):.3f};"
                " shaded rows are priority 1)", fontsize=11, fontweight="bold")
    _save(figure, out, plt)


def draw_layers(cue_sheet: Path, out: Path) -> None:
    plt = _pyplot()
    np = sdlib.np_module()
    sheet = mix_layers.load_sheet(cue_sheet)
    stems, placement, layers = mix_layers.render(sheet, keep_layers=True)
    delivered = sum(s for n, s in stems.items() if not mix_layers.is_reference(n))
    rows = [(r["id"], r["stem"], layers[r["id"]], r["anchor_sample"]) for r in placement
            if not mix_layers.is_reference(r["stem"])]
    rows.append(("sfx_stem (sum)", "sfx", delivered, None))
    figure, axes = plt.subplots(len(rows), 1, figsize=(9.6, 0.52 * len(rows) + 1.1), sharex=True)
    anchors = sorted({r["anchor_sample"] / sheet.sr for r in placement
                      if not mix_layers.is_reference(r["stem"]) and r["anchor_sample"] > 0})
    columns = 1400
    step = sheet.length // columns
    time = np.arange(columns) * step / sheet.sr
    for axis, (name, stem, audio, anchor) in zip(axes, rows):
        block = np.max(np.abs(audio[: step * columns]), axis=1).reshape(columns, step).max(axis=1)
        shape = block / max(float(block.max()), 1e-9)  # each row scaled to its own peak
        axis.fill_between(time, -shape, shape, color=COLOURS.get(stem, "#334155"), linewidth=0.4)
        for moment in anchors:
            axis.axvline(moment, color="#94a3b8", linewidth=0.6, zorder=0)
        if anchor is not None:
            axis.axvline(anchor / sheet.sr, color="black", linewidth=1.2)
        peak = sdlib.gain_to_db(float(np.max(np.abs(audio))))
        axis.set_yticks([])
        axis.set_ylabel(f"{name}\n{peak:.0f} dBFS", rotation=0, ha="right", va="center", fontsize=7.5)
        axis.set_ylim(-1.1, 1.1)
        for side in ("top", "right", "left"):
            axis.spines[side].set_visible(False)
    top = axes[0].secondary_xaxis("top")
    top.set_xticks(anchors)
    labels = [sdlib.frame_to_timecode(
        sdlib.sample_to_frame(int(round(a * sheet.sr)), sheet.fps, sheet.sr) + sheet.start_frame,
        sheet.fps, sheet.drop) for a in anchors]
    crowd = [sum(r["anchor_sample"] / sheet.sr == a for r in placement) for a in anchors]
    kept = []
    for i in sorted(range(len(anchors)), key=lambda i: (-crowd[i], i)):  # the busiest moments keep their label
        if any(abs(anchors[i] - other) < 0.03 * sheet.length / sheet.sr for other in kept):
            labels[i] = ""
        else:
            kept.append(anchors[i])
    top.set_xticklabels(labels, fontsize=7, rotation=30, ha="left")
    axes[-1].set_xlabel("seconds (black line: the layer's sync point; grey: all sync points; rows scaled to own peak)",
                        fontsize=8)
    axes[-1].tick_params(axis="x", labelsize=8)
    figure.subplots_adjust(left=0.13, right=0.98, top=1 - 0.75 / (0.52 * len(rows) + 1.1), bottom=0.07, hspace=0.12)
    figure.suptitle(sheet.title, fontsize=10, x=0.01, ha="left")
    _save(figure, out, plt)


def draw_masking(sheets: list[Path], layer: str, out: Path) -> None:
    plt = _pyplot()
    np = sdlib.np_module()
    from matplotlib.colors import ListedColormap
    figure, axes = plt.subplots(1, len(sheets), figsize=(9.6, 3.6), sharey=True, squeeze=False)
    for axis, path in zip(axes[0], sheets):
        sheet = mix_layers.load_sheet(path)
        _, placement, layers = mix_layers.render(sheet, keep_layers=True)
        record = next((r for r in placement if r["id"] == layer), None)
        if record is None:
            raise SoundError(f"no cue with id {layer!r} in {path.name}")
        energy = {n: masking.band_energy(a, sheet.sr) for n, a in layers.items()}
        excitation = {n: e @ masking.spread_matrix().T for n, e in energy.items()}
        others = sum(v for n, v in excitation.items() if n != layer)
        target = energy[layer]
        present = target > 10 ** (-70 / 10)
        audible = present & (target > others * 10 ** (-5 / 10))
        image = np.where(audible, 2, np.where(present, 1, 0))
        centre = record["anchor_sample"] // masking.HOP
        first, last = max(0, centre - 20), centre + 30
        ms = (np.arange(first, last) * masking.HOP - record["anchor_sample"]) * 1000 / sheet.sr
        axis.imshow(image[first:last].T, origin="lower", aspect="auto", interpolation="nearest",
                    cmap=ListedColormap(["#f1f5f9", "#dc2626", "#16a34a"]), vmin=0, vmax=2,
                    extent=[ms[0], ms[-1], 0, masking.BANDS])
        result = next(r for r in masking.analyse_sheet(sheet) if r["layer"] == layer)
        axis.set_title(f"{path.name}: '{layer}' {result['verdict']}, "
                       f"{result['audible_at_sync']:.0%} audible at sync", fontsize=9)
        axis.axvline(0, color="black", linewidth=1)
        axis.set_xlabel("ms from sync point", fontsize=8)
        axis.tick_params(labelsize=8)
    edges = masking.band_edges_hz(sdlib.DEFAULT_SR)
    ticks = list(range(0, masking.BANDS, 4))
    axes[0][0].set_yticks(ticks)
    axes[0][0].set_yticklabels([f"{edges[b][0]:.0f} Hz" for b in ticks], fontsize=8)
    figure.text(0.01, 0.02, "green: audible over the other layers   red: hidden   pale: layer absent",
                fontsize=8)
    figure.subplots_adjust(left=0.08, right=0.99, top=0.91, bottom=0.17, wspace=0.05)
    _save(figure, out, plt)


def write_ogg(wav: Path, out: Path) -> None:
    """A small listening copy. Written in blocks: one large Vorbis write failed with libsndfile 1.2.2."""
    sf = sdlib.soundfile_module()
    data = sdlib.read_audio(wav)
    out.parent.mkdir(parents=True, exist_ok=True)
    channels = data.shape[1]
    with sf.SoundFile(out, "w", sdlib.DEFAULT_SR, channels, format="OGG", subtype="VORBIS") as handle:
        for start in range(0, len(data), 4096):
            handle.write(data[start:start + 4096])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Draw spotting, stem and masking previews.")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("sheet", help="table image from spotting.json")
    p.add_argument("spotting_json")
    p = sub.add_parser("layers", help="layered waveform from a cue sheet")
    p.add_argument("cue_sheet")
    p = sub.add_parser("masking", help="audibility map of one layer in one or more cue sheets")
    p.add_argument("cue_sheets", nargs="+")
    p.add_argument("--layer", required=True, help="cue id to examine")
    p = sub.add_parser("audio", help="OGG Vorbis listening copy of a stem")
    p.add_argument("wav")
    for command in sub.choices.values():
        command.add_argument("--out", required=True, help="file to write")
    args = parser.parse_args(argv)
    try:
        if args.command == "sheet":
            draw_sheet(Path(args.spotting_json), Path(args.out))
        elif args.command == "layers":
            draw_layers(Path(args.cue_sheet), Path(args.out))
        elif args.command == "audio":
            write_ogg(Path(args.wav), Path(args.out))
        else:
            draw_masking([Path(p) for p in args.cue_sheets], args.layer, Path(args.out))
    except SoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

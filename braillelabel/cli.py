"""Command line: translate, make, batch, presets, ranges, demo."""

import argparse
import csv
import os
import re
import sys
from decimal import ROUND_HALF_UP, Decimal

from . import dims
from .braille import dots_report, to_unicode, translate
from .errors import BrlError
from .layout import build_layout
from .mesh import write_stl
from .svg import write_svg

ID_PATTERN = re.compile(r"[A-Za-z0-9_-]+")
SAMPLES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "samples")


def fmt1(value):
    """Format with one decimal, rounding half up (14.35 gives 14.4)."""
    return str(Decimal(repr(round(value, 6))).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def summary_line(layout, stl_path):
    return (f"{layout.text}  {layout.braille}  {plural(layout.cells_max, 'cell')}, "
            f"{plural(len(layout.lines), 'line')}, plate {fmt1(layout.width)} x "
            f"{fmt1(layout.height)} x {fmt1(layout.thickness)} mm, {len(layout.dots)} dots "
            f"-> {stl_path}")


def join_path(folder, name):
    """Join with a forward slash so output looks the same on every system."""
    return f"{folder.rstrip('/' + os.sep)}/{name}" if folder else name


# ---------- option handling ----------

def add_dimension_options(sub):
    sub.add_argument("--preset", help="preset name (see the presets command)")
    sub.add_argument("--dot-base", type=float, dest="base", help="dot base diameter, mm")
    sub.add_argument("--dot-height", type=float, dest="height", help="dot height, mm")
    sub.add_argument("--dot-pitch", type=float, dest="dot_pitch", help="dot spacing in a cell, mm")
    sub.add_argument("--cell-pitch", type=float, dest="cell_pitch", help="cell spacing, mm")
    sub.add_argument("--line-pitch", type=float, dest="line_pitch", help="line spacing, mm")


def add_plate_options(sub):
    sub.add_argument("--max-cells", type=int, dest="max_cells", help="cells per line (default 20)")
    sub.add_argument("--max-lines", type=int, dest="max_lines", help="lines per label (default 4)")
    sub.add_argument("--margin", type=float, help="plate margin, mm (default 4)")
    sub.add_argument("--thickness", type=float, help="plate thickness, mm (default 2)")


def params_from_args(args, check=True):
    custom = {k: getattr(args, k, None) for k in dims.DIM_NAMES}
    others = {k: getattr(args, k, None) for k in dims.OTHER_NAMES}
    has_custom = any(v is not None for v in custom.values())
    params = dims.resolve(args.preset, custom, others)
    if check:
        dims.validate(params, has_custom)
    return params


# ---------- commands ----------

def cmd_translate(args):
    cells = translate(args.text)
    print(to_unicode(cells))
    if args.dots:
        print(dots_report(cells))
    return 0


def cmd_make(args):
    params = params_from_args(args)
    layout = build_layout(args.text, params)
    write_stl(layout, args.output)
    if args.svg:
        write_svg(layout, args.svg)
    print(summary_line(layout, args.output))
    return 0


def read_csv_rows(path):
    """Return (id, text) rows. Raise BRL015 for a bad header. OSError means unreadable."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        names = reader.fieldnames or []
        if "id" not in names or "text" not in names:
            raise BrlError("BRL015", "CSV needs the header columns id and text")
        return [(row["id"] or "", row["text"] or "") for row in reader]


def cmd_batch(args):
    params = params_from_args(args)
    rows = read_csv_rows(args.file)
    seen, errors, layouts = set(), [], []
    for number, (ident, text) in enumerate(rows, start=1):
        try:
            if not ID_PATTERN.fullmatch(ident):
                raise BrlError("BRL015", f"id {ident!r} must use only A-Z, a-z, 0-9, _ and -")
            if ident in seen:
                raise BrlError("BRL015", f"duplicate id {ident!r}")
            seen.add(ident)
            layouts.append((ident, build_layout(text, params)))
        except BrlError as err:
            errors.append(f"row {number} ({ident or 'no id'}): {err}")
    if errors:
        for line in errors:
            print(line, file=sys.stderr)
        print(f"{len(errors)} of {len(rows)} rows have errors; nothing written", file=sys.stderr)
        return 1
    os.makedirs(args.output, exist_ok=True)
    for ident, layout in layouts:
        stl_path = join_path(args.output, ident + ".stl")
        write_stl(layout, stl_path)
        write_svg(layout, join_path(args.output, ident + ".svg"))
        print(summary_line(layout, stl_path))
    print(f"{len(layouts)} labels written")
    return 0


def cmd_presets(args):
    print(f"{'preset':<12}{'base':>6}{'height':>8}{'dot pitch':>11}{'cell pitch':>12}"
          f"{'line pitch':>12}  source")
    for name, p in dims.PRESETS.items():
        tag = name + (" *" if name == dims.DEFAULT_PRESET else "")
        print(f"{tag:<12}{p.base:>6.2f}{p.height:>8.2f}{p.dot_pitch:>11.2f}{p.cell_pitch:>12.2f}"
              f"{p.line_pitch:>12.2f}  {dims.PRESET_SOURCES[name]}")
    print("* default. All sizes in mm.")
    return 0


def cmd_ranges(args):
    params = params_from_args(args, check=False)
    print(f"Dimensions of {params.name} against 2010 ADA Standards Table 703.3.1 (mm)")
    for key, value, lo, hi, state in dims.ada_report(params):
        print(f"{key:<11}{value:>7.2f}   {lo}..{hi}   {state}")
    return 0


def cmd_demo(args, outdir="demo-out"):
    ada = dims.PRESETS[dims.DEFAULT_PRESET]
    rows = read_csv_rows(os.path.join(SAMPLES_DIR, "labels.csv"))
    jobs = [(ident, text, ada) for ident, text in rows]
    jobs += [(f"room-101-{name}", "Room 101", p) for name, p in dims.PRESETS.items()]
    os.makedirs(outdir, exist_ok=True)
    for ident, text, params in jobs:
        layout = build_layout(text, params)
        stl_path = join_path(outdir, ident + ".stl")
        write_stl(layout, stl_path)
        write_svg(layout, join_path(outdir, ident + ".svg"))
        print(summary_line(layout, stl_path))
    print(f"{len(jobs)} labels written ({len(rows)} rows with ada-2010, "
          f"Room 101 with each of {len(dims.PRESETS)} presets)")
    return 0


# ---------- entry point ----------

def build_parser():
    parser = argparse.ArgumentParser(prog="braillelabel",
                                     description="Braille labels as STL plates and SVG previews.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("translate", help="print the Unicode braille for a text")
    p.add_argument("text")
    p.add_argument("--dots", action="store_true", help="also print dot numbers per cell")
    p.set_defaults(func=cmd_translate)

    p = sub.add_parser("make", help="write one label as STL (and SVG)")
    p.add_argument("text")
    p.add_argument("-o", "--output", required=True, help="output STL file")
    p.add_argument("--svg", help="output SVG file")
    add_dimension_options(p)
    add_plate_options(p)
    p.set_defaults(func=cmd_make)

    p = sub.add_parser("batch", help="write a label for each row of a CSV file (id,text)")
    p.add_argument("file")
    p.add_argument("-o", "--output", required=True, help="output folder")
    add_dimension_options(p)
    add_plate_options(p)
    p.set_defaults(func=cmd_batch)

    p = sub.add_parser("presets", help="list the dot presets")
    p.set_defaults(func=cmd_presets)

    p = sub.add_parser("ranges", help="compare dimensions with ADA Table 703.3.1")
    add_dimension_options(p)
    p.set_defaults(func=cmd_ranges, **{k: None for k in dims.OTHER_NAMES})

    p = sub.add_parser("demo", help="write the sample labels to demo-out/")
    p.set_defaults(func=cmd_demo)
    return parser


def main(argv=None):
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exit_request:        # argparse: 2 for usage errors, 0 for --help
        return exit_request.code if isinstance(exit_request.code, int) else 2
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    try:
        return args.func(args)
    except BrlError as err:
        print(err, file=sys.stderr)
        return 1
    except (OSError, UnicodeDecodeError, csv.Error) as err:
        print(f"file error: {err}", file=sys.stderr)
        return 2

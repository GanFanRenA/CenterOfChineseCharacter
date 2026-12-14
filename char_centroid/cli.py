"""Command-line interface for char_centroid."""
from __future__ import annotations

import argparse
import pathlib
import sys

from . import __version__, ALGORITHM_VERSION
from . import compute as computemod
from . import font as fontmod
from . import validate as validatemod

_PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_FONTS = _PROJECT_ROOT / "assets" / "fonts"
DEFAULT_OUT = _PROJECT_ROOT / "output"


def _add_font_args(sp, with_charset=False):
    sp.add_argument("--font", default=None,
                    help="font id, directory, or font-manifest.json path")
    sp.add_argument("--fonts", type=pathlib.Path, default=DEFAULT_FONTS,
                    help="fonts root (default: assets/fonts)")
    sp.add_argument("--out", type=pathlib.Path, default=DEFAULT_OUT,
                    help="output root (default: output)")
    sp.add_argument("--all", action="store_true",
                    help="process every discovered font")
    if with_charset:
        sp.add_argument("--charset", type=pathlib.Path, default=None,
                        help="optional charset file (UTF-8, one char per line)")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="char_centroid",
        description="Compute the ink centroid of every Han glyph in a pinned font.",
    )
    parser.add_argument("--version", action="version",
                        version=f"char_centroid {__version__} ({ALGORITHM_VERSION})")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sp_c = sub.add_parser("compute", help="compute centroids for a font")
    _add_font_args(sp_c, with_charset=True)
    sp_v = sub.add_parser("validate", help="run acceptance checks for a font")
    _add_font_args(sp_v)
    sp_l = sub.add_parser("list-fonts", help="list discovered fonts")
    sp_l.add_argument("--fonts", type=pathlib.Path, default=DEFAULT_FONTS)

    args = parser.parse_args(argv)

    if args.cmd == "list-fonts":
        specs = fontmod.discover_fonts(args.fonts)
        if not specs:
            print(f"no fonts under {args.fonts}")
            return 1
        for s in specs:
            print(f"{s.id}\tfamily={s.manifest.get('family')}\tweight={s.weight}\t{s.file_path.name}")
        return 0

    try:
        if args.cmd == "compute":
            return computemod.run(args)
        if args.cmd == "validate":
            return validatemod.run(args)
    except fontmod.FontError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    return 2

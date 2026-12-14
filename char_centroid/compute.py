"""Compute the ink centroid of every Han glyph in a font and write outputs."""
from __future__ import annotations

import datetime
import pathlib
import sys

import numpy as np

from . import __version__, ALGORITHM_VERSION, PPEM
from . import charset as charsetmod
from . import font as fontmod
from . import io
from . import render as rendermod

CENTROID_HEADER = [
    "char",
    "codepoint",
    "glyph_id",
    "advance_em",
    "x_center_pct",
    "y_baseline_pct",
    "y_center_pct",
    "ink_area_em2",
]
EXCEPTION_HEADER = ["char", "codepoint", "glyph_id", "reason"]


def _fmt_centroid(r):
    return [
        r["char"],
        r["codepoint"],
        r["glyph_id"],
        f"{r['advance_em']:.4f}",
        f"{r['x_center_pct']:.4f}",
        f"{r['y_baseline_pct']:.4f}",
        f"{r['y_center_pct']:.4f}",
        f"{r['ink_area_em2']:.4f}",
    ]


def _fmt_exception(r):
    return [r["char"], r["codepoint"], r["glyph_id"], r["reason"]]


def _stat(values):
    a = np.asarray(values, dtype=np.float64)
    return {
        "n": int(a.size),
        "mean": float(a.mean()),
        "std": float(a.std()),
        "min": float(a.min()),
        "max": float(a.max()),
    }


def _top(rows, key, n=10):
    order = sorted(rows, key=lambda r: -abs(r[key]))[:n]
    return [{"char": r["char"], "codepoint": r["codepoint"], key: round(r[key], 4)} for r in order]


def compute_one(spec: fontmod.FontSpec, out_root: pathlib.Path, charset_path=None, log=print):
    facts = fontmod.verify_font(spec)
    log(f"[compute] {spec.id}: font verified "
        f"(sha256 {facts['sha256'][:12]}..., upem {facts['units_per_em']})")

    renderer = rendermod.Renderer(spec.file_path, spec.weight, PPEM)
    char_glyph = renderer.char_glyph_map()

    if charset_path is not None:
        chars = charsetmod.read_charset_file(charset_path)
        codepoints = [ord(ch) for ch in chars]
        charset_source = str(charset_path)
    else:
        codepoints = charsetmod.default_han_codepoints(char_glyph.keys())
        charset_source = "font-cmap"

    em_center = spec.em_center_pct
    rows = []
    exceptions = []
    xs, ys, ybs, areas = [], [], [], []

    total = len(codepoints)
    for i, cp in enumerate(codepoints, 1):
        ch = chr(cp)
        gid = char_glyph.get(cp)
        codepoint_str = f"U+{cp:04X}"
        if gid is None or gid == 0:
            exceptions.append(
                {"char": ch, "codepoint": codepoint_str, "glyph_id": "", "reason": "no_glyph"}
            )
            continue
        res = renderer.render(ch)
        if res is None:
            exceptions.append(
                {"char": ch, "codepoint": codepoint_str, "glyph_id": str(gid), "reason": "empty_bitmap"}
            )
            continue
        x, yb, yc, area = rendermod.to_percents(res, em_center)
        rows.append(
            {
                "char": ch,
                "codepoint": codepoint_str,
                "glyph_id": gid,
                "advance_em": res["advance"] / PPEM,
                "x_center_pct": x,
                "y_baseline_pct": yb,
                "y_center_pct": yc,
                "ink_area_em2": area,
            }
        )
        xs.append(x)
        ys.append(yc)
        ybs.append(yb)
        areas.append(area)
        if i % 2000 == 0 or i == total:
            log(f"[compute] {spec.id}: {i}/{total} "
                f"({len(rows)} ok, {len(exceptions)} exceptions)")

    out_dir = out_root / spec.id
    io.write_csv(out_dir / "centroids.csv", CENTROID_HEADER, rows, _fmt_centroid)
    io.write_csv(out_dir / "exceptions.csv", EXCEPTION_HEADER, exceptions, _fmt_exception)

    summary = _build_summary(spec, total, rows, exceptions, xs, ys, ybs, areas)
    io.write_json(out_dir / "summary.json", summary)
    io.write_json(out_dir / "run.json", _build_run(spec, facts, charset_source, charset_path, total, rows, exceptions))
    return summary


def _build_summary(spec, total, rows, exceptions, xs, ys, ybs, areas):
    return {
        "font_id": spec.id,
        "total_input": total,
        "ok": len(rows),
        "exceptions": len(exceptions),
        "x_center_pct": _stat(xs) if xs else None,
        "y_center_pct": _stat(ys) if ys else None,
        "y_baseline_pct": _stat(ybs) if ybs else None,
        "ink_area_em2": _stat(areas) if areas else None,
        "top_x": _top(rows, "x_center_pct"),
        "top_y": _top(rows, "y_center_pct"),
    }


def _build_run(spec, facts, charset_source, charset_path, total, rows, exceptions):
    import freetype

    return {
        "algorithm_version": ALGORITHM_VERSION,
        "program_version": __version__,
        "timestamp": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "font": {
            "id": facts["id"],
            "family": facts["family"],
            "style": facts["style"],
            "weight": facts["weight"],
            "variable": facts["variable"],
            "file": facts["file"],
            "sha256": facts["sha256"],
            "version": spec.manifest.get("version"),
        },
        "render": {
            "engine": "freetype-py",
            "freetype_version": ".".join(map(str, freetype.version())),
            "ppem": PPEM,
            "hinting": False,
            "autohint": False,
            "mode": "grayscale",
        },
        "charset": {
            "source": charset_source,
            "file": str(charset_path) if charset_path else None,
            "expected_count": total,
            "ok": len(rows),
            "exceptions": len(exceptions),
        },
        "reference": {
            "x_reference": "advance-box horizontal center",
            "y_reference": "baseline (positive up)",
            "y_center_reference": "ideographic em-box vertical center",
            "em_box_center_pct": spec.em_center_pct,
        },
        "environment": {
            "python": sys.version.split()[0],
            "numpy": np.__version__,
        },
    }


def run(args):
    if args.all:
        specs = fontmod.discover_fonts(args.fonts)
        if not specs:
            raise fontmod.FontError(f"no fonts under {args.fonts}")
    else:
        specs = [fontmod.resolve_font(args.font, args.fonts)]

    out_root = pathlib.Path(args.out)
    index_path = out_root / "index.json"
    index = {}
    if index_path.exists():
        try:
            index = io.read_json(index_path)
        except Exception:
            index = {}

    for spec in specs:
        summary = compute_one(spec, out_root, args.charset)
        index[spec.id] = {
            "family": spec.manifest.get("family"),
            "weight": spec.weight,
            "han_count": summary["ok"],
            "updated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "output_dir": spec.id,
        }
        print(f"[compute] {spec.id}: done ({summary['ok']} characters, "
              f"{summary['exceptions']} exceptions)")

    io.write_json(index_path, index)
    return 0

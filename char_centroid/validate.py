"""Acceptance checks: golden values, resolution convergence, output integrity."""
from __future__ import annotations

import csv
import pathlib

from . import PPEM
from . import font as fontmod
from . import io
from . import render as rendermod

# (char, x_center_pct, y_baseline_pct) from the pinned font at 256 ppem.
# Golden values are font-specific: only fonts listed here get a golden check.
GOLDEN_BY_FONT = {
    "noto-sans-sc-400": [
        ("中", -0.053, 42.212),
        ("永", -1.951, 34.798),
        ("卜", -0.136, 38.325),
        ("下", 3.313, 50.046),
        ("心", -1.352, 27.937),
        ("一", 0.192, 39.014),
        ("书", 6.983, 41.434),
        ("厂", -14.710, 52.276),
        ("飞", 14.003, 44.864),
    ],
}
CONVERGENCE_CHARS = list("中永卜下心一人刀力木书山")
GOLDEN_TOL = 0.01
CONVERGENCE_TOL = 0.02


def _measure(renderer, ch, em_center):
    res = renderer.render(ch)
    if res is None:
        return None
    return rendermod.to_percents(res, em_center)


def _check(name, passed, **detail):
    return {"name": name, "pass": bool(passed), **detail}


def run(args):
    if args.all:
        specs = fontmod.discover_fonts(args.fonts)
        if not specs:
            raise fontmod.FontError(f"no fonts under {args.fonts}")
    else:
        specs = [fontmod.resolve_font(args.font, args.fonts)]

    out_root = pathlib.Path(args.out)
    overall = True
    for spec in specs:
        checks = _validate_font(spec, out_root)
        ok = all(c["pass"] for c in checks)
        overall = overall and ok
        io.write_json(
            out_root / spec.id / "validation.json",
            {"status": "pass" if ok else "fail", "checks": checks},
        )
        print(f"[validate] {spec.id}: {'PASS' if ok else 'FAIL'}")
    return 0 if overall else 3


def _validate_font(spec, out_root):
    checks = []

    try:
        facts = fontmod.verify_font(spec)
    except Exception as exc:
        checks.append(_check("font_sha256", False, detail=str(exc)))
        return checks
    checks.append(_check("font_sha256", True, detail=facts["sha256"][:12] + "..."))

    em_center = spec.em_center_pct

    # Golden values at production resolution (only for fonts that define them).
    renderer = rendermod.Renderer(spec.file_path, spec.weight, PPEM)
    golden = GOLDEN_BY_FONT.get(spec.id)
    if golden is None:
        checks.append(_check("golden_centroids", True, skipped=True,
                             detail="no golden values defined for this font"))
    else:
        max_golden = 0.0
        golden_present = True
        golden_rows = []
        for ch, gx, gy in golden:
            m = _measure(renderer, ch, em_center)
            if m is None:
                golden_present = False
                golden_rows.append({"char": ch, "detail": "empty"})
                continue
            x, yb, _yc, _area = m
            dx, dy = abs(x - gx), abs(yb - gy)
            max_golden = max(max_golden, dx, dy)
            golden_rows.append(
                {"char": ch, "x": round(x, 4), "y_baseline": round(yb, 4),
                 "dx": round(dx, 4), "dy": round(dy, 4)}
            )
        checks.append(
            _check(
                "golden_centroids",
                golden_present and max_golden <= GOLDEN_TOL,
                max_abs_diff_pct_em=round(max_golden, 4),
                tolerance_pct_em=GOLDEN_TOL,
                rows=golden_rows,
            )
        )

    # Resolution convergence 256 vs 512 ppem.
    r512 = rendermod.Renderer(spec.file_path, spec.weight, 512)
    max_conv = 0.0
    conv_missing = False
    conv_rows = []
    for ch in CONVERGENCE_CHARS:
        a = _measure(renderer, ch, em_center)
        c = _measure(r512, ch, em_center)
        if a is None or c is None:
            conv_missing = True
            conv_rows.append({"char": ch, "detail": "empty"})
            continue
        dx, dy = abs(a[0] - c[0]), abs(a[1] - c[1])
        max_conv = max(max_conv, dx, dy)
        conv_rows.append(
            {"char": ch, "x_256": round(a[0], 4), "x_512": round(c[0], 4),
             "y_256": round(a[1], 4), "y_512": round(c[1], 4),
             "dx": round(dx, 4), "dy": round(dy, 4)}
        )
    checks.append(
        _check(
            "resolution_convergence_256_vs_512",
            (not conv_missing) and max_conv <= CONVERGENCE_TOL,
            max_abs_diff_pct_em=round(max_conv, 4),
            tolerance_pct_em=CONVERGENCE_TOL,
            rows=conv_rows,
        )
    )

    # Output integrity against run.json.
    checks.extend(_check_outputs(spec, out_root))
    return checks


def _check_outputs(spec, out_root):
    d = out_root / spec.id
    run_path = d / "run.json"
    centroids_path = d / "centroids.csv"
    exceptions_path = d / "exceptions.csv"

    if not run_path.exists() or not centroids_path.exists():
        return [_check("output_files", False, detail="run.json or centroids.csv missing")]

    run = io.read_json(run_path)
    expected_ok = int(run["charset"]["ok"])
    expected_exc = int(run["charset"]["exceptions"])

    with open(centroids_path, "r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    with open(exceptions_path, "r", encoding="utf-8-sig", newline="") as fh:
        exc_rows = list(csv.DictReader(fh))

    codepoints = [r["codepoint"] for r in rows]
    unique = len(set(codepoints)) == len(codepoints)

    bad = 0
    for r in rows:
        try:
            x = float(r["x_center_pct"])
            yb = float(r["y_baseline_pct"])
            area = float(r["ink_area_em2"])
        except (TypeError, ValueError):
            bad += 1
            continue
        if not (-100.0 < x < 100.0 and -100.0 < yb < 100.0 and 0.0 < area <= 1.0):
            bad += 1

    return [
        _check("output_row_count", len(rows) == expected_ok,
               rows=len(rows), expected=expected_ok),
        _check("output_exception_count", len(exc_rows) == expected_exc,
               rows=len(exc_rows), expected=expected_exc),
        _check("output_unique_codepoints", unique),
        _check("output_value_ranges", bad == 0, out_of_range=bad),
    ]

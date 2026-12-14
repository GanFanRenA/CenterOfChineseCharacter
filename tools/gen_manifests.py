"""Generate font-manifest.json for font directories that lack one.

Usage:  python tools/gen_manifests.py [--force] [--fonts assets/fonts]

Reads each *.ttf/*.otf/*.ttc under a font directory via fontTools and writes a
manifest pinned to the font file (sha256, version, metrics, coverage counts).
Static Regular fonts get weight 400; variable fonts record their wght axis.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import pathlib
import sys
import unicodedata

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "vendor"))

from fontTools.ttLib import TTFont  # noqa: E402


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def weight_from_style(subfamily):
    s = (subfamily or "").lower()
    if "thin" in s:
        return 100
    if "light" in s:
        return 300
    if "medium" in s:
        return 500
    if "semibold" in s or "demibold" in s or "semi bold" in s:
        return 600
    if "bold" in s:
        return 700
    if "black" in s or "heavy" in s:
        return 900
    return 400


def find_font_file(directory):
    for pat in ("*.ttf", "*.otf", "*.ttc"):
        hits = glob.glob(os.path.join(directory, pat))
        if hits:
            return hits[0]
    return None


def inspect(directory):
    fp = find_font_file(directory)
    if fp is None:
        return None
    f = TTFont(fp, fontNumber=0, lazy=True)
    name = f["name"]
    family = name.getDebugName(1) or pathlib.Path(directory).name
    subfamily = name.getDebugName(2) or "Regular"
    version = name.getDebugName(5) or ""
    upem = f["head"].unitsPerEm
    os2 = f["OS/2"]
    asc = os2.sTypoAscender
    desc = os2.sTypoDescender
    variable = "fvar" in f
    cmap = f.getBestCmap()
    unified = [cp for cp in cmap if unicodedata.name(chr(cp), "").startswith("CJK UNIFIED IDEOGRAPH")]
    default_count = len(unified) + (1 if 0x3007 in cmap else 0)

    info = {
        "id": pathlib.Path(directory).name,
        "family": family,
        "style": subfamily,
        "weight": weight_from_style(subfamily),
        "file": os.path.basename(fp),
        "sha256": sha256_file(fp),
        "size_bytes": os.path.getsize(fp),
        "version": version,
        "variable": variable,
        "source": {"note": "user-provided font; no official download source recorded"},
        "license": None,
        "license_file": None,
        "metrics": {
            "units_per_em": upem,
            "typo_ascender": asc,
            "typo_descender": desc,
            "em_box_center_above_baseline": round((asc + desc) / 2.0, 1),
        },
        "counts": {
            "glyphs": f["maxp"].numGlyphs,
            "cmap_codepoints": len(cmap),
            "cjk_unified_ideographs": len(unified),
        },
        "charset_default": {
            "definition": "cmap-mapped CJK UNIFIED IDEOGRAPH codepoints plus U+3007",
            "count": default_count,
        },
    }
    if variable:
        axes = {}
        for a in f["fvar"].axes:
            axes[a.axisTag] = {"min": a.minValue, "default": a.defaultValue, "max": a.maxValue}
        info["axes"] = axes
        info["selected_variation"] = {"wght": info["weight"]} if "wght" in axes else {}
    f.close()
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fonts", default=str(_ROOT / "assets" / "fonts"))
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    root = pathlib.Path(args.fonts)
    for d in sorted(root.iterdir()):
        if not d.is_dir():
            continue
        mp = d / "font-manifest.json"
        if mp.exists() and not args.force:
            continue
        if find_font_file(str(d)) is None:
            continue
        info = inspect(str(d))
        if info is None:
            continue
        mp.write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {d.name}: {info['counts']['cjk_unified_ideographs']} unified Han "
              f"({info['charset_default']['count']} with U+3007), upem {info['metrics']['units_per_em']}")


if __name__ == "__main__":
    main()

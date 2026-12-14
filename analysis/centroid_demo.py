"""Quick feasibility demo: ink-mass centroid of Chinese glyphs.

Physics model: each glyph is a uniform-density lamina (ink = mass).
For a raster coverage mask m(x, y) in [0, 1]:

    x_c = sum(m * x) / sum(m)
    y_c = sum(m * y) / sum(m)

pixel centers at (col + 0.5, row + 0.5), and m is the anti-aliased
coverage (linear), so the result has sub-pixel precision.

Coordinates reported are relative to the glyph's advance-box centre
(horizontally) and the baseline (vertically), in percent of the em size.
"""
from __future__ import annotations

import csv
import math
import pathlib
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_NOTO = r"C:\Windows\Fonts\NotoSansSC-VF.ttf"
FONT_YAHEI = r"C:\Windows\Fonts\msyh.ttc"
OUT = pathlib.Path(__file__).resolve().parent

SAMPLE = "中 国 人 大 小 一 二 三 十 丁 下 上 心 永 书 王 卜 千 力 刀 乃 口 日 月 木 水 火 山 川 田 目 天 女 子 文 方 正 平 不 我"
SAMPLE = SAMPLE.split()


def make_font(path: str, size: int, weight: int | None = None) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.BASIC)
    if weight is not None and path.lower().endswith(".ttf"):
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def render(font: ImageFont.FreeTypeFont, ch: str, size: int):
    """Return (mask float array, origin_x, baseline_y, advance_px)."""
    w = h = 2 * size
    img = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(img)
    ox = size // 2
    baseline = int(round(1.45 * size))
    draw.text((ox, baseline), ch, font=font, fill=255, anchor="ls")
    mask = np.asarray(img, dtype=np.float64) / 255.0
    return mask, ox, baseline


def centroid(mask: np.ndarray):
    """Coverage-weighted centroid; pixel centers at +0.5."""
    mass = mask.sum()
    if mass <= 0:
        return None
    h, w = mask.shape
    xs = np.arange(w, dtype=np.float64) + 0.5
    ys = np.arange(h, dtype=np.float64) + 0.5
    cx = float((mask.sum(axis=0) * xs).sum() / mass)
    cy = float((mask.sum(axis=1) * ys).sum() / mass)
    return cx, cy, float(mass)


def measure(path: str, ch: str, size: int, weight: int | None = None):
    font = make_font(path, size, weight)
    mask, ox, baseline = render(font, ch, size)
    res = centroid(mask)
    if res is None:
        return None
    cx, cy, mass = res
    advance = font.getlength(ch)
    # horizontal reference: centre of advance box; vertical: baseline, y up
    x_em = (cx - (ox + advance / 2.0)) / size
    y_em = (baseline - cy) / size

    rows = np.any(mask > 0, axis=1)
    cols = np.any(mask > 0, axis=0)
    ys_idx = np.where(rows)[0]
    xs_idx = np.where(cols)[0]
    ink_x0, ink_x1 = xs_idx[0], xs_idx[-1] + 1
    ink_y0, ink_y1 = ys_idx[0], ys_idx[-1] + 1
    bx_em = ((ink_x0 + ink_x1) / 2.0 - (ox + advance / 2.0)) / size
    by_em = (baseline - (ink_y0 + ink_y1) / 2.0) / size

    return {
        "char": ch,
        "x_em": x_em,
        "y_em": y_em,
        "ink_box_cx_em": bx_em,
        "ink_box_cy_em": by_em,
        "ink_w_em": (ink_x1 - ink_x0) / size,
        "ink_h_em": (ink_y1 - ink_y0) / size,
        "mass_px": mass,
        "advance_em": advance / size,
    }


def gb2312_level1():
    out = []
    for hi in range(0xB0, 0xD8):
        for lo in range(0xA1, 0xFF):
            try:
                out.append(bytes([hi, lo]).decode("gb2312"))
            except UnicodeDecodeError:
                pass
    return out


def main():
    np.set_printoptions(precision=4, suppress=True)

    # --- convergence test -------------------------------------------------
    print("== convergence (Noto Sans SC Regular) ==")
    print("char  size   x%em     y%em")
    for ch in ["中", "永", "卜", "下", "心", "一"]:
        for size in [64, 128, 256, 512, 1024]:
            m = measure(FONT_NOTO, ch, size, weight=400)
            print(f"{ch}  {size:4d}  {m['x_em']*100:8.4f} {m['y_em']*100:8.4f}")

    # --- variable-font weight sensitivity ----------------------------------
    print("\n== weight sensitivity (Noto Sans SC, size 512, offsets in % em) ==")
    print("char   wght   x%em     y%em")
    for ch in ["中", "永", "书", "心"]:
        for w in [300, 400, 500, 700, 900]:
            m = measure(FONT_NOTO, ch, 512, weight=w)
            print(f"{ch}   {w:4d}  {m['x_em']*100:8.4f} {m['y_em']*100:8.4f}")

    # --- sample table for two fonts ---------------------------------------
    sample_rows = []
    for ch in SAMPLE:
        a = measure(FONT_NOTO, ch, 512, weight=400)
        b = measure(FONT_YAHEI, ch, 512)
        if a and b:
            sample_rows.append(
                {
                    "char": ch,
                    "noto_x_em": a["x_em"], "noto_y_em": a["y_em"],
                    "yahei_x_em": b["x_em"], "yahei_y_em": b["y_em"],
                    "noto_inkbox_x_em": a["ink_box_cx_em"],
                    "noto_inkbox_y_em": a["ink_box_cy_em"],
                    "noto_ink_w_em": a["ink_w_em"],
                    "noto_ink_h_em": a["ink_h_em"],
                }
            )
    with open(OUT / "sample_centroids.csv", "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(sample_rows[0].keys()))
        wr.writeheader()
        wr.writerows(sample_rows)

    print("\n== sample: centroid vs ink-box centre (Noto Sans SC Regular, % em) ==")
    print("char  x_em    y_em   box_x   box_y   ink_w  ink_h")
    for r in sample_rows:
        print(
            f"{r['char']}  {r['noto_x_em']*100:6.2f} {r['noto_y_em']*100:6.2f} "
            f"{r['noto_inkbox_x_em']*100:6.2f} {r['noto_inkbox_y_em']*100:6.2f} "
            f"{r['noto_ink_w_em']*100:6.1f} {r['noto_ink_h_em']*100:6.1f}"
        )

    # --- GB2312 level-1 corpus (3755 chars), both fonts -----------------------
    chars = gb2312_level1()
    print(f"\nGB2312 level-1: {len(chars)} chars")
    size = 256
    rows = []
    for i, ch in enumerate(chars):
        a = measure(FONT_NOTO, ch, size, weight=400)
        b = measure(FONT_YAHEI, ch, size)
        if not a or not b:
            continue
        rows.append(
            {
                "char": ch,
                "noto_x_em": a["x_em"], "noto_y_em": a["y_em"],
                "yahei_x_em": b["x_em"], "yahei_y_em": b["y_em"],
                "x_diff_em": a["x_em"] - b["x_em"],
                "y_diff_em": a["y_em"] - b["y_em"],
                "inkbox_x_em": a["ink_box_cx_em"],
                "inkbox_y_em": a["ink_box_cy_em"],
            }
        )
        if (i + 1) % 500 == 0:
            print("  rendered", i + 1)

    with open(OUT / "gb2312_centroids.csv", "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)

    for key in ["noto_x_em", "noto_y_em", "yahei_x_em", "yahei_y_em", "x_diff_em", "y_diff_em"]:
        v = np.array([r[key] for r in rows]) * 100
        print(
            f"{key:12s} mean={v.mean():7.3f}  std={v.std():7.3f}  "
            f"min={v.min():8.3f}  max={v.max():8.3f}  (% em)"
        )

    nx = np.array([r["noto_x_em"] for r in rows]) * 100
    ny = np.array([r["noto_y_em"] for r in rows]) * 100
    yx = np.array([r["yahei_x_em"] for r in rows]) * 100
    yy = np.array([r["yahei_y_em"] for r in rows]) * 100
    print("\ncorrelation Noto vs YaHei: x=%.4f y=%.4f" % (
        np.corrcoef(nx, yx)[0, 1], np.corrcoef(ny, yy)[0, 1]))
    print("abs diff (%% em): x mean=%.3f p95=%.3f max=%.3f ; y mean=%.3f p95=%.3f max=%.3f" % (
        np.abs(nx - yx).mean(), np.percentile(np.abs(nx - yx), 95), np.abs(nx - yx).max(),
        np.abs(ny - yy).mean(), np.percentile(np.abs(ny - yy), 95), np.abs(ny - yy).max()))

    def top(key, n=10):
        return sorted(rows, key=lambda r: -abs(r[key]))[:n]

    print("\nlargest |x| offsets (Noto, %em):")
    for r in top("noto_x_em"):
        print(f"  {r['char']}  x={r['noto_x_em']*100:7.2f}  y={r['noto_y_em']*100:7.2f}")
    print("largest |y| offsets (Noto, %em):")
    for r in top("noto_y_em"):
        print(f"  {r['char']}  x={r['noto_x_em']*100:7.2f}  y={r['noto_y_em']*100:7.2f}")

    # ink-box centre vs centroid: how much does the reference choice matter?
    bx = np.array([r["inkbox_x_em"] for r in rows]) * 100
    by = np.array([r["inkbox_y_em"] for r in rows]) * 100
    print("\ncentroid vs ink-bbox-centre, Noto: |dx| mean=%.2f p95=%.2f max=%.2f ; "
          "|dy| mean=%.2f p95=%.2f max=%.2f (%%em)" % (
              np.abs(nx - bx).mean(), np.percentile(np.abs(nx - bx), 95), np.abs(nx - bx).max(),
              np.abs(ny - by).mean(), np.percentile(np.abs(ny - by), 95), np.abs(ny - by).max()))


if __name__ == "__main__":
    main()

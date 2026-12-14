"""GB2312 level-1 corpus with unhinted FreeType coverage at 256 ppem.

Outputs analysis/gb2312_unhinted_centroids.csv and summary stats.
Offsets: x relative to advance-box centre, y relative to baseline, in % em.
"""
from __future__ import annotations

import csv
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "vendor"))

import numpy as np
import freetype

FONTS = [
    ("NotoSansSC-Regular", r"C:\Windows\Fonts\NotoSansSC-VF.ttf", 400),
    ("MicrosoftYaHei-Regular", r"C:\Windows\Fonts\msyh.ttc", None),
]
PPEM = 256


def make_face(path, weight):
    face = freetype.Face(path, 0)
    if weight is not None:
        face.set_var_design_coords([weight])
    face.set_pixel_sizes(0, PPEM)
    return face


def measure(face, ch):
    flags = (
        freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING
        | freetype.FT_LOAD_NO_BITMAP | freetype.FT_LOAD_NO_AUTOHINT
    )
    face.load_char(ch, flags)
    slot = face.glyph
    bm = slot.bitmap
    arr = np.frombuffer(bytes(bm.buffer), dtype=np.uint8).reshape(bm.rows, bm.pitch)
    mask = arr[:, : bm.width].astype(np.float64) / 255.0
    mass = mask.sum()
    if mass == 0:
        return None
    cols = np.arange(bm.width) + 0.5
    rows = np.arange(bm.rows) + 0.5
    cx = slot.bitmap_left + (mask.sum(axis=0) * cols).sum() / mass
    cy = slot.bitmap_top - (mask.sum(axis=1) * rows).sum() / mass
    adv = slot.advance.x / 64.0
    return ((cx - adv / 2.0) / PPEM * 100.0, cy / PPEM * 100.0)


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
    chars = gb2312_level1()
    faces = [(label, make_face(path, w)) for label, path, w in FONTS]
    t0 = time.time()
    rows = []
    for i, ch in enumerate(chars):
        rec = {"char": ch}
        for label, face in faces:
            x, y = measure(face, ch)
            rec[label + "_x"] = x
            rec[label + "_y"] = y
        rows.append(rec)
    dt = time.time() - t0
    print(f"{len(chars)} chars x {len(faces)} fonts at {PPEM}ppem in {dt:.1f}s "
          f"({dt/len(chars)/len(faces)*1000:.2f} ms per glyph)")

    out = HERE / "gb2312_unhinted_centroids.csv"
    with open(out, "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)

    n = len(rows)
    keys = [k for k in rows[0] if k != "char"]
    data = {k: np.array([r[k] for r in rows]) for k in keys}
    for k in keys:
        v = data[k]
        print(f"{k:26s} mean={v.mean():7.3f} std={v.std():7.3f} "
              f"min={v.min():8.3f} max={v.max():8.3f}  (% em)")
    print("correlation between fonts: x=%.4f y=%.4f" % (
        np.corrcoef(data["NotoSansSC-Regular_x"], data["MicrosoftYaHei-Regular_x"])[0, 1],
        np.corrcoef(data["NotoSansSC-Regular_y"], data["MicrosoftYaHei-Regular_y"])[0, 1]))
    for k in ("x", "y"):
        d = np.abs(data["NotoSansSC-Regular_" + k] - data["MicrosoftYaHei-Regular_" + k])
        print(f"|Noto-YaHei| {k}: mean={d.mean():.3f} p95={np.percentile(d,95):.3f} max={d.max():.3f} (% em)")

    def top(key, n=12):
        idx = np.argsort(-np.abs(data[key]))[:n]
        return [(rows[i]["char"], data[key][i]) for i in idx]

    for k in ("NotoSansSC-Regular_x", "NotoSansSC-Regular_y"):
        print(f"largest |{k}|: " + "  ".join(f"{c}:{v:+.2f}" for c, v in top(k)))

    for k in ("NotoSansSC-Regular_x", "NotoSansSC-Regular_y"):
        v = data[k]
        print(f"{k}: |offset|>2%em: {(np.abs(v)>2).sum()}/{n} ({np.abs(v).mean():.2f} avg), "
              f"|offset|>5%em: {(np.abs(v)>5).sum()}/{n}")


if __name__ == "__main__":
    main()

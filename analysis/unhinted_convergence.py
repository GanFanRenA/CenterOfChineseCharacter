"""Unhinted FreeType rendering + convergence check (linear coverage).

Freetype renders the true filled outline (non-zero winding, overlaps counted
once) at sub-pixel accuracy. Disabling hinting removes ppem-dependent
grid-fitting, so the centroid is a property of the outline, not of the size.
"""
from __future__ import annotations

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "vendor"))

import numpy as np
import freetype


def make_face(path, weight=None, ppem=1024):
    face = freetype.Face(path)
    if weight is not None:
        face.set_var_design_coords([weight])
    face.set_pixel_sizes(0, ppem)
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
    cols = np.arange(bm.width) + 0.5
    rows = np.arange(bm.rows) + 0.5
    cx_local = (mask.sum(axis=0) * cols).sum() / mass
    cy_local = (mask.sum(axis=1) * rows).sum() / mass
    # glyph coordinate system: x right, y up, origin at baseline/pen position
    cx = slot.bitmap_left + cx_local
    cy = slot.bitmap_top - cy_local
    ppem = face.size.x_ppem if hasattr(face.size, "x_ppem") else face.size.ascender / 64.0
    advance = slot.advance.x / 64.0
    return {
        "x_em": (cx - advance / 2.0) / ppem,
        "y_em": cy / ppem,
        "ink_area_em2": mass / ppem ** 2,
        "ppem": ppem,
    }


def main():
    path = r"C:\Windows\Fonts\NotoSansSC-VF.ttf"
    chars = "中 永 卜 下 心 一 人 刀 力 木 书 山".split()
    print("Noto Sans SC Regular (wght=400), unhinted")
    print("char  " + "  ".join(f"{s:>8d}" for s in (64, 128, 256, 512, 1024, 2048)) + "   x_em,y_em in %em")
    for ch in chars:
        xs, ys = [], []
        for s in (64, 128, 256, 512, 1024, 2048):
            face = make_face(path, 400, s)
            m = measure(face, ch)
            xs.append(m["x_em"] * 100)
            ys.append(m["y_em"] * 100)
        print(f"{ch} x  " + "  ".join(f"{v:8.3f}" for v in xs))
        print(f"{ch} y  " + "  ".join(f"{v:8.3f}" for v in ys))

    # hinted vs unhinted, 256 px, to show hinting is a real source of bias
    print("\nHinted (Pillow, 512px) vs unhinted (FreeType):")
    print("char   hinted_x hinted_y | unhinted_x unhinted_y")
    for ch in chars[:6]:
        face = make_face(path, 400, 512)
        flags_h = freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_BITMAP
        face.load_char(ch, flags_h)
        slot = face.glyph
        bm = slot.bitmap
        arr = np.frombuffer(bytes(bm.buffer), dtype=np.uint8).reshape(bm.rows, bm.pitch)
        mask = arr[:, : bm.width].astype(np.float64) / 255.0
        cols = np.arange(bm.width) + 0.5
        rows = np.arange(bm.rows) + 0.5
        cx = slot.bitmap_left + (mask.sum(axis=0) * cols).sum() / mask.sum()
        cy = slot.bitmap_top - (mask.sum(axis=1) * rows).sum() / mask.sum()
        adv = slot.advance.x / 64.0
        ppem = face.size.x_ppem
        hx = (cx - adv / 2) / ppem * 100
        hy = cy / ppem * 100
        face2 = make_face(path, 400, 512)
        u = measure(face2, ch)
        print(f"{ch}   {hx:9.3f} {hy:9.3f} | {u['x_em']*100:10.3f} {u['y_em']*100:10.3f}")


if __name__ == "__main__":
    main()

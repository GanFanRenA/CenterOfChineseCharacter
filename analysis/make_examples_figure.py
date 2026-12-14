"""Render example glyphs with em box, em-box centre and ink centroid marked."""
from __future__ import annotations

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "vendor"))

import numpy as np
import freetype
from PIL import Image, ImageDraw, ImageFont

FONT = r"C:\Windows\Fonts\NotoSansSC-VF.ttf"
PPEM = 256
CHARS = ["中", "心", "下", "书", "厂", "飞"]
UPEM = 1000.0
EM_TOP = 0.880   # OS/2 sTypoAscender / upem
EM_BOTTOM = -0.120
MARGIN = 0.14
TILES = len(CHARS)

face = freetype.Face(FONT)
face.set_var_design_coords([400])
face.set_pixel_sizes(0, PPEM)


def glyph_alpha(ch):
    flags = (freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING
             | freetype.FT_LOAD_NO_BITMAP | freetype.FT_LOAD_NO_AUTOHINT)
    face.load_char(ch, flags)
    slot = face.glyph
    bm = slot.bitmap
    arr = np.frombuffer(bytes(bm.buffer), dtype=np.uint8).reshape(bm.rows, bm.pitch)
    mask = arr[:, : bm.width].astype(np.float64) / 255.0
    mass = mask.sum()
    cols = np.arange(bm.width) + 0.5
    rows = np.arange(bm.rows) + 0.5
    cx = slot.bitmap_left + (mask.sum(axis=0) * cols).sum() / mass
    cy = slot.bitmap_top - (mask.sum(axis=1) * rows).sum() / mass
    adv_px = slot.advance.x / 64.0
    return {
        "mask": mask, "left": slot.bitmap_left, "top": slot.bitmap_top,
        "cx_em": (cx - adv_px / 2.0) / PPEM + 0.5,
        "cy_em": cy / PPEM, "adv": adv_px / PPEM,
    }


scale = PPEM
em_h = (EM_TOP - EM_BOTTOM)
tile_w = int(round((1.0 + 2 * MARGIN) * scale))
tile_h = int(round((em_h + 2 * MARGIN) * scale))
label_h = 46
canvas = Image.new("RGB", (tile_w * TILES, tile_h + label_h), "white")
draw = ImageDraw.Draw(canvas)
label_font = ImageFont.truetype(FONT, 30)
label_font.set_variation_by_axes([400])

for i, ch in enumerate(CHARS):
    g = glyph_alpha(ch)
    ox = i * tile_w
    # pixel canvas within tile: x_canvas = (x_em + MARGIN) * scale
    #                            y_canvas = (EM_TOP + MARGIN - y_em) * scale
    base_y = int(round((EM_TOP + MARGIN) * scale))  # baseline row
    # composite glyph
    arr = np.asarray(canvas).astype(np.float64)
    y0 = base_y - g["top"]
    x0 = ox + int(round((0.0 + MARGIN) * scale)) + g["left"]
    m = g["mask"]
    h, w = m.shape
    region = arr[y0:y0 + h, x0:x0 + w, :]
    region[:] = region * (1 - m[..., None]) + 0.09 * 255 * m[..., None]
    canvas = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(canvas)

    # em box
    bx0 = ox + MARGIN * scale
    bx1 = bx0 + 1.0 * scale
    by0 = base_y - EM_TOP * scale
    by1 = base_y - EM_BOTTOM * scale
    draw.rectangle([bx0, by0, bx1, by1], outline=(150, 170, 195), width=2)
    # em-box centre
    ecx = (g["adv"] / 2.0) * scale + bx0
    ecy = base_y - ((EM_TOP + EM_BOTTOM) / 2.0) * scale
    draw.line([ecx - 8, ecy, ecx + 8, ecy], fill=(70, 130, 200), width=2)
    draw.line([ecx, ecy - 8, ecx, ecy + 8], fill=(70, 130, 200), width=2)
    # centroid
    ccx = bx0 + g["cx_em"] * scale
    ccy = base_y - g["cy_em"] * scale
    r = 6
    draw.ellipse([ccx - r, ccy - r, ccx + r, ccy + r], fill=(220, 40, 40), outline="white")
    # label: char and offset from em centre in % em
    dx = (g["cx_em"] - 0.5) * 100
    dy = (g["cy_em"] - (EM_TOP + EM_BOTTOM) / 2) * 100
    text = f"{ch}  ({dx:+.1f}, {dy:+.1f})"
    draw.text((ox + tile_w / 2, tile_h + label_h / 2), text,
              font=label_font, fill=(40, 45, 55), anchor="mm")

canvas.save(HERE / "centroid_examples.png")
print("saved", HERE / "centroid_examples.png", canvas.size)
print("red dot = ink centroid, blue cross = em-box centre, box = em box [0,1]em x [-120,880] units")
for ch in CHARS:
    g = glyph_alpha(ch)
    dx = (g["cx_em"] - 0.5) * 100
    dy = (g["cy_em"] - (EM_TOP + EM_BOTTOM) / 2) * 100
    print(f"{ch}: dx={dx:+.3f}%em dy={dy:+.3f}%em")

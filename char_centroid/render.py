"""Unhinted FreeType grayscale rendering and coverage-weighted centroid."""
from __future__ import annotations

import freetype
import numpy as np

LOAD_FLAGS = (
    freetype.FT_LOAD_RENDER
    | freetype.FT_LOAD_NO_HINTING
    | freetype.FT_LOAD_NO_BITMAP
    | freetype.FT_LOAD_NO_AUTOHINT
)


class Renderer:
    def __init__(self, font_path, weight: int, ppem: int):
        self.font_path = str(font_path)
        self.weight = weight
        self.ppem = ppem
        self.face = freetype.Face(self.font_path)
        try:
            self.face.set_var_design_coords([float(weight)])
        except Exception:
            # Static (non-variable) font: keep its native weight.
            pass
        self.face.set_pixel_sizes(0, ppem)

    def char_glyph_map(self) -> dict:
        """Mapping codepoint -> glyph index for the selected (Unicode) charmap."""
        return {cp: gid for cp, gid in self.face.get_chars()}

    def glyph_id(self, ch: str) -> int:
        return self.face.get_char_index(ch)

    def render(self, ch: str):
        """Return raw centroid inputs for one character, or None when empty."""
        self.face.load_char(ch, LOAD_FLAGS)
        slot = self.face.glyph
        bm = slot.bitmap
        if bm is None or not bm.buffer or bm.width <= 0 or bm.rows <= 0:
            return None
        pitch = abs(bm.pitch)
        arr = np.frombuffer(bytes(bm.buffer), dtype=np.uint8).reshape(bm.rows, pitch)
        if bm.pitch < 0:
            arr = arr[::-1, :]
        mask = arr[:, : bm.width].astype(np.float64) / 255.0
        mass = float(mask.sum())
        if mass <= 0.0:
            return None

        cols = np.arange(bm.width, dtype=np.float64) + 0.5
        rows = np.arange(bm.rows, dtype=np.float64) + 0.5
        cx = float(slot.bitmap_left) + float((mask.sum(axis=0) * cols).sum() / mass)
        cy = float(slot.bitmap_top) - float((mask.sum(axis=1) * rows).sum() / mass)

        return {
            "cx": cx,
            "cy": cy,  # y up, baseline = 0
            "advance": slot.advance.x / 64.0,  # pixels
            "mass": mass,
            "ppem": self.ppem,
        }


def to_percents(res, em_center_pct: float):
    """Convert raw inputs to % em outputs.

    Returns (x_center_pct, y_baseline_pct, y_center_pct, ink_area_em2).
    """
    ppem = res["ppem"]
    x = 100.0 * (res["cx"] - res["advance"] / 2.0) / ppem
    y_baseline = 100.0 * res["cy"] / ppem
    y_center = y_baseline - em_center_pct
    area = res["mass"] / (ppem * ppem)
    return x, y_baseline, y_center, area

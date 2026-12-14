"""Font discovery, manifest handling, and pinned-file verification."""
from __future__ import annotations

import dataclasses
import hashlib
import json
import pathlib

import freetype


class FontError(Exception):
    pass


@dataclasses.dataclass
class FontSpec:
    id: str
    directory: pathlib.Path
    manifest: dict
    manifest_path: pathlib.Path

    @property
    def file_path(self) -> pathlib.Path:
        return self.directory / self.manifest["file"]

    @property
    def weight(self) -> int:
        return int(self.manifest.get("weight", 400))

    @property
    def em_center_pct(self) -> float:
        """Vertical center of the ideographic em box, in % em above baseline."""
        m = self.manifest.get("metrics", {})
        upem = float(m.get("units_per_em", 1000))
        center = m.get("em_box_center_above_baseline")
        if center is None:
            center = (float(m.get("typo_ascender", 0)) + float(m.get("typo_descender", 0))) / 2.0
        return center / upem * 100.0


def discover_fonts(fonts_root: pathlib.Path):
    specs = []
    for d in sorted(pathlib.Path(fonts_root).iterdir()):
        if not d.is_dir():
            continue
        mp = d / "font-manifest.json"
        if not mp.is_file():
            continue
        manifest = json.loads(mp.read_text(encoding="utf-8"))
        specs.append(
            FontSpec(
                id=manifest.get("id", d.name),
                directory=d,
                manifest=manifest,
                manifest_path=mp,
            )
        )
    return specs


def resolve_font(selector, fonts_root: pathlib.Path) -> FontSpec:
    specs = discover_fonts(fonts_root)
    if selector is None:
        if len(specs) == 1:
            return specs[0]
        raise FontError(
            f"multiple fonts discovered under {fonts_root}; pass --font <id> or --all"
        )
    for s in specs:
        if selector in (s.id, s.directory.name):
            return s
    p = pathlib.Path(selector)
    if p.is_dir():
        p = p / "font-manifest.json"
    if p.is_file():
        manifest = json.loads(p.read_text(encoding="utf-8"))
        return FontSpec(
            id=manifest.get("id", p.parent.name),
            directory=p.parent,
            manifest=manifest,
            manifest_path=p,
        )
    raise FontError(f"font not found: {selector}")


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_font(spec: FontSpec) -> dict:
    fp = spec.file_path
    if not fp.is_file():
        raise FontError(f"font file missing: {fp}")

    actual = sha256_file(fp)
    expected = (spec.manifest.get("sha256") or "").lower()
    if expected and actual != expected:
        raise FontError(f"sha256 mismatch for {spec.id}: expected {expected}, got {actual}")

    face = freetype.Face(str(fp))
    upem = int(face.units_per_EM)
    m = spec.manifest.get("metrics", {})
    if m.get("units_per_em") and int(m["units_per_em"]) != upem:
        raise FontError(f"units_per_em mismatch: manifest {m['units_per_em']} vs font {upem}")

    variable = bool(spec.manifest.get("variable", False))
    if variable:
        try:
            face.set_var_design_coords([float(spec.weight)])
        except Exception as exc:
            raise FontError(
                f"cannot set wght={spec.weight} for variable font {spec.id}: {exc}"
            ) from exc

    return {
        "id": spec.id,
        "family": spec.manifest.get("family"),
        "style": spec.manifest.get("style"),
        "weight": spec.weight,
        "variable": variable,
        "sha256": actual,
        "units_per_em": upem,
        "file": fp.name,
    }

"""Strict, bounded input schema; no arbitrary code or filesystem paths."""
from dataclasses import dataclass, asdict
import math
import re

CATEGORIES = ("building", "vehicle", "tree", "animal", "furniture", "prop", "accessory")
STYLES = ("stylized", "lowpoly")
PALETTES = {
    "warm": ("#D89A53", "#F1D6A8", "#334B59", "#8B513C"),
    "cool": ("#397B9C", "#A9D9D9", "#253C57", "#E4AB51"),
    "forest": ("#568C51", "#A4BF71", "#384B3A", "#8E6346"),
    "candy": ("#E87989", "#FFD3A8", "#674C86", "#54B8B0"),
}

def number(value, name, lo, hi):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not lo <= value <= hi:
        raise ValueError(f"{name} must be finite and in [{lo}, {hi}]")
    return float(value)

@dataclass(frozen=True)
class AssetSpec:
    name: str
    category: str
    style: str = "stylized"
    dimensions: tuple = (3.0, 2.0, 3.0)
    palette: str = "warm"
    seed: int = 42
    triangle_budget: int = 6000
    detail: float = 0.6
    preview: bool = True
    resolution: int = 384
    description: str = ""

    @classmethod
    def parse(cls, data):
        if not isinstance(data, dict):
            raise ValueError("spec must be an object")
        try:
            s = cls(**data)
        except TypeError as exc:
            raise ValueError(f"invalid spec fields: {exc}") from exc
        if not isinstance(s.name, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", s.name):
            raise ValueError("invalid asset name")
        if s.category not in CATEGORIES or s.style not in STYLES or s.palette not in PALETTES:
            raise ValueError("unknown category, style or palette")
        if not isinstance(s.dimensions, (list, tuple)) or len(s.dimensions) != 3:
            raise ValueError("dimensions must be [X width, Y depth, Z height]")
        dims = tuple(number(x, "dimension", 0.05, 100) for x in s.dimensions)
        if type(s.seed) is not int or not 0 <= s.seed < 2**32:
            raise ValueError("invalid seed")
        if type(s.triangle_budget) is not int or not 100 <= s.triangle_budget <= 200000:
            raise ValueError("invalid triangle budget")
        number(s.detail, "detail", 0, 1)
        if type(s.preview) is not bool or type(s.resolution) is not int or not 128 <= s.resolution <= 1024:
            raise ValueError("invalid preview or resolution")
        if not isinstance(s.description, str) or len(s.description) > 2000:
            raise ValueError("description must be a string of at most 2000 characters")
        return cls(**{**asdict(s), "dimensions": dims})

    def to_dict(self):
        return asdict(self)

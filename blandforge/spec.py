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
    components: tuple = ()
    organic: dict | None = None
    archetype: str | None = None
    archetype_options: dict | None = None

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
        components = validate_components(s.components)
        # Imported inside parse: archetype imports PALETTES from this module.
        from .archetype import validate_archetype_options, check_envelope, build_archetype
        archetype_options = validate_archetype_options(s.archetype, s.archetype_options)
        raw = s.organic
        # Authored organic wins. An archetype beside it is kept as provenance, not expanded, which
        # is also the hand-refinement path: plan, copy the block, edit, feed it back.
        if raw is None and s.archetype is not None:
            check_envelope(s.archetype, dims)
            raw = build_archetype(s.archetype, archetype_options, dimensions=dims,
                                  triangle_budget=s.triangle_budget, palette=s.palette,
                                  seed=s.seed, detail=s.detail, preview=s.preview)
        from .organic_spec import validate_organic
        # Generated and authored blocks go through the very same validator.
        organic = validate_organic(raw, s.triangle_budget)
        if organic is not None and components:
            raise ValueError("choose organic or components, not both")
        if organic is not None and organic["preview_checks"] and not s.preview:
            raise ValueError("preview checks require preview=true")
        return cls(**{**asdict(s), "dimensions": dims, "components": components, "organic": organic,
                      "archetype_options": archetype_options})

    def to_dict(self):
        return asdict(self)

def validate_components(raw):
    """Bound custom component plans; positions and sizes use arbitrary consistent design units."""
    if not isinstance(raw,(list,tuple)) or len(raw)>128:
        raise ValueError("components must be an array with at most 128 entries")
    allowed={"name","shape","center","size","color","parent","parent_anchor","child_anchor","offset","rotation_y_90","bevel","segments","metallic","roughness","required_contact"}
    def vec(value,field,lo,hi):
        if not isinstance(value,(list,tuple)) or len(value)!=3:
            raise ValueError(f"{field} must have 3 numbers")
        return tuple(number(x,field,lo,hi) for x in value)
    seen=set(); result=[]
    for item in raw:
        if not isinstance(item,dict) or set(item)-allowed:
            raise ValueError("unknown component fields")
        name=item.get("name")
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,62}",name) or name in seen:
            raise ValueError("invalid or duplicate component name")
        shape=item.get("shape")
        if shape not in ("box","sphere","cylinder","cone"):
            raise ValueError("unsupported primitive")
        parent=item.get("parent")
        if parent is not None and (not isinstance(parent,str) or parent not in seen):
            raise ValueError("parent must be a preceding component")
        color=item.get("color","#D89A53")
        if not isinstance(color,str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",color):
            raise ValueError("invalid RGB hex")
        center=item.get("center")
        anchors="parent_anchor" in item or "child_anchor" in item
        if anchors and (parent is None or center is not None or "parent_anchor" not in item or "child_anchor" not in item):
            raise ValueError("anchor placement needs parent and both anchors, not center")
        if not anchors and center is None:
            raise ValueError("component needs center or anchor placement")
        segments=item.get("segments",12)
        rotated=item.get("rotation_y_90",False); contact=item.get("required_contact",True)
        if type(segments) is not int or not 8<=segments<=64 or type(rotated) is not bool or type(contact) is not bool:
            raise ValueError("invalid segments, rotation or contact")
        if anchors and rotated:
            raise ValueError("anchor placement currently requires unrotated child")
        c={"name":name,"shape":shape,"size":vec(item.get("size"),"size",.01,100),"color":color.upper(),
           "parent":parent,"rotation_y_90":rotated,"segments":segments,"required_contact":contact,
           "bevel":number(item.get("bevel",0),"bevel",0,10),"metallic":number(item.get("metallic",0),"metallic",0,1),
           "roughness":number(item.get("roughness",.65),"roughness",0,1)}
        if anchors:
            c.update(parent_anchor=vec(item["parent_anchor"],"parent_anchor",-1,1),child_anchor=vec(item["child_anchor"],"child_anchor",-1,1),offset=vec(item.get("offset",[0,0,0]),"offset",-100,100))
        else:
            c["center"]=vec(center,"center",-100,100)
        seen.add(name); result.append(c)
    return tuple(result)

"""Semantic components, normalized anchors, deterministic procedural archetypes.

Coordinates are normalized to the declared asset envelope: X/Y centered, Z grounded.
Intentional intersections are allowed for assembled, non-watertight game props.
"""
from dataclasses import dataclass, asdict
import math
import random
from .spec import PALETTES

@dataclass(frozen=True)
class Part:
    name: str
    shape: str
    center: tuple
    size: tuple
    color: str
    parent: str | None = None
    rotation: tuple = (0, 0, 0)
    bevel: float = 0.0
    segments: int = 12
    metallic: float = 0.0
    roughness: float = 0.65
    required_contact: bool = True

    def to_dict(self):
        return asdict(self)

def bounds(p):
    # Exact AABB for unrotated boxes; conservative rotated primitive envelope.
    x, y, z = p.size
    a,b,c = p.rotation
    ca,sa,cb,sb,cc,sc = math.cos(a),math.sin(a),math.cos(b),math.sin(b),math.cos(c),math.sin(c)
    rot = ((cc*cb,cc*sb*sa-sc*ca,cc*sb*ca+sc*sa),
           (sc*cb,sc*sb*sa+cc*ca,sc*sb*ca-cc*sa),(-sb,cb*sa,cb*ca))
    half = tuple(sum(abs(row[i])*p.size[i]/2 for i in range(3)) for row in rot)
    return tuple(p.center[i]-half[i] for i in range(3)), tuple(p.center[i]+half[i] for i in range(3))

def attach_center(parent, parent_anchor, child_size, child_anchor, offset=(0,0,0)):
    """Anchors are fractions of half extent in world-aligned box coordinates."""
    return tuple(parent.center[i]+parent.size[i]*parent_anchor[i]/2
                 -child_size[i]*child_anchor[i]/2+offset[i] for i in range(3))

def graph(parts):
    names = {p.name for p in parts}
    if len(names) != len(parts):
        raise ValueError("duplicate component name")
    seen = set()
    for p in parts:
        if p.parent is not None and p.parent not in seen:
            raise ValueError(f"missing or forward parent: {p.name}")
        seen.add(p.name)
    return {p.name: p.parent for p in parts}

def generate(spec):
    if spec.components:
        return generate_custom(spec)
    colors = PALETTES[spec.palette]
    rng = random.Random(spec.seed)
    parts = []
    # Shapes use normalized envelope and are subsequently fit to requested XYZ.
    bevel = .045 if spec.style == "stylized" else .008
    segments = 32 if spec.detail >= .9 else 16 if spec.detail >= .65 else 12 if spec.detail >= .3 else 8
    def add(name, shape, center, size, col=0, parent=None, rot=(0,0,0), b=None, metal=0, rough=.65, contact=True):
        p = Part(name,shape,center,size,colors[col] if isinstance(col,int) else col,parent,rot,
                 bevel if b is None and shape=="box" else (b or 0),segments,metal,rough,contact)
        parts.append(p)
        return p
    k = spec.category
    if k == "building":
        body=add("body","box",(0,0,.46),(.86,.84,.86),0)
        add("foundation","box",(0,0,.045),(.98,.98,.09),2,"body")
        add("roof","box",(0,0,.91),(.98,.98,.13),3,"body")
        add("door","box",(0,-.435,.21),(.20,.06,.34),2,"body")
        for side in (-1,1):
            for floor in range(1+int(spec.detail>.4)):
                x=side*.265; z=.38+floor*.25
                key=f"window_{side}_{floor}"
                add(key,"box",(x,-.435,z),(.21,.055,.20),1,"body")
                add(key+"_glass","box",(x,-.465,z),(.16,.025,.15),2,key,rough=.22)
        add("awning","box",(0,-.45,.405),(.28,.13,.055),3,"body")
        if spec.detail>.65:
            add("sign","box",(0,-.44,.77),(.46,.065,.10),1,"body")
    elif k == "vehicle":
        add("chassis","box",(0,0,.36),(.68,.91,.29),0)
        add("cabin","box",(0,.025,.62),(.59,.49,.39),0,"chassis")
        add("windshield","box",(0,-.23,.65),(.48,.055,.19),2,"cabin",rough=.23)
        add("rear_glass","box",(0,.275,.65),(.48,.04,.19),2,"cabin",rough=.23)
        for side in (-1,1):
            add(f"side_glass_{side}","box",(side*.30,.025,.67),(.035,.34,.17),2,"cabin",rough=.23)
            add(f"lamp_{side}","box",(side*.22,-.46,.37),(.13,.045,.09),1,"chassis")
            for end in (-1,1):
                name=f"wheel_{side}_{end}"
                add(name,"cylinder",(side*.36,end*.30,.19),(.35,.35,.18),"#25272B","chassis",(0,math.pi/2,0),rough=.82)
                add(name+"_hub","cylinder",(side*.456,end*.30,.19),(.18,.18,.045),1,name,(0,math.pi/2,0),metal=.45)
        add("bumper","box",(0,-.47,.27),(.73,.065,.085),2,"chassis")
    elif k == "tree":
        add("trunk","cylinder",(0,0,.37),(.13,.13,.74),3,rough=.92)
        n=4+int(spec.detail>.6)
        for i in range(n):
            z=.42+i*.12
            radius=.92-i*.14
            dx=rng.uniform(-.012,.012)
            add(f"foliage_{i}","cone",(dx,0,z),(radius,radius,.32),i%2,"trunk",rough=.88)
    elif k == "animal":
        add("body","sphere",(0,.08,.48),(.68,.72,.60),0)
        add("head","sphere",(0,-.28,.68),(.59,.47,.55),0,"body")
        add("muzzle","sphere",(0,-.46,.57),(.44,.22,.27),1,"head")
        add("nose","sphere",(0,-.555,.63),(.13,.065,.08),2,"muzzle")
        for side in (-1,1):
            add(f"ear_{side}","sphere",(side*.205,-.24,.91),(.15,.16,.17),3,"head")
            add(f"eye_{side}","sphere",(side*.20,-.465,.75),(.075,.065,.075),"#22252B","head")
            for end in (-1,1):
                name=f"leg_{side}_{end}"
                add(name,"sphere",(side*.22,.08+end*.245,.20),(.18,.19,.43),3,"body")
    elif k == "furniture":
        seat=add("seat","box",(0,0,.50),(.94,.86,.12),0)
        add("back","box",(0,.38,.76),(.94,.12,.49),1,"seat")
        for x in (-1,1):
            for y in (-1,1):
                add(f"leg_{x}_{y}","box",(x*.36,y*.31,.235),(.12,.12,.47),3,"seat")
        add("cushion","box",(0,-.025,.59),(.84,.72,.10),1,"seat")
    elif k == "prop":
        add("crate","box",(0,0,.48),(.91,.91,.91),0)
        for i in (-1,1):
            add(f"band_{i}","box",(i*.31,0,.49),(.12,.96,.95),3,"crate")
        add("lid","box",(0,0,.95),(.98,.98,.10),1,"crate")
        add("label","box",(0,-.47,.56),(.32,.04,.22),2,"crate")
    elif k == "accessory":
        add("crown","cylinder",(0,0,.42),(.76,.76,.65),0)
        add("brim","cylinder",(0,0,.09),(1,1,.12),3,"crown")
        add("band","cylinder",(0,0,.24),(.78,.78,.13),2,"crown")
        add("badge","box",(0,-.395,.38),(.18,.055,.19),1,"band",contact=False)
    graph(parts)
    return fit(parts, spec.dimensions)

def fit(parts, dimensions):
    from dataclasses import replace
    boxes=[bounds(p) for p in parts]
    lo=tuple(min(b[0][i] for b in boxes) for i in range(3))
    hi=tuple(max(b[1][i] for b in boxes) for i in range(3))
    scale=tuple(dimensions[i]/(hi[i]-lo[i]) for i in range(3))
    origin=((lo[0]+hi[0])/2,(lo[1]+hi[1])/2,lo[2])
    out=[]
    for p in parts:
        # Rotation of wheels is a quarter-turn about Y: local X and Z exchange.
        local_scale=(scale[2],scale[1],scale[0]) if abs(p.rotation[1]-math.pi/2)<1e-8 else scale
        out.append(replace(p,center=tuple((p.center[i]-origin[i])*scale[i] for i in range(3)),
                           size=tuple(p.size[i]*local_scale[i] for i in range(3)),
                           bevel=p.bevel*min(scale)))
    return out

def generate_custom(spec):
    parts=[]; by={}
    for c in spec.components:
        size=c["size"]
        center=c.get("center")
        if center is None:
            parent=by[c["parent"]]
            if any(parent.rotation):
                raise ValueError("anchor placement currently requires unrotated parent")
            center=attach_center(parent,c["parent_anchor"],size,c["child_anchor"],c["offset"])
        # Detail reduction also applies to custom primitives for bounded retry.
        segments=min(c["segments"],64 if spec.detail>=.9 else 32 if spec.detail>=.65 else 16 if spec.detail>=.3 else 8)
        p=Part(c["name"],c["shape"],center,size,c["color"],c["parent"],
               (0,math.pi/2,0) if c["rotation_y_90"] else (0,0,0),
               c["bevel"],segments,c["metallic"],c["roughness"],c["required_contact"])
        parts.append(p); by[p.name]=p
    graph(parts)
    return fit(parts,spec.dimensions)

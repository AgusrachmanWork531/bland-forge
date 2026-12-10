"""Organic archetypes: proportion tables, and the builders that interpret them.

A payload names an archetype and a few bounded options; the engine emits the organic block that
would otherwise be authored coordinate by coordinate. The emitted block then goes through the
same validate_organic as any hand-written one, so nothing here is trusted.

Pure Python: no Blender, no numpy, so every archetype is testable without a render.
"""
import copy

from .organic_spec import integer, num, seq, vector

ARCHETYPES=("shrouded_figure","quadruped","soft_form")

def _choice(*allowed):
    def check(x):
        if x not in allowed: raise ValueError("expected one of "+", ".join(map(str,allowed)))
        return x
    return check

def _flag(x):
    if type(x) is not bool: raise ValueError("expected true or false")
    return x

def _unit(x): return num(x,0,1)

def _blobs(x):
    out=[]
    for b in seq(x,1,8):
        if not isinstance(b,dict) or set(b)!={"at","size"}:
            raise ValueError("each blob needs exactly at and size")
        at=vector(b["at"],3,-1,1)
        if not 0<=at[2]<=1: raise ValueError("blob z must be in [0, 1]")
        out.append({"at":at,"size":vector(b["size"],3,.02,1)})
    return out

# Each row is option -> (validator, default). A new option is a row; a new archetype is a table.
_SCHEMAS={
    "shrouded_figure":{"bindings":(lambda x:integer(x,0,6),3),"gather":(_unit,.75),
                       "eye_glow":(_unit,.35),"face":(_choice("sunken","flat"),"sunken"),
                       "knot":(_flag,True),"soil":(_unit,.4)},
    "quadruped":{"build":(_choice("slender","stocky","plump"),"stocky"),"leg_length":(_unit,.5),
                 "muzzle":(_unit,.5),"ears":(_choice("round","pointed","none"),"round"),
                 "tail":(_flag,False),"eye_glow":(_unit,0.)},
    "soft_form":{"blobs":(_blobs,[{"at":[0,0,.5],"size":[1,1,1]}]),"eyes":(_flag,False),
                 "eye_glow":(_unit,0.),"straps":(lambda x:integer(x,0,2),0)},
}

def validate_archetype_options(archetype,raw):
    """Fully defaulted options for one archetype, or {} when no archetype is named."""
    raw={} if raw is None else raw
    if not isinstance(raw,dict): raise ValueError("archetype_options must be an object")
    if archetype is None:
        if raw: raise ValueError("archetype_options without archetype")
        return {}
    if archetype not in _SCHEMAS: raise ValueError("unknown archetype: "+str(archetype))
    schema=_SCHEMAS[archetype]
    unknown=sorted(set(raw)-set(schema))
    if unknown: raise ValueError("unknown archetype option: "+", ".join(unknown))
    # Defaults run through their own validator too, so a bad default fails here, not in a render.
    return {key:check(raw[key] if key in raw else copy.deepcopy(default))
            for key,(check,default) in schema.items()}

def clamp(value,lo,hi):
    """Lift a proportional size that fell under a DSL floor instead of emitting an illegal one."""
    return float(lo) if value<lo else float(hi) if value>hi else float(value)

def envelope(dimensions):
    """Design extents carrying the requested aspect ratio, with the largest axis exactly 1.0.

    The fit in organic_geometry scales each axis independently to fill spec.dimensions, so a body
    authored at the wrong aspect ratio is stretched to reach the envelope. Building to these
    extents instead keeps fit_distortion near 1.
    """
    longest=max(dimensions)
    return tuple(d/longest for d in dimensions)

def planned_bounds(organic):
    """Analytic (low, high) of the emitted primitives, in design units, before the fit.

    Cutters are excluded: they only remove material, so counting them would over-report the box
    and defeat the aspect match this exists to guarantee. Wrap sweeps are excluded too, because a
    wrap's extent is a function of the surface field that only the geometry stage evaluates. An
    anchored detail is excluded for the same reason. Blended lobes push the real surface slightly
    outside this box, so treat it as an estimate and measure fit_distortion on a real build.
    """
    lo=[float("inf")]*3; hi=[float("-inf")]*3
    def span(center,radii):
        for i in range(3):
            lo[i]=min(lo[i],center[i]-radii[i]); hi[i]=max(hi[i],center[i]+radii[i])
    for surface in organic["surfaces"]:
        for lobe in surface.get("lobes",()):
            if any(lobe.get("rotation",(0,0,0))):
                raise ValueError("planned_bounds cannot account for rotated lobes")
            span(lobe["center"],lobe["radii"])
        loft=surface.get("loft")
        if loft:
            # Amplitude scales the radius rather than adding to it; see organic_geometry.py:44.
            amp=1+loft.get("amplitude",0)
            for level in loft["levels"]:
                z,rx,ry,cx,cy=level[:5]
                span((cx,cy,z),(rx*amp,ry*amp,0))
    for detail in organic.get("details",()):
        if "center" in detail: span(detail["center"],detail["radii"])
    if lo[0]==float("inf"): raise ValueError("organic block has no bounded primitives")
    return tuple(lo),tuple(hi)

_AXES=("width","depth","height")

# (i, j): (lo, hi) means lo <= dimensions[i]/dimensions[j] <= hi. 'tallest' names an axis that
# must be the largest. A body plan outside its range would be mangled by the fit, so it is
# refused rather than silently stretched.
_ASPECT={
    "shrouded_figure":{"tallest":2,"ratios":{(0,2):(.15,.60),(1,2):(.15,.60)}},
    "quadruped":{"tallest":None,"ratios":{(2,1):(.30,1.20),(0,1):(.25,.90)}},
    "soft_form":{"tallest":None,"ratios":{(0,2):(.25,2.5),(1,2):(.25,2.5)}},
}

def check_envelope(archetype,dimensions):
    """Refuse a requested envelope the archetype's body plan is not meaningful over."""
    if archetype not in _ASPECT: raise ValueError("unknown archetype: "+str(archetype))
    rule=_ASPECT[archetype]
    # Ratios are checked before the tallest-axis rule so the message names the range that failed.
    for (i,j),(low,high) in rule["ratios"].items():
        ratio=dimensions[i]/dimensions[j]
        if not low<=ratio<=high:
            raise ValueError(f"{archetype} needs {_AXES[i]}/{_AXES[j]} in [{low}, {high}], got {ratio:.3f}")
    tallest=rule["tallest"]
    if tallest is not None and max(range(3),key=lambda k:dimensions[k])!=tallest:
        raise ValueError(f"{archetype} needs {_AXES[tallest]} to be the largest dimension")

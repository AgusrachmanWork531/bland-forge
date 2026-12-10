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

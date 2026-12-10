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

from .spec import PALETTES

def _resolution(detail):
    """Marching-cubes resolution from the spec's detail dial, inside the DSL's 48-160."""
    return int(clamp(48+round(detail*112),48,160))

def _material(color,*,profile="plush",roughness=.8,metallic=0.,emission="#000000",strength=0.):
    return {"color":color,"roughness":roughness,"metallic":metallic,"profile":profile,
            "emission":emission,"emission_strength":strength}

def allocate(weights,budget):
    """Per-part integer budgets, each at least the DSL's 64, summing to at most the asset budget."""
    floor,names=64,sorted(weights)
    if floor*len(names)>budget:
        raise ValueError(f"triangle budget {budget} is below the {floor*len(names)} this archetype needs")
    usable=int(budget*.95)
    share={n:max(floor,int(usable*weights[n]/sum(weights.values()))) for n in names}
    over=sum(share.values())-budget
    while over>0:                      # Take back from the largest parts first, never below the floor.
        n=max(names,key=lambda k:share[k])
        if share[n]<=floor: break
        take=min(over,share[n]-floor); share[n]-=take; over-=take
    return share

def _fit_to_envelope(lobes,details,target):
    """Map canonical proportions onto the requested envelope.

    The fit in organic_geometry scales each axis independently to reach spec.dimensions, so making
    the emitted box already match the requested aspect ratio is what keeps fit_distortion at 1.
    x and y stay centred on the axis; z sits on the ground, as the GROUND gate requires.
    """
    lo=[min(l["center"][i]-l["radii"][i] for l in lobes) for i in range(3)]
    hi=[max(l["center"][i]+l["radii"][i] for l in lobes) for i in range(3)]
    scale=[target[i]/(hi[i]-lo[i]) for i in range(3)]
    def place(i,v):
        return (v-lo[2])*scale[2] if i==2 else (v-(lo[i]+hi[i])/2)*scale[i]
    for lobe in lobes:
        lobe["center"]=[place(i,lobe["center"][i]) for i in range(3)]
        lobe["radii"]=[clamp(lobe["radii"][i]*scale[i],.01,10) for i in range(3)]
    for d in details:
        d["radii"]=[clamp(d["radii"][i]*scale[i],.002,2) for i in range(3)]
        if "anchor" in d:
            x,z=d["anchor"]["xz"]; d["anchor"]["xz"]=[place(0,x),place(2,z)]
        else:
            d["center"]=[place(i,d["center"][i]) for i in range(3)]
    return scale

def _requirements(out,preview):
    """Exactly what design_review.inspect_design will detect, so a block can never over-claim."""
    req=[]
    if any(s.get("cutters") for s in out["surfaces"]): req.append("carved_cavities")
    if any(s.get("loft",{}).get("folds",0)>0 and s["loft"]["amplitude"]>0 for s in out["surfaces"]):
        req.append("cloth_folds")
    if any("wrap" in s for s in out["sweeps"]): req.append("surface_wrap")
    if any(s.get("paint") for s in out["surfaces"]): req.append("surface_paint")
    if any(x["material"]["emission_strength"]>0 and x["material"]["emission"]!="#000000"
           for x in out["surfaces"]+out["details"]+out["sweeps"]): req.append("emission")
    if preview and out["render_profile"] in ("neutral","character","studio"): req.append("neutral_review")
    return req

def _quadruped_rows(table,options):
    """Expand the quadruped body plan. A dog or a bear is this expander with different numbers."""
    girth=table["girth"][options["build"]]
    lobes=[]
    for _,at,size,mods in table["lobes"]:
        rx,ry,rz=size; x,y,z=at
        if "girth" in mods: rx,ry=rx*girth,ry*girth
        if "muzzle" in mods:
            m=options["muzzle"]; ry*=.7+.9*m; y-=.05*m
        lobes.append({"center":[x,y,z],"radii":[rx,ry,rz]})
    leg=table["legs"]; rz=leg["radii"][2]*(.6+.8*options["leg_length"])
    for sx in (-1,1):
        for oy in leg["y"]:
            lobes.append({"center":[sx*leg["x"],oy,rz],"radii":[leg["radii"][0],leg["radii"][1],rz]})
    if options["ears"]!="none":
        at,size=table["ears"][options["ears"]]
        for sx in (-1,1):
            lobes.append({"center":[sx*at[0],at[1],at[2]],"radii":list(size)})
    if options["tail"]:
        at,size=table["tail"]; lobes.append({"center":list(at),"radii":list(size)})
    details=[]
    eye=table["eyes"]
    for nm,sx in (("eye_left",-1),("eye_right",1)):
        details.append({"name":nm,"radii":[eye["radius"]]*3,"glows":True,
                        "anchor":{"surface":table["surface"],"xz":[sx*eye["xz"][0],eye["xz"][1]],
                                  "side":"front","offset":.004}})
    details.append({"name":"nose","radii":[table["nose"]["radius"]]*3,"glows":False,
                    "anchor":{"surface":table["surface"],"xz":list(table["nose"]["xz"]),
                              "side":"front","offset":.004}})
    return lobes,details,[]

# Canonical proportions at body length ~1; _fit_to_envelope maps them onto the requested
# dimensions, so only the ratios here matter. Rows are (name, center, radii, modifiers).
_QUADRUPED={
    "builder":"lobe_body","rows":_quadruped_rows,"surface":"body",
    "profile":"character","band":(.18,.86),"blend":.05,
    "girth":{"slender":.86,"stocky":1.,"plump":1.18},
    "lobes":[("torso",(0,.04,.34),(.17,.26,.15),("girth",)),
             ("chest",(0,-.20,.33),(.16,.14,.14),("girth",)),
             ("haunch",(0,.26,.35),(.17,.14,.155),("girth",)),
             ("neck",(0,-.33,.38),(.11,.08,.10),()),
             ("head",(0,-.42,.43),(.115,.10,.11),()),
             ("muzzle",(0,-.46,.38),(.07,.05,.065),("muzzle",))],
    "legs":{"x":.115,"y":(-.16,.18),"radii":(.05,.055,.11)},
    "ears":{"round":((.08,-.40,.53),(.045,.035,.05)),
            "pointed":((.075,-.38,.56),(.035,.03,.085))},
    "tail":((0,.33,.40),(.05,.07,.05)),
    "eyes":{"xz":(.07,.45),"radius":.022},
    "nose":{"xz":(0,.375),"radius":.02},
}

def _lobe_body(table,options,ctx):
    """One blended surface of lobes plus anchored details, and optional wrapped straps.

    Surfaces do not blend with each other, so every part that must read as one form is a lobe of
    the single surface named by the table.
    """
    lobes,details,sweeps=table["rows"](table,options)
    target=envelope(ctx["dimensions"])
    _fit_to_envelope(lobes,details,target)
    for s in sweeps:
        # A wrap's height is declared as a fraction so it survives the envelope normalisation.
        if "z_fraction" in s: s["wrap"]["z"]=s.pop("z_fraction")*target[2]
    colors=PALETTES[ctx["palette"]]
    glow=options.get("eye_glow",0.)
    extras=details+sweeps
    weights={table["surface"]:.86}
    for part in extras: weights[part["name"]]=.14/max(1,len(extras))
    share=allocate(weights,ctx["triangle_budget"])
    out={"version":2,"resolution":_resolution(ctx["detail"]),
         "surfaces":[{"name":table["surface"],"budget":share[table["surface"]],
                      "material":_material(colors[0]),"blend":table.get("blend",.05),
                      "lobes":lobes}],
         "details":[],"sweeps":[],"render_profile":table["profile"]}
    for d in details:
        glows=d.pop("glows",False) and glow>0
        d["budget"]=share[d["name"]]
        d["material"]=_material(colors[2],profile="gloss",roughness=.25,
                                emission=colors[1] if glows else "#000000",
                                strength=glow if glows else 0.)
        out["details"].append(d)
    for s in sweeps:
        s["budget"]=share[s["name"]]
        s["material"]=_material(colors[3],profile="fabric")
        out["sweeps"].append(s)
    out["visibility_checks"]=[{"object":table["surface"],"view":"front","min_visible_fraction":.10}]
    low,high=table["band"]
    out["preview_checks"]=([{"view":v,"metric":"brightness_mean","min":low,"max":high}
                            for v in ("front","hero")] if ctx["preview"] else [])
    out["requirements"]=_requirements(out,ctx["preview"])
    return out

def _soft_form_rows(table,options):
    """Expand the broad, shallow path: proportional blobs, optional eyes, optional straps.

    Deliberately shallower than authoring lobes by hand -- positions and sizes only, no power,
    rotation or per-lobe colour -- so it stays a short payload rather than a second DSL.
    """
    lobes=[]
    for blob in options["blobs"]:
        x,y,z=blob["at"]; sx,sy,sz=blob["size"]
        lobes.append({"center":[x*.5,y*.5,z],"radii":[sx*.5,sy*.5,sz*.5]})
    details=[]
    if options["eyes"]:
        eye=table["eyes"]
        for nm,side in (("eye_left",-1),("eye_right",1)):
            details.append({"name":nm,"radii":[eye["radius"]]*3,"glows":True,
                            "anchor":{"surface":table["surface"],
                                      "xz":[side*eye["xz"][0],eye["xz"][1]],
                                      "side":"front","offset":.004}})
    sweeps=[]
    for i in range(options["straps"]):
        sweeps.append({"name":f"strap_{i+1}","z_fraction":table["straps"][i],
                       "width":.03,"depth":.012,"closed":True,
                       "wrap":{"surface":table["surface"],"center":[0,0],
                               "offset":.01,"max_inside_fraction":.05}})
    return lobes,details,sweeps

# A unit box in canonical space: x and y in [-.5, .5], z in [0, 1], then normalised to the envelope.
_SOFT_FORM={
    "builder":"lobe_body","rows":_soft_form_rows,"surface":"body",
    "profile":"neutral","band":(.30,.76),"blend":.045,
    "eyes":{"xz":(.12,.62),"radius":.05},
    "straps":(.35,.65),
}

TABLES={"quadruped":_QUADRUPED,"soft_form":_SOFT_FORM}
_BUILDERS={"lobe_body":_lobe_body}

def minimum_budget(archetype,options):
    """The smallest asset budget this archetype can be built within: one DSL floor per part."""
    table=TABLES[archetype]
    _,details,sweeps=table["rows"](table,options)
    return 64*(1+len(details)+len(sweeps))

def build_archetype(archetype,options,*,dimensions,triangle_budget,palette,seed,detail,preview):
    """Expand an archetype into an organic dict. The caller still runs validate_organic on it.

    'seed' is reserved for tables that want jitter; none of the current three use it.
    """
    if archetype not in TABLES: raise ValueError("unknown archetype: "+str(archetype))
    check_envelope(archetype,dimensions)
    ctx={"dimensions":tuple(dimensions),"triangle_budget":triangle_budget,"palette":palette,
         "seed":seed,"detail":detail,"preview":preview}
    table=TABLES[archetype]
    return _BUILDERS[table["builder"]](table,options,ctx)

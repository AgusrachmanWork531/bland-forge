"""Versioned, bounded declarative organic geometry contract.

Design coordinates are consistent arbitrary units; final fitted dimensions are meters.
No code, paths, external assets or unconstrained expressions are accepted.
"""
import math
import re

def obj(x,allowed,required=()):
    if not isinstance(x,dict) or set(x)-set(allowed) or not set(required)<=set(x):
        raise ValueError("invalid organic fields: expected "+", ".join(allowed))
    return x

def num(x,lo,hi):
    if isinstance(x,bool) or not isinstance(x,(float,int)) or not math.isfinite(x) or not lo<=x<=hi:
        raise ValueError(f"number must be finite in [{lo}, {hi}]")
    return float(x)

def integer(x,lo,hi):
    if type(x) is not int or not lo<=x<=hi:
        raise ValueError(f"integer must be in [{lo}, {hi}]")
    return x

def vector(x,n,lo,hi):
    if not isinstance(x,(tuple,list)) or len(x)!=n:
        raise ValueError(f"expected {n} coordinates")
    return [num(v,lo,hi) for v in x]

def color(x):
    if not isinstance(x,str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}",x):
        raise ValueError("expected RGB hex color")
    return x.upper()

def name(x):
    if not isinstance(x,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,62}",x):
        raise ValueError("invalid organic component name")
    return x

def seq(x,lo,hi):
    if not isinstance(x,(tuple,list)) or not lo<=len(x)<=hi:
        raise ValueError(f"array length must be in [{lo}, {hi}]")
    return x

def material(x):
    x=obj(x,("color","roughness","metallic","profile","emission","emission_strength"),("color",))
    profile=x.get("profile","matte")
    if profile not in ("matte","plush","fabric","gloss","metal"):
        raise ValueError("unknown material profile")
    return {"color":color(x["color"]),"roughness":num(x.get("roughness",.8),0,1),
            "metallic":num(x.get("metallic",0),0,1),"profile":profile,
            "emission":color(x.get("emission","#000000")),
            "emission_strength":num(x.get("emission_strength",0),0,1)}

def validate_organic(data,budget):
    if data is None: return None
    data=obj(data,("version","resolution","surfaces","details","sweeps","max_fit_distortion","visibility_checks","preview_checks","auto_repair","render_profile","requirements"),
             ("surfaces",))
    version=integer(data.get("version",1),1,2)
    resolution=integer(data.get("resolution",112),48,160)
    result={"version":version,"resolution":resolution,"surfaces":[],"details":[],"sweeps":[],
            "max_fit_distortion":num(data.get("max_fit_distortion",3),1,10)}
    seen=set(); surface_names=set(); allocated=0
    def common(item,fields,required):
        nonlocal allocated
        item=obj(item,("name","budget","material",*fields),("name","budget","material",*required))
        n=name(item["name"])
        if n in seen: raise ValueError("duplicate organic object name")
        seen.add(n)
        b=integer(item["budget"],64,100000)
        allocated+=b
        return {"name":n,"budget":b,"material":material(item["material"])}
    for item in seq(data["surfaces"],1,12):
        out=common(item,("lobes","blend","max_error","cutters","loft","paint"),())
        if ("lobes" in item)==("loft" in item):
            raise ValueError("surface requires exactly one of lobes or loft")
        if version==1 and any(k in item for k in ("cutters","loft","paint")):
            raise ValueError("advanced surface fields require organic version 2")
        out["blend"]=num(item.get("blend",.035),.001,2)
        out["max_error"]=num(item.get("max_error",.025),.001,.2)
        lobes=[]
        for lobe in seq(item.get("lobes",[]),0,32):
            lobe=obj(lobe,("center","radii","power","rotation","color"),("center","radii"))
            lobes.append({"center":vector(lobe["center"],3,-10,10),
                          "radii":vector(lobe["radii"],3,.01,10),
                          "power":num(lobe.get("power",2),1.5,6),
                          "rotation":vector(lobe.get("rotation",[0,0,0]),3,-360,360),
                          "color":color(lobe.get("color",out["material"]["color"]))})
        if "lobes" in item:
            if not lobes: raise ValueError("empty lobes")
            out["lobes"]=lobes
        if "loft" in item:
            loft=obj(item["loft"],("levels","folds","amplitude","twist"),("levels",))
            raw=seq(loft["levels"],3,48)
            widths={len(x) if isinstance(x,(tuple,list)) else 0 for x in raw}
            if len(widths)!=1 or widths-{5,6}:
                raise ValueError("loft levels need [z,rx,ry,cx,cy] or [z,rx,ry,cx,cy,gather] at one consistent width")
            # The sixth column scales 'amplitude' at that height, so amplitude stays the peak and
            # the conservative field bounds below remain valid.
            gathered=widths=={6}
            levels=[vector(x[:5],5,-10,10)+[num(x[5],0,1) if gathered else 1.0] for x in raw]
            if any(x[1]<.008 or x[2]<.008 for x in levels) or any(a[0]>=b[0] for a,b in zip(levels,levels[1:])):
                raise ValueError("loft levels [z,rx,ry,cx,cy] require increasing z and positive radii")
            out["loft"]={"levels":levels,"folds":integer(loft.get("folds",8),0,32),
                         "amplitude":num(loft.get("amplitude",.06),0,.22),
                         "twist":num(loft.get("twist",1.1),-10,10)}
        if "cutters" in item:
            cuts=[]
            for c in seq(item["cutters"],0,24):
                c=obj(c,("center","radii","rotation","power","blend","color"),("center","radii"))
                cuts.append({"center":vector(c["center"],3,-10,10),"radii":vector(c["radii"],3,.005,10),
                             "rotation":vector(c.get("rotation",[0,0,0]),3,-360,360),
                             "power":num(c.get("power",2),1.5,6),"blend":num(c.get("blend",.01),.001,.15),
                             "color":color(c.get("color",out["material"]["color"]))})
            out["cutters"]=cuts
        if "paint" in item:
            paints=[]
            for p in seq(item["paint"],0,24):
                p=obj(p,("center","radii","color","strength"),("center","radii","color"))
                paints.append({"center":vector(p["center"],3,-10,10),"radii":vector(p["radii"],3,.005,10),
                               "color":color(p["color"]),"strength":num(p.get("strength",.7),0,1)})
            out["paint"]=paints
        result["surfaces"].append(out); surface_names.add(out["name"])
    def projection(v):
        v=obj(v,("surface","xz","side","offset"),("surface","xz"))
        if v["surface"] not in surface_names or v.get("side","front") not in ("front","back"):
            raise ValueError("unknown projection surface or side")
        return {"surface":v["surface"],"xz":vector(v["xz"],2,-10,10),
                "side":v.get("side","front"),"offset":num(v.get("offset",0),-.5,.5)}
    for item in seq(data.get("details",[]),0,48):
        out=common(item,("center","anchor","radii","rotation"),("radii",))
        if ("center" in item)==("anchor" in item): raise ValueError("detail requires exactly one center or anchor")
        out["radii"]=vector(item["radii"],3,.002,2)
        out["rotation"]=vector(item.get("rotation",[0,0,0]),3,-360,360)
        if "anchor" in item: out["anchor"]=projection(item["anchor"])
        else: out["center"]=vector(item["center"],3,-10,10)
        result["details"].append(out)
    for item in seq(data.get("sweeps",[]),0,24):
        out=common(item,("points","wrap","width","depth","axis","closed","steps","sides","profile"),("width","depth"))
        if ("points" in item)==("wrap" in item):
            raise ValueError("sweep requires exactly one of points or wrap")
        if "wrap" in item and version!=2: raise ValueError("wrap requires version 2")
        points=[]
        for p in seq(item.get("points",[]),0,48):
            points.append(projection(p) if isinstance(p,dict) else vector(p,3,-10,10))
        if "points" in item:
            if len(points)<3: raise ValueError("sweep needs at least 3 points")
            out["points"]=points
        else:
            w=obj(item["wrap"],("surface","z","center","offset","tilt","max_inside_fraction"),("surface","z","center"))
            if w["surface"] not in surface_names: raise ValueError("unknown wrap surface")
            out["wrap"]={"surface":w["surface"],"z":num(w["z"],-10,10),
                         "center":vector(w["center"],2,-10,10),"offset":num(w.get("offset",.01),0,.3),
                         "tilt":num(w.get("tilt",0),-.15,.15),
                         "max_inside_fraction":num(w.get("max_inside_fraction",.05),0,.5)}
        out.update(width=num(item["width"],.002,2),depth=num(item["depth"],.002,2),
                   axis=vector(item.get("axis",[1,0,0]),3,-1,1),
                   steps=integer(item.get("steps",40),8,160),sides=integer(item.get("sides",12),6,48),
                   profile=num(item.get("profile",1),.45,1.5))
        closed=item.get("closed","wrap" in item)
        if "wrap" in item and not closed: raise ValueError("wrap must be closed")
        if type(closed) is not bool or sum(v*v for v in out["axis"])<1e-8:
            raise ValueError("invalid sweep closed or axis")
        out["closed"]=closed
        result["sweeps"].append(out)
    checks=[]
    for check in seq(data.get("visibility_checks",[]),0,32):
        check=obj(check,("object","view","min_visible_fraction"),("object","view"))
        if check["object"] not in seen or check["view"] not in ("front","back","side","top","hero"):
            raise ValueError("invalid visibility check")
        checks.append({"object":check["object"],"view":check["view"],
                       "min_visible_fraction":num(check.get("min_visible_fraction",.08),.01,1)})
    result["visibility_checks"]=checks
    preview_checks=[]
    metrics={"coverage","contrast_std","brightness_mean","edge_density","silhouette_symmetry"}
    for check in seq(data.get("preview_checks",[]),0,32):
        check=obj(check,("view","metric","min","max"),("view","metric"))
        if check["view"] not in ("front","back","side","top","hero") or check["metric"] not in metrics:
            raise ValueError("invalid preview check")
        lower=num(check.get("min",0),0,1); upper=num(check.get("max",1),0,1)
        if lower>upper: raise ValueError("preview minimum exceeds maximum")
        preview_checks.append({"view":check["view"],"metric":check["metric"],"min":lower,"max":upper})
    result["preview_checks"]=preview_checks
    auto=data.get("auto_repair",False)
    if type(auto) is not bool: raise ValueError("auto_repair must be boolean")
    result["auto_repair"]=auto
    profile=data.get("render_profile","legacy" if version==1 else "neutral")
    if profile not in ("legacy","neutral","character","studio"):
        raise ValueError("invalid render profile")
    result["render_profile"]=profile
    req=seq(data.get("requirements",[]),0,12)
    supported={"carved_cavities","cloth_folds","surface_wrap","surface_paint","emission","neutral_review"}
    if any(not isinstance(x,str) or x not in supported for x in req) or len(set(req))!=len(req):
        raise ValueError("invalid or duplicate design requirement")
    result["requirements"]=list(req)
    if allocated>budget: raise ValueError(f"allocated organic triangle budgets {allocated} exceed asset budget {budget}")
    return result

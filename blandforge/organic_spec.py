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
    x=obj(x,("color","roughness","metallic","profile"),("color",))
    profile=x.get("profile","matte")
    if profile not in ("matte","plush","fabric","gloss","metal"):
        raise ValueError("unknown material profile")
    return {"color":color(x["color"]),"roughness":num(x.get("roughness",.8),0,1),
            "metallic":num(x.get("metallic",0),0,1),"profile":profile}

def validate_organic(data,budget):
    if data is None: return None
    data=obj(data,("version","resolution","surfaces","details","sweeps","max_fit_distortion","visibility_checks","preview_checks","auto_repair"),
             ("surfaces",))
    version=integer(data.get("version",1),1,1)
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
        out=common(item,("lobes","blend","max_error"),("lobes",))
        out["blend"]=num(item.get("blend",.035),.001,2)
        out["max_error"]=num(item.get("max_error",.025),.001,.2)
        lobes=[]
        for lobe in seq(item["lobes"],1,16):
            lobe=obj(lobe,("center","radii","power","rotation","color"),("center","radii"))
            lobes.append({"center":vector(lobe["center"],3,-10,10),
                          "radii":vector(lobe["radii"],3,.01,10),
                          "power":num(lobe.get("power",2),1.5,6),
                          "rotation":vector(lobe.get("rotation",[0,0,0]),3,-360,360),
                          "color":color(lobe.get("color",out["material"]["color"]))})
        out["lobes"]=lobes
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
        out=common(item,("points","width","depth","axis","closed","steps","sides","profile"),("points","width","depth"))
        points=[]
        for p in seq(item["points"],3,48):
            points.append(projection(p) if isinstance(p,dict) else vector(p,3,-10,10))
        out.update(points=points,width=num(item["width"],.002,2),depth=num(item["depth"],.002,2),
                   axis=vector(item.get("axis",[1,0,0]),3,-1,1),
                   steps=integer(item.get("steps",40),8,160),sides=integer(item.get("sides",12),6,48),
                   profile=num(item.get("profile",1),.45,1.5))
        closed=item.get("closed",False)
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
    if allocated>budget: raise ValueError(f"allocated organic triangle budgets {allocated} exceed asset budget {budget}")
    return result

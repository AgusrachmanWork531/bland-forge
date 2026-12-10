"""Design capability preflight, separate from artistic or production approval.

A declaration proves an implementation path is present, not that the resulting image is good.
Legacy text heuristics are advisory except when requested capabilities are clearly missing.
"""
import re

def inspect_design(spec):
    cfg=spec.organic
    requested=set(cfg.get("requirements",[])) if cfg else set()
    text=spec.description.casefold()
    # Flag known intent/implementation mismatches, including the failed pocong fixture.
    patterns={"carved_cavities":r"\b(sunken face|hollow eyes|eye sockets|mouth cavity|recessed eyes)\b",
              "cloth_folds":r"\b(cloth folds|gathered cloth|burial shroud|wrinkled fabric)\b",
              "surface_wrap":r"\b(rope bindings|cloth bindings|wraparound binding)\b",
              "surface_paint":r"\b(dirty pale cloth|fabric stains|dirt stains)\b",
              "emission":r"\b(glowing eyes|emissive eyes)\b"}
    inferred={k for k,p in patterns.items() if re.search(p,text)}
    caps=set()
    if cfg:
        if any(s.get("cutters") for s in cfg["surfaces"]): caps.add("carved_cavities")
        if any(s.get("loft",{}).get("folds",0)>0 and s["loft"]["amplitude"]>0 for s in cfg["surfaces"]): caps.add("cloth_folds")
        if any("wrap" in s for s in cfg["sweeps"]): caps.add("surface_wrap")
        if any(s.get("paint") for s in cfg["surfaces"]): caps.add("surface_paint")
        if any(s["material"].get("emission_strength",0)>0 and s["material"].get("emission")!="#000000" for s in cfg["surfaces"]+cfg["details"]+cfg["sweeps"]): caps.add("emission")
        if spec.preview and cfg.get("render_profile") in ("neutral","character","studio"): caps.add("neutral_review")
    missing=sorted((requested|inferred)-caps)
    return {"required":sorted(requested),"inferred":sorted(inferred),"implemented_paths":sorted(caps),
            "missing":missing,"status":"blocked" if missing else "ready_for_build",
            "limitations":["Feature presence is not evidence of artistic resemblance.",
                           "Text heuristics cover selected phrases, not arbitrary language understanding."]}

def approval(preflight,technical_pass):
    return {"technical_status":"passed" if technical_pass else "failed",
            "design_capability_status":preflight["status"],
            "artistic_status":"review_required" if technical_pass and not preflight["missing"] else "not_approved",
            "production_status":"not_approved","production_ready":False,
            "reason":"Independent visual review and target-platform validation are required."}

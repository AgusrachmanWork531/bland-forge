"""Local stdio MCP server. No arbitrary Python, shell, or filesystem access."""
import json
import os
from pathlib import Path
import re
from mcp.server.fastmcp import FastMCP
from .runtime import plan_asset, build_asset, history

mcp=FastMCP("Bland Forge")
ROOT=Path(os.environ.get("BLAND_FORGE_WORKSPACE","workspace")).expanduser().resolve()
RUN_PATTERN=re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")
VIEWS=("hero","front","side","back","top","clay_front","clay_hero")

def run_dir(run_id):
    if not isinstance(run_id,str) or not RUN_PATTERN.fullmatch(run_id):
        raise ValueError("invalid run ID")
    p=(ROOT/run_id).resolve()
    if p.parent!=ROOT or not p.is_dir(): raise ValueError("unknown run")
    return p

def read_report(run_id):
    return json.loads((run_dir(run_id)/"report.json").read_text())

def summarize(report):
    return {"run_id":report["run_id"],"passed":report["passed"],
            "attempts":[{"attempt":a["attempt"],"passed":a["passed"],"triangles":a.get("triangles"),"defects":a["defects"]} for a in report["attempts"]],
            "artifacts":report["artifacts"],"certification":report["certification"],
            "design_preflight":report.get("design_preflight"),"approval":report.get("approval")}

@mcp.tool()
def plan_model(spec: dict) -> dict:
    """Create deterministic component plan from validated asset spec; no Blender required."""
    return plan_asset(spec)

@mcp.tool()
def inspect_design_capabilities(spec: dict) -> dict:
    """Check requested and inferred design requirements before spending compute."""
    from .spec import AssetSpec
    from .design_review import inspect_design
    return inspect_design(AssetSpec.parse(spec))

@mcp.tool()
def inspect_spatial_relations(spec: dict) -> dict:
    """Inspect expected anchors, bounding box, and possible contact gaps."""
    return plan_asset(spec)["spatial"]

@mcp.tool()
def generate_silhouette(spec: dict, view: str="front") -> str:
    """Get coarse AABB silhouette in front, side, or top view."""
    if view not in ("front","side","top"): raise ValueError("unknown view")
    planned=plan_asset(spec)
    if not planned["silhouettes"]: raise ValueError("organic silhouettes require a completed render; use analyze_render")
    return planned["silhouettes"][view]

@mcp.tool()
def build_model(spec: dict, attempts: int=3) -> dict:
    """Build isolated asset, run geometry gates, export only on success, and return a compact report."""
    return summarize(build_asset(spec,workspace=ROOT,attempts=attempts))

@mcp.tool()
def run_quality_gate(run_id: str) -> dict:
    """Read the recorded technical QA decision for an existing run."""
    return summarize(read_report(run_id))

@mcp.tool()
def inspect_geometry(run_id: str) -> dict:
    """Inspect recorded actual Blender mesh topology and dimensions."""
    a=read_report(run_id)["attempts"][-1]
    return {k:a.get(k) for k in ("objects","bounds","dimensions","triangles","surface_overlaps","organic","visibility_checks","defects","limitations")}

@mcp.tool()
def analyze_render(run_id: str, view: str="hero") -> dict:
    """Return numerical render metrics and actual image silhouette, not the image."""
    from .render_analysis import analyze_png
    if view not in VIEWS: raise ValueError("unknown view")
    report=read_report(run_id)
    entry=report["artifacts"].get(view+".png")
    if not entry: raise ValueError("preview unavailable")
    root=run_dir(run_id); path=(root/entry["path"]).resolve()
    if root not in path.parents: raise ValueError("invalid artifact path")
    return analyze_png(path)

@mcp.tool()
def inspect_render_metrics(run_id: str) -> dict:
    """Read cached multi-view preview evidence; no image data returned."""
    return read_report(run_id)["attempts"][-1].get("preview_analysis",{"status":"not_run"})

@mcp.tool()
def inspect_design_quality(run_id: str) -> dict:
    """Expose measured quality evidence without inventing an artistic score."""
    r=read_report(run_id); a=r["attempts"][-1]
    o=a.get("organic",{})
    return {"run_id":run_id,"technical_pass":r["passed"],
            "organic_quality":o.get("objects",{}),"fit_distortion":o.get("fit_distortion"),
            "visibility_checks":a.get("visibility_checks",[]),
            "render_analysis":a.get("preview_analysis",{"status":"not_run"}),
            "artistic_status":"requires review","roblox_status":"requires Studio import and acceptance",
            "design_preflight":r.get("design_preflight"),"approval":r.get("approval")}

@mcp.tool()
def evaluate_semantics(run_id: str, view: str="hero") -> dict:
    """Compare a render to its saved description using an operator-configured local checkpoint."""
    from .semantic import compare
    weights=os.environ.get("BLAND_FORGE_CLIP_WEIGHTS")
    if not weights: raise ValueError("set BLAND_FORGE_CLIP_WEIGHTS to a trusted local checkpoint")
    if view not in VIEWS: raise ValueError("unknown view")
    report=read_report(run_id)
    description=report["spec"]["description"]
    if not description.strip(): raise ValueError("asset description required")
    entry=report["artifacts"].get(view+".png")
    if not entry: raise ValueError("preview unavailable")
    root=run_dir(run_id); path=(root/entry["path"]).resolve()
    if root not in path.parents: raise ValueError("invalid artifact path")
    return compare(path,description,weights)

@mcp.tool()
def compare_asset_versions(first: str, second: str) -> dict:
    """Compare two recorded builds without transferring vertices or images."""
    a,b=read_report(first),read_report(second)
    x,y=a["attempts"][-1],b["attempts"][-1]
    t1,t2=x.get("triangles"),y.get("triangles")
    return {"before":summarize(a),"after":summarize(b),"triangle_delta":None if t1 is None or t2 is None else t2-t1}

@mcp.tool()
def suggest_geometry_repair(run_id: str) -> dict:
    """Suggest targeted next actions; do not claim unsupported automatic repairs."""
    advice={"TRIANGLE_BUDGET":"Reduce detail or change budget only with user approval.",
            "ENVELOPE":"Inspect actual dimensions; correct component scale.",
            "GROUND":"Adjust lowest component to Z=0.",
            "NONMANIFOLD":"Inspect named mesh boundary and rebuild affected component.",
            "DEGENERATE":"Inspect face area and remove invalid geometry.",
            "CONNECTIVITY":"Rebuild affected component or separate intended islands.",
            "UV_MATERIAL":"Create UV map and assign material to affected component.",
            "AABB_CONTACT":"Inspect assembly anchor and actual surface contact.",
            "BLENDER_EXIT":"Inspect local Blender log and installed version.",
            "ORGANIC_EXECUTION":"Inspect host geometry log, dependencies or failed surface projection.",
            "SURFACE_ERROR":"Increase this part's allocation within the total budget, adjust grid resolution or simplify its lobe design.",
            "PART_BUDGET":"Reduce this component's detail; do not silently increase the asset budget.",
            "DISCONNECTED":"Check overlap between organic lobes; repair the affected surface.",
            "OCCLUDED_FEATURE":"Inspect the named part and view, then correct its surface offset or placement.",
            "WRAP_PENETRATION":"Adjust radial offset, cross section or wrap position; inspect the entire circumference.",
            "DESIGN_CAPABILITY_MISSING":"Replace the unsupported visual approximation with the required modeling operation.",
            "EXECUTION":"Inspect runtime or timeout failure."}
    a=read_report(run_id)["attempts"][-1]
    return {"repairs":[{**d,"recommendation":advice.get(d["code"],"Inspect the reported failure.")} for d in a["defects"]]}

@mcp.tool()
def list_asset_history(category: str | None=None, limit: int=10) -> list:
    """Retrieve lightweight local build history."""
    return history(ROOT,limit,category)

def main():
    mcp.run(transport="stdio")

if __name__=="__main__":
    main()

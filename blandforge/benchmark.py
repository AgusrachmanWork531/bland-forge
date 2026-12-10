"""Repeatable smoke benchmark across every supported archetype."""
import argparse
import json
from pathlib import Path
import time
from .runtime import build_asset, atomic_json
from .spec import CATEGORIES

DIMS={"building":[8,6,5],"vehicle":[2.4,4.2,2.1],"tree":[3,3,5],
      "animal":[1.4,2.2,1.5],"furniture":[1,1,1.5],"prop":[1,1,1],"accessory":[.5,.5,.4]}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--workspace",default="workspace/benchmark")
    p.add_argument("--blender")
    p.add_argument("--preview",action="store_true")
    args=p.parse_args()
    results=[]
    for category in CATEGORIES:
        start=time.monotonic()
        report=build_asset({"name":category,"category":category,"dimensions":DIMS[category],"preview":args.preview,"triangle_budget":6000},args.workspace,args.blender)
        last=report["attempts"][-1]
        results.append({"category":category,"run_id":report["run_id"],"passed":report["passed"],"triangles":last.get("triangles"),"defects":last["defects"],"elapsed_seconds":round(time.monotonic()-start,2)})
    summary={"passed":all(r["passed"] for r in results),"results":results,"scope":"technical smoke tests only"}
    atomic_json(Path(args.workspace)/"benchmark.json",summary)
    print(json.dumps(summary,indent=2))
    return 0 if summary["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())

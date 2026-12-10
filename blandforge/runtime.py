"""Subprocess isolation, bounded retries, atomic reports and local asset history."""
import hashlib
import copy
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from dataclasses import replace
from .spec import AssetSpec
from .design import generate
from .spatial import inspect_plan, silhouette
from .design_review import inspect_design, approval
from .archetype import organic_source

def locate_blender(explicit=None):
    candidate=explicit or os.environ.get("BLENDER_BIN") or shutil.which("blender")
    if not candidate and Path("/Applications/Blender.app/Contents/MacOS/Blender").is_file():
        candidate="/Applications/Blender.app/Contents/MacOS/Blender"
    if not candidate:
        raise RuntimeError("Blender not found; set BLENDER_BIN or install Blender")
    resolved=shutil.which(str(candidate)) or str(Path(candidate).expanduser().resolve())
    if not Path(resolved).is_file() or not os.access(resolved,os.X_OK):
        raise RuntimeError("Blender executable is not accessible")
    return resolved

def atomic_json(path,data):
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(data,indent=2,allow_nan=False),encoding="utf-8")
    temp.replace(path)

def file_sha256(path):
    digest=hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""):
            digest.update(chunk)
    return digest.hexdigest()

def preview_report(folder, names):
    try:
        from .render_analysis import analyze_png
        import cv2
        import numpy
    except ImportError:
        return {"status":"not_run","reason":"install analysis extras","views":{}}
    views={}; defects=[]
    for n in names:
        try:
            metrics=analyze_png(folder/n)
            views[n]=metrics
            if not metrics["valid"] or metrics.get("touches_frame"):
                defects.append({"code":"PREVIEW_FRAMING","detail":n})
        except (ValueError,OSError,cv2.error) as exc:
            defects.append({"code":"PREVIEW_ANALYSIS","detail":f"{n}: {exc}"})
    return {"status":"fail" if defects else "pass","views":views,"defects":defects}

def evaluate_preview_checks(preview,checks):
    if not checks: return []
    failures=[]
    for check in checks:
        value=preview.get("views",{}).get(check["view"]+".png",{}).get(check["metric"])
        if value is None or not check["min"]<=value<=check["max"]:
            failures.append({"code":"PREVIEW_METRIC","detail":{**check,"actual":value}})
    return failures

def repair_organic(spec,report):
    """Opt-in targeted quality repair; never increase total asset triangle budget."""
    if spec.organic is None or not spec.organic["auto_repair"]: return None
    defects=report.get("defects",[])
    if not defects or any(d["code"]!="SURFACE_ERROR" for d in defects): return None
    cfg=copy.deepcopy(spec.organic)
    targets={d["detail"] for d in defects}
    changed=False
    if cfg["resolution"]<160:
        cfg["resolution"]=min(160,cfg["resolution"]+16); changed=True
    allocated=sum(x["budget"] for x in cfg["surfaces"]+cfg["details"]+cfg["sweeps"])
    spare=spec.triangle_budget-allocated
    for part in cfg["surfaces"]:
        if part["name"] in targets and spare>0:
            delta=min(spare,max(64,part["budget"]//4),100000-part["budget"])
            if delta>0:
                part["budget"]+=delta; spare-=delta; changed=True
    return replace(spec,organic=cfg) if changed else None

def plan_asset(data):
    spec=AssetSpec.parse(data)
    design=inspect_design(spec)
    if spec.organic is not None:
        cfg=spec.organic
        entries=cfg["surfaces"]+cfg["details"]+cfg["sweeps"]
        graph={x["name"]:x.get("anchor",{}).get("surface") for x in entries}
        return {"spec":spec.to_dict(),"design_preflight":design,"organic_source":organic_source(data),"parts":entries,"spatial":{"graph":graph,"parts":len(entries),
                 "allocated_triangles":sum(x["budget"] for x in entries),"contact_warnings":[],
                 "visibility_checks":cfg["visibility_checks"],"method":"declarative organic plan; surface projection checked during build"},
                "silhouettes":{},"limitations":["Use actual render metrics after build; organic plan has no AABB silhouette."]}
    parts=generate(spec)
    return {"spec":spec.to_dict(),"design_preflight":design,"organic_source":organic_source(data),"parts":[p.to_dict() for p in parts],
            "spatial":inspect_plan(parts,spec.dimensions),
            "silhouettes":{n:silhouette(parts,a) for n,a in [("front",(0,2)),("side",(1,2)),("top",(0,1))]}}

def remember(root,spec,report):
    with sqlite3.connect(root/"history.sqlite3",timeout=10) as db:
        db.execute("CREATE TABLE IF NOT EXISTS runs (run_id TEXT PRIMARY KEY, name TEXT, category TEXT, passed INTEGER, spec TEXT, report TEXT, created REAL)")
        db.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?)",(report["run_id"],spec.name,spec.category,int(report["passed"]),json.dumps(spec.to_dict()),json.dumps(report),time.time()))

def history(root,limit=10,category=None):
    root=Path(root)
    if not (root/"history.sqlite3").is_file(): return []
    limit=max(1,min(50,int(limit)))
    with sqlite3.connect(root/"history.sqlite3",timeout=10) as db:
        rows=db.execute("SELECT run_id,name,category,passed,created FROM runs WHERE (? IS NULL OR category=?) ORDER BY created DESC LIMIT ?",(category,category,limit)).fetchall()
    return [dict(zip(("run_id","name","category","passed","created"),r)) for r in rows]

def build_asset(data,workspace="workspace",blender=None,attempts=3,timeout=240):
    spec=AssetSpec.parse(data)
    if type(attempts) is not int or not 1<=attempts<=5 or not 1<=timeout<=900:
        raise ValueError("invalid attempts or timeout")
    design=inspect_design(spec)
    root=Path(workspace).expanduser().resolve()
    root.mkdir(parents=True,exist_ok=True)
    run=Path(tempfile.mkdtemp(prefix=spec.name+"-",dir=root))
    worker=Path(__file__).with_name("blender_worker.py")
    current=spec; reports=[]; artifacts={}
    if design["missing"]:
        report={"run_id":run.name,"passed":False,"workspace":str(run),
                "attempts":[{"attempt":1,"passed":False,"defects":[{"code":"DESIGN_CAPABILITY_MISSING","detail":design["missing"]}]}],
                "artifacts":{},"spec":spec.to_dict(),"effective_spec":spec.to_dict(),
                "design_preflight":design,"organic_source":organic_source(data),"approval":approval(design,False),
                "certification":"blocked: design capability missing"}
        atomic_json(run/"report.json",report)
        remember(root,spec,report)
        return report
    exe=locate_blender(blender)
    for i in range(attempts):
        folder=run/f"attempt-{i+1}"
        folder.mkdir()
        atomic_json(folder/"spec.json",current.to_dict())
        cmd=[exe,"--background","--factory-startup","--python-exit-code","1","--python",str(worker),"--","--spec",str(folder/"spec.json"),"--out",str(folder)]
        try:
            if current.organic is not None:
                organic_cmd=[sys.executable,"-m","blandforge.organic_geometry","--spec",str(folder/"spec.json"),"--out",str(folder)]
                with (folder/"organic.log").open("w") as log:
                    op=subprocess.run(organic_cmd,stdout=log,stderr=subprocess.STDOUT,timeout=timeout,check=False)
                organic_report=folder/"organic.json"
                if op.returncode or not organic_report.is_file():
                    evidence=json.loads(organic_report.read_text()) if organic_report.is_file() else {
                        "passed":False,"defects":[{"code":"ORGANIC_EXECUTION","detail":(folder/"organic.log").read_text(errors="replace")[-4000:]}]}
                    reports.append({"attempt":i+1,**evidence})
                    repaired=repair_organic(current,evidence)
                    if repaired is not None and i+1<attempts:
                        reports[-1]["repair"]={"next_resolution":repaired.organic["resolution"],
                                                "next_surface_budgets":{s["name"]:s["budget"] for s in repaired.organic["surfaces"]}}
                        current=repaired
                        continue
                    break
                if not json.loads(organic_report.read_text())["passed"]:
                    reports.append({"attempt":i+1,**json.loads(organic_report.read_text())})
                    break
            with (folder/"blender.log").open("w") as log:
                p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=timeout,check=False)
            if p.returncode:
                reports.append({"attempt":i+1,"passed":False,"defects":[{"code":"BLENDER_EXIT","detail":{"exit_code":p.returncode,"log_tail":(folder/"blender.log").read_text(errors="replace")[-4000:]}}]})
                break
            geo=json.loads((folder/"geometry.json").read_text())
        except (subprocess.TimeoutExpired,OSError,ValueError) as e:
            reports.append({"attempt":i+1,"passed":False,"defects":[{"code":"EXECUTION","detail":str(e)}]})
            break
        reports.append({"attempt":i+1,"detail":current.detail,**geo})
        if geo["passed"]:
            names=["asset.blend","asset.fbx","asset.glb"]+(["organic_source.glb","organic.json"] if current.organic is not None else [])+(["hero.png","front.png","side.png","back.png","top.png"] if current.preview else [])
            if current.organic is not None and current.organic["version"]==2 and current.preview:
                names+=["clay_front.png","clay_hero.png"]
            if all((folder/n).is_file() and (folder/n).stat().st_size for n in names):
                preview=preview_report(folder,[n for n in names if n.endswith(".png")]) if current.preview else {"status":"not_requested"}
                if current.organic is not None:
                    failures=evaluate_preview_checks(preview,current.organic["preview_checks"])
                    if failures:
                        preview["status"]="fail"
                        preview.setdefault("defects",[]).extend(failures)
                reports[-1]["preview_analysis"]=preview
                if preview["status"]=="fail":
                    reports[-1]["passed"]=False
                    reports[-1]["defects"].extend(preview["defects"])
                else:
                    artifacts={n:{"path":str((folder/n).relative_to(run)),"sha256":file_sha256(folder/n)} for n in names}
            else:
                reports[-1]["passed"]=False
                reports[-1]["defects"].append({"code":"MISSING_OUTPUT","detail":"export or preview missing"})
            break
        # Only automatic repair currently implemented: reduce complexity on budget failure.
        if current.organic is None and {d["code"] for d in geo["defects"]}=={"TRIANGLE_BUDGET"} and current.detail>0:
            current=replace(current,detail=max(0,current.detail-.4))
        else:
            break
    passed=bool(artifacts) and reports[-1]["passed"]
    report={"run_id":run.name,"passed":passed,"workspace":str(run),"attempts":reports,"artifacts":artifacts,"spec":spec.to_dict(),"effective_spec":current.to_dict(),"design_preflight":design,"organic_source":organic_source(data),"approval":approval(design,passed),
            "certification":"technical only; aesthetics and Roblox import not verified"}
    atomic_json(run/"report.json",report)
    remember(root,spec,report)
    return report

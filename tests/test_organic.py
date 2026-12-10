import json
from pathlib import Path
import pytest
from blandforge.spec import AssetSpec
from blandforge.runtime import plan_asset

def sample():
    return {"name":"organic-test","category":"prop","dimensions":[1,1,1.4],"triangle_budget":2400,
            "organic":{"resolution":64,"surfaces":[{"name":"shell","budget":1600,"material":{"color":"#B9804F","profile":"plush"},
                      "blend":.07,"lobes":[{"center":[0,0,.4],"radii":[.4,.4,.4]},
                                           {"center":[0,0,.8],"radii":[.36,.36,.35],"power":2.5}]}],
                      "details":[{"name":"eye","budget":160,"material":{"color":"#241913"},
                                  "anchor":{"surface":"shell","xz":[.12,.85],"offset":.004},"radii":[.04,.03,.05]}],
                      "sweeps":[{"name":"handle","budget":400,"material":{"color":"#A5754B"},
                                 "points":[[-.15,0,1.05],[-.1,0,1.25],[.1,0,1.25],[.15,0,1.05]],
                                 "width":.05,"depth":.05,"axis":[0,1,0],"steps":20,"sides":10}]}}

@pytest.mark.parametrize("file",["capybara_organic.json","capybara_professional.json"])
def test_regression_specs(file):
    data=json.loads((Path(__file__).parent.parent/"examples"/file).read_text())
    spec=AssetSpec.parse(data)
    assert AssetSpec.parse(json.loads(json.dumps(spec.to_dict())))==spec
    assert plan_asset(data)["spatial"]["allocated_triangles"]<=spec.triangle_budget

def test_reject_overbudget():
    d=sample(); d["triangle_budget"]=100
    with pytest.raises(ValueError): AssetSpec.parse(d)

def test_reject_invalid_anchor():
    d=sample(); d["organic"]["details"][0]["anchor"]["surface"]="unknown"
    with pytest.raises(ValueError): AssetSpec.parse(d)

def test_reject_combined_modes():
    d=sample();d["components"]=[{"name":"x","shape":"box","center":[0,0,0],"size":[1,1,1]}]
    with pytest.raises(ValueError): AssetSpec.parse(d)

def test_real_geometry_and_glb_roundtrip(tmp_path):
    pytest.importorskip("vtk");pytest.importorskip("skimage");pytest.importorskip("trimesh")
    from blandforge.organic_geometry import generate_geometry,export_glb
    s=AssetSpec.parse(sample())
    items,report=generate_geometry(s)
    assert report["passed"],report
    assert len(items)==3
    assert report["triangles"]<=s.triangle_budget
    assert report["objects"]["shell"]["components"]==1
    export_glb(items,tmp_path/"model.glb")
    assert (tmp_path/"model.glb").stat().st_size>1000

def test_closed_sweep_is_watertight():
    pytest.importorskip("vtk");pytest.importorskip("skimage");pytest.importorskip("trimesh")
    from blandforge.organic_geometry import sweep,stats
    p={"points":[[1,0,0],[0,0,1],[-1,0,0],[0,0,-1]],"closed":True,"width":.08,"depth":.08,"axis":[0,1,0],"steps":48,"sides":8,"budget":800,"profile":1}
    info=stats(sweep(p,{}))
    assert info["watertight"] and info["winding_consistent"] and info["components"]==1

def test_custom_high_detail_no_silent_16_segment_cap():
    from blandforge.design import generate
    s=AssetSpec.parse({"name":"detail","category":"prop","detail":1,"components":[{"name":"body","shape":"sphere","center":[0,0,0],"size":[1,1,1],"segments":48}]})
    assert generate(s)[0].segments==48

@pytest.mark.parametrize("file",["capybara_organic.json","capybara_professional.json"])
def test_actual_capybara_geometry(file,tmp_path):
    pytest.importorskip("vtk");pytest.importorskip("skimage");pytest.importorskip("trimesh")
    from blandforge.organic_geometry import generate_geometry,export_glb
    data=json.loads((Path(__file__).parent.parent/"examples"/file).read_text())
    s=AssetSpec.parse(data)
    items,report=generate_geometry(s)
    assert report["passed"],report
    assert report["triangles"]<=s.triangle_budget
    assert report["objects"]["plush_shell"]["components"]==1
    export_glb(items,tmp_path/"capybara.glb")

def test_repair_never_increases_total_budget():
    from blandforge.runtime import repair_organic
    d=sample();d["organic"]["auto_repair"]=True
    s=AssetSpec.parse(d)
    fixed=repair_organic(s,{"defects":[{"code":"SURFACE_ERROR","detail":"shell"}]})
    assert fixed is not None
    assert fixed.organic["resolution"]>s.organic["resolution"]
    assert sum(x["budget"] for x in fixed.organic["surfaces"]+fixed.organic["details"]+fixed.organic["sweeps"])<=s.triangle_budget
    assert fixed.organic["surfaces"][0]["max_error"]==s.organic["surfaces"][0]["max_error"]
    assert repair_organic(s,{"defects":[{"code":"NONMANIFOLD","detail":"shell"}]}) is None

def test_preview_metric_gate():
    from blandforge.runtime import evaluate_preview_checks
    check={"view":"front","metric":"coverage","min":.15,"max":.8}
    assert evaluate_preview_checks({"views":{"front.png":{"coverage":.3}}},[check])==[]
    assert evaluate_preview_checks({"views":{"front.png":{"coverage":.03}}},[check])[0]["code"]=="PREVIEW_METRIC"
    assert evaluate_preview_checks({"views":{}},[check])[0]["code"]=="PREVIEW_METRIC"

def test_visibility_rejects_unknown_feature():
    d=sample();d["organic"]["visibility_checks"]=[{"object":"unknown","view":"front"}]
    with pytest.raises(ValueError): AssetSpec.parse(d)

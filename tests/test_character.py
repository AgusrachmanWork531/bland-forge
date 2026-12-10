import json
from pathlib import Path
import pytest
from blandforge.spec import AssetSpec
from blandforge.design_review import inspect_design,approval
from blandforge.runtime import build_asset

ROOT=Path(__file__).parent.parent
def load(name):
    return json.loads((ROOT/"examples"/name).read_text())

def test_negative_pocong_blocks_before_blender(tmp_path):
    data=load("pocong_negative.json")
    result=build_asset(data,workspace=tmp_path,blender="/nonexistent")
    assert not result["passed"] and not result["artifacts"]
    assert result["attempts"][0]["defects"][0]["code"]=="DESIGN_CAPABILITY_MISSING"
    assert {"carved_cavities","cloth_folds","surface_wrap","surface_paint","emission"}<=set(result["design_preflight"]["missing"])

def test_technical_pass_never_means_production_approved():
    assert not approval({"status":"ready_for_build","missing":[]},True)["production_ready"]

def test_new_fixture_contract_roundtrip():
    s=AssetSpec.parse(load("pocong_v03.json"))
    assert s==AssetSpec.parse(json.loads(json.dumps(s.to_dict())))
    assert inspect_design(s)["missing"]==[]

def test_cavity_actual_field_and_paint():
    np=pytest.importorskip("numpy")
    pytest.importorskip("trimesh");pytest.importorskip("skimage")
    from blandforge.organic_geometry import Field
    s=AssetSpec.parse(load("pocong_v03.json"))
    face=s.organic["surfaces"][1]
    field=Field(face)
    cutter=face["cutters"][0]["center"]
    assert field.evaluate(np.array(cutter))>0
    # Nearby forehead remains solid.
    assert field.evaluate(np.array([0,-.09,1.78]))<0
    shroud=Field(s.organic["surfaces"][0])
    assert np.isfinite(shroud.evaluate(np.array([0,0,.9])))
    assert shroud.evaluate(np.array([0,0,.9]))<0
    a=shroud.radial([0,0],.92,0,0)
    assert abs(float(shroud.evaluate(a)))<.0001

def test_full_pocong_geometry_and_emission(tmp_path):
    pytest.importorskip("vtk");pytest.importorskip("trimesh");pytest.importorskip("skimage")
    import struct
    from blandforge.organic_geometry import generate_geometry,export_glb
    s=AssetSpec.parse(load("pocong_v03.json"))
    meshes,report=generate_geometry(s)
    assert report["passed"],{"defects":report["defects"],"wraps":{k:v.get("inside_fraction") for k,v in report["objects"].items() if "inside_fraction" in v}}
    assert report["triangles"]<=s.triangle_budget
    assert all(report["objects"][n]["inside_fraction"]<=.025 for n in ("neck_binding","ankle_binding","head_binding","waist_binding"))
    out=tmp_path/"character.glb"
    export_glb(meshes,out)
    b=out.read_bytes();size=struct.unpack_from("<I",b,12)[0];g=json.loads(b[20:20+size])
    assert sum(any(x>0 for x in m.get("emissiveFactor",[])) for m in g["materials"])==2

def test_exact_original_rejected_fixture(tmp_path):
    original=load("pocong_v02_rejected.json")
    assert original["name"]=="pocong-terrifying-professional"
    result=build_asset(original,workspace=tmp_path,blender="/nonexistent")
    assert result["passed"] is False
    assert result["approval"]["production_ready"] is False
    assert len(result["design_preflight"]["missing"])>=5

import json
from pathlib import Path
import pytest
from blandforge.spec import AssetSpec
from blandforge.design import generate
from blandforge.spatial import inspect_plan

def test_custom_tower():
    data=json.loads((Path(__file__).parent.parent/"examples/custom_tower.json").read_text())
    s=AssetSpec.parse(data)
    # Serialized validated input must round-trip across the Blender worker boundary.
    assert AssetSpec.parse(json.loads(json.dumps(s.to_dict())))==s
    p=generate(s)
    assert len(p)==6
    assert p[-1].parent=="roof"
    info=inspect_plan(p,s.dimensions)
    assert not info["contact_warnings"]
    assert info["bounds"][0]==pytest.approx([-2,-2,0])
    assert info["bounds"][1]==pytest.approx([2,2,7])

def test_custom_rejects_forward_parent():
    data={"name":"test","category":"prop","components":[{"name":"a","shape":"box","center":[0,0,0],"size":[1,1,1],"parent":"b"}]}
    with pytest.raises(ValueError): AssetSpec.parse(data)

def test_custom_rejects_arbitrary_code():
    data={"name":"test","category":"prop","components":[{"name":"a","shape":"box","center":[0,0,0],"size":[1,1,1],"code":"print(1)"}]}
    with pytest.raises(ValueError): AssetSpec.parse(data)

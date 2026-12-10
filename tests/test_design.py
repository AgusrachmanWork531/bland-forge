import math
import pytest
from blandforge.spec import AssetSpec, CATEGORIES
from blandforge.design import generate, bounds, graph, attach_center, Part
from blandforge.spatial import inspect_plan, silhouette

@pytest.mark.parametrize("category", CATEGORIES)
def test_deterministic_envelope(category):
    s=AssetSpec.parse({"name":"demo","category":category,"dimensions":[2,4,3]})
    p=generate(s)
    assert p==generate(s)
    info=inspect_plan(p,s.dimensions)
    assert info["parts"]==len(p)
    lo,hi=info["bounds"]
    assert lo==pytest.approx([-1,-2,0])
    assert hi==pytest.approx([1,2,3])
    assert len(silhouette(p).splitlines())==24
    assert all(len(row)==24 for row in silhouette(p).splitlines())

@pytest.mark.parametrize("field,value",[("name","../escape"),("detail",float("nan")),("triangle_budget",True),("dimensions",[1,0,1]),("category","unknown"),("resolution",4096)])
def test_invalid(field,value):
    with pytest.raises(ValueError):
        AssetSpec.parse({"name":"demo","category":"tree",field:value})

def test_anchor():
    p=Part("p","box",(0,0,1),(2,2,2),"#000000")
    assert attach_center(p,(0,0,1),(1,1,1),(0,0,-1))==(0,0,2.5)

def test_graph_rejects_missing_parent():
    with pytest.raises(ValueError):
        graph([Part("x","box",(0,0,0),(1,1,1),"#000000","missing")])

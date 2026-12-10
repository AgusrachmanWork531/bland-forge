"""Cloth gathers near bindings and relaxes elsewhere, so fold depth must vary along the body."""
import pytest
from blandforge.organic_spec import validate_organic

FLAT=[[0,.25,.25,0,0],[1,.25,.25,0,0],[2,.25,.25,0,0]]

def spec(levels,**loft):
    cfg={"folds":8,"amplitude":.18,"twist":0,"levels":levels}; cfg.update(loft)
    return {"version":2,"surfaces":[{"name":"shell","budget":2000,
            "material":{"color":"#C0C0C0"},"loft":cfg}]}

def levels_of(data):
    return validate_organic(data,100000)["surfaces"][0]["loft"]["levels"]

def test_five_column_levels_still_parse_and_gather_at_full_amplitude():
    assert [l[5] for l in levels_of(spec(FLAT))]==[1.0,1.0,1.0]

def test_sixth_column_sets_the_per_level_fold_scale():
    lv=[[0,.25,.25,0,0,0.0],[1,.25,.25,0,0,1.0],[2,.25,.25,0,0,0.5]]
    assert [l[5] for l in levels_of(spec(lv))]==[0.0,1.0,0.5]

def test_fold_scale_above_one_is_rejected_so_amplitude_stays_the_peak():
    lv=[[0,.25,.25,0,0,0.0],[1,.25,.25,0,0,1.4],[2,.25,.25,0,0,0.5]]
    with pytest.raises(ValueError,match=r"\[0, 1\]"): validate_organic(spec(lv),100000)

def test_mixed_level_widths_are_rejected_so_a_typo_cannot_pass():
    lv=[[0,.25,.25,0,0],[1,.25,.25,0,0,1.0],[2,.25,.25,0,0]]
    with pytest.raises(ValueError,match="consistent width"): validate_organic(spec(lv),100000)

def test_fold_depth_actually_follows_the_per_level_scale():
    np=pytest.importorskip("numpy")
    from blandforge.organic_geometry import Field
    lv=[[0,.25,.25,0,0,0.0],[1,.25,.25,0,0,0.0],[2,.25,.25,0,0,1.0]]
    field=Field(validate_organic(spec(lv),100000)["surfaces"][0])
    def spread(z):
        ang=np.linspace(0,2*np.pi,96,endpoint=False)
        pts=field.radial_many([0,0],np.full_like(ang,z),ang,np.zeros_like(ang))
        r=np.hypot(pts[...,0],pts[...,1])
        return float(r.max()-r.min())
    assert spread(.5)<.005, "surface must stay smooth where the scale is zero"
    assert spread(1.9)>.05, "surface must gather where the scale is one"

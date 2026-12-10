"""Lighting profiles are role-tagged data, so the key/fill intent is checkable without Blender."""
import pytest
from blandforge.render_profile import render_profile

def power(profile,role):
    return next(l["power"] for l in profile["lights"] if l["role"]==role)

def test_character_key_dominates_fill_so_the_form_is_not_flat():
    # The blown-out pocong build measured contrast_std 0.045 under an even four-light wash.
    p=render_profile("character")
    assert power(p,"key")/power(p,"fill")>=3

def test_character_keeps_a_rim_light_for_silhouette_separation():
    assert power(render_profile("character"),"rim")>0

def test_character_ambient_is_dimmer_than_the_shared_default_world():
    assert render_profile("character")["world"][1]<render_profile("legacy")["world"][1]

def test_legacy_profile_is_unchanged_so_existing_assets_keep_their_baseline():
    p=render_profile("legacy")
    assert p["exposure"]==-1.35 and p["world"]==(.35,.5)
    assert [(l["at"],l["power"],l["size"]) for l in p["lights"]]==[((1,-1,2),350,1.4),((-1,-1,1),160,1.0),((0,1,2),220,1.0)]

def test_neutral_profile_is_unchanged_so_only_character_is_retuned():
    p=render_profile("neutral")
    assert p["exposure"]==0.65 and p["world"]==(.35,.5)
    assert [(l["at"],l["power"],l["size"]) for l in p["lights"]]==[((1,-2,1.3),440,1.6),((-1,-1.4,.65),280,1.3),((0,1.5,1.4),340,1.6),((0,-.4,-.4),80,1.0)]

def test_unknown_profile_is_rejected():
    with pytest.raises(KeyError):
        render_profile("cinematic")

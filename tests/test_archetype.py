import pytest
from blandforge.archetype import ARCHETYPES, validate_archetype_options

def test_registry_is_the_three_approved_paths():
    assert ARCHETYPES == ("shrouded_figure", "quadruped", "soft_form")

def test_options_fill_defaults():
    o = validate_archetype_options("shrouded_figure", {})
    assert o == {"bindings": 3, "gather": .75, "eye_glow": .35,
                 "face": "sunken", "knot": True, "soil": .4}

def test_options_keep_supplied_values():
    assert validate_archetype_options("quadruped", {"build": "plump", "tail": True})["build"] == "plump"
    assert validate_archetype_options("quadruped", {"build": "plump", "tail": True})["tail"] is True

def test_unknown_archetype_is_rejected():
    with pytest.raises(ValueError, match="unknown archetype"):
        validate_archetype_options("dragon", {})

def test_no_archetype_allows_only_empty_options():
    assert validate_archetype_options(None, None) == {}
    assert validate_archetype_options(None, {}) == {}
    with pytest.raises(ValueError, match="archetype_options without archetype"):
        validate_archetype_options(None, {"gather": .5})

def test_option_out_of_range_is_rejected():
    with pytest.raises(ValueError):
        validate_archetype_options("shrouded_figure", {"bindings": 7})
    with pytest.raises(ValueError):
        validate_archetype_options("shrouded_figure", {"gather": 1.4})
    with pytest.raises(ValueError):
        validate_archetype_options("quadruped", {"ears": "floppy"})

def test_blobs_default_and_bounds():
    assert validate_archetype_options("soft_form", {})["blobs"] == [{"at": [0, 0, .5], "size": [1, 1, 1]}]
    assert len(validate_archetype_options("soft_form", {"blobs": [{"at": [0, 0, .3], "size": [.5, .5, .5]}]})["blobs"]) == 1
    with pytest.raises(ValueError):
        validate_archetype_options("soft_form", {"blobs": []})
    with pytest.raises(ValueError):
        validate_archetype_options("soft_form", {"blobs": [{"at": [0, 0, 2], "size": [.5, .5, .5]}]})

def test_unknown_option_key_is_named_not_ignored():
    with pytest.raises(ValueError, match="gathering"):
        validate_archetype_options("shrouded_figure", {"gathering": .8})

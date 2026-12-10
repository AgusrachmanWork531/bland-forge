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

from blandforge.archetype import envelope, planned_bounds, check_envelope, clamp

def test_envelope_normalises_to_the_largest_axis():
    assert envelope((0.62, 0.46, 1.78)) == pytest.approx((0.62 / 1.78, 0.46 / 1.78, 1.0))
    assert max(envelope((1.2, 0.6, 0.8))) == pytest.approx(1.0)

def test_planned_bounds_of_a_lobe_surface():
    organic = {"surfaces": [{"lobes": [{"center": [0, 0, .5], "radii": [.2, .3, .5]}]}],
               "details": [], "sweeps": []}
    low, high = planned_bounds(organic)
    assert low == pytest.approx((-.2, -.3, 0.0))
    assert high == pytest.approx((.2, .3, 1.0))

def test_planned_bounds_of_a_loft_surface():
    organic = {"surfaces": [{"loft": {"levels": [[0, .2, .1, 0, 0, 1], [.5, .3, .2, 0, 0, 1],
                                                 [1., .1, .1, 0, 0, 1]], "amplitude": .05}}],
               "details": [], "sweeps": []}
    low, high = planned_bounds(organic)
    assert low[2] == pytest.approx(0.0) and high[2] == pytest.approx(1.0)
    # Amplitude scales the radius, as organic_geometry.py:44 does: .3 * 1.05, not .3 + .05.
    assert high[0] == pytest.approx(.315)
    assert high[1] == pytest.approx(.21)

def test_planned_bounds_refuses_rotated_lobes_rather_than_under_reporting():
    organic = {"surfaces": [{"lobes": [{"center": [0, 0, .5], "radii": [.2, .3, .5],
                                        "rotation": [0, 0, 30]}]}], "details": [], "sweeps": []}
    with pytest.raises(ValueError, match="rotated"):
        planned_bounds(organic)

def test_check_envelope_accepts_a_human_figure():
    check_envelope("shrouded_figure", (0.62, 0.46, 1.78))

def test_check_envelope_refuses_a_squat_figure_and_names_the_range():
    with pytest.raises(ValueError, match="0.15"):
        check_envelope("shrouded_figure", (1.0, 1.0, 1.0))

def test_check_envelope_accepts_a_quadruped_and_refuses_an_upright_one():
    check_envelope("quadruped", (0.45, 1.10, 0.70))
    with pytest.raises(ValueError):
        check_envelope("quadruped", (0.40, 0.40, 1.80))

def test_clamp_keeps_a_tiny_proportional_radius_legal():
    # A feature at 0.1% of a 1.0 envelope is below every DSL floor; it must be lifted, not emitted.
    assert clamp(0.001, .01, 10) == .01
    assert clamp(0.0001, .002, 2) == .002
    assert clamp(0.5, .01, 10) == 0.5

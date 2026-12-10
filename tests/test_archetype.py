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

from blandforge.organic_spec import validate_organic
from blandforge.archetype import build_archetype, minimum_budget, allocate, organic_source

QUAD = dict(dimensions=(0.45, 1.10, 0.70), triangle_budget=18000,
            palette="forest", seed=11, detail=.6, preview=True)

def _quad(**overrides):
    return build_archetype("quadruped", validate_archetype_options("quadruped", overrides), **QUAD)

def test_allocate_respects_floor_and_budget():
    share = allocate({"a": .5, "b": .3, "c": .2}, 1000)
    assert sum(share.values()) <= 1000 and min(share.values()) >= 64

def test_quadruped_block_is_accepted_by_the_real_validator():
    assert validate_organic(_quad(), QUAD["triangle_budget"]) is not None

def test_quadruped_is_one_blended_surface():
    organic = _quad()
    assert len(organic["surfaces"]) == 1 and len(organic["surfaces"][0]["lobes"]) >= 9

def _aspect_error(organic, dimensions):
    low, high = planned_bounds(organic)
    extent = [high[i] - low[i] for i in range(3)]
    want = envelope(dimensions)
    scale = [want[i] / extent[i] for i in range(3)]
    return max(scale) / min(scale)

@pytest.mark.parametrize("dimensions", [(0.45, 1.10, 0.70), (0.28, 1.00, 0.33), (0.80, 1.00, 1.15)])
def test_quadruped_bounds_carry_the_requested_aspect_ratio(dimensions):
    # The builder normalises onto the envelope, so the fit has nothing left to stretch: the
    # error is 1.0 by construction, not merely under the gate's limit of 3.
    organic = build_archetype("quadruped", validate_archetype_options("quadruped", {}),
                              **{**QUAD, "dimensions": dimensions})
    assert _aspect_error(organic, dimensions) < 1.02

def test_quadruped_is_deterministic():
    assert _quad() == _quad()

@pytest.mark.parametrize("options", [
    {"build": "slender", "leg_length": 0.0, "muzzle": 0.0, "ears": "none", "tail": False, "eye_glow": 0.0},
    {"build": "plump", "leg_length": 1.0, "muzzle": 1.0, "ears": "pointed", "tail": True, "eye_glow": 1.0},
])
def test_quadruped_option_extremes_still_validate(options):
    organic = build_archetype("quadruped", validate_archetype_options("quadruped", options), **QUAD)
    assert validate_organic(organic, QUAD["triangle_budget"]) is not None

def test_budget_below_the_archetype_minimum_names_the_minimum():
    need = minimum_budget("quadruped", validate_archetype_options("quadruped", {}))
    assert need >= 64
    with pytest.raises(ValueError, match=str(need)):
        build_archetype("quadruped", validate_archetype_options("quadruped", {}),
                        **{**QUAD, "triangle_budget": 100})

SOFT = dict(dimensions=(0.40, 0.35, 0.45), triangle_budget=9000,
            palette="candy", seed=3, detail=.5, preview=True)

def _soft(**overrides):
    return build_archetype("soft_form", validate_archetype_options("soft_form", overrides), **SOFT)

def test_soft_form_default_blob_validates():
    assert validate_organic(_soft(), SOFT["triangle_budget"]) is not None

def test_soft_form_maps_each_blob_to_a_lobe():
    organic = _soft(blobs=[{"at": [0, 0, .35], "size": [1, 1, .7]},
                           {"at": [0, -.3, .75], "size": [.6, .6, .5]}])
    assert len(organic["surfaces"]) == 1 and len(organic["surfaces"][0]["lobes"]) == 2

def test_soft_form_eyes_become_anchored_details_with_emission():
    organic = _soft(eyes=True, eye_glow=.5)
    eyes = [d for d in organic["details"] if "anchor" in d]
    assert len(eyes) == 2
    assert all(d["material"]["emission_strength"] > 0 for d in eyes)
    assert "emission" in organic["requirements"]

def test_soft_form_uses_the_same_builder_as_quadruped():
    from blandforge.archetype import TABLES
    assert TABLES["soft_form"]["builder"] == TABLES["quadruped"]["builder"]

def test_soft_form_straps_become_wrapped_sweeps():
    organic = _soft(straps=2)
    assert len(organic["sweeps"]) == 2
    assert all(s["closed"] and "wrap" in s for s in organic["sweeps"])
    assert "surface_wrap" in organic["requirements"]

def test_soft_form_aspect_is_normalised():
    assert _aspect_error(_soft(), SOFT["dimensions"]) < 1.02

@pytest.mark.parametrize("archetype", ["quadruped", "soft_form", "shrouded_figure"])
@pytest.mark.parametrize("detail", [0.0, 1.0])
def test_detail_extremes_produce_a_valid_block(archetype, detail):
    dims = {"quadruped": (0.45, 1.10, 0.70), "soft_form": (0.40, 0.35, 0.45),
            "shrouded_figure": (0.62, 0.46, 1.78)}[archetype]
    organic = build_archetype(archetype, validate_archetype_options(archetype, {}),
                              dimensions=dims, triangle_budget=18000, palette="cool",
                              seed=5, detail=detail, preview=True)
    assert 48 <= organic["resolution"] <= 160
    body = organic["surfaces"][0]
    assert body.get("lobes") or body.get("loft", {}).get("levels")
    assert validate_organic(organic, 18000) is not None

POC = dict(dimensions=(0.62, 0.46, 1.78), triangle_budget=38000,
           palette="cool", seed=7, detail=.75, preview=True)

def _shrouded(**overrides):
    options = validate_archetype_options("shrouded_figure", overrides)
    return build_archetype("shrouded_figure", options, **POC)

def _by_name(organic):
    return {s["name"]: s for s in organic["surfaces"]}

def _interp(x, xs, ys):
    if x <= xs[0]: return ys[0]
    if x >= xs[-1]: return ys[-1]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            t = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + t * (ys[i] - ys[i - 1])
    return ys[-1]

def test_shrouded_figure_is_accepted_by_the_real_validator():
    assert validate_organic(_shrouded(), POC["triangle_budget"]) is not None

def test_shrouded_figure_has_a_loft_body_and_a_lobe_face():
    names = _by_name(_shrouded())
    assert "loft" in names["shroud"] and "lobes" in names["face"]

def test_loft_levels_increase_and_gather_dips_at_the_bindings():
    levels = _by_name(_shrouded(bindings=3))["shroud"]["loft"]["levels"]
    assert all(a[0] < b[0] for a, b in zip(levels, levels[1:]))
    assert min(level[5] for level in levels) < 1.0

def test_bindings_become_closed_wrap_sweeps():
    sweeps = _shrouded(bindings=3)["sweeps"]
    assert len(sweeps) == 3
    assert all(s["closed"] and s["wrap"]["surface"] == "shroud" for s in sweeps)

def test_face_does_not_protrude_through_the_shroud():
    # The v0.3 fault. Compared at each face lobe's own height, not against the knot at the top.
    names = _by_name(_shrouded())
    levels = names["shroud"]["loft"]["levels"]
    zs = [l[0] for l in levels]
    fronts = [l[4] - l[2] for l in levels]
    for lobe in names["face"]["lobes"]:
        shroud_front = _interp(lobe["center"][2], zs, fronts)
        assert lobe["center"][1] - lobe["radii"][1] > shroud_front

def test_the_shroud_is_opened_by_a_cutter_over_the_face():
    names = _by_name(_shrouded())
    assert names["shroud"]["cutters"], "without an opening the face is sealed inside the shroud"
    face_top = max(l["center"][2] + l["radii"][2] for l in names["face"]["lobes"])
    assert any(c["center"][2] + c["radii"][2] >= face_top * .8 for c in names["shroud"]["cutters"])

def test_eye_cutters_are_slits_not_circles():
    face = _by_name(_shrouded())["face"]
    eyes = sorted(face["cutters"], key=lambda c: -c["center"][2])[:2]
    assert all(c["radii"][0] >= 2 * c["radii"][2] for c in eyes), "v0.3: circular cartoon eye holes"

def test_shrouded_figure_bounds_carry_the_requested_aspect_ratio():
    assert _aspect_error(_shrouded(), POC["dimensions"]) < 1.02

def test_shrouded_figure_is_deterministic():
    assert _shrouded() == _shrouded()

def test_requirements_match_what_the_block_implements():
    organic = _shrouded(bindings=3, soil=.45, eye_glow=.3)
    assert set(organic["requirements"]) == {"carved_cavities", "cloth_folds", "surface_wrap",
                                            "surface_paint", "emission", "neutral_review"}
    bare = _shrouded(bindings=0, soil=0.0, eye_glow=0.0)
    assert "surface_wrap" not in bare["requirements"]
    assert "emission" not in bare["requirements"]

@pytest.mark.parametrize("archetype,dims", [("quadruped", (0.45, 1.10, 0.70)),
                                            ("soft_form", (0.40, 0.35, 0.45)),
                                            ("shrouded_figure", (0.62, 0.46, 1.78))])
def test_minimum_budget_matches_the_emitted_part_count(archetype, dims):
    # Guards against the two drifting apart: minimum_budget must count what the builder emits.
    options = validate_archetype_options(archetype, {})
    organic = build_archetype(archetype, options, dimensions=dims, triangle_budget=50000,
                              palette="cool", seed=1, detail=.6, preview=True)
    emitted = len(organic["surfaces"]) + len(organic["details"]) + len(organic["sweeps"])
    assert minimum_budget(archetype, options) == 64 * emitted

@pytest.mark.parametrize("archetype,dims", [("quadruped", (0.45, 1.10, 0.70)),
                                            ("soft_form", (0.40, 0.35, 0.45)),
                                            ("shrouded_figure", (0.62, 0.46, 1.78))])
def test_every_archetype_names_its_minimum_when_the_budget_is_too_small(archetype, dims):
    options = validate_archetype_options(archetype, {})
    need = minimum_budget(archetype, options)
    with pytest.raises(ValueError, match=str(need)):
        build_archetype(archetype, options, dimensions=dims, triangle_budget=need - 1,
                        palette="cool", seed=1, detail=.6, preview=True)

import json
from pathlib import Path
from blandforge.spec import AssetSpec
from blandforge.design_review import inspect_design

ROOT = Path(__file__).parent.parent
def load(name):
    return json.loads((ROOT / "examples" / name).read_text())

PAYLOAD = {"name": "quad_demo", "category": "animal", "dimensions": [0.45, 1.10, 0.70],
           "palette": "forest", "seed": 11, "triangle_budget": 18000, "detail": 0.6,
           "preview": True, "resolution": 384, "description": "a small round four-legged creature",
           "archetype": "quadruped"}

def test_archetype_payload_expands_to_a_validated_organic_block():
    s = AssetSpec.parse(PAYLOAD)
    assert s.archetype == "quadruped"
    assert s.organic is not None and s.organic["surfaces"][0]["lobes"]

def test_options_are_defaulted_on_the_parsed_spec():
    assert AssetSpec.parse(PAYLOAD).archetype_options["build"] == "stocky"

def test_roundtrip_survives_expansion():
    s = AssetSpec.parse(PAYLOAD)
    assert s == AssetSpec.parse(json.loads(json.dumps(s.to_dict())))

def test_authored_organic_wins_and_the_archetype_stays_as_provenance():
    v03 = load("pocong_v03.json")
    # These dimensions are invalid for shrouded_figure, so this parses only if the authored
    # organic took precedence and the envelope check was never reached.
    s = AssetSpec.parse({**PAYLOAD, "triangle_budget": v03["triangle_budget"],
                         "organic": v03["organic"], "archetype": "shrouded_figure"})
    assert s.archetype == "shrouded_figure"
    assert s.organic == AssetSpec.parse(v03).organic
    assert organic_source({**PAYLOAD, "organic": v03["organic"],
                           "archetype": "shrouded_figure"}) == "authored+archetype:shrouded_figure"

def test_archetype_with_components_is_rejected():
    with pytest.raises(ValueError, match="organic or components"):
        AssetSpec.parse({**PAYLOAD, "components": [
            {"name": "crate", "shape": "box", "center": [0, 0, .5], "size": [1, 1, 1]}]})

def test_implausible_dimensions_are_refused_before_geometry():
    with pytest.raises(ValueError, match="0.15"):
        AssetSpec.parse({**PAYLOAD, "archetype": "shrouded_figure", "dimensions": [1, 1, 1]})

def test_options_without_an_archetype_are_rejected():
    with pytest.raises(ValueError, match="archetype_options without archetype"):
        AssetSpec.parse({**{k: v for k, v in PAYLOAD.items() if k != "archetype"},
                         "archetype_options": {"build": "plump"}})

def test_preview_false_yields_no_preview_checks():
    assert AssetSpec.parse({**PAYLOAD, "preview": False}).organic["preview_checks"] == []

@pytest.mark.parametrize("fixture", ["jeep.json", "capybara_organic.json", "pocong_v03.json"])
def test_existing_fixtures_parse_unchanged_and_declare_no_archetype(fixture):
    s = AssetSpec.parse(load(fixture))
    assert s.archetype is None and s.archetype_options == {}
    assert s == AssetSpec.parse(json.loads(json.dumps(s.to_dict())))

def test_description_promising_glow_with_glow_off_is_blocked_by_preflight():
    s = AssetSpec.parse({**PAYLOAD, "description": "a creature with glowing eyes",
                         "archetype_options": {"eye_glow": 0.0}})
    assert inspect_design(s)["missing"] == ["emission"]
    assert inspect_design(s)["status"] == "blocked"

def test_source_says_archetype_when_expanded():
    assert organic_source(PAYLOAD) == "archetype:quadruped"

def test_source_says_authored_when_the_payload_carried_organic():
    assert organic_source(load("pocong_v03.json")) == "authored"

def test_source_says_components_for_a_non_organic_asset():
    assert organic_source(load("jeep.json")) == "components"

from blandforge.runtime import plan_asset, build_asset

def test_plan_reports_an_expanded_archetype():
    assert plan_asset(PAYLOAD)["organic_source"] == "archetype:quadruped"

def test_plan_reports_an_authored_block():
    assert plan_asset(load("pocong_v03.json"))["organic_source"] == "authored"

def test_plan_reports_a_non_organic_asset():
    assert plan_asset(load("jeep.json"))["organic_source"] == "components"

def test_blocked_build_report_still_names_the_source(tmp_path):
    # An author whose build is refused must still see which block was judged.
    report = build_asset(load("pocong_negative.json"), workspace=tmp_path, blender="/nonexistent")
    assert not report["passed"] and report["organic_source"] == "authored"

def test_pocong_v04_fixture_is_ready_for_build():
    payload = load("pocong_v04.json")
    s = AssetSpec.parse(payload)
    assert organic_source(payload) == "archetype:shrouded_figure"
    assert s.triangle_budget <= 40000
    assert inspect_design(s)["missing"] == []
    assert s == AssetSpec.parse(json.loads(json.dumps(s.to_dict())))

def test_pocong_v04_is_shorter_than_the_hand_authored_v03():
    v03 = (ROOT / "examples" / "pocong_v03.json").read_text().splitlines()
    v04 = (ROOT / "examples" / "pocong_v04.json").read_text().splitlines()
    assert len(v04) < len(v03) / 10

def test_face_cavities_are_sockets_not_perforations():
    # A cavity that reaches the back of the face leaves a detached shell in front of it, which
    # the build's DISCONNECTED gate rejects. Found by a real build of pocong_v04.
    face = _by_name(_shrouded())["face"]
    front = min(l["center"][1] - l["radii"][1] for l in face["lobes"])
    back = max(l["center"][1] + l["radii"][1] for l in face["lobes"])
    thickness = back - front
    for c in face["cutters"]:
        remaining = back - (c["center"][1] + c["radii"][1])
        assert remaining > .25 * thickness, f"cavity at z={c['center'][2]:.3f} perforates the face"


def test_every_registry_covers_the_same_archetypes():
    # Four tables name archetypes: the public tuple, the option schemas, the aspect ranges and
    # the builder registry. Nothing in the implementation reads ARCHETYPES, so drift is silent.
    from blandforge.archetype import TABLES, _SCHEMAS, _ASPECT
    assert set(ARCHETYPES) == set(TABLES) == set(_SCHEMAS) == set(_ASPECT)
    assert len(ARCHETYPES) == len(set(ARCHETYPES))

@pytest.mark.parametrize("fixture", ["pocong_v04.json", "quadruped_demo.json", "soft_form_demo.json"])
def test_generated_requirements_never_outrun_the_preflight(fixture):
    # _requirements mirrors design_review.inspect_design by duplication. If the two drift, an
    # archetype over-claims and every build of it is blocked. This is the cheap guard.
    s = AssetSpec.parse(load(fixture))
    assert inspect_design(s)["missing"] == []
    assert inspect_design(s)["status"] == "ready_for_build"

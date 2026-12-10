# Organic Archetypes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let a short payload name an organic archetype and a few bounded options, and have the engine emit the `organic` block that today must be hand-authored line by line.

**Architecture:** One new pure module, `blandforge/archetype.py`, holding three proportion tables as data and two builders that interpret them. `AssetSpec.parse` expands an archetype into `organic` and then runs the result through the unchanged `validate_organic`, so a generated block is validated exactly like a hand-written one. Authored `organic` always wins; the archetype name survives as provenance.

**Tech Stack:** Python 3, standard library only in `archetype.py` (no numpy, no bpy). pytest. Blender 5.3.0 locally for the acceptance build.

**Spec:** `docs/superpowers/specs/2026-12-10-organic-archetypes-design.md`

## Global Constraints

- Engine floor Bland Forge V0.3.0; organic DSL version 2; branch `develop`.
- `triangle_budget` for the demo asset must not exceed 40000.
- No quality gate may be relaxed, removed or widened to make anything pass.
- A technical pass is never an artistic or production approval; `approval()` keeps returning `production_ready: False`.
- Existing results are the baseline: `jeep`, `capybara_organic`, `capybara_professional`, `pocong_v03` and the 7-archetype benchmark must keep passing unchanged.
- `archetype.py` imports no Blender and no numpy.
- DSL bounds, copied from `organic_spec.py`: surfaces 1–12; lobes 0–32 per surface, `radii` ≥ .01; loft levels 3–48 with strictly increasing z and `rx,ry` ≥ .008; `folds` 0–32; `amplitude` 0–.22; cutters 0–24, `radii` ≥ .005, `blend` .001–.15; paint 0–24; details 0–48, `radii` .002–2; sweeps 0–24, `width`/`depth` .002–2; every part `budget` is an int 64–100000 and their sum must not exceed `triangle_budget`; all design coordinates within [-10, 10]; `resolution` 48–160; `requirements` ⊆ {`carved_cavities`, `cloth_folds`, `surface_wrap`, `surface_paint`, `emission`, `neutral_review`}.

## Review Focus

Input classes the spec implies but no task's own tests would otherwise exercise, most likely to bite first. Each line's test is assigned to the task that owns the code.

1. **A legal `triangle_budget` too small for the archetype's part count.** `shrouded_figure` emits 7 named parts and each part's floor is 64, so a budget of 100 cannot be satisfied. A bare `validate_organic` failure would name the symptom, not the cause. Expected: refusal naming the minimum the archetype needs. → Task 3, Step 7.
2. **A small feature whose proportional radius falls under the DSL floor.** The envelope's largest axis is 1.0, so a feature at 1% is 0.01 — exactly the lobe floor, and below the 0.002 detail floor only after further shrinking. Expected: clamped to the floor, never an invalid value. → Task 2, Step 7.
3. **An unknown key in `archetype_options`.** Silently ignoring a typo leaves the author staring at unchanged output with no way to tell why. Expected: hard error naming the unknown key. → Task 1, Step 6.
4. **`detail` at 0 and at 1.** It drives `resolution` (valid range 48–160) and feature counts. Expected: both ends produce a valid block, never an empty `lobes` list or an out-of-range resolution. → Task 4, Step 6.
5. **A description promising a capability the options switched off.** `inspect_design` infers from prose; options are the only source of truth. Expected: the existing preflight blocks the build and names the missing capability, rather than the archetype quietly satisfying it. → Task 6, Step 8.

---

## File Structure

- **Create `blandforge/archetype.py`** — the registry, per-archetype option schemas, the three proportion tables, envelope and bounds helpers, budget allocation, and the two builders. Pure functions; no I/O.
- **Create `tests/test_archetype.py`** — everything that needs no Blender.
- **Modify `blandforge/spec.py`** — two new `AssetSpec` fields and the precedence resolution inside `parse`.
- **Modify `blandforge/runtime.py`** — provenance in `plan_asset` and in both `build_asset` reports.
- **Create `examples/pocong_v04.json`** — the acceptance demo.
- **Create `docs/ARCHETYPES.md`** — the payload surface, options and their bounds.
- **Modify `.github/workflows/ci.yml`** — the three archetype builds in the existing `blender-modern` job.

---

### Task 1: Registry and option validation

**Files:**
- Create: `blandforge/archetype.py`
- Test: `tests/test_archetype.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `ARCHETYPES: tuple[str, ...]` — `("shrouded_figure", "quadruped", "soft_form")`.
  - `validate_archetype_options(archetype: str | None, raw: dict | None) -> dict` — returns a fully defaulted dict; `{}` when `archetype` is `None` and `raw` is empty; raises `ValueError` otherwise.

The option schemas, which are the payload surface authors will write against:

| archetype | option | type and bounds | default |
|---|---|---|---|
| `shrouded_figure` | `bindings` | int 0–6 | 3 |
| | `gather` | float 0–1 | 0.75 |
| | `eye_glow` | float 0–1 | 0.35 |
| | `face` | `"sunken"` \| `"flat"` | `"sunken"` |
| | `knot` | bool | `True` |
| | `soil` | float 0–1 | 0.4 |
| `quadruped` | `build` | `"slender"` \| `"stocky"` \| `"plump"` | `"stocky"` |
| | `leg_length` | float 0–1 | 0.5 |
| | `muzzle` | float 0–1 | 0.5 |
| | `ears` | `"round"` \| `"pointed"` \| `"none"` | `"round"` |
| | `tail` | bool | `False` |
| | `eye_glow` | float 0–1 | 0.0 |
| `soft_form` | `blobs` | list of 1–8 `{at, size}`; `at` = `[x,y,z]`, x,y in [-1,1], z in [0,1]; `size` = `[x,y,z]` each in [0.02,1] | one centered blob: `{"at":[0,0,0.5],"size":[1,1,1]}` |
| | `eyes` | bool | `False` |
| | `eye_glow` | float 0–1 | 0.0 |
| | `straps` | int 0–2 | 0 |

- [ ] **Step 1: Write the failing tests**

```python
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pytest tests/test_archetype.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'blandforge.archetype'`.

- [ ] **Step 3: Implement `ARCHETYPES` and `validate_archetype_options` in `blandforge/archetype.py`**

Reuse `num`, `integer`, `seq` and `vector` from `blandforge.organic_spec` rather than writing new bound checkers. Represent each archetype's schema as a data table mapping option name to a validator and a default, so a new option is a table row. Reject an unknown key by name.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pytest tests/test_archetype.py -v`
Expected: PASS, 5 tests.

- [ ] **Step 5: Write the failing tests for the bounds and the blob list**

```python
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
```

- [ ] **Step 6: Write the failing test for Review Focus 3, the unknown option key**

```python
def test_unknown_option_key_is_named_not_ignored():
    with pytest.raises(ValueError, match="gathering"):
        validate_archetype_options("shrouded_figure", {"gathering": .8})
```

- [ ] **Step 7: Run to verify the new tests fail, implement, and run again**

Run: `pytest tests/test_archetype.py -v`
Expected first: FAIL on the three new tests. After implementing: PASS, 8 tests.

- [ ] **Step 8: Commit**

```bash
git add blandforge/archetype.py tests/test_archetype.py
git commit -m "feat(archetype): registry and bounded option validation"
```

---

### Task 2: Envelope and planned bounds

The guarantee that generated geometry is not stretched by the fit. `organic_geometry.py:290` scales each axis independently to fill `dimensions` and rejects `max(scale)/min(scale)` above `max_fit_distortion`, so the emitted design coordinates must already carry the requested aspect ratio.

**Files:**
- Modify: `blandforge/archetype.py`
- Test: `tests/test_archetype.py`

**Interfaces:**
- Consumes: nothing from Task 1.
- Produces:
  - `envelope(dimensions) -> tuple[float, float, float]` — the target design-space extents, `dimensions` divided by `max(dimensions)`, so the largest axis is exactly 1.0.
  - `planned_bounds(organic: dict) -> tuple[tuple[float,float,float], tuple[float,float,float]]` — the analytic `(low, high)` of every emitted primitive: lobes and cutters as `center ± radii`, details as `center ± radii` (an anchored detail contributes nothing, since its position depends on the surface field), loft as `z` range by `max(rx, ry)` around each level's `cx, cy` widened by `amplitude`.
  - `clamp(value: float, lo: float, hi: float) -> float` — used wherever a proportional size could fall under a DSL floor.
  - `check_envelope(archetype: str, dimensions) -> None` — raises `ValueError` naming the expected ratio range when the requested envelope is outside the archetype's plausible range.

Aspect table, where `(i, j): (lo, hi)` means `lo <= dimensions[i]/dimensions[j] <= hi` and `tallest` is an axis index that must be the largest:

| archetype | tallest | ratios |
|---|---|---|
| `shrouded_figure` | 2 | (0,2): 0.15–0.60, (1,2): 0.15–0.60 |
| `quadruped` | — | (2,1): 0.30–1.20, (0,1): 0.25–0.90 |
| `soft_form` | — | (0,2): 0.25–2.5, (1,2): 0.25–2.5 |

- [ ] **Step 1: Write the failing tests**

```python
from blandforge.archetype import envelope, planned_bounds, check_envelope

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
    assert high[0] == pytest.approx(.35)
```

- [ ] **Step 2: Run to verify they fail**

Run: `pytest tests/test_archetype.py -k "envelope or planned_bounds" -v`
Expected: FAIL with `ImportError: cannot import name 'envelope'`.

- [ ] **Step 3: Implement `envelope`, `planned_bounds` and `clamp` in `blandforge/archetype.py`**

- [ ] **Step 4: Run to verify they pass**

Run: `pytest tests/test_archetype.py -k "envelope or planned_bounds" -v`
Expected: PASS.

- [ ] **Step 5: Write the failing tests for `check_envelope`**

```python
def test_check_envelope_accepts_a_human_figure():
    check_envelope("shrouded_figure", (0.62, 0.46, 1.78))

def test_check_envelope_refuses_a_squat_figure_and_names_the_range():
    with pytest.raises(ValueError, match="0.15"):
        check_envelope("shrouded_figure", (1.0, 1.0, 1.0))

def test_check_envelope_accepts_a_quadruped_and_refuses_an_upright_one():
    check_envelope("quadruped", (0.45, 1.10, 0.70))
    with pytest.raises(ValueError):
        check_envelope("quadruped", (0.40, 0.40, 1.80))
```

- [ ] **Step 6: Run to verify they fail, implement `check_envelope` from the aspect table, run again**

Run: `pytest tests/test_archetype.py -k check_envelope -v`
Expected first: FAIL. After implementing: PASS.

- [ ] **Step 7: Write the failing test for Review Focus 2, the radius floor**

```python
def test_clamp_keeps_a_tiny_proportional_radius_legal():
    # A feature at 0.1% of a 1.0 envelope is below every DSL floor; it must be lifted, not emitted.
    assert clamp(0.001, .01, 10) == .01
    assert clamp(0.0001, .002, 2) == .002
    assert clamp(0.5, .01, 10) == 0.5
```

- [ ] **Step 8: Run to verify it fails, implement, run again, then commit**

Run: `pytest tests/test_archetype.py -v`
Expected: PASS, all tests.

```bash
git add blandforge/archetype.py tests/test_archetype.py
git commit -m "feat(archetype): proportional envelope, analytic bounds and aspect guards"
```

---

### Task 3: Budget allocation and the `lobe_body` builder with the `quadruped` table

**Files:**
- Modify: `blandforge/archetype.py`
- Test: `tests/test_archetype.py`

**Interfaces:**
- Consumes: `validate_archetype_options` (Task 1); `envelope`, `planned_bounds`, `clamp`, `check_envelope` (Task 2).
- Produces:
  - `minimum_budget(archetype: str, options: dict) -> int` — the part count times the DSL floor of 64.
  - `allocate(weights: dict[str, float], budget: int) -> dict[str, int]` — per-part integer budgets, each at least 64, summing to at most `budget`.
  - `build_archetype(archetype, options, *, dimensions, triangle_budget, palette, seed, detail, preview, description="") -> dict` — the organic dict, not yet validated. Dispatches on the table's builder.

`allocate` is the one algorithm the signature and tests do not determine:

```python
def allocate(weights, budget):
    floor, names = 64, sorted(weights)
    if floor * len(names) > budget:
        raise ValueError(f"triangle budget {budget} is below the {floor * len(names)} this archetype needs")
    usable = int(budget * .95)
    share = {n: max(floor, int(usable * weights[n] / sum(weights.values()))) for n in names}
    over = sum(share.values()) - budget
    while over > 0:                      # Take back from the largest parts first, never below the floor.
        n = max(names, key=lambda k: share[k])
        if share[n] <= floor: break
        take = min(over, share[n] - floor); share[n] -= take; over -= take
    return share
```

The `quadruped` table emits one surface of lobes — torso, chest, haunch, head, muzzle, four legs, and two ears unless `ears` is `"none"` — because surfaces do not blend with each other, so a body that must read as one form lives in one surface. Eyes and nose are anchored details on that surface. `tail` adds one lobe. `render_profile` is `"character"`.

- [ ] **Step 1: Write the failing tests**

```python
from blandforge.organic_spec import validate_organic
from blandforge.archetype import build_archetype, minimum_budget, allocate

QUAD = dict(dimensions=(0.45, 1.10, 0.70), triangle_budget=18000,
            palette="forest", seed=11, detail=.6, preview=True)

def test_allocate_respects_floor_and_budget():
    share = allocate({"a": .5, "b": .3, "c": .2}, 1000)
    assert sum(share.values()) <= 1000 and min(share.values()) >= 64

def test_quadruped_block_is_accepted_by_the_real_validator():
    organic = build_archetype("quadruped", validate_archetype_options("quadruped", {}), **QUAD)
    assert validate_organic(organic, QUAD["triangle_budget"]) is not None

def test_quadruped_is_one_blended_surface():
    organic = build_archetype("quadruped", validate_archetype_options("quadruped", {}), **QUAD)
    assert len(organic["surfaces"]) == 1 and len(organic["surfaces"][0]["lobes"]) >= 9

def test_quadruped_bounds_carry_the_requested_aspect_ratio():
    organic = build_archetype("quadruped", validate_archetype_options("quadruped", {}), **QUAD)
    low, high = planned_bounds(organic)
    extent = [high[i] - low[i] for i in range(3)]
    want = envelope(QUAD["dimensions"])
    scale = [want[i] / extent[i] for i in range(3)]
    assert max(scale) / min(scale) < 1.35      # The build gate rejects above 3.

def test_quadruped_is_deterministic():
    a = build_archetype("quadruped", validate_archetype_options("quadruped", {}), **QUAD)
    b = build_archetype("quadruped", validate_archetype_options("quadruped", {}), **QUAD)
    assert a == b
```

- [ ] **Step 2: Run to verify they fail**

Run: `pytest tests/test_archetype.py -k quadruped -v`
Expected: FAIL with `ImportError: cannot import name 'build_archetype'`.

- [ ] **Step 3: Implement `minimum_budget`, `allocate`, the `quadruped` proportion table and the `lobe_body` builder**

Resolution comes from `detail`: `48 + round(detail * 112)`, which spans the DSL's 48–160. Materials take their colors from `blandforge.spec.PALETTES[palette]`, index 0 for the body, 2 for the dark parts, 3 for the accent. Emit `requirements` only for what the block actually contains, matching `design_review.inspect_design`'s own detection: `emission` when `eye_glow > 0`, `neutral_review` when `preview` is true. Emit a single conservative `visibility_checks` entry — the body surface, `front`, `min_visible_fraction` 0.10 — and, when `preview` is true, a `brightness_mean` `preview_checks` band of 0.18–0.86 on `front` and on `hero`.

- [ ] **Step 4: Run to verify they pass**

Run: `pytest tests/test_archetype.py -k quadruped -v`
Expected: PASS, 4 tests.

- [ ] **Step 5: Write the failing test for the option extremes**

```python
@pytest.mark.parametrize("options", [
    {"build": "slender", "leg_length": 0.0, "muzzle": 0.0, "ears": "none", "tail": False, "eye_glow": 0.0},
    {"build": "plump", "leg_length": 1.0, "muzzle": 1.0, "ears": "pointed", "tail": True, "eye_glow": 1.0},
])
def test_quadruped_option_extremes_still_validate(options):
    organic = build_archetype("quadruped", validate_archetype_options("quadruped", options), **QUAD)
    assert validate_organic(organic, QUAD["triangle_budget"]) is not None
```

- [ ] **Step 6: Run it; where an extreme option drives a radius under its DSL floor, clamp through `clamp` until both cases pass**

Run: `pytest tests/test_archetype.py -k extremes -v`
Expected: PASS, 2 tests.

- [ ] **Step 7: Write the failing test for Review Focus 1, the budget floor**

```python
def test_budget_below_the_archetype_minimum_names_the_minimum():
    need = minimum_budget("quadruped", validate_archetype_options("quadruped", {}))
    assert need >= 64
    with pytest.raises(ValueError, match=str(need)):
        build_archetype("quadruped", validate_archetype_options("quadruped", {}), **{**QUAD, "triangle_budget": 100})
```

- [ ] **Step 8: Run to verify it fails, implement the check in `build_archetype`, run the whole suite, commit**

Run: `pytest -q`
Expected: PASS — 69 pre-existing tests plus the new ones, 0 failures.

```bash
git add blandforge/archetype.py tests/test_archetype.py
git commit -m "feat(archetype): budget allocation and the quadruped lobe body"
```

---

### Task 4: The `soft_form` table

The claim that approach B makes a new body plan pure data: `soft_form` adds a table and reuses `lobe_body` with no new builder.

**Files:**
- Modify: `blandforge/archetype.py`
- Test: `tests/test_archetype.py`

**Interfaces:**
- Consumes: `build_archetype` and `lobe_body` (Task 3).
- Produces: no new public names. `build_archetype("soft_form", ...)` works.

- [ ] **Step 1: Write the failing tests**

```python
SOFT = dict(dimensions=(0.40, 0.35, 0.45), triangle_budget=9000,
            palette="candy", seed=3, detail=.5, preview=True)

def test_soft_form_default_blob_validates():
    organic = build_archetype("soft_form", validate_archetype_options("soft_form", {}), **SOFT)
    assert validate_organic(organic, SOFT["triangle_budget"]) is not None

def test_soft_form_maps_each_blob_to_a_lobe():
    options = validate_archetype_options("soft_form", {"blobs": [
        {"at": [0, 0, .35], "size": [1, 1, .7]},
        {"at": [0, -.3, .75], "size": [.6, .6, .5]}]})
    organic = build_archetype("soft_form", options, **SOFT)
    assert len(organic["surfaces"]) == 1 and len(organic["surfaces"][0]["lobes"]) == 2

def test_soft_form_eyes_become_anchored_details_with_emission():
    options = validate_archetype_options("soft_form", {"eyes": True, "eye_glow": .5})
    organic = build_archetype("soft_form", options, **SOFT)
    eyes = [d for d in organic["details"] if "anchor" in d]
    assert len(eyes) == 2
    assert all(d["material"]["emission_strength"] > 0 for d in eyes)
    assert "emission" in organic["requirements"]

def test_soft_form_uses_the_same_builder_as_quadruped():
    from blandforge.archetype import TABLES
    assert TABLES["soft_form"]["builder"] == TABLES["quadruped"]["builder"]
```

- [ ] **Step 2: Run to verify they fail**

Run: `pytest tests/test_archetype.py -k soft_form -v`
Expected: FAIL — the `soft_form` table does not exist.

- [ ] **Step 3: Add the `soft_form` table and expose `TABLES`**

`soft_form` keeps `render_profile` at `"neutral"`, with a `brightness_mean` band of 0.30–0.76 to match `capybara_organic`. `straps` become closed `wrap` sweeps on the body surface, which requires organic version 2 and contributes `surface_wrap` to `requirements`.

- [ ] **Step 4: Run to verify they pass**

Run: `pytest tests/test_archetype.py -k soft_form -v`
Expected: PASS, 4 tests.

- [ ] **Step 5: Write the failing test for Review Focus 4, the `detail` extremes**

```python
@pytest.mark.parametrize("archetype", ["quadruped", "soft_form"])
@pytest.mark.parametrize("detail", [0.0, 1.0])
def test_detail_extremes_produce_a_valid_block(archetype, detail):
    dims = {"quadruped": (0.45, 1.10, 0.70), "soft_form": (0.40, 0.35, 0.45)}[archetype]
    organic = build_archetype(archetype, validate_archetype_options(archetype, {}),
                              dimensions=dims, triangle_budget=18000, palette="cool",
                              seed=5, detail=detail, preview=True)
    assert 48 <= organic["resolution"] <= 160
    assert organic["surfaces"][0]["lobes"]
    assert validate_organic(organic, 18000) is not None
```

- [ ] **Step 6: Run it; if `resolution` leaves the 48-160 range or a lobe list comes back empty, clamp in the builder until it passes, then commit**

Run: `pytest tests/test_archetype.py -v`
Expected: PASS, 4 parameterised cases added.

```bash
git add blandforge/archetype.py tests/test_archetype.py
git commit -m "feat(archetype): soft_form table reusing the lobe body builder"
```

---

### Task 5: The `shrouded_loft` builder and the `shrouded_figure` table

The archetype that replaces `pocong_v03.json`'s 734 hand-authored lines, and the one that fixes the measurable faults of the v0.3 review by construction.

**Files:**
- Modify: `blandforge/archetype.py`
- Test: `tests/test_archetype.py`

**Interfaces:**
- Consumes: everything from Tasks 1–3.
- Produces: no new public names. `build_archetype("shrouded_figure", ...)` works.

What the builder emits:

- A `shroud` surface whose `loft` levels are proportional heights — ankle, knee, hip, waist, chest, shoulder, neck, jaw, crown, and a knot above it when `knot` is true — each `[z, rx, ry, cx, cy, gather]`, with strictly increasing z. `folds` 10, `amplitude` scaled by `gather`, `twist` 0.9. The per-level `gather` column dips toward 0 at each binding height and relaxes to 1 between them.
- A `cutter` on the shroud at jaw-to-crown height, carving the opening the face shows through. This is what makes `carved_cavities` true.
- A `face` surface of lobes, placed **behind** the plane of that opening, with elongated eye and mouth `cutters` — slits, not circles.
- Two emissive eye `details`, anchored to the `face` surface, when `eye_glow > 0`.
- One closed `wrap` sweep per binding on the `shroud` surface, at the binding heights.
- `paint` fields on the shroud when `soil > 0`.
- `render_profile` `"character"`; `requirements` exactly the set the block implements.

- [ ] **Step 1: Write the failing tests**

```python
POC = dict(dimensions=(0.62, 0.46, 1.78), triangle_budget=38000,
           palette="cool", seed=7, detail=.75, preview=True)

def _shrouded(**overrides):
    options = validate_archetype_options("shrouded_figure", overrides)
    return build_archetype("shrouded_figure", options, **POC)

def test_shrouded_figure_is_accepted_by_the_real_validator():
    assert validate_organic(_shrouded(), POC["triangle_budget"]) is not None

def test_shrouded_figure_has_a_loft_body_and_a_lobe_face():
    organic = _shrouded()
    names = {s["name"]: s for s in organic["surfaces"]}
    assert "loft" in names["shroud"] and "lobes" in names["face"]

def test_loft_levels_increase_and_gather_dips_at_the_bindings():
    levels = {s["name"]: s for s in _shrouded(bindings=3)["surfaces"]}["shroud"]["loft"]["levels"]
    assert all(a[0] < b[0] for a, b in zip(levels, levels[1:]))
    assert min(level[5] for level in levels) < 1.0

def test_bindings_become_closed_wrap_sweeps():
    sweeps = _shrouded(bindings=3)["sweeps"]
    assert len(sweeps) == 3
    assert all(s["closed"] and s["wrap"]["surface"] == "shroud" for s in sweeps)
```

- [ ] **Step 2: Run to verify they fail**

Run: `pytest tests/test_archetype.py -k shrouded -v`
Expected: FAIL — the `shrouded_figure` table does not exist.

- [ ] **Step 3: Implement the `shrouded_figure` table and the `shrouded_loft` builder**

- [ ] **Step 4: Run to verify they pass**

Run: `pytest tests/test_archetype.py -k shrouded -v`
Expected: PASS, 4 tests.

- [ ] **Step 5: Write the failing tests for the two v0.3 faults, fixed by construction**

Front is `-y`, so "behind" means a larger y.

```python
def test_face_does_not_protrude_through_the_shroud():
    organic = _shrouded()
    face = {s["name"]: s for s in organic["surfaces"]}["face"]
    shroud = {s["name"]: s for s in organic["surfaces"]}["shroud"]
    face_front = min(l["center"][1] - l["radii"][1] for l in face["lobes"])
    head = max(shroud["loft"]["levels"], key=lambda v: v[0])
    shroud_front = head[4] - head[2]
    assert face_front > shroud_front, "the v0.3 fault: the face protruded through the shroud"

def test_the_shroud_is_opened_by_a_cutter_over_the_face():
    shroud = {s["name"]: s for s in _shrouded()["surfaces"]}["shroud"]
    face = {s["name"]: s for s in _shrouded()["surfaces"]}["face"]
    assert shroud["cutters"], "without an opening the face is sealed inside the shroud"
    face_top = max(l["center"][2] + l["radii"][2] for l in face["lobes"])
    assert any(c["center"][2] + c["radii"][2] >= face_top * .8 for c in shroud["cutters"])

def test_eye_cutters_are_slits_not_circles():
    face = {s["name"]: s for s in _shrouded()["surfaces"]}["face"]
    eyes = sorted(face["cutters"], key=lambda c: -c["center"][2])[:2]
    assert all(c["radii"][0] >= 2 * c["radii"][2] for c in eyes), "the v0.3 fault: circular cartoon eye holes"
```

- [ ] **Step 6: Run to verify they fail, correct the table until they pass**

Run: `pytest tests/test_archetype.py -k "protrude or opened or slits" -v`
Expected: PASS, 3 tests.

- [ ] **Step 7: Write the failing tests for aspect, determinism and the requirements set**

```python
def test_shrouded_figure_bounds_carry_the_requested_aspect_ratio():
    low, high = planned_bounds(_shrouded())
    extent = [high[i] - low[i] for i in range(3)]
    want = envelope(POC["dimensions"])
    scale = [want[i] / extent[i] for i in range(3)]
    assert max(scale) / min(scale) < 1.35

def test_shrouded_figure_is_deterministic():
    assert _shrouded() == _shrouded()

def test_requirements_match_what_the_block_implements():
    organic = _shrouded(bindings=3, soil=.45, eye_glow=.3)
    assert set(organic["requirements"]) == {"carved_cavities", "cloth_folds", "surface_wrap",
                                            "surface_paint", "emission", "neutral_review"}
    bare = _shrouded(bindings=0, soil=0.0, eye_glow=0.0)
    assert "surface_wrap" not in bare["requirements"]
    assert "emission" not in bare["requirements"]
```

- [ ] **Step 8: Run to verify they fail, implement, run the whole suite, commit**

Run: `pytest -q`
Expected: PASS, 0 failures.

```bash
git add blandforge/archetype.py tests/test_archetype.py
git commit -m "feat(archetype): shrouded figure loft builder with recessed face and bindings"
```

---

### Task 6: `AssetSpec` integration and precedence

**Files:**
- Modify: `blandforge/spec.py:33` (the dataclass fields) and `blandforge/spec.py:60-67` (the tail of `parse`)
- Test: `tests/test_archetype.py`

**Interfaces:**
- Consumes: `validate_archetype_options`, `check_envelope`, `build_archetype` (Tasks 1–5).
- Produces three new `AssetSpec` fields, all normalised by `parse`:
  - `archetype: str | None = None`
  - `archetype_options: dict | None = None` — becomes `{}` or a fully defaulted dict
  - `organic_source: str = ""` — `"archetype:<name>"` when the block was expanded, `"authored"`
    when `organic` came from the payload, `"authored+archetype:<name>"` when both were supplied
    and the authored block won, `"components"` when there is no organic block. It is a field
    rather than a derived helper because once `parse` returns, an expanded block is
    indistinguishable from an authored one.

Resolution order, placed after `validate_components` and before `validate_organic`:

1. Validate `archetype` against the registry and `archetype_options` against its schema.
2. If `data` supplies `organic`, keep it as authored and do **not** expand. The archetype survives as provenance.
3. Otherwise, if `archetype` is set, `check_envelope`, then `build_archetype(...)`, and assign the result to `organic`.
4. Run `validate_organic` on whatever `organic` now holds — generated or authored, the same call.

The existing `organic`-versus-`components` and `preview_checks`-requires-`preview` checks stay exactly as they are and now cover generated blocks too.

- [ ] **Step 1: Write the failing tests**

```python
from blandforge.spec import AssetSpec
import json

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
    authored = AssetSpec.parse(load("pocong_v03.json")).organic
    s = AssetSpec.parse({**PAYLOAD, "triangle_budget": 40000, "organic": authored,
                         "archetype": "shrouded_figure"})
    assert s.archetype == "shrouded_figure"
    assert s.organic == authored
```

`load` is the existing helper in `tests/test_character.py`; import it or copy its two lines.

- [ ] **Step 2: Run to verify they fail**

Run: `pytest tests/test_archetype.py -k "payload or roundtrip or provenance or defaulted" -v`
Expected: FAIL with `invalid spec fields: __init__() got an unexpected keyword argument 'archetype'`.

- [ ] **Step 3: Add the three fields to `AssetSpec` and the resolution block to `parse`**

- [ ] **Step 4: Run to verify they pass**

Run: `pytest tests/test_archetype.py -v`
Expected: PASS.

- [ ] **Step 5: Write the failing tests for the refusals**

```python
def test_archetype_with_components_is_rejected():
    with pytest.raises(ValueError, match="organic or components"):
        AssetSpec.parse({**PAYLOAD, "components": [
            {"name": "box", "shape": "cube", "center": [0, 0, .5], "size": [1, 1, 1]}]})

def test_implausible_dimensions_are_refused_before_geometry():
    with pytest.raises(ValueError, match="0.15"):
        AssetSpec.parse({**PAYLOAD, "archetype": "shrouded_figure", "dimensions": [1, 1, 1]})

def test_options_without_an_archetype_are_rejected():
    with pytest.raises(ValueError, match="archetype_options without archetype"):
        AssetSpec.parse({**{k: v for k, v in PAYLOAD.items() if k != "archetype"},
                         "archetype_options": {"build": "plump"}})

def test_preview_false_yields_no_preview_checks():
    s = AssetSpec.parse({**PAYLOAD, "preview": False})
    assert s.organic["preview_checks"] == []
```

- [ ] **Step 6: Run to verify they fail, implement, run again**

Run: `pytest tests/test_archetype.py -v`
Expected: PASS.

- [ ] **Step 7: Write the failing test that the three existing fixtures are untouched**

```python
@pytest.mark.parametrize("fixture", ["jeep.json", "capybara_organic.json", "pocong_v03.json"])
def test_existing_fixtures_parse_unchanged_and_declare_no_archetype(fixture):
    s = AssetSpec.parse(load(fixture))
    assert s.archetype is None and s.archetype_options == {}
    assert s == AssetSpec.parse(json.loads(json.dumps(s.to_dict())))
```

- [ ] **Step 8: Write the failing test for Review Focus 5, a description the options contradict**

```python
def test_description_promising_glow_with_glow_off_is_blocked_by_preflight():
    from blandforge.design_review import inspect_design
    s = AssetSpec.parse({**PAYLOAD, "description": "a creature with glowing eyes",
                         "archetype_options": {"eye_glow": 0.0}})
    assert inspect_design(s)["missing"] == ["emission"]
    assert inspect_design(s)["status"] == "blocked"
```

- [ ] **Step 9: Write the failing tests for `organic_source`**

```python
def test_source_says_archetype_when_expanded():
    assert AssetSpec.parse(PAYLOAD).organic_source == "archetype:quadruped"

def test_source_says_authored_when_the_payload_carried_organic():
    assert AssetSpec.parse(load("pocong_v03.json")).organic_source == "authored"

def test_source_names_both_when_the_authored_block_won():
    authored = AssetSpec.parse(load("pocong_v03.json")).organic
    s = AssetSpec.parse({**PAYLOAD, "triangle_budget": 40000, "organic": authored,
                         "archetype": "shrouded_figure"})
    assert s.organic_source == "authored+archetype:shrouded_figure"

def test_source_says_components_for_a_non_organic_asset():
    assert AssetSpec.parse(load("jeep.json")).organic_source == "components"
```

- [ ] **Step 10: Run to verify they fail, set the field in `parse`, run the whole suite, commit**

Run: `pytest -q`
Expected: PASS, 0 failures — including `tests/test_character.py`'s roundtrip, which the new
field must not break.

```bash
git add blandforge/spec.py tests/test_archetype.py
git commit -m "feat(spec): archetype fields with authored-organic precedence"
```

---

### Task 7: Provenance in the plan and the build report

So the precedence rule is never silent: an author who supplies both must be able to see which one the engine used.

**Files:**
- Modify: `blandforge/runtime.py:95`, `:100` (both `plan_asset` returns), `:131` and `:199` (both `build_asset` report dicts)
- Test: `tests/test_archetype.py`

**Interfaces:**
- Consumes: `AssetSpec.organic_source` (Task 6).
- Produces: an `"organic_source"` key in the `plan_asset` result and in every `build_asset` report, carrying `spec.organic_source` verbatim.

- [ ] **Step 1: Write the failing tests**

```python
from blandforge.runtime import plan_asset

def test_plan_reports_an_expanded_archetype():
    assert plan_asset(PAYLOAD)["organic_source"] == "archetype:quadruped"

def test_plan_reports_an_authored_block():
    assert plan_asset(load("pocong_v03.json"))["organic_source"] == "authored"

def test_plan_reports_a_non_organic_asset():
    assert plan_asset(load("jeep.json"))["organic_source"] == "components"
```

- [ ] **Step 2: Run to verify they fail**

Run: `pytest tests/test_archetype.py -k "plan_reports" -v`
Expected: FAIL with `KeyError: 'organic_source'`.

- [ ] **Step 3: Add `"organic_source"` to both `plan_asset` returns and both `build_asset` report dicts**

The blocked-preflight report at `:131` needs it too, so an author whose build is refused can still see which block was judged.

- [ ] **Step 4: Run to verify they pass**

Run: `pytest tests/test_archetype.py -k "plan_reports" -v`
Expected: PASS, 3 tests.

- [ ] **Step 5: Commit**

```bash
git add blandforge/runtime.py tests/test_archetype.py
git commit -m "feat(runtime): report whether organic came from an archetype or the payload"
```

---

### Task 8: Acceptance — `pocong_v04.json`, real builds, CI and documentation

The demonstration that a short payload replaces 734 hand-authored lines. The criterion, decided 2026-12-10, is passing the gates; v04 is not required to beat v0.3 artistically.

**Files:**
- Create: `examples/pocong_v04.json`, `docs/ARCHETYPES.md`
- Modify: `.github/workflows/ci.yml` (the `blender-modern` job)
- Test: `tests/test_archetype.py`

**Interfaces:**
- Consumes: everything from Tasks 1–7.
- Produces: the three archetype fixtures as CI evidence.

`examples/pocong_v04.json`, complete:

```json
{
  "name": "pocong_v04",
  "category": "prop",
  "style": "stylized",
  "dimensions": [0.62, 0.46, 1.78],
  "palette": "cool",
  "seed": 7,
  "triangle_budget": 38000,
  "detail": 0.75,
  "preview": true,
  "resolution": 512,
  "description": "Indonesian pocong: a bound upright figure in a pale burial shroud with gathered cloth and cloth bindings, a sunken face with hollow eyes, and faintly glowing eyes.",
  "archetype": "shrouded_figure",
  "archetype_options": {
    "bindings": 3,
    "gather": 0.8,
    "eye_glow": 0.3,
    "face": "sunken",
    "knot": true,
    "soil": 0.45
  }
}
```

That description matches four of `inspect_design`'s phrase patterns — `burial shroud`, `cloth bindings`, `hollow eyes`, `glowing eyes` — so the preflight infers `cloth_folds`, `surface_wrap`, `carved_cavities` and `emission`, all of which the archetype implements. The budget stays under the 40000 ceiling.

- [ ] **Step 1: Write the failing test that the fixture parses and preflights clean**

```python
def test_pocong_v04_fixture_is_ready_for_build():
    from blandforge.design_review import inspect_design
    s = AssetSpec.parse(load("pocong_v04.json"))
    assert s.organic_source == "archetype:shrouded_figure"
    assert s.triangle_budget <= 40000
    assert inspect_design(s)["missing"] == []
    assert s == AssetSpec.parse(json.loads(json.dumps(s.to_dict())))

def test_pocong_v04_is_shorter_than_the_hand_authored_v03():
    v03 = (Path("examples") / "pocong_v03.json").read_text().splitlines()
    v04 = (Path("examples") / "pocong_v04.json").read_text().splitlines()
    assert len(v04) < len(v03) / 10
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_archetype.py -k pocong_v04 -v`
Expected: FAIL — the fixture file does not exist.

- [ ] **Step 3: Write `examples/pocong_v04.json` exactly as above, then run to verify it passes**

Run: `pytest tests/test_archetype.py -k pocong_v04 -v`
Expected: PASS, 2 tests.

- [ ] **Step 4: Build all three archetypes for real and confirm the gates pass**

Run, one per archetype, writing the two companion fixtures first as `examples/quadruped_demo.json` and `examples/soft_form_demo.json` with the envelopes used in the tests:

```bash
. .venv/bin/activate
for f in pocong_v04 quadruped_demo soft_form_demo; do
  bland-forge build examples/$f.json --timeout 600 --attempts 3 > /tmp/$f.json
done
```

Expected for each: `"passed": true`, `attempts` of length 1, an empty `defects` list, and `fit_distortion` below 1.5. Record each run's `fit_distortion` and `preview` metrics. If any gate fails, the fault is in the archetype table, not the gate — fix the table.

- [ ] **Step 5: Confirm the baseline is unbroken**

```bash
for f in jeep capybara_organic capybara_professional pocong_v03; do
  bland-forge build examples/$f.json --timeout 600 --attempts 3 > /tmp/base-$f.json
done
```

Expected: all four `"passed": true` on attempt 1, matching the pre-existing baseline.

- [ ] **Step 6: Add the three archetype fixtures to the `blender-modern` CI job**

Append them to the existing fixture loop in `.github/workflows/ci.yml` so both Blender versions in the matrix build them, and include them in the uploaded `blender-${{ matrix.blender }}-evidence` artifact. Validate the file parses before committing:

```bash
ruby -ryaml -e 'YAML.load_file(".github/workflows/ci.yml"); puts "yaml ok"'
```

- [ ] **Step 7: Write `docs/ARCHETYPES.md`**

The payload surface: the three archetype names, the option tables from Tasks 1, 3, 4 and 5 with their bounds and defaults, the aspect-ratio range each archetype accepts, the precedence rule and how to read `organic_source`, the hand-refinement path (`bland-forge plan`, copy the resolved `organic`, edit, feed it back), and a plain statement that passing the gates is not artistic approval.

- [ ] **Step 8: Run the whole suite and commit**

Run: `pytest -q`
Expected: PASS, 0 failures.

```bash
git add examples/pocong_v04.json examples/quadruped_demo.json examples/soft_form_demo.json \
        docs/ARCHETYPES.md .github/workflows/ci.yml tests/test_archetype.py
git commit -m "feat(examples): pocong_v04 and the archetype acceptance fixtures"
```

---

## Verification

After Task 8, the whole claim should hold:

- `pytest -q` green, with the 69 pre-existing tests untouched.
- `pocong_v04.json` is under 20 lines and builds through every gate on attempt 1.
- `pocong_v03.json`, both capybaras, `jeep` and the 7-archetype benchmark still pass.
- `approval()` still returns `production_ready: False` for every one of them.

# Organic archetypes

Status: approved 2026-12-10. Date: 2026-12-10.

## Intent

A non-organic asset is twelve lines. `examples/jeep.json` carries a category, dimensions, a
palette, a budget and a description, and `design.generate()` builds the whole vehicle from the
`vehicle` recipe. No coordinate is authored by hand.

An organic asset has no such path. `examples/pocong_v03.json` is 734 lines and
`examples/capybara_organic.json` is 1275, every lobe centre, loft level, cutter and wrap placed
by hand. The runtime branches straight from `spec.organic` into geometry, so an intelligent
author — a person or an agent — must compose the geometry for every organic asset, forever.

This work gives the organic path the authoring layer the non-organic path already has, so that
future organic requests are short payloads rather than hand-placed coordinates.

## Goals

- A payload names an archetype and a few bounded, semantic options; the engine emits the
  `organic` block.
- Three paths, chosen by the payload: `shrouded_figure`, `quadruped`, `soft_form`.
- Adding a near neighbour — a dog, a bear, a cat beside the capybara — is a new data table, not
  new code.
- Generated specs pass the existing gates unchanged. No gate is relaxed and no validation is
  skipped because the engine produced the input rather than a person.

## Non-goals

- Replacing hand-authored organic specs. `organic` stays first-class and keeps precedence.
- Judging aesthetics. An archetype yields a competent default body, never taste.
- Roblox targeting. Deferred by explicit decision; see Approaches.
- Rigging, skinning or animation. The pipeline exports static meshes (`docs/ROBLOX.md`).
- A second DSL. See Approaches, option C.

## Anti-goals

These would make the work a failure even if every test passed.

- Output the author cannot then refine by hand.
- Archetypes that reach around `validate_organic` or weaken any gate.
- Templates so rigid that ordinary requests need a code change, which would recreate the very
  burden this removes.

## Constraints

Verified against the current code, not assumed.

- `validate_organic` bounds: at most 12 surfaces, 32 lobes per surface, 24 cutters, 24 paint
  fields, 48 details, 24 sweeps, 3 to 48 loft levels; per-part budget 64 to 100000; the sum of
  part budgets must not exceed `triangle_budget`.
- **Surfaces do not blend with each other.** `generate_geometry` builds a separate `Field` and a
  separate marching-cubes mesh per surface; `smooth_min` merges lobes only *within* one surface.
  Any body whose parts must read as one form therefore lives in one surface's lobes.
  `capybara_organic` proves the pattern: body, head, legs and ears are 9 lobes in `plush_shell`.
- A surface carries `lobes` or `loft`, never both.
- `wrap` sweeps need organic version 2, must be closed, and are gated by `max_inside_fraction`.
- Details are placed by `center` or by `anchor`, where an anchor projects onto a named surface.
  Anchors are how eyes land correctly on a curved face.
- `design_review.inspect_design` blocks a build when the description implies a capability the
  spec does not implement. A generated spec must therefore declare and emit matching
  `requirements`.
- `AssetSpec.parse` rejects unknown fields, so `archetype` means changing the dataclass.
- `category` is a closed list and stays as it is; archetype is a separate axis.
- **The finished mesh is scaled non-uniformly to fill `dimensions` exactly**
  (`organic_geometry.py:290`), anchored on the ground. `fit_distortion` is
  `max(scale)/min(scale)` and a fit above `max_fit_distortion` (default 3) is a hard error. So
  the authored proportions must already match the requested aspect ratio; a figure authored at
  1:1:4 and asked for a 1:1:1 envelope distorts by 4 and fails outright.
- `organic["preview_checks"]` with `preview=false` is rejected in `parse` (`spec.py:65`).
- `organic` together with `components` is rejected, which an expanded archetype inherits for
  free.

## Approaches

**A. Parametric builders in Python.** One function per archetype over a shared proportion
library. Mirrors `design.generate()` exactly. Simple and testable, but adding a variant touches
code, so the authoring burden only moves rather than shrinking.

**B. Proportion tables as data, interpreted by shared builders.** Each archetype is a data table
of proportions, parts, features and budget weights; a small set of builders reads them. A near
neighbour is a new table; a genuinely new body plan is a new builder. **Chosen.**

**C. A fully data-driven skeleton language.** Everything expressed as data for one generic
engine. Maximum flexibility, but it duplicates what the organic DSL already does, adds a large
surface for new defects, and buys generality for a case — a truly novel body plan — that is rare.

B was chosen because it makes the common case (variants and neighbours) pure data without
building a second DSL. An earlier statement in the conversation that archetypes would be "data,
not Python branches" meant B; C was considered and rejected after reading `organic_spec`.

Roblox was raised as a third path and deferred. It is a target platform, not a body plan: as a
sibling archetype every future body plan would need a Roblox twin. It belongs on its own axis
and is out of scope here.

## Design

### Placement

A new pure module `blandforge/archetype.py`, with no Blender import, beside `render_profile.py`
and `exposure.py`. Archetype tables live there as data.

### Contract

`AssetSpec` gains two optional fields:

- `archetype`: a name from the registry, or `None`.
- `archetype_options`: a bounded dict, validated per archetype, defaulting to `{}`.

Resolution order inside `AssetSpec.parse`, after the scalar fields are validated and before
`validate_organic`:

1. If `organic` is present, it is used as authored. An `archetype` alongside it is kept as
   provenance and **not** expanded.
2. Otherwise, if `archetype` is present, the builder produces an organic dict from the options,
   `dimensions`, `triangle_budget`, `palette`, `seed` and `detail`.
3. The result goes through the **same** `validate_organic` as any hand-written block.

Rule 1 is deliberate and replaces the mutually-exclusive rule considered earlier, which would
have broken the roundtrip that `test_new_fixture_contract_roundtrip` asserts, because
`to_dict()` necessarily carries both fields once expansion has happened. It also gives the
refinement path for free: run `bland-forge plan`, copy the emitted `organic`, edit it, feed it
back; the archetype name survives as a label. `plan` and `report.json` must state which of the
two happened so the precedence is never silent.

### Builders

Two builders cover the three paths, which is the point of approach B.

- `lobe_body` — one surface of blended lobes, plus anchored details and optional sweeps. Serves
  `quadruped` and `soft_form`.
- `shrouded_loft` — a closed axial loft body with per-level gather, a recessed face surface with
  cutters, emissive eye details and radial wrap bindings. Serves `shrouded_figure`.

### The three archetypes

**`shrouded_figure`** — a bound upright figure: pocong, mummy, wrapped ghost. The table carries
proportional heights for ankle, knee, hip, waist, chest, shoulder, neck, crown and knot, with
radii per level. Options: number of bindings, face style, gather strength, eye glow. Bindings
are placed at proportional heights and the loft's per-level gather peaks at them. The face
surface sits **behind** the shroud opening rather than protruding through it, and eye cutters are
elongated slits rather than circles; both are the faults identified in the v0.3 review, fixed by
construction rather than by hand editing.

**`quadruped`** — a four-legged creature. One surface of roughly eleven lobes: torso, chest,
haunch, head, muzzle, four legs, two ears. Eyes and nose are anchored details. Options: body
build, leg length, ear shape, muzzle length, optional tail.

**`soft_form`** — the broad, shallow path for everything else organic: plush toys, cushions,
soft props and accessories. The table takes a short list of named blobs with proportional
positions and sizes, optional anchored eyes, and optional straps as sweeps. It is deliberately
general and deliberately less refined than the two above.

### Proportions and the requested envelope

Because the fit scales each axis independently to `dimensions`, a table of absolute or
normalised coordinates would be stretched by whatever ratio the payload happens to ask for.
Tables therefore carry **proportions**, and the builder resolves them against the requested
`dimensions` so that the generated bounds already match the requested envelope and
`fit_distortion` lands at roughly 1 by construction.

Each archetype also declares the aspect-ratio range its body plan is meaningful over. A payload
outside that range is refused at parse with a message naming the expected range, rather than
silently producing a mangled body — the first anti-goal. An author who genuinely wants the
squashed form can still hand-author `organic` and raise `max_fit_distortion` themselves.

### Budgets, gates and determinism

Each table carries budget weights per part. The builder scales them to `triangle_budget` with
headroom, and never emits a sum that `validate_organic` would reject.

Each archetype emits `requirements` matching what it actually produced, plus `visibility_checks`
for features the author should be able to see and, **when the payload sets `preview: true`**,
`preview_checks` including a `brightness_mean` band, so the adaptive exposure added earlier
engages and authors get QA gates without writing them. The band is emitted conditionally because
`parse` rejects preview checks on a payload that asked for no previews. `render_profile` defaults to `character` for the two figure archetypes and `neutral` for
`soft_form`.

The same payload always produces the same organic block. Any jitter is drawn from `spec.seed`.

### Verification

- Unit tests per archetype, with no Blender: the emitted block is accepted by
  `validate_organic`; budgets stay inside the asset budget and every DSL bound; output is
  deterministic for a fixed seed; `inspect_design` reports no missing capability; options at
  both ends of their ranges still validate.
- One real headless build per archetype, asserting the gates pass, added to the modern-Blender
  CI job.
- `pocong_v04.json`, generated from `shrouded_figure`, as the acceptance demonstration that a
  short payload replaces 734 hand-authored lines. The v0.3 fixture stays untouched as a
  regression.

  **The acceptance criterion is passing the gates, decided 2026-12-10.** v04 is not required to
  beat v0.3 artistically. The measurable faults the v0.3 review named are still fixed by
  construction — the face sits inside the cavity, eye cutters are slits, proportions are human,
  gather peaks at the bindings — because those are geometry, not taste. Whether the result is
  frightening remains the author's call at the end and is never certified here; `approval()`
  still returns `production_ready: False`.
- Existing assets must be unaffected: `jeep`, both capybaras and `pocong_v03` keep passing, and
  the benchmark's seven archetypes stay green.

## Calls made during the builder check

Settled without changing the shape of the work, recorded so they can be checked while reading.

- **Three registry names, variants as options.** `archetype` is one of the three; a dog or a bear
  is `quadruped` with different options, not its own registry entry. This follows the decision
  that three paths are chosen by the payload.
- **Options are the only source of truth.** The archetype never reads the `description`. If the
  description promises glowing eyes and the options switch them off, the existing preflight
  blocks the build with its existing message. Nothing is inferred from prose.
- **`triangle_budget` stays required**, as it is for the non-organic path. A budget is an author's
  decision, not an archetype's.
- **Unknown archetype or out-of-range option is a hard error at parse**, like every other invalid
  field.
- **Options may tighten the emitted `preview_checks` band** but never remove it. Since the checks
  live inside `organic`, an expanded archetype would otherwise leave no way to adjust them short
  of hand-authoring the whole block.
- **Nothing is written back to the payload file.** `plan` is where the resolved `organic` is read.

## Left to the builder

The proportion numbers themselves, the exact lobe placements inside each table, the option names
and their bounds, and how far `soft_form` generalises before it needs its own builder.

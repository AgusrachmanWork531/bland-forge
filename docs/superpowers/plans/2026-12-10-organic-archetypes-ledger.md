# SDD ledger — plan: docs/superpowers/plans/2026-12-10-organic-archetypes.md

Spec: docs/superpowers/specs/2026-12-10-organic-archetypes-design.md (read)
Branch: develop (not a worktree)
Merge base: fc64e2c
TDD skill: loaded earlier this session; governs every task.

Setup: Ruling: execute on `develop` rather than a fresh worktree — the user named
`branch develop` explicitly in the original request and seven approved commits from this
session already sit there; splitting into a worktree would separate this work from its
baseline. Cost if wrong: no isolation, so a bad task must be undone by revert rather than by
discarding a branch.

## Pre-flight interface scan

| Earlier task produces | Later task consumes | Finding |
|---|---|---|
| T1 `validate_archetype_options` | T3, T4, T5, T6 | matches |
| T2 `envelope`, `planned_bounds`, `clamp`, `check_envelope` | T3, T5, T6 | matches |
| T3 `build_archetype`, `minimum_budget`, `allocate` | T4, T5, T6 | matches |
| T3 builder dispatch table | T4 asserts `TABLES["soft_form"]["builder"] == TABLES["quadruped"]["builder"]` | **conflict**: T4 asserts a public `TABLES` but T4's Interfaces says it produces no new public names, and T3 already needs a dispatch table |
| T3 `build_archetype(..., description="")` | nobody | **conflict**: no task reads `description`, and the design records that options are the only source of truth |
| T2 `planned_bounds` | T3, T5 aspect tests | **gap**: wrap sweeps contribute no bounds |
| T6 `AssetSpec.organic_source` | T7, T8 | matches |

Pre-flight: Ruling: `TABLES` is a public name introduced in **Task 3**, not Task 4 — Task 3
cannot dispatch two builders without it, so the table registry is born with the first builder
and Task 4 only asserts against it. Cost if wrong: none to behaviour; a misattributed name in
the plan's Interfaces block.

Pre-flight: Ruling: drop `description` from `build_archetype`'s signature — a parameter no
caller reads would invite exactly the prose-sniffing the design forbids. Cost if wrong: if a
later archetype genuinely needs the description, it must be threaded through again.

Pre-flight: Ruling: `planned_bounds` deliberately ignores wrap sweeps — a wrap's extent is a
function of the surface field, which only the geometry stage evaluates, so it cannot be
computed analytically here. The default `offset` is .01 with small width/depth, well inside the
1.35 aspect tolerance, and the true `fit_distortion` is measured on real builds in Task 8.
Cost if wrong: a protruding binding skews the real fit; Task 8's `fit_distortion < 1.5` check
is the net that catches it.

Task 1: Ruling: the plan's Step 7 expected the bounds and unknown-key tests to fail first, but
Step 3 had already instructed "Reject an unknown key by name", so they passed on arrival. Rather
than leave three tests whose power was unproven, I proved each one discriminates: three disjoint
perturbations (bindings bound 6 -> 60, blob minimum length 1 -> 0, unknown-key guard removed)
made exactly its own test fail and no other, and all eight passed again on restore. Cost if
wrong: none to the code; the proof is a one-off and not kept in the suite, so a future reader
sees three tests that were never watched to fail in the usual order.
Task 1: complete (commits 469d95e..115da95, tests: .venv/bin/pytest -q → 77 passed, 57 warnings in 25.93s)

Task 2: Ruling: the brief's loft bound ("max(rx, ry) ... widened by amplitude", expecting
high[0] == .35) encodes the wrong geometry. `organic_geometry.py:44` and the field at
`loft_field` line 70 both treat amplitude as a *multiplier* on the radius, per axis:
`cx ± rx*(1+amp)`. The correct value is .3*1.05 = .315, and x must use rx while y uses ry — using
max(rx, ry) on both axes would make every loft body square in plan and so defeat the aspect match
this function exists to provide. Implemented the engine's formula and corrected the assertion.
Cost if wrong: if the field is ever changed to additive amplitude, planned_bounds silently
under-reports and the aspect tests go quiet; Task 8's measured fit_distortion is the backstop.

Task 2: Ruling: cutters are excluded from `planned_bounds`, against the brief's "lobes and
cutters as center ± radii". A cutter only removes material, so counting its extent inflates the
planned box — and for `shrouded_figure` the face-opening cutter sits in front of the shroud,
which would push the depth bound outward and corrupt exactly the ratio being guaranteed. Cost if
wrong: none geometrically; cutter rotation is now unconstrained, which is what angled eye slits
need anyway.

Task 2: Ruling: `planned_bounds` raises on a rotated lobe instead of under-reporting it, since
the rotation-aware extent needs the engine's rotation matrix and duplicating it here would be a
second source of truth. Archetype tables therefore emit no lobe rotation. Cost if wrong: a
future table that needs rotated lobes fails loudly and must grow the term.

Task 2: Ruling: Steps 5-6 ran inside Step 1-4's cycle. The brief's Step 1 test block imports
`check_envelope`, so the module cannot collect until it exists and Step 4 could never reach green
on its own. Every test was still watched failing before its implementation. Cost if wrong: none.
Task 2: complete (commits 115da95..b0a2d46, tests: .venv/bin/pytest -q → 85 passed, 57 warnings in 14.08s)

Task 3: Ruling: I appended the implementation and its tests in one call and so never watched
these tests fail — a TDD lapse, not a shortcut I'm defending. Remedy: three disjoint
perturbations. The budget-floor test failed correctly. The clamp perturbation did not fire (see
below), and the aspect test did not fail at all, which exposed a real defect (next ruling).
Cost if wrong: tests whose power rests on a one-off perturbation run rather than on the ordinary
red-green record.

Task 3: Ruling: the brief's aspect assertion `< 1.35` was too loose to prove anything. The
canonical quadruped's own proportions give an error of 1.167, so the test passed even with
`_fit_to_envelope` disabled — it asserted the gate's tolerance, not the mechanism. The design
promises distortion of roughly 1 *by construction*, so the assertion is now `< 1.02`, and
parameterised over three different envelopes. Verified: 3 pass with normalisation, all 3 fail
without it. Cost if wrong: a future table whose normalisation is slightly lossy fails a tight
test and needs the threshold revisited rather than the loose test hiding it.

Task 3: Ruling: the `clamp` wiring inside `_fit_to_envelope` is not reachable from any envelope
`check_envelope` permits — removing it broke nothing, because the allowed aspect ranges never
shrink a canonical radius below .01. It stays as defence in depth and is proven as a unit in
Task 2. Cost if wrong: an unexercised path; a future table with much smaller features would be
the first real user of it.

Task 3: Ruling: `description` dropped from `build_archetype` as pre-flighted, but `seed` is kept
though unused. The design explicitly reserves `spec.seed` for table jitter, and none of the
three tables needs jitter; inventing some to justify the parameter would be worse. Cost if
wrong: one inert parameter in the signature.

Task 3: Ruling: the body plan's expander (`_quadruped_rows`) is code, the proportions are data.
A dog or a bear is the same expander with different numbers, which is what the design's "a near
neighbour is a new data table" claims; only a genuinely new body plan needs a new expander.
Cost if wrong: none; it is the design's own division.
Task 3: complete (commits b0a2d46..2a8941b, tests: .venv/bin/pytest -q → 95 passed, 57 warnings in 14.25s)

Task 4: Ruling: added two tests the brief did not list -- `test_soft_form_straps_become_wrapped_sweeps`
and `test_soft_form_aspect_is_normalised`. Straps are the only `soft_form` feature that emits a
sweep, and a wrap's height had to survive envelope normalisation (it is declared as a fraction
and resolved in `_lobe_body`), so both needed covering. Cost if wrong: none; purely additive.
Task 4: complete (commits 2a8941b..74e8856, tests: .venv/bin/pytest -q → 105 passed, 57 warnings in 13.52s)

Task 5: Ruling: the spec says the per-level gather "peaks at" the bindings; the plan's Task 5
prose said it "dips toward 0 at each binding height". The spec is the binding authority and it
also matches the engine's own comment in organic_spec ("lets cloth bunch near bindings and relax
between them") and how a pocong actually looks -- cloth bunched at the ties. Implemented as 1.0
at a binding easing to 0.45 away from one. Cost if wrong: the folds read inverted, smooth at the
ties and deep between them; a visual call, reversible by swapping two numbers in the table.

Task 5: Ruling: the brief's `test_face_does_not_protrude_through_the_shroud` compared the face
against `max(levels, key=z)` -- the topmost level, which is the knot tip with ry .026, not the
head. Against that the test is meaningless and would have failed a correct implementation. It
now interpolates the shroud's front at each face lobe's own height. Verified it discriminates:
pushing the face forward by .03 makes it fail. Cost if wrong: none; the corrected test is
strictly stronger.

Task 5: Ruling: the eye details use an explicit `center`, not the `anchor` the plan specified.
`Field.project` marches along y and takes the *first* zero crossing, but the face is carved by an
eye slit at exactly that x and z, so the first crossing can be a thin sliver in front of the cut
-- which would seat the glowing orb outside the socket rather than recessed in it. An explicit
centre behind the slit is deterministic. Cost if wrong: the orb does not follow a face whose
proportions change, so a new face table must re-check the orb position.

Task 5: Ruling: `minimum_budget` was broken for `shrouded_figure` -- it assumed every table has a
`rows` expander, which the loft builder has none of, so it raised KeyError on exactly the
archetype with the most parts. Found by measurement, not by the Task 3 test, which only covered
quadruped. Each table now declares its own `parts` callable, and a new drift test asserts
minimum_budget equals 64x the emitted part count for all three archetypes. Cost if wrong: the
drift test is the guard; without it the two could diverge again.

Task 5: Ruling: my own `test_every_archetype_names_its_minimum...` was wrong, not the code -- it
assumed a budget of 100 is below every archetype's minimum, but a default `soft_form` is a single
part needing only 64, so 100 is legitimately buildable. The test now uses `need - 1`. Cost if
wrong: none.

Task 5: Ruling: `_fit_to_envelope` was generalised into `_normalise`, which also maps loft
levels, cutters and paint, and `_lobe_body` was moved onto it. Two normalisation paths would have
drifted. Verified Tasks 3-4 stayed green across the refactor. Cost if wrong: none.
Task 5: complete (commits 74e8856..5bcc566, tests: .venv/bin/pytest -q → 121 passed, 57 warnings in 13.60s)

Task 6: Ruling: `organic_source` is NOT an AssetSpec field, against Task 6/7's instruction to add
one. As a field it broke the roundtrip: an expanded spec's `to_dict()` carries both `archetype`
and the generated `organic`, so re-parsing it takes the authored branch and reports
"authored+archetype:quadruped" where the first parse said "archetype:quadruped". The organic
content was byte-identical both times -- only the label differed, because provenance describes how
the *payload* was written, not what the spec contains. The alternatives were worse: excluding the
field from equality would hide a real difference, and trusting a payload-supplied label would make
provenance spoofable. It is now `archetype.organic_source(data)`, a pure function of the payload,
which is also where Task 7 wants it (a report key). Cost if wrong: provenance does not travel
inside `effective_spec` on disk; it is a top-level key in the plan and report instead.

Task 6: Ruling: two of my own test bugs, not code bugs. `test_archetype_with_components_is_rejected`
used `"shape": "cube"` (valid shapes are box/sphere/cylinder/cone) and then, after I fixed that,
omitted the required `center`, so in both cases `validate_components` raised before the
mutual-exclusion check it was meant to exercise. Cost if wrong: none.
Task 6: complete (commits 5bcc566..8891a21, tests: .venv/bin/pytest -q → 136 passed, 57 warnings in 13.40s)
Task 7: complete (commits 8891a21..0bd4e6f, tests: .venv/bin/pytest -q → 140 passed, 57 warnings in 12.64s)

Task 8: Ruling: the first real build of pocong_v04 failed the DISCONNECTED gate on the `face`
surface (2 components; shroud and bindings were clean). Root cause, from the per-object evidence
rather than a guess: the eye and mouth cutters reached within .018 of the face's back at a
thickness of .083, nearly perforating it and leaving a paper-thin detached shell in front of each
cavity. The intent was a socket, not a hole. Fixed by moving the cavities forward and shallower
(eye y -.050 -> -.072 with ry .030 -> .022; mouth likewise) and raising face_blend .012 -> .018.
Covered by a new analytic invariant, `test_face_cavities_are_sockets_not_perforations`, which
requires a cavity to leave more than a quarter of the face's thickness behind it; written first
and watched failing on exactly the z=0.900 cavity the build rejected. Cost if wrong: the quarter
is a judgement; a much thinner face table could satisfy the ratio and still split.

Task 8: Ruling: added `examples/quadruped_demo.json` and `examples/soft_form_demo.json`, which the
plan named only inside the build command. They are needed as committed fixtures for the CI job to
build. Cost if wrong: two more example files to maintain.

Task 8: evidence. pocong_v04 passed=True on attempt 1, defects=[], fit_distortion 1.0965,
35078/38000 triangles, every object watertight and single-component, face visible_fraction 0.3947
against a 0.01 floor, brightness front 0.7641 / hero 0.7700 inside its emitted band [0.18, 0.86].
quadruped_demo passed attempt 1, fit 1.0281, 17098 tri. soft_form_demo passed attempt 1, fit
1.0002, 8548 tri. Baseline unbroken: jeep, capybara_organic, capybara_professional and pocong_v03
all passed=True on attempt 1 with no defects, reporting organic_source components/authored.
Task 8: complete (commits 0bd4e6f..d16416d, tests: .venv/bin/pytest -q → 143 passed, 57 warnings in 13.27s)

## Final review

Final review: self-review (subagent not dispatched -- this environment forbids spawning agents
unless the user asks, and the user has not). A fresh reviewer would be stronger; the user decides
whether this is enough before merge.

No Critical findings. Three Important, re-graded by effect on a person using this:

Final: fixed A, `detail` extremes never covered `shrouded_figure` -- the most intricate archetype,
where detail 0 means a resolution-48 grid against .008-radius eye slits. The added case failed
immediately, though the fault was the test's own assertion (`surfaces[0]["lobes"]`, while the
shroud carries a `loft`); made shape-agnostic. test_detail_extremes_produce_a_valid_block
RED->GREEN, now 6 cases. I then checked the underlying risk with a real build at detail 0:
resolution 48, passed attempt 1, every object watertight and single-component, fit 1.0927 -- the
risk does not materialise.

Final: fixed B, four registries name archetypes (`ARCHETYPES`, `_SCHEMAS`, `_ASPECT`, `TABLES`)
and nothing in the implementation reads `ARCHETYPES`, so a future archetype added to three of them
would leave the public constant silently lying. test_every_registry_covers_the_same_archetypes
RED->GREEN (verified: adding a phantom "biped" to ARCHETYPES fails it).

Final: fixed C, `_requirements` mirrors `design_review.inspect_design` by duplication, and only
pocong_v04 asserted `missing == []`; the quadruped and soft_form paths were covered only by a real
CI build. test_generated_requirements_never_outrun_the_preflight RED->GREEN over all three
fixtures (verified: making _requirements over-claim `surface_wrap` fails it for the two that do
not have one, and correctly leaves pocong_v04 passing).

Suite after the fix pass: 149/149.

Final: minor (deferred): `from .spec import PALETTES` sits at archetype.py:132 instead of the top
of the file, an artefact of how the module was built up task by task.
Final: minor (deferred): `check_envelope` runs twice for an expanded archetype -- once in
`AssetSpec.parse` and again inside `build_archetype`, which guards itself.
Final: minor (deferred): `envelope` and `_normalise` would raise ZeroDivisionError rather than a
named error on a degenerate axis; unreachable today because the DSL floors keep every extent
positive.

Final: Ruling: the `.25 * thickness` margin in the socket invariant is a judgement, not a derived
figure -- a much thinner face table could satisfy the ratio and still split. The code stands
because the real build is the backstop and it passes. Cost if wrong: a future face table needs the
margin revisited.
Final: Ruling: visual quality of the three archetypes is not judged here. The acceptance criterion
is gate-passing, decided 2026-12-10. `approval()` still returns production_ready: false and
artistic_status review_required for every fixture. Cost if wrong: none; it is the agreed scope.

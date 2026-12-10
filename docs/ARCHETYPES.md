# Organic archetypes

An organic asset used to need every lobe centre, loft level, cutter and wrap placed by hand:
`examples/pocong_v03.json` is 734 lines. An archetype moves that into the engine. Name one, set a
few bounded options, and the engine emits the `organic` block:

```json
{
  "name": "pocong_v04", "category": "prop", "dimensions": [0.62, 0.46, 1.78],
  "palette": "cool", "seed": 7, "triangle_budget": 38000, "detail": 0.75,
  "preview": true, "resolution": 512,
  "description": "a bound upright figure in a pale burial shroud with cloth bindings, a sunken face with hollow eyes, and faintly glowing eyes.",
  "archetype": "shrouded_figure",
  "archetype_options": {"bindings": 3, "gather": 0.8, "eye_glow": 0.3, "soil": 0.45}
}
```

That is `examples/pocong_v04.json`: 22 lines in place of 734, and it passes every quality gate on
the first attempt. A generated block is run through the **same** `validate_organic` as a
hand-written one — nothing is trusted because the engine produced it.

## The three archetypes

| archetype | body plan | builder |
|---|---|---|
| `shrouded_figure` | a bound upright figure: pocong, mummy, wrapped ghost | `shrouded_loft` |
| `quadruped` | a four-legged creature | `lobe_body` |
| `soft_form` | the broad, shallow path: plush toys, cushions, soft props | `lobe_body` |

A near neighbour — a dog, a bear, a cat beside the capybara — is a new proportion table using the
same expander, not new code. A genuinely new body plan needs a new builder.

## Options

Every option is bounded and defaulted. An unknown archetype, an unknown option key, or a value out
of range is a hard error at parse, naming what was wrong.

**`shrouded_figure`**

| option | bounds | default | effect |
|---|---|---|---|
| `bindings` | int 0–6 | 3 | closed wrap sweeps at proportional heights; the cloth's fold depth peaks at each |
| `gather` | 0–1 | 0.75 | overall fold depth of the shroud |
| `eye_glow` | 0–1 | 0.35 | emission strength of the eyes; 0 means no emission at all |
| `face` | `sunken` \| `flat` | `sunken` | `sunken` carves eye slits and a mouth into the face |
| `knot` | bool | `true` | the knot above the crown |
| `soil` | 0–1 | 0.4 | strength of the dirt paint fields; 0 means no paint |

**`quadruped`**

| option | bounds | default |
|---|---|---|
| `build` | `slender` \| `stocky` \| `plump` | `stocky` |
| `leg_length` | 0–1 | 0.5 |
| `muzzle` | 0–1 | 0.5 |
| `ears` | `round` \| `pointed` \| `none` | `round` |
| `tail` | bool | `false` |
| `eye_glow` | 0–1 | 0.0 |

**`soft_form`**

| option | bounds | default |
|---|---|---|
| `blobs` | 1–8 of `{at: [x,y,z], size: [x,y,z]}`; `at` x,y in [-1,1] and z in [0,1]; `size` each in [0.02,1] | one centred blob |
| `eyes` | bool | `false` |
| `eye_glow` | 0–1 | 0.0 |
| `straps` | int 0–2 | 0 |

`blobs` is deliberately shallower than authoring `lobes` by hand — positions and sizes only, no
power, rotation or per-lobe colour — so it stays a short payload rather than a second DSL.

## Dimensions an archetype accepts

The finished mesh is scaled non-uniformly to fill `dimensions` exactly, and a fit that distorts by
more than `max_fit_distortion` (default 3) is a hard error. Each archetype therefore builds to the
requested aspect ratio, and refuses an envelope its body plan is not meaningful over rather than
emitting something mangled:

| archetype | required |
|---|---|
| `shrouded_figure` | height is the largest axis; width/height and depth/height both in 0.15–0.60 |
| `quadruped` | height/depth in 0.30–1.20, width/depth in 0.25–0.90 |
| `soft_form` | width/height and depth/height both in 0.25–2.5 |

Measured on real builds: `fit_distortion` came out 1.0965 for `pocong_v04`, 1.0281 for
`quadruped_demo` and 1.0002 for `soft_form_demo`.

## Budgets

`triangle_budget` stays your decision, as it is for the non-organic path. An archetype needs the
DSL's floor of 64 triangles for each part it emits, and refuses a smaller budget while naming the
minimum it needs:

| archetype | parts (defaults) | minimum budget |
|---|---|---|
| `shrouded_figure` | shroud, face, two eyes, one sweep per binding | 448 |
| `quadruped` | body, two eyes, nose | 256 |
| `soft_form` | body (plus eyes and straps if asked) | 64 |

## Precedence, and refining by hand

`organic` always wins. If a payload carries both, the authored block is used **as authored** and
the archetype is kept only as a label. That is the refinement path:

1. `bland-forge plan payload.json` — the resolved `organic` block is in the output.
2. Copy it into the payload, edit whatever you want.
3. Build. The archetype name can stay; it no longer changes the geometry.

So the precedence is never silent, `plan` and every build report carry `organic_source`:

| value | meaning |
|---|---|
| `archetype:<name>` | the engine expanded the archetype |
| `authored` | the payload carried the organic block |
| `authored+archetype:<name>` | both were supplied; the authored block was used |
| `components` | not an organic asset |

## What an archetype does not do

- **It does not read your `description`.** Options are the only source of truth. If the description
  promises glowing eyes and `eye_glow` is 0, the existing design preflight blocks the build and
  names the missing capability. Nothing is inferred from prose.
- **It does not judge how the result looks.** An archetype gives a competent default body, never
  taste. Passing every gate is a technical result: `approval()` still returns
  `production_ready: false`, and `artistic_status` stays `review_required`. The measurable faults
  of the hand-authored v0.3 — a face protruding through the shroud, circular cartoon eye holes, a
  cavity that perforated the face — are fixed by construction and covered by tests, because those
  are geometry. Whether the thing is frightening is still your call.

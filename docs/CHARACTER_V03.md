# V0.3 character modeling and quality contract

V0.2's failed pocong build was technically valid but artistically rejected. Its face was made from attached ellipsoids, stains from solid geometry and closed splines cut through the body. The minimal negative fixture preserves its description and unsupported design strategy; it is not the original uploaded asset.

Organic version 2 adds:
- Subtractive superellipsoid cutters with a smooth-max difference and cut-surface color; a cutter is not an attached dark sphere.
- Closed axial cloth loft with [z, rx, ry, cx, cy] profiles and angular gathered folds. Each level may
  carry an optional sixth value in [0, 1] that scales `amplitude` at that height, so cloth can gather
  near bindings and relax between them; `amplitude` stays the peak and the field bounds stay valid.
  All levels of one loft must use the same width. This is a procedural stylized cloth shell, not
  physics simulation or arbitrary garment topology.
- Surface paint via bounded Gaussian color fields. This is vertex color, not baked dirt/normal maps.
- Radial wraps at every cross-section sample, with a sampled inside-fraction gate. Offset is in design units; the field residual is approximate, not exact penetration depth.
- Emission exported as glTF emissiveFactor; intensity is bounded to [0,1].
- Neutral/character/studio/legacy exposure profiles and two clay views for v2. When a spec
  declares a brightness_mean band, the preview measures what it rendered with that same metric
  and searches a bounded exposure range for a value inside the band, aiming just inside it so a
  pale subject stays pale. A render already inside the band is left untouched. The search never
  widens a band and never alters geometry or materials, and it stops at its own bounds, so a
  subject it cannot rescue still fails the gate. geometry.json records the decision under
  `preview`, with mode `nominal`, `adapted` or `bounded`.
- Explicit capability requirements and limited text-intent heuristics. Missing capabilities stop a build before Blender. A successful technical build does not mean artistic or production approval.
- Automatic targeted surface-error retry stays budget-bounded; other defects require explicit correction.

Commands:
    bland-forge plan examples/pocong_v03.json
    bland-forge build examples/pocong_v03.json --timeout 600
    python -m pytest -q

Review the neutral front, side, back, hero and clay views before approval. The fixture is an experiment, not a guaranteed likeness, realistic human anatomy system, Roblox-ready asset or automatic aesthetic judgment. No trusted local vision weights, human approval workflow, material atlas/texture baking, rigging or platform import are included yet.

The exact submitted V0.2 specification is now preserved as examples/pocong_v02_rejected.json. No local machine paths, binary exports or images are committed. Both original and minimized payloads are regression fixtures.

Radial bindings use vertical width and radial thickness (the generic sweep axis does not change that convention). Every cross-section vertex is projected at its own height and angle, in bounded vectorized batches, rather than merely projecting the centerline. Mid-edge samples still enforce the original inside-fraction tolerance.

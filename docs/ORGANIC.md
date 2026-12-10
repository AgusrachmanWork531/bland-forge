# Organic modeling (0.2)

This path extends the primitive DSL without executing arbitrary agent code.

- A surface is an ordered smooth-min union of ellipsoid/superellipsoid lobes. Each lobe has XYZ center/radii, exponent (power), Euler XYZ degrees, optional color. Blend is in design units.
- A detail is a closed ellipsoid, either explicit center or projected front/back onto a named field at X/Z, with signed offset along its outward normal.
- A sweep is a continuous spline with elliptical or softened rectangular cross section, an explicit reference axis, optional closed loop, bounded steps and sides. It may use projected points on named fields.
- Assign per-object triangle budgets; their sum may not exceed asset triangle_budget. Bounded grids, marching cubes, quadric reduction and residual/topology QA. Failed residual/topology is not silently accepted or automatically relaxed.
- Geometry is normalized to the final X/Y/Z envelope; max_fit_distortion prevents excessive anisotropic stretch.
- Palette is blended in linear RGB across lobes and exported as vertex color. PBR roughness and metallic are portable. Fabric noise/bump/sheen are native Blender additions, NOT baked into GLB/FBX.
- Each Blender component gets a smart-project UV layer, NOT a global UV atlas. Check overlaps, texture bake, pivots, rigging, exact collisions and Roblox Studio import separately.
- Host QA reports watertightness, winding, islands, degenerate faces, finite vertices, part budgets and approximate field residual (not Hausdorff distance or aesthetic rating). Blender rechecks imported mesh. Numeric preview framing is separate from visual approval.

## Commands

    python -m pip install -e '.[organic,analysis,mcp,test]'
    bland-forge plan examples/capybara_organic.json
    bland-forge build examples/capybara_organic.json --timeout 600
    bland-forge build examples/capybara_professional.json --timeout 600

The game and professional examples are separately budgeted variations of the design, not exact reproductions of the earlier hand-tuned V2 asset. Neither is production-certified until tested and reviewed. Source GLB and organic JSON remain as evidence alongside the Blender exports.

Without Blender:

    mkdir -p workspace/host
    python -m blandforge.organic_geometry --spec examples/capybara_organic.json --out workspace/host

Optional visibility_checks entries name an existing object, view (front/back/side/top/hero) and min_visible_fraction. Blender tests up to 192 deterministic vertex samples per feature using a combined BVH. This is a vertex visibility proxy, not screen-area measurement or an aesthetic judgment. Declare only meaningful checks for the design.

Optional auto_repair=true allows a bounded retry only on SURFACE_ERROR. It raises grid resolution and allocates unused asset triangles to the failed surface without relaxing the residual threshold or raising the total budget. Other faults remain explicit. Optional preview_checks require preview=true and compare actual OpenCV metrics to caller-specified ranges (coverage, brightness_mean, contrast_std, edge_density, silhouette_symmetry). Missing metrics fail a declared check. These proxies cannot certify art quality.

The organic preview uses a reduced exposure and camera fit to actual projected geometry, rather than a diagonal-only fixed frame. Fixture checks include a brightness range to prevent washed-out studio previews. The exposure is a presentation setting, not a modification of exported PBR base colors.

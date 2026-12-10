# Architecture

Spec -> deterministic component graph -> normalized envelope -> Blender subprocess -> baked geometry QA -> selected asset export -> optional multi-view render -> numeric perception -> agent review and targeted rebuild -> local history.

## Contracts
- Coordinates: X width, Y depth (front is negative Y), Z up, floor Z=0. Units are Blender meters; Roblox import scale must be verified in Studio.
- All component graph edges refer to an earlier component. AABB contact is conservative and cannot distinguish intended overlap from exact contact.
- Geometry gates: per-component manifold, degenerate faces, isolated vertices, islands, UV/material presence, envelope, ground, total triangles and required AABB contact.
- Export is isolated from preview cameras/lights. Artifacts are published through a successful report with SHA-256; failed attempt directories remain for diagnostics.
- Automatic repair only reduces detail on a sole triangle budget failure. Other defects require a targeted change or generator development.
- Preview: five transparent PNGs, numeric OpenCV feedback automatically when analysis extras are installed, or via explicit command, optional local OpenCLIP checkpoint. No network required for generation once dependencies installed.
- History: SQLite summaries plus immutable per-run JSON. No automatic model training or learning claims.
- MCP: stdio only, fixed workspace, validated run IDs, no arbitrary code or shell endpoints.

## Scope and limitations
Seven starter archetypes and a bounded custom primitive composition DSL are not a universal text-to-3D system. Natural language is interpreted by the calling agent; the engine accepts explicit structured input. New shapes, rigs, clothing, UV packing, true collision/clearance, exact visibility, textures, semantic calibration, aesthetic benchmarking and Roblox import tests need further development. No production certification before actual Blender and Studio acceptance.

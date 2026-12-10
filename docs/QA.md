# Verification protocol

## Automated
1. Python compile and pytest: schema, plan, envelope, graph, mocked subprocess failures, budget retry, artifact hashes and render metrics.
2. Real Blender benchmark: seven categories, geometry gates, static BLEND/FBX/GLB export.
3. Real multi-view render: jeep, transparent mask framing checks and compact metrics.
4. Preserve logs and JSON reports in CI artifact.

CI uses a Linux hosted runner and its distribution Blender package. The Mac Apple Silicon target and Blender 4.2+ must also be tested locally. CI is not equivalent to Roblox Studio import or aesthetic acceptance. Failed outputs remain in attempt directories for diagnosis and do not appear in the successful manifest.

## Manual
Compare front/side/top and hero with a style reference; verify silhouette, hierarchy, detail, material, lighting, texture, UV overlap, exact collisions, pivot and game camera readability. Use Roblox Studio checklist for real import and performance.

## Current limitations
- Seven starter archetypes plus custom primitive assembly; no arbitrary organic sculpting, custom rig or layered clothing.
- Automatic repair is budget-only, not a general optimizer.
- AABB relation warnings and BVH surface-overlap diagnostics are not exact contact or penetration proof.
- OpenCLIP optional; no checkpoint is shipped and no calibration is performed.
- A successful technical report does not certify aesthetic quality or import.
- Generated preview images are only checked when analysis dependencies are present; skipped status is explicit.

Do not mark release ready until the actual tests and manual acceptance required for the asset category are recorded.

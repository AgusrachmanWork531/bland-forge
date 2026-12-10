# Bland Forge agent instructions

Use this repository as a procedural modeling toolset for text-only agents. Follow the pipeline, never infer aesthetic success from technical checks.

1. Parse the brief into category, dimensions [width, depth, height], palette, seed, budget, style and detail. State assumptions.
2. Load only the relevant skill in skills/. Use plan_model and inspect_spatial_relations before Blender.
3. Build a fresh asset; never modify an existing scene without permission.
4. Read the compact gate result. For failures, inspect the specific component and log; repair only what is necessary. Never silently relax requirements.
5. Analyze the hero and orthographic render metrics if available. Check silhouette, cropping, contrast and color; these are proxies, not proof of beauty.
6. Compare builds and preserve passing versions. No auto-publish to Roblox.
7. Report actual artifacts, test evidence, limits and remaining manual review.

The installed Blender MCP is optional for interactive manual editing. Bland Forge's MCP works through isolated headless subprocesses, so the agent cannot execute arbitrary code through this server.

## Organic quality path

For soft stylized forms, prefer organic DSL (docs/ORGANIC.md and skills/organic-surface-modeling). Allocate per-part budgets, use surface anchors for facial details, continuous sweeps for straps, and declare visibility checks on critical features. Use inspect_design_quality after building. Treat failed residual/topology/visibility as targeted issues; preserve previously successful outputs. Do not equate metrics with artistic acceptance or engine-specific readiness.

### Character and cloth (V0.3)

Read docs/CHARACTER_V03.md. Use organic version 2 requirements rather than promising unsupported effects in descriptions. Recesses need cutters; stains need paint; bindings need radial wraps; glow needs emission. Verify material and clay views independently. A positive technical flag or CLIP cosine is not an artistic approval. Do not claim production readiness until target-platform and visual review are independently established.

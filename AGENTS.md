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

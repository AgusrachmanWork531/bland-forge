# Bland Forge

Local-first procedural Blender modeling and structured QA for text-only AI agents. The current 0.2 implementation provides seven starter archetypes and a headless asset pipeline; it does not certify aesthetic quality or Roblox compatibility.

## Quick start (macOS Apple Silicon / Linux)

Install Blender 4.2+ (tested target, not a guarantee) and Python 3.10+ separately. Use a clean venv:

    bash scripts/install.sh
    source .venv/bin/activate
    bland-forge plan examples/jeep.json
    bland-forge build examples/jeep.json --workspace workspace
    bland-forge history
    python -m blandforge.benchmark --workspace workspace/benchmark

If Blender isn't on PATH, set BLENDER_BIN to its executable. macOS default app path is discovered automatically. Use --blender to override. The build command exits nonzero on failure.

### Text-only analysis

Each successful run exposes BLEND, FBX, GLB and (if enabled) hero/front/side/back/top PNGs with SHA-256 checksums. Inspect workspace/<run-id>/report.json and the attempt-specific geometry.json and blender.log. Run:

    bland-forge analyze workspace/<run-id>/attempt-1/hero.png

Replace the run ID and attempt with the report's actual artifact path. Optional semantic similarity: install '.[semantic]' and supply a trusted local OpenCLIP checkpoint to bland-forge semantic. No automatic weight download is intended. Numeric metrics are not proof of aesthetics.

### MCP (local stdio)

    export BLAND_FORGE_WORKSPACE="$PWD/workspace"
    codex mcp add bland-forge -- "$PWD/.venv/bin/bland-forge-mcp"

For Claude Code, use claude mcp add --scope user bland-forge -- "$PWD/.venv/bin/bland-forge-mcp". Configure the same environment for the client process, or use its MCP env settings. The existing interactive Blender MCP can coexist; this server does not need port 9876.

## Agent skills

See AGENTS.md, SOUL.md, and skills/. Copy/link selected skill directories to the actual client's skill location per its documentation. Do not overwrite existing skills. These are custom skills, not third-party package installs.

## Architecture and verification

- docs/ARCHITECTURE.md: data flow, assumptions, constraints.
- docs/ROBLOX.md: manual import and gameplay acceptance.
- python -m pytest -q: unit tests including mocked runtime failures; not a Blender smoke test.
- python -m blandforge.benchmark: real headless Blender test of all seven archetypes, no preview by default.
- python -m blandforge.benchmark --preview: additionally renders all five views per asset.

Supported categories: building, vehicle, tree, animal, furniture, prop, accessory. Supported styles: stylized, lowpoly. The supplied examples target a courier game. No arbitrary code execution endpoint, automatic Roblox publishing, or paid service.

## Custom composition

Use the optional components array (see examples/custom_tower.json) to override the built-in archetype. An agent can compose up to 128 named box, sphere, cylinder or cone parts with explicit centers or normalized parent/child anchors. The final assembly is scaled into the requested dimensions. Parent references must point to earlier components; anchor placement requires unrotated parent/child. No arbitrary Python is accepted through MCP. This is a flexible primitive assembly DSL, not a freeform sculpting engine.

## Organic V0.2

For soft characters, plush backpacks, curved accessories, and other organic assets, use the organic DSL instead of arranging many separate primitives. See [docs/ORGANIC.md](docs/ORGANIC.md) for constraints and examples. The native Blender stage imports the host GLB, unwraps per object, validates topology and adds fabric material to the BLEND after portable exports. Optional view-specific visibility gates check important features. Use inspect_design_quality to read evidence, not a fabricated aesthetic score.

## V0.3 character quality path

See [character modeling and quality contract](docs/CHARACTER_V03.md). Use organic version 2 for carved cavities, axial cloth profiles, paint fields and sampled full circumference wraps. Before build, inspect the design preflight. A technical pass is not artistic approval. Run the exact rejected V0.2 payload regression and the new character fixture. The new character is an experimental stylized prototype.

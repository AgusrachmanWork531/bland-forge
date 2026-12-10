# Roblox acceptance checklist

The pipeline exports static meshes only, not layered clothing or skinned avatars.

- Confirm scale, orientation, pivot and dimensions in Studio 3D Importer.
- Inspect imported meshes, materials, normals, UVs and textures. Exported material appearance may differ from Blender.
- Validate current Roblox mesh and asset-type restrictions independently; the chosen triangle budget is project-specific, not a platform certification.
- Set collision fidelity and test physics/gameplay. Intentional overlapping parts can be acceptable; inspect performance on a low-end target device.
- Test lighting and silhouettes in the actual game camera at mobile resolution.
- Approve asset and publishing manually; no Roblox credentials are requested by this tool.

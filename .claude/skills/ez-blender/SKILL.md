---
name: ez-blender
description: Send or update Blender props, skinned meshes, skeletons and animation clips in ezEngine, trace a mesh to its .blend source, sync layouts, export collections or generate a collider prefab or place the result using ezBlender Bridge. Use for Blender to ezEditor transfers and troubleshooting linked assets.
---

# Blender to ezEngine

Read the [bridge setup](../../../Utilities/ezBlenderBridge/README.md) for installation, port overrides and tests. Use [ez-mcp](../ez-mcp/SKILL.md) for launching the editor, opening documents, checking layers, undo and render verification.

1. Call `ez_bridge_status`. Check the project path, enabled Blender add-on, saved file and selection against the request. For editor-only operations Blender can be offline. Use the editor MCP port, never the engine process port.
2. For new props call `ez_export_selection` with a project-relative folder, e.g. `Assets/Blender/Props`. Each selected local mesh becomes a separate asset with its own origin. For a rig, select the weighted mesh with a visible local armature at unit scale 1. Verify the skeleton and every expected clip in `related`. Use the animated mesh GUID to update the set. Save the .blend after sending to persist object IDs when authorized, otherwise remind the user.
3. For an existing mesh call `ez_find_source(asset)` and resolve the returned blend path relative to the project root. With that file open use `ez_update_asset(asset)` by mesh GUID, even after an object rename. Avoid reimporting or deleting the mesh. Geometry updates retain editor materials and extracted images. Report shader or texture edits that still need reconciliation.
4. Inspect `error`, `assets` and each item's warnings. A stopped batch can have successful earlier items. On timeout inspect asset state before retrying. Do not overwrite a conflict or alter someone else's source IDs.
5. Use `ez_validate_asset` with the returned GUID. Check transform state, dependencies, bounds and diagnostics. Allow the curator time to refresh. For visual checks request `asset_thumbnail` through editor MCP and inspect the image when up to date.
6. When requested, use `ez_create_prefab` with a supported physics mode such as `StaticBox`. Reuse existing prefabs. Check fitted collision after geometry changes. Use `ez_place_asset` with the mesh or prefab GUID, open active document and world XYZ in metres. Verify added objects and leave the scene unsaved unless saving was requested.

For a collection snapshot use `ez_export_collection` with a fresh .ezPrefab path. Check the editable children under the single root. For simplified meshes run `ez_create_lods` before creating their prefab. For custom collision send a separate proxy mesh and call `ez_create_collider` on its GUID.

For a linked layout use `ez_sync_layout(document, direction)` on selected unparented static props. First push creates matching scene roots, so skip a separate placement call. Pull applies editor transforms to Blender. Stop on destination conflicts and preserve both versions. Check returned object GUIDs on repeated pushes and remember both documents need saving.

Report asset paths, GUIDs, placement changes and outstanding warnings. If the bridge MCP server is unavailable, the Blender sidebar uses the same transfer code. Do not claim a live transfer based only on a GLB export.

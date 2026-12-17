# ezBlender Bridge

Send props, skinned meshes and actions to a running ezEditor from the 3D View or an MCP client. Tested with Blender 5.3.1, Blender Lab MCP 1.0.3 and this checkout's Linux debug editor. The editor already provides the required MCP plugin.

## Install and connect

1. Use the [packaged extension](ez_blender_bridge-2.0.0.zip) or rebuild it from this directory with `python3 build.py` with Blender 5.3 on PATH, or set `BLENDER` to its executable path. In Blender Preferences, use **Install from Disk** to install the generated `ez_blender_bridge-2.0.0.zip`. Enable **ezBlender Bridge** and **Allow Online Access** for the local editor connection.
2. Launch ezEditor with a project and the MCP server enabled. From the repository root on Linux, for example

   ```sh
   Output/Bin/LinuxNinjaGccDebug64/ezEditor -project "/absolute/path/to/project" -unattended -editor-mcpport 7399
   ```

   Reserve the following port for the engine process. If Linux reports a Vulkan surface failure under Wayland, try `QT_QPA_PLATFORM=xcb`. The smoke test here also used `VK_DRIVER_FILES=/usr/share/vulkan/icd.d/lvp_icd.json` for Mesa software rendering.
3. Save your .blend, select local static meshes in Object Mode, then open **3D View → N → ezEngine → Connect / Refresh**. Confirm the displayed project. Use **Send to ezEngine** and save the .blend again to retain its object links.
4. Use **Update Linked Assets** after editing or renaming a mesh. This uses the last linked destination and skips prefab creation and placement. Send with a new folder or name creates a separate asset.

The sidebar works without the Blender Lab server. For optional placement, enter the path of an already open active scene such as `MyProject/Scenes/Main.ezScene`. Static meshes are linked at their Blender transforms. Prefab and rig drops use the origin. Enable **Create prefab** to generate a sibling prefab with the selected collision mode. Existing prefabs are protected against overwrite. Save scene edits explicitly.

## Rigs and actions

Select a weighted mesh with an Armature modifier. Its visible local rig is included automatically. Use metre units with unit scale 1 and author the rig at the intended origin. Each selected skinned mesh produces its own animated mesh and skeleton. The glTF Actions exporter includes active and stashed actions. Use simple unique names such as `Walk` or `Idle Loop`. The editor replaces spaces with hyphens for clip filenames.

The result's `related` map contains the skeleton and each exported clip. Update by the animated mesh GUID to retain those document identities. Adding clips is supported. Removing or renaming an imported clip requires restoring the name or using a new destination. Configure runtime animation playback in ezEngine.

## Layout, collections and collision

- **Push Layout** places selected, previously exported static meshes into the specified open scene, then updates the same game objects on later pushes. **Pull Layout** copies their translation, rotation and scale back. Save both files to persist links. Update v1 assets once to record their export basis. After linking, update mesh geometry with **Update Linked Assets** and sync object transforms separately.
- Only unparented local static meshes without constraints or animation and their linked scene roots participate. Use the default ezEngine import axes. Zero scales, shear, missing placements and unsynced changes at the destination stop sync. Undo conflicting edits on one side before retrying. No implicit scene deletion, hierarchy mirroring or background synchronization occurs.
- For an editable snapshot, enter a new path such as `Prefabs/Workshop.ezPrefab` and use **Export Active Collection**. Static mesh members from the active collection and nested collections become children of one prefab root with their world layouts preserved. Existing prefabs are never replaced.
- Choose 1–4 LODs before creating a mesh prefab. Existing simplification settings are retained. For a custom collider, export the proxy as its own static mesh, call `ez_create_collider` and assign the returned collision GUID to the actor. This requires Jolt.

## MCP integration

Enable Blender Lab's **MCP** extension and start its service on localhost port 9876. It accepts Python execution, so use it only with trusted local clients. The bridge exposes eleven named tools. Its stdio server uses Python 3.11+ and uv to resolve its MCP dependency. Example Codex configuration

```toml
[mcp_servers.ez_blender]
command = "uv"
args = ["run", "/absolute/path/to/ezEngine/Utilities/ezBlenderBridge/server.py"]
env = { EZ_EDITOR_PORT = "7399", EZ_BLENDER_PORT = "9876" }
```

| Tool | Arguments and behavior |
| --- | --- |
| `ez_bridge_status` | Check project, file, selection and extension availability |
| `ez_export_selection` | Optional `folder` relative to the writable project root, default `Assets/Blender/Props` |
| `ez_sync_layout` | Open `document` and `direction` of `push` or `pull` |
| `ez_export_collection` | New project-relative `prefab` path and optional mesh `folder` |
| `ez_create_lods` | Mesh `asset` and `count` from 1 to 4 |
| `ez_create_collider` | Static mesh `asset` and optional boolean `convex` |
| `ez_update_asset` | Mesh `asset` path or GUID, with the linked .blend open |
| `ez_find_source` | Mesh `asset` → source file relative to project, object ID, name, settings and GLB hash |
| `ez_validate_asset` | `asset` → editor state, dependencies, diagnostics and available geometry info |
| `ez_create_prefab` | Mesh `asset`, optional `physics` such as `StaticBox` or `DynamicConvexHull` |
| `ez_place_asset` | `asset`, open `document` and optional `position` as world XYZ in metres |

Use editor paths returned by the tools (including the data directory name) or GUIDs. Example prompt

> Send my selected crate to Assets/Props. Check its dimensions, make a StaticBox prefab and place it at [2, 0, 1] in MyProject/Scenes/Main.ezScene. Leave the scene unsaved.

## Asset ownership and recovery

- Each object gets a folder with a GLB, an ezMeshAsset and an ezbridge.json link. Keep the link and source in version control alongside generated editor documents. The source .blend stays where it was saved.
- For static assets, evaluated modifiers, scene unit scale, world rotation and scale are baked into geometry around the object origin. World translation and hierarchy are omitted. Blender glTF and ezEngine convert axes. In the test fixture Blender dimensions (1, 2, 3) became ezEngine dimensions (2, 1, 3).
- Use glTF-compatible Principled materials and image textures. Bake procedural nodes first. Updates transform the existing mesh, retaining editor material assignments and extracted images. Refresh changed shaders and images separately. Changed material slot names or order require a new destination or restoring the old slots. Recheck fitted colliders after resizing.
- Duplicating a linked object also copies its custom properties. Clear `ez_id`, `ez_asset` and `ez_layout` on the new copy before sending. Moving the .blend or editing the GLB externally can invalidate the link. Resolve the conflict or use a new destination.
- Transfers are synchronous. A failed batch returns completed `assets` and an `error`. A failed prefab or placement can leave an imported mesh. Check editor state before retrying. If import stopped after staging the GLB and link, retry Send from the same object. Never delete an existing mesh to force a refresh.
- For transform failures inspect `ez_validate_asset` and editor logs. The curator may briefly report NeedsTransform or NeedsThumbnail after successful transformation. If the engine process crashed, restart the editor before creating prefabs.

## Checks

Run `python3 -m unittest discover -s tests` for isolated tests. To exercise Blender operators, textures, GUID preservation, a collider and placement, start a **disposable** project with an open scene and run from this directory

```sh
EZ_EDITOR_PORT=7399 EZ_TEST_PROJECT=/tmp/BridgeTest EZ_TEST_SCENE=BridgeTest/Scenes/Main.ezScene \
  blender -b --factory-startup --online-mode --python-exit-code 1 --python tests/blender_smoke.py
```

Run the same command with `tests/rig_smoke.py` and `tests/layout_smoke.py` to test two actions, skeleton updates, LODs, collision, conflict detection and editable prefabs. The layout test requires EZ_TEST_SCENE. For the static test omit EZ_TEST_SCENE to skip placement. This writes test assets in the disposable project and deletes the temporary .blend on exit. The repository [agent skill](../../.claude/skills/ez-blender/SKILL.md) covers interactive verification.

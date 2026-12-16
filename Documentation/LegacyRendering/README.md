# Legacy rendering on Linux

This branch starts at ezEngine dev commit `022dca080120dece6a4c603589280d17b047ecfd`. Its [sample](../../Data/Samples/LegacyRendering/README.md) explores a late UE3-style lighting workflow with original geometry, surfaces and scenes. Standard materials retain their existing PBR shader.

![ezEditor running the coolant gallery](Images/Editor.png)

## Build and run

Use the repository root for all commands. The verified build used Linux GCC, Ninja, Qt 6.10.2, XWayland, the Vulkan 1.4.350.1 SDK and the NVIDIA 595.112.07 driver. Set up the Vulkan SDK environment first. The docking library uses the public Qt 6 X11 interface.

```bash
git submodule update --init --recursive
cmake -S . -B Workspace/linux-gcc-debug -G Ninja -DCMAKE_BUILD_TYPE=Debug -DEZ_BUILD_VULKAN=ON -DEZ_ENABLE_QT_SUPPORT=ON
cmake --build Workspace/linux-gcc-debug -j 12 --target ezEditor ezPlayer ezShaderCompiler EditorTest RendererTest
Utilities/LegacyRendering/launch.sh
```

The launcher selects Vulkan, enables the debug device, uses Qt's xcb backend and opens the project with MCP enabled. Override `EZ_BIN` if the binaries are outside `Output/Bin/LinuxNinjaGccDebug64`. The first launch may take longer while the asset curator prepares base assets. For a clean checkout, transform both scenes in the Asset Browser before playing. An MCP client can also use `asset_transform` on each scene path.

For a normal editor session without MCP, omit both port arguments when starting ezEditor directly. The editor plugin and game plugin listen on loopback only. Use a trusted local machine. These tools can change documents, operate gameplay and build project code. Keep the endpoints off public networks.

## Authoring materials

Use **Shader Mode → File** and select [LegacyMaterial.ezShader](../../Data/Base/Shaders/Materials/LegacyMaterial.ezShader). Choose a **LEGACY_MODEL** permutation. The material uses linear lighting and the existing HDR pipeline.

- **Phong** combines Lambert diffuse with a reflection-vector highlight. PhongExponent ranges from 1 to 512. Gloss red multiplies the exponent with a minimum of 1. Specular color, intensity and the RGB specular map control highlight strength.
- **Oren–Nayar** uses the qualitative rough diffuse model with DiffuseRoughness mapped to 0–90 degrees. At zero roughness the diffuse response is Lambert. Set SpecularIntensity to zero for chalk or leave it enabled for a coated rough surface.
- **Gouraud** looks up the light cluster at each transformed vertex and interpolates separate diffuse and specular terms. It samples gloss at mip zero and ignores normal maps. Small lights, shadow boundaries and highlights can disappear between vertices. Increase mesh detail when needed.
- Enable the corresponding **Use…Texture** switch for each texture. Diffuse alpha controls masking with **BLEND_MODE_MASKED** and MaskThreshold. **TWO_SIDED** enables back faces. Pixel lighting supports tangent-space normals and NormalStrength.
- AmbientIntensity scales sky irradiance, ReflectionIntensity scales indirect specular, and EmissiveIntensity multiplies EmissiveColor. Simplified rendering uses the engine's ambient-only lighting fallback.

The gallery uses a fixed camera, cool overhead spots, orange local lights, a directional light, sky illumination, a reflection probe, height fog, a textured deck and emissive strips. The standard main pipeline supplies occlusion, bloom, vignette and tonemapping. Color comes from the lighting and materials with neutral pipeline grading. There is no custom LUT or baked lightmap pass.

## Matched captures

Each frame replaces the eight upper-row material assignments in the running lab, preserving the bottom row and camera. The editor document stays unchanged.

| PBR | Gouraud |
|---|---|
| ![PBR](Images/PBR.png) | ![Gouraud](Images/Gouraud.png) |
| **Oren–Nayar** | **Phong** |
| ![Oren–Nayar](Images/Oren.png) | ![Phong](Images/Phong.png) |

[Full editor window](Images/Editor.png) · [GPU viewport](Images/Viewport.png) · [Gallery game camera](Images/Gallery.png) · [Mixed lab](Images/Lab.png)

## MCP and Codex

Merge the two entries from [codex.toml](../../Utilities/LegacyRendering/codex.toml) into your Codex configuration to use them persistently. The test client reads a temporary configuration and leaves user settings alone. Start the editor first. It serves `http://127.0.0.1:7399/mcp`. The engine process serves `http://127.0.0.1:7400/mcp`. If the engine is absent, open a scene and check `app_info.engineMcpUrl`. For parallel sessions, set `EZ_MCP_PORT` for the launcher and Python tests and adjust both Codex URLs.

| Host | Tool | Behavior |
|---|---|---|
| Editor | editor_screenshot | Composes the main Qt window with GPU readbacks of visible embedded views. Detached windows are separate. |
| Editor | render_capture | Takes an open document path or GUID in `document` and an optional zero-based `view`. Returns PNG path, width and height after readback. |
| Editor | material_inspect | Returns shader path in `objectType` and reflected property values for an open material. |
| Editor | material_update | Set one shader `property` and `value` on a `document` through the existing object transaction and type conversion system. Use `object_undo` with `action="undo"` to revert or `document_save` to persist. |
| Engine | renderer_info | Returns renderer, adapter, hardware status, VRAM, feature flags and raw Vulkan driver version. |
| Engine | shader_reload | Requests loaded shader permutations to reload and reports the request count. Rendering triggers asynchronous work. Query engine `log_read` with `severity="error"` afterward for failures. |
| Engine | render_compare | Pass 2–8 distinct material GUID strings as `materials`. Each must already occupy slot zero on a static mesh. Captures the Game window for each variant, then restores assignments. Pause animated scenes first. |

The comparison tool targets a running game world. It changes all matching static mesh components while collecting the images. Use a fixed camera and keep the world open. It does not change saved materials. Rendered files are local to the host. Clients on the same machine can read the returned paths.

### Example

```bash
curl -s http://127.0.0.1:7399/mcp -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"document_open","arguments":{"path":"LegacyRendering/Scenes/Lab.ezScene"}}}'
curl -s http://127.0.0.1:7400/mcp -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"renderer_info","arguments":{}}}'
```

### Capability audit

The verified editor advertised 63 tools and the game engine advertised 23. Codex discovered both sets through its app server. The following workflows ran on Linux.

- Created a blank project using `-createProject`, reopened it using `-project` and inspected it with `project_info`. MCP operates on the already open project.
- Created documents, a game object, a camera, a mesh component and a point light. Inspected reflected types, selection-independent scene trees and shader properties.
- Found assets, read dependencies, queried PNG importers, imported a temporary diffuse texture and transformed it. Created, saved and transformed the sample materials, textures and primitive meshes.
- Exercised single and four-view layouts, scene and preview close/reopen, simulation, play, pause, frame waits, shader reload and both screenshot paths. Read logs and CVars on live hosts.
- Verified material edits, undo, runtime material comparisons and restoration. Tool discovery alone does not verify every plugin action, export target or input device.

## Reproducing verification

Run the Python checks from the repository root. The capture tests require Pillow, an idle editor on the sample, a single perspective viewport in Lab, no modified documents and a closed Phong material. They exercise preview edits, undo, scene switching and gameplay, so use a dedicated editor session. The Codex check needs the Codex CLI on PATH and uses the ports in the example configuration.

```bash
python3 Utilities/LegacyRendering/shaders.py
timeout 35 python3 Utilities/LegacyRendering/check_codex.py
python3 Utilities/LegacyRendering/lifecycle.py
python3 Utilities/LegacyRendering/smoke.py
```

For native tests use the same SDK setup, close the editor and run the following commands.

```bash
bin=Output/Bin/LinuxNinjaGccDebug64
export QT_QPA_PLATFORM=xcb
export VK_LAYER_PATH="$VULKAN_SDK/share/vulkan/explicit_layer.d"
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
"$bin/RendererTest" -noGui -renderer Vulkan
"$bin/EditorTest" -noGui -renderer Vulkan -filter 'Material Document Tests'
"$bin/EditorTest" -noGui -renderer Vulkan -filter 'Scene Document Tests'
```

### Results on the RTX 3070 Ti

All 15 RendererTest groups passed. Three Vulkan warnings in the depth readback tests reported an unused fragment color output. There were no validation errors. All seven swapchain subtests passed, including the added frame participation checks. The editor passed three material and six scene document tests. The material tests use additional Linux/Vulkan reference images because the clear color and silhouette edges differed from the generic images. The original references and tolerance remain intact.

The editor survived two single-view to quad-view round trips, captures, simulation and document recreation. Testing Chambers also ran in play mode after transforming its missing runtime dependencies, including surfaces, scripts and the player prefab. The old window reference assertion did not recur. The validated Linux session used XWayland. Native Wayland, Windows, other drivers and physical undocking onto a second display were not tested.

The shader matrix covered all six render passes, both shading qualities, skinned and unskinned paths, and two material configurations. These used opaque single-sided rendering without MSAA and masked two-sided rendering with MSAA. Mono, regular winding and forward depth writes were fixed. The lit default material disabled parallax.

| Shader | Opaque | Masked | Total permutations |
|---|---:|---:|---:|
| Default lit | 0.850 s | 0.795 s | 48 |
| Legacy, all three models | 0.850 s | 1.092 s | 144 |

Compiler times include process startup and use an existing cache. The measurements below are wall-clock milliseconds per presented frame in the paused 1280 × 720 lab. Each variant had six settling frames and 30 measured frames before readback. Debug mode, validation and presentation pacing affect these numbers. They cannot distinguish sub-millisecond GPU shader costs.

| PBR | Gouraud | Oren–Nayar | Phong |
|---:|---:|---:|---:|
| 16.67 ms | 16.54 ms | 16.36 ms | 16.63 ms |

The automated image test measured a maximum per-channel RMS difference below 0.85 on an 8-bit scale against the five lab references, with a threshold of 6. It also checked scene restoration, visible changes to the material preview, rejection of an out-of-range exponent, coarse mesh lighting differences and the lower-row parameter studies. Shader compilation covers skinning and masking, while the included showcase uses static opaque meshes.

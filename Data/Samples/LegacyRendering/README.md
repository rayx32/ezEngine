# Legacy Rendering

Open this folder as an ezEditor project. Open **Scenes/Main** for the coolant gallery or **Scenes/Lab** for the material comparisons. Transform the scene and its dependencies before first use. Select **Play the Game** for the fixed 1280 × 720 camera. In a perspective editor view, Alt+0 jumps to that camera's position.

![Industrial gallery](../../../Documentation/LegacyRendering/Images/Gallery.png)

## Reading the lab

![Material study](../../../Documentation/LegacyRendering/Images/Lab.png)

| Row, left to right | First | Second | Third | Fourth |
|---|---|---|---|---|
| Smooth mesh | PBR | Gouraud | Oren–Nayar | Phong |
| Coarse mesh | PBR | Gouraud | Oren–Nayar | Phong |
| Parameter studies | Zero roughness | Rough diffuse | Broad highlight | Tight highlight |

Open a material in **Materials** to explore its shader properties. **Gouraud** evaluates the direct lights at vertices. Look for the broken-up highlights on the coarse row. In the gallery, **Deck**, **Concrete** and **Enamel** share the four authored maps in **Textures**.

See the [rendering and MCP guide](../../../Documentation/LegacyRendering/README.md) for build steps, tests and matched comparisons.

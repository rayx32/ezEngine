# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp>=1.9,<2"]
# ///
"""Run with uv run server.py. The Blender Lab MCP service is optional for editor-only tools."""

import json
import os
import socket
import sys
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP

sys.path.insert(0, str(Path(__file__).resolve().parent / "addon"))
from bridge import Editor, source

mcp = FastMCP("ezBlender Bridge")
editor = Editor(int(os.getenv("EZ_EDITOR_PORT", "7399")))
blender_port = int(os.getenv("EZ_BLENDER_PORT", "9876"))


def blender(options=None):
    # Blender Lab MCP 1.0.3 accepts one NUL-terminated JSON request per connection.
    code = "import bpy\n"
    if options is None:
        code += (
            "result = dict(enabled=hasattr(bpy.types.WindowManager, 'ez_transfer'), "
            "blend=bpy.data.filepath, selection=[o.name for o in bpy.context.selected_objects])"
        )
    else:
        code += f"result = bpy.types.WindowManager.ez_transfer(**{options!r})"
    request = json.dumps(
        {"type": "execute", "strict_json": True, "code": code}
    ).encode()
    with socket.create_connection(("127.0.0.1", blender_port), timeout=3) as conn:
        conn.settimeout(300 if options else 10)
        conn.sendall(request + b"\0")
        data = bytearray()
        while not data.endswith(b"\0"):
            part = conn.recv(65536)
            if not part:
                raise RuntimeError("Incomplete reply from Blender")
            data.extend(part)
    response = json.loads(data[:-1])
    if response["status"] != "ok":
        raise RuntimeError(response["message"])
    return response["result"]


@mcp.tool()
def ez_bridge_status() -> dict[str, object]:
    """Check both local services, active project, Blender extension and selection."""
    status = {}
    for key, query in [("editor", lambda: str(editor.project())), ("blender", blender)]:
        try:
            status[key] = query()
        except (RuntimeError, OSError, ValueError, KeyError) as exc:
            status[key] = {"error": str(exc)}
    return status


@mcp.tool()
def ez_export_selection(folder: str = "Assets/Blender/Props") -> dict[str, object]:
    """Send selected static or skinned meshes, skeletons and actions from a saved .blend. Inspect error and assets for partial completion."""
    return blender({"port": editor.port, "folder": folder})


@mcp.tool()
def ez_sync_layout(
    document: str, direction: Literal["push", "pull"]
) -> dict[str, object]:
    """Sync selected linked root props with an open scene. First push places them. Leaves both documents unsaved."""
    return blender({"port": editor.port, "document": document, "direction": direction})


@mcp.tool()
def ez_export_collection(
    prefab: str, folder: str = "Assets/Blender/Props"
) -> dict[str, object]:
    """Export the active Blender collection as a new project-relative .ezPrefab with editable static mesh children."""
    return blender({"port": editor.port, "folder": folder, "collection": prefab})


@mcp.tool()
def ez_create_collider(asset: str, convex: bool = False) -> dict[str, object]:
    """Transform a custom static bridge mesh into a Jolt triangle or convex collision asset."""
    return editor.collider(asset, convex)


@mcp.tool()
def ez_create_lods(asset: str, count: int = 2) -> dict[str, object]:
    """Generate one to four simplified LOD assets before creating a prefab. Retain existing LOD settings."""
    return editor.lods(asset, count)


@mcp.tool()
def ez_update_asset(asset: str) -> dict[str, object]:
    """Refresh a mesh by editor path or GUID using its linked object in the open .blend."""
    return blender({"port": editor.port, "asset": asset})


@mcp.tool()
def ez_find_source(asset: str) -> dict[str, object]:
    """Read mesh source metadata. Blend path is relative to the project directory."""
    return source(editor, asset)


@mcp.tool()
def ez_create_prefab(
    asset: str,
    physics: Literal[
        "None",
        "StaticBox",
        "DynamicBox",
        "StaticTriangleMesh",
        "StaticConvexHull",
        "DynamicConvexHull",
    ] = "None",
) -> dict[str, object]:
    """Create and transform a new sibling prefab for a mesh path or GUID."""
    return editor.prefab(asset, physics)


@mcp.tool()
def ez_place_asset(
    asset: str, document: str, position: tuple[float, float, float] = (0, 0, 0)
) -> dict[str, object]:
    """Drop an asset in an open active scene or layer at world XYZ. Leaves edits unsaved."""
    return editor.place(asset, document, position)


@mcp.tool()
def ez_validate_asset(asset: str) -> dict[str, object]:
    """Inspect asset state, dependencies, bounds and transform diagnostics without editing."""
    return editor.info(asset)


if __name__ == "__main__":
    mcp.run()

"""Run inside factory-startup Blender. Requires a disposable, open ezEditor project."""

import os
import sys
import tempfile
import uuid
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import addon

port = int(os.environ["EZ_EDITOR_PORT"])
editor = addon.Editor(port)
root = editor.project()
assert root == Path(os.environ["EZ_TEST_PROJECT"]).resolve()
assert not bpy.data.filepath
addon.register()
try:
    wm = bpy.context.window_manager
    wm.ez_port = port
    assert bpy.ops.ez_bridge.send(action="connect") == {"FINISHED"}
    obj = bpy.context.object
    obj.name = "BridgeTest_" + uuid.uuid4().hex[:8]
    obj.scale = (0.5, 1, 1.5)
    obj.location = (10, -20, 30)
    mat = obj.active_material
    texture = mat.node_tree.nodes.new("ShaderNodeTexImage")
    texture.image = bpy.data.images.new("TestImage", width=16, height=16)
    texture.image.generated_color = (1, 0.1, 0.5, 1)
    texture.image.pack()
    mat.node_tree.links.new(
        texture.outputs["Color"],
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"],
    )
    with tempfile.TemporaryDirectory() as tmp:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(tmp) / "test.blend"))
        assert bpy.ops.ez_bridge.send() == {"FINISHED"}
        mesh = root / obj["ez_asset"]
        info = editor.info(mesh)
        assert info["info"]["Center"] == {"x": 0, "y": 0, "z": 0}
        assert info["info"]["Extents"] == {"x": 1, "y": 0.5, "z": 1.5}
        assert list(mesh.parent.rglob("*.ezTextureAsset"))
        assert list(mesh.parent.rglob("*.ezMaterialAsset"))
        assert bpy.context.selected_objects == [obj] and bpy.context.object == obj
        obj.name += "_changed"
        obj.scale.z = 2.5
        bpy.context.view_layer.update()
        assert bpy.ops.ez_bridge.send(action="update") == {"FINISHED"}
        refreshed = editor.info(mesh)
        assert refreshed["guid"] == info["guid"]
        assert refreshed["packageDependencies"] == info["packageDependencies"]
        assert refreshed["info"]["Extents"]["z"] == 2.5
        prefab = editor.prefab(info["guid"], "StaticBox")
        if os.getenv("EZ_TEST_SCENE"):
            placed = editor.place(
                prefab["prefab"], os.environ["EZ_TEST_SCENE"], [1, 2, 3]
            )
            assert placed["changed"] and placed["addedObjects"]
        print("Bridge smoke test passed", mesh)
finally:
    addon.unregister()

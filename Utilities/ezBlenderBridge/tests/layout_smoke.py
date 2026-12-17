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
assert editor.project() == Path(os.environ["EZ_TEST_PROJECT"]).resolve()
doc = os.environ["EZ_TEST_SCENE"]
assert not bpy.data.filepath
obj = bpy.context.object
obj.name = "Layout_" + uuid.uuid4().hex[:8]
obj.location = (1, 2, 3)
bpy.context.view_layer.update()
with tempfile.TemporaryDirectory() as tmp:
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(tmp) / "layout.blend"))
    first = addon.transfer(port, lods=1)
    assert first.get("assets") and not first.get("error"), first

    assert first["assets"][0]["lods"]["lods"][0]["transform"]["succeeded"]
    assert editor.collider(first["assets"][0]["guid"])["succeeded"]

    def sync(direction):
        return addon.transfer(port, document=doc, direction=direction)["objects"][0][
            "guid"
        ]

    guid = sync("push")
    assert list(addon.layout.read(editor, doc, guid).translation) == [-2, -1, 3]
    obj.rotation_euler.z = 0.7
    obj.scale = (1, 2, 3)
    bpy.context.view_layer.update()
    assert sync("push") == guid
    editor.call(
        "object_modify",
        document=doc,
        object=guid,
        property="LocalPosition",
        value=[4, 5, 6],
    )
    try:
        sync("push")
        raise AssertionError("Conflict was missed")
    except ValueError as exc:
        assert "unsynced" in str(exc)
    assert sync("pull") == guid
    assert list(obj.location) == [-5, -4, 6] and abs(obj.rotation_euler.z - 0.7) < 1e-5
    assert abs(obj.scale.y - 2) < 1e-5
    print("Layout passed")
    bpy.ops.mesh.primitive_cube_add(location=(4, 5, 6))
    bpy.context.object.name = obj.name + "_other"
    result = addon.transfer(port, collection="Prefabs/" + obj.name + ".ezPrefab")
    assert result["prefab"]["succeeded"], result
    tree = editor.call("object_tree", document=result["prefab"]["guid"], depth=1)
    assert len(tree["objects"][0]["children"]) == 2, tree
    print("Collection passed")

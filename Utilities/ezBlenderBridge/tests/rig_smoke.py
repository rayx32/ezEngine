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
assert not bpy.data.filepath
obj = bpy.context.object
obj.name = "RigTest_" + uuid.uuid4().hex[:8]
bpy.ops.object.armature_add()
rig = bpy.context.object
obj.parent = rig
obj.modifiers.new("Skin", "ARMATURE").object = rig
bone = rig.pose.bones[0]
obj.vertex_groups.new(name=bone.name).add(list(range(8)), 1.0, "REPLACE")
for frame, z in [(1, 0), (12, 0.6), (24, 0)]:
    bone.rotation_mode = "XYZ"
    bone.rotation_euler.z = z
    bone.keyframe_insert("rotation_euler", frame=frame)
rig.animation_data.action.name = "Wave"
track = rig.animation_data.nla_tracks.new()
track.name = "Wave"
track.strips.new("Wave", 1, rig.animation_data.action)
rig.animation_data.action = rig.animation_data.action.copy()
rig.animation_data.action.name = "Idle Loop"
obj.select_set(True)
with tempfile.TemporaryDirectory() as tmp:
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(tmp) / "rig.blend"))
    first = addon.transfer(port)
    print(first)
    assert not first.get("error"), first
    asset = first["assets"][0]
    assert "clip:Wave" in asset["related"]
    update = addon.transfer(port, asset=asset["guid"])
    assert not update.get("error"), update
    for key in ("skeleton", "clip:Wave", "clip:Idle Loop"):
        assert (
            update["assets"][0]["related"][key]["guid"] == asset["related"][key]["guid"]
        )
    print("Rig smoke test passed")

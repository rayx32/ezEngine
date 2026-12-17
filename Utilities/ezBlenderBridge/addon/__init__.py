"""ezBlender Bridge extension."""

import os
import uuid
from functools import partial
from pathlib import Path

import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty
from mathutils import Matrix

from . import layout
from .animation import write_rig
from .bridge import Editor, source
from .bridge.transfer import publish


def write_glb(obj, basis, path):
    ctx = bpy.context
    selected, active = list(ctx.selected_objects), ctx.view_layer.objects.active
    # Freeze evaluated geometry without changing the user's modifiers or parent.
    mesh = bpy.data.meshes.new_from_object(
        obj.evaluated_get(ctx.evaluated_depsgraph_get()),
        preserve_all_data_layers=True,
        depsgraph=ctx.evaluated_depsgraph_get(),
    )
    temp = bpy.data.objects.new(obj.name + "_export", mesh)
    try:
        if not mesh.polygons:
            raise ValueError(f"No faces on {obj.name}")
        ctx.scene.collection.objects.link(temp)
        for index, slot in enumerate(obj.material_slots):
            if index < len(temp.material_slots):
                temp.material_slots[index].material = slot.material
        mesh.transform(Matrix.Scale(ctx.scene.unit_settings.scale_length, 4) @ basis)
        if basis.to_3x3().determinant() < 0:
            mesh.flip_normals()
        for other in selected:
            other.select_set(False)
        temp.select_set(True)
        ctx.view_layer.objects.active = temp
        status = bpy.ops.export_scene.gltf(
            filepath=str(path),
            export_format="GLB",
            use_selection=True,
            export_animations=False,
            export_skins=False,
            export_yup=True,
            export_materials="EXPORT",
            check_existing=False,
        )
        if "FINISHED" not in status:
            raise RuntimeError(f"Blender export failed: {status}")
    finally:
        bpy.data.objects.remove(temp, do_unlink=True)
        bpy.data.meshes.remove(mesh)
        for other in selected:
            other.select_set(True)
        ctx.view_layer.objects.active = active


def transfer(
    port,
    folder="Assets/Blender/Props",
    asset="",
    update=False,
    prefab=False,
    document="",
    physics="None",
    direction="",
    collection="",
    lods=0,
):
    ctx = bpy.context
    if not bpy.app.online_access:
        raise RuntimeError("Enable Blender online access to contact the local editor")
    if not bpy.data.filepath or ctx.mode != "OBJECT":
        raise ValueError("Save the .blend and switch to Object Mode")
    editor = Editor(port)
    root = editor.project()
    blend = Path(bpy.data.filepath).resolve()
    objects = list(ctx.selected_objects)
    if direction:
        return layout.sync(editor, document, direction, objects)
    if collection:
        target = layout.inside(root, collection)
        if target.exists() or target.suffix != ".ezPrefab":
            raise ValueError("Choose a new project-relative .ezPrefab path")
        objects = [o for o in ctx.collection.all_objects if o.type == "MESH"]
        if any(o.find_armature() for o in objects):
            raise ValueError("Collection prefabs support static meshes only")
    if asset:
        link = source(editor, asset)
        objects = [o for o in ctx.scene.objects if o.get("ez_id") == link["id"]]
        if len(objects) != 1:
            raise ValueError("Open the linked .blend with its saved unique object ID")
        update = True
    rigs = {o.find_armature() for o in objects if o.type == "MESH"}
    objects = [o for o in objects if o not in rigs]
    if not objects or any(o.type != "MESH" or o.library for o in objects):
        raise ValueError("Select local meshes and optionally their armatures")
    results = []
    for obj in objects:
        try:
            rig = obj.find_armature()
            extension = ".ezAnimatedMeshAsset" if rig else ".ezMeshAsset"
            uid = obj.get("ez_id")
            if uid and sum(o.get("ez_id") == uid for o in bpy.data.objects) > 1:
                raise ValueError(
                    "Duplicated ez_id. Remove ez_id and ez_asset on the copy before sending."
                )
            if not uid:
                if update:
                    raise ValueError("No linked object ID. Send first.")
                uid = obj["ez_id"] = str(uuid.uuid4())
            target = Path(link["asset"] if asset else obj.get("ez_asset", ""))
            dest, name = (
                (target.parent.parent, target.stem) if update else (folder, obj.name)
            )
            if update and target.suffix != extension:
                raise ValueError("Send this object first")
            basis = obj.matrix_world.to_3x3().to_4x4()
            if not rig and obj.get("ez_layout") and target.suffix == extension:
                linked = source(editor, str(layout.inside(root, target)))
                basis = Matrix(linked["basis"])
            metadata = {
                "basis": [list(r) for r in basis],
                "id": uid,
                "armature": rig.name if rig else None,
                "object": obj.name,
                "blend": Path(os.path.relpath(blend, root)).as_posix(),
                "materials": [s.name for s in obj.material_slots],
                "settings": {
                    "format": "GLB",
                    "evaluated": not rig,
                    "unitScale": ctx.scene.unit_settings.scale_length,
                },
            }
            result = publish(
                editor,
                root,
                dest,
                name,
                metadata,
                partial(write_rig, obj) if rig else partial(write_glb, obj, basis),
                update,
            )
            asset_path = (
                Path(result["source"])
                .relative_to(root)
                .with_suffix(extension)
                .as_posix()
            )
            if obj.get("ez_asset") != asset_path:
                obj["ez_asset"] = asset_path
            results.append(result)
            guid = result["guid"]
            if lods:
                result["lods"] = editor.lods(guid, lods)
            if prefab:
                result["prefab"] = editor.prefab(guid, physics)
                guid = result["prefab"]["transform"]["guid"]
            if document:
                result["placement"] = (
                    editor.place(guid, document, [0, 0, 0])
                    if prefab or rig
                    else layout.sync(editor, document, "push", [obj])
                )
        except (RuntimeError, OSError, ValueError, KeyError, TypeError) as exc:
            return {"assets": results, "error": f"{obj.name}: {exc}", "stopped": True}
    if collection:
        return {
            "assets": results,
            "prefab": layout.collection_prefab(editor, collection, objects),
            "note": "Collection prefab saved. Save the .blend to persist source IDs.",
        }
    return {"assets": results, "note": "Save the .blend to persist source IDs"}


class EZ_OT_send(bpy.types.Operator):
    bl_idname = "ez_bridge.send"
    bl_label = "Send to ezEngine"
    action: StringProperty(default="send")

    def execute(self, context):
        wm = context.window_manager
        try:
            if not bpy.app.online_access:
                raise RuntimeError(
                    "Enable Blender online access to contact the local editor"
                )
            project = Editor(wm.ez_port).project()
            if self.action == "connect":
                wm.ez_project = str(project)
                return {"FINISHED"}
            if str(project) != wm.ez_project:
                raise ValueError("Project changed. Connect again.")
            if self.action in ("push", "pull"):
                result = transfer(
                    wm.ez_port, document=wm.ez_scene, direction=self.action
                )
                self.report(
                    {"INFO"},
                    f"Synced {len(result['objects'])} objects. Save both documents.",
                )
                return {"FINISHED"}
            update = self.action == "update"
            collection = self.action == "collection"
            if collection and not wm.ez_collection:
                raise ValueError("Specify the destination .ezPrefab path")
            result = transfer(
                wm.ez_port,
                wm.ez_folder,
                update=update,
                prefab=wm.ez_prefab and not update and not collection,
                lods=wm.ez_lods if not update else 0,
                collection=wm.ez_collection if collection else "",
                document=wm.ez_scene if not update and not collection else "",
                physics=wm.ez_physics,
            )
            if "error" in result:
                raise RuntimeError(result["error"])
            for item in result["assets"]:
                for warning in item["warnings"]:
                    self.report({"WARNING"}, warning)
            self.report(
                {"INFO"}, f"Transferred {len(result['assets'])}. {result['note']}"
            )
            return {"FINISHED"}
        except (RuntimeError, OSError, ValueError, KeyError, TypeError) as exc:
            if self.action == "connect":
                wm.ez_project = ""
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}


class EZ_PT_bridge(bpy.types.Panel):
    bl_label = "ezEngine"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "ezEngine"

    def draw(self, context):
        layout, wm = self.layout, context.window_manager
        layout.prop(wm, "ez_port")
        layout.operator("ez_bridge.send", text="Connect / Refresh").action = "connect"
        if wm.ez_project:
            layout.label(text=wm.ez_project)
            layout.prop(wm, "ez_folder")
            layout.prop(wm, "ez_lods")
            layout.prop(wm, "ez_prefab")
            if wm.ez_prefab:
                layout.prop(wm, "ez_physics")
            layout.prop(wm, "ez_scene")
            layout.operator("ez_bridge.send")
            layout.operator(
                "ez_bridge.send", text="Update Linked Assets"
            ).action = "update"
            layout.separator()
            row = layout.row()
            row.operator("ez_bridge.send", text="Push Layout").action = "push"
            row.operator("ez_bridge.send", text="Pull Layout").action = "pull"
            layout.prop(wm, "ez_collection")
            layout.operator(
                "ez_bridge.send", text="Export Active Collection"
            ).action = "collection"


classes = (EZ_OT_send, EZ_PT_bridge)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    wm = bpy.types.WindowManager
    wm.ez_collection = StringProperty(name="New prefab path")
    wm.ez_lods = IntProperty(name="LOD count", min=0, max=4, default=0)
    wm.ez_port = IntProperty(name="Editor port", default=7399, min=1, max=65535)
    wm.ez_project = StringProperty()
    wm.ez_folder = StringProperty(name="Folder", default="Assets/Blender/Props")
    wm.ez_prefab = BoolProperty(name="Create prefab")
    wm.ez_physics = EnumProperty(
        name="Collision",
        items=[
            (mode, mode, "")
            for mode in (
                "None",
                "StaticBox",
                "DynamicBox",
                "StaticTriangleMesh",
                "StaticConvexHull",
                "DynamicConvexHull",
            )
        ],
    )
    wm.ez_scene = StringProperty(name="Open scene (optional)")
    wm.ez_transfer = staticmethod(transfer)


def unregister():
    for prop in (
        "ez_transfer",
        "ez_collection",
        "ez_lods",
        "ez_port",
        "ez_project",
        "ez_folder",
        "ez_prefab",
        "ez_physics",
        "ez_scene",
    ):
        delattr(bpy.types.WindowManager, prop)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

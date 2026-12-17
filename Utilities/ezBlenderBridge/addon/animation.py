"""Skinned glTF export with Blender actions, leaving the rig and pose intact."""

import bpy


def write_rig(obj, path):
    ctx = bpy.context
    rig = obj.find_armature()
    if rig.library or not rig.visible_get() or not obj.visible_get():
        raise ValueError("Show the local armature and skinned mesh before export")
    if ctx.scene.unit_settings.scale_length != 1:
        raise ValueError("Rig export requires Blender unit scale 1 metre")
    selected, active = list(ctx.selected_objects), ctx.view_layer.objects.active
    frame, sub = ctx.scene.frame_current, ctx.scene.frame_subframe
    try:
        for other in selected:
            other.select_set(False)
        rig.select_set(True)
        obj.select_set(True)
        ctx.view_layer.objects.active = rig
        status = bpy.ops.export_scene.gltf(
            filepath=str(path),
            export_format="GLB",
            use_selection=True,
            export_skins=True,
            export_animations=True,
            export_animation_mode="ACTIONS",
            export_force_sampling=True,
            export_yup=True,
            check_existing=False,
        )
        if "FINISHED" not in status:
            raise RuntimeError(f"Rig export failed: {status}")
    finally:
        ctx.scene.frame_set(frame, subframe=sub)
        rig.select_set(False)
        obj.select_set(False)
        for other in selected:
            other.select_set(True)
        ctx.view_layer.objects.active = active

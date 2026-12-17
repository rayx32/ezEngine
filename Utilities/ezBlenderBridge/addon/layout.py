"""Explicit scene sync. Store separate object bindings for each document GUID."""

import json
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

from .bridge import inside, source

# Blender glTF Y-up followed by ezEngine's default mesh import basis.
AXES = Matrix(((0, -1, 0, 0), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))


def close(a, b):
    return all(
        abs(x - y) < 1e-5
        for row, other in zip(a, b, strict=True)
        for x, y in zip(row, other, strict=True)
    )


def decompose(matrix):
    pos, rot, scale = matrix.decompose()
    if min(map(abs, scale)) < 1e-6 or not close(
        matrix, Matrix.LocRotScale(pos, rot, scale)
    ):
        raise ValueError("Cannot sync zero scale or shear")
    return pos, rot, scale


def encode(world, basis, unit):
    matrix = world @ basis.inverted()
    matrix.translation *= unit
    return AXES @ matrix @ AXES


def decode(matrix, basis, unit):
    world = AXES @ matrix @ AXES
    world.translation /= unit
    return world @ basis


def read(editor, doc, guid):
    result = editor.call("object_properties", document=doc, object=guid)
    props = {p["name"]: p.get("value") for p in result["properties"]}

    def vector(name, keys="xyz"):
        return [props[name][key] for key in keys]

    return Matrix.LocRotScale(
        Vector(vector("LocalPosition")),
        Quaternion(vector("LocalRotation", "wxyz")),
        Vector(vector("LocalScaling")) * props["LocalUniformScaling"],
    )


def write(editor, doc, guid, matrix, name=None):
    pos, rot, scale = decompose(matrix)
    values = {
        "LocalPosition": list(pos),
        "LocalRotation": [rot.x, rot.y, rot.z, rot.w],
        "LocalScaling": list(scale),
        "LocalUniformScaling": 1.0,
    }
    if name:
        values["Name"] = name
    for prop, value in values.items():
        editor.call(
            "object_modify", document=doc, object=guid, property=prop, value=value
        )


def sync(editor, document, direction, objects):
    if direction not in ("push", "pull") or not objects or not document:
        raise ValueError(
            "Select linked meshes and specify an open document and push or pull"
        )
    root = editor.project()
    doc = editor.info(document)["guid"]
    roots = {
        item["guid"]
        for item in editor.call("object_tree", document=doc, depth=0)["objects"]
    }
    unit = bpy.context.scene.unit_settings.scale_length
    jobs = []
    for obj in objects:
        if (
            obj.type != "MESH"
            or obj.find_armature()
            or not obj.get("ez_asset")
            or obj.library
        ):
            raise ValueError(f"Send {obj.name} as a local static mesh first")
        if obj.parent or obj.constraints or obj.animation_data:
            raise ValueError(
                "Use unparented, unconstrained objects without animation for layout sync"
            )
        if sum(x.get("ez_id") == obj.get("ez_id") for x in bpy.data.objects) != 1:
            raise ValueError("Duplicate object ID. Send the copy separately.")
        data = source(editor, str(inside(root, obj["ez_asset"])))
        if (
            data["id"] != obj["ez_id"]
            or (root / data["blend"]).resolve() != Path(bpy.data.filepath).resolve()
        ):
            raise ValueError("Object source link mismatch")
        if "basis" not in data or data["settings"]["unitScale"] != unit:
            raise ValueError(
                "Update this mesh first to record the current unit scale and basis"
            )
        basis = Matrix(data["basis"])
        links = json.loads(obj.get("ez_layout", "{}"))
        link = links.get(doc)
        if link and (link["guid"] not in roots or link["asset"] != data["guid"]):
            raise ValueError(
                f"{obj.name}: linked root missing, reparented, or asset changed"
            )
        local = encode(obj.matrix_world, basis, unit)
        decompose(local)
        if link:
            remote = read(editor, doc, link["guid"])
            old = Matrix(link["matrix"])
            if not close(local, remote) and not close(
                remote if direction == "push" else local, old
            ):
                raise ValueError(
                    f"{obj.name}: destination has unsynced edits. Resolve before overwriting."
                )
        elif direction == "pull":
            raise ValueError(f"No placement for {obj.name}. Push first.")
        if direction == "pull":
            local = remote
            decompose(decode(local, basis, unit))
        jobs.append((obj, links, link, data["guid"], local, basis))
    changed = []
    for obj, links, link, asset, matrix, basis in jobs:
        if not link:
            added = editor.place(asset, doc, list(matrix.translation))["addedObjects"]
            link = {"guid": added[0]["guid"], "asset": asset}
            links[doc] = link
            link["matrix"] = [list(r) for r in read(editor, doc, link["guid"])]
            obj["ez_layout"] = json.dumps(links)
        if direction == "push":
            write(editor, doc, link["guid"], matrix, obj.name)
        else:
            obj.matrix_world = decode(matrix, basis, unit)
        link["matrix"] = [list(r) for r in matrix]
        obj["ez_layout"] = json.dumps(links)
        changed.append({"object": obj.name, "guid": link["guid"]})
    bpy.context.view_layer.update()
    return {"direction": direction, "objects": changed, "document": doc, "saved": False}


def collection_prefab(editor, path, objects):
    root = editor.project()
    target = inside(root, path)
    if target.suffix != ".ezPrefab" or target.exists():
        raise ValueError("Choose a new project-relative .ezPrefab path")
    if not objects:
        raise ValueError("No meshes in this collection")
    target.parent.mkdir(parents=True, exist_ok=True)
    doc = editor.call("document_create", path=str(target), type="Prefab")["guid"]
    parent = next(
        item["guid"]
        for item in editor.call("object_tree", document=doc, depth=0)["objects"]
        if item["type"] == "ezGameObject"
    )
    write(editor, doc, parent, Matrix.Identity(4), target.stem)
    for obj in objects:
        data = source(editor, str(inside(root, obj["ez_asset"])))
        matrix = encode(
            obj.matrix_world, Matrix(data["basis"]), data["settings"]["unitScale"]
        )
        result = editor.call(
            "object_drop_asset", document=doc, asset=data["guid"], parent=parent
        )
        write(editor, doc, result["addedObjects"][0]["guid"], matrix, obj.name)
    editor.call("document_save", document=doc)
    return editor.transform(doc)

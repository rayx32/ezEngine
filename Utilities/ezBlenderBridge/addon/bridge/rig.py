import json
import re
import struct

from . import inside


def describe(path):
    with path.open("rb") as stream:
        magic, version, _, size, kind = struct.unpack("<4sIII4s", stream.read(20))
        if (magic, version, kind) != (b"glTF", 2, b"JSON"):
            raise ValueError("Expected a GLB 2.0 file")
        gltf = json.loads(stream.read(size))
    if not gltf.get("skins") or not any("skin" in node for node in gltf["nodes"]):
        raise ValueError("No skin exported. Check armature modifier and vertex weights")
    names = [a.get("name", "") for a in gltf.get("animations", [])]
    if any(not re.fullmatch(r"[\w .-]+", name) for name in names):
        raise ValueError(
            "Give actions simple names with letters, numbers, spaces, dots or hyphens"
        )
    if len({name.replace(" ", "-").casefold() for name in names}) != len(names):
        raise ValueError("Animation names collide after normalization")
    return names


def documents(root, mesh, actions):
    paths = {"skeleton": mesh.with_suffix(".ezSkeletonAsset")}
    for name in actions:
        paths["clip:" + name] = mesh.with_name(
            mesh.stem + "_" + name.replace(" ", "-") + ".ezAnimationClipAsset"
        )
    return {key: inside(root, path.relative_to(root)) for key, path in paths.items()}


def import_rig(editor, glb, paths, data, save):
    if len(paths) > 1:
        editor.call("asset_import", file=str(glb), mode="AnimationClipImport_All")
    results = {}
    for key, path in paths.items():
        info = editor.info(path, wait=True)
        if data["related"].get(key, info["guid"]) != info["guid"]:
            raise ValueError(f"Linked asset changed: {path}")
        data["related"][key] = info["guid"]
        save()
        results[key] = editor.transform(info["guid"])
    return results

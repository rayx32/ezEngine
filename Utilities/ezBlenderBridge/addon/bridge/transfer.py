"""Publish GLB files without replacing editor-owned documents."""

import hashlib
import json
import re
import tempfile
from pathlib import Path

from . import inside, rig


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def publish(editor, root, folder, name, metadata, export, update=False):
    stem = re.sub(r"[^\w.-]", "_", name).strip(".")
    if not stem:
        raise ValueError("Missing asset name")
    relative = Path(folder) / stem / stem
    animated = bool(metadata.get("armature"))
    extension = ".ezAnimatedMeshAsset" if animated else ".ezMeshAsset"
    mode = "AnimatedMeshImport" if animated else "MeshImport"
    glb, mesh, link = [
        inside(root, str(relative) + ext)
        for ext in (".glb", extension, ".ezbridge.json")
    ]
    previous = None
    warnings = []
    if link.exists():
        previous = json.loads(link.read_text(encoding="utf8"))
        if (previous["id"], previous["blend"]) != (metadata["id"], metadata["blend"]):
            raise ValueError(f"Another source owns {glb}")
        if previous["asset"] != mesh.relative_to(root).as_posix():
            raise ValueError("Mesh type or destination changed. Use a new destination.")
        if previous["hash"] != digest(glb):
            raise ValueError(f"GLB modified outside bridge: {glb}")
        if previous.get("guid"):
            info = editor.info(mesh)
            if info["guid"] != previous["guid"] or glb.relative_to(
                root
            ).as_posix() not in info.get("transformDependencies", []):
                raise ValueError(f"Asset identity or mesh source changed: {mesh}")
        if previous["materials"] != metadata["materials"]:
            raise ValueError(
                "Material slots changed. Reconcile in ezEditor or send as a new asset."
            )
    elif update or mesh.exists() or glb.exists():
        raise ValueError(f"No matching source link for {mesh}")
    glb.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=glb.parent) as tmp:
        stage = Path(tmp) / glb.name
        export(stage)
        if animated:
            metadata["actions"] = rig.describe(stage)
            paths = rig.documents(root, mesh, metadata["actions"])
            related = metadata["related"] = (
                previous.get("related", {}) if previous else {}
            )
            if set(related) - set(paths):
                raise ValueError(
                    "Removed or renamed clips. Restore them or send to a new folder."
                )
            for key, path in paths.items():
                if key in related:
                    if editor.info(path)["guid"] != related[key]:
                        raise ValueError(f"Linked asset changed: {path}")
                elif path.exists() and (
                    not previous
                    or key.startswith("clip:")
                    and key[5:] not in previous.get("actions", [])
                ):
                    raise ValueError(f"Unlinked rig document: {path}")
        checksum = digest(stage)
        if previous and previous["hash"] != checksum and metadata["materials"]:
            warnings.append(
                "Existing ezMaterials and extracted textures retained. Review any shader or image changes."
            )
        if editor.project() != root:
            raise RuntimeError("Active project changed")
        data = dict(
            metadata,
            hash=checksum,
            asset=mesh.relative_to(root).as_posix(),
            guid=previous.get("guid") if previous else None,
        )

        def save():
            pending = Path(tmp) / "metadata.tmp"
            pending.write_text(json.dumps(data, indent=2), encoding="utf8")
            pending.replace(link)

        if not previous or previous["hash"] != checksum:
            stage.replace(glb)
        save()  # Keep a recoverable link even if the editor fails during import.
        if not data["guid"]:
            modes = editor.call("asset_importers", file=str(glb))["importers"]
            if not any(m["name"] == mode for i in modes for m in i["modes"]):
                raise RuntimeError(f"{mode} unavailable")
            editor.call("asset_import", file=str(glb), mode=mode)
            data["guid"] = editor.info(mesh, wait=True)["guid"]
            save()
        related_results = (
            rig.import_rig(editor, glb, paths, data, save) if animated else {}
        )
        result = editor.transform(data["guid"])
        if animated:
            result["related"] = related_results
        return dict(result, warnings=warnings, source=str(glb), updated=bool(previous))

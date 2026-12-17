"""Shared editor client. No Blender or third-party dependencies."""

import http.client
import json
import time
from pathlib import Path


class Editor:
    def __init__(self, port=7399):
        self.port = port

    def call(self, name, **arguments):
        body = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            },
            allow_nan=False,
        )
        conn = http.client.HTTPConnection(
            "127.0.0.1", self.port, timeout=180 if name == "asset_transform" else 30
        )
        try:
            conn.request("POST", "/mcp", body, {"Content-Type": "application/json"})
            reply = json.load(conn.getresponse())
        except (OSError, http.client.HTTPException, ValueError) as exc:
            raise RuntimeError(
                f"{name}: check ezEditor -editor-mcpport {self.port}: {exc}"
            ) from exc
        finally:
            conn.close()
        if "error" in reply:
            raise RuntimeError(str(reply["error"]))
        result = reply["result"]
        message = result["content"][0]["text"]
        if result.get("isError"):
            raise RuntimeError(f"{name}: {message}")
        return json.loads(message)

    def project(self):
        info = self.call("project_info")
        if not info.get("projectOpen") or not any(
            d["writable"] and d["path"].rstrip("/") == ">project"
            for d in info["dataDirectories"]
        ):
            raise RuntimeError(
                "Open a project with a writable >project/ data directory"
            )
        return Path(info["projectDirectory"]).resolve()

    def info(self, asset, wait=False):
        deadline = time.monotonic() + (5 if wait else 0)
        while True:
            try:
                return self.call("asset_info", asset=str(asset))
            except RuntimeError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.2)

    def transform(self, asset):
        result = self.call("asset_transform", asset=str(asset), force=True)
        if not result["succeeded"]:
            raise RuntimeError(f"Transform failed: {result}")
        return result

    def collider(self, asset, convex=False):
        data = source(self, asset)
        if data.get("armature"):
            raise ValueError("Use a separate static collision mesh")
        glb = inside(self.project(), Path(data["asset"]).with_suffix(".glb"))
        mode = "Jolt_Colmesh_Convex" if convex else "Jolt_Colmesh_Triangle"
        result = self.call("asset_import", file=str(glb), mode=mode)
        info = self.info(result["document"], wait=True)
        if glb.relative_to(self.project()).as_posix() not in info.get(
            "transformDependencies", []
        ):
            raise ValueError("Collision mesh references a different source")
        return self.transform(info["guid"])

    def lods(self, asset, count):
        if not 1 <= count <= 4:
            raise ValueError("LOD count must be between one and four")
        result = self.call("mesh_lod_create", mesh=asset, lodCount=count)
        for item in result["lods"]:
            if item["exists"]:
                item["transform"] = self.transform(
                    self.info(item["path"], wait=True)["guid"]
                )
        return result

    def prefab(self, asset, physics="None"):
        result = self.call("mesh_prefab_create", mesh=asset, physics=physics)
        info = self.info(result["prefabPath"], wait=True)
        result["transform"] = self.transform(info["guid"])
        return result

    def place(self, asset, document, position):
        if len(position) != 3:
            raise ValueError("Expected three coordinates")
        return self.call(
            "object_drop_asset", asset=asset, document=document, position=position
        )


def inside(root, relative):
    path = root / relative
    if (
        Path(relative).is_absolute()
        or ".." in Path(relative).parts
        or not path.resolve().is_relative_to(root)
        or path.resolve() != path
    ):
        raise ValueError("Expected a project-relative path without symlinks or '..'")
    return path


def source(editor, asset):
    info = editor.info(asset)
    root = editor.project()
    mesh = inside(root, Path(info["absolutePath"]).relative_to(root))
    if mesh.suffix not in (".ezMeshAsset", ".ezAnimatedMeshAsset"):
        raise ValueError("Expected a bridge mesh asset")
    link = inside(root, mesh.with_suffix(".ezbridge.json").relative_to(root))
    data = json.loads(link.read_text(encoding="utf8"))
    if data["guid"] != info["guid"]:
        raise ValueError("Source link GUID mismatch")
    return data

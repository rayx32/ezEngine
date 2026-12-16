"""Exercise both local servers on an idle LegacyRendering editor. Requires Pillow."""
import json
import math
import os
from pathlib import Path
import shutil
import tempfile
import time
import urllib.request

from PIL import Image, ImageChops, ImageStat

EDITOR = int(os.environ.get("EZ_MCP_PORT", "7399"))
ENGINE = EDITOR + 1
PROJECT = "LegacyRendering"
LAB = PROJECT + "/Scenes/Lab.ezScene"
MATERIAL = PROJECT + "/Materials/Phong.ezMaterialAsset"
REF = Path(__file__).resolve().parents[2] / "Documentation/LegacyRendering/Images"
OUT = Path(tempfile.mkdtemp(prefix="ez-legacy-"))


def rpc(port, method, **params):
    data = json.dumps(dict(jsonrpc="2.0", id=1, method=method, params=params)).encode()
    request = urllib.request.Request(f"http://127.0.0.1:{port}/mcp", data,
                                     {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
    with urllib.request.urlopen(request, timeout=90) as response:
        result = json.load(response)
    if "error" in result:
        raise RuntimeError(result["error"])
    return result["result"]


def call(tool, port=EDITOR, **args):
    result = rpc(port, "tools/call", name=tool, arguments=args)
    text = result["content"][0]["text"]
    if result.get("isError"):
        raise RuntimeError(text)
    return json.loads(text)


def check_frame(path):
    image = Image.open(path).convert("RGB")
    assert image.width >= 256 and min(ImageStat.Stat(image).stddev) > 3, path
    return image


def rms(a, b):
    assert a.size == b.size, (a.size, b.size)
    return max(ImageStat.Stat(ImageChops.difference(a, b)).rms)


def capture(name, result):
    path = OUT / (name + ".png")
    shutil.copyfile(result["path"], path)
    return check_frame(path)


def props():
    result = call("material_inspect", document=MATERIAL)
    assert result["objectType"].endswith("LegacyMaterial.ezShader")
    return {item["name"]: item["value"] for item in result["properties"]}


def play_action(mode):
    call("action_execute", document=LAB, name="Scene.GameMode." + mode)


def preview():
    call("document_open", path=MATERIAL)
    try:
        original = props()
        try:
            call("material_update", document=MATERIAL, property="PhongExponent", value=-1)
        except RuntimeError as exc:
            assert "range" in str(exc), str(exc)
        else:
            raise AssertionError("Out-of-range exponent was accepted")
        assert props() == original
        time.sleep(1)
        first = capture("Original", call("render_capture", document=MATERIAL))
        call("material_update", document=MATERIAL, property="DiffuseColor", value=[0.85, 0.04, 0.01, 1])
        try:
            assert props()["DiffuseColor"] != original["DiffuseColor"]
            time.sleep(1)
            changed = capture("Changed", call("render_capture", document=MATERIAL))
            assert rms(first, changed) > 4, "Preview did not change"
        finally:
            call("object_undo", document=MATERIAL, action="undo")
        assert props() == original
    finally:
        # Opened only after checking this is a fresh preview with no existing edits.
        call("document_close", document=MATERIAL, discardChanges=True)


def compare():
    names = ["PBR", "Gouraud", "Oren", "Phong"]
    ids = [call("asset_info", asset=f"{PROJECT}/Materials/{n}.ezMaterialAsset")["guid"] for n in names]
    call("document_open", path=LAB)
    call("asset_transform", asset=LAB)
    call("action_execute", document=LAB, name="Scene.Camera.JumpTo.0", value=True)
    time.sleep(1)
    capture("Editor", call("editor_screenshot"))
    capture("View", call("render_capture", document=LAB))
    play_action("Play")
    try:
        for _ in range(60):
            if any(w["name"] == "Game" for w in call("app_info", ENGINE)["windows"]):
                break
            time.sleep(.25)
        else:
            raise RuntimeError("Game window did not appear")
        call("game_wait", ENGINE, frames=40)
        call("game_pause", ENGINE, paused=True)
        call("game_wait", ENGINE, frames=3)
        original = capture("Lab", call("app_screenshot", ENGINE, windowName="Game"))
        result = call("render_compare", ENGINE, materials=ids)
        print(json.dumps(result, indent=2))
        assert result["meshes"] == 8 and [c["material"] for c in result["captures"]] == ids
        call("game_wait", ENGINE, frames=12)
        restored = capture("Restored", call("app_screenshot", ENGINE, windowName="Game"))
        assert rms(original, restored) < 3, "Scene failed to restore"
        images = dict(Lab=original)
        for name, item in zip(names, result["captures"]):
            assert math.isfinite(item["meanFrameMs"]) and item["meanFrameMs"] > 0
            images[name] = capture(name, item)
        for name, image in images.items():
            reference = check_frame(REF / (name + ".png"))
            error = rms(image, reference)
            print(name, "max channel RMS", round(error, 3))
            assert error < 6, name
        # The coarse row should make per-vertex and per-pixel highlights visibly different.
        coarse = (200, 270, 1080, 445)
        assert rms(images["Gouraud"].crop(coarse), images["Phong"].crop(coarse)) > 3
        assert rms(images["Oren"], images["Phong"]) > 1

        # Compare the same lower-row geometry under different parameter settings.
        cases = ["Lambert", "Chalk", "Satin", "Polish"]
        controls = [call("asset_info", asset=f"{PROJECT}/Materials/{n}.ezMaterialAsset")["guid"] for n in cases]
        response = call("render_compare", ENGINE, materials=controls)
        assert response["meshes"] == 4
        row = (200, 455, 1080, 630)
        frames = [capture(n, item).crop(row) for n, item in zip(cases, response["captures"])]
        assert rms(frames[0], frames[1]) > 1, "Rough diffuse parameter had no effect"
        assert rms(frames[2], frames[3]) > 1, "Phong highlight parameters had no effect"
    finally:
        call("game_pause", ENGINE, paused=False)
        play_action("Stop")


def main():
    print("Captures", OUT)
    assert call("project_info")["projectName"] == PROJECT
    assert not call("game_info", ENGINE)["gameStateActive"], "Stop play mode first"
    for doc in call("document_list")["documents"]:
        assert not doc["modified"] and not doc["path"].endswith(MATERIAL), "Start with clean documents and close Phong"
    for port in (EDITOR, ENGINE):
        rpc(port, "initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo=dict(name="ez-smoke", version="1"))
        print(port, len(rpc(port, "tools/list")["tools"]), "tools")
    info = call("renderer_info", ENGINE)
    print(info)
    assert info["renderer"] == "Vulkan"
    assert call("asset_find", name="Phong")["assets"]
    call("asset_importers", file="png")
    call("rtti_find_types", ENGINE, name="ezMeshComponent")
    call("cvar_list", ENGINE)
    call("shader_reload", ENGINE)
    preview()
    compare()
    for port in (EDITOR, ENGINE):
        errors = call("log_read", port, severity="error")["messages"]
        assert not errors, errors[:3]
    print("Legacy rendering smoke test passed")


if __name__ == "__main__":
    main()

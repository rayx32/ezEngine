"""Exercise editor view recreation and close paths with Vulkan validation enabled."""
import time

from smoke import ENGINE, EDITOR, LAB, PROJECT, call, capture, play_action


def wait_views(guid, count):
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        windows = call("app_info", ENGINE)["windows"]
        if sum(guid in window["name"] for window in windows) == count:
            return
        time.sleep(.2)
    raise RuntimeError(f"Expected {count} views for {guid}")


def main():
    assert call("project_info")["projectName"] == PROJECT
    assert not call("game_info", ENGINE)["gameStateActive"]
    assert all(not doc["modified"] for doc in call("document_list")["documents"])
    for i in range(2):
        lab = call("document_open", path=LAB)
        wait_views(lab["guid"], 1)
        call("action_execute", name="Scene.View.Toggle", document=LAB)
        wait_views(lab["guid"], 4)
        capture(f"Quad{i}", call("editor_screenshot"))
        call("action_execute", name="Scene.View.Toggle", document=LAB, view=1)
        wait_views(lab["guid"], 1)
        call("action_execute", name="Scene.Camera.JumpTo.0", document=LAB, value=True)
        play_action("Simulate")
        time.sleep(1)
        play_action("Stop")
        time.sleep(.5)
        capture(f"Single{i}", call("render_capture", document=LAB))
        call("document_close", document=LAB)
        wait_views(lab["guid"], 0)
    for port in (EDITOR, ENGINE):
        errors = call("log_read", port, severity="error")["messages"]
        assert not errors, errors[:3]
    print("Viewport lifecycle passed")


if __name__ == "__main__":
    main()

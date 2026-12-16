"""Test the example configuration with Codex's local app server, without changing user settings."""
import json
from pathlib import Path
import shutil
import os
import subprocess
import tempfile


def request(process, method, params, request_id=None):
    message = dict(jsonrpc="2.0", method=method, params=params)
    if request_id is not None:
        message["id"] = request_id
    process.stdin.write(json.dumps(message) + "\n")
    process.stdin.flush()
    if request_id is None:
        return
    for line in process.stdout:
        reply = json.loads(line)
        if reply.get("id") == request_id:
            if "error" in reply:
                raise RuntimeError(reply["error"])
            return reply["result"]
    raise RuntimeError("Codex exited before returning the server list")


def main():
    with tempfile.TemporaryDirectory() as home:
        shutil.copyfile(Path(__file__).with_name("codex.toml"), Path(home) / "config.toml")
        process = subprocess.Popen(["codex", "app-server"], cwd=home, env={**os.environ, "CODEX_HOME": home},
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        try:
            request(process, "initialize", dict(clientInfo={"name": "ez-check", "version": "1.0"}), 1)
            request(process, "initialized", {})
            result = request(process, "mcpServerStatus/list", {}, 2)
            tools = {entry["name"]: entry["tools"] for entry in result["data"]}
            assert {"render_capture", "material_inspect", "material_update", "editor_screenshot"} <= tools["ez-editor"].keys()
            assert {"renderer_info", "shader_reload", "render_compare"} <= tools["ez-engine"].keys()
            print("Codex discovered", {host: len(tools[host]) for host in ("ez-editor", "ez-engine")})
        finally:
            process.terminate()
            process.wait(timeout=5)


if __name__ == "__main__":
    main()

"""Build a Blender extension ZIP using Blender's own manifest and archive checks."""

import os
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parent
command = [
    os.environ.get("BLENDER", "blender"),
    "--background",
    "--command",
    "extension",
]
subprocess.run(command + ["validate", "addon"], cwd=root, check=True)
subprocess.run(
    command + ["build", "--source-dir", "addon", "--output-dir", "."],
    cwd=root,
    check=True,
)

"""Compile matched Vulkan shader matrices and report warm/cold wall time."""
import os
from pathlib import Path
import re
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
BIN = Path(os.getenv("EZ_BIN", ROOT / "Output/Bin/LinuxNinjaGccDebug64"))
for material in ("Default", "Legacy"):
    shader = ROOT / f"Data/Base/Shaders/Materials/{material}Material.ezShader"
    for mode in ("OPAQUE", "MASKED"):
        args = [BIN / "ezShaderCompiler", "-project", ROOT / "Data/Samples/LegacyRendering",
                "-shader", shader, "-platform", "VULKAN", "-perm", "BLEND_MODE=BLEND_MODE_" + mode,
                "FLIP_WINDING=FALSE", "FORWARD_PASS_WRITE_DEPTH=TRUE", "CAMERA_MODE=CAMERA_MODE_MONO",
                "TWO_SIDED=" + ("TRUE" if mode == "MASKED" else "FALSE"),
                "MSAA=" + ("TRUE" if mode == "MASKED" else "FALSE")]
        if material == "Default":
            args.extend(["SHADING_MODE=SHADING_MODE_LIT", "PARALLAX_MAPPING=FALSE"])
        start = time.monotonic()
        result = subprocess.run(args, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        elapsed = time.monotonic() - start
        counts = re.findall(r"Shader has (\d+) permutations", result.stdout)
        expected = 24 if material == "Default" else 72
        if result.returncode or counts != [str(expected)] or "Compiled Shader" not in result.stdout or "Error:" in result.stdout:
            raise SystemExit(result.stdout)
        print(f"{material} {mode}   {expected} permutations   {elapsed:.3f}s")

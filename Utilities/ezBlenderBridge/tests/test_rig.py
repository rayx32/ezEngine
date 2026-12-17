import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "addon"))
from bridge.rig import describe, documents


class RigTests(unittest.TestCase):
    def glb(self, names, skinned=True):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "clip.glb"
        content = json.dumps(
            {
                "skins": [{}],
                "nodes": [{"skin": 0} if skinned else {}],
                "animations": [{"name": n} for n in names],
            }
        ).encode()
        path.write_bytes(
            struct.pack(
                "<4sIII4s", b"glTF", 2, len(content) + 20, len(content), b"JSON"
            )
            + content
        )
        return path

    def test_clip_paths(self):
        path = self.glb(["Idle Loop", "Walk"])
        files = documents(
            path.parent.resolve(),
            path.resolve().with_suffix(".ezAnimatedMeshAsset"),
            describe(path),
        )
        self.assertEqual(
            files["clip:Idle Loop"].name, "clip_Idle-Loop.ezAnimationClipAsset"
        )
        self.assertEqual(files["skeleton"].name, "clip.ezSkeletonAsset")

    def test_unsafe_and_ambiguous_names(self):
        for names in [["Idle Loop", "idle-loop"], ["../Walk"], [""]]:
            with self.assertRaises(ValueError):
                describe(self.glb(names))

    def test_missing_skin(self):
        with self.assertRaises(ValueError):
            describe(self.glb(["Run"], False))

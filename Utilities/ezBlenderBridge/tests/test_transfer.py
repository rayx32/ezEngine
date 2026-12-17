import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "addon"))
from bridge import Editor, inside, source
from bridge.transfer import publish


class TransferTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.mesh = self.root / "Props/Test/Test.ezMeshAsset"
        self.glb = self.mesh.with_suffix(".glb")
        self.editor = Mock(spec=Editor)
        self.editor.project.return_value = self.root
        self.editor.call.return_value = {
            "importers": [{"modes": [{"name": "MeshImport"}]}]
        }
        self.editor.info.return_value = {
            "guid": "abc",
            "absolutePath": str(self.mesh),
            "transformDependencies": ["Props/Test/Test.glb"],
        }
        self.editor.transform.return_value = {"guid": "abc", "succeeded": True}
        self.metadata = {"id": "id", "blend": "example.blend", "materials": ["Blue"]}

    def send(self, payload=b"mesh", **kwargs):
        return publish(
            self.editor,
            self.root,
            "Props",
            "Test",
            self.metadata,
            lambda p: p.write_bytes(payload),
            **kwargs,
        )

    def test_update_preserves_document(self):
        self.send()
        self.mesh.write_bytes(b"custom material")
        self.editor.call.reset_mock()
        self.assertTrue(self.send(b"changed", update=True)["updated"])
        self.editor.call.assert_not_called()
        self.assertEqual(source(self.editor, "abc")["id"], "id")
        self.assertEqual(self.mesh.read_bytes(), b"custom material")
        self.assertEqual(self.glb.read_bytes(), b"changed")

    def test_wrong_source_external_edits_and_slot_changes(self):
        self.send()
        for key, value in [
            ("id", "other"),
            ("materials", ["New"]),
            ("blend", "other.blend"),
        ]:
            old = self.metadata[key]
            self.metadata[key] = value
            with self.assertRaises(ValueError):
                self.send(b"new")
            self.metadata[key] = old
        self.glb.write_bytes(b"edited")
        with self.assertRaises(ValueError):
            self.send()
        self.assertEqual(self.glb.read_bytes(), b"edited")

    def test_interrupted_import_can_resume(self):
        self.editor.call.side_effect = RuntimeError("disconnected")
        with self.assertRaises(RuntimeError):
            self.send()
        self.editor.call.side_effect = None
        self.assertTrue(self.send()["succeeded"])

    def test_guard_paths(self):
        for path in ("../outside", self.root / "absolute"):
            with self.assertRaises(ValueError):
                inside(self.root, path)
        (self.root / "shortcut").symlink_to(self.root.parent, target_is_directory=True)
        with self.assertRaises(ValueError):
            inside(self.root, "shortcut/asset")

    def test_unlinked_document(self):
        self.mesh.parent.mkdir(parents=True)
        self.mesh.touch()
        with self.assertRaises(ValueError):
            self.send()
        self.assertFalse(self.glb.exists())

    def test_wrong_guid_or_dependency(self):
        self.send()
        for field, value in [("guid", "different"), ("transformDependencies", [])]:
            info = self.editor.info.return_value
            old = info[field]
            info[field] = value
            with self.assertRaises(ValueError):
                self.send(b"other")
            info[field] = old

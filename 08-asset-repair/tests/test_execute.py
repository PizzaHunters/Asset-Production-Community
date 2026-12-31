"""Check selection, copying, rollback and report integrity without needing Blender."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import repair

EXAMPLE = Path(__file__).resolve().parents[2] / "07-asset-validation" / "examples" / "TongWater_550.json"


class ExecuteTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        registry = patch("asset_names.lookup", return_value=("live", "测试工程", {}))
        registry.start()
        self.addCleanup(registry.stop)
        self.source = self.root / "source"
        self.source.mkdir()
        self.dest = self.root / "copy"
        report = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        self.files = {}
        for number, rel in enumerate(report["inputs"]):
            path = self.source / rel
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(bytes([number]))
            self.files[rel] = path
            report["inputs"][rel] = repair.digest(path)
        self.report = report
        self.actions = repair.preview(report)["actions"]
        self.ids = [a["id"] for a in self.actions]

    def run_repair(self):
        return repair.execute(self.files, self.report, self.ids, self.dest)

    def test_rename_copy_checked_and_no_overwrite(self):
        self.assertEqual(len(self.ids), 1)
        self.assertTrue(self.actions[0]["confirm"])
        before = self.report
        old, new = self.actions[0]["inputs"][0], self.actions[0]["target"]
        measured = before["measurements"].copy()
        measured[new] = measured.pop(old)
        with patch("file_audit.probe", return_value=measured) as probe:
            after = self.run_repair()
            probe.assert_called_once()
        self.assertEqual(after["status"], "pass")
        self.assertEqual(after["rules"], before["rules"])
        self.assertEqual(after["triangles"], before["triangles"])
        self.assertTrue((self.dest / "delivery" / new).is_file())
        self.assertFalse((self.dest / "delivery" / old).exists())
        self.assertEqual({rel: repair.digest(p) for rel, p in self.files.items()}, before["inputs"])
        page = (self.dest / "report.html").read_text(encoding="utf8")
        self.assertLess(page.index("<h1>"), page.index("修复前后对照"))
        self.assertIn(f'data-label="送检文件">{old}</td>', page)
        self.assertIn(f'data-label="副本文件">{new}</td>', page)
        self.assertEqual(json.loads((self.dest / "repair.json").read_text("utf8"))["outputs"], after["inputs"])
        with self.assertRaises(ValueError):
            self.run_repair()

    def test_changed_original(self):
        next(iter(self.files.values())).write_bytes(b"new version")
        with self.assertRaisesRegex(ValueError, "变化"):
            self.run_repair()
        self.assertFalse(self.dest.exists())

    def test_reject_foreign_selection(self):
        for ids in ([], ["made-up"], self.ids * 2, "all"):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                repair.execute(self.files, self.report, ids, self.dest)
        self.assertFalse(self.dest.exists())

    def test_no_publish_on_missing_recheck(self):
        with patch("repair.audit", return_value={"status": "incomplete"}), self.assertRaises(ValueError):
            self.run_repair()
        self.assertEqual(list(self.root.iterdir()), [self.source])

    def test_reject_traversal_and_duplicates(self):
        for rel in ("../bad.fbx", "C:/item.fbx", "a:b.png", "/bad.fbx", ".hidden/a.png", "a\\b.png"):
            with self.subTest(rel=rel), self.assertRaises(ValueError):
                repair.safe_name(rel)
        for name in ("SM_A.fbx", "sub/SM_A.FBX", "SM_A.fbx/sub.fbx"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                repair.operations(["SM_A.fbx", "SM_B.fbx"],
                                  [{"kind": "rename", "inputs": ["SM_B.fbx"], "target": name}])

    def test_selections_are_independent(self):
        source = "Chair.fbx"
        actions = [{"kind": "rename", "inputs": [source], "target": "FBX/SM_Chair.fbx"},
                   {"kind": "loose", "inputs": [source], "target": source}]
        self.assertEqual(repair.operations([source], actions[1:]), [(source, [source], "loose")])
        self.assertEqual(repair.operations([source], actions), [("FBX/SM_Chair.fbx", [source], "loose")])
        self.assertEqual(actions[1]["target"], "FBX/SM_Chair.fbx")

    def test_bounds_can_only_shrink_when_outlying_points_are_removed(self):
        def record(loose, limit):
            mesh = dict(name="SM_A", min_cm=[0]*3, max_cm=[limit]*3, size_cm=[limit]*3,
                        loose=loose, vertices=8+loose, origin_cm=[0]*3)
            return dict(status="pass", triangles=12, measurements={"a.fbx": {"meshes":[mesh]}})
        paths = [("a.fbx", ["a.fbx"], "loose")]
        repair.verify_output(record(1, 4), record(0, 1), paths)
        with self.assertRaises(ValueError):
            repair.verify_output(record(1, 4), record(0, 5), paths)
        incomplete = record(0, 1)
        del incomplete["measurements"]["a.fbx"]["meshes"][0]["max_cm"]
        with self.assertRaises(ValueError):
            repair.verify_output(record(1, 4), incomplete, paths)

    def test_rename_cannot_take_existing_project_name(self):
        target = Path(self.actions[0]["target"]).stem
        with patch("asset_names.lookup", return_value=("live", "", {target.casefold():["/Game/Old/" + target]})):
            spec = repair.preview(self.report)
            self.assertFalse(spec["actions"])
            self.assertIn("/Game/Old/", " ".join(spec["manual"]))
            with self.assertRaises(ValueError):
                self.run_repair()
        self.assertFalse(self.dest.exists())

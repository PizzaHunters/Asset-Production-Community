"""Self-contained regression tests. Run with python -m unittest discover -s tests."""
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from file_audit import audit, evaluate, limits
from render_audit import html
from scan_assets import discover


def mesh(**overrides):
    body = dict(name="SM_Cup_Body", vertices=160, triangles=300, size_cm=[8, 8, 12],
                scale=[0.01] * 3, degenerate=0, duplicates=0, non_manifold=0,
                uv_layers=1, uv_degenerate=0, uv_outside=0, uv_overlap=0)
    return {"meshes": [{**body, **overrides}]}


def image(channels=3):
    return dict(width=2048, height=2048, channels=channels, depth=8*channels)


class Rules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.inputs = {"SM_Cup_Body.fbx": mesh()}

    def test_discovery_and_single(self):
        for name in ("Source/SM_A.fbx", "Source/Logo.png", "Preview/Example.jpg",
                     "Textures/T_Cup_D.png", "FBX/SM_B.fbx", "Source/build.py"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        found, skipped = discover(self.root)
        self.assertEqual(set(found), {"Source/SM_A.fbx", "Textures/T_Cup_D.png", "FBX/SM_B.fbx"})
        self.assertIn("Source/Logo.png", skipped)
        self.assertEqual(list(discover(self.root/"FBX/SM_B.fbx")[0]), ["SM_B.fbx"])

    def test_real_package_budget(self):
        self.inputs["SM_Cup_Cap.fbx"] = mesh(triangles=50)
        self.assertEqual(evaluate(self.inputs, limits(maximum=350))["status"], "pass")
        self.assertEqual(evaluate(self.inputs, limits(maximum=349))["status"], "fail")
        self.assertEqual(evaluate(self.inputs, limits())["triangles"], 350)

    def test_no_silent_pass(self):
        self.assertEqual(evaluate({}, limits())["status"], "fail")
        self.assertEqual(evaluate({"SM_A.fbx": {"error": "invalid"}}, limits())["status"], "incomplete")
        self.assertEqual(evaluate({"SM_A.fbx": mesh(uv_overlap=None)}, limits())["status"], "incomplete")

    def test_bad_mesh(self):
        for field in ("degenerate", "duplicates", "loose", "uv_degenerate"):
            with self.subTest(field=field):
                self.assertEqual(evaluate({"SM_A.fbx": mesh(**{field: 2})}, limits())["status"], "fail")
        self.assertFalse(evaluate({"SM_A.fbx": mesh(uv_layers=0)}, limits())["checks"]["uv"])

    def test_advisory(self):
        for key in ("uv_overlap", "uv_outside", "ngons", "non_manifold"):
            with self.subTest(key=key):
                self.assertEqual(evaluate({"SM_A.fbx": mesh(**{key: 1})}, limits())["status"], "review")

    def test_names(self):
        self.inputs["T_Cup_BC.png"] = image()
        self.inputs["other/SM_Cup_Body.fbx"] = mesh()
        issues = evaluate(self.inputs, limits())["issues"]
        self.assertEqual({i["code"] for i in issues}, {"duplicate_name", "texture_name"})
        self.assertIn("T_Cup_D.png", issues[0]["fix"])

    def test_pbr_by_set(self):
        self.assertEqual(evaluate(self.inputs, limits())["status"], "pass")
        self.assertEqual(evaluate(self.inputs, limits(pbr=True))["status"], "fail")
        self.inputs.update({"T_A_DA.tga": image(4), "T_A_N.png": image(), "T_B_ORM.png": image()})
        self.assertEqual(evaluate(self.inputs, limits(pbr=True))["errors"], 2)
        self.inputs["T_A_ORM.png"] = self.inputs.pop("T_B_ORM.png")
        self.assertEqual(evaluate(self.inputs, limits(pbr=True))["status"], "pass")
        self.inputs["T_A_ORM.png"] = image(1)
        self.assertEqual(evaluate(self.inputs, limits())["status"], "fail")

    def test_task_cannot_relax_budget(self):
        task = {"task_id": "Example_001", "schema_version": "1.0",
                "requirements": {"parts": [{"mesh": "SM_Cup_Body"}], "textures": ["T_Cup_Mask"],
                                 "max_triangles": 200}}
        current = limits(task, maximum=500)
        self.assertEqual(current["budget"], 200)
        self.assertEqual(evaluate(self.inputs, current)["errors"], 2)
        with self.assertRaises(ValueError):
            limits({})

    def test_escaped_html(self):
        bad = '<img src=x onerror="alert(1)">'
        data = {"bad.fbx": {"error": bad}}
        with patch("file_audit.probe", return_value=data):
            report = audit({}, limits())
        page = html(report, bad, "test")
        self.assertNotIn(bad, page)
        self.assertIn("&lt;img", page)

    def test_read_only_during_inspection(self):
        file = self.root/"SM_Test.fbx"
        file.write_bytes(b"before")
        def change(*_):
            file.write_bytes(b"after")
            return self.inputs
        with patch("file_audit.probe", side_effect=change), self.assertRaises(ValueError):
            audit({file.name: file}, limits())


if __name__ == "__main__":
    unittest.main()

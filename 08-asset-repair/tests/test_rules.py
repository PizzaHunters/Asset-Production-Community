"""Pure rule tests. No FBX importer, UI or project installation required."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from repair_rules import plan


def image(**kw):
    return {"width": 32, "height": 32, "channels": 1, "bit_depth": 8, "format": "png", **kw}


def mesh(loose=0):
    return {"meshes": [{"name": "Chair", "loose": loose}]}


def maps():
    return {f"T_Box_{tag}.png": image() for tag in ("M", "AO", "R")}


def preview(files, **rules):
    return plan({"measurements": files, "rules": rules})


class RepairRules(unittest.TestCase):
    def test_rename_and_layout(self):
        data = {"a/Chair--01.FBX": mesh(), "b/T_Chair_01_N.png": image(channels=3),
                "Textures/T_Chair_01_ORM.png": image(channels=3)}
        result = preview(data)
        self.assertEqual([(a["kind"], a["target"]) for a in result["actions"]],
                         [("rename", "FBX/SM_Chair_01.fbx"), ("layout", "Textures/T_Chair_01_N.png")])
        self.assertFalse(result["manual"])

    def test_legacy_water(self):
        files = {"Textures/T_TongWater_550_BC.png": image(channels=3)}
        rename, = preview(files)["actions"]
        self.assertEqual(rename["target"], "Textures/T_TongWater_550_D.png")
        self.assertTrue(rename["confirm"])
        self.assertFalse(preview(files, textures=["T_TongWater_D"])["actions"])

    def test_task_casing_only_when_unique(self):
        data = {"sm_Box.fbx": mesh(), "BOX_base_color.png": image(channels=4)}
        result = preview(data, models=["SM_Box"], textures=["T_Box_D"])
        self.assertEqual({a["target"] for a in result["actions"]},
                         {"FBX/SM_Box.fbx", "Textures/T_Box_D.png"})
        self.assertFalse(preview(data, models=["SM_Chair"], textures=[])["actions"])

    def test_manual_unknown_and_duplicates(self):
        for data in ({"椅子.fbx": mesh(), "T_Test_Vertex.png": image()},
                     {"UCX_Box.fbx": mesh(), "SK_Man.fbx": mesh()},
                     {"a/Box.fbx": mesh(), "b/SM_Box.FBX": mesh()},
                     {"a/T_Box_BC.png": image(), "Textures/t_BOX_d.tga": image()},
                     {"T_Box_BC.png": image(), "box_albedo.png": image()},
                     {"Chair.fbx": {"error": "unreadable"}}):
            with self.subTest(data=data):
                result = preview(data)
                self.assertFalse(result["actions"])
                self.assertTrue(result["manual"])

    def test_orm_order_and_exclusivity(self):
        files = {"x/box-metallic.png": image(), "x/box-ambient_occlusion.png": image(channels=3),
                 "x/box-roughness.png": image(channels=4)}
        result = preview(files, textures=["T_Box_ORM"])
        packed, = result["actions"]
        self.assertEqual(packed["kind"], "orm")
        self.assertTrue(packed["confirm"])
        self.assertEqual(packed["inputs"], ["x/box-ambient_occlusion.png",
                                             "x/box-roughness.png", "x/box-metallic.png"])
        self.assertEqual(packed["target"], "Textures/T_Box_ORM.png")
        self.assertFalse(result["manual"])

    def test_orm_rejects_mismatches(self):
        for change in ({"T_Box_ORM.png": image()}, {"box_roughness.png": image()},
                       {"T_Box_M.png": image(bit_depth=16)}, {"T_Box_AO.png": image(width=12)},
                       {"T_Box_R.png": image(format="jpg")}, {"T_Box_M.png": {"error": "invalid"}}):
            with self.subTest(change=change):
                result = preview(maps() | change)
                self.assertNotIn("orm", [a["kind"] for a in result["actions"]])
                self.assertTrue(result["manual"])
        partial = maps()
        del partial["T_Box_M.png"]
        self.assertTrue(preview(partial)["manual"])

    def test_keep_separate_task_channels(self):
        files = maps()
        result = preview(files, textures=["T_Box_ORM", "T_Box_R", "T_Box_AO", "T_Box_M"])
        self.assertEqual([a["kind"] for a in result["actions"]], ["layout"] * 3)

    def test_loose_and_grayscale(self):
        data = {"Chair.fbx": mesh(1), "T_Chair_BC.png": image(bit_depth=16),
                "Textures/T_Chair_N.png": image(), "Textures/T_Chair_DA.png": image(),
                "Textures/T_Other_D.png": image(channels=4)}
        c = deepcopy(data)
        actions = preview(data)["actions"]
        self.assertEqual(data, c)
        self.assertEqual(actions, preview(dict(reversed(list(data.items()))))["actions"])
        self.assertEqual({a["kind"] for a in actions}, {"rename", "loose", "rgb"})
        self.assertEqual(len({a["id"] for a in actions}), 4)
        for a in actions:
            if a["kind"] in ("loose", "rgb"):
                self.assertEqual(a["inputs"], [a["target"]])
                self.assertTrue(a["confirm"])

    def test_complex_mesh_and_unresolved_issues(self):
        files = {"FBX/SM_Box.fbx": mesh(1) | {"ignored": ["UCX_Box"]},
                 "Textures/T_Box_BC.png": image(channels=3)}
        result = plan({"measurements": files, "issues": [
            {"code": "missing", "file": "T_Box_D", "message": "已覆盖"},
            {"code": "missing", "file": "T_Box_N", "message": "仍缺失"},
        ]})
        self.assertEqual([a["kind"] for a in result["actions"]], ["rename"])
        self.assertIn("T_Box_N 仍缺失", result["manual"])
        self.assertNotIn("T_Box_D 已覆盖", result["manual"])
        self.assertTrue(any("碰撞" in m for m in result["manual"]))

    def test_invalid_paths(self):
        for name in ("C:/X.fbx", "../t.fbx", "a/../t.fbx", "/T_N.png", "a\\X.fbx"):
            with self.assertRaises(ValueError):
                preview({name: mesh()})


if __name__ == "__main__":
    unittest.main()

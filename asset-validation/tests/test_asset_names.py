"""Only proposed additions are checked. Existing duplicates are never modified."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import asset_names as names
import file_audit


class ProjectNames(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.project = self.file("TongTestUE5.uproject")
        self.file("Content/OldA/SM_Cup.uasset")
        self.file("Content/OldB/sm_cup.uasset")
        self.file("Content/Kitchen/BP_Pot.uasset")
        self.file("Plugins/Objects/Tools/Tools.uplugin")
        self.file("Plugins/Objects/Tools/Content/Items/MI_Wood.uasset")
        self.file("Content/Maps/SDBP_Map_Room.umap")
        self.index = self.root / "offline.json"
        patcher = patch.multiple(names, PROJECT=self.project, INDEX=self.index)
        patcher.start()
        self.addCleanup(patcher.stop)

    def file(self, rel):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("original")
        return path

    def test_only_new_targets_no_legacy_cleanup(self):
        originals = {f:f.read_bytes() for f in self.root.rglob("*") if f.is_file()}
        result = names.check(["BP_Cup", "SM_Cup_02", "SM_Pot"])
        self.assertEqual(result["source"], "live")
        self.assertTrue(all(not row["paths"] for row in result["rows"]))
        self.assertEqual(originals, {f:f.read_bytes() for f in self.root.rglob("*") if f.is_file()})

    def test_batch_paths_case_and_types(self):
        items = names.parse("SM_Cup\n/New/sm_Cup.fbx\nBP_Cup\n/Game/Kitchen/BP_Pot.BP_Pot\nMI_Wood\nSDBP_Map_Room")
        mesh, pair, bp, mi, level = names.check(items)["rows"]
        self.assertEqual(mesh["paths"], ["/Game/OldA/SM_Cup", "/Game/OldB/sm_cup"])
        self.assertEqual(mesh["count"], 2)
        self.assertEqual(pair["count"], 1)
        self.assertFalse(pair["paths"])
        self.assertEqual(bp["paths"], ["/Game/Kitchen/BP_Pot"])
        self.assertEqual(mi["paths"], ["/Tools/Items/MI_Wood"])
        self.assertEqual(level["paths"], ["/Game/Maps/SDBP_Map_Room"])

    def test_new_objects_are_seen_between_checks(self):
        self.assertFalse(names.check(["BP_New"])["rows"][0]["paths"])
        self.file("Content/New/BP_New.uasset")
        self.assertTrue(names.check(["BP_New"])["rows"][0]["paths"])

    def test_no_live_verdict_from_missing_project_or_snapshot(self):
        with patch.object(names, "PROJECT", self.root / "missing.uproject"):
            self.assertEqual(names.check(["SM_New"])["source"], "unavailable")
            self.index.write_text(json.dumps({"items": [{"name":"SM_New","path":"/Game/Test/SM_New"}]}))
            result = names.check(["sm_new"])
            self.assertEqual(result["source"], "index")
            self.assertEqual(result["rows"][0]["paths"], ["/Game/Test/SM_New"])
            self.index.write_text("{")
            self.assertEqual(names.check(["SM_New"])["source"], "unavailable")

    def test_fbx_and_planned_blueprint_both_block(self):
        task = {"schema_version":"1.0", "task_id":"Test", "target":{"ue":{
            "blueprint":"/Game/New/BP_Pot", "instances":["MI_Wood"], "master_material":"/Game/M_PBR"}},
            "requirements":{"parts":[{"mesh":"SM_Cup"}], "textures":[], "max_triangles":100}}
        self.assertEqual(names.proposed(task), ["SM_Cup", "BP_Pot", "MI_Wood"])
        report = {"inputs":{"FBX/SM_Cup.fbx":"f"}, "rules":file_audit.limits(task), "issues":[],
                  "checks":{"naming":True}, "errors":0, "warnings":0, "incomplete":0, "status":"pass"}
        names.inspect_files(report)
        self.assertEqual(report["status"], "fail")
        self.assertFalse(report["checks"]["naming"])
        self.assertEqual([i["file"] for i in report["issues"]], ["FBX/SM_Cup.fbx","BP_Pot"])
        self.assertIn("/Game/OldB/sm_cup", report["issues"][0]["message"])

    def test_unavailable_is_reported_as_unverified(self):
        report = {"inputs":{"FBX/SM_New.fbx":"f"}, "rules":{}, "issues":[], "checks":{"naming":True},
                  "errors":0, "warnings":0, "incomplete":0, "status":"pass"}
        with patch.object(names, "PROJECT", self.root / "missing.uproject"):
            names.inspect_files(report)
        self.assertEqual(report["status"], "review")
        self.assertEqual(report["issues"][0]["code"], "name_scope")

"""Portable tests. No project, platform, Blender or UE required."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from collect import legacy_hints
from catalog import load_index, load_manifest
from evidence import classify, signals
from search import find, main, task_search


def entry(name, cls="Blueprint", **props):
    return dict(name=name, path="/Game/Test/" + name, cls=cls, **props)


class SearchTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.water = entry("Cup_1", components=["TWGripAnimComponent", "BP_TW_InternalWaterComponent_C"])
        self.washer = entry("WashingMachine", components=["GrpcSwitchMeshComponent",
                            "PhysicsConstraintComponent", "GrpcContainerComponent", "GrabHandleComponent"])
        self.bottle = entry("Bottle", native_parent="/Script/GrpcComponents.BaseObject",
                            components=["GrabHandleComponent", "GrippableStaticMeshComponent"],
                            refs=["/Game/Test/SM_Cap", "/Game/Test/SM_Body"])
        self.mesh = entry("SM_Cap", "StaticMesh")
        self.rows = [self.water, self.washer, self.bottle, self.mesh]

    def run_cli(self, *argv):
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            return main([str(s) for s in argv])

    def dump(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), "utf8")
        return path

    def test_use_evidence_not_prefix(self):
        rows = classify(self.rows + [entry("BP_Chair", "StaticMesh"), entry("BP_Washer", "WidgetBlueprint")])
        self.assertEqual(len(find(rows, kind="interactive")), 2)
        self.assertEqual(len(find(rows, kind="bp")), 4)
        self.assertEqual(find(rows, "椅子"), [])
        self.assertEqual(find(rows, "椅子", "mesh")[0]["name"], "BP_Chair")
        self.assertEqual(find(rows, "washing machine", abilities=["container", "open"])[0]["name"],
                         self.washer["name"])
        self.assertFalse(find(rows, "洗衣机", abilities=["grip"]))
        self.assertEqual(find(rows, "杯子", abilities=["grip", "liquid"])[0]["name"], "Cup_1")
        self.assertNotIn("evidence", rows[2])

    def test_parent_exact_path_and_cycle(self):
        parent = entry("P", components=["GrpcContainerComponent"])
        child = entry("C", parent="/Game/Test/P.P_C")
        detached = entry("D", parent="/Game/Else/P.P_C")
        parent["parent"] = "/Game/Test/C.C_C"
        out = classify([parent, child, detached])
        self.assertIn("父类 P", out[1]["evidence"]["container"][0])
        self.assertIn("父类链异常", out[1]["notes"][0])
        self.assertNotIn("evidence", out[2])

    def test_no_false_sit_or_open(self):
        self.assertFalse(signals(entry("Seat", components=["AnimSlotComponent", "PhysicsConstraintComponent"])))
        self.assertFalse(signals(entry("Door", components=["GrpcSwitchMeshComponent"])))
        self.assertIn("sit", signals(entry("Stool", components=["AnimSlotComponent"],
                                          refs=["/Game/Animations/AM_Child_Sit_Chair"])))

    def test_optional_legacy_keywords(self):
        self.dump(self.root / "Config/owlinfo.json",
                  {"ok": {"Path": self.water["path"] + ".Cup_1", "Type": "cup"},
                   "stale": {"Path": "/Game/Stale/Cup_1.Cup_1", "Type": "door"}})
        hints, stats = legacy_hints(self.root, self.rows)
        self.assertEqual(stats, {"legacyMatched": 1, "legacyTotal": 2})
        self.assertEqual(hints[self.water["path"].casefold()], ["cup"])

    def test_no_project_needed(self):
        src = self.dump(self.root / "facts.json", self.rows + [entry("</script><script>bad")])
        out = self.root / "offline"
        self.assertEqual(self.run_cli("manifest", src, "--out", out), 0)
        self.assertNotIn("</script><script>bad", (out / "index.html").read_text("utf8"))
        src.rename(self.root / "disconnected.json")
        self.assertEqual(self.run_cli("find", "洗衣机", "--index", out, "--ability", "open"), 0)
        self.assertEqual(load_index(out)["stats"]["evidence"], 2)

    def test_manifest_does_not_import_invented_approval(self):
        src = self.dump(self.root / "manifest.json",
                        [{**self.bottle, "verified": True, "evidence": {"grip": ["xxx"]}}])
        item = classify(load_manifest(src))[0]
        self.assertNotIn("verified", item)
        self.assertNotIn("evidence", item)
        self.dump(src, [self.bottle, self.bottle])
        with self.assertRaises(ValueError):
            load_manifest(src)

    def test_task_keeps_reference_separate(self):
        task = {"task_id": "Water_001", "asset": {"category": "Bottle"},
                "requirements": {"parts": [{"mesh": "SM_Cap"}],
                                 "interactions": {"RemoveCap": "取盖", "Grab": "抓取", "LiquidLevel": "液位"}}}
        data = {"title": "test", "time": "test", "items": classify(self.rows + [entry("BP_Bottle")])}
        report = task_search(data, task)
        self.assertEqual(report["candidates"][0]["mesh_references"], [self.mesh["path"]])
        self.assertFalse(report["candidates"][0]["hints"])
        self.assertIsNone(report["actions"]["RemoveCap"]["signal"])
        self.assertEqual(report["actions"]["LiquidLevel"]["other_references"][0]["path"], self.water["path"])
        self.assertNotIn("strategy", report)
        task.update(target={"ue": None}, requirements={"parts": [{"mesh": "SM_Cap"}]})
        self.assertEqual(task_search(data, task)["scope"], "mesh")

    def test_preserve_input_and_separate_output(self):
        source = self.root / "Content"
        source.mkdir()
        (source / "BP_FAKE.uasset").write_bytes(b"!")
        out = self.root / "offline"
        self.assertEqual(self.run_cli("scan", source, "--out", source / "cache"), 2)
        self.assertEqual(self.run_cli("scan", source, "--out", out), 0)
        self.assertEqual(load_index(out)["stats"]["unknown"], 1)
        task = self.dump(self.root / "task.json", {"task_id": "T1", "asset": {"name": "Cup"}})
        old = task.read_bytes()
        self.assertEqual(self.run_cli("task", task, "--index", out, "--out", task), 2)
        self.assertEqual(self.run_cli("task", task, "--index", out, "--out", self.root / "report.json"), 0)
        self.assertEqual(old, task.read_bytes())


if __name__ == "__main__":
    unittest.main()

"""Portable checks using metadata fixtures only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from review_bp import build, render, output
from actions import infer_actions
from bp_source import from_probe, from_snapshot, package_file, read_json
from ue_review import receipt, validate_record


BP = "/Game/Objects/BP_Bottle"
CAP = {"path": BP, "name": "BP_Bottle", "components": ["GrabHandleComponent"],
       "templates": ["SM_Cap · StaticMeshComponent"],
       "refs": ["/Game/Mesh/SM_Bottle_Body", "/Game/Mesh/SM_Bottle_Cap"]}


def task():
    return {"task_id": "Bottle_001", "asset": {"display_name": "水瓶", "version": 2},
            "target": {"ue": {"project": "TongSIM", "blueprint": BP}},
            "requirements": {"parts": [{"mesh": "SM_Bottle_Cap", "pivot": "瓶口"}],
                             "interactions": {"Grab": "拿起", "RemoveCap": "拆下", "LiquidLevel": "液位"}},
            "state": {"stage": "ue_check", "revision": 5}, "history": []}


def flow_of(t):
    keys = ["scale", "materials", "collision", "dependencies"]
    keys += ["interaction." + name for name in t["requirements"]["interactions"]]
    return SimpleNamespace(task=t, target=t["target"], req=t["requirements"],
                           stage=t["state"]["stage"], revision=t["state"]["revision"], blocked=False,
                           checks=lambda _: keys)


class TestReview(unittest.TestCase):
    def test_pending_even_with_component(self):
        data = build(task(), CAP, BP)
        self.assertEqual(data["scope"], "target")
        self.assertEqual(len(data["items"]), 7)
        self.assertFalse(data["behavior_verified"])
        self.assertTrue(all(c["status"] == "pending" for c in data["record"]["checks"].values()))
        self.assertNotIn("Grab", infer_actions(CAP))
        self.assertIn("RemoveCap", infer_actions(CAP))
        self.assertFalse(data["items"][2]["evidence"])

    def test_reference_and_unresolved_are_not_production(self):
        t = task()
        for item, path in ((CAP, "/Game/Old"), ({}, BP), ({**CAP, "abstract": True}, BP)):
            r = build(t, item, path)["record"]
            r.update(tester="测试", build="示例")
            for row in r["checks"].values():
                row.update(status="passed", actual="测试用例")
            with self.assertRaises(ValueError):
                validate_record(flow_of(t), r)

    def test_record_bound_to_task_revision(self):
        t = task()
        r = build(t, CAP, BP)["record"]
        r.update(tester="测试", build="示例")
        for row in r["checks"].values():
            row.update(status="passed", actual="测试用例")
        self.assertEqual(receipt(flow_of(t), r)["outcome"], "done")
        t["requirements"]["interactions"]["Grab"] = "新要求"
        with self.assertRaises(ValueError):
            validate_record(flow_of(t), r)

    def test_preserve_custom_requirement_and_escape_html(self):
        t = task()
        text = "</script><script>alert('x')</script>"
        t["requirements"]["interactions"] = {"Custom": text}
        data = build(t, CAP, BP)
        self.assertEqual(data["items"][0]["expected"], text)
        self.assertNotIn(text, render(data))

    def test_probe_and_paths(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(ValueError):
                package_file(root, "/Game/../outside")
            f = root / "probe.json"
            f.write_text(json.dumps({"blueprint": BP, "components": [{"name": "grip", "cls": "TWGripAnimComponent"}]}))
            self.assertIn("grip", from_probe(f, BP)["evidence"])
            with self.assertRaises(ValueError):
                from_probe(f, "/Game/Wrong")
            f.write_text('{"blueprint":1,"blueprint":2}')
            with self.assertRaises(ValueError):
                read_json(f)

    def test_inheritance_report_keeps_three_states(self):
        with TemporaryDirectory() as temp:
            p = Path(temp) / "components.json"
            for flag in (True, False, None, "false"):
                p.write_text(json.dumps({"blueprint": BP, "components": [], "parent": "/Game/BP_Parent",
                                         "derives_base_object": flag}), encoding="utf8")
                if isinstance(flag, str):
                    with self.assertRaises(ValueError):
                        from_probe(p, BP)
                    continue
                data = build(task(), from_probe(p, BP), BP)
                self.assertIs(data["derives_base_object"], flag)
                self.assertEqual(data["record"]["scope"], "unresolved" if flag is False else "target")
                self.assertIn("BP_Bottle.png", "".join(data["findings"]))

    def test_snapshot_and_output(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            f = root / "index.json"
            f.write_text(json.dumps({"items": [dict(CAP, cls="Blueprint", thumb="../bad.png")]}))
            item = from_snapshot(root, BP)
            self.assertFalse(item.get("thumb"))
            data = build({}, item, BP)
            self.assertEqual(data["scope"], "standalone")
            output(data, root)
            output(data, root)
            self.assertTrue((root / "interaction.json").is_file())
            with self.assertRaises(ValueError):
                output({**data, "title": "changed"}, root)

    def test_distinguish_actions(self):
        self.assertEqual(set(infer_actions({"name": "BP_Chair", "evidence": {"sit": ["AM_Sit"]}})),
                         {"Sit", "Stand"})
        self.assertIn("Open", infer_actions({"name": "BP_Door", "evidence": {"open": ["x"]}}))
        self.assertNotIn("Open", infer_actions({"name": "BP_Cup", "components": ["PhysicsConstraintComponent"]}))


if __name__ == "__main__":
    unittest.main()

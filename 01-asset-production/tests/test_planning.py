"""Exercise the planning contract in throwaway workspaces, including receipt replay."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from dispatch import Flow, check_evidence, init, load, plan_task, planning, save, update

EXAMPLE = ROOT.parent / "03-asset-planning" / "examples" / "WashingMachine_001"


class Planning(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.brief = load(EXAMPLE / "brief.json")
        self.design = load(EXAMPLE / "design.json")
        draft = self.root / "draft.json"
        save(draft, planning.draft(self.brief))
        self.task = Path(init(draft, self.root)["task"])
        self.plan = self.task.parent / "source" / "plan.json"
        self.out = self.plan.with_name("plan.result.json")

    def submit(self):
        return update(self.task, load(self.out))

    def test_draft_and_dry_run(self):
        planning.PLAN.check_schema(planning.SCHEMA)
        original = self.task.read_bytes()
        plan = plan_task(self.task, self.design)
        self.assertFalse(self.plan.exists())
        self.assertEqual(original, self.task.read_bytes())
        self.assertEqual(plan["strategy"], "pending_search")
        self.assertEqual(len(plan["delivery"]["models"]), 3)
        self.assertIn("interaction.LoadClothes", plan["quality"]["ue_checks"])
        bp = plan["delivery"]["target"]["ue"]["blueprint"].rsplit("/", 1)[-1]
        info = plan["delivery"]["interaction"]
        self.assertEqual(info["thumbnail"], {"file": bp + ".png", "width": 512, "height": 512, "transparent": True})
        self.assertEqual(info["annotation"], bp + ".json")
        self.assertNotIn("publish", [s["stage"] for s in plan["steps"]])
        self.assertIn("02-interaction/03-containers.md", plan["standards"])

    def test_incomplete_request_no_hidden_authorization(self):
        without_budget = deepcopy(self.brief)
        del without_budget["requirements"]["max_triangles"]
        with self.assertRaises(ValueError):
            Flow(planning.draft(without_budget))
        with self.assertRaises(ValueError):
            planning.draft({**self.brief, "history": []})
        with self.assertRaises(ValueError):
            Flow(planning.draft({**self.brief, "target": {}}))
        task = planning.draft(self.brief)
        self.assertFalse(task["target"]["publish"])

    def test_static_route(self):
        plan = plan_task(ROOT / "assets" / "task.json")
        self.assertEqual(plan["strategy"], "create")
        self.assertEqual([s["stage"] for s in plan["steps"]],
                         ["model", "texture", "file_check", "final_review"])
        self.assertEqual(plan["quality"]["ue_checks"], [])

    def test_unknown_spec_or_missing_method(self):
        for field in ("parts", "interactions"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                design = deepcopy(self.design)
                design[field].popitem()
                plan_task(self.task, design, write=True)
        for spec in ("not-here/not-found.md", "../outside.md"):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                plan_task(self.task, {**self.design, "extra_specs": [spec]}, write=True)
        self.assertFalse(self.plan.exists())

    def test_reject_invalid_reports_without_state_change(self):
        plan_task(self.task, self.design, write=True)
        original = self.task.read_bytes()
        for data in ["{}", "not json", "[]", '{"task_id":1,"task_id":2}']:
            self.plan.write_text(data, encoding="utf-8")
            with self.assertRaises(ValueError):
                self.submit()
            self.assertEqual(original, self.task.read_bytes())
        for paths in (["source/other.json"], ["source/plan.json", "source/other.json"]):
            with self.assertRaises(ValueError):
                update(self.task, {**load(self.out), "outputs": paths})

    def test_mismatch_cannot_pass(self):
        plan_task(self.task, self.design, write=True)
        base = load(self.plan)
        mutations = [
            ("task_id", "Other"), ("revision", 1), ("input_hash", "f"*64),
            ("spec_revision", "1"*40), ("strategy", "create"),
            ("delivery.models", base["delivery"]["models"][:-1]), ("delivery.textures", {}),
            ("delivery.target.publish", 0), ("asset.version", True),
            ("quality.actions", {}), ("quality.lod0_total_max", 999999),
            ("quality.ue_checks", []), ("design.interactions", {}),
            ("steps", list(reversed(base["steps"]))),
        ]
        for key, value in mutations:
            plan = deepcopy(base)
            dest = plan
            parts = key.split(".")
            for part in parts[:-1]:
                dest = dest[part]
            dest[parts[-1]] = value
            save(self.plan, plan)
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.submit()
        self.assertEqual(load(self.task)["state"]["revision"], 0)

    def test_idempotent_draft_and_replay(self):
        result = plan_task(self.task, self.design, write=True)
        self.assertEqual(result, plan_task(self.task, self.design, write=True))
        with self.assertRaises(ValueError):
            plan_task(self.task, write=True)
        self.assertEqual(self.submit()["stage"], "search")
        with self.assertRaises(ValueError):
            self.submit()
        with self.assertRaises(ValueError):
            plan_task(self.task, write=True)
        flow = Flow(load(self.task))
        check_evidence(self.task.parent, flow)
        self.plan.write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            check_evidence(self.task.parent, flow)

    def test_replanning_preserves_original(self):
        plan_task(self.task, self.design, write=True)
        self.submit()
        original = self.plan.read_bytes()
        receipt = {"task_id": self.brief["task_id"], "stage": "search", "module": "asset-search",
                   "actor": "tester", "summary": "重新规划", "outcome": "blocked", "revision": 1}
        update(self.task, receipt)
        update(self.task, {**receipt, "module": "human", "outcome": "resumed", "revision": 2,
                           "restart_from": "plan"}, human=True)
        reply = plan_task(self.task, self.design, write=True)
        self.assertEqual(load(Path(reply["result"]))["outputs"], ["source/r3/plan.json"])
        self.assertEqual(self.plan.read_bytes(), original)
        self.assertEqual(update(self.task, load(Path(reply["result"])))["stage"], "search")
        check_evidence(self.task.parent, Flow(load(self.task)))


if __name__ == "__main__":
    unittest.main()

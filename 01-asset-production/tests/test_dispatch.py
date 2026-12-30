"""Local coordination tests. Files are small synthetic fixtures, not real 3D validation."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from dispatch import Flow, check_evidence, init, load, lock, save, update
from flow import OWNERS, TASK, SCHEMA, plan_path
import planning
import bp_delivery
import pipeline_audit
import ue_review

CHAIR = ROOT / "assets" / "task.json"


def water_fixture():
    # Keep tests independent of live workspaces and their review history.
    task = load(CHAIR)
    task["task_id"] = "WaterTest_001"
    task["workflow"].update(search=True, concept_review=True)
    task["requirements"].update(
        parts=[{"mesh": "SM_TongWater_Body", "pivot": "base"},
               {"mesh": "SM_TongWater_Cap", "pivot": "center"}],
        textures=["T_TongWater_D", "T_TongWater_N", "T_TongWater_ORM", "T_TongWater_Mask"],
        interactions={"Grab": "grab", "RemoveCap": "open"}, max_triangles=3000)
    task["target"].update(annotation=True, ue={
        "project": "Test", "prefab": "/Game/TongWorld/Prefab/Test",
        "master_material": "/Game/TongWorld/Materials/M_PBR", "instances": ["MI_TongWater"],
        "blueprint": "/Game/TongWorld/Blueprints/Object/BP_TongWater"})
    return task


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        # Synthetic fixture names may already be used in a developer's real project.
        registry = patch("asset_names.lookup", return_value=("live", "测试工程", {}))
        registry.start()
        self.addCleanup(registry.stop)
        self.create()


    def test_conflict_blocks_new_assets_only(self):
        def occupied(keys):
            return "live", "测试工程", {k:["/Game/Old/" + k] for k in keys}
        with patch("asset_names.lookup", side_effect=occupied):
            target = self.root / "new"
            with self.assertRaisesRegex(ValueError, "SM_Chair_01"):
                init(CHAIR, target)
            self.assertFalse(target.exists())
            draft = self.root / "water.json"
            save(draft, water_fixture())
            pending = init(draft, target)
            self.assertTrue(pending["name_check"]["rows"][0]["paths"])
            self.create(water_fixture())
            self.step()
            before = self.path.read_bytes()
            with self.assertRaisesRegex(ValueError, "BP_TongWater"):
                self.step(strategy="create")
            self.assertEqual(self.path.read_bytes(), before)

    def create(self, template=CHAIR, **policy):
        task = load(template) if isinstance(template, Path) else template
        task["workflow"].update(policy)
        task["state"] = {"revision": 0, "status": "ready", "stage": "plan"}
        task["history"] = []
        self.path = self.root / task["task_id"] / "task.json"
        self.path.parent.mkdir(exist_ok=True)
        save(self.path, task)
        self.req = task["requirements"]

    def flow(self):
        return Flow(load(self.path))

    def files(self, folder, names):
        return [f"{folder}/r{self.flow().revision}/{name}" for name in names]

    def models(self):
        return self.files("models", [p["mesh"] + ".fbx" for p in self.req["parts"]])

    def textures(self):
        return self.files("textures", [t + ".png" for t in self.req["textures"]])

    def receipt(self, outcome="done", **data):
        flow = self.flow()
        current = flow.describe()
        result = {k: current[k] for k in ("task_id", "revision", "stage", "module")}
        result.update(actor="test", outcome=outcome, summary="测试回执")
        if outcome in ("done", "failed"):
            stage = flow.stage
            if stage == "plan":
                result["outputs"] = [plan_path(flow.revision)]
            elif stage == "model":
                result["outputs"] = self.models()
            elif stage == "texture":
                result["outputs"] = self.textures()
            elif stage == "interaction":
                delivery = current["interaction_delivery"]
                result["outputs"] = delivery["outputs"]
            elif stage == "concept":
                result["outputs"] = self.files("concept", ["view.png"])
            else:
                d = "output" if stage == "publish" else "validation" if stage in (
                    "file_check", "ue_check", "repair") else "source"
                result["outputs"] = self.files(d, [stage + ".json"])
            if stage == "repair" and flow.repair_gate == "file_check":
                result["outputs"] += self.models() + self.textures()
            if flow.checks() and outcome == "done":
                result["checks"] = dict.fromkeys(flow.checks(), True)
                if stage == "file_check":
                    result["triangles"] = dict.fromkeys(flow.meshes, 100)
        result.update(data)
        return result

    def step(self, outcome="done", **kwargs):
        r = self.receipt(outcome, **kwargs)
        if r["stage"] == "file_check" and outcome in ("done", "failed"):
            # Only replace Blender I/O for synthetic fixtures. The report and receipt
            # pass through production rules, including a second independent evaluation.
            def measure(files, _):
                values = {}
                for name in files:
                    if name.endswith(".fbx"):
                        count = r.get("triangles", {}).get(Path(name).stem, 100)
                        values[name] = {"meshes": [{"name": Path(name).stem, "vertices": 50,
                            "triangles": count, "size_cm": [1, 2, 3], "scale": [1, 1, 1],
                            "loose": int(outcome == "failed"), "uv_layers": 1, "uv_overlap": 0,
                            "uv_outside": 0, "uv_degenerate": 0}]}
                    else:
                        values[name] = {"width": 2048, "height": 2048, "channels": 3, "depth": 24}
                return values
            with patch("file_audit.probe", side_effect=measure):
                report = pipeline_audit.inspect(self.path.parent, self.flow())
                output = self.path.parent / r["outputs"][0]
                output.parent.mkdir(parents=True, exist_ok=True)
                save(output, report)
                if outcome == "failed":
                    r.update(pipeline_audit.receipt(report))
                return update(self.path, r)
        for name in r.get("outputs", []):
            f = self.path.parent / name
            f.parent.mkdir(parents=True, exist_ok=True)
            if r["stage"] == "plan":
                save(f, planning.build(self.flow(), OWNERS))
            elif r["stage"] == "interaction" and outcome == "done":
                from PIL import Image
                package = self.flow().target["ue"]["blueprint"]
                if f.name == "components.json":
                    save(f, {"blueprint": package, "derives_base_object": True})
                elif f.suffix == ".png":
                    image = Image.new("RGBA", (512, 512))
                    image.putpixel((256, 256), (200, 101, 11, 255))
                    image.save(f)
                else:
                    save(f, bp_delivery.metadata_for(package, "bottle", "bottle"))
            elif r["stage"] == "ue_check" and outcome in ("done", "failed"):
                report = ue_review.required_record(self.flow())
                report.update(tester="test", build="fixture")
                for k in report["checks"]:
                    ok = outcome == "done" or k != "collision"
                    report["checks"][k] = {"status": "passed" if ok else "failed", "actual": "测试用例"}
                save(f, report)
                r.setdefault("checks", ue_review.validate_record(self.flow(), report))
            elif not f.exists():
                f.write_text("test", encoding="utf-8")
        return update(self.path, r, human=r["module"] == "human")

    def to_file_check(self):
        self.step()
        self.step()
        self.step()
        self.assertEqual(self.flow().stage, "file_check")

    def to_interaction(self):
        self.create(water_fixture())
        self.step()
        self.step(strategy="create")
        self.step()
        self.assertEqual(self.flow().state()["status"], "waiting_review")
        self.step("approved")
        self.step()
        self.step()
        self.step(triangles={"SM_TongWater_Body": 2554, "SM_TongWater_Cap": 432})
        self.step()
        self.assertEqual(self.flow().stage, "interaction")

    def water(self):
        self.to_interaction()
        self.step()
        self.step()
        self.assertEqual(self.flow().stage, "ue_check")

    def test_interaction_delivery_is_required_before_annotation(self):
        self.to_interaction()
        before = self.path.read_bytes()
        for missing in self.receipt()["outputs"]:
            keep = [f for f in self.receipt()["outputs"] if f != missing]
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, "交互交付"):
                self.step(outputs=keep)
        r = self.receipt()
        image, metadata, probe = (self.path.parent / f for f in r["outputs"])
        wrong = self.path.parent / "preview/r0" / image.name
        wrong.parent.mkdir(exist_ok=True, parents=True)
        wrong.write_bytes(image.read_bytes())
        with self.assertRaisesRegex(ValueError, "当前修订"):
            update(self.path, {**r, "outputs": ["preview/r0/" + image.name, *r["outputs"][1:]]})
        fields = load(probe)
        for flag in (False, None):
            save(probe, {**fields, "derives_base_object": flag})
            with self.assertRaisesRegex(ValueError, "BaseObject"):
                update(self.path, r)
        save(probe, fields)
        meta = load(metadata)
        save(metadata, {"BP_Other": {}})
        with self.assertRaisesRegex(ValueError, "顶层"):
            update(self.path, r)
        save(metadata, meta)
        image.write_bytes(b"not a PNG")
        with self.assertRaisesRegex(ValueError, "PNG"):
            update(self.path, r)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.step()["stage"], "annotate")
        image.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "交付文件已变化"):
            self.step()


    def test_schema_and_init_no_overwrite(self):
        TASK.check_schema(SCHEMA)
        target = self.root / "new"
        info = init(CHAIR, target)
        self.assertTrue((Path(info["task"]).parent / "validation").is_dir())
        with self.assertRaises(FileExistsError):
            init(CHAIR, target)

    def test_full_water_flow(self):
        self.water()
        with self.assertRaises(ValueError):
            self.step(checks={"scale": True, "materials": True, "dependencies": True, "collision": True})
        self.step()
        self.assertEqual(self.step("approved")["status"], "completed")
        check_evidence(self.path.parent, self.flow())

    def test_ue_review_record_and_receipt(self):
        from copy import deepcopy
        from dispatch import ue_check
        self.water()
        report = ue_check(self.path)
        report.update(tester="test", build="fixture")
        entry = self.root / "review.json"
        for row in report["checks"].values():
            row.update(status="passed", actual="测试用例")
        for field, invalid in (("scope", "reference"), ("revision", -1), ("build", ""),
                               ("blueprint", "/Game/BP_Old"), ("input_hash", "a" * 64)):
            save(entry, {**report, field: invalid})
            with self.assertRaises(ValueError):
                ue_check(self.path, entry, write=True)
        for status, note in (("pending", ""), ("passed", " ")):
            bad = deepcopy(report)
            bad["checks"]["interaction.Grab"].update(status=status, actual=note)
            save(entry, bad)
            with self.assertRaises(ValueError):
                ue_check(self.path, entry, write=True)
        save(entry, report)
        saved = ue_check(self.path, entry, write=True)
        self.assertEqual(self.flow().stage, "ue_check")
        receipt = load(Path(saved["result"]))
        altered = deepcopy(report)
        altered["checks"]["interaction.Grab"]["status"] = "failed"
        save(Path(saved["json"]), altered)
        with self.assertRaises(ValueError):
            update(self.path, receipt)
        self.assertEqual(ue_review.receipt(self.flow(), altered)["outcome"], "failed")
        save(Path(saved["json"]), report)
        self.assertEqual(update(self.path, receipt)["stage"], "final_review")

    def test_budget_multiple_parts_and_required_ue(self):
        t = water_fixture()
        t["target"]["ue"] = None
        with self.assertRaises(ValueError):
            Flow(t)
        self.create(water_fixture())
        self.step()
        self.step(strategy="reuse", source="Library/TongWater", outputs=self.models() + self.textures())
        self.step()
        self.assertEqual(self.step("approved")["stage"], "file_check")
        with self.assertRaises(ValueError):
            self.step(triangles={"SM_TongWater_Cap": 432})
        with self.assertRaises(ValueError):
            self.step(triangles={"SM_TongWater_Body": 2569, "SM_TongWater_Cap": 432})
        self.assertEqual(self.step(triangles={"SM_TongWater_Body": 2568, "SM_TongWater_Cap": 432})["stage"], "ue_import")

    def test_failure_and_retry_limit(self):
        self.to_file_check()
        self.assertEqual(self.step("failed", auto_fix=True)["stage"], "repair")
        with self.assertRaises(ValueError):
            self.step(outputs=["validation/fix.json"])
        self.assertEqual(self.step()["stage"], "file_check")
        self.assertEqual(self.step("failed", auto_fix=True)["status"], "blocked")
        with self.assertRaises(ValueError):
            self.step("resumed", restart_from="final_review")
        active = self.step("resumed", restart_from="model")["active_outputs"]
        self.assertEqual(set(active), {"plan"})
        self.step()
        self.step()
        self.assertEqual(self.step("failed", auto_fix=True)["status"], "blocked")

    def test_ue_repair_rechecks_same_gate(self):
        self.water()
        self.step("failed", auto_fix=True)
        self.assertEqual(self.step()["stage"], "ue_check")
        self.assertEqual(self.step()["stage"], "final_review")

    def test_manual_return_invalidates_downstream(self):
        self.to_file_check()
        self.step()
        with self.assertRaises(ValueError):
            update(self.path, self.receipt("approved"))
        self.step("rejected")
        self.step("resumed", restart_from="texture")
        self.assertEqual(set(self.flow().active), {"plan", "model"})
        self.assertEqual(self.step()["stage"], "file_check")
        self.step()
        self.assertEqual(self.step("approved")["stage"], "done")

    def test_publish_only_after_human_approval(self):
        t = load(self.path)
        t["target"]["publish"] = True
        save(self.path, t)
        self.to_file_check()
        self.step()
        with self.assertRaises(ValueError):
            update(self.path, self.receipt(stage="publish", module="asset-publish"))
        self.assertEqual(self.step("approved")["stage"], "publish")
        self.assertEqual(self.step()["status"], "completed")

    def test_adapt_requires_source(self):
        self.create(search=True)
        self.step()
        with self.assertRaises(ValueError):
            self.step(strategy="adapt")
        self.assertEqual(self.step(strategy="adapt", source="Chair/v2")["stage"], "model")

    def test_bad_file_lists(self):
        self.step()
        with self.assertRaises(ValueError):
            self.step(outputs=["models/SM_Chair_1.fbx"])
        self.step()
        with self.assertRaises(ValueError):
            self.step(outputs=["textures/T_Chair_01_BC.png", *self.textures()[1:]])
        self.step()
        with self.assertRaises(ValueError):
            self.step(checks={"uv": False})
        with self.assertRaises(ValueError):
            self.step(triangles={"SM_Chair_01": 5001})
        self.assertEqual(self.step(triangles={"SM_Chair_01": 5000})["stage"], "final_review")

    def test_blocked_step_and_repair_snapshot(self):
        self.step("blocked")
        self.assertEqual(self.step("resumed", restart_from="plan")["stage"], "plan")
        self.to_file_check()
        self.step("failed", auto_fix=True)
        info = self.step()
        self.assertNotIn("model", info["active_outputs"])
        self.assertNotIn("texture", info["active_outputs"])
        self.assertIn("file_check:repair", info["active_outputs"])
        self.assertEqual(self.step()["stage"], "final_review")

    def test_invalid_input_and_no_texture(self):
        t = load(self.path)
        t["requirements"]["parts"].append({"mesh": "SM_Chair_01", "pivot": "center"})
        with self.assertRaises(ValueError):
            Flow(t)
        t["requirements"]["parts"].pop()
        t["requirements"]["textures"] = []
        save(self.path, t)
        self.step()
        self.assertEqual(self.step()["stage"], "file_check")

    def test_stale_receipt_invalid_module_and_lock(self):
        r = self.receipt()
        with lock(self.path), self.assertRaises(ValueError):
            update(self.path, r)
        with self.assertRaises(ValueError):
            update(self.path, {**r, "module": "asset-validation"})
        self.step()
        snapshot = self.path.read_bytes()
        with self.assertRaises(ValueError):
            update(self.path, r)
        self.assertEqual(self.path.read_bytes(), snapshot)

    def test_path_escape_missing_files_and_empty_files(self):
        for path in ("../x", "D:/x", "/x", "source/../x", "source/x. /x", "source/CON.txt", "source/x"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                update(self.path, self.receipt(outputs=[path]))
        (self.path.parent / "source").mkdir()
        with self.assertRaises(ValueError):
            update(self.path, self.receipt())
        (self.path.parent / "source/plan.json").touch()
        with self.assertRaises(ValueError):
            update(self.path, self.receipt())
        self.assertEqual(self.flow().revision, 0)

    def test_modified_evidence_does_not_pass_review(self):
        self.to_file_check()
        self.step()
        evidence = next(iter(self.flow().active["model"]["files"]))
        (self.path.parent / evidence).write_text("changed", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.step("approved")
        self.step("rejected")
        self.step("resumed", restart_from="model")
        self.assertEqual(self.flow().stage, "model")

    def test_history_and_input_cannot_drift(self):
        self.step()
        t = load(self.path)
        t["state"]["stage"] = "final_review"
        with self.assertRaises(ValueError):
            Flow(t)
        t = load(self.path)
        t["asset"]["brief"] = "other request"
        with self.assertRaises(ValueError):
            Flow(t)
        self.path.write_text('{"x": 1, "x": 2}', encoding="utf-8")
        with self.assertRaises(ValueError):
            load(self.path)


if __name__ == "__main__":
    unittest.main()

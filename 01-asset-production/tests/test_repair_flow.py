"""Exercise the file repair gate, replacing only Blender's file I/O with tiny fixtures."""
from pathlib import Path
import json
import unittest
from unittest.mock import patch

import test_dispatch
from dispatch import inspect_task, load, repair_task, update
import repair
import repair_pipeline


class FileRepair(unittest.TestCase):
    def setUp(self):
        self.job = test_dispatch.Workflow()
        self.job.setUp()
        self.addCleanup(self.job.doCleanups)
        self.job.to_file_check()
        self.path = self.job.path
        self.root = self.path.parent
        self.job.step("failed")
        self.assertEqual(self.job.flow().stage, "repair")
        self.originals = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        worker = patch.object(repair, "process", side_effect=self.clean)
        self.worker = worker.start()
        self.addCleanup(worker.stop)
        probe = patch("file_audit.probe", side_effect=self.measure)
        self.probe = probe.start()
        self.addCleanup(probe.stop)

    def clean(self, jobs, tmp, preferred):
        self.assertEqual([j["kind"] for j in jobs], ["loose"])
        job = jobs[0]
        self.assertEqual(Path(job["inputs"][0]).read_bytes(), b"test")
        Path(job["output"]).write_bytes(b"clean")
        return {job["output"]: "清理 1 个孤立顶点"}

    def measure(self, files, preferred):
        rows = {}
        for name, path in files.items():
            if name.endswith(".fbx"):
                self.assertEqual(path.read_bytes(), b"clean")
                rows[name] = {"meshes": [{"name": Path(name).stem, "vertices": 49,
                    "triangles": 100, "size_cm": [1, 2, 3], "scale": [1, 1, 1],
                    "degenerate": 0, "duplicates": 0, "non_manifold": 0,
                    "loose": 0, "uv_layers": 1, "uv_overlap": 0,
                    "uv_outside": 0, "uv_degenerate": 0}]}
            else:
                rows[name] = {"width": 2048, "height": 2048, "channels": 3, "depth": 24}
        return rows

    def test_preview_execute_apply_and_recheck(self):
        preview = repair_task(self.path)
        self.assertEqual([a["kind"] for a in preview["actions"]], ["loose"])
        self.worker.assert_not_called()
        self.assertEqual(self.originals, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        result = repair_task(self.path, write=True)
        receipt = load(Path(result["result"]))
        self.assertEqual(result["outcome"], "done")
        self.assertEqual(self.job.flow().stage, "repair")
        for original, data in self.originals.items():
            self.assertEqual(original.read_bytes(), data)
        with self.assertRaises(ValueError):
            repair_task(self.path, write=True)
        self.worker.assert_called_once()
        info = update(self.path, receipt)
        self.assertEqual(info["stage"], "file_check")
        active = info["active_outputs"]["file_check:repair"]
        self.assertEqual(len(active), 5)
        self.assertEqual(len([p for p in active if p.startswith("textures/")]), 3)
        self.assertNotIn("model", info["active_outputs"])
        self.assertNotIn("texture", info["active_outputs"])
        with self.assertRaises(ValueError):
            update(self.path, receipt)
        review = inspect_task(self.path, write=True)
        self.assertEqual(review["status"], "pass")
        self.assertEqual(update(self.path, load(Path(review["result"])))["stage"], "final_review")
        self.assertEqual(self.probe.call_count, 3)  # staging, registered set, independent receipt verification

    def test_unchanged_uv_advice_can_survive_loose_cleanup(self):
        note = {"group": "uv", "code": "uv_utilization", "severity": "warning"}
        before = {"issues": [{"code": "loose"}, note], "inputs": {"a": "old"},
                  "measurements": {"a": {"meshes": [{"loose": 1}]}}, "rules": {}, "per_model": {},
                  "uv_utilization": [{"percent": 75}]}
        after = {**before, "status": "review", "issues": [note], "inputs": {"a": "new"}}
        repair_pipeline.check_result(before, after, after["inputs"])
        with self.assertRaises(ValueError):
            repair_pipeline.check_result(before, {**after, "uv_utilization": []}, after["inputs"])
        with self.assertRaises(ValueError):
            repair_pipeline.check_result(before, {**after, "issues": [note, {"code": "uv_overlap"}]},
                                         after["inputs"])

    def test_unexpected_changes_do_not_replace_registered_files(self):
        result = repair_task(self.path, write=True)
        receipt = load(Path(result["result"]))
        for rel in receipt["outputs"]:
            changed = self.root / rel
            old = changed.read_bytes()
            if rel.endswith(".json"):
                changed.write_text(json.dumps({"source": "invalid"}), encoding="utf-8")
            else:
                changed.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                update(self.path, receipt)
            changed.write_bytes(old)
        old_mesh = next(p for p in self.originals if p.suffix == ".fbx")
        old_mesh.write_bytes(b"changed source")
        with self.assertRaises(ValueError):
            update(self.path, receipt)
        self.assertEqual(self.path.read_bytes(), self.originals[self.path])

    def test_repair_rejection_returns_blocked_result_only(self):
        self.worker.side_effect = ValueError("不允许删除悬边")
        result = repair_task(self.path, write=True)
        receipt = load(Path(result["result"]))
        self.assertEqual(receipt["outcome"], "blocked")
        self.assertNotIn("outputs", receipt)
        self.assertEqual(len(list(self.root.rglob("*.fbx"))), 1)
        self.assertEqual(self.job.flow().stage, "repair")
        self.assertEqual(update(self.path, receipt)["status"], "blocked")
        with self.assertRaises(ValueError):
            repair_task(self.path)

    def test_collision_is_not_overwritten(self):
        target = next(iter(repair_task(self.path)["targets"].values()))
        existing = self.root / target
        existing.parent.mkdir(parents=True, exist_ok=True)
        existing.write_bytes(b"do not overwrite")
        with self.assertRaises(ValueError):
            repair_task(self.path, write=True)
        self.assertEqual(existing.read_bytes(), b"do not overwrite")
        self.worker.assert_not_called()


if __name__ == "__main__":
    unittest.main()

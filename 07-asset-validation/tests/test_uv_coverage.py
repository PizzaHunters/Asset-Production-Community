"""UV0 geometry, classification and batch-level checks without Blender."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import pipeline_audit
from file_audit import audit, evaluate, limits
from render_audit import html
from test_validation import mesh
from uv_coverage import Coverage, texture_set, union_percent


def rect(left, right, bottom=0, top=1):
    a, b = (left, bottom), (right, bottom)
    c, d = (right, top), (left, top)
    return [(a, b, c), (a, c, d)]


def report_for(**metrics):
    data = {"SM_Cup.fbx": mesh(**metrics)}
    return evaluate(data, limits())


class Geometry(unittest.TestCase):
    def test_borders_mirrors_and_degenerates(self):
        self.assertEqual(union_percent([]), 0)
        self.assertEqual(union_percent([[(0, 0), (0, 0), (1, 1)]]), 0)
        self.assertEqual(union_percent(rect(-1, 2, -1, 2)), 100)
        self.assertEqual(union_percent(rect(1, 2)), 0)
        self.assertEqual(union_percent(rect(-.4, .7)), 70)
        tri = ((0, 0), (1, 0), (0, 1))
        self.assertEqual(union_percent([tri, tri[::-1], tri]), 50)
        self.assertEqual(union_percent([tri, ((0, 0), (1, 0), (1, 1))]), 75)

    def test_cross_file_union_and_independent_sets(self):
        batch = Coverage()
        a, b = mesh(), mesh()
        batch.measure(a["meshes"][0], {"T_Cup": rect(0, .65)})
        batch.measure(b["meshes"][0], {"t_cup": rect(.45, .8), "T_Box": rect(.1, .6)})
        batch.finish()
        result = evaluate({"SM_A.fbx": a, "SM_B.fbx": b}, limits())
        cup, box = result["uv_utilization"]
        self.assertEqual((cup["percent"], box["percent"]), (80, 50))
        self.assertEqual([m["percent"] for m in cup["members"]], [65, 35])
        self.assertEqual([i["file"] for i in result["issues"]], ["T_Box"])
        self.assertEqual(result["status"], "fail")

    def test_unlinked_meshes_not_pooled(self):
        batch = Coverage()
        a, b = mesh(), mesh()
        batch.measure(a["meshes"][0], {None: rect(0, .5)})
        batch.measure(b["meshes"][0], {None: rect(.5, 1)})
        batch.finish()
        result = evaluate({"SM_A.fbx": a, "SM_B.fbx": b}, limits())
        self.assertEqual(result["errors"], 2)

    def test_partial_material_links_need_review_instead_of_a_false_failure(self):
        batch = Coverage()
        a = mesh()
        batch.measure(a["meshes"][0], {"T_Cup": rect(0, .65), None: rect(.65, .85)})
        batch.finish()
        result = evaluate({"SM_Cup.fbx": a}, limits())
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["errors"], 0)
        self.assertEqual({i["code"] for i in result["issues"]}, {"uv_assignment"})

    def test_group_names(self):
        self.assertEqual(texture_set(["T_Cup_D.png", "T_Cup_ORM.tga.001"]), "T_Cup")
        self.assertEqual(texture_set(["T_Cup_D.png", "T_CUP_N.png"]), "T_Cup")
        self.assertIsNone(texture_set(["T_Cup_D.png", "T_Wall_N.png"]))
        self.assertIsNone(texture_set(["UVGrid.png"]))

    def test_over_budget_never_reports_partial_coverage(self):
        with patch("uv_coverage.MAX_WORK", 0):
            self.assertIsNone(union_percent(rect(0, 1)))
        batch = Coverage()
        a, b = {}, {}
        with patch("uv_coverage.MAX_STORED", 2):
            batch.measure(a, {"T_Cup": rect(0, .9)})
            batch.measure(b, {"T_Cup": rect(.9, 1)})
        batch.finish()
        self.assertIsNone(a["uv_sets"][0]["percent"])
        self.assertIsNone(b["uv_sets"][0]["percent"])


class Decisions(unittest.TestCase):
    def test_boundary_and_pipeline_outcome(self):
        for value, status, outcome in [(0, "fail", "failed"), (69.99, "fail", "failed"),
                (70, "review", "done"), (79.99, "review", "done"), (80, "pass", "done"),
                (100, "pass", "done"), (None, "incomplete", "blocked")]:
            with self.subTest(percent=value):
                actual = union_percent(rect(0, value / 100)) if value is not None else None
                result = report_for(uv_utilization=actual)
                result["scope"] = {"task_id": "Cup", "revision": 0}
                self.assertEqual(result["status"], status)
                self.assertEqual(result["checks"]["uv"], outcome == "done")
                self.assertEqual(pipeline_audit.receipt(result)["outcome"], outcome)
                self.assertFalse(pipeline_audit.receipt(result).get("auto_fix"))

    def test_low_coverage_never_auto_repacked(self):
        self.assertTrue(pipeline_audit.can_clean_loose(report_for(loose=1, uv_utilization=75)))
        self.assertFalse(pipeline_audit.can_clean_loose(report_for(loose=1, uv_utilization=65)))
        self.assertFalse(pipeline_audit.can_clean_loose(report_for(loose=1, uv_overlap=1, uv_utilization=75)))
        self.assertEqual(report_for(uv_layers=0)["issues"][0]["code"], "no_uv")

    def test_html_shows_all_outcomes_and_older_reports(self):
        for value, label in [(69, "不合格"), (70, "建议优化"), (80, "达到推荐值"), (None, "未测")]:
            with patch("file_audit.probe", return_value={"SM_Cup.fbx": mesh(uv_utilization=value)}):
                report = audit({}, limits())
            page = html(report, "Cup", "test")
            self.assertIn(label, page)
            self.assertIn("70% / 80%", page)
            if value is not None:
                self.assertIn(f"{value}%", page)
            report.pop("uv_utilization")
            self.assertIn("UV0 利用率未测", html(report, "Cup", "test"))


if __name__ == "__main__":
    unittest.main()

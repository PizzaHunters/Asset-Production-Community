"""Use a local report and fake paths. No file dialog, browser or editor is opened."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import workbench as wb
from hubrepair import repair


class RepairSessionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        registry = patch("asset_names.lookup", return_value=("live", "测试工程", {}))
        registry.start()
        self.addCleanup(registry.stop)
        home = patch.object(Path, "home", return_value=self.root)
        home.start()
        self.addCleanup(home.stop)
        self.asset = self.root / "input"
        self.asset.mkdir()
        self.page = self.root / "Documents/TongSIM-Validation/check_sample/report.html"
        self.page.parent.mkdir(parents=True)
        self.page.write_text("<p>Sample</p>")
        f = self.asset / "T_Chair_BC.png"
        f.write_bytes(b"sample")
        self.report = {"rules": repair.limits(), "measurements": {f.name: {"channels": 3}},
                       "submission": "Chair", "triangles": 0, "issues": [], "errors": 1,
                       "inputs": {f.name: repair.digest(f)}, "warnings": 0, "incomplete": 0, "status": "fail"}
        repair.save(self.page.with_suffix(".json"), self.report)
        self.ws = wb.Workspace(self.root)
        self.key = self.ws.refresh()["reports"][0]["key"]

    def preview(self):
        data = self.ws.request("repair-preview", {"key": self.key})
        self.assertTrue(data["actions"][0]["confirm"])
        return {"key": self.key, "selected": [data["actions"][0]["id"]], "version": data["version"]}

    def test_no_direct_path_or_stale_report(self):
        req = self.preview()
        with self.assertRaises(ValueError):
            self.ws.request("repair-apply", dict(req, source=str(self.asset)))
        repair.save(self.page.with_suffix(".json"), dict(self.report, errors=0))
        with self.assertRaisesRegex(ValueError, "重新预览"):
            self.ws.request("repair-apply", req)

    def test_reopen_requires_original_and_does_not_allow_replay(self):
        req = self.preview()
        with self.assertRaises(ValueError):
            self.ws.request("repair-apply", req)
        with patch.object(wb, "choose", return_value=str(self.asset)):
            req["source"] = self.ws.request("pick", {"kind": "folder"})["key"]
        with patch("hubrepair.repair.execute", return_value={"repair": {}}) as run:
            result = self.ws.request("repair-apply", req)
            self.assertTrue(Path(result["path"]).is_relative_to(self.page.parent.parent))
            with self.assertRaises(ValueError):
                self.ws.request("repair-apply", req)
            run.assert_called_once()

    def test_no_blueprint_and_no_arbitrary_client_dest(self):
        with self.assertRaises(ValueError):
            self.ws.request("repair-preview", {"key": "not-a-qc-report"})
        self.ws.repairs.bind(self.page, self.asset)
        req = self.preview()
        with patch("hubrepair.repair.execute", return_value={"repair": {}}) as run:
            result = self.ws.request("repair-apply", dict(req, output=str(self.asset), actions=["arbitrary"]))
            args = run.call_args.args
            self.assertEqual(args[2], req["selected"])
            self.assertFalse(args[3].is_relative_to(self.asset))
            self.assertEqual(Path(result["path"]).parent, args[3])

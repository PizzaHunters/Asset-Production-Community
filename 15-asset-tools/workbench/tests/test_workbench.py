"""Workbench smoke tests using an isolated repository, profile, and loopback port."""
from http.client import HTTPConnection
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hubdata
import hubrun
import workbench as wb


class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        path = tempfile.TemporaryDirectory()
        self.addCleanup(path.cleanup)
        self.root = Path(path.name).resolve()
        home = patch.object(Path, "home", return_value=self.root / "home")
        home.start()
        self.addCleanup(home.stop)
        self.ws = wb.Workspace(self.root)
        self.task = self.write("16-asset-workspace/A/task.json", {
            "task_id": "A", "asset": {"display_name": "椅子", "brief": "可坐"},
            "state": {"stage": "plan", "status": "ready", "revision": 2}})
        self.write("02-asset-specification/01-asset-standards/01.md", "# 命名规范")
        self.write("10-asset-interaction/local/A/index.html", "<h1>BP</h1>")
        self.write("10-asset-interaction/local/A/interaction.json", {
            "scope": "reference", "blueprint": "/Game/BP_Chair",
            "items": [{"key": "interaction.sit"}, {"key": "collision"}]})

    def write(self, name, body):
        file = self.root / name
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text(body if isinstance(body, str) else json.dumps(body), encoding="utf-8")
        return file

    def test_inventory(self):
        self.write("16-asset-workspace/bad/task.json", "{")
        self.write("04-asset-search/local/TongSIM/index.html", "catalog")
        self.write("04-asset-search/local/TongSIM/index.json", {"stats": {"total": 52}})
        qc = "home/Documents/TongSIM-Validation/check_123/report."
        self.write(qc + "html", "report")
        self.write(qc + "json", {"status": "fail", "errors": 1, "warnings": 0, "triangles": 3500})
        self.write("10-asset-interaction/local/partial/index.html", "missing metadata")
        data = hubdata.scan(self.root)
        self.assertEqual([t["name"] for t in data["tasks"]], ["椅子"])
        self.assertEqual(data["catalog"]["count"], 52)
        self.assertEqual(data["docs"][0]["name"], "命名规范")
        self.assertEqual({r["kind"]: r["state"] for r in data["reports"]},
                         {"bp": "pending", "qc": "fail"})

    def test_catalog_requires_a_listed_game_blueprint(self):
        self.write("04-asset-search/local/TongSIM/index.html", "<body></body>")
        self.write("04-asset-search/local/TongSIM/index.json", {
            "items": [{"path": "/Game/SM_A", "kind": "mesh"}, {"path": "/Game/BP_A", "kind": "object"}]})
        token = self.ws.refresh()["catalog"]["key"]
        for path in ("/Game/../BP_A", "/Game/SM_A", "/Game/BP_Unknown", "/Plugin/BP_A"):
            with self.assertRaises(ValueError):
                self.ws.request("catalog-bp", {"key": token, "path": path})
        self.assertEqual(self.ws.choices, {})

    def test_pick_and_run_only_use_authorized_keys(self):
        task_key = self.ws.refresh()["tasks"][0]["key"]
        src = str(self.root / "selected.fbx")
        with patch.object(wb, "choose", return_value=src) as pick, patch.object(wb, "run") as run:
            run.return_value = self.root / "report.html"
            picked = self.ws.request("pick", {"kind": "qc", "path": "ignored"})
            pick.assert_called_once_with("qc")
            for case in ({"kind": "qc", "key": src}, {"kind": "bp", "key": picked["key"]},
                         {"kind": "qc", "key": picked["key"], "task": str(self.task)}):
                with self.assertRaises(ValueError):
                    self.ws.request("run", case)
            run.assert_not_called()
            request = {"kind": "qc", "key": picked["key"], "task": task_key,
                       "source": "ignored", "pbr": True, "limit": 3000}
            result = self.ws.request("run", request)
            run.assert_called_once_with(self.root, "qc", src, str(self.task), "3000", True)
            self.assertEqual(result["key"], wb.key(run.return_value))

    def test_cancel_busy_and_failure_release(self):
        with patch.object(wb, "choose", side_effect=[RuntimeError("cancel"), ""]) as pick:
            with self.ws.busy, self.assertRaises(ValueError):
                self.ws.request("pick", {"kind": "folder"})
            with self.assertRaises(RuntimeError):
                self.ws.request("pick", {"kind": "qc"})
            self.assertEqual(self.ws.request("pick", {"kind": "qc"}), {})
            self.assertEqual(pick.call_count, 2)

    def test_resource_scope_and_traversal(self):
        self.write("02-asset-specification/private.png", "outside")
        self.write("02-asset-specification/images/a.js", "not an image")
        pic = self.write("02-asset-specification/images/a.png", "image")
        data = self.ws.refresh()
        doc = data["docs"][0]["key"]
        self.assertEqual(self.ws.request("doc", {"key": doc})["text"], "# 命名规范")
        self.assertEqual(self.ws.resource("image/a.png"), pic)
        for route in ("image/../private.png", "image/a.js", "image/..\\private.png",
                      f"view/{doc}/index.html", "16-asset-workspace/A/task.json"):
            with self.assertRaises(ValueError, msg=route):
                self.ws.resource(route)

    def test_redirected_files_are_not_exposed(self):
        outside = self.write("private/a.png", "outside")
        link = self.write("02-asset-specification/images/ok.png", "valid").parent / "link"
        # Simulate a redirected directory without requiring symlink privileges.
        original = Path.resolve
        def resolve(path, *args, **kwargs):
            if path.is_relative_to(link):
                return outside.parent / path.relative_to(link)
            return original(path, *args, **kwargs)
        with patch.object(Path, "resolve", new=resolve), self.assertRaises(ValueError):
            self.ws.resource("image/link/a.png")

    def test_runner_refuses_untrusted_paths_before_launch(self):
        with patch.object(hubrun.subprocess, "run") as spawn:
            for path in ("", "some.fbx", "//share/asset.fbx", r"\\server\folder\file.fbx",
                         str(self.task), str(self.root / ".." / "a.fbx")):
                with self.assertRaises(ValueError):
                    hubrun.run(self.root, "qc", path)
            spawn.assert_not_called()

    def test_http_session_and_frame_isolation(self):
        server = wb.ThreadingHTTPServer(("127.0.0.1", 0), wb.Handler)
        self.addCleanup(server.server_close)
        server.space, server.base = self.ws, "/local-session/"
        server.host = f"127.0.0.1:{server.server_port}"
        server.origin = "http://" + server.host
        thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        headers = {"X-TongSIM": "desktop", "Origin": server.origin, "Content-Type": "application/json"}

        def request(route, method="POST", body="{}", **fields):
            conn = HTTPConnection(server.host, timeout=4)
            try:
                conn.request(method, route, body, headers | fields)
                response = conn.getresponse()
                return response.status, response.read(), response.headers
            finally:
                conn.close()

        endpoint = server.base + "api/list"
        for fields in ({"Origin": "null"}, {"Host": "test.invalid"},
                       {"X-TongSIM": ""}, {"Content-Type": "text/plain"}):
            self.assertEqual(request(endpoint, body="", **fields)[0], 403)
        self.assertEqual(request("/api/list", body="")[0], 403)
        self.assertEqual(request(endpoint, body="[]")[0], 400)
        self.assertEqual(request(endpoint, body="", **{"Content-Length": "8193"})[0], 400)
        status, body, _ = request(endpoint)
        self.assertEqual(status, 200)
        key = json.loads(body)["reports"][0]["key"]
        status, body, page = request(server.base + f"view/{key}/index.html", "GET", "")
        self.assertEqual((status, body), (200, b"<h1>BP</h1>"))
        self.assertIn("sandbox", page["Content-Security-Policy"])
        self.assertNotIn("allow-same-origin", page["Content-Security-Policy"])
        self.assertEqual(request(server.base + "image/%2e%2e/task.json", "GET", "")[0], 404)


if __name__ == "__main__":
    unittest.main()

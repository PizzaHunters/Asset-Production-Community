"""TongSIM desktop workbench. No installed server or external services required."""
from __future__ import annotations

import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import secrets
import re
import subprocess
import sys
import threading
import time
from urllib.parse import unquote, urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from hubdata import scan
from hubrun import run
sys.path.insert(0, str(HERE.parents[1] / "07-asset-validation" / "scripts"))
import asset_names
from hubrepair import RepairSession

ROOT = HERE.parents[1]
KINDS = {"bp": ("选择交互蓝图", "*.uasset"), "qc": ("选择静态网格", "*.fbx"),
         "task": ("选择生产任务单", "*.json"), "folder": ("选择资产交付文件夹", "")}
# Bind the catalog only while it is served inside the workbench. The offline copy stays unchanged.
CATALOG_BUTTON = """<style>
#useForReview {
    display:block;width:100%;min-height:40px;margin:12px 0 4px;padding:8px 16px;
    color:var(--on,#fff);background:var(--ink,#111);border:0;border-radius:99px;
    font-weight:500;cursor:pointer
}
#useForReview:hover { background:var(--over,#333) }
#useForReview:focus-visible { outline:2px solid var(--text,#252525);outline-offset:4px }
</style><script>
const selectedPath = () => document.querySelector("#detail .path")?.textContent || "";
const showLink = () => {
    const path=selectedPath(), parentBlock=document.querySelector("#detail .path")?.parentElement;
    if(!parentBlock || parentBlock.querySelector("#useForReview") ||
       !path.startsWith("/Game/") || !data.items.some(item => item.path===path && isBP(item.kind)))return;
    const action=document.createElement("button");action.id="useForReview";
    action.textContent="用这个蓝图做交互验收 →";
    action.onclick=()=>window.parent.postMessage({type:"useForReview",path}, "*");
    parentBlock.append(action);
};
if(document.getElementById("detail")){
    new MutationObserver(showLink).observe(document.getElementById("detail"),{childList:true});
    showLink();
}
</script>"""
CREATE = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def dialog(kind):
    import tkinter as tk
    from tkinter import filedialog
    window = tk.Tk()
    window.withdraw()
    try:
        window.attributes("-topmost", True)
        title, pattern = KINDS[kind]
        pick = filedialog.askopenfilename if pattern else filedialog.askdirectory
        args = {"filetypes": [(title, pattern)]} if pattern else {"mustexist": True}
        result = pick(parent=window, title=title, **args)
        print(str(Path(result)) if result else "")
    finally:
        window.destroy()


def choose(kind):
    # The dialog must run on a main thread, never in a worker of an existing Tk app.
    exe = Path(sys.executable).with_name("python.exe") if os.name == "nt" else sys.executable
    proc = subprocess.run([str(exe), "-I", "-B", "-X", "utf8", str(Path(__file__).resolve()), "--pick", kind],
                          capture_output=True, encoding="utf-8", creationflags=CREATE)
    if proc.returncode:
        raise ValueError("无法打开选择窗口，请检查 Python 的 Tk 组件。")
    return proc.stdout.strip()


def key(path):
    return hashlib.sha256(str(path).encode()).hexdigest()[:20]


def inside(folder, relative, extensions):
    if not relative or any(char in relative for char in "\\:\0") or relative.startswith("/"):
        raise ValueError("无效路径")
    path = (folder / relative).resolve()
    if path != folder / relative or not path.is_relative_to(folder) or path.suffix.lower() not in extensions or not path.is_file():
        raise ValueError("文件不存在")
    return path


class Workspace:
    def __init__(self, root):
        self.root = root.resolve()
        self.files = {}
        self.choices = {}
        self.repairs = RepairSession()
        self.mutex = threading.Lock()
        self.busy = threading.Lock()
        self.last = time.monotonic()

    def refresh(self):
        with self.mutex:
            data = scan(self.root)
            files = {}
            for group in ("tasks", "reports", "docs", "catalog"):
                records = data[group] if group != "catalog" else [data[group]] if data[group] else []
                for item in records:
                    p = Path(item["path"])
                    item["key"] = k = key(p)
                    files[k] = (group, p)
            self.files = files
            return data

    def known(self, token, *groups):
        group, path = self.files.get(token, (None, None))
        if group not in groups or not path.is_file() or path.resolve() != path:
            raise ValueError("文件已移动，请刷新列表。")
        return path

    def source(self, token, *kinds):
        if token in self.files and "task" in kinds:
            return str(self.known(token, "tasks"))
        kind, path = self.choices.get(token, (None, None))
        if kind not in kinds:
            raise ValueError("请重新选择文件。")
        return path

    def request(self, action, data):
        self.last = time.monotonic()
        token, kind = data.get("key", ""), data.get("kind", "")
        if action == "heartbeat":
            return {}
        if action == "list":
            return self.refresh()
        if action == "folder":
            path = self.known(token, "tasks", "reports", "docs", "catalog")
            os.startfile(str(path.parent))
            return {}
        if action == "doc":
            path = self.known(token, "docs")
            return {"text": path.read_text(encoding="utf-8-sig"), "path": str(path)}
        if action == "name-check":
            if data.get("task"):
                task = self.known(data["task"], "tasks")
                candidates = asset_names.proposed(json.loads(task.read_text(encoding="utf-8-sig")))
            else:
                candidates = asset_names.parse(data.get("names"))
            return asset_names.check(candidates)
        if action == "catalog-bp":
            catalog = self.known(token, "catalog")
            ue_path = data.get("path", "")
            if not re.fullmatch(r"/Game/(?:[\w -]+/)*[\w -]+", ue_path):
                raise ValueError("请选择 TongSIM Content 目录中的蓝图。")
            index = inside(catalog.parent, "index.json", {".json"})
            rows = json.loads(index.read_text(encoding="utf-8-sig"))["items"]
            if not any(row.get("path") == ue_path and row.get("kind") in ("bp", "object") for row in rows):
                raise ValueError("索引中未找到该蓝图，请刷新索引。")
            try:
                path = inside(Path("D:/TongSim/trunk/Content"), ue_path[6:] + ".uasset", {".uasset"})
            except ValueError:
                raise ValueError("原蓝图已移动，请选择本地文件或更新索引。") from None
            token = secrets.token_urlsafe(18)
            self.choices[token] = ("bp", str(path))
            return {"key": token, "path": str(path)}
        if action == "repair-preview":
            return self.repairs.preview(self.known(token, "reports"))
        if action == "delivery":
            page = self.known(token, "reports")
            output = page.parent / "delivery"
            if (page.name != "report.html" or not output.is_dir() or output.resolve() != output
                    or not (page.parent / "repair.json").is_file()):
                raise ValueError("找不到修复副本，请重新打开报告。")
            os.startfile(str(output))
            return {}
        if action != "repair-apply" and (action not in ("pick", "run") or kind not in KINDS):
            raise ValueError("操作不可用")
        if not self.busy.acquire(blocking=False):
            raise ValueError("另一个操作正在执行，请稍后重试。")
        try:
            if action == "repair-apply":
                page = self.known(token, "reports")
                result, details = self.repairs.apply(page, data, self.source)
                return {"key": key(result), "path": str(result), "summary": details}
            if action == "pick":
                selected = choose(kind)
                if not selected:
                    return {}
                token = secrets.token_urlsafe(18)
                self.choices[token] = (kind, selected)
                return {"key": token, "path": selected}
            if kind not in ("qc", "bp"):
                raise ValueError("请选择资产质检或交互验收。")
            item = self.source(token, "qc", "folder") if kind == "qc" else self.source(token, "bp")
            task = self.source(data["task"], "task") if data.get("task") else ""
            result = run(self.root, kind, item, task, str(data.get("limit", "")), data.get("pbr") is True)
            if kind == "qc":
                self.repairs.bind(result, item)
            return {"key": key(result), "path": str(result)}
        finally:
            self.last = time.monotonic()
            self.busy.release()

    def resource(self, route):
        # Never expose project folders, submitted assets, or arbitrary paths over HTTP.
        if route in ("", "ui.js", "repair-ui.js", "style.css", "brand.svg"):
            return HERE / (route or "index.html")
        if route.startswith("view/"):
            token, _, tail = route[5:].partition("/")
            p = self.known(token, "reports", "catalog")
            if tail == "index.html":
                return p
            if tail.startswith("thumbs/") and self.files[token][0] == "catalog":
                return inside(p.parent / "thumbs", tail[7:], {".png", ".jpg", ".jpeg", ".webp", ".bmp"})
        if route.startswith("image/"):
            return inside(self.root / "02-asset-specification" / "images", route[6:], {".png", ".jpg", ".jpeg", ".webp"})
        raise ValueError("未找到页面")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # No request paths or session keys in logs.

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def send(self, status, content, mime, frame=False):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "private, max-age=1800" if mime.startswith("image/") else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'; "
                  "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; ")
        if frame:
            policy += "sandbox allow-scripts allow-downloads allow-modals; script-src 'unsafe-inline'"
        else:
            policy += "frame-src 'self'; connect-src 'self'; script-src 'self'"
        self.send_header("Content-Security-Policy", policy)
        self.end_headers()
        self.wfile.write(content)

    def route(self):
        url = urlsplit(self.path)
        if (url.netloc or self.headers.get("Host") != self.server.host or
                not url.path.startswith(self.server.base)):
            return None
        return unquote(url.path[len(self.server.base):])

    def do_GET(self):
        route = self.route()
        if route is not None:
            try:
                p = self.server.space.resource(route)
                mime = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                        ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}.get(p.suffix)
                content = p.read_bytes()
                if route.startswith("view/") and p.suffix == ".html" and self.server.space.files.get(route.split("/")[1], (None,))[0] == "catalog":
                    content = content.replace(b"</body>", CATALOG_BUTTON.encode("utf-8") + b"</body>", 1)
                self.send(200, content, mime or mimetypes.guess_type(p.name)[0] or "application/octet-stream",
                          route.startswith("view/"))
                return
            except (OSError, ValueError, KeyError):
                pass
        self.send(404, b"Not found", "text/plain")

    def do_POST(self):
        route = self.route()
        if (not route or not route.startswith("api/") or self.headers.get("Origin") != self.server.origin
                or self.headers.get("X-TongSIM") != "desktop" or self.headers.get_content_type() != "application/json"):
            self.send(403, b"Forbidden", "text/plain")
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= (131072 if route in {"api/repair-apply", "api/name-check"} else 8192):
                raise ValueError("请求过长")
            args = json.loads(self.rfile.read(size))
            if not isinstance(args, dict):
                raise ValueError("无效请求")
            payload = self.server.space.request(route[4:], args)
            status = 200
        except Exception as exc:
            payload = {"error": str(exc)[:650] or "处理失败，请刷新后重试。"}
            status = 400
        self.send(status, json.dumps(payload, ensure_ascii=False).encode(), "application/json; charset=utf-8")


def serve(root=ROOT, opener=None):
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.host = "127.0.0.1:" + str(server.server_port)
        server.origin = "http://" + server.host
        server.base = "/" + secrets.token_urlsafe(24) + "/"
        server.space = Workspace(root)
        server.timeout = 2
        (opener or os.startfile)(server.origin + server.base)
        while server.space.busy.locked() or time.monotonic() - server.space.last < 300:
            server.handle_request()


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        import tkinter  # Required by the file picker.
        if sys.version_info < (3, 10):
            sys.exit("Python 3.10 or newer is required.")
        workspace = Workspace(ROOT)
        for route in ("", "ui.js", "repair-ui.js", "style.css", "brand.svg"):
            workspace.resource(route).stat()
        sys.exit(0)
    if len(sys.argv) == 3 and sys.argv[1] == "--pick" and sys.argv[2] in KINDS:
        dialog(sys.argv[2])
    else:
        try:
            serve()
        except Exception as exc:
            from tkinter import messagebox
            messagebox.showerror("TongSIM 资产工作台", str(exc))

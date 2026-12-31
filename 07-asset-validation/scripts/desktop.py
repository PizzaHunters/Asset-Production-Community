"""Windows front end for the standalone validator. Never edits a production task."""
import json
import os
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
from threading import Thread
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

SCRIPTS = Path(__file__).resolve().parent

# Lum 1.0 offline themes. Use the Windows app preference at launch.
LIGHT = dict(paper="#FFFFFF", ground="#F6F6F6", wash="#EDEDED", line="#DEDEDE", edge="#808080",
             muted="#616161", text="#252525", ink="#111111", over="#333333", on="#FFFFFF",
             ok="#177446", warning="#8F5200", error="#B33434")
DARK = dict(paper="#151515", ground="#1E1E1E", wash="#2B2B2B", line="#393939", edge="#858585",
            muted="#B0B0B0", text="#E8E8E8", ink="#FAFAFA", over="#DFDFDF", on="#151515",
            ok="#86D5A4", warning="#F4C778", error="#FF9898")
STATUS = {
    "pass": (0, "自动检查通过", "ok"),
    "fail": (1, "未通过", "error"),
    "review": (3, "需要人工复核", "warning"),
    "incomplete": (4, "检查未完成", "warning"),
}
FONT = ("Microsoft YaHei UI", 10)
MONO = ("Consolas", 11)

# The Tk 8.6 runtime does not load SVG. These are the two 32 px flat Lum marks.
MARKS = {
    "light": (
        "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAMAAABEpIrGAAAA7VBMVEVMaXEQEBAAAAAAAAAQEBAQEBAQEBAREREAAAAREREc"
        "HBwSEhIREREUFBQQEBASEhIRERESEhIUFBQQEBASEhIQEBARERESEhIQEBAODg4ODg4REREQEBAREREREREVFRUREREREREQ"
        "EBAQEBASEhIQEBAQEBAREREPDw8QEBAQEBARERENDQ0QEBARERERERETExMNDQ0REREZGRkREREREREREREAAAARERERERET"
        "ExMREREQEBAQEBAREREXFxcREREREREQEBARERERERERERERERERERETExMQEBAREREREREODg4REREREREZ2BjcAAAATnRS"
        "TlMA1QEG5l5vvwKRCQ75JrUq/UQZ4zjy+FXKNBL+9+p2DPBm6JlUuB/8Uk+KhCVN7fo1E/sK4YB1BbTLDY/G5UkLsjuIooXv"
        "gs0at72lJHjCFsIgAAAACXBIWXMAAAsTAAALEwEAmpwYAAAA+0lEQVQ4jc2SWVPCQBCEOyQEiCinyqUogrd43weHByrY///n"
        "WJvspLJlzJsl/bKz01/VzOwsMD+yr5L9ksUke3GJ1EC2HOPv5ynAaNJ6GYTGnT7pC8D7c5PkYzoV5I8uTMB2l4OItSqA2YeU"
        "hQaeKtpnc+p5bythX5AS3terH33WgaGUNXpAY9yitaqiTDwAbHezSAREfwLcHEb83bWfAI9zCzpR6OmUCZDOphrhNLdDEyhZ"
        "IVKrXrsbcqn4L6Jkr8sWWHQkyh+cR5oqbxVpKlMwx0L9IWo7svKIUumO2GfhPKbal2rF5O1JrK2kPmffDdb1i/buG0n2/+gb"
        "LVJWKiGb4IAAAAAASUVORK5CYII="
    ),
    "dark": (
        "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAMAAABEpIrGAAAA7VBMVEVMaXH6+vr////6+vr5+fn////5+fn5+fn////5+fn/"
        "///4+Pj5+fn////5+fn5+fn4+Pj7+/v5+fn6+vr////5+fn6+vr5+fn////6+vr5+fn5+fn5+fn5+fn5+fn5+fn6+vr////5"
        "+fn6+vr4+Pj5+fn4+Pj6+vr4+Pj5+fn4+Pj////5+fn6+vr////5+fn5+fn5+fn5+fn4+Pj////6+vr5+fn29vb////6+vr5"
        "+fn5+fn5+fn39/f5+fn6+vr5+fn6+vr5+fn////6+vr5+fn5+fn6+vr19fX7+/v6+vr5+fn6+vr6+vr6+vq4k8yPAAAATnRS"
        "TlMAbwbVkQFevwLmCSb9DrX5KkTK4xJVNPIZOPj+9+36y3YF6nVShFQ1T/xNE7RmCoDwxvslDeHoHwyZuIqPJL14gqKIC6W3"
        "hc0aSTvvsuXBlQUCAAAACXBIWXMAAAsTAAALEwEAmpwYAAAA+0lEQVQ4jc2SWVPCQBCEOwlXInKLIIgo4H3fF6DigYL9/3+O"
        "tclOKlvGvFnaLzs7/VXNzM4C/0d2L9kvO0yyFwqkBnKNGP+uSAE+3tqvk9A41yd9AZg+tkh+ZtJBfvfCBGxrOYhYaQIYvkhZ"
        "aOC9qn22nj3vYSXsC1LCG8/8aFQH5lLW6AG1pzadJRVl4wHgajOHRED0K8D+WcTvb3wH2Ekt6kTpVqdMgHQP1Ah7qR2aQNkJ"
        "kUpz3TqWS9V/ESW7K1tg3pWoODiMNNW4ydNUtmSOhfpJ1HZl5RGlM5din4bzmLo+Uism17ZibSX1OVetYF0/aPu+lmT/jb4A"
        "St1WKuVeu+QAAAAASUVORK5CYII="
    ),
}


def system_theme():
    try:
        import winreg
        path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            if winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0:
                return DARK
    except (ImportError, OSError):
        pass
    return LIGHT


def configure_styles(root, colors):
    """Use scalable ttk elements and keep native button keyboard navigation."""
    style = ttk.Style(root)
    style.theme_use("clam")
    root.configure(bg=colors["paper"])
    style.configure(".", font=FONT, foreground=colors["text"], background=colors["paper"],
                    selectbackground=colors["ink"], selectforeground=colors["on"])
    style.configure("Muted.TLabel", foreground=colors["muted"])
    style.configure("TCheckbutton", indicatorbackground=colors["paper"], indicatorforeground=colors["on"],
                    lowerbordercolor=colors["edge"], upperbordercolor=colors["edge"],
                    focuscolor=colors["text"], indicatormargin=(0, 0, 8, 0), indicatorsize=16)
    style.map("TCheckbutton", indicatorbackground=[("selected", colors["ink"])],
              background=[("active", colors["ground"])], foreground=[("disabled", colors["muted"])])
    style.configure("Horizontal.TProgressbar", background=colors["ink"], troughcolor=colors["wash"],
                    borderwidth=0, bordercolor=colors["paper"], lightcolor=colors["ink"],
                    darkcolor=colors["ink"], arrowsize=4, sliderlength=4)

    # One small 9-slice per state. Ttk stretches the center to fit text and long paths.
    images = []
    radius = round(root.winfo_fpixels("1i") * 20 / 96)
    size = 2 * radius

    def surface(fill, corner, border=None, thickness=1):
        image = tk.PhotoImage(master=root, width=size + 1, height=size)
        images.append(image)
        image.put(colors["paper"], to=(0, 0, size + 1, size))
        for inset, name in ((0, border or fill), (thickness if border else 0, fill)):
            r = corner - inset
            for y in range(inset, size - inset):
                dy = max(0, corner - min(y, size - 1 - y) - 0.5)
                x = round(corner - (r * r - dy * dy) ** 0.5)
                image.put(colors[name], to=(x, y, size + 1 - x, y + 1))
            if not border:
                break
        return image

    for name, fill, hover, text in (("Primary", "ink", "over", "on"),
                                    ("Secondary", "ground", "wash", "ink")):
        element, key = name + ".surface", name + ".TButton"
        style.element_create(element, "image", surface(fill, radius),
                             ("disabled", surface("ground", radius)),
                             ("focus", surface(hover, radius, "text" if name == "Secondary" else "edge", 2)),
                             ("active", surface(hover, radius)), border=radius, padding=0)
        style.layout(key, [(element, {"sticky": "nswe", "children": [
            ("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})
        ]})])
        style.configure(key, anchor="center", padding=(16, 6), foreground=colors[text], font=FONT)
        style.map(key, foreground=[("disabled", colors["muted"])])
    style.element_create("Input.surface", "image", surface("paper", 8, "edge"),
                         ("disabled", surface("ground", 8, "line")),
                         ("focus", surface("paper", 8, "text", 2)),
                         ("readonly", surface("ground", 8)), border=8, padding=0)
    style.layout("TEntry", [("Input.surface", {"sticky": "nswe", "children": [
        ("Entry.padding", {"sticky": "nswe", "children": [("Entry.textarea", {"sticky": "nswe"})]})
    ]})])
    style.configure("TEntry", padding=(12, 8), insertcolor=colors["text"])
    style.map("TEntry", foreground=[("disabled", colors["muted"])])
    return images


def clean(value):
    return value.strip().strip('"').strip()


def command(source, task, limit, pbr, out):
    if not clean(source):
        raise ValueError("请选择资产文件夹或单个 FBX 文件。")
    item = Path(clean(source)).resolve()
    if not (item.is_dir() or (item.is_file() and item.suffix.lower() == ".fbx")):
        raise ValueError("找不到资产文件夹或 FBX 文件，请检查路径。")
    if pbr and item.is_file():
        raise ValueError("请选整个交付文件夹进行完整 PBR 检查。")
    args = [sys.executable, "-B", str(SCRIPTS / "validate.py"), str(item)]
    if clean(task):
        path = Path(clean(task)).resolve()
        if not path.is_file() or path.suffix.lower() != ".json":
            raise ValueError("请选择有效的任务单 JSON 文件。")
        args.extend(["--task", str(path)])
    if limit.strip():
        if not limit.strip().isdecimal() or int(limit.strip()) < 1:
            raise ValueError("三角面上限请填写正整数，或留空。")
        args.extend(["--max-triangles", str(int(limit.strip()))])
    if pbr:
        args.append("--require-pbr")
    if clean(out):
        parent = Path(clean(out)).resolve()
        if parent.exists() and not parent.is_dir():
            raise ValueError("报告位置应为文件夹。")
        args.extend(["--out", str(parent)])
    return args


def report_file(data, started, parent):
    files = []
    for key, ext in (("html", ".html"), ("json", ".json")):
        path = Path(data[key])
        if (not path.is_absolute() or path.suffix.lower() != ext or path.resolve() != path
                or not path.is_file() or path.stat().st_mtime < started - 2):
            raise ValueError("未找到本次生成的报告，请重新检查。")
        files.append(path)
    html, record = files
    if html.parent != record.parent or (parent and html.parent.parent != parent):
        raise ValueError("报告位置与本次输出目录不符。")
    return html


def run_check(source, task, limit, pbr, out):
    args = command(source, task, limit, pbr, out)
    started = time.time()
    proc = subprocess.run(args, cwd=SCRIPTS, stdin=subprocess.DEVNULL, capture_output=True,
                          encoding="utf-8", errors="replace",
                          env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if proc.returncode not in (0, 1, 3, 4) or not proc.stdout.strip():
        raise ValueError(proc.stderr.strip()[-450:] or "质检程序未返回结果。")
    data = json.loads(proc.stdout)
    if (not isinstance(data, dict) or data.get("status") not in STATUS
            or proc.returncode != STATUS[data["status"]][0]
            or any(type(data.get(k)) is not int or data[k] < 0 for k in ("triangles", "errors", "warnings"))):
        raise ValueError("质检程序返回的数据不完整。")
    parent = Path(clean(out)).resolve() if clean(out) else None
    report_file(data, started, parent)
    return data, started, parent


class Desktop:
    def __init__(self, root, initial):
        self.root = root
        self.busy = False
        self.report = None
        self.results = Queue()
        root.title("TongSIM 资产质检")
        self.colors = c = system_theme()
        self.images = configure_styles(root, c)
        self.mark = tk.PhotoImage(master=root, data=MARKS["dark" if c == DARK else "light"])
        root.iconphoto(True, self.mark)
        root.columnconfigure(0, weight=1)
        self.source = tk.StringVar(value=initial)
        self.task = tk.StringVar()
        self.limit = tk.StringVar()
        self.out = tk.StringVar()
        self.pbr = tk.BooleanVar(value=False)
        self.inputs = []

        body = ttk.Frame(root, padding=(32, 24))
        body.grid(row=0, column=0, sticky="ew")
        body.columnconfigure(1, weight=1)
        header = ttk.Frame(body)
        header.grid(row=0, column=0, columnspan=4, sticky="ew")
        ttk.Label(header, image=self.mark).pack(side="left", padx=(0, 8))
        ttk.Label(header, text="三维资产质检", font=("Microsoft YaHei UI", 17, "bold"),
                  foreground=c["ink"]).pack(side="left")
        ttk.Label(header, text="TongSIM / TongWorld", style="Muted.TLabel").pack(side="right")
        tk.Frame(body, height=1, bg=c["line"]).grid(row=1, column=0, columnspan=4, sticky="ew", pady=(20, 16))

        def field(row, title, var, buttons):
            ttk.Label(body, text=title).grid(row=row, column=0, sticky="w", padx=(0, 16))
            entry = ttk.Entry(body, textvariable=var, width=50, font=MONO)
            entry.grid(row=row, column=1, sticky="ew", pady=6)
            entry.xview_moveto(1)
            self.inputs.append(entry)
            for i, (label, kind) in enumerate(buttons):
                btn = ttk.Button(body, text=label, width=9, command=lambda k=kind: self.pick(k),
                                 style="Secondary.TButton")
                btn.grid(row=row, column=i+2, columnspan=3-len(buttons), sticky="ew", padx=(8, 0))
                self.inputs.append(btn)

        field(2, "待检资产", self.source, [("文件夹", "folder"), ("单个 FBX", "fbx")])
        field(3, "任务单（可选）", self.task, [("选择任务单", "task")])
        field(4, "报告目录（可选）", self.out, [("选择目录", "out")])
        ttk.Label(body, text="默认保存在用户文档目录的 TongSIM-Validation 文件夹。", style="Muted.TLabel").grid(
            row=5, column=1, columnspan=3, sticky="w", pady=(0, 16))
        ttk.Label(body, text="整包三角面上限").grid(row=6, column=0, sticky="w")
        options = ttk.Frame(body)
        options.grid(row=6, column=1, columnspan=3, sticky="ew")
        limit = ttk.Entry(options, textvariable=self.limit, width=12, font=MONO)
        limit.pack(side="left")
        ttk.Label(options, text="可留空", style="Muted.TLabel").pack(side="left", padx=(8, 16))
        check = ttk.Checkbutton(options, text="要求完整 PBR（基础色、法线、ORM）", variable=self.pbr)
        check.pack(side="right")
        self.inputs.extend([limit, check])
        actions = ttk.Frame(body)
        actions.grid(row=7, column=0, columnspan=4, sticky="ew", pady=(24, 20))
        self.start = ttk.Button(actions, text="开始质检", style="Primary.TButton", command=self.begin)
        self.start.pack(side="left")
        self.open_btn = ttk.Button(actions, text="打开报告", state="disabled",
                                   style="Secondary.TButton", command=self.open_report)
        self.open_btn.pack(side="right")
        self.progress = ttk.Progressbar(body)
        self.progress.grid(row=8, column=0, columnspan=4, sticky="ew")
        self.status = ttk.Label(body, text="等待检查", font=("Microsoft YaHei UI", 12, "bold"),
                                foreground=c["ink"], anchor="w")
        self.status.grid(row=9, column=0, columnspan=4, sticky="ew", pady=(16, 4))
        self.summary = ttk.Label(body, text="单个 FBX 只查模型。检查贴图或整包任务时请选择交付文件夹。",
                                 style="Muted.TLabel", anchor="w", justify="left", wraplength=640)
        self.summary.grid(row=10, column=0, columnspan=4, sticky="ew")
        self.path = tk.StringVar()
        self.path_entry = ttk.Entry(body, textvariable=self.path, state="readonly", font=MONO)
        self.path_entry.grid(row=11, column=0, columnspan=4, sticky="ew", pady=(12, 0))
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.update_idletasks()
        root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())
        self.path_entry.grid_remove()

    def pick(self, kind):
        if kind in ("folder", "out"):
            target = self.out if kind == "out" else self.source
            chosen = filedialog.askdirectory(parent=self.root, title="选择报告目录" if kind == "out" else "选择资产文件夹")
        else:
            target = self.task if kind == "task" else self.source
            filt = ("任务单", "*.json") if kind == "task" else ("静态网格体", "*.fbx")
            chosen = filedialog.askopenfilename(parent=self.root, filetypes=[filt])
        if chosen:
            target.set(str(Path(chosen)))

    def begin(self):
        if self.busy:
            return
        self.busy = True
        self.report = None
        self.path.set("")
        self.path_entry.grid_remove()
        for widget in [*self.inputs, self.start, self.open_btn]:
            widget.configure(state="disabled")
        self.status.configure(text="正在检查资产…", foreground=self.colors["ink"])
        self.summary.configure(text="正在读取源文件、检查网格与贴图并生成报告。")
        self.progress.configure(mode="indeterminate")
        self.progress.start(12)
        values = (self.source.get(), self.task.get(), self.limit.get(), self.pbr.get(), self.out.get())

        def worker():
            try:
                self.results.put(run_check(*values))
            except Exception as exc:
                self.results.put(exc)

        Thread(target=worker, daemon=True).start()
        self.root.after(120, self.poll)

    def poll(self):
        try:
            result = self.results.get_nowait()
        except Empty:
            self.root.after(120, self.poll)
            return
        self.progress.stop()
        self.progress.configure(mode="determinate", value=0)
        self.busy = False
        for widget in [*self.inputs, self.start]:
            widget.configure(state="normal")
        if isinstance(result, Exception):
            self.status.configure(text="未完成质检", foreground=self.colors["error"])
            self.summary.configure(text=str(result)[:450])
            return
        self.report = result
        data = result[0]
        _, title, color = STATUS[data["status"]]
        self.status.configure(text=title, foreground=self.colors[color])
        values = [g["percent"] for g in data.get("uv_utilization", [])]
        uv = f"UV0 最低利用率 {min(values)}%" if values and None not in values else "UV0 利用率未测全"
        self.summary.configure(text=f"三角面 {data['triangles']:,}    {uv}    "
                                    f"错误 {data['errors']}    警告 {data['warnings']}")
        self.path.set(data["html"])
        self.path_entry.grid()
        self.path_entry.xview_moveto(1)
        self.open_btn.configure(state="normal")

    def open_report(self):
        if self.report:
            try:
                os.startfile(str(report_file(*self.report)))
            except (OSError, ValueError) as exc:
                messagebox.showerror("报告无法打开", str(exc), parent=self.root)

    def close(self):
        if not self.busy or messagebox.askokcancel("退出质检", "当前检查将在后台继续。关闭窗口？", parent=self.root):
            self.root.destroy()


if __name__ == "__main__":
    app = tk.Tk()
    Desktop(app, sys.argv[1] if len(sys.argv) > 1 else "")
    app.mainloop()

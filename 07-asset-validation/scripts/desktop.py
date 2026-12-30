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
INK, RED, GRAY, WHITE = "#172938", "#B61F30", "#526777", "#FFFFFF"
STATUS = {
    "pass": (0, "自动检查通过", "#137249"),
    "fail": (1, "未通过", RED),
    "review": (3, "需要人工复核", "#925800"),
    "incomplete": (4, "检查未完成", "#925800"),
}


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
        root.configure(bg=WHITE)
        root.option_add("*Font", ("Microsoft YaHei UI", 10))
        root.columnconfigure(0, weight=1)
        self.source = tk.StringVar(value=initial)
        self.task = tk.StringVar()
        self.limit = tk.StringVar()
        self.out = tk.StringVar()
        self.pbr = tk.BooleanVar(value=False)
        self.inputs = []

        header = tk.Frame(root, bg=INK, padx=26, pady=18)
        header.grid(row=0, column=0, sticky="ew")
        tk.Label(header, text="三维资产质检", font=("Microsoft YaHei UI", 17, "bold"),
                 bg=INK, fg=WHITE).pack(side="left")
        tk.Label(header, text="TongSIM / TongWorld", bg=INK, fg="#CEE1E9").pack(side="right")
        body = tk.Frame(root, bg=WHITE, padx=26, pady=20)
        body.grid(row=1, column=0, sticky="ew")
        body.columnconfigure(1, weight=1)

        def field(row, title, var, buttons):
            tk.Label(body, text=title, bg=WHITE, fg=INK, anchor="w").grid(
                row=row, column=0, sticky="w", padx=(0, 16))
            entry = ttk.Entry(body, textvariable=var, width=42, font=("Microsoft YaHei UI", 10))
            entry.grid(row=row, column=1, sticky="ew", ipady=4, pady=7)
            entry.xview_moveto(1)
            self.inputs.append(entry)
            for i, (label, kind) in enumerate(buttons):
                btn = ttk.Button(body, text=label, width=9, command=lambda k=kind: self.pick(k))
                btn.grid(row=row, column=i+2, columnspan=3-len(buttons), sticky="ew", padx=(8, 0))
                self.inputs.append(btn)

        field(0, "待检资产", self.source, [("文件夹", "folder"), ("单个 FBX", "fbx")])
        field(1, "任务单（可选）", self.task, [("选择任务单", "task")])
        field(2, "报告目录（可选）", self.out, [("选择目录", "out")])
        tk.Label(body, text="默认保存在用户文档目录的 TongSIM-Validation 文件夹。", bg=WHITE, fg=GRAY).grid(
            row=3, column=1, columnspan=3, sticky="w", pady=(0, 10))
        tk.Label(body, text="整包三角面上限", bg=WHITE, fg=INK).grid(row=4, column=0, sticky="w")
        options = tk.Frame(body, bg=WHITE)
        options.grid(row=4, column=1, columnspan=3, sticky="ew")
        limit = ttk.Entry(options, textvariable=self.limit, width=12, font=("Microsoft YaHei UI", 10))
        limit.pack(side="left", ipady=3)
        tk.Label(options, text="可留空", bg=WHITE, fg=GRAY).pack(side="left", padx=(6, 15))
        check = tk.Checkbutton(options, text="要求完整 PBR（基础色、法线、ORM）",
                               variable=self.pbr, bg=WHITE, fg=INK, activebackground=WHITE)
        check.pack(side="right")
        self.inputs.extend([limit, check])
        actions = tk.Frame(body, bg=WHITE)
        actions.grid(row=5, column=0, columnspan=4, sticky="ew", pady=(24, 12))
        self.start = tk.Button(actions, text="开始质检", bg=RED, fg=WHITE, activebackground="#941A28",
                               activeforeground=WHITE, bd=0, padx=24, pady=8, command=self.begin)
        self.start.pack(side="left")
        self.open_btn = ttk.Button(actions, text="打开报告", state="disabled", command=self.open_report)
        self.open_btn.pack(side="right", ipady=4)
        self.progress = ttk.Progressbar(body, mode="indeterminate")
        self.progress.grid(row=6, column=0, columnspan=4, sticky="ew")
        self.status = tk.Label(body, text="等待检查", font=("Microsoft YaHei UI", 12, "bold"),
                               bg=WHITE, fg=INK, anchor="w")
        self.status.grid(row=7, column=0, columnspan=4, sticky="ew", pady=(14, 3))
        self.summary = tk.Label(body, text="单个 FBX 只查模型。检查贴图或整包任务时请选择交付文件夹。", bg=WHITE, fg=GRAY,
                                anchor="w", justify="left", wraplength=640)
        self.summary.grid(row=8, column=0, columnspan=4, sticky="ew")
        self.path = tk.StringVar()
        ttk.Entry(body, textvariable=self.path, state="readonly").grid(
            row=9, column=0, columnspan=4, sticky="ew", ipady=3, pady=(9, 0))
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.update_idletasks()
        root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())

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
        for widget in [*self.inputs, self.start, self.open_btn]:
            widget.configure(state="disabled")
        self.status.configure(text="正在检查资产…", fg=INK)
        self.summary.configure(text="正在读取源文件、检查网格与贴图并生成报告。")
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
        self.busy = False
        for widget in [*self.inputs, self.start]:
            widget.configure(state="normal")
        if isinstance(result, Exception):
            self.status.configure(text="未完成质检", fg=RED)
            self.summary.configure(text=str(result)[:450])
            return
        self.report = result
        data = result[0]
        _, title, color = STATUS[data["status"]]
        self.status.configure(text=title, fg=color)
        values = [g["percent"] for g in data.get("uv_utilization", [])]
        uv = f"UV0 最低利用率 {min(values)}%" if values and None not in values else "UV0 利用率未测全"
        self.summary.configure(text=f"三角面 {data['triangles']:,}    {uv}    "
                                    f"错误 {data['errors']}    警告 {data['warnings']}")
        self.path.set(data["html"])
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

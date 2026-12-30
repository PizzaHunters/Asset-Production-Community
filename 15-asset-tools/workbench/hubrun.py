"""Isolated adapters for the two standalone TongSIM checks. No UI or UE startup."""
from datetime import datetime
import json
import os
from pathlib import Path
import stat
import subprocess
import sys


def _local(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"请选择{label}。")
    value = value.strip().strip('"')
    path = Path(value)
    if (not path.is_absolute() or ".." in path.parts or "\\" == value[:1]
            or value.startswith("//") or "\x00" in value):
        raise ValueError(f"{label}需要使用本机绝对路径。")
    if os.name == "nt":
        from ctypes import windll
        import re
        if (not re.fullmatch("[a-zA-Z]:", path.drive)
                or windll.kernel32.GetDriveTypeW(path.anchor) not in (2, 3, 5, 6)
                or any(":" in part or part.endswith((" ", ".")) for part in path.parts[1:])):
            raise ValueError(f"{label}不支持网络盘或特殊路径。")
    try:
        for part in (*reversed(path.parents), path):
            info = part.lstat()
            if (stat.S_ISLNK(info.st_mode) or
                    getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                raise ValueError(f"{label}不能使用链接或重定向目录，请直接选择本地文件。")
        return path.resolve(strict=True)
    except OSError as exc:
        raise ValueError(f"{label}不存在或无法访问，请重新选择。") from exc


def run(root: Path, kind: str, source: str, task: str = "", limit: str = "", pbr: bool = False) -> Path:
    """root is the trusted repository location, never supplied by the browser."""
    if kind not in ("qc", "bp"):
        raise ValueError("请选择资产质检或交互验收。")
    if not isinstance(limit, str) or not isinstance(pbr, bool) or not isinstance(task, str):
        raise ValueError("检查参数格式不正确。")
    source = _local(source, "待检资产")
    if kind == "bp":
        if not source.is_file() or source.suffix.lower() != ".uasset":
            raise ValueError("请选择 UE 蓝图文件（.uasset）。")
    elif source.parent == source or not (source.is_dir() or
            (source.is_file() and source.suffix.lower() == ".fbx")):
        raise ValueError("请选择单个 FBX 文件或交付文件夹，不要选择整个磁盘。")
    if task.strip():
        file = _local(task, "任务单")
        if not file.is_file() or file.suffix.lower() != ".json":
            raise ValueError("请选择 JSON 格式的任务单。")
        task = str(file)
    if limit.strip() and (not limit.strip().isdecimal() or len(limit.strip()) > 12
                          or int(limit.strip()) < 1):
        raise ValueError("三角面上限请填写不超过 12 位的正整数或留空。")
    root = Path(root).resolve(strict=True)
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        exe = exe.with_name("python.exe")
    # Separate interpreters keep the two modules named desktop and their imports isolated.
    command = [str(exe), "-I", "-B", "-X", "utf8", str(Path(__file__).resolve()), kind]
    try:
        proc = subprocess.run(
            command, cwd=root, input=json.dumps([str(source), task.strip(), limit, pbr]),
            capture_output=True, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            env={**os.environ, "PYTHONPATH": "", "PYTHONNOUSERSITE": "1"})
    except OSError as exc:
        raise ValueError("无法启动本机检查程序，请核对 Python 安装。") from exc
    if proc.returncode:
        raise ValueError(proc.stderr.strip()[-450:] or "检查程序异常退出，请核对输入文件。")
    page = Path(proc.stdout.strip())
    folder = (root / "10-asset-interaction" / "local" if kind == "bp"
              else Path.home() / "Documents" / "TongSIM-Validation")
    if (page.parent.parent != folder or page.name != ("index.html" if kind == "bp" else "report.html")
            or not page.is_file() or page.resolve() != page):
        raise ValueError("未找到本次生成的报告，请重新检查。")
    return page


def _work(kind):
    root = Path.cwd()
    source, task, limit, pbr = json.load(sys.stdin)
    module = root / ("07-asset-validation" if kind == "qc" else "10-asset-interaction")
    sys.path.insert(0, str(module / "scripts"))
    import desktop
    if kind == "qc":
        return desktop.report_file(*desktop.run_check(source, task, limit, pbr, ""))
    context = desktop.read_json(Path(task)) if task else {}
    data = desktop.inspect(source, context)
    dest = module / "local" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    dest.mkdir(parents=True, exist_ok=False)
    desktop.output(data, dest)
    return dest / "index.html"


if __name__ == "__main__":
    try:
        print(_work(sys.argv[1]))
    except (KeyError, AttributeError, TypeError, json.JSONDecodeError):
        sys.exit("资产或任务单内容不完整，请核对后重试。")
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit(f"未生成检查报告。{exc}")
    except ImportError as exc:
        sys.exit(f"检查工具或本机组件缺失。{exc}")

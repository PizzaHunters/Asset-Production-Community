"""Read-only discovery and evidence capture. Only the bundled probe is executed."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

IMAGE = {".png", ".tga", ".tif", ".tiff", ".exr", ".jpg", ".jpeg"}
SKIP = {"preview", "previews", "renders", "references", "reference", "concept", "validation",
        "reports", "source", "screenshots", "__macosx", "__pycache__", "预览图", "参考图", "效果图"}
HERE = Path(__file__).resolve().parent


def discover(source):
    """A single FBX means geometry only. A folder is one submission, even if multi-part."""
    source = source.expanduser().resolve(strict=True)
    if source.is_file():
        if source.suffix.lower() != ".fbx":
            raise ValueError("请选择 FBX 文件或包含 FBX 的交付目录。")
        return {source.name: source}, []
    files, skipped = {}, []
    def on_error(error):
        raise error
    for base, dirs, names in os.walk(source, onerror=on_error, followlinks=False):
        for sub in list(dirs):
            path = Path(base) / sub
            if (sub.startswith(".") or path.is_symlink()
                    or path.resolve() != path.absolute()):
                dirs.remove(sub)
                skipped.append(path.relative_to(source).as_posix() + "/")
        for name in names:
            path = Path(base) / name
            if path.suffix.lower() not in IMAGE | {".fbx"}:
                continue
            rel = path.relative_to(source).as_posix()
            if name.startswith(".") or path.is_symlink() or not path.is_file() or path.resolve() != path.absolute():
                skipped.append(rel)
                continue
            if (path.suffix.lower() in IMAGE and
                    any(sub.lower() in SKIP for sub in Path(rel).parts[:-1])):
                skipped.append(rel)
                continue
            files[rel] = path
    return dict(sorted(files.items())), sorted(skipped)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def blender_path(preferred=None):
    explicit = preferred or os.environ.get("BLENDER_EXE")
    if explicit:
        exe = Path(explicit).expanduser()
        if not exe.is_absolute() or not exe.is_file():
            raise ValueError("请提供有效的 Blender 可执行文件绝对路径。")
        return exe
    folders = [os.environ.get("ProgramFiles", r"C:\Program Files"), r"D:\Program Files"]
    for folder in folders:
        matches = sorted(Path(folder).glob("Blender Foundation/Blender */blender.exe"))
        if matches:
            return matches[-1]
    if os.name == "posix":
        exe = Path("/Applications/Blender.app/Contents/MacOS/Blender")
        if exe.exists():
            return exe
    for folder in os.get_exec_path():
        if Path(folder).is_absolute():
            exe = Path(folder) / ("blender.exe" if os.name == "nt" else "blender")
            if exe.is_file():
                return exe
    return None


def probe(files, preferred=None):
    """Work on temporary copies, without sharing a working directory with the submission."""
    if not files:
        return {}
    exe = blender_path(preferred)
    if not exe:
        return {name: {"error": "未找到 Blender。请安装 Blender 或设置 BLENDER_EXE。"} for name in files}
    with tempfile.TemporaryDirectory(prefix="tong-check-") as tmp:
        scratch = Path(tmp)
        request, result = scratch / "input.json", scratch / "output.json"
        items = []
        for i, (name, src) in enumerate(files.items()):
            # Retain the basename for importers that use it for unnamed meshes.
            dst = scratch / str(i) / src.name
            dst.parent.mkdir()
            shutil.copyfile(src, dst)
            items.append({"id": name, "path": str(dst)})
        request.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
        cmd = [str(exe), "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
               "--python", str(HERE / "probe_blender.py"), "--", str(request), str(result)]
        try:
            proc = subprocess.run(cmd, cwd=tmp, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  timeout=300, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if proc.returncode or not result.is_file():
                raise RuntimeError("Blender 检测进程异常退出，请检查版本或单独检测出错文件。")
            raw = json.loads(result.read_text("utf-8"))
            if not isinstance(raw, dict):
                raise RuntimeError("Blender 未返回有效的检测数据。")
            return {k: raw.get(k, {"error": "未返回该文件的检测结果。"}) for k in files}
        except subprocess.TimeoutExpired:
            reason = "Blender 检测超时，请分批检查。"
        except (OSError, ValueError, RuntimeError) as exc:
            reason = str(exc)
        return {k: {"error": reason} for k in files}

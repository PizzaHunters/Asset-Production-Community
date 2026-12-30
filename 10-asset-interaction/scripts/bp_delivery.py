# /// script
# requires-python = ">=3.10"
# dependencies = ["Pillow>=11.3"]
# ///
"""Export, check and package one TongSIM interactive Blueprint."""
import argparse
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from bp_source import check, read_json


VALUES = ("HungryValue", "ThirstyValue", "SleepyValue", "BoredomValue", "AssetValue")
FIELDS = ("Path", "Type", "Owl", "Color", "Shape", "FoodCategory", *VALUES)
UNKNOWN = {"na", "n/a", "unknown", "unknow", "none", "null", "-", "待定", "未知", "未标注"}


def _name(package):
    check(isinstance(package, str) and re.fullmatch(r"/Game/(?:[\w-]+/)*BP_[\w-]+", package)
          and not package.endswith("_C"), "请使用 /Game/目录/BP_名称 包路径，不带对象名或 _C。")
    return package.rsplit("/", 1)[1]


def _validate_record(package, name, metadata):
    check(isinstance(metadata, dict) and isinstance(metadata.get(name), dict),
          f"JSON 顶层缺少目标蓝图记录 {name}。")
    row = metadata[name]
    for key in FIELDS:
        check(isinstance(row.get(key), str) and row[key].strip(), f"{key} 必须是非空字符串。")
    check(row["Path"] == f"{package}.{name}", f"Path 应为 {package}.{name}。")
    for key in ("Type", "Owl"):
        check(row[key].strip().casefold() not in UNKNOWN, f"{key} 需要填写实际语义类别。")
    for key in VALUES:
        value = row[key]
        check(re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", value)
              and math.isfinite(float(value)), f"{key} 必须是有限数值字符串。")


def metadata_for(package, type_name, owl, overrides=None):
    """Build a single object record with the project's original field spelling."""
    name = _name(package)
    row = {"Path": f"{package}.{name}", "Type": type_name, "Owl": owl,
           "Color": "Unknow", "Shape": "Unknow", "FoodCategory": "None",
           **dict.fromkeys(VALUES, "0.0")}
    if overrides is not None:
        check(isinstance(overrides, dict), "覆盖项必须是 JSON 对象。")
        row.update(overrides)
    result = {name: row}
    _validate_record(package, name, result)
    return result


def _png_size(png):
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError("校验透明 PNG 需要 Pillow，请运行 python -m pip install Pillow。") from exc
    try:
        raw = png if isinstance(png, bytes) else Path(png).read_bytes()
        check(raw.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82"), "PNG 文件不完整或格式错误。")
        with Image.open(BytesIO(raw), formats=["PNG"]) as image:
            image.verify()
        with Image.open(BytesIO(raw), formats=["PNG"]) as image:
            check(not image.is_animated, "请提供单张静态 PNG 渲染图。")
            width, height = image.size
            check(image.size == (512, 512), f"缩略图必须为 512 × 512 像素，当前为 {width} × {height}。")
            alpha = image.convert("RGBA").getchannel("A")
            check(alpha.getbbox() is not None, "PNG 全透明，没有可见主体。")
            check(all(alpha.getpixel((x, y)) == 0 for x in (0, width - 1) for y in (0, height - 1)),
                  "PNG 背景不透明，请检查画面四角是否完全透明。")
            return width, height
    except (OSError, TypeError, SyntaxError, EOFError, Image.DecompressionBombError) as exc:
        raise ValueError(f"无法读取完整 PNG 图像，{exc}") from exc


def _check_filename(path, name):
    expected = name + ".png"
    # On Windows a differently cased path can still open the same file.
    check(path.name == expected and path.resolve().name == expected,
          f"缩略图文件名必须与 BP 名称一致，应为 {expected}，实际为 {path.name}。")


def verify_delivery(package, probe, png, metadata):
    """Check UE inheritance, object identity and actual PNG transparency, without running UE."""
    name = _name(package)
    check(isinstance(probe, dict) and probe.get("blueprint") == package, "UE 回读与目标蓝图不一致。")
    check(probe.get("derives_base_object") is True, "UE 回读未确认蓝图继承 BaseObject。")
    _validate_record(package, name, metadata)
    if not isinstance(png, bytes):
        _check_filename(Path(png), name)
    width, height = _png_size(png)
    return {"blueprint": package, "name": name, "width": width, "height": height, "transparent": True}


def without_source_metadata(data):
    """Remove author and source-path metadata without decoding or changing PNG pixels."""
    check(data.startswith(b"\x89PNG\r\n\x1a\n"), "需要 PNG 文件。")
    clean = bytearray(data[:8])
    start = 8
    while start < len(data):
        end = start + 12 + int.from_bytes(data[start:start + 4], "big")
        check(end <= len(data), "PNG 数据不完整。")
        if data[start + 4:start + 8] not in (b"tEXt", b"zTXt", b"iTXt", b"eXIf"):
            clean.extend(data[start:end])
        start = end
    return bytes(clean)


def _write(files):
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        check(not path.is_symlink() and (not path.exists() or path.read_bytes() == content),
              f"已有不同版本，请换用新目录 {path}")
    for path, content in files.items():
        if not path.exists():
            with path.open("xb") as stream:
                stream.write(content)


def _render(project, editor, package, folder, *, probe_only=False):
    check(project and editor, "自动渲染需要 --project 与 --editor。")
    check(project.is_file() and project.name == "TongTestUE5.uproject", "请选择可信的 TongSIM 工程。")
    check(editor.is_file() and editor.name.lower() == "unrealeditor-cmd.exe", "请选择 UnrealEditor-Cmd.exe。")
    probe = folder / "components.json"
    image = folder / (_name(package) + ".png")
    env = dict(os.environ, TONGSIM_BLUEPRINT=package, TONGSIM_BP_REPORT=str(probe))
    env.pop("PYTHONPATH", None)  # UE embeds its own Python runtime.
    script = Path(__file__).resolve().with_name("ue_probe.py" if probe_only else "ue_render.py")
    args = [str(editor.resolve()), str(project.resolve()), "-run=pythonscript", "-script=" + str(script),
            "-EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities", "-unattended", "-NoSplash",
            "-NoSound", "-NoP4", "-NoLiveCoding", "-nopause", "-NoAssetRegistryCacheWrite", "-NoSaveConfig"]
    args += ["-NullRHI"] if probe_only else [
        "-AllowCommandletRendering", "-NoAsyncLoadingThread", "-NoTextureStreaming",
        "-ini:Engine:[SystemSettings]:r.PSOPrecaching=0"]
    completed = subprocess.run(args, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    check(completed.returncode == 0 and probe.is_file() and (probe_only or image.is_file()),
          "UE 未生成完整的回读或渲染结果，请查看工程日志中的 LogPython。")
    return probe, image


def _studio(args, name, folder):
    check(args.blend.is_file() and args.blend.suffix.lower() == ".blend", "请选择已装配的 Blender 源模型。")
    check(args.blender and args.blender.is_file() and args.blender.name.lower() in ("blender", "blender.exe"),
          "请用 --blender 指定 Blender 程序。")
    script = Path(__file__).resolve().with_name("studio_thumbnail.py")
    cmd = [str(args.blender.resolve()), "--background", "--factory-startup", "--disable-autoexec",
           str(args.blend.resolve()), "--python-exit-code", "1", "--python", str(script), "--",
           "--name", name, "--front=" + args.front, "--out", str(folder)]
    if args.proof:
        cmd.append("--proof")
    result = subprocess.run(cmd, stdout=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    image = folder / (name + ".png")
    check(result.returncode == 0 and image.is_file(), "Blender 棚拍渲染失败，请核对源模型和材质。")
    return image


def _task_info(path):
    task = read_json(path)
    check(path.name == "task.json" and path.parent.name == task["task_id"], "请使用独立任务目录中的 task.json。")
    state = task["state"]
    check(state["stage"] == "interaction" and state["status"] == "ready", "任务尚未进入可交付的交互阶段。")
    rev = state["revision"]
    check(type(rev) is int and rev >= 0, "任务修订号无效。")
    check(task["target"]["ue"]["project"] == "TongSIM", "请选择 TongSIM 任务。")
    package = task["target"]["ue"]["blueprint"]
    _name(package)
    return package, f"r{rev}"


def _deliver(args, temp):
    package, rev = _task_info(args.task) if args.task else (args.blueprint, None)
    folder = Path(temp)
    check(not (args.blend and (args.png or args.check)), "棚拍渲染不能同时指定 --png 或 --check。")
    check(args.blend or not (args.blender or args.proof), "棚拍参数需要 --blend。")
    if args.probe or args.png:
        check(args.probe and (args.png or args.blend) and not (args.editor or args.project),
              "使用 --probe 时请同时提供 --png 或 --blend，离线核对不需要启动 UE。")
        probe = read_json(args.probe)
        check(isinstance(probe, dict), "UE 回读报告必须是 JSON 对象。")
        package = package or probe.get("blueprint")
        image = args.png
    else:
        check(not args.check, "--check 需要 --probe 和 --png。")
        check(package, "渲染时请提供 --task 或 --blueprint。")
    name = _name(package)
    if args.metadata:
        check(args.type_name is None and args.owl is None, "--metadata 不能与 --type、--owl 混用。")
        metadata = read_json(args.metadata)
        _validate_record(package, name, metadata)
    else:
        check(not args.check, "--check 需要 --metadata。")
        check(args.type_name and args.owl, "请提供 --type 和 --owl，或使用 --metadata。")
        metadata = metadata_for(package, args.type_name, args.owl)
    if not args.probe:
        check(not args.project or not (args.out or args.task).resolve().is_relative_to(args.project.resolve().parent),
              "请将交付文件保存在 UE 工程之外。")
        report, image = _render(args.project, args.editor, package, folder, probe_only=bool(args.blend))
        probe = read_json(report)
    if args.blend:
        check(probe.get("blueprint") == package and probe.get("derives_base_object") is True,
              "请先确认目标蓝图继承 BaseObject。")
        image = _studio(args, name, folder)
    _check_filename(image, name)
    raw = image.read_bytes()
    result = verify_delivery(package, probe, raw, metadata)
    if args.check:
        return result

    def encoded(data):
        return (json.dumps(data, ensure_ascii=False, indent=4, allow_nan=False) + "\n").encode("utf-8")

    root = args.task.parent.resolve() if args.task else args.out.resolve()
    png = (root / "preview" / rev if args.task else root) / (name + ".png")
    info = (root / "output" / rev if args.task else root) / (name + ".json")
    files = {png: without_source_metadata(raw), info: encoded({name: metadata[name]})}
    if args.task or not args.probe:
        report = (root / "validation" / rev if args.task else root) / "components.json"
        files[report] = encoded(probe)
    result.update(out=str(root), outputs=[p.relative_to(root).as_posix() for p in files])
    if args.proof:
        # A grey-background visual proof is never included in the delivery receipt.
        proof = png.parent / "proof" / png.name
        files[proof] = without_source_metadata((folder / ("Studio-" + name + ".png")).read_bytes())
        result["proof"] = str(proof)
    check(all(path.resolve().is_relative_to(root) for path in files), "交付文件路径越界。")
    _write(files)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="校验或打包可交互蓝图的透明 PNG 和 JSON")
    parser.add_argument("--probe", type=Path, help="UE 回读的 components.json")
    parser.add_argument("--png", type=Path, help="已有的 512 × 512 透明渲染图")
    parser.add_argument("--project", type=Path, help="可信的 TongTestUE5.uproject")
    parser.add_argument("--editor", type=Path, help="UnrealEditor-Cmd.exe")
    parser.add_argument("--blueprint", help="独立导出时使用的蓝图包路径")
    parser.add_argument("--blend", type=Path, help="与目标 BP 一致的已装配 Blender 源文件")
    parser.add_argument("--blender", type=Path, help="Blender 程序")
    parser.add_argument("--front", choices=["+X", "-X", "+Y", "-Y"], default="+Y", help="模型正面方向")
    parser.add_argument("--proof", action="store_true", help="另存同机位的浅灰底棚拍校样")
    parser.add_argument("--metadata", type=Path, help="含目标蓝图的完整 JSON，代替 --type 和 --owl")
    parser.add_argument("--type", dest="type_name", help="资产类型")
    parser.add_argument("--owl", help="语义类别")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="只校验已有文件，不生成交付包")
    mode.add_argument("--out", type=Path, help="独立导出目录")
    mode.add_argument("--task", type=Path, help="按当前交互任务准备工作区文件，不推进任务")
    args = parser.parse_args(argv)
    try:
        check(not (args.task and args.blueprint), "请使用任务单中的蓝图路径。")
        with TemporaryDirectory(prefix="tongsim-bp-") as folder:
            result = _deliver(args, folder)
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

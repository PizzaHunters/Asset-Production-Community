"""Produce a BP setup plan and an offline acceptance sheet, without launching UE."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

from actions import action_item, infer_actions
from bp_source import ROOT, check, from_package, from_project, from_snapshot, from_probe, read_json

sys.path.insert(0, str(ROOT / "07-asset-validation/scripts"))
from ue_review import ENGINE, record_for


def engineering(item):
    fields = {k: [] for k in ENGINE}
    for mesh in item.get("meshes", []):
        name = mesh["path"].rsplit("/", 1)[-1]
        if mesh.get("size"):
            fields["scale"].append(f"{name} 约 {mesh['size']} cm")
        if mesh.get("collision") is not None:
            fields["collision"].append(f"{name} 简单碰撞 {mesh['collision']}，预设 {mesh.get('preset') or '未记录'}")
        for slot in mesh.get("slots", []):
            short = slot["master"].rsplit("/", 1)[-1] or "待核对"
            fields["materials"].append(f"{name} · {slot['slot']} → {short}")
    if "missing_refs" in item:
        fields["dependencies"] = ["未定位 " + p for p in item["missing_refs"]]
        if not fields["dependencies"]:
            fields["dependencies"].append("已定位扫描到的直接 /Game 引用，软引用和运行时加载仍需验证。")
    return [dict(key=k, label=t, expected=e, method=m, binding="", evidence=fields[k])
            for k, (t, e, m) in ENGINE.items()]


def build(task, item, package):
    ue = task.get("target", {}).get("ue") or {}
    target = ue.get("blueprint", "")
    req = task.get("requirements", {})
    if task:
        check(ue.get("project") == "TongSIM", "请选择 TongSIM 任务单")
        check(task.get("task_id") and target and isinstance(req.get("interactions"), dict),
              "需要含蓝图路径和动作清单的任务单")
    scope = ("standalone" if not task else "target" if package == target else "reference")
    parts = req.get("parts", [])
    actions = req.get("interactions", {}) if task else infer_actions(item)
    rows = [action_item(k, v, item, parts) for k, v in actions.items()]
    notes = list(item.get("notices", []))
    if not item:
        notes.append("按需求生成配置草案，尚未读取目标蓝图。")
    elif item.get("abstract"):
        notes.append("该资产为抽象类，需核对实际运行子类。")
    # Only the actual UE class test can establish an indirect inheritance chain.
    derives = item.get("derives_base_object") if item.get("source_type") == "probe" else None
    if derives is False:
        notes.append("未继承 BaseObject，不能作为新增可交互资产交付。")
    elif derives is True:
        notes.append("UE 已确认继承 BaseObject。")
    else:
        notes.append("需用 UE 回读确认目标蓝图直接或间接继承 BaseObject。")
    if scope != "reference":
        name = item.get("name") or package.rsplit("/", 1)[-1]
        notes.append(f"交互交付需核对透明渲染图 {name}.png 与资产信息 {name}.json。")
    if item.get("source_type") == "single":
        notes.append("仅检查单个文件，未解析父蓝图、网格和外部依赖。")
    if not actions and not task:
        notes.append("无明确动作线索，请按交付需求补充任务单。")
    meshes = item.get("meshes", [])
    if meshes and all(m.get("triangles") is not None for m in meshes):
        total = sum(m["triangles"] for m in meshes)
        names = {m["path"].rsplit("/", 1)[-1] for m in meshes}
        suffix = ""
        if names == {p["mesh"] for p in parts} and req.get("max_triangles"):
            suffix = f"，任务预算 {req['max_triangles']:,}"
        notes.append(f"{len(meshes)} 个直接引用网格的登记三角面合计 {total:,}{suffix}。不含重复实例。")
    exists = bool(item)
    record = record_for(task, package, scope, actions)
    if not exists or item.get("abstract") or derives is False:
        record["scope"] = "unresolved"
    if not task:
        record["task_id"] = item["name"]
    title = task.get("asset", {}).get("display_name") or item.get("name", package)
    return {"title": title, "scope": scope, "thumb": item.get("thumb", ""),
            "target": target, "blueprint": package, "exists": exists,
            "derives_base_object": derives,
            "parent": item.get("parent", ""), "components": item.get("components", []),
            "refs": item.get("refs", []), "findings": notes, "items": rows + engineering(item),
            "record": record, "meshes": meshes, "templates": item.get("templates", []),
            "hierarchy": item.get("hierarchy", []), "source_type": item.get("source_type", "task"),
            "parts": parts, "behavior_verified": False}


def render(data):
    base = Path(__file__).with_name("review.html").read_text("utf8")
    check(base.count("__REVIEW_JSON__") == 1, "页面模板损坏")
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    payload = payload.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    return base.replace("__REVIEW_JSON__", payload)


def output(data, dest):
    dest = dest.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    docs = {"index.html": render(data),
            "interaction.json": json.dumps({k: v for k, v in data.items() if k != "thumb"},
                                           ensure_ascii=False, indent=2) + "\n"}
    for name, text in docs.items():
        path = dest / name
        check(not path.is_symlink() and (not path.exists() or path.read_text("utf8") == text),
              f"目录已有不同版本的文件，请换用新目录 {path}")
    for name, text in docs.items():
        path = dest / name
        if not path.exists():
            with path.open("x", encoding="utf-8", newline="") as f:
                f.write(text)


def run(args):
    task = read_json(args.task) if args.task else {}
    target = (task.get("target", {}).get("ue") or {}).get("blueprint", "")
    parts = task.get("requirements", {}).get("parts", [])
    bp = args.blueprint or target
    if args.asset:
        check(not args.blueprint, "单文件检查按实际文件名标识，不能指定工程身份")
        bp = "file:" + args.asset.name
        item = from_package(args.asset, bp, parts)
    elif args.probe:
        bp = args.blueprint or read_json(args.probe)["blueprint"]
        item = from_probe(args.probe, bp)
    elif args.index:
        check(bp, "请指定完整蓝图包路径")
        item = from_snapshot(args.index, bp)
    elif args.project:
        check(bp, "请指定完整蓝图包路径")
        project_parent = args.project.resolve().parent
        check(not args.out.resolve().is_relative_to(project_parent), "请将结果保存在 UE 工程之外")
        item = from_project(args.project, bp, parts)
    else:
        check(task and not args.blueprint, "请提供任务单、独立蓝图文件、UE 报告或工程来源")
        item = {}
    return build(task, item, bp)


def main():
    parser = argparse.ArgumentParser(description="生成 TongSIM 蓝图配置建议和可填写的工程验收单")
    parser.add_argument("--task", type=Path, help="生产任务单，可单独生成草案")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--project", type=Path, help="TongTestUE5.uproject，不启动 UE")
    source.add_argument("--index", type=Path, help="04-asset-search 离线目录或 index.json")
    source.add_argument("--probe", type=Path, help="UE 读取的组件报告")
    source.add_argument("--asset", type=Path, help="单个 .uasset 文件，仅供独立检查或参考")
    parser.add_argument("--blueprint", help="UE 蓝图完整包路径，缺省取任务目标")
    parser.add_argument("--out", type=Path, required=True, help="独立输出目录")
    args = parser.parse_args()
    try:
        data = run(args)
        output(data, args.out)
        print(json.dumps({"page": str((args.out / "index.html").resolve()), "scope": data["scope"],
                          "blueprint": data["blueprint"], "items": len(data["items"]),
                          "pending": len(data["items"]), "findings": data["findings"]}, ensure_ascii=False))
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()

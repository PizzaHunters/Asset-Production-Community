"""Preview and apply explicit repairs to a new delivery, then rerun file validation."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "07-asset-validation" / "scripts")]
import asset_names
from file_audit import audit, limits
from render_audit import esc, html, table
from repair_rules import plan
from scan_assets import IMAGE, blender_path, digest, discover
from validate import load_task


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")


def preview(report):
    require(report["status"] != "incomplete" and not report["incomplete"],
            "原质检尚未完成，请先解决无法读取或漏检的问题。")
    require(report["inputs"] and report["inputs"].keys() == report["measurements"].keys(),
            "原报告不含完整的实测记录，请重新质检。")
    result = plan(report)
    # A standardized filename (including an ORM merge) can claim an existing
    # name even when none of the original source names collided.
    targets = [Path(a["target"]).stem for a in result["actions"] if a["kind"] in {"rename", "orm"}]
    if targets:
        checked = asset_names.check(targets)
        taken = {r["name"].casefold(): r["paths"] for r in checked["rows"] if r["paths"]}
        allowed = []
        for action in result["actions"]:
            name = Path(action["target"]).stem
            if action["kind"] in {"rename", "orm"} and name.casefold() in taken:
                result["manual"].append(f"修复目标 {name} 已被占用，请先另取名称。"
                                        + "、".join(taken[name.casefold()]))
            else:
                allowed.append(action)
        result["actions"] = allowed
    # Bind the user's choice to file contents, rules and the exact plan, not the wall clock.
    evidence = {k: v for k, v in report.items() if k != "generated_at"}
    raw = json.dumps([evidence, result], sort_keys=True, allow_nan=False)
    return {**result, "version": hashlib.sha256(raw.encode()).hexdigest()}


def reserved(part):
    if hasattr(os.path, "isreserved"):
        return os.path.isreserved(part)
    return PureWindowsPath(part).is_reserved()


def safe_name(rel):
    path = PurePosixPath(rel)
    windows = PureWindowsPath(rel)
    require(not windows.drive and not windows.root and not path.is_absolute()
            and rel == path.as_posix() and path.suffix.lower() in IMAGE | {".fbx"}
            and not any(c in rel for c in "\\:\0")
            and all(not part.startswith(".") and part == part.rstrip(". ")
                    and not reserved(part) for part in path.parts),
            f"不支持此交付路径 {rel}")
    return rel


def selected_actions(report, selected):
    actions = preview(report)["actions"]
    require(isinstance(selected, list) and selected and all(isinstance(i, str) for i in selected),
            "请先勾选要执行的修复项。")
    chosen = set(selected)
    items = [a.copy() for a in actions if a["id"] in chosen]
    require(len(items) == len(chosen) == len(selected), "方案已变化或选项重复，请重新预览。")
    return items


def operations(files, actions):
    """Resolve each final path once. Never apply user-submitted paths or instructions."""
    mapping = {safe_name(k): k for k in files}
    stages, consumed = {}, set()
    for a in actions:
        kind, inputs, target = a["kind"], a["inputs"], safe_name(a["target"])
        require(len(inputs) == (3 if kind == "orm" else 1) and all(k in files for k in inputs),
                "修复文件与送检清单不一致。")
        src = inputs[0]
        if kind in {"rename", "layout"}:
            require(mapping[src] == src and Path(src).suffix.lower() == Path(target).suffix.lower(),
                    "重命名规则冲突。")
            mapping[src] = target
        elif kind == "orm":
            require(not consumed.intersection(inputs) and len(set(inputs)) == 3, "ORM 来源重复。")
            consumed.update(inputs)
        else:
            require(kind in {"loose", "rgb"} and src not in stages, "不支持的处理步骤。")
            stages[src] = kind
    require(not consumed.intersection(stages) and all(mapping[k] == k for k in consumed),
            "同一张图不能既单独修改又作为 ORM 输入。")
    for a in actions:
        if a["kind"] in {"loose", "rgb"}:
            a["target"] = mapping[a["inputs"][0]]
    # by destination, so collisions are caught even for partial selections on Windows.
    output = [(v, [k], stages.get(k)) for k, v in mapping.items() if k not in consumed]
    output.extend((a["target"], a["inputs"], "orm") for a in actions if a["kind"] == "orm")
    prior = Counter(Path(p).stem.casefold() for p in files)
    stems = Counter(Path(p).stem.casefold() for p, _, _ in output)
    names = {p.casefold() for p, _, _ in output}
    require(len(names) == len(output) and all(n <= max(prior[k], 1) for k, n in stems.items()),
            "选中的操作会产生同名文件或资源，请调整选择。")
    for path in names:
        require(not any(p.as_posix() in names for p in PurePosixPath(path).parents),
                "输出文件和文件夹同名，已停止。")
    return output


def process(jobs, tmp, preferred=None):
    if not jobs:
        return {}
    exe = blender_path(preferred)
    require(exe, "未找到 Blender，无法处理文件。")
    request, result = tmp / "jobs.json", tmp / "result.json"
    save(request, jobs)
    cmd = [str(exe), "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
           "--python", str(HERE / "repair_blender.py"), "--", str(request), str(result)]
    try:
        proc = subprocess.run(cmd, cwd=tmp, timeout=300, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        raise ValueError("处理超过 300 秒，请拆分后重试。") from None
    require(not proc.returncode and result.is_file(), "Blender 处理失败，未发布副本。")
    responses = json.loads(result.read_text("utf-8-sig"))
    require(isinstance(responses, list) and len(responses) == len(jobs), "处理结果不完整。")
    details = {}
    for job, response in zip(jobs, responses):
        path = Path(job["output"])
        require(response.get("ok") is True and path.is_file() and not path.is_symlink(),
                f"{path.name} 未处理。{response.get('error', '没有输出文件。')}")
        details[str(path)] = response["detail"]
    return details


def verify_output(before, after, output):
    require(after["status"] != "incomplete", "修复后复检未完成，未发布副本。")
    taken = [i["message"] for i in after.get("issues", []) if i["code"] == "project_name_taken"]
    require(not taken, "复检发现重名，未交付副本。请为新资产另取名称。" + " ".join(taken))
    require(before["triangles"] == after["triangles"], "修复前后三角面数不同，未发布副本。")
    for rel, sources, kind in output:
        src = sources[0]
        if not kind:
            require(before["inputs"][src] == after["inputs"][rel], f"复制文件内容不符 {rel}")
            continue
        a, b = before["measurements"][src], after["measurements"][rel]
        if kind == "loose":
            require(len(a["meshes"]) == len(b["meshes"]) and a.get("ignored") == b.get("ignored"),
                    f"网格或附属物体发生变化 {rel}")
            for old, new in zip(a["meshes"], b["meshes"]):
                # Outlying unused points can inflate bounds. All polygon positions are
                # verified by the binary worker, so only a shrinking box is acceptable.
                allowed = {"vertices", "loose", "size_cm", "min_cm", "max_cm"}
                bounds = (old.get("min_cm"), new.get("min_cm"), new.get("max_cm"), old.get("max_cm"))
                if all(v is None for v in bounds):
                    # If only dimensions were recorded, allow no size change.
                    stable = old["size_cm"] == new["size_cm"]
                else:
                    stable = all(isinstance(v, list) and len(v) == 3 for v in bounds) and all(
                        lo <= nlo <= nhi <= hi for lo, nlo, nhi, hi in zip(*bounds))
                require(stable and not new["loose"] and old["vertices"] - old["loose"] == new["vertices"]
                        and all(new.get(k) == v for k, v in old.items() if k not in allowed),
                        f"松散几何未清理干净或原网格的其他属性发生变化 {rel}")
        else:
            require(b["channels"] == 3 and all(a[k] == b[k] for k in ("width", "height", "bit_depth")),
                    f"贴图尺寸、位深或输出通道异常 {rel}")


def comparison(summary):
    a, b = summary["before"], summary["after"]
    rows = []
    for item in summary["actions"]:
        source = "<br>".join(map(esc, item["inputs"]))
        note = esc(item.get("result", item["note"]))
        rows.append(f'<td class="file">{source}</td><td class="file">{esc(item["target"])}</td><td>{note}</td>')
    return ('<h2>修复前后对照</h2><p>不符合项 '
            f'{a["errors"]} → {b["errors"]}　需复核 {a["warnings"]} → {b["warnings"]}　'
            f'三角面 {a["triangles"]:,} → {b["triangles"]:,}</p>'
            + table(["送检文件", "副本文件", "处理内容"], rows)
            + '<p class="muted">仅输出参检模型和贴图。原件未变，未改写源工程或外部引用。文件名、路径有变化时请复核引用。</p>')


def execute(files, report, selected, dest, *, blender=None):
    """Publish an entire rechecked set atomically, or leave no output at dest."""
    actions = selected_actions(report, selected)
    require(files.keys() == report["inputs"].keys(), "送检文件增减或选择了其他版本，请重新质检。")
    output = operations(files, actions)
    dest = Path(dest).absolute()
    require(not dest.exists() and not dest.is_symlink() and dest == dest.resolve(), "输出位置须为全新目录，不能覆盖或经过链接。")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".repair-", dir=dest.parent) as temp:
        tmp = Path(temp)
        product, scratch = tmp / "publish", tmp / "snapshot"
        delivery = product / "delivery"
        delivery.mkdir(parents=True)
        scratch.mkdir()
        snapshot, jobs = {}, []
        for i, (rel, raw) in enumerate(files.items()):
            source = Path(raw).absolute()
            require(source == source.resolve(strict=True) and source.is_file() and source.suffix.lower() == Path(rel).suffix.lower(), "原件已移动或指向链接。")
            copied = scratch / f"{i}{source.suffix.lower()}"
            shutil.copyfile(source, copied)
            require(digest(copied) == report["inputs"][rel], f"送检后文件已变化，请重新质检 {rel}")
            snapshot[rel] = copied
        for rel, inputs, kind in output:
            target = delivery / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if kind:
                jobs.append({"kind": kind, "inputs": [str(snapshot[k]) for k in inputs], "output": str(target)})
            else:
                shutil.copyfile(snapshot[inputs[0]], target)
        details = process(jobs, tmp, blender)
        for a in actions:
            if a["kind"] in {"loose", "rgb", "orm"}:
                a["result"] = details[str(delivery / a["target"])]
            elif a["kind"] == "rename":
                a["result"] = "已按确认的用途改名并归档。" if a["confirm"] else "已规范文件名并归档。"
            else:
                a["result"] = "已整理目录，文件内容不变。"
        copied = {rel: delivery / rel for rel, _, _ in output}
        after = audit(copied, report["rules"], blender=blender)
        verify_output(report, after, output)
        require(all(digest(Path(raw)) == report["inputs"][k] for k, raw in files.items()),
                "处理期间原文件已变化，请重新质检。")
        fields = ("status", "triangles", "errors", "warnings", "incomplete")
        summary = dict(before={k: report[k] for k in fields}, after={k: after[k] for k in fields}, actions=actions)
        now = datetime.now().astimezone()
        title = str(report.get("submission") or report["rules"].get("task_id") or "送检资产")
        after.update(repair=summary, submission=title.removesuffix(" · 修复复检") + " · 修复复检",
                     generated_at=now.isoformat(timespec="seconds"))
        save(product / "report.json", after)
        save(product / "repair.json", {**summary, "original": report["inputs"], "outputs": after["inputs"],
                                       "rules": report["rules"], "not_submitted": report.get("skipped", [])})
        page = html(after, after["submission"], now.strftime("%Y-%m-%d %H:%M:%S %z"))
        page = page.replace("</header>", "</header>" + comparison(summary), 1)
        (product / "report.html").write_text(page, encoding="utf-8")
        require(not dest.exists(), "输出目录已存在，已停止。")
        product.rename(dest)
    return after



def main():
    cli = argparse.ArgumentParser(description="先质检并预览，指定预览版本和操作编号后生成新副本。")
    cli.add_argument("source", type=Path)
    cli.add_argument("--task", type=Path)
    cli.add_argument("--max-triangles", type=int)
    cli.add_argument("--require-pbr", action="store_true")
    cli.add_argument("--apply", metavar="VERSION", help="预览返回的 version")
    cli.add_argument("--select", nargs="+", metavar="ID", help="逐项确认预览中的操作编号")
    cli.add_argument("--out", type=Path, help="交付目录以外的全新输出目录")
    args = cli.parse_args()
    src = args.source.absolute()
    require(src == src.resolve(strict=True) and src.parent != src, "请选择真实的交付文件夹或 FBX 文件。")
    settings = limits(load_task(args.task) if args.task else None, args.max_triangles, args.require_pbr)
    if src.is_file() and (settings["pbr"] or settings["textures"] or len(settings["models"] or []) > 1):
        raise ValueError("完整 PBR 检查和多文件任务请选择交付目录。")
    files, skipped = discover(src)
    report = audit(files, settings, skipped=skipped)
    report["submission"] = src.name
    spec = preview(report)
    if args.apply is None:
        require(not args.select and not args.out, "请先预览，再同时提供 --apply、--select 和 --out。")
        print(json.dumps({**spec, "status": report["status"], "issues": report["issues"]}, ensure_ascii=False, indent=2))
        return 0
    require(args.apply == spec["version"], "文件或方案已变化，请重新预览。")
    require(args.out and args.select and not args.out.resolve().is_relative_to(src),
            "请明确选择操作编号，并指定原始交付包之外的新目录。")
    after = execute(files, report, args.select, args.out)
    print(json.dumps({"status": after["status"], "changes": after["repair"],
                      "output": str(args.out.resolve())}, ensure_ascii=False, indent=2))
    return {"pass": 0, "review": 3, "fail": 1}[after["status"]]


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"未交付修复副本。{exc}", file=sys.stderr)
        sys.exit(2)

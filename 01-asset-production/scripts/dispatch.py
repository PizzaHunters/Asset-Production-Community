# /// script
# requires-python = ">=3.10"
# dependencies = ["jsonschema>=4.22,<5", "Pillow>=11.3"]
# ///
"""Local single-writer task ledger. Explicit repair writes a new file set. No UE or publishing."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

from flow import FOLDERS, OWNERS, Flow, RESULT, plan_path, require, validate

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "03-asset-planning" / "scripts"))
import planning

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "07-asset-validation" / "scripts"))
import asset_names
import pipeline_audit
import ue_review
from render_audit import html as render_report

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "08-asset-repair" / "scripts"))
import repair_pipeline

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "10-asset-interaction" / "scripts"))
import bp_delivery

WORKSPACE = Path(__file__).resolve().parents[2] / "16-asset-workspace"


def load(path, *, digest=None):
    raw = path.read_bytes()
    if digest is not None:
        require(hashlib.sha256(raw).hexdigest() == digest, f"交付文件已变化 {path.name}")

    def pairs(items):
        require(len(items) == len(dict(items)), f"{path} 有重复的 JSON 键")
        return dict(items)
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=pairs)


def sha256(root, name):
    path = root / name
    require(path.resolve().is_relative_to(root.resolve()), f"路径越界 {name}")
    require(path.is_file() and path.stat().st_size > 0, f"交付文件缺失或为空 {name}")
    digest = hashlib.sha256()
    with path.open("rb") as src:
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_plan(root, flow, *, accepting=False):
    entry = flow.active.get("plan")
    if entry:
        version = entry["result"]["revision"]
        rel = plan_path(version)
        path = root / rel
        require(path.resolve().is_relative_to(root.resolve()), "计划路径越界")
        planning.check(load(path, digest=entry["files"][rel]), flow, OWNERS, version,
                       verify_specs=accepting)


def check_evidence(root, flow, *, accepting_plan=False):
    check_plan(root, flow, accepting=accepting_plan)
    for name in flow.task["asset"]["references"]:
        sha256(root, name)
    for stage, files in flow.effective_files():
        if stage == "plan":
            continue
        for name, expected in files.items():
            require(sha256(root, name) == expected, f"交付文件已变化 {name}，请退回对应步骤")


@contextmanager
def lock(path):
    marker = path.with_suffix(".lock")
    try:
        handle = marker.open("x", encoding="utf-8")
    except FileExistsError:
        raise ValueError(f"任务正在写入，请检查锁 {marker}") from None
    try:
        with handle:
            handle.write(str(os.getpid()))
        yield
    finally:
        marker.unlink(missing_ok=True)


def save(path, data):
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as out:
            tmp = Path(out.name)
            json.dump(data, out, ensure_ascii=False, indent=2, allow_nan=False)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def check_new_names(task, *, pending_search=False):
    # A task's MI list can include references. Only the import manifest distinguishes
    # new instances from those explicitly marked for reuse.
    proposed = asset_names.check(asset_names.proposed(task, include_instances=False))
    if not pending_search:
        conflicts = [row for row in proposed["rows"] if row["paths"]]
        require(not conflicts, "新增资产名称已占用，请修改新任务的名称，保留原资产。\n" +
            "\n".join(row["name"] + "  " + "、".join(row["paths"]) for row in conflicts))
    return proposed


def init(template, workspace):
    task = load(template)
    flow = Flow(task)
    require(not task["history"], "只从未启动的任务单建单")
    proposed = check_new_names(task, pending_search=task["workflow"]["search"])
    directory = workspace / task["task_id"]
    directory.mkdir(parents=True, exist_ok=False)
    for name in FOLDERS:
        (directory / name).mkdir()
    save(directory / "task.json", task)
    return {"task": str(directory / "task.json"), "name_check": proposed, **flow.describe()}


def check_interaction(root, flow, files):
    """Validate fresh submissions only. Historical receipts remain replayable."""
    png, metadata, probe = flow.interaction_paths()
    for path in (png, metadata, probe):
        names = [p for p in files if Path(p).name.casefold() == Path(path).name.casefold()]
        require(names == [path], f"交互交付需包含当前修订的唯一文件 {path}")
    package = flow.target["ue"]["blueprint"]
    name = package.rsplit("/", 1)[-1]
    data = load(root / metadata, digest=files[metadata])
    require(isinstance(data, dict) and list(data) == [name], f"单件交付的 JSON 顶层应只有 {name}")
    bp_delivery.verify_delivery(package, load(root / probe, digest=files[probe]), root / png, data)
    require(sha256(root, png) == files[png], "渲染图在检查期间发生变化")


def update(path, receipt, human=False):
    validate(RESULT, receipt)
    require((receipt["module"] == "human") == human, "人工决定请使用 review 或 resume")
    with lock(path):
        task = load(path)
        flow = Flow(task)
        require(path.parent.name == task["task_id"] and path.name == "task.json",
                "只能更新 <task_id>/task.json，模板请先 init")
        # Validate owner, revision and paths before opening any submitted files.
        files = dict.fromkeys(receipt.get("outputs", []))
        flow.consume(receipt, files)
        if (receipt["stage"] == "search" and receipt["outcome"] == "done"
                and receipt.get("strategy") in {"create", "adapt"}):
            check_new_names(task)
        for name in files:
            files[name] = sha256(path.parent, name)
        if receipt["stage"] == "interaction" and receipt["outcome"] == "done":
            check_interaction(path.parent, Flow(task), files)
        if receipt["stage"] == "file_check" and receipt["outcome"] in ("done", "failed"):
            expected_hash = next(iter(files.values()))
            pipeline_audit.verify(path.parent, Flow(task), receipt, lambda p: load(p, digest=expected_hash))
        if receipt["stage"] == "repair" and receipt["outcome"] == "done":
            previous = Flow(task)
            if previous.repair_gate == "file_check":
                check_evidence(path.parent, previous)
                if receipt["actor"] == "asset-repair":
                    repair_pipeline.verify(path.parent, previous, receipt, files, load)
        if receipt["stage"] == "ue_check" and receipt["outcome"] in ("done", "failed"):
            report_path = ue_review.paths(receipt["revision"])[0]
            require(report_path in files, "工程质检须提交 " + report_path)
            report = load(path.parent / report_path, digest=files[report_path])
            ue_review.verify(Flow(task), receipt, report)
        if not flow.blocked:
            check_evidence(path.parent, flow, accepting_plan=receipt["stage"] == "plan" and receipt["outcome"] == "done")
        entry = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "input_hash": flow.input_hash, "result": receipt, "files": files}
        task["history"].append(entry)
        task["state"] = flow.state()
        checked = Flow(task)
        save(path, task)
        return checked.describe()


def write_new(path, data):
    # Idempotent retries may finish an interrupted pair, but never overwrite another draft.
    if path.exists():
        require(json.dumps(load(path), sort_keys=True) == json.dumps(data, sort_keys=True),
                f"已有不同内容，请先核对 {path}")
        return
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False, allow_nan=False)
        file.write("\n")


def plan_task(path, design=None, write=False):
    flow = Flow(load(path))
    require(flow.stage == "plan" and not flow.blocked, "任务当前不在可规划状态")
    plan = planning.build(flow, OWNERS, design)
    if not write:
        return plan
    root = path.resolve().parent
    require(root.name == flow.task["task_id"] and path.name == "task.json",
            "只在 <task_id>/task.json 工作区写计划，模板请先 init")
    check_evidence(root, flow)
    rel = plan_path(flow.revision)
    output = root / rel
    result = output.with_name("plan.result.json")
    for dest in (output, result):
        require(dest.resolve().is_relative_to(root.resolve()), "计划路径越界")
    receipt = {
        "task_id": flow.task["task_id"], "revision": flow.revision, "stage": "plan",
        "module": OWNERS["plan"], "actor": "asset-planning", "outcome": "done",
        "summary": f"已规划 {len(flow.meshes)} 个部件、{len(flow.maps)} 张贴图、"
                   f"{len(flow.req['interactions'])} 项交互。待核实 {len(plan['design']['verify'])} 项。",
        "outputs": [rel],
    }
    validate(RESULT, receipt)
    with lock(path):
        require(flow.task == load(path), "任务已变化，请重新规划")
        output.parent.mkdir(parents=True, exist_ok=True)
        write_new(output, plan)
        write_new(result, receipt)
    return {"plan": str(output), "result": str(result), "state": flow.state()}


def inspect_task(path, write=False):
    root = path.resolve().parent
    flow = Flow(load(path))
    require(root.name == flow.task["task_id"] and path.name == "task.json", "请选择工作区任务单。")
    check_evidence(root, flow)
    report = pipeline_audit.inspect(root, flow)
    receipt = pipeline_audit.receipt(report)
    validate(RESULT, receipt)
    if not write:
        return report
    output, page, result = [root / f for f in pipeline_audit.paths(flow.revision)]
    require(all(p.resolve().is_relative_to(root) for p in (output, page, result)), "报告路径越界")
    with lock(path):
        require(flow.task == load(path), "任务已变化，请重新检测")
        output.parent.mkdir(parents=True, exist_ok=True)
        body = render_report(report, flow.task["asset"]["display_name"], f"任务版本 {flow.revision}")
        write_new(output, report)
        if not page.exists():
            with page.open("x", encoding="utf-8", newline="") as out:
                out.write(body)
        else:
            require(page.read_text("utf-8") == body, "此版本已有其他 HTML 报告")
        write_new(result, receipt)
    return {"status": report["status"], "html": str(page), "json": str(output), "result": str(result),
            "uv_utilization": report["uv_utilization"],
            "outcome": receipt["outcome"], "state": flow.state()}


def repair_task(path, write=False):
    """Preview or execute approved cleanup. Only apply can replace registered files."""
    root = path.resolve().parent
    flow = Flow(load(path))
    require(root.name == flow.task["task_id"] and path.name == "task.json", "请选择工作区任务单。")
    check_evidence(root, flow)
    if not write:
        return repair_pipeline.run(root, flow, load, write_new, False)
    with lock(path):
        require(flow.task == load(path), "任务已变化，请重新预览修复方案。")
        return repair_pipeline.run(root, flow, load, write_new, True)


def ue_check(path, record=None, write=False):
    """Create a blank review record or evaluate an exported one. No task progress here."""
    root = path.resolve().parent
    flow = Flow(load(path))
    require(root.name == flow.task["task_id"] and path.name == "task.json", "请选择工作区任务单。")
    check_evidence(root, flow)
    blank = ue_review.required_record(flow)
    if record is None:
        require(not write, "请用 --record 指定已经填写的 UE 验收记录")
        return blank
    report = load(record)
    receipt = ue_review.receipt(flow, report)
    validate(RESULT, receipt)
    if not write:
        return receipt
    output, result = [root / f for f in ue_review.paths(flow.revision)]
    require(all(p.resolve().is_relative_to(root) for p in (output, result)), "报告路径越界")
    with lock(path):
        require(flow.task == load(path), "任务已变化，请重新核对验收记录")
        output.parent.mkdir(parents=True, exist_ok=True)
        write_new(output, report)
        write_new(result, receipt)
    return {"outcome": receipt["outcome"], "json": str(output), "result": str(result),
            "state": flow.state()}


def cli():
    parser = argparse.ArgumentParser(description="TongSIM 资产任务调度")
    commands = parser.add_subparsers(dest="cmd", required=True)
    review = commands.add_parser("ue-check", help="核对工程与 BP 逐项实测记录，缺省预览空白记录")
    review.add_argument("task", type=Path)
    review.add_argument("--record", type=Path)
    review.add_argument("--write", action="store_true", help="保存工程验收报告与回执，不推进任务")
    repair = commands.add_parser("repair", help="预览当前文件返修，仅清理孤立顶点")
    repair.add_argument("task", type=Path)
    repair.add_argument("--write", action="store_true", help="创建修复副本、复检并输出回执，不推进任务")
    inspect = commands.add_parser("inspect", help="用 Blender 实测当前任务的有效 FBX 和贴图")
    inspect.add_argument("task", type=Path)
    inspect.add_argument("--write", action="store_true", help="保存报告与回执，不推进任务")
    draft = commands.add_parser("draft", help="把 Codex 的结构化需求补全为初始任务单")
    draft.add_argument("brief", type=Path)
    draft.add_argument("--out", type=Path)
    plan = commands.add_parser("plan", help="预览或生成制作计划和回执，保留任务进度")
    plan.add_argument("task", type=Path)
    plan.add_argument("--design", type=Path, help="按部件、材质、交互补充制作方法")
    plan.add_argument("--write", action="store_true")
    create = commands.add_parser("init", help="从准备好的初始任务单建立工作区")
    create.add_argument("template", type=Path)
    create.add_argument("--workspace", type=Path, default=WORKSPACE)
    for cmd in ("check", "names", "next", "apply", "review", "resume"):
        sub = commands.add_parser(cmd)
        sub.add_argument("task", type=Path)
        if cmd == "apply":
            sub.add_argument("result", type=Path)
        elif cmd in ("review", "resume"):
            sub.add_argument("--revision", required=True, type=int)
            sub.add_argument("--actor", required=True)
            sub.add_argument("--note", required=True)
            if cmd == "review":
                sub.add_argument("decision", choices=("approved", "rejected"))
            else:
                sub.add_argument("--restart-from", required=True)
    args = parser.parse_args()
    if args.cmd == "ue-check":
        return ue_check(args.task, args.record, args.write)
    if args.cmd == "repair":
        return repair_task(args.task, args.write)
    if args.cmd == "inspect":
        return inspect_task(args.task, args.write)
    if args.cmd == "draft":
        task = planning.draft(load(args.brief))
        Flow(task)
        if args.out:
            write_new(args.out, task)
        return task
    if args.cmd == "plan":
        return plan_task(args.task, load(args.design) if args.design else None, args.write)
    if args.cmd == "init":
        return init(args.template, args.workspace)
    if args.cmd == "apply":
        return update(args.task, load(args.result))
    task = load(args.task)
    flow = Flow(task)
    if args.cmd == "names":
        return asset_names.check(asset_names.proposed(task))
    if args.cmd == "next":
        if not flow.blocked:
            check_plan(args.task.parent, flow)
        return flow.describe()
    if args.cmd == "check":
        check_evidence(args.task.parent, flow)
        return {"valid": True, "task_id": task["task_id"], **flow.state()}
    receipt = {"task_id": task["task_id"], "revision": args.revision, "stage": flow.stage,
               "module": "human", "actor": args.actor, "summary": args.note,
               "outcome": "resumed" if args.cmd == "resume" else args.decision}
    if args.cmd == "resume":
        receipt["restart_from"] = args.restart_from
    return update(args.task, receipt, human=True)


if __name__ == "__main__":
    try:
        print(json.dumps(cli(), ensure_ascii=False, indent=2))
    except (ValueError, OSError) as exc:
        print(f"任务未更新。{exc}", file=sys.stderr)
        sys.exit(2)

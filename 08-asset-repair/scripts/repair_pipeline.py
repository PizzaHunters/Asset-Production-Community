"""Register a full replacement set for an approved loose-vertex repair only."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from flow import RESULT, Flow, require, validate
from file_audit import limits
from scan_assets import digest
import pipeline_audit


def paths(revision):
    return [f"validation/r{revision}/repair{suffix}.json" for suffix in ("", ".result")]


def prepare(root, flow, load):
    require(flow.stage == "repair" and flow.repair_gate == "file_check" and not flow.blocked,
            "仅支持文件质检后进入 repair 的任务。")
    entry = flow.active["file_check"]
    previous = entry["result"]
    rel = pipeline_audit.paths(previous["revision"])[0]
    report = load(root / rel, digest=entry["files"][rel])
    files = pipeline_audit.collect(root, flow)
    expected = {rel: h for _, group in flow.effective_files() for rel, h in group.items() if rel in files}
    scope = {"task_id": flow.task["task_id"], "input_hash": flow.input_hash,
             "spec_revision": flow.task["spec_revision"], "revision": flow.revision - 1}
    require(report.get("scope") == scope and report.get("rules") == limits(flow.task)
            and report.get("inputs") == expected, "质检报告与本次修复任务不匹配。")
    require(previous.get("auto_fix") is True and report.get("status") == "fail"
            and pipeline_audit.can_clean_loose(report),
            "自动返修只处理孤立顶点，不接受其他问题或未完成的检查。")
    targets = {k: f"{k.split('/')[0]}/r{flow.revision}/{Path(k).name}" for k in sorted(files)}
    return report, files, targets


def candidate_files(report):
    return {rel for rel, row in report["measurements"].items()
            if any(mesh.get("loose", 0) for mesh in row.get("meshes", []))}


def check_result(before, after, digests):
    advice = [i for i in before["issues"] if pipeline_audit.is_uv_advice(i)]
    require(after.get("status") == ("review" if advice else "pass")
            and after.get("issues", []) == advice
            and after.get("uv_utilization") == before.get("uv_utilization")
            and after.get("rules") == before["rules"] and after.get("inputs") == digests
            and after.get("per_model") == before["per_model"],
            "修复后复检未通过，或产物、规则、各部件面数发生变化。")
    changed = {rel for rel, h in digests.items() if h != before["inputs"][rel]}
    require(changed == candidate_files(before), "实际变化的文件与孤立点清理范围不一致。")


def receipt(flow, targets, failure=None):
    result = {"task_id": flow.task["task_id"], "revision": flow.revision, "stage": "repair",
              "module": "asset-repair", "actor": "asset-repair"}
    if failure:
        result.update(outcome="blocked", summary=f"自动清理未完成，请人工核对。{failure}")
    else:
        result.update(outcome="done", summary="已按登记文件清理孤立顶点。提交副本后须重新执行文件质检。",
                      outputs=[paths(flow.revision)[0], *targets.values()])
    validate(RESULT, result)
    return result


def verify(root, flow, submitted, hashes, load):
    """Check the original set and its replacement before making the latter effective."""
    before, _, targets = prepare(root, flow, load)
    require(submitted == receipt(flow, targets), "修复回执与本次任务不一致。")
    rel = paths(flow.revision)[0]
    record = load(root / rel, digest=hashes[rel])
    require(isinstance(record, dict) and isinstance(record.get("recheck"), dict)
            and record.get("source") == before["inputs"] and record.get("scope") == before["scope"]
            and record.get("targets") == targets, "修复报告未对应原交付、任务版本或替换清单。")
    check_result(before, record["recheck"], {src: hashes[out] for src, out in targets.items()})


def run(root, flow, load, write_new, write):
    # Standalone repair.py has no dependency on the scheduler.
    import repair

    before, files, targets = prepare(root, flow, load)
    options = repair.plan(before)
    selected = [a for a in options["actions"] if a["kind"] == "loose"]
    plan = {"actions": selected, "targets": targets, "state": flow.state()}
    if not write:
        return plan
    record, result = [root / name for name in paths(flow.revision)]
    for dest in (record, result, *(root / out for out in targets.values())):
        require(dest.resolve() == dest and not dest.exists(), f"修复目标已存在或路径重定向，请先核对 {dest}")
    out = receipt(flow, targets)
    # Validate paths and the replacement set against the same rules used by apply.
    Flow(flow.task).consume(out, dict.fromkeys(out["outputs"]))
    with TemporaryDirectory(prefix="tong-repair-") as staging:
        temp = Path(staging) / "run"
        try:
            require(selected and {src for a in selected for src in a["inputs"]} == candidate_files(before),
                    "没有覆盖全部异常文件的安全修复方案。")
            after = repair.execute(files, before, [a["id"] for a in selected], temp)
            new = {rel: temp / "delivery" / rel for rel in files}
            digests = {rel: digest(src) for rel, src in new.items()}
            check_result(before, after, digests)
        except (ValueError, OSError, RuntimeError) as exc:
            out = receipt(flow, targets, failure=str(exc) or "请检查 Blender 运行环境。")
        require(all(digest(src) == before["inputs"][rel] for rel, src in files.items()),
                "修复期间原交付文件发生变化，未登记结果。")
        result.parent.mkdir(parents=True, exist_ok=True)
        if out["outcome"] == "done":
            for rel, target in targets.items():
                destination = root / target
                destination.parent.mkdir(parents=True, exist_ok=True)
                with new[rel].open("rb") as source, destination.open("xb") as stream:
                    shutil.copyfileobj(source, stream)
                require(digest(destination) == digests[rel], "复制后文件摘要不一致。")
            write_new(record, {"source": before["inputs"], "scope": before["scope"],
                               "targets": targets, "recheck": after})
        write_new(result, out)
    return {"result": str(result), "outcome": out["outcome"], "summary": out["summary"], "state": flow.state()}

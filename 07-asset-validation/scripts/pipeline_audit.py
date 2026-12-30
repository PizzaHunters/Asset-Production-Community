"""Bridge for asset-production. Standalone checks never import the scheduler."""
import json
from pathlib import Path

from file_audit import audit, limits
from scan_assets import IMAGE


def paths(revision):
    parent = f"validation/r{revision}"
    return [parent + "/file_check" + ext for ext in (".json", ".html", ".result.json")]


def collect(root, flow):
    """Use only effective receipts. Ignore preliminary work and superseded repairs."""
    files = {}
    for _, outputs in flow.effective_files():
        for rel in outputs:
            suffix = Path(rel).suffix.lower()
            if ((rel.startswith("models/") and suffix == ".fbx")
                    or (rel.startswith("textures/") and suffix in IMAGE)):
                path = root / rel
                if not path.resolve().is_relative_to(root.resolve()):
                    raise ValueError(f"文件路径越界 {rel}")
                files[rel] = path
    return files


def inspect(root, flow):
    if flow.stage != "file_check" or flow.blocked:
        raise ValueError("当前任务没有处于可执行的文件质检阶段。")
    files = collect(root, flow)
    scope = {"task_id": flow.task["task_id"], "revision": flow.revision,
             "input_hash": flow.input_hash, "spec_revision": flow.task["spec_revision"]}
    report = audit(files, limits(flow.task), scope=scope)
    inputs = {k: h for _, out in flow.effective_files() for k, h in out.items() if k in files}
    if inputs != report["inputs"]:
        raise ValueError("质检输入与已登记版本不一致，请退回对应的制作步骤。")
    return report


def is_uv_advice(issue):
    return (issue.get("group") == "uv" and issue.get("code") == "uv_utilization"
            and issue.get("severity") == "warning")


def can_clean_loose(report):
    other = [i for i in report.get("issues", []) if not is_uv_advice(i)]
    return bool(other) and all(i["code"] == "loose" for i in other)


def receipt(report):
    ctx = report["scope"]
    status = report["status"]
    path = paths(ctx["revision"])[0]
    # Non-blocking warnings stay in the recorded file report for final human review.
    outcome = {"pass": "done", "fail": "failed", "incomplete": "blocked", "review": "done"}[status]
    result = {
        "task_id": ctx["task_id"], "revision": ctx["revision"], "stage": "file_check",
        "module": "asset-validation", "actor": "asset-validation", "outcome": outcome,
        "summary": f"实测 {report['triangles']} 面，{report['errors']} 项不符合，"
                   f"{report['warnings']} 项复核，{report['incomplete']} 项未完成。详见 {path}",
    }
    if outcome != "blocked":
        result.update(outputs=[path], checks=report["checks"])
        if report["per_model"]:
            result["triangles"] = report["per_model"]
        if outcome == "failed":
            # Only well-defined loose-geometry cleanup is routed to automatic repair.
            result["auto_fix"] = can_clean_loose(report)
    return result


def verify(root, flow, submitted, load):
    rel = paths(flow.revision)[0]
    path = root / rel
    if submitted.get("outputs") != [rel] or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"文件质检只接受 {rel}")
    saved = load(path)
    if not isinstance(saved, dict) or not saved.get("measurements"):
        raise ValueError("文件质检报告缺失实测数据。")
    fresh = inspect(root, flow)
    def canonical(x):
        return json.dumps(x, sort_keys=True, allow_nan=False)
    if canonical(saved) != canonical(fresh):
        raise ValueError("文件质检报告与当前实测结果不符。请重新运行质检。")
    expected = receipt(fresh)
    for key in ("outcome", "checks", "triangles", "auto_fix", "outputs"):
        if canonical(expected.get(key)) != canonical(submitted.get(key)):
            raise ValueError(f"质检回执字段 {key} 与报告不一致。")

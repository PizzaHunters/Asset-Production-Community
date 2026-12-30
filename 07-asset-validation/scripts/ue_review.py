"""Offline review record contract shared by BP inspection and the production gate."""
from __future__ import annotations

import hashlib
import json


ENGINE = {
    "scale": ("尺寸与比例", "尺寸、朝向和相对缩放与任务要求一致。",
              "放入测试关卡，对照实物尺寸或标尺，记录实际尺寸、单位与缩放。"),
    "materials": ("材质与贴图", "逐槽材质实例、母材质、贴图和显示效果符合约定。",
                  "在网格编辑器逐槽核对母材质路径和贴图。在场景检查透明排序、正反面和法线。"),
    "collision": ("碰撞", "碰撞贴合可用区域，交互部件移动时碰撞正确跟随。",
                  "显示碰撞，测试接近、接触和运动极限。容器另测入口、内腔和底部。"),
    "dependencies": ("依赖与加载", "目标工程可独立加载，无缺失引用或测试资源依赖。",
                     "在 TongSIM 重新加载目标资源，检查引用查看器、编译和加载日志。"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def record_for(task, blueprint, scope, actions):
    """Include the full task inputs, stage and version identity, never a prior test result."""
    raw = {k: v for k, v in task.items() if k not in ("history", "state")}
    state = task.get("state", {})
    target = task.get("target", {}).get("ue") or {}
    digest = hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest()
    return {
        "schema": "ue-review/1", "task_id": task.get("task_id", ""),
        "asset_version": task.get("asset", {}).get("version"),
        "revision": state.get("revision", 0), "stage": state.get("stage", "independent"),
        "input_hash": digest, "scope": scope, "project": target.get("project", "TongSIM"),
        "blueprint": blueprint, "target": target.get("blueprint", ""),
        "tester": "", "build": "",
        "checks": {name: {"status": "pending", "actual": ""}
                   for name in [*("interaction." + k for k in actions), *ENGINE]},
    }


def required_record(flow):
    target = flow.target["ue"]
    require(target and flow.stage == "ue_check" and not flow.blocked,
            "当前不在 UE 工程质检阶段。独立评审不会改变任务状态。")
    return record_for(flow.task, target.get("blueprint", ""), "target", flow.req["interactions"])


def paths(revision):
    folder = f"validation/r{revision}"
    return f"{folder}/ue_check.json", f"{folder}/ue_check.result.json"


def validate_record(flow, report):
    """Check identity and human observations; never infer a pass from a component name."""
    expected = required_record(flow)
    require(isinstance(report, dict) and set(report) == set(expected), "工程验收记录结构错误")
    require(report.get("scope") == "target", "参考蓝图或独立评审不能代替目标工程验收")
    for key in expected.keys() - {"checks", "tester", "build"}:
        require(type(report[key]) is type(expected[key]) and report[key] == expected[key],
                f"工程验收记录与任务不匹配 {key}")
    for key in ("tester", "build"):
        require(isinstance(report[key], str) and report[key].strip(), "请记录测试人和工程构建版本")
    checks = report["checks"]
    require(isinstance(checks, dict) and set(checks) == set(flow.checks("ue_check")),
            "请逐项核对工程与任务动作，检查项不一致")
    outcome = {}
    for name, row in checks.items():
        require(isinstance(row, dict) and set(row) == {"status", "actual"}, f"{name} 记录结构错误")
        require(row["status"] in ("passed", "failed"), f"{name} 尚未实测")
        require(isinstance(row["actual"], str) and row["actual"].strip(), f"{name} 缺少实测现象")
        outcome[name] = row["status"] == "passed"
    return outcome


def receipt(flow, report):
    checks = validate_record(flow, report)
    failed = [k for k, ok in checks.items() if not ok]
    data = {"task_id": flow.task["task_id"], "revision": flow.revision, "stage": "ue_check",
            "module": "asset-validation", "actor": report["tester"], "checks": checks,
            "outputs": [paths(flow.revision)[0]], "outcome": "failed" if failed else "done",
            "summary": ("工程复查未通过 " + "、".join(failed) if failed else
                        f"已记录 {len(checks)} 项 UE 工程实测，全部通过。")}
    if failed:
        data["auto_fix"] = False
    return data


def verify(flow, result, report):
    expected = receipt(flow, report)
    for k in ("actor", "outcome", "checks"):
        require(result.get(k) == expected[k], f"UE 回执与实测记录不一致 {k}")

"""Build a reviewable plan from a validated task. No tools are executed here."""
import json
from pathlib import Path
import subprocess

from jsonschema import Draft202012Validator

HOME = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((HOME / "plan.schema.json").read_text("utf-8"))
PLAN = Draft202012Validator(SCHEMA)
DESIGN = PLAN.evolve(schema=SCHEMA["$defs"]["design"])

# Human-readable instructions are suggestions. Tool availability is checked by the executor.
STEPS = {
    "search": ("素材库、模板库", "记录候选来源及版本，选择复用、改造或新建"),
    "concept": ("参考图与效果图工具", "效果图及对应的部件和材质说明"),
    "concept_review": ("人工评审", "确认外观、比例和拆分方式，或给出修改意见"),
    "model": ("Blender", "按轴心和拆分要求导出独立 FBX"),
    "texture": ("贴图工具", "按用途制作纹理并核对通道"),
    "file_check": ("Python、Blender", "逐部件统计三角面，提交文件质检报告"),
    "ue_import": ("UE 编辑器、UE Python", "导入目录、材质实例与碰撞配置记录"),
    "interaction": ("UE 蓝图", "确认继承 BaseObject，交付同名 512 × 512 透明 PNG 缩略图和 JSON 标注信息文件，记录组件、初始状态和动作测试步骤"),
    "annotate": ("标注工具", "资产类别、属性、用途和语义标签"),
    "ue_check": ("UE 测试关卡", "工程质检报告与可复现的验证步骤"),
    "final_review": ("人工评审", "按验收项给出通过或退回意见"),
    "publish": ("资产管理平台", "授权发布后的版本、路径和入库凭据"),
}
USAGE = {
    "D": "基础色", "DA": "基础色和透明度", "N": "切线空间法线",
    "ORM": "R 环境光遮蔽，G 粗糙度，B 金属度", "Mask": "分区遮罩",
    "A": "透明度", "R": "粗糙度", "M": "金属度", "AO": "环境光遮蔽",
    "E": "自发光", "S": "高光", "B": "凹凸",
}
BASE_SPECS = [
    "01-asset-standards/01-asset-naming.md",
    "01-asset-standards/03-static-mesh.md",
    "09-acceptance/01-review-checklist.md",
]


def expect(ok, message):
    if not ok:
        raise ValueError(message)


def validate(validator, data):
    err = next(validator.iter_errors(data), None)
    if err:
        raise ValueError(f"计划 {err.json_path}  {err.message}")


def draft(data):
    """Codex extracts the brief. Fill only project defaults, never infer scope from keywords."""
    expect(isinstance(data, dict), "需求拆解应为 JSON 对象")
    allowed = {"task_id", "asset", "requirements", "target", "workflow", "spec_revision"}
    expect(not data.keys() - allowed, f"不支持的需求字段 {sorted(data.keys() - allowed)}")
    for key in ("asset", "requirements", "target", "workflow"):
        expect(isinstance(data.get(key, {}), dict), f"{key} 应为对象")
    rev = data.get("spec_revision")
    if rev is None:
        proc = subprocess.run(["git", "log", "-1", "--format=%H", "--", "02-asset-specification"],
                              cwd=HOME.parent, capture_output=True, text=True)
        expect(proc.returncode == 0 and proc.stdout.strip(), "未找到规范提交，请指定 spec_revision")
        rev = proc.stdout.strip()
    return {
        "schema_version": "1.0", "task_id": data.get("task_id"),
        "asset": {"version": 1, "references": [], **data.get("asset", {})},
        "spec_revision": rev,
        "requirements": {"unit": "cm", "front": "Y+", "interactions": {}, **data.get("requirements", {})},
        "target": {"ue": None, "annotation": False, "publish": False, **data.get("target", {})},
        "workflow": {"search": False, "concept_review": False, "max_auto_repairs": 0,
                     **data.get("workflow", {})},
        "state": {"revision": 0, "status": "ready", "stage": "plan"}, "history": [],
    }


def default_design(flow):
    return {
        "parts": {p["mesh"]: f"单独建模，轴心放在{p['pivot']}，按实物比例检查轮廓。"
                  for p in flow.req["parts"]},
        "materials": ["按任务单的贴图用途和表面分区规划材质。"] if flow.maps else ["按表面分区指定材质。"],
        "interactions": {key: f"在蓝图中实现 {key} 并在关卡验证。"
                         for key in flow.req["interactions"]},
        "verify": [], "extra_specs": [],
    }


def stages(flow, owners):
    # This describes the branches available BEFORE search, even when checking a replay.
    for stage in flow.route(strategy="create")[1:-1]:
        tool, output = STEPS[stage]
        step = {"stage": stage, "module": owners[stage], "tool": tool, "deliverable": output}
        if flow.policy["search"] and stage in ("model", "texture"):
            step["when"] = "create_or_adapt"
        yield step


def build(flow, owners, design=None, *, revision=None, verify_specs=True):
    task, req = flow.task, flow.req
    design = default_design(flow) if design is None else design
    validate(DESIGN, design)
    expect(set(design["parts"]) == set(flow.meshes), "制作方案必须逐一覆盖任务部件")
    expect(design["interactions"].keys() == req["interactions"].keys(), "制作方案必须逐一覆盖交互动作")
    specs = BASE_SPECS.copy()
    if flow.maps or flow.target["ue"]:
        specs.append("01-asset-standards/04-materials-and-textures.md")
    if flow.target["ue"]:
        specs.extend(["01-asset-standards/02-content-directory-structure.md",
                      "01-asset-standards/05-core-materials.md"])
    if req["interactions"]:
        specs.append("02-interaction/01-mesh-to-blueprint.md")
    specs = list(dict.fromkeys(specs + design["extra_specs"]))
    root = (HOME.parent / "02-asset-specification").resolve()
    if verify_specs:
        for rel in specs:
            path = (root / rel).resolve()
            expect(path.is_relative_to(root) and path.is_file(), f"规范文件不存在 {rel}")
    plan = {
        "schema_version": "1.0", "task_id": task["task_id"],
        "revision": flow.revision if revision is None else revision, "input_hash": flow.input_hash,
        "spec_revision": task["spec_revision"], "asset": task["asset"],
        "strategy": "pending_search" if flow.policy["search"] else "create",
        "standards": specs, "design": design,
        "delivery": {
            "models": [{"file": p["mesh"] + ".fbx", "pivot": p["pivot"]} for p in req["parts"]],
            "textures": {name: USAGE[name.rsplit("_", 1)[-1]] for name in flow.maps},
            "target": flow.target,
        },
        "steps": list(stages(flow, owners)),
        "quality": {
            "lod0_total_max": req["max_triangles"], "unit": req["unit"], "front": req["front"],
            "file_checks": flow.checks("file_check"),
            "ue_checks": flow.checks("ue_check") if flow.target["ue"] else [],
            "actions": req["interactions"], "acceptance": req["acceptance"],
            "max_auto_repairs_per_gate": flow.policy["max_auto_repairs"],
        },
    }
    if req["interactions"]:
        plan["delivery"]["interaction"] = flow.interaction_delivery()
    validate(PLAN, plan)
    return plan


def check(plan, flow, owners, revision, *, verify_specs=False):
    """Match facts against the accepted task, not the current mutable state or a later branch."""
    validate(PLAN, plan)
    expected = build(flow, owners, plan["design"], revision=revision, verify_specs=verify_specs)
    # Replayed plans may predate the added deliverables. New submissions must include them.
    if not verify_specs and "interaction" not in plan["delivery"]:
        expected["delivery"].pop("interaction", None)
    for key, value in expected.items():
        if key == "steps":
            # Tool choices and prose may be refined by the planner; never change responsibility.
            def route(items):
                return [(s["stage"], s["module"], s.get("when")) for s in items]
            expect(route(plan[key]) == route(value), "计划阶段、责任模块或复用条件不匹配")
        else:
            # Python equality treats integers 0/1 as False/True. Preserve JSON types.
            expect(json.dumps(plan[key], sort_keys=True, allow_nan=False) ==
                   json.dumps(value, sort_keys=True, allow_nan=False), f"计划 {key} 与任务单不一致")

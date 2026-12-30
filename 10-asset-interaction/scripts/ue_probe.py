"""UE 5.8 Python commandlet. Read Blueprint templates without spawning or saving.

TONGSIM_BLUEPRINT: /Game/.../BP_Name (package, no object suffix)
TONGSIM_BP_REPORT: absolute path to a new JSON file in an existing directory
"""
import json
import os
from pathlib import Path
import re

import unreal as ue


BASE_CLASS = "/Script/GrpcComponents.BaseObject"
HINTS = ("grip", "grab", "switch", "container", "animslot", "interact",
         "constraint", "pick", "objectstate", "seat", "door", "drawer")


def _text(value):
    return "" if value is None or str(value) == "None" else str(value)


def _name(data, obj):
    variable = _text(ue.SubobjectDataBlueprintFunctionLibrary.get_variable_name(data))
    return variable or obj.get_name().removesuffix("_GEN_VARIABLE")


def _component(data, obj, lib, findings):
    name = _name(data, obj)
    kind = obj.get_class().get_name()
    row = {
        "name": name, "object_name": obj.get_name(), "cls": kind,
        "parent": "", "mesh": "", "root": lib.is_root_component(data),
        "native": lib.is_native_component(data),
        "inherited": lib.is_inherited_component(data),
        "interaction_candidates": [h for h in HINTS if h in (kind + " " + name).lower()],
    }
    parent = lib.get_parent_handle(data)
    if lib.is_handle_valid(parent):
        parent_data = lib.get_data(parent)
        if lib.is_component(parent_data):
            owner = lib.get_associated_object(parent_data)
            if owner:
                row["parent"] = _name(parent_data, owner)
            else:
                findings.append(f"{name} 的父组件模板无法读取。")

    if isinstance(obj, (ue.StaticMeshComponent, ue.SkeletalMeshComponent)):
        try:
            mesh = (obj.static_mesh if isinstance(obj, ue.StaticMeshComponent)
                    else obj.get_skeletal_mesh_asset())
            row["mesh"] = mesh.get_path_name().split(".", 1)[0] if mesh else ""
            if not mesh:
                findings.append(f"{name} 的模板未绑定网格，需核对是否运行时赋值。")
        except Exception as exc:
            findings.append(f"{name} 的网格属性读取失败，{exc}")
    if isinstance(obj, ue.PhysicsConstraintComponent):
        endpoints = {}
        for i in (1, 2):
            try:
                prop = obj.get_editor_property(f"component_name{i}")
                endpoints[f"component{i}"] = _text(prop.get_editor_property("component_name"))
                actor = obj.get_editor_property(f"constraint_actor{i}")
                endpoints[f"actor{i}"] = actor.get_path_name() if actor else ""
            except Exception as exc:
                findings.append(f"{name} 的约束端点 {i} 无法完整读取，{exc}")
        row["constraint"] = endpoints
    return row


def _check_links(rows, findings):
    names = {alias.casefold() for row in rows for alias in (row["name"], row["object_name"])}
    for row in rows:
        if row["parent"] and row["parent"].casefold() not in names:
            findings.append(f"{row['name']} 未找到父组件 {row['parent']}。")
        ends = row.get("constraint", {})
        for i in (1, 2):
            if f"actor{i}" not in ends or ends[f"actor{i}"]:
                continue
            target = ends[f"component{i}"]
            if not target:
                findings.append(f"{row['name']} 的端点 {i} 未指定组件，需核对默认根组件或运行时绑定。")
            elif target.casefold() not in names:
                findings.append(f"{row['name']} 的端点 {i} 未匹配本地组件 {target}。")


def inspect_blueprint(package):
    if not re.fullmatch(r"/Game/(?:[\w-]+/)*[\w-]+", package):
        raise ValueError("TONGSIM_BLUEPRINT 应为 /Game/目录/BP_名称 格式的包路径。")
    bp = ue.load_asset(package)
    if not isinstance(bp, ue.Blueprint):
        raise ValueError(f"未能加载蓝图 {package}。")
    actual = bp.get_path_name().split(".", 1)[0]
    if actual != package:
        raise ValueError(f"包路径已重定向，请使用实际路径 {actual}。")
    findings, rows = [], []
    parent = ue.BlueprintEditorLibrary.get_blueprint_parent_class(bp)
    generated = bp.generated_class()
    base = ue.find_object(None, BASE_CLASS)
    derives = None
    if base and generated:
        derives = bool(ue.MathLibrary.class_is_child_of(generated, base))
        if not derives:
            findings.append("该蓝图未继承 GrpcComponents.BaseObject，请核对目标资产类型。")
    else:
        findings.append("无法获得 BaseObject 或蓝图生成类，继承关系待确认。")
    if not parent:
        findings.append("未读取到直接父类。")
    if generated and ue.MathLibrary.class_is_child_of(generated, ue.Actor.static_class()):
        lib = ue.SubobjectDataBlueprintFunctionLibrary
        subsystem = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
        seen = set()
        # get_object_for_blueprint can create inherited component overrides.
        for handle in subsystem.k2_gather_subobject_data_for_blueprint(bp):
            data = lib.get_data(handle)
            if not lib.is_component(data):
                continue
            obj = lib.get_associated_object(data)
            if not obj:
                findings.append(f"{lib.get_display_name(data)} 的组件模板不可读。")
                continue
            # UE can return several handles for the same component template.
            key = obj.get_path_name()
            if key not in seen:
                seen.add(key)
                rows.append(_component(data, obj, lib, findings))
    else:
        findings.append("未得到可检查的 Actor 生成类，未读取组件层级。")
    _check_links(rows, findings)
    if not any(row["mesh"] for row in rows):
        findings.append("组件模板中未发现已绑定的静态或骨骼网格。")

    registry = ue.AssetRegistryHelpers.get_asset_registry()
    registry.wait_for_package(package)
    options = ue.AssetRegistryDependencyOptions(
        include_hard_package_references=True, include_soft_package_references=True)
    deps = registry.get_dependencies(package, options)
    if deps is None:
        findings.append("资产注册表未提供依赖数据。")
    refs = sorted({str(dep) for dep in (deps or []) if str(dep) != package})
    missing_refs = []
    for ref in refs:
        if ref.startswith("/Game/"):
            registry.wait_for_package(ref)
            if not registry.get_assets_by_package_name(ref):
                missing_refs.append(ref)
                findings.append(f"未在资产注册表中找到直接依赖 {ref}，请核对路径。")
    return {
        "blueprint": package, "parent": parent.get_path_name() if parent else "",
        "derives_base_object": derives, "components": rows, "refs": refs,
        "missing_refs": missing_refs,
        "interaction_candidates": [row["name"] for row in rows if row["interaction_candidates"]],
        "findings": findings, "behavior_verified": False,
        "scope": "仅检查组件模板和直接包依赖。交互候选依据名称和类型筛选，未运行仿真。",
    }


def main():
    out = Path(os.environ["TONGSIM_BP_REPORT"])
    if not out.is_absolute() or out.suffix.lower() != ".json" or out.exists():
        raise ValueError("TONGSIM_BP_REPORT 必须是新 JSON 文件的绝对路径。")
    report = inspect_blueprint(os.environ["TONGSIM_BLUEPRINT"])
    with out.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    ue.log(f"Blueprint metadata report written to {out}")


if __name__ == "__main__":
    main()

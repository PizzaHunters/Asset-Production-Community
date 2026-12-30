"""TongSIM / TongWorld static mesh delivery rules. No task or project installation required."""
from collections import defaultdict
import math
from pathlib import Path
import re

import asset_names
from scan_assets import IMAGE, digest, probe

VERSION = "1.0"
UV_MINIMUM = 70
UV_TARGET = 80
LABELS = {"naming": "资源命名", "transforms": "尺寸与变换", "topology": "网格与面数",
          "uv": "主 UV", "textures": "贴图与通道"}
SUFFIX = {"D", "DA", "N", "ORM", "Mask", "A", "R", "M", "AO", "E", "S", "B"}
NAME = r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*"
MANUAL = [
    "对照参考图确认实物尺寸、正面朝 UE 的 Y+、轴心与装配位置。导入器的单位换算不代表 UE 缩放。",
    "检查法线朝向、平滑、UV 拉伸和有意镜像。UE 内复查简单碰撞、LOD、材质依赖和交互。",
    "确认基础色观感、法线方向和 ORM 的 RGB 分别对应环境光遮蔽、粗糙度、金属度。检查 UE 压缩和 sRGB。",
]


def limits(task=None, maximum=None, pbr=False):
    rules = {"task_id": None, "budget": maximum, "pbr": pbr, "models": None, "textures": None}
    if maximum is not None and (type(maximum) is not int or maximum < 1):
        raise ValueError("整包三角面上限必须是正整数。")
    if task is None:
        return rules
    try:
        req = task["requirements"]
        budget = req["max_triangles"]
        meshes = [p["mesh"] for p in req["parts"]]
        maps = req["textures"]
        valid = (task["schema_version"] == "1.0" and re.fullmatch(NAME, task["task_id"])
                 and type(budget) is int and budget > 0 and meshes and isinstance(maps, list)
                 and all(re.fullmatch("SM_" + NAME, n) for n in meshes)
                 and all(re.fullmatch("T_" + NAME + "_[A-Za-z]+", n) and n.rsplit("_", 1)[1] in SUFFIX for n in maps)
                 and len(set(n.casefold() for n in meshes + maps)) == len(meshes + maps))
    except (KeyError, TypeError, AttributeError):
        valid = False
    if not valid:
        raise ValueError("任务单缺少有效的任务编号、网格、贴图清单或三角面预算，请选用 v1.0 task.json。")
    ue = task.get("target", {}).get("ue") or {}
    if ue.get("blueprint"):
        rules["blueprints"] = [ue["blueprint"].rsplit("/", 1)[-1]]
    rules.update(task_id=task["task_id"], budget=min(maximum, budget) if maximum else budget,
                 models=meshes, textures=maps)
    return rules


def evaluate(measured, rules):
    issues, counts = [], {}
    coverage = {}
    models, maps = [], []
    groups, seen = defaultdict(set), {}
    checked = set(LABELS) - {"textures"}
    if rules["textures"] or rules["pbr"]:
        checked.add("textures")

    def add(category, code, path, message, fix, severity="error"):
        issues.append({"group": category, "code": code, "file": path, "message": message,
                       "fix": fix, "severity": severity})

    for rel, info in measured.items():
        file = Path(rel)
        stem, ext = file.stem, file.suffix.lower()
        model = ext == ".fbx"
        if not model:
            checked.add("textures")
        if stem.casefold() in seen:
            add("naming", "duplicate_name", rel, "与 " + seen[stem.casefold()] + " 同名。", "保留唯一版本，避免导入时覆盖。")
        seen[stem.casefold()] = rel
        if model:
            models.append(stem)
            if not re.fullmatch("SM_" + NAME, stem) or file.suffix != ".fbx":
                add("naming", "mesh_name", rel, "静态网格文件名不符合命名规范。", "按 SM_资产名_部件.fbx 命名，使用英文、数字和单下划线。")
        else:
            maps.append(stem)
            prefix, _, tag = stem.rpartition("_")
            if not re.fullmatch("T_" + NAME, prefix) or tag not in SUFFIX:
                fix = "改为 " + prefix + "_D" + file.suffix if tag == "BC" else "按 T_资产名_用途 命名，常用后缀为 _D、_N、_ORM、_Mask。"
                add("naming", "texture_name", rel, "贴图名称或用途后缀不符合规范。", fix)
            else:
                groups[prefix].add(tag)
        if "error" in info:
            add("topology" if model else "textures", "unreadable", rel, info["error"],
                "确认格式、文件完整性和 Blender 环境后重试。", "incomplete")
            continue
        if not model:
            w, h = info["width"], info["height"]
            if min(w, h) < 1:
                add("textures", "empty_image", rel, "无法取得有效像素。", "重新导出贴图。")
            if tag in ("N", "ORM", "DA", "D") and info["channels"] < (4 if tag == "DA" else 3):
                add("textures", "channels", rel, f"实际只有 {info['channels']} 个通道。",
                    "导出 RGBA 并核对 Alpha。" if tag == "DA" else "确认用途并导出 RGB 贴图。")
            continue
        meshes = info["meshes"]
        n = sum(m["triangles"] for m in meshes)
        if n < 1:
            add("topology", "empty_mesh", rel, "未找到可计数的 LOD 0 三角面。", "导出可见静态网格，检查 LOD 与碰撞体命名。")
            continue
        counts[stem] = counts.get(stem, 0) + n
        for m in meshes:
            loc = rel if len(meshes) == 1 else f"{rel} · {m['name']}"
            scale, dims = m["scale"], m["size_cm"]
            if not all(math.isfinite(x) for x in scale + dims) or min(map(abs, scale)) < 1e-9 or max(dims) <= 0:
                add("transforms", "bad_transform", loc, "尺寸无效或存在零缩放。", "检查单位和导出变换。")
            elif m.get("mirrored_transform") or min(scale) < 0 or max(scale) > min(scale) * 1.001:
                add("transforms", "scale", loc, "存在负缩放或非均匀缩放。", "检查镜像法线和对象缩放，再核对 UE 导入结果。", "warning")
            for field, label, fix, level in [
                ("loose", "孤立顶点或边", "清理没有参与成面的顶点。", "error"),
                ("duplicates", "重复面", "删除重复面，重新计算法线。", "error"),
                ("degenerate", "零面积三角面", "合并重合点并清理退化面。", "error"),
                ("ngons", "五边及以上面", "检查三角化前后的轮廓与高光。", "warning"),
                ("non_manifold", "非流形边（含开放边界）", "核对是否为有意开口，检查内外壁。", "warning"),
                ("winding", "绕序不一致的边", "检查相邻面的法线方向。", "warning")]:
                if m.get(field, 0):
                    add("topology", field, loc, f"{label} {m[field]} 处。", fix, level)
            if not m["uv_layers"]:
                add("uv", "no_uv", loc, "缺少主 UV。", "展开 UV0 并检查贴图对齐。")
                continue
            sets = m.get("uv_sets", [])
            if not sets and "uv_utilization" in m:
                value = m["uv_utilization"]
                sets = [{"texture_set": None, "percent": value, "local_percent": value}]
            for record in sets:
                name = record["texture_set"]
                key = ("set", name.casefold()) if name else ("mesh", loc)
                group = coverage.setdefault(key, {
                    "texture_set": name, "percent": record["percent"],
                    "minimum": UV_MINIMUM, "target": UV_TARGET, "members": [],
                })
                if record.get("unresolved"):
                    group["unresolved"] = True
                group["members"].append({"mesh": loc, "percent": record["local_percent"]})
            if m["uv_outside"]:
                add("uv", "uv_bounds", loc, f"主 UV 越出 0–1 范围，计数 {m['uv_outside']}。",
                    "检查是否为有意平铺，独立贴图应收回 0–1。", "warning")
            if m["uv_degenerate"]:
                add("uv", "uv_area", loc, f"有 {m['uv_degenerate']} 个零面积 UV 三角面。", "重新展开塌缩区域。")
            if m["uv_overlap"] is None:
                add("uv", "overlap_not_measured", loc, "未完成主 UV 重叠检测。", "在 DCC 检查 UV 岛重叠。", "incomplete")
            elif m["uv_overlap"]:
                add("uv", "uv_overlap", loc, f"存在 {m['uv_overlap']} 对重叠 UV 三角面。",
                    "确认镜像或共用区域是否有意堆叠。", "warning")

    for group in coverage.values():
        value = group["percent"]
        loc = group["texture_set"] or group["members"][0]["mesh"]
        if group.get("unresolved"):
            add("uv", "uv_assignment", loc, "同一网格有部分材质无法确定所属贴图组。",
                "核对 FBX 中的材质与贴图引用，补齐后重新检测。", "incomplete")
        elif value is None:
            add("uv", "uv_utilization_unmeasured", loc, "UV0 利用率超出计算预算，未测。",
                "分批检查独立贴图，或在建模软件中复核整套 UV。", "incomplete")
        elif value < UV_TARGET:
            failed = value < UV_MINIMUM
            limit = f"最低要求 {UV_MINIMUM}%" if failed else f"推荐值 {UV_TARGET}%"
            add("uv", "uv_utilization", loc, f"UV0 利用率 {value}%，低于{limit}。",
                "先核对共享贴图。保持像素密度与安全间距，旋转、重排 UV 岛以减少空白。",
                "error" if failed else "warning")

    if not models:
        add("topology", "no_fbx", "交付目录", "未找到可检查的 FBX。", "选择 FBX 或指向解压后的交付目录。")
    for category, expected, actual in (("模型", rules["models"], models), ("贴图", rules["textures"], maps)):
        if expected is None:
            continue
        for item in sorted(set(expected) - set(actual)):
            add("naming", "missing", item, "缺少任务指定的" + category + "。", "按任务单核对资源名和交付版本。")
        for item in sorted(set(actual) - set(expected)):
            add("naming", "extra", item, category + "未列入本次任务。", "核实是否为旧版文件、误命名或额外交付。")
    if rules["pbr"]:
        if not groups:
            add("textures", "no_pbr", "交付目录", "没有可识别的 PBR 贴图组。", "补齐同名 _D、_N 和 _ORM。")
        for base, suffixes in groups.items():
            missing = {"D", "N", "ORM"} - suffixes
            if "DA" in suffixes:
                missing.discard("D")
            if missing:
                add("textures", "pbr_missing", base, "缺少 " + "、".join("_"+s for s in sorted(missing)) + "。",
                    "按贴图组补齐。纯色或复用材质可关闭完整 PBR 要求。")

    total = sum(counts.values())
    if rules["budget"] is not None and total > rules["budget"]:
        add("topology", "budget", "整包 LOD 0", f"实测 {total:,} 面，超过上限 {total-rules['budget']:,} 面。",
            "按部件分配预算，优化不影响轮廓的细节。")
    errors = sum(i["severity"] == "error" for i in issues)
    warnings = sum(i["severity"] == "warning" for i in issues)
    incomplete = sum(i["severity"] == "incomplete" for i in issues)
    status = "incomplete" if incomplete else "fail" if errors else "review" if warnings else "pass"
    checks = {g: not any(i["group"] == g and i["severity"] != "warning" for i in issues)
              for g in LABELS if g in checked}
    if not models or any("error" in measured[p] for p in measured if p.lower().endswith(".fbx")):
        checks.update(topology=False, transforms=False, uv=False)
    return {"status": status, "errors": errors, "warnings": warnings, "incomplete": incomplete,
            "triangles": total, "per_model": counts, "checks": checks, "issues": issues,
            "uv_utilization": list(coverage.values()),
            "model_count": len(models), "texture_count": len(maps)}


def audit(files, rules, *, blender=None, scope=None, skipped=None):
    inputs = {k: digest(v) for k, v in sorted(files.items())}
    data = probe(dict(sorted(files.items())), blender)
    if any(digest(files[k]) != value for k, value in inputs.items()):
        raise ValueError("检查期间交付文件发生变化，请重新运行。")
    report = {"version": VERSION, "scope": scope, "rules": rules, "inputs": inputs,
              "measurements": data, **evaluate(data, rules), "skipped": skipped or [], "manual": MANUAL}
    if skipped:
        for name in skipped:
            if name.lower().endswith(".fbx") or (name.endswith("/") and not Path(name).name.startswith(".")):
                report["issues"].append({"group": "topology", "code": "skipped_input", "file": name,
                                         "message": "链接目录或文件未扫描。", "fix": "单独提供真实文件再验收。",
                                         "severity": "incomplete"})
                report["status"] = "incomplete"
                report["incomplete"] += 1
                report["checks"]["topology"] = False
    asset_names.inspect_files(report)
    return report

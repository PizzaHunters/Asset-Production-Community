"""Build selectable repairs from file_audit evidence, without touching project files."""
from collections import defaultdict
from hashlib import sha256
from pathlib import PurePosixPath
import re


_NAME = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*")
_TAGS = {s.lower(): s for s in "D DA N ORM Mask A R M AO E S B".split()}
_ALIASES = {
    "base_color": "D", "basecolor": "D", "albedo": "D", "diffuse": "D", "bc": "D",
    "normal": "N", "ambient_occlusion": "AO", "ambientocclusion": "AO",
    "roughness": "R", "metallic": "M", "metalness": "M", "emissive": "E",
    "opacity": "A", "alpha": "A",
}
_CHANNELS = ("AO", "R", "M")


def _canonical(file):
    """Keep descriptors and variant numbers. Never translate a name or infer a missing part."""
    stem = re.sub(r"[_ -]+", "_", file.stem.strip(" _-"))
    if not _NAME.fullmatch(stem):
        return None
    if file.suffix.lower() == ".fbx":
        if re.match(r"(?i)(SK|BP|UCX|UBX|USP|UCP|MCDCX|MI|T)_", stem):
            return None
        body = re.sub(r"(?i)^SM_", "", stem)
        return "SM_" + body if _NAME.fullmatch(body) else None
    body = re.sub(r"(?i)^T_", "", stem)
    for token, tag in (_ALIASES | _TAGS).items():
        if body.lower().endswith("_" + token):
            base = body[:-len(token) - 1]
            return f"T_{base}_{tag}" if _NAME.fullmatch(base) else None
    return None


def _png(file, info):
    return (file.suffix.lower() == ".png" and info.get("format", "png").lower() == "png"
            and info.get("bit_depth") in (8, 16) and info.get("channels") in (1, 2, 3, 4)
            and info.get("width", 0) > 0 and info.get("height", 0) > 0)


def plan(report: dict) -> dict:
    """Paths in inputs are always the originals. A rename includes the directory move."""
    measured = report["measurements"]
    rules = report.get("rules", {})
    expected = {key: None if rules.get(key) is None else
                {name.casefold(): name for name in rules[key]} for key in ("models", "textures")}
    actions, manual = [], []

    def add(kind, inputs, target, note, confirm=True):
        fingerprint = "\0".join([kind, *inputs, target]).encode("utf-8")
        actions.append(dict(id=kind + "-" + sha256(fingerprint).hexdigest()[:16], kind=kind,
                            inputs=inputs, target=target, note=note, confirm=confirm))

    # Reject collisions on UE object name, even across different directories or formats.
    stems = defaultdict(set)
    groups = defaultdict(lambda: defaultdict(list))
    names = {}
    for rel in sorted(measured):
        file = PurePosixPath(rel)
        if (file.is_absolute() or str(file) != rel or ".." in file.parts or not file.name
                or any(c in rel for c in "\\:\0")):
            raise ValueError("报告包含无效相对路径。")
        stems[file.stem.casefold()].add(rel)
        name = _canonical(file)
        if not name:
            manual.append(f"{rel} 需确认英文资源名或贴图用途。")
            continue
        stems[name.casefold()].add(rel)
        names[rel] = name
        if name.startswith("T_"):
            base, tag = name.rsplit("_", 1)
            if tag in _CHANNELS:
                groups[base.casefold()][tag].append(rel)

    conflicts = set()
    for files in stems.values():
        if len(files) > 1:
            conflicts.update(files)
            manual.append("存在同名或修复目标冲突，请确认保留版本。 " + "、".join(sorted(files)))

    packed = set()
    textures = expected["textures"]
    for tags in groups.values():
        sources = [p for tag in _CHANNELS for p in tags[tag]]
        base = names[sources[0]].rsplit("_", 1)[0]
        orm = base + "_ORM"
        if textures is not None:
            if orm.casefold() not in textures or any(names[p].casefold() in textures for p in sources):
                continue  # A task explicitly requiring single maps must retain them.
            orm = textures[orm.casefold()]
        if stems.get(orm.casefold()):
            manual.append(f"{orm} 已存在，保留现有合图与单通道原图。")
        elif any(len(tags[tag]) != 1 for tag in _CHANNELS) or conflicts.intersection(sources):
            manual.append(f"{base} 缺少或重复 AO、粗糙度、金属度来源，无法唯一配对。")
        elif not all(_png(PurePosixPath(p), measured[p]) and "error" not in measured[p] for p in sources):
            manual.append(f"{orm} 需要三张可读取的 8 或 16 位 PNG。")
        elif len({(measured[p]["width"], measured[p]["height"], measured[p]["bit_depth"])
                  for p in sources}) != 1:
            manual.append(f"{orm} 三张来源的尺寸或位深不一致，请先确认，避免重采样。")
        else:
            add("orm", sources, "Textures/" + orm + ".png",
                "确认用途后按 AO → R、粗糙度 → G、金属度 → B 合并。检查灰度与透明度，副本只保留合图。")
            packed.update(sources)

    for rel, name in names.items():
        if rel in packed or rel in conflicts:
            continue
        info = measured[rel]
        if "error" in info:
            manual.append(f"{rel} 未成功读取，请重新质检。")
            continue
        file = PurePosixPath(rel)
        mesh = file.suffix.lower() == ".fbx"
        wanted = expected["models" if mesh else "textures"]
        if wanted is not None:
            if name.casefold() not in wanted:
                manual.append(f"{rel} 与任务清单不匹配，请确认对应关系。")
                continue
            name = wanted[name.casefold()]
        folder = "FBX" if mesh else "Textures"
        target = f"{folder}/{name}{file.suffix.lower()}"
        if file.name != PurePosixPath(target).name:
            # Non-standard texture suffixes always require confirmation of their meaning.
            alias = not mesh and file.stem.rsplit("_", 1)[-1].lower() not in _TAGS
            note = "按规范命名并归档。"
            if alias:
                note = "请确认贴图用途对应后缀 _" + name.rsplit("_", 1)[1] + "，再改名归档。"
            add("rename", [rel], target, note, alias)
        elif target != rel:
            add("layout", [rel], target, f"归入 {folder} 目录，文件内容不变。", False)

        if mesh and any(m.get("loose", 0) > 0 for m in info.get("meshes", [])):
            if len(info["meshes"]) != 1 or info.get("ignored"):
                manual.append(f"{rel} 含多个网格、碰撞或额外 LOD，请在源文件中手工清理孤立几何。")
            else:
                add("loose", [rel], rel, "仅清理未连接的孤立顶点。存在悬边或复杂结构时停止。")
        elif not mesh and name.endswith("_D") and info.get("channels") == 1:
            if _png(file, info):
                add("rgb", [rel], rel, "确认是灰度基础色后，将灰度值复制到 RGB 三通道，保留位深。")
            else:
                manual.append(f"{rel} 仅支持将 8 或 16 位单通道 PNG 基础色扩展为 RGB。")

    # Suppress secondary "missing" messages only when the full plan supplies the file.
    projected = {PurePosixPath(path).stem for path in measured if path not in packed}
    projected.update(PurePosixPath(a["target"]).stem for a in actions)
    expanded = {a["inputs"][0] for a in actions if a["kind"] == "rgb"}
    for issue in report.get("issues", []):
        code, rel = issue["code"], issue["file"]
        if code in {"mesh_name", "texture_name", "duplicate_name", "unreadable", "loose", "extra"}:
            continue  # Already addressed above, including manual exceptions.
        if (code == "channels" and rel in expanded) or (code == "missing" and rel in projected):
            continue
        if code == "pbr_missing" and {rel + "_ORM", rel + "_N"} <= projected and (
                rel + "_D" in projected or rel + "_DA" in projected):
            continue
        if code == "no_pbr" and any(name.endswith(("_D", "_DA", "_N", "_ORM")) for name in projected):
            continue
        manual.append(f"{rel} {issue['message']}")
    return {"actions": actions, "manual": list(dict.fromkeys(manual))}

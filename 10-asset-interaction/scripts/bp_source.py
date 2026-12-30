"""Read only requested packages. No project code is loaded in the offline path."""
import base64
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "04-asset-search/scripts"))
from collect import _read
from evidence import classify, signals
from ue_package import read_package, read_thumbnail


def check(ok, text):
    if not ok:
        raise ValueError(text)


def read_json(path):
    def unique(pairs):
        check(len(dict(pairs)) == len(pairs), f"JSON 有重复字段 {path.name}")
        return dict(pairs)
    return json.loads(Path(path).read_text("utf-8-sig"), object_pairs_hook=unique)


def image_bytes(data):
    if not data or len(data) > 8 * 1024 * 1024:
        return ""
    fmt = ("png" if data.startswith(b"\x89PNG\r\n\x1a\n") else
           "jpeg" if data.startswith(b"\xff\xd8\xff") else "")
    return ("data:image/" + fmt + ";base64," + base64.b64encode(data).decode("ascii")) if fmt else ""


def package_file(content, package):
    check(re.fullmatch(r"/Game/[\w -]+(?:/[\w -]+)*", package), f"不支持的包路径 {package}")
    path = content / (package[6:] + ".uasset")
    check(path.resolve().is_relative_to(content.resolve()), "路径超出 Content")
    return path


def mesh_info(content, package, mats):
    path = package_file(content, package)
    if not path.is_file():
        return None
    meta = read_package(path)
    if meta["cls"] != "StaticMesh":
        return None
    tags = meta["tags"]
    slots = []
    for slot in tags.get("StaticMaterials", "").split(">"):
        name, sep, raw = slot.partition(",")
        if not sep:
            continue
        material = raw.strip("'").split(".")[0]
        current, visited = material, set()
        while current.startswith("/Game/") and current not in visited and len(visited) < 16:
            visited.add(current)
            if current not in mats:
                target = package_file(content, current)
                if not target.is_file():
                    break
                info = read_package(target)
                parent = info["tags"].get("Parent", "")
                if "'" in parent:
                    parent = parent.partition("'")[2].rstrip("'")
                mats[current] = (info["cls"], parent.split(".")[0])
            cls, parent = mats[current]
            if cls == "Material":
                break
            current = parent
        resolved = current in mats and mats[current][0] == "Material"
        slots.append({"slot": name, "instance": material, "master": current if resolved else ""})
    return {"path": package, "slots": slots,
            "triangles": int(tags["Triangles"]) if tags.get("Triangles", "").isdecimal() else None,
            "size": tags.get("ApproxSize"), "collision": tags.get("CollisionPrims"),
            "preset": tags.get("DefaultCollision"), "materials": tags.get("Materials")}


def check_meshes(content, item, parts):
    refs = [s for s in item.get("refs", []) if s.startswith("/Game/")]
    wanted = {p["mesh"] for p in parts}
    info, missing, notices, mats = [], [], [], {}
    for ref in refs:
        try:
            if not package_file(content, ref).is_file():
                missing.append(ref)
                continue
            if ref.rsplit("/", 1)[-1].startswith("SM_") or ref.rsplit("/", 1)[-1] in wanted:
                mesh = mesh_info(content, ref, mats)
                if mesh:
                    info.append(mesh)
        except (OSError, ValueError, OverflowError, IndexError):
            notices.append("无法读取引用包 " + ref)
    if missing:
        notices.append(f"有 {len(missing)} 个直接引用未在 Content 找到，需核对重定向。")
    found = {m["path"].rsplit("/", 1)[-1] for m in info}
    for key in sorted(wanted - found):
        notices.append(f"未匹配到 {key} 的直接网格引用，需核对继承或动态装配。")
    allowed = set(read_json(ROOT / "09-asset-ue-import/profiles/TongSIM.json").values())
    other = {}
    for mesh in info:
        for slot in mesh["slots"]:
            parent = slot["master"]
            if not parent:
                notices.append(f"{slot['slot']} 的母材质未解析，需在 UE 查看。")
            elif parent not in allowed:
                other[parent] = other.get(parent, 0) + 1
        if mesh.get("collision") == "0":
            notices.append(mesh["path"].rsplit("/", 1)[-1] + " 未找到简单碰撞体，请核对实际碰撞方式。")
    for parent, count in other.items():
        notices.append(f"{count} 个槽位使用 {parent}，不在指定的五个母材质路径内。")
    return {"meshes": info, "missing_refs": missing, "notices": notices}


def from_package(path, package, parts, content=None):
    check(path.is_file() and path.suffix.lower() == ".uasset", f"蓝图文件不存在 {path}")
    raw = _read((path, package))
    check(raw["cls"] == "Blueprint", "无法作为物体蓝图读取 " + raw.get("error", raw["cls"]))
    chain, seen = [raw], {package.casefold()}
    while content and len(chain) < 32:
        parent = chain[-1].get("parent", "").partition(".")[0]
        if not parent.startswith("/Game/") or parent.casefold() in seen:
            break
        ancestor = package_file(content, parent)
        if not ancestor.is_file():
            break
        chain.append(_read((ancestor, parent)))
        seen.add(parent.casefold())
    item = classify(chain)[0]
    item["thumb"] = image_bytes(read_thumbnail(path))
    item["source_type"] = "package" if content else "single"
    if content:
        item.update(check_meshes(content, item, parts))
    return item


def from_project(project, blueprint, parts):
    project = Path(project).resolve(strict=True)
    check(project.name == "TongTestUE5.uproject" and project.is_file(), "请选择 TongSIM 的 TongTestUE5.uproject")
    content = project.parent / "Content"
    return from_package(package_file(content, blueprint), blueprint, parts, content)


def from_snapshot(index, blueprint):
    path = index / "index.json" if index.is_dir() else index
    data = read_json(path)
    found = [r for r in data["items"] if r.get("path") == blueprint and r["cls"] == "Blueprint"]
    check(len(found) == 1, "索引未找到唯一匹配物体 BP，请核对包路径")
    item = found[0]
    thumb = item.pop("thumb", "")
    if re.fullmatch(r"thumbs/[a-zA-Z0-9_-]+\.(?:png|jpg|jpeg)", thumb):
        p = path.parent / thumb
        if p.resolve().is_relative_to(path.parent.resolve()) and p.is_file() and p.stat().st_size <= 8 << 20:
            item["thumb"] = image_bytes(p.read_bytes())
    item["source_type"] = "index"
    item["notices"] = ["检索快照 " + str(data.get("time", "")) + "，当前文件和组件值需在 UE 核对。"]
    return item


def from_probe(path, blueprint):
    data = read_json(path)
    check(data.get("blueprint") == blueprint, "UE 组件报告与蓝图路径不符")
    rows = data["components"]
    derives = data.get("derives_base_object")
    check(derives is None or isinstance(derives, bool), "BaseObject 继承判断应为布尔值或 null")
    item = {"path": blueprint, "name": blueprint.rsplit("/", 1)[-1],
            "parent": data.get("parent", ""), "source_type": "probe",
            "derives_base_object": derives,
            "components": sorted({row["cls"] for row in rows}),
            "templates": [row["name"] + " · " + row["cls"] for row in rows],
            "refs": data.get("refs", []), "notices": data.get("findings", []), "hierarchy": rows}
    item["evidence"] = signals(item)
    return item

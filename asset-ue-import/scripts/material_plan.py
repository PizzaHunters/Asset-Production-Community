"""Resolve TongSIM material roles and slot assignments before importing any files."""
import argparse
import json
import math
from pathlib import Path, PurePosixPath
import re

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profiles/TongSIM.json"
CHANNELS = {
    "M_PBR": {"D": "Diffuse", "N": "Normal", "ORM": "ORM", "E": "EmissiveTexture"},
    "M_Leaf": {"D": "BaseColor", "N": "Normal", "Mask": "Mask", "ORM": "ORM"},
    "M_Translucent": {"D": "BaseColor", "Mask": "Mask", "AO": "AO"},
    "M_Decal": {"D": "Albedo", "N": "Normal", "ORM": "ORM"},
    "M_Glass": {"Roughness": "Roughness"},
}
SWITCHES = {
    "M_PBR": {"UseDiffuseTexture?": "D", "UseMetallicTexture?": "ORM",
              "UseRoughnessTexture?": "ORM", "UseEmissiveTexture?": "E"},
    "M_Leaf": {"UseR": "ORM", "UseM": "ORM", "UseAO": "ORM"},
    "M_Translucent": {"UseDiffuseTexture": "D", "UseOpacityTextures": "Mask", "UseAO": "AO"},
    "M_Decal": {"UseAlbedo": "D"},
    "M_Glass": {"UseRoughnessTexture": "Roughness"},
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    result, seen = {}, set()
    for k, v in pairs:
        require(k.casefold() not in seen, "重复名称 " + k)
        result[k] = v
        seen.add(k.casefold())
    return result


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def source_path(file, suffixes):
    require(isinstance(file, str) and file and "\\" not in file and ":" not in file,
            f"请使用相对文件路径 {file}")
    p = PurePosixPath(file)
    require(not p.is_absolute() and ".." not in p.parts and p.suffix.lower() in suffixes,
            f"路径或文件格式无效 {file}")


def switches_for(master, values, overrides):
    result = {k: v in values for k, v in SWITCHES[master].items()}
    for key, value in overrides.items():
        require(isinstance(value, bool), f"静态开关应为布尔值 {key}")
        require(key not in result or not value or result[key], f"缺少开关对应的贴图 {key}")
        result[key] = value
    return result


def compile_plan(job, profile=None):
    """Compile an explicit material manifest. No file writes or engine dependency."""
    actual = read(PROFILE)
    profile = actual if profile is None else profile
    require(profile == actual and set(profile) == set(CHANNELS), "仅支持 TongSIM 五种项目母材质")
    for key, path in profile.items():
        location = "/Game/TongWorld/Materials/" + ("Common/Glass/" if key == "M_Glass" else "")
        require(path == location + key, f"母材质路径与项目不符 {key}")
    require(isinstance(job, dict) and set(job) == {"prefab", "textures", "instances", "meshes"},
            "导入清单应包含 prefab、textures、instances、meshes")
    dest = job["prefab"]
    require(isinstance(dest, str) and re.fullmatch(r"/Game/TongWorld/Prefab(?:/[A-Za-z0-9_]+)*", dest),
            "请指定 TongWorld/Prefab 下的 UE 路径")
    for field, prefix in (("textures", "T_"), ("instances", "MI_"), ("meshes", "SM_")):
        require(isinstance(job[field], dict), f"{field} 需要名称映射")
        unique(job[field].items())
        for name in job[field]:
            require(re.fullmatch(prefix + r"[A-Za-z0-9]+(?:_[A-Za-z0-9]+)*", name),
                    "资产名称无效 " + name)
    require(job["instances"], "至少指定一个材质实例")
    textures = {}
    for name, file in job["textures"].items():
        source_path(file, {".tga", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".exr"})
        channel = name.rsplit("_", 1)[-1]
        channel = "D" if channel == "DA" else channel
        require(any(channel in v for v in CHANNELS.values()), f"未知贴图后缀 {name}")
        textures[name] = {"file": file, "channel": channel,
                          "compression": ("TC_NORMALMAP" if channel == "N" else
                                          "TC_DEFAULT" if channel in ("D", "E") else "TC_MASKS"),
                          "srgb": channel in ("D", "E")}
    materials, linked = {}, set()
    for name, spec in job["instances"].items():
        require(isinstance(spec, dict) and set(spec) <= {"master", "textures", "scalars", "vectors",
                                                        "switches", "reuse"}, f"实例字段错误 {name}")
        master = spec.get("master")
        require(master in profile, f"{name} 未选择规范母材质")
        for field in ("textures", "scalars", "vectors", "switches"):
            require(isinstance(spec.get(field, {}), dict), f"{name} 参数分组错误 {field}")
        bindings = spec.get("textures", {})
        reuse = spec.get("reuse")
        if "reuse" in spec:
            require(isinstance(reuse, str) and re.fullmatch(r"/Game/TongWorld/(?:Materials|Prefab)/(?:[A-Za-z0-9_]+/)*" + name, reuse),
                    "复用实例路径错误 " + name)
            require(set(spec) == {"master", "reuse"}, "不能改写复用实例 " + name)
        elif master == "M_Leaf":
            require({"D", "N", "Mask"} <= bindings.keys(), f"{name} 叶片缺少 D、N 或 Mask")
        params = {}
        for role, texture in bindings.items():
            require(role in CHANNELS[master], f"{master} 不支持 {role} 贴图")
            require(texture in textures and textures[texture]["channel"] == role,
                    f"{name} 贴图缺失或用途不符 {texture}")
            params[CHANNELS[master][role]] = texture
            linked.add(texture)
        for group in ("scalars", "vectors"):
            for key, value in spec.get(group, {}).items():
                nums = value if group == "vectors" else [value]
                require(isinstance(nums, list) and len(nums) == (4 if group == "vectors" else 1)
                        and all(type(x) in (int, float) and math.isfinite(x) for x in nums),
                        f"{name} 参数数值无效 {key}")
        materials[name] = {
            "master": master, "parent": profile[master], "reuse": reuse,
            "textures": params, "scalars": spec.get("scalars", {}), "vectors": spec.get("vectors", {}),
            "switches": {} if reuse else switches_for(master, bindings, spec.get("switches", {})),
        }
    for mesh, spec in job["meshes"].items():
        require(isinstance(spec, dict) and set(spec) == {"file", "slots"}, f"{mesh} 需要 file 和 slots")
        source_path(spec["file"], {".fbx"})
        slots = spec["slots"]
        require(isinstance(slots, dict) and slots, f"{mesh} 必须列出材质槽名")
        unique(slots.items())
        for slot, target in slots.items():
            require(slot.strip() and target in materials, f"{mesh} 槽位 {slot} 引用未知实例 {target}")
            require(materials[target]["master"] != "M_Decal", f"{mesh} 的普通网格槽不可绑定贴花实例")
    return {"prefab": dest, "textures": textures, "instances": materials, "meshes": job["meshes"],
            "unbound_textures": sorted(set(textures) - linked)}


def match_slots(mapping, actual):
    """Require a one-to-one name match. Never fall back to FBX slot order."""
    require(len(mapping) == len(actual), "材质槽数量不符")
    keys = {k.casefold(): k for k in mapping}
    found = []
    for names in actual:
        matched = {keys[s.casefold()] for s in names if s.casefold() in keys}
        require(len(matched) == 1, f"槽位无匹配或有歧义 {names}")
        found.append(matched.pop())
    require(len(set(found)) == len(mapping), "重复匹配材质槽")
    return [mapping[k] for k in found]


def main():
    cli = argparse.ArgumentParser(description="预览 TongSIM 材质分配，不修改 UE 工程")
    cli.add_argument("manifest", type=Path)
    args = cli.parse_args()
    try:
        print(json.dumps(compile_plan(read(args.manifest)), indent=2, ensure_ascii=False))
    except (ValueError, TypeError, OSError) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()

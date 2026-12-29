"""UE Python commandlet for new TongSIM imports only. Default to preflight."""
from pathlib import Path
import json
import math
import os
import sys

import unreal as u

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from material_plan import compile_plan, match_slots, read, require

L = u.MaterialEditingLibrary
A = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
TYPES = {"textures": "texture", "switches": "static_switch", "scalars": "scalar", "vectors": "vector"}


def load(path, cls):
    obj = u.load_asset(path)
    require(isinstance(obj, cls) and obj.get_path_name().split(".")[0] == path,
            f"资产不存在、类型不符或已重定向 {path}")
    return obj


def validate_instance(mi, parent, spec, textures):
    require(mi.get_editor_property("parent") == parent, "实例父级不符 " + mi.get_name())
    for group, typename in TYPES.items():
        getter = getattr(L, "get_material_instance_" + typename + "_parameter_value")
        for key, expected in spec[group].items():
            result = getter(mi, key)
            if group == "vectors":
                ok = all(math.isclose(getattr(result, c), v, abs_tol=1e-5)
                         for c, v in zip("rgba", expected))
            elif group == "scalars":
                ok = math.isclose(result, expected, abs_tol=1e-5)
            else:
                ok = result == (textures[expected] if group == "textures" else expected)
            require(ok, f"{mi.get_name()} 参数回读不一致 {key}")


def project_mounts():
    """Game content plus mounted content plugins belonging to this project."""
    plugins = u.PluginBlueprintLibrary

    def full(path):
        return Path(u.Paths.convert_relative_path_to_full(path)).resolve()

    folders = [full(u.Paths.project_plugins_dir())]
    folders.extend(full(p) for p in plugins.get_additional_project_plugin_search_paths())
    roots = {"/Game"}
    for name in plugins.get_enabled_plugin_names():
        if not plugins.is_plugin_mounted(name):
            continue
        base = plugins.get_plugin_base_dir(name)
        require(base, f"无法确定插件目录，未完成重名检查 {name}")
        path = full(base)
        if any(path.is_relative_to(folder) for folder in folders):
            mount = plugins.get_plugin_mounted_asset_path(name)
            require(mount and mount.startswith("/") and mount.strip("/"),
                    f"无法确定内容挂载点，未完成重名检查 {name}")
            roots.add(mount.rstrip("/"))
    return sorted(roots)


def require_available_names(names):
    """Compare proposed short names only. Never rewrite or audit unrelated legacy duplicates."""
    proposed = {}
    for name in names:
        key = name.casefold()
        require(key not in proposed, f"本批新增资产重名 {proposed.get(key)} / {name}")
        proposed[key] = name
    if not proposed:
        return
    roots = project_mounts()
    registry = u.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous(roots, True)
    registry.wait_for_completion()
    require(not registry.is_loading_assets(), "项目资产尚未扫描完，重名检查未完成。")
    assets = registry.get_assets_by_paths(roots, True, False)
    require(assets is not None, "未能读取项目资产列表，重名检查未完成。")
    conflicts = set()
    for asset in assets:
        package = str(asset.package_name)
        # Include both the object name and package stem for non-standard historical assets.
        for existing in (str(asset.asset_name), package.rsplit("/", 1)[-1]):
            name = proposed.get(existing.casefold())
            if name is not None:
                conflicts.add(f"{name} 与 {package} 重名")
    require(not conflicts, "禁止新增同名资产。请改名后重新预检。\n" + "\n".join(sorted(conflicts)))


def prepare(plan, source):
    source = Path(source).resolve(strict=True)
    require(source.is_dir(), "找不到源目录")
    groups = ("textures", "meshes", "instances")
    require_available_names(name for group in groups for name, spec in plan[group].items()
                            if group != "instances" or not spec.get("reuse"))
    inputs, parents, reuse = {}, {}, {}
    content = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
    for group in groups:
        for name, spec in plan[group].items():
            if not spec.get("reuse"):
                path = plan["prefab"] + "/" + name
                disk = content / (path[len("/Game/"):] + ".uasset")
                require(not disk.exists() and not A.does_asset_exist(path), "目标已存在，未覆盖 " + path)
            if group != "instances":
                file = (source / spec["file"]).resolve(strict=True)
                require(file.is_file() and file.is_relative_to(source), "源文件路径错误 " + str(file))
                inputs[name] = file
                continue
            parent = load(spec["parent"], u.Material)
            parents[name] = parent
            domain = "MD_DEFERRED_DECAL" if spec["master"] == "M_Decal" else "MD_SURFACE"
            require(parent.get_editor_property("material_domain") == getattr(u.MaterialDomain, domain),
                    f"{name} 母材质域错误")
            if spec["reuse"]:
                mi = load(spec["reuse"], u.MaterialInstanceConstant)
                validate_instance(mi, parent, spec, {})
                reuse[name] = mi
            for param_type, typename in TYPES.items():
                keys = set(map(str, getattr(L, "get_" + typename + "_parameter_names")(parent)))
                missing = set(spec[param_type]) - keys
                require(not missing, f"{name} 未找到 {typename} 参数 {sorted(missing)}")
    return inputs, parents, reuse


def import_one(dest, name, file, cls):
    task = u.AssetImportTask()
    task.filename, task.destination_path, task.destination_name = str(file), dest, name
    task.automated, task.replace_existing, task.save = True, False, False
    if cls == u.StaticMesh:
        ui = u.FbxImportUI()
        ui.set_editor_property("automated_import_should_detect_type", False)
        ui.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
        for prop in ("import_mesh", "import_as_skeletal", "import_materials", "import_textures",
                     "import_animations"):
            ui.set_editor_property(prop, prop == "import_mesh")
        data = ui.get_editor_property("static_mesh_import_data")
        data.set_editor_property("combine_meshes", True)
        data.set_editor_property("auto_generate_collision", True)
        data.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        task.options = ui
    TOOLS.import_asset_tasks([task])
    objects = task.get_objects()
    require(len(objects) == 1 and isinstance(objects[0], cls), f"导入数量或类型错误 {name}")
    obj = objects[0]
    require(obj.get_path_name().split(".")[0] == dest + "/" + name,
            f"导入器意外改名 {name} → {obj.get_path_name()}，请核对 FBX 导入器与源文件名")
    return obj


def make_instance(dest, name, parent, spec, textures):
    mi = TOOLS.create_asset(name, dest, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    require(mi is not None, f"创建实例失败 {name}")
    L.set_material_instance_parent(mi, parent)
    for group in ("switches", "textures", "scalars", "vectors"):
        setter = getattr(L, "set_material_instance_" + TYPES[group] + "_parameter_value")
        for key, value in spec[group].items():
            if group == "textures":
                value = textures[value]
            elif group == "vectors":
                value = u.LinearColor(*value)
            # Some engine builds return False even on a successful static-switch write.
            setter(mi, key, value)
    L.update_material_instance(mi)
    validate_instance(mi, parent, spec, textures)
    return mi


def slot_names(mesh):
    return [(str(s.get_editor_property("material_slot_name")),
             str(s.get_editor_property("imported_material_slot_name")))
            for s in mesh.get_editor_property("static_materials")]


def verify(plan):
    """Read all bindings from UE. Can also run in a fresh editor process."""
    dest = plan["prefab"]
    textures, instances, bound = {}, {}, {}
    for name, spec in plan["textures"].items():
        t = load(dest + "/" + name, u.Texture2D)
        require(t.get_editor_property("srgb") == spec["srgb"] and
                t.get_editor_property("compression_settings") ==
                getattr(u.TextureCompressionSettings, spec["compression"]), f"贴图设置不符 {name}")
        textures[name] = t
    for name, spec in plan["instances"].items():
        mi = load(spec["reuse"] or dest + "/" + name, u.MaterialInstanceConstant)
        validate_instance(mi, load(spec["parent"], u.Material), spec, textures)
        instances[name] = mi
    for name, spec in plan["meshes"].items():
        mesh = load(dest + "/" + name, u.StaticMesh)
        actual = slot_names(mesh)
        expected = match_slots(spec["slots"], actual)
        for index, key in enumerate(expected):
            require(mesh.get_material(index) == instances[key], f"材质绑定错误 {name} {actual[index]}")
        bound[name] = {a[0]: b for a, b in zip(actual, expected)}
    return {"mode": "verified", "prefab": dest, "slots": bound,
            "parents": {n: spec["parent"] for n, spec in plan["instances"].items()},
            "textures": list(textures), "unbound_textures": plan["unbound_textures"]}


def execute(plan, source, apply=False):
    inputs, parents, instances = prepare(plan, source)
    if not apply:
        return {"mode": "preflight", "plan": plan, "pending": ["FBX 槽名", "UE 导入与回读"]}
    dest = plan["prefab"]
    meshes, assignments, textures, pending = {}, {}, {}, []
    for name, spec in plan["meshes"].items():
        mesh = import_one(dest, name, inputs[name], u.StaticMesh)
        assignments[name] = match_slots(spec["slots"], slot_names(mesh))
        meshes[name] = mesh
    for name, spec in plan["textures"].items():
        texture = import_one(dest, name, inputs[name], u.Texture2D)
        texture.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, spec["compression"]))
        texture.set_editor_property("srgb", spec["srgb"])
        texture.set_editor_property("compression_no_alpha", False)
        textures[name] = texture
        pending.append(texture)
    for name, spec in plan["instances"].items():
        if name not in instances:
            instances[name] = make_instance(dest, name, parents[name], spec, textures)
            pending.append(instances[name])
    for name, mesh in meshes.items():
        for index, key in enumerate(assignments[name]):
            mesh.set_material(index, instances[key])
            require(mesh.get_material(index) == instances[key], f"材质设置失败 {name} {index}")
        pending.append(mesh)
    for obj in pending:
        require(A.save_loaded_asset(obj, False), "无法保存 " + obj.get_path_name())
    return verify(plan)


def main():
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.get_project_file_path())).resolve()
    require(project.name == "TongTestUE5.uproject", "此入口仅供 TongSIM 工程使用")
    mode = os.environ.get("TONGSIM_IMPORT_MODE", "preflight")
    require(mode in ("preflight", "apply", "verify"), "未知导入模式")
    plan = compile_plan(read(os.environ["TONGSIM_MANIFEST"]))
    result = verify(plan) if mode == "verify" else execute(plan, os.environ["TONGSIM_SOURCE"], mode == "apply")
    u.log("TONGSIM_MATERIAL_RESULT " + json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()

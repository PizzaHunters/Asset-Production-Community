"""Blender worker for a JSON array of jobs on private copies. No .blend files are opened."""
from array import array
import json
from pathlib import Path
import re
import sys

import numpy as np


def require(ok, message):
    if not ok:
        raise ValueError(message)


def png(path):
    """Decode native integers. Do not infer a scalar mask from the first channel of a color map."""
    import OpenImageIO as oiio

    require(path.suffix.lower() == ".png", "仅支持 PNG 贴图。")
    with path.open("rb") as f:
        header = f.read(26)
    require(header[:8] == b"\x89PNG\r\n\x1a\n" and header[12:16] == b"IHDR" and
            len(header) == 26 and header[24] in (8, 16) and header[25] in (0, 2, 4, 6),
            "需要 8 或 16 位非索引色 PNG。")
    image = oiio.ImageInput.open(str(path))
    require(image is not None, "无法读取 PNG。")
    try:
        s = image.spec()
        require(0 < s.width * s.height <= 8192 ** 2 and s.depth == 1 and
                s.get_int_attribute("Orientation", 1) == 1, "图像尺寸过大或含特殊方向信息。")
        fmt = oiio.UINT8 if header[24] == 8 else oiio.UINT16
        require(s.format == fmt and s.nchannels in (1, 2, 3, 4), "无法保留贴图原始位深或通道。")
        data = image.read_image(format=fmt)
        require(data is not None and data.shape == (s.height, s.width, s.nchannels),
                "未读到完整的 PNG 像素。")
        return data
    finally:
        image.close()


def pack(kind, inputs, output):
    import OpenImageIO as oiio

    require(output.suffix.lower() == ".png", "目标必须为 PNG。")
    for i, path in enumerate(inputs):
        data = png(path)
        n = data.shape[2]
        if kind == "rgb":
            require(n == 1, "仅允许将单通道灰度图展开为 RGB。")
        if n in (2, 4):
            require(np.all(data[:, :, -1] == np.iinfo(data.dtype).max), "来源含有效透明度，无法无损合并。")
        gray = data[:, :, 0]
        if n >= 3:
            require(np.array_equal(gray, data[:, :, 1]) and np.array_equal(gray, data[:, :, 2]),
                    "来源为彩色图，不能推断灰度通道。")
        if i == 0:
            pixels = np.empty((*gray.shape, 3), dtype=data.dtype)
        require(pixels.shape[:2] == gray.shape and pixels.dtype == data.dtype, "通道来源的尺寸或位深不一致。")
        if kind == "rgb":
            pixels[:] = gray[:, :, None]
        else:
            pixels[:, :, i] = gray
        del gray, data
    h, w = pixels.shape[:2]
    fmt = oiio.UINT8 if pixels.dtype == np.uint8 else oiio.UINT16
    writer = oiio.ImageOutput.create(str(output))
    require(writer and writer.open(str(output), oiio.ImageSpec(w, h, 3, fmt)), "无法创建 RGB 贴图。")
    try:
        require(writer.write_image(pixels), "贴图写入失败。")
    finally:
        closed = writer.close()
    require(closed, "贴图未能完整保存。")
    check = png(output)
    require(check.dtype == pixels.dtype and np.array_equal(check, pixels), "回读像素或位深与输入不符。")
    action = "单通道等值展开为 RGB" if kind == "rgb" else "R=环境光遮蔽，G=粗糙度，B=金属度"
    return f"{action}。{w}×{h}，每通道 {pixels.dtype.itemsize * 8} 位，逐像素回读一致。"


# Convert parsed elements into the companion Blender FBX writer's element representation.
FBX_FIELDS = {
    "B": "bool", "C": "char", "Z": "int8", "Y": "int16", "I": "int32", "L": "int64",
    "F": "float32", "D": "float64", "R": "bytes", "S": "string", "b": "bool_array",
    "c": "byte_array", "i": "int32_array", "l": "int64_array", "f": "float32_array",
    "d": "float64_array",
}


def encode(node, factory):
    target = factory(node.id)
    for code, value in zip(node.props_type, node.props):
        getattr(target, "add_" + FBX_FIELDS[chr(code)])(value)
    target.elems.extend(encode(child, factory) for child in node.elems)
    return target


def one(node, key):
    found = [e for e in node.elems if e.id == key]
    require(len(found) == 1, "需要单个静态网格，含多个部件、碰撞或 LOD 的文件请人工核对。")
    return found[0]


def static_mesh(tree):
    objects = one(tree, b"Objects")
    allowed = {b"Geometry", b"Model", b"Material", b"Texture", b"Video", b"LayeredTexture"}
    require(all(obj.id in allowed for obj in objects.elems), "含动画、蒙皮或额外的关联对象，请人工处理。")
    mesh, model = one(objects, b"Geometry"), one(objects, b"Model")
    for node in (mesh, model):
        require(len(node.props) == 3 and node.props[-1] == b"Mesh", "仅可修复静态网格。")
        name = node.props[1].split(b"\x00", 1)[0].rsplit(b":", 1)[-1].upper()
        require(not name.startswith((b"UCX_", b"UBX_", b"USP_", b"UCP_", b"MCDCX_")) and
                not re.search(rb"LOD[_ -]*0*[1-9]\d*(?:$|[._ -])", name), "碰撞体和额外 LOD 不自动修改。")
    # Only polygon/corner/edge data survives point-index compaction without remapping the layer.
    for child in mesh.elems:
        if child.id.startswith(b"LayerElement"):
            mapping = one(child, b"MappingInformationType").props
            require(len(mapping) == 1 and mapping[0] in {b"ByPolygonVertex", b"ByPolygon", b"ByEdge", b"AllSame"},
                    "含按顶点映射的数据，清理可能改变法线或其他属性。")
        else:
            require(child.id in {b"Vertices", b"PolygonVertexIndex", b"Edges", b"Layer",
                                 b"Properties70", b"GeometryVersion"}, "含未支持的网格数据，请人工处理。")
    return mesh


def compact(mesh):
    vertices = one(mesh, b"Vertices")
    indices = one(mesh, b"PolygonVertexIndex")
    require(vertices.props_type == b"d" and indices.props_type == b"i", "FBX 顶点或面索引格式不支持。")
    xyz = np.asarray(vertices.props[0]).reshape(-1, 3)
    encoded = np.asarray(indices.props[0])
    # FBX stores the last corner in each polygon as the bitwise complement of its point index.
    ends = encoded < 0
    require(len(encoded) and ends[-1] and np.all(np.diff(np.r_[-1, np.flatnonzero(ends)]) >= 3),
            "包含悬边、孤立线段或异常面，不能直接清除。")
    points = np.where(ends, ~encoded, encoded)
    require(points.max() < len(xyz) and np.isfinite(xyz).all(), "存在无效顶点或越界索引。")
    keep = np.zeros(len(xyz), dtype=bool)
    keep[points] = True
    removed = len(xyz) - int(keep.sum())
    require(removed > 0, "未找到完全孤立的顶点。")
    remapped = np.cumsum(keep, dtype=encoded.dtype)[points] - 1
    new_xyz = xyz[keep]
    require(np.array_equal(xyz[points], new_xyz[remapped]), "清理改变了面角位置。")
    vertices.props[0] = array(vertices.props[0].typecode, new_xyz.tobytes())
    indices.props[0] = array(indices.props[0].typecode, np.where(ends, ~remapped, remapped).tobytes())
    return removed


def loose(source, output):
    """Rewrite only the control point array and its polygon references, avoiding scene re-export."""
    from io_scene_fbx import parse_fbx, encode_bin

    require(source.suffix.lower() == output.suffix.lower() == ".fbx", "需要 FBX 文件。")
    require(7100 <= parse_fbx.parse_version(str(source)) <= 7700, "仅支持 7.1 至 7.7 二进制 FBX。")
    tree, version = parse_fbx.parse(str(source))
    removed = compact(static_mesh(tree))
    encode_bin.write(str(output), encode(tree, encode_bin.FBXElem), version)
    check, output_version = parse_fbx.parse(str(output))

    def persistent_nodes(root):
        # Blender's binary writer regenerates these two top-level metadata fields.
        return [node for node in root.elems if node.id not in (b"FileId", b"CreationTime")]

    require(version == output_version and persistent_nodes(tree) == persistent_nodes(check),
            "FBX 回读不一致，未确认保留网格属性。")
    return f"已清理 {removed} 个完全孤立顶点。面角位置、UV、法线、材质及变换已回读核对。"


def execute(job):
    kind = job["kind"]
    inputs = [Path(p) for p in job["inputs"]]
    output = Path(job["output"])
    require(kind in {"loose", "rgb", "orm"} and len(inputs) == (3 if kind == "orm" else 1), "修复类型或输入数量不正确。")
    require(all(p.is_absolute() and p.resolve(strict=True) == p and p.is_file() for p in inputs),
            "输入必须为本地真实文件。")
    require(output.is_absolute() and output.parent.resolve(strict=True) == output.parent and
            output.suffix.lower() == (".fbx" if kind == "loose" else ".png"), "输出路径无效。")
    # The driver supplies private staging paths. Reserve an unused filename before invoking native writers.
    with output.open("xb"):
        pass
    try:
        return loose(inputs[0], output) if kind == "loose" else pack(kind, inputs, output)
    except Exception:
        output.unlink(missing_ok=True)
        raise


def main():
    request, result = map(Path, sys.argv[sys.argv.index("--") + 1:])
    jobs = json.loads(request.read_text("utf-8-sig"))
    results = []
    for job in jobs:
        try:
            results.append({"ok": True, "detail": execute(job)})
        except FileExistsError:
            results.append({"ok": False, "error": "输出已存在，拒绝覆盖。"})
        except Exception as exc:
            results.append({"ok": False, "error": str(exc)[:300] or "文件结构异常，请人工复核。"})
    with result.open("x", encoding="utf-8") as stream:
        json.dump(results, stream, ensure_ascii=False, allow_nan=False)


if __name__ == "__main__":
    main()

"""Read-only metric probe for Blender in factory-startup background mode.

Run with --disable-autoexec --python-exit-code 1 --python probe_blender.py
-- input.json output.json. No project-specific pass/fail decisions here.
"""
from collections import Counter
import json
from math import hypot
from pathlib import Path
import re
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from uv_coverage import Coverage, texture_set


def uv_overlaps(triangles):
    """Count triangle pairs with overlapping interiors, not seams or shared points.

    Sweep AABBs on U, then apply all six separating axes. Stop and report
    unknown instead of returning a partial count on pathological inputs.
    """
    if len(triangles) > 100000:
        return None
    eps = 1e-7
    boxes = []
    for tri in triangles.tolist():
        u, v = zip(*tri)
        boxes.append((min(u), max(u), min(v), max(v), tri))
    boxes.sort(key=lambda b: b[0])
    active, count, work = [], 0, 0

    def separated(tri, other):
        for i in range(3):
            x, y = tri[i - 1]
            dx, dy = tri[i][0] - x, tri[i][1] - y
            # Orient the half-plane towards the third vertex.
            a, b = tri[i - 2]
            if dx * (b - y) < dy * (a - x):
                dx, dy = -dx, -dy
            limit = eps * hypot(dx, dy)
            if all(dx * (t - y) - dy * (s - x) <= limit for s, t in other):
                return True
        return False

    for lo, hi, bottom, top, tri in boxes:
        work += len(active)
        if work > 5_000_000:
            return None
        active = [b for b in active if b[0] > lo + eps]
        for _, low, high, other in active:
            if top <= low + eps or bottom >= high - eps:
                continue
            work += 20
            if not separated(tri, other) and not separated(other, tri):
                count += 1
        active.append((hi, bottom, top, tri))
    return count


def uv_metrics(obj):
    mesh = obj.data
    data = dict(uv_layers=len(mesh.uv_layers), uv_outside=0, uv_degenerate=0,
                uv_overlap=None, uv_mirrored=0)
    if not mesh.uv_layers or not mesh.loop_triangles:
        return data
    layer = mesh.uv_layers[0]
    uv = np.array([tuple(loop.uv) for loop in layer.data])
    if not np.isfinite(uv).all():
        raise ValueError("Non-finite UV coordinates")
    tri = uv[[tuple(face.loops) for face in mesh.loop_triangles]]
    ab, ac = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    signed = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
    valid = np.abs(signed) > 1e-14
    data.update(uv_outside=int(np.any((uv < -1e-7) | (uv > 1 + 1e-7), axis=1).sum()),
                uv_degenerate=int((~valid).sum()), uv_mirrored=int((signed < -1e-14).sum()),
                uv_overlap=uv_overlaps(tri[valid]), uv_name=layer.name)
    # Keep UVs grouped by the texture set used on each face. Unresolved slots
    # get a mesh-local estimate, never a union with other unrelated FBX files.
    slots, canonical = {}, {}
    for index, slot in enumerate(obj.material_slots):
        tree = slot.material.node_tree if slot.material else None
        if tree:
            name = texture_set(node.image.name for node in tree.nodes
                               if node.type == "TEX_IMAGE" and node.image)
            if name:
                slots[index] = canonical.setdefault(name.casefold(), name)
    parts = {}
    for face, keep, points in zip(mesh.loop_triangles, valid, tri):
        triangles = parts.setdefault(slots.get(face.material_index), [])
        if keep:
            triangles.append(points.tolist())
    data["_uv_parts"] = parts
    return data


def mesh_metrics(obj):
    m = obj.data
    m.calc_loop_triangles()
    if not m.vertices or not m.loop_triangles:
        raise ValueError(f"No triangles in {obj.name}")
    # Import into a metre scene. The FBX conversion may live on the object
    # transform, not the mesh, so do not infer dimensions from local vertices.
    world = obj.matrix_world
    xyz = np.array([tuple(world @ v.co) for v in m.vertices]) * 100
    if not np.isfinite(xyz).all():
        raise ValueError(f"Non-finite coordinates in {obj.name}")
    triangles = np.array([tuple(t.vertices) for t in m.loop_triangles])
    a, b, c = xyz[triangles].transpose(1, 0, 2)
    areas = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    # Compare triangle positions, also catching split indices on identical faces.
    points = [tuple(v) for v in xyz.round(7)]
    distinct = {tuple(sorted(points[i] for i in face)) for face in triangles}

    counts, directed = Counter(), Counter()
    for face in m.polygons:
        ids = list(face.vertices)
        for i, end in enumerate(ids):
            start = ids[i - 1]
            key = (min(start, end), max(start, end))
            counts[key] += 1
            directed[key] += 1 if start < end else -1
    loose_edges = sum(edge.key not in counts for edge in m.edges)
    loose_vertices = len(m.vertices) - len({i for edge in m.edges for i in edge.vertices})
    return dict(
        name=obj.name, triangles=len(triangles), vertices=len(m.vertices),
        size_cm=np.ptp(xyz, axis=0).round(6).tolist(),
        min_cm=xyz.min(0).round(6).tolist(), max_cm=xyz.max(0).round(6).tolist(),
        origin_cm=[round(float(x) * 100, 6) for x in world.translation],
        scale=[round(float(x), 8) for x in world.to_scale()],
        mirrored_transform=world.to_3x3().determinant() < 0,
        materials=[slot.name for slot in obj.material_slots],
        degenerate=int((areas <= 1e-10).sum()), duplicates=len(triangles) - len(distinct),
        loose=loose_vertices + loose_edges, boundary=sum(n == 1 for n in counts.values()),
        non_manifold=sum(n != 2 for n in counts.values()) + loose_edges,
        winding=sum(n == 2 and directed[key] != 0 for key, n in counts.items()),
        ngons=sum(len(f.vertices) > 4 for f in m.polygons), **uv_metrics(obj))


def ignored(obj):
    while obj:
        name = obj.name.rsplit(":", 1)[-1].upper()
        if name.startswith(("UCX_", "UBX_", "USP_", "UCP_", "MCDCX_")):
            return True
        if re.search(r"LOD[_ -]*0*[1-9]\d*(?:$|[._ -])", name):
            return True
        obj = obj.parent
    return False


def measure_fbx(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    result = bpy.ops.import_scene.fbx(filepath=str(path), use_anim=False,
                                      use_image_search=False, use_custom_props=False)
    if "FINISHED" not in result:
        raise ValueError("FBX import failed")
    bpy.context.view_layer.update()
    meshes, skipped = [], []
    for obj in scene.objects:
        if obj.type == "MESH":
            if ignored(obj):
                skipped.append(obj.name)
            else:
                meshes.append(mesh_metrics(obj))
    return {"meshes": meshes, "ignored": skipped}


def measure_image(path):
    # Native channel count: Blender's internal RGBA buffer often has 4 channels
    # even when the source file has only 3.
    import OpenImageIO as oiio
    image = oiio.ImageInput.open(str(path))
    if image is None:
        raise ValueError(oiio.geterror() or "Image cannot be opened")
    try:
        spec = image.spec()
        w, h, n = spec.width, spec.height, spec.nchannels
        if min(w, h, n) < 1 or spec.depth != 1 or w * h * n > 512 * 1024**2:
            raise ValueError("Unsupported image dimensions or decode budget exceeded")
        bits = spec.get_int_attribute("oiio:BitsPerSample", 0) or spec.format.size() * 8
        pixels = image.read_image(format=oiio.UINT8)
        if pixels is None or pixels.size != w * h * n:
            raise ValueError(image.geterror() or "Pixel decode failed")
        return dict(width=w, height=h, channels=n, depth=n * bits, bit_depth=bits,
                    channel_names=list(spec.channelnames), format=image.format_name())
    finally:
        image.close()


def main():
    request, output = map(Path, sys.argv[sys.argv.index("--") + 1:])
    results = {}
    coverage = Coverage()
    for item in json.loads(request.read_text(encoding="utf-8-sig")):
        try:
            path = Path(item["path"]).resolve(strict=True)
            probe = measure_fbx if path.suffix.lower() == ".fbx" else measure_image
            info = probe(path)
            for mesh in info.get("meshes", []):
                if "_uv_parts" in mesh:
                    coverage.measure(mesh, mesh.pop("_uv_parts"))
            results[item["id"]] = info
        except Exception as exc:
            results[item["id"]] = {"error": str(exc).replace(str(item["path"]), item["id"])[:300]}
    coverage.finish()
    output.write_text(json.dumps(results, ensure_ascii=False, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()

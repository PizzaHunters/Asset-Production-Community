"""Generate FBX/PNG fixtures in a private directory, then exercise the actual Blender worker."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

MODULE = Path(__file__).resolve().parents[1]
WORKER = MODULE / "scripts" / "repair_blender.py"


def integration():
    import bpy
    import numpy as np
    import OpenImageIO as oiio

    temp = Path(sys.argv[-1]).resolve()

    def png(name, values, dtype=np.uint8, width=13):
        path = temp / (name + ".png")
        fmt = oiio.UINT8 if dtype == np.uint8 else oiio.UINT16
        image = np.full((7, width, len(values)), values, dtype=dtype)
        writer = oiio.ImageOutput.create(str(path))
        assert writer.open(str(path), oiio.ImageSpec(width, 7, len(values), fmt))
        assert writer.write_image(image) and writer.close()
        return path

    def mesh(name, wire=False):
        path = temp / (name + ".fbx")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        m = bpy.data.meshes.new(name)
        m.from_pydata([(0.1, 0.1, 0), (0, 0, 0), (1, 0, 0), (0.2, 0.2, 0), (1, 1, 0), (0, 1, 0)],
                      [(0, 3)] if wire else [], [(1, 2, 4, 5)])
        m.update()
        obj = bpy.data.objects.new(name, m)
        obj.location = (0.3, 0.2, 0.1)
        bpy.context.collection.objects.link(obj)
        m.materials.append(bpy.data.materials.new("MI_Case"))
        m.uv_layers.new()
        for loop, uv in zip(m.uv_layers[0].data, [(0, 0), (1, 0), (1, 1), (0, 1)]):
            loop.uv = uv
        m.edges[0].use_edge_sharp = True
        m.normals_split_custom_set([(0, .1, 1)] * len(m.loops))
        bpy.ops.export_scene.fbx(filepath=str(path), bake_anim=False, use_mesh_edges=True, mesh_smooth_type="EDGE")
        return path

    def face_signature(path):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(path), use_anim=False, use_image_search=False)
        obj, = bpy.context.scene.objects
        m = obj.data
        return len(m.vertices), (
            tuple(tuple(row) for row in obj.matrix_world), tuple(mat.name for mat in m.materials),
            tuple(tuple(m.vertices[loop.vertex_index].co) for loop in m.loops),
            tuple(tuple(loop.uv) for loop in m.uv_layers[0].data),
            tuple(tuple(n.vector) for n in m.corner_normals), tuple(e.use_edge_sharp for e in m.edges))

    jobs = []

    def job(kind, *inputs, output=None):
        dest = output or temp / (str(len(jobs)) + (".fbx" if kind == "loose" else ".png"))
        jobs.append({"kind": kind, "inputs": list(map(str, inputs)), "output": str(dest)})
        return dest

    gray = png("gray", [128])
    white = png("white", [77, 77, 77, 255])
    dark = png("dark", [10, 10, 10])
    wide = png("wide", [37829], dtype=np.uint16)
    good = mesh("SM_Case")
    protected = {file: file.read_bytes() for file in [gray, white, dark, wide, good]}
    fixed = job("loose", good)
    rgb = job("rgb", wide)
    orm = job("orm", gray, white, dark)
    job("loose", mesh("SM_Wire", wire=True))
    job("loose", mesh("UCX_Case"))
    job("orm", gray, png("color", [10, 20, 10]), dark)
    job("orm", gray, png("alpha", [10, 10, 10, 127]), dark)
    job("orm", gray, png("other", [10], width=14), dark)
    job("orm", gray, wide, dark)
    job("rgb", white)
    job("rgb", gray, output=gray)

    request, result = temp / "jobs.json", temp / "result.json"
    request.write_text(json.dumps(jobs), encoding="utf-8")
    sys.argv[:] = [str(WORKER), "--", str(request), str(result)]
    runpy.run_path(str(WORKER), run_name="__main__")
    outcomes = json.loads(result.read_text("utf-8"))
    assert [r["ok"] for r in outcomes] == [True] * 3 + [False] * (len(jobs) - 3), outcomes
    assert all(not Path(job["output"]).exists() for job in jobs[3:-1])
    assert all(file.read_bytes() == content for file, content in protected.items())
    before, after = face_signature(good), face_signature(fixed)
    assert (before[0], after[0]) == (6, 4) and before[1] == after[1], (before, after)
    for path, fmt, expected in [(rgb, oiio.UINT16, [37829] * 3), (orm, oiio.UINT8, [128, 77, 10])]:
        reader = oiio.ImageInput.open(str(path))
        try:
            assert reader.spec().format == fmt
            pixels = reader.read_image(format=fmt)
            assert pixels.shape == (7, 13, 3) and np.all(pixels == expected)
        finally:
            reader.close()


class BlenderRepairTests(unittest.TestCase):
    def test_repair_and_refusals(self):
        sys.path.insert(0, str(MODULE.parent / "07-asset-validation" / "scripts"))
        try:
            from scan_assets import blender_path
        finally:
            sys.path.pop(0)
        blender = blender_path()
        if not blender:
            self.skipTest("Blender is required for the FBX/PNG integration test")
        with tempfile.TemporaryDirectory(prefix="repair-") as scratch:
            command = [str(blender), "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
                       "--python", str(Path(__file__).resolve()), "--", scratch]
            result = subprocess.run(command, cwd=scratch, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf8", errors="replace"))


if __name__ == "__main__":
    if "--" in sys.argv:
        integration()
    else:
        unittest.main()

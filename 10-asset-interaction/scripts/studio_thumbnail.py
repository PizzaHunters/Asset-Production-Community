"""Cycles studio thumbnail for a trusted, assembled asset. Never saves the .blend."""
import argparse
import math
from pathlib import Path
import re
import sys

import bpy
from mathutils import Vector, Matrix


def options():
    parser = argparse.ArgumentParser(description="Render a transparent 512 × 512 BP thumbnail.")
    parser.add_argument("--name", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--front", choices=("+X", "-X", "+Y", "-Y"), default="+Y")
    parser.add_argument("--proof", action="store_true", help="Also render a neutral grey studio proof")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:])


def setup_cycles(scene):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
        except (TypeError, RuntimeError):
            continue
        if any(d.type == backend for d in prefs.devices):
            for device in prefs.devices:
                device.use = device.type == backend
            scene.cycles.device = "GPU"
            break
    else:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 128
    scene.cycles.adaptive_threshold = 0.008
    scene.cycles.max_bounces = 20
    scene.cycles.transmission_bounces = 16
    scene.cycles.transparent_max_bounces = 16
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.render.use_border = False
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.render.use_stamp = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - High Contrast"
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1


def arrange(scene, front):
    # Work in a normalized studio coordinate system, keeping the assembled transforms.
    angle = {"+X": 0, "-X": math.pi, "+Y": -math.pi/2, "-Y": math.pi/2}[front]
    turn = Matrix.Rotation(angle, 4, "Z")
    bpy.context.view_layer.update()
    meshes = [o for o in scene.objects if o.type == "MESH" and not o.hide_render and o.visible_get()]
    if not meshes:
        raise ValueError("请先准备只包含目标资产的可见网格。")
    points = [turn @ o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = Vector([min(p[i] for p in points) for i in range(3)])
    hi = Vector([max(p[i] for p in points) for i in range(3)])
    span = max(hi - lo)
    if span <= 0:
        raise ValueError("目标模型的尺寸无效。")
    scale = .24 / span
    center = Vector(((lo.x+hi.x)/2, (lo.y+hi.y)/2, lo.z))
    transform = Matrix.Scale(scale, 4) @ Matrix.Translation(-center) @ turn
    for obj in list(scene.objects):
        if obj.type in ("CAMERA", "LIGHT"):
            obj.hide_render = True
        if obj.parent is None:
            obj.matrix_world = transform @ obj.matrix_world
    bpy.context.view_layer.update()
    return [transform @ turn.inverted() @ p for p in points]


def studio(scene, points):
    height = max(p.z for p in points)
    focus = Vector((0, 0, height/2))

    def aim(obj, position):
        obj.location = position
        obj.rotation_euler = (focus - Vector(position)).to_track_quat("-Z", "Y").to_euler()

    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs[0].default_value = (.85, .9, 1, 1)
    background.inputs[1].default_value = .36
    lights = [((.25, -.28, .27), 1.45, .12, .38), ((-.20, .28, .24), 3.4, .075, .41),
              ((.23, .32, .26), 1.1, .09, .33), ((-.18, 0, .45), 2.1, .4, .22)]
    for position, energy, w, h in lights:
        bpy.ops.object.light_add(type="AREA")
        lamp = bpy.context.object
        lamp.data.energy = energy
        lamp.data.shape = "RECTANGLE"
        lamp.data.size = w
        lamp.data.size_y = h
        aim(lamp, position)
    bpy.ops.mesh.primitive_plane_add(size=50)
    floor = bpy.context.object
    matte = bpy.data.materials.new("Studio floor")
    matte.diffuse_color = (.57, .63, .74, 1)
    floor.data.materials.append(matte)
    bpy.ops.mesh.primitive_plane_add(size=3, location=(-.58, 0, .65), rotation=(0, math.pi/2, 0))
    backdrop = bpy.context.object
    m = bpy.data.materials.new("Soft backdrop")
    m.use_nodes = True
    emission = m.node_tree.nodes.new("ShaderNodeEmission")
    emission.inputs[0].default_value = (.72, .82, 1, 1)
    emission.inputs[1].default_value = 1.25
    m.node_tree.links.new(emission.outputs[0], m.node_tree.nodes.get("Material Output").inputs["Surface"])
    backdrop.data.materials.append(m)
    for y in (-.21, .21):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-.04, y, .16))
        card = bpy.context.object
        card.scale = (.105, .003, .41)
        flag = bpy.data.materials.new("Black flag")
        flag.diffuse_color = (.009, .009, .012, 1)
        card.data.materials.append(flag)
        card.visible_camera = card.visible_shadow = False
    bpy.ops.object.camera_add()
    camera = scene.camera = bpy.context.object
    aim(camera, (1.15, 0, focus.z + .092))
    camera.data.clip_start = .001
    bpy.context.view_layer.update()
    view = camera.matrix_world.inverted()
    slope = max(max(abs(p.x), abs(p.y)) / -p.z for p in (view @ point for point in points))
    camera.data.lens = camera.data.sensor_width * .899 / (2 * slope)
    return floor, backdrop


def main():
    args = options()
    if not re.fullmatch(r"BP_[a-zA-Z0-9_]+", args.name):
        raise ValueError("请指定完整的 BP 资产名。")
    args.out.mkdir(parents=True, exist_ok=True)
    png = args.out / (args.name + ".png")
    proof = args.out / ("Studio-" + args.name + ".png")
    if png.exists() or (args.proof and proof.exists()):
        raise FileExistsError("目标图已存在，请换用新目录。")
    scene = bpy.context.scene
    setup_cycles(scene)
    floor, backdrop = studio(scene, arrange(scene, args.front))
    # Keep softbox reflections and refracted light, removing only the view of the studio.
    for transparent in ([True, False] if args.proof else [True]):
        size = 512 if transparent else 1200
        scene.render.resolution_x = scene.render.resolution_y = size
        scene.render.film_transparent = transparent
        floor.visible_camera = backdrop.visible_camera = not transparent
        scene.render.filepath = str(png if transparent else proof)
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()

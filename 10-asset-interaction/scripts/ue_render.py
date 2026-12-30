"""Render a trusted TongSIM BP in the untitled world of a separate UE Python commandlet."""
import json
import math
import os
from pathlib import Path
import struct
import sys
import zlib

import unreal as ue


def _png(path, size, pixels):
    """SCS_SceneColorHDR supplies linear RGB and *inverse* opacity."""
    def channel(v):
        v = max(0.0, v)
        # Filmic highlight roll-off, then encode the result in sRGB.
        v = min(1.0, v * (2.51 * v + 0.03) / (v * (2.43 * v + 0.59) + 0.14))
        return round(255 * (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    if not pixels or len(pixels) != size * size:
        raise ValueError("未读取到完整渲染结果。请启用 -AllowCommandletRendering，不要使用 -NullRHI。")
    scan = bytearray()
    background = visible = False
    for i, color in enumerate(pixels):
        if i % size == 0:
            scan.append(0)
        alpha = max(0., min(1., 1. - color.a))
        a = round(alpha * 255)
        if a:
            visible = True
            scan.extend((channel(color.r / alpha), channel(color.g / alpha), channel(color.b / alpha), a))
        else:
            background = True
            scan.extend((0, 0, 0, 0))
    if not (background and visible):
        raise ValueError("没有分离出透明背景和可见主体，请检查蓝图网格、材质与捕获设置。")
    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    with path.open("xb") as out:
        out.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"sRGB", b"\x00")
                  + chunk(b"IDAT", zlib.compress(scan)) + chunk(b"IEND", b""))


def render(world, actors, subject, path, size):
    # A commandlet may otherwise capture UE's checkerboard while the mesh and shaders compile.
    ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
    center, extents = subject.get_actor_bounds(False, True)
    radius = math.sqrt(extents.x**2 + extents.y**2 + extents.z**2)
    if not math.isfinite(radius) or radius <= 0:
        raise ValueError("目标蓝图没有可见范围，需核对默认状态和挂载网格。")
    direction = ue.Vector(0.56, 0.76, 0.33)
    distance = max(40., radius * 3.6)
    position = center + direction * distance
    angle = math.degrees(2 * math.asin(min(0.9, 1.10 * radius / distance)))
    rotation = ue.MathLibrary.find_look_at_rotation(position, center)
    temporary = []
    try:
        for pitch, yaw, power in ((-40, -115, 3.2), (-18, -15, 1.4), (-55, 60, 2.4)):
            light = actors.spawn_actor_from_class(ue.DirectionalLight, center,
                       ue.Rotator(pitch=pitch, yaw=yaw, roll=0), transient=True)
            temporary.append(light)
            component = light.get_component_by_class(ue.DirectionalLightComponent)
            component.set_mobility(ue.ComponentMobility.MOVABLE)
            component.set_intensity(power)
        camera = actors.spawn_actor_from_class(ue.SceneCapture2D, position, rotation, transient=True)
        temporary.append(camera)
        capture = camera.get_component_by_class(ue.SceneCaptureComponent2D)
        target = ue.RenderingLibrary.create_render_target2d(
            world, size, size, ue.TextureRenderTargetFormat.RTF_RGBA16F, ue.LinearColor(0, 0, 0, 1))
        capture.set_editor_property("capture_every_frame", False)
        capture.set_editor_property("capture_on_movement", False)
        capture.set_editor_property("fov_angle", angle)
        capture.set_editor_property("texture_target", target)
        capture.set_editor_property("capture_source", ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR)
        capture.set_editor_property("primitive_render_mode", ue.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)
        capture.show_only_actor_components(subject, True)
        capture.capture_scene()
        # Flush scene updates before the final capture in the same engine frame.
        ue.RenderingLibrary.read_render_target_raw(world, target, False)
        capture.capture_scene()
        pixels = ue.RenderingLibrary.read_render_target_raw(world, target, False)
        _png(path, size, pixels)
    finally:
        for actor in reversed(temporary):
            if actor:
                actors.destroy_actor(actor)


def prepare(world):
    # A commandlet has no following editor frames to redraw primitives skipped on the first capture.
    ue.SystemLibrary.execute_console_command(world, "r.SkipDrawOnPSOPrecaching 0")
    ue.SystemLibrary.execute_console_command(world, "r.RayTracing.ForceAllRayTracingEffects 0")
    ue.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import ue_probe
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if not world or not world.get_path_name().startswith("/Temp/Untitled"):
        raise ValueError("请在单独的 Python 命令进程中运行，避免更改当前关卡。")
    prepare(world)
    package = os.environ["TONGSIM_BLUEPRINT"]
    report = Path(os.environ["TONGSIM_BP_REPORT"])
    if not report.is_absolute() or report.exists() or not report.parent.is_dir():
        raise ValueError("请指定新报告的绝对路径。")
    info = ue_probe.inspect_blueprint(package)
    if info.get("derives_base_object") is not True:
        raise ValueError("UE 未确认目标蓝图继承 BaseObject，无法交付。")
    image = report.with_name(package.rsplit("/", 1)[-1] + ".png")
    if image.exists():
        raise ValueError("目标渲染图已存在，请使用新的输出目录。")
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    subject = actors.spawn_actor_from_class(ue.load_asset(package).generated_class(), ue.Vector(0, 0, 0), transient=True)
    if not subject:
        raise ValueError("无法实例化目标蓝图。")
    try:
        render(world, actors, subject, image, 512)
    finally:
        actors.destroy_actor(subject)
    with report.open("x", encoding="utf-8") as stream:
        json.dump(info, stream, indent=2, ensure_ascii=False)
    ue.log(f"TongSIM PNG: {image}")


if __name__ == "__main__":
    main()

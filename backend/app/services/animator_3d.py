from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from app.catalog import get_category
from app.config import get_settings


def detect_blender_extensions() -> dict[str, Any]:
    """Fast filesystem scan for installed official Blender 5.x human-animation extensions (no Blender launch)."""
    import os
    found: set[str] = set()
    roots: list[Path] = []
    appdata = os.environ.get("APPDATA", "")
    if appdata:
        roots.append(Path(appdata) / "Blender Foundation" / "Blender")
    home = Path.home()
    roots.append(home / ".config" / "blender")
    for base in roots:
        try:
            if not base.is_dir():
                continue
            for ext_dir in base.glob("*/extensions/blender_org/*"):
                if ext_dir.is_dir() and not ext_dir.name.startswith("."):
                    found.add(ext_dir.name)
        except OSError:
            continue
    return {
        "mpfb2": "mpfb" in found,
        "moveset": "moveset" in found,
        "camera_humanizer": "camera_humanizer" in found,
        "all_detected": sorted(found),
    }


def _hex_rgb(hx: str, default: tuple[int, int, int] = (56, 189, 248)) -> tuple[int, int, int]:
    s = (hx or "").lstrip("#")
    if len(s) == 6:
        try:
            return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
        except ValueError:
            pass
    return default


def _rot_x(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=np.float64)


def _rot_y(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=np.float64)


def _rot_z(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=np.float64)


def _build_box_mesh(sx: float, sy: float, sz: float) -> tuple[np.ndarray, list[tuple[int, int, int, int]]]:
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    verts = np.array([
        [-hx, -hy, -hz], [hx, -hy, -hz], [hx, hy, -hz], [-hx, hy, -hz],
        [-hx, -hy, hz], [hx, -hy, hz], [hx, hy, hz], [-hx, hy, hz],
    ], dtype=np.float64)
    # Outward-wound quads
    faces = [
        (0, 3, 2, 1),  # -z back
        (4, 5, 6, 7),  # +z front
        (0, 1, 5, 4),  # -y bottom
        (2, 3, 7, 6),  # +y top
        (0, 4, 7, 3),  # -x left
        (1, 2, 6, 5),  # +x right
    ]
    return verts, faces


def _build_sphere_mesh(radius: float, lat_steps: int = 8, lon_steps: int = 12) -> tuple[np.ndarray, list[tuple[int, int, int, int]]]:
    verts = []
    for i in range(lat_steps + 1):
        phi = math.pi * i / lat_steps
        y = radius * math.cos(phi)
        r = radius * math.sin(phi)
        for j in range(lon_steps):
            theta = 2.0 * math.pi * j / lon_steps
            verts.append([r * math.cos(theta), y, r * math.sin(theta)])
    faces = []
    for i in range(lat_steps):
        for j in range(lon_steps):
            jn = (j + 1) % lon_steps
            a = i * lon_steps + j
            b = i * lon_steps + jn
            c = (i + 1) * lon_steps + jn
            d = (i + 1) * lon_steps + j
            faces.append((a, b, c, d))
    return np.array(verts, dtype=np.float64), faces


def _build_cylinder_mesh(radius: float, height: float, segs: int = 10) -> tuple[np.ndarray, list[tuple[int, ...]]]:
    hy = height * 0.5
    verts = []
    for y in (-hy, hy):
        for j in range(segs):
            th = 2.0 * math.pi * j / segs
            verts.append([radius * math.cos(th), y, radius * math.sin(th)])
    faces = []
    for j in range(segs):
        jn = (j + 1) % segs
        # Outward-wound side quads (CCW viewed from outside)
        faces.append((jn, j, segs + j, segs + jn))
    # Cap top and bottom rims so cylinders are watertight solids
    top_center = len(verts)
    verts.append([0.0, hy, 0.0])
    bot_center = len(verts)
    verts.append([0.0, -hy, 0.0])
    for j in range(segs):
        jn = (j + 1) % segs
        faces.append((segs + j, segs + jn, top_center))
        faces.append((jn, j, bot_center))
    return np.array(verts, dtype=np.float64), faces


ENVIRONMENTS: dict[str, dict[str, Any]] = {
    "studio_stage": {"label": "Studio Stage", "floor": (0.08, 0.11, 0.18), "prop": (0.20, 0.83, 0.60), "accent": (0.98, 0.75, 0.15), "pillar": (0.14, 0.22, 0.36)},
    "tech_datacenter": {"label": "Tech Data Center", "floor": (0.04, 0.08, 0.14), "prop": (0.06, 0.72, 0.84), "accent": (0.39, 0.40, 0.95), "pillar": (0.10, 0.18, 0.30)},
    "night_horror": {"label": "Night Horror Alley", "floor": (0.04, 0.04, 0.07), "prop": (0.68, 0.14, 0.22), "accent": (0.35, 0.15, 0.55), "pillar": (0.09, 0.09, 0.14)},
    "kids_park": {"label": "Kids Bright Park", "floor": (0.16, 0.48, 0.24), "prop": (1.0, 0.82, 0.22), "accent": (1.0, 0.44, 0.26), "pillar": (0.32, 0.68, 0.96)},
    "claymation_studio": {"label": "Claymation Miniature Diorama", "floor": (0.48, 0.36, 0.25), "prop": (0.86, 0.42, 0.28), "accent": (0.96, 0.78, 0.42), "pillar": (0.38, 0.54, 0.40)},
}

# Hardware-aware Claymation presets calibrated for Intel i5-8350U / 16 GB RAM / Intel UHD 620 (no CUDA)
CLAYMATION_QUALITY_PRESETS: dict[str, dict[str, Any]] = {
    "draft_preview": {"label": "Draft Preview", "width": 480, "height": 270, "frame_step": 3, "fps": 24, "samples": 1, "engine": "BLENDER_WORKBENCH"},
    "balanced": {"label": "Balanced (Recommended)", "width": 640, "height": 360, "frame_step": 2, "fps": 24, "samples": 1, "engine": "BLENDER_WORKBENCH"},
    "high_quality": {"label": "High Quality (Slower CPU)", "width": 854, "height": 480, "frame_step": 2, "fps": 24, "samples": 1, "engine": "BLENDER_WORKBENCH"},
}

CHARACTER_PRESETS: dict[str, dict[str, Any]] = {
    "Pipeline Mentor": {"body": (0.08, 0.52, 0.82), "skin": (0.90, 0.72, 0.55), "pants": (0.10, 0.14, 0.22)},
    "Sunny Cub": {"body": (1.0, 0.44, 0.26), "skin": (0.99, 0.88, 0.54), "pants": (0.12, 0.24, 0.54)},
    "Detective Vera": {"body": (0.24, 0.20, 0.54), "skin": (0.94, 0.76, 0.54), "pants": (0.08, 0.10, 0.15)},
    "Atlas AI": {"body": (0.31, 0.27, 0.90), "skin": (0.80, 0.84, 0.90), "pants": (0.08, 0.12, 0.20)},
}


class Blender3DAnimator:
    """Unified procedural 3D animation engine.

    Backends (NO duplicate engine):
      1. Primary: Official Blender (`bpy`) script generation & subprocess render
         when Blender binary is installed locally.
      2. Built-in CPU Procedural 3D Rasterizer (`caif_procedural_3d`): real 3D meshes,
         perspective projection, orbiting 3D camera, directional Lambertian+specular
         lighting, ground-projected drop shadows, depth sorting (Painter's algorithm),
         articulated 3D character limb animation, and rotating floating 3D props —
         piped straight to FFmpeg at 24fps. Zero paid services, zero extra binaries!
    """

    def __init__(self) -> None:
        self.cfg = get_settings()

    def build_scene_script(
        self,
        script_path: Path,
        output_mp4: Path,
        category_id: str,
        duration_sec: int = 5,
        fps: int = 24,
        width: int = 720,
        height: int = 1280,
        action: str = "wave",
        character_name: str = "Pipeline Mentor",
        environment: str = "studio_stage",
        prompt: str = "",
    ) -> Path:
        cat = get_category(category_id)
        accent_hex = (cat.get("palette") or ["#0F172A", "#38BDF8"])[1].lstrip("#")
        r = int(accent_hex[0:2], 16) / 255.0
        g = int(accent_hex[2:4], 16) / 255.0
        b = int(accent_hex[4:6], 16) / 255.0
        c_preset = CHARACTER_PRESETS.get(character_name, {"body": (r, g, b), "skin": (0.96, 0.80, 0.65), "pants": (0.09, 0.12, 0.18)})
        env = ENVIRONMENTS.get(environment, ENVIRONMENTS["studio_stage"])
        total_frames = max(24, int(duration_sec * fps))
        cam_dist = 10.6 if width >= height else 12.2
        cam_z = 2.15 if width >= height else 2.0
        frames_dir = output_mp4.resolve().with_suffix(".blender_frames")
        frame_prefix = str(frames_dir / "frame_")
        safe_prompt = (prompt or f"{character_name} in {env['label']} performing {action}").replace('"', "'")[:180]
        bpy_code = f'''# Auto-generated by Creator AI Factory — Real Procedural 3D Animation (Blender bpy 3.x/4.x/5.x)
# Scene Prompt: {safe_prompt}
import bpy, math, os

frames_dir = r"{str(frames_dir)}"
os.makedirs(frames_dir, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start = 1
scene.frame_end = {total_frames}
scene.render.fps = {fps}
scene.render.resolution_x = {width}
scene.render.resolution_y = {height}
scene.render.resolution_percentage = 100
scene.render.engine = 'BLENDER_WORKBENCH'  # Fast CPU-friendly engine for Intel UHD 620
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.display.shading.show_shadows = True
scene.display.shading.show_cavity = True
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = r"{frame_prefix}"

def make_mat(name, color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    return mat

mat_body = make_mat("Body", {c_preset["body"]})
mat_skin = make_mat("Skin", {c_preset["skin"]})
mat_accent = make_mat("Accent", {env["accent"]})
mat_prop = make_mat("Prop", {env["prop"]})
mat_dark = make_mat("Dark", {c_preset["pants"]})
mat_floor = make_mat("Floor", {env["floor"]})
mat_pillar = make_mat("Pillar", {env["pillar"]})

# Ground plane & environment pillars for depth
bpy.ops.mesh.primitive_plane_add(size=24, location=(0, 0, 0))
floor = bpy.context.active_object
floor.data.materials.append(mat_floor)

for px, py, ph in [(-3.6, 3.8, 3.4), (3.6, 3.8, 2.8), (-5.2, 1.5, 2.2), (5.2, 1.5, 2.6)]:
    bpy.ops.mesh.primitive_cylinder_add(radius=0.38, depth=ph, location=(px, py, ph * 0.5))
    pil = bpy.context.active_object
    pil.data.materials.append(mat_pillar)

# Human Character: Use real MPFB2 anatomical human mesh (19,158 verts) when installed; fallback to articulated rig
bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
root = bpy.context.active_object
root.name = "CharacterRoot"

use_mpfb = False
torso = head = l_arm = r_arm = None
try:
    import addon_utils
    addon_utils.enable("bl_ext.blender_org.mpfb", default_set=False, persistent=False)
    from bl_ext.blender_org.mpfb.services.humanservice import HumanService
    human_obj = HumanService.create_human()
    human_obj.name = "MPFB2_Human"
    human_obj.data.materials.clear()
    human_obj.data.materials.append(mat_skin)
    # Orient facing camera (-Y), standing cleanly on z=0
    human_obj.scale = (1.15, 1.15, 1.15)
    human_obj.parent = root
    use_mpfb = True
    print("CAIF_CHARACTER_ENGINE=mpfb2_human verts=", len(human_obj.data.vertices))
except Exception as _mpfb_err:
    print("CAIF_CHARACTER_ENGINE=primitive_fallback reason=", str(_mpfb_err)[:160])

if not use_mpfb:
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.55, location=(0, 0, 1.48))
    torso = bpy.context.active_object
    torso.scale = (0.95, 0.65, 1.25)
    torso.data.materials.append(mat_body)
    torso.parent = root

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.44, location=(0, 0, 0))
    head = bpy.context.active_object
    head.data.materials.append(mat_skin)
    head.parent = torso
    head.location = (0, 0, 1.08)

    for side in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.078, location=(0, 0, 0))
        eye = bpy.context.active_object
        eye.data.materials.append(mat_dark)
        eye.parent = head
        eye.location = (side * 0.16, -0.39, 0.08)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=0.95, location=(0, 0, 0))
    l_arm = bpy.context.active_object
    l_arm.data.materials.append(mat_body)
    l_arm.parent = torso
    l_arm.location = (-0.82, 0, 0.15)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=0.95, location=(0, 0, 0))
    r_arm = bpy.context.active_object
    r_arm.data.materials.append(mat_body)
    r_arm.parent = torso
    r_arm.location = (0.82, 0, 0.15)

    for name, x in [("L_Leg", -0.22), ("R_Leg", 0.22)]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.13, depth=0.96, location=(x, 0, 0.50))
        leg = bpy.context.active_object
        leg.name = name
        leg.data.materials.append(mat_dark)
        leg.parent = root

# Orbiting 3D props for depth & lighting contrast
bpy.ops.mesh.primitive_cube_add(size=0.55, location=(2.2, 0.0, 1.3))
cube1 = bpy.context.active_object
cube1.data.materials.append(mat_prop)

bpy.ops.mesh.primitive_cube_add(size=0.40, location=(-2.2, 0.0, 2.0))
cube2 = bpy.context.active_object
cube2.data.materials.append(mat_accent)

# Keyframe animation ({action})
for f in range(1, {total_frames} + 1, 2):
    t = f / {float(fps)}
    root.location.z = abs(math.sin(t * 4.5)) * (0.24 if "{action}" == "dance" else (0.04 if use_mpfb else 0.14))
    if "{action}" == "walk":
        root.location.x = math.sin(t * 1.4) * 1.25
        root.rotation_euler[2] = math.sin(t * 1.4) * 0.35
    else:
        root.rotation_euler[2] = math.sin(t * 0.9) * 0.28
    root.keyframe_insert(data_path="location", frame=f)
    root.keyframe_insert(data_path="rotation_euler", frame=f)
    if r_arm is not None:
        r_arm.rotation_euler[0] = math.sin(t * 6.5) * 0.85 if "{action}" in ("wave", "dance") else math.sin(t * 4.8) * 0.48
        r_arm.keyframe_insert(data_path="rotation_euler", frame=f)
    if l_arm is not None:
        l_arm.rotation_euler[0] = -math.sin(t * 5.0) * (0.85 if "{action}" == "dance" else 0.45)
        l_arm.keyframe_insert(data_path="rotation_euler", frame=f)
    if head is not None:
        head.rotation_euler[2] = math.sin(t * 2.5) * 0.22
        head.keyframe_insert(data_path="rotation_euler", frame=f)
    cube1.location = (math.cos(t * 2.0) * 2.3, math.sin(t * 2.0) * 2.3, 1.35 + math.sin(t * 3.5) * 0.35)
    cube1.rotation_euler = (t * 1.4, t * 2.1, t * 0.8)
    cube1.keyframe_insert(data_path="location", frame=f)
    cube1.keyframe_insert(data_path="rotation_euler", frame=f)
    cube2.location = (math.cos(t * 2.0 + math.pi) * 2.3, math.sin(t * 2.0 + math.pi) * 2.3, 2.0 + math.cos(t * 3.0) * 0.3)
    cube2.rotation_euler = (-t * 1.8, t * 1.2, -t * 2.0)
    cube2.keyframe_insert(data_path="location", frame=f)
    cube2.keyframe_insert(data_path="rotation_euler", frame=f)

bpy.ops.object.light_add(type='SUN', location=(4, -4, 7))
sun = bpy.context.active_object
sun.data.energy = 3.2

# Smooth orbiting 3D camera framed cleanly head-to-toe
bpy.ops.object.camera_add(location=(0, -{cam_dist}, {cam_z}), rotation=(math.radians(87), 0, 0))
cam = bpy.context.active_object
scene.camera = cam
for f in range(1, {total_frames} + 1, 2):
    ang = ((f - 1) / max(1, {total_frames} - 1)) * 0.9 - 0.45
    cam.location.x = math.sin(ang) * {cam_dist}
    cam.location.y = -math.cos(ang) * {cam_dist}
    cam.location.z = {cam_z} + math.sin(ang * 2.0) * 0.2
    cam.rotation_euler = (math.radians(87), 0, ang)
    cam.keyframe_insert(data_path="location", frame=f)
    cam.keyframe_insert(data_path="rotation_euler", frame=f)

bpy.ops.render.render(animation=True)
'''
        script_path.parent.mkdir(parents=True, exist_ok=True)
        script_path.write_text(bpy_code, encoding="utf-8")
        return script_path

    def render_procedural_3d_mp4(
        self,
        output_mp4: Path,
        category_id: str,
        duration_sec: int = 5,
        fps: int = 24,
        width: int = 720,
        height: int = 1280,
        action: str = "wave",
        audio_path: Path | None = None,
        title: str = "CAIF Procedural 3D Scene",
    ) -> dict[str, Any]:
        """Genuine CPU software 3D renderer: vertex meshes, perspective camera orbit,
        directional lighting + specular, ground-projected drop shadows & depth sorting.
        """
        from PIL import Image, ImageDraw, ImageFont

        ffmpeg = self.cfg.resolve_ffmpeg()
        if not ffmpeg:
            return {"ok": False, "status": "missing_binary", "error": "FFmpeg binary not found on PATH"}

        cat = get_category(category_id)
        palette = [_hex_rgb(c) for c in cat.get("palette", ["#0F172A", "#38BDF8", "#34D399", "#F59E0B"])]
        bg_top = palette[0]
        body_col = palette[1]
        prop_col = palette[2] if len(palette) > 2 else (52, 211, 153)
        gold_col = palette[3] if len(palette) > 3 else (251, 191, 36)
        skin_col = (242, 199, 160)
        dark_col = (28, 37, 56)

        # Prebuild reusable 3D meshes
        torso_v, torso_f = _build_box_mesh(0.95, 1.22, 0.58)
        head_v, head_f = _build_sphere_mesh(0.42, lat_steps=7, lon_steps=12)
        eye_v, eye_f = _build_sphere_mesh(0.068, lat_steps=4, lon_steps=6)
        arm_v, arm_f = _build_cylinder_mesh(0.115, 0.92, segs=8)
        leg_v, leg_f = _build_cylinder_mesh(0.135, 0.94, segs=8)
        cube_v, cube_f = _build_box_mesh(0.55, 0.55, 0.55)
        small_cube_v, small_cube_f = _build_box_mesh(0.36, 0.36, 0.36)

        # Directional light vector (from upper-right-front)
        light_dir = np.array([0.55, 0.78, 0.32], dtype=np.float64)
        light_dir /= np.linalg.norm(light_dir)

        total_frames = max(fps * 2, int(duration_sec * fps))
        fov = min(width, height) * 1.15
        cx_scr, cy_scr = width * 0.5, height * 0.54

        # Base gradient backdrop
        grad = Image.new("RGB", (width, height))
        gd = ImageDraw.Draw(grad)
        for y in range(height):
            u = y / max(1, height - 1)
            col = (
                int(bg_top[0] * (0.55 + 0.45 * u) + body_col[0] * 0.14 * u),
                int(bg_top[1] * (0.55 + 0.45 * u) + body_col[1] * 0.14 * u),
                int(bg_top[2] * (0.55 + 0.45 * u) + body_col[2] * 0.18 * u),
            )
            gd.line([(0, y), (width, y)], fill=col)

        try:
            font_small = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", max(13, int(width * 0.025)))
            font_title = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", max(20, int(width * 0.042)))
        except Exception:
            font_small = ImageFont.load_default()
            font_title = ImageFont.load_default()

        output_mp4.parent.mkdir(parents=True, exist_ok=True)
        stderr_log = output_mp4.with_suffix(".ffmpeg3d.log")
        cmd = [
            ffmpeg, "-y", "-loglevel", "warning", "-nostats",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{width}x{height}", "-pix_fmt", "rgb24", "-r", str(fps), "-i", "-",
        ]
        if audio_path and audio_path.is_file():
            cmd += ["-i", str(audio_path)]
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
        if audio_path and audio_path.is_file():
            cmd += ["-c:a", "aac", "-b:a", "128k", "-af", "apad", "-shortest"]
        cmd.append(str(output_mp4))

        stderr_fh = stderr_log.open("wb")
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=stderr_fh)
        assert proc.stdin is not None

        def _cam_transform(pts: np.ndarray, cam_pos: np.ndarray, view_r: np.ndarray) -> np.ndarray:
            return (pts - cam_pos) @ view_r.T

        def _project(pts_cam: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            z = np.maximum(0.25, pts_cam[:, 2])
            sx = cx_scr + (pts_cam[:, 0] / z) * fov
            sy = cy_scr - (pts_cam[:, 1] / z) * fov
            return np.stack([sx, sy], axis=1), z

        def _look_at(cam_pos: np.ndarray, target: np.ndarray) -> np.ndarray:
            fwd = target - cam_pos
            fwd /= np.linalg.norm(fwd)
            up_ref = np.array([0.0, 1.0, 0.0], dtype=np.float64)
            right = np.cross(up_ref, fwd)
            right /= np.linalg.norm(right)
            up = np.cross(fwd, right)
            return np.vstack([right, up, fwd])

        def _add_mesh(draw_list, shadow_list, verts_local, faces, world_rot, world_pos, base_rgb, cam_pos, view_r, cast_shadow=True):
            wv = (verts_local @ world_rot.T) + world_pos
            cv = _cam_transform(wv, cam_pos, view_r)
            proj, z = _project(cv)
            if cast_shadow:
                # Project vertices onto y=0 ground plane along light direction
                t_hit = np.maximum(0.0, wv[:, 1] / max(0.25, light_dir[1]))
                sv = np.column_stack([
                    wv[:, 0] - light_dir[0] * t_hit,
                    np.full(len(wv), 0.01),
                    wv[:, 2] - light_dir[2] * t_hit,
                ])
                scv = _cam_transform(sv, cam_pos, view_r)
                sproj, _ = _project(scv)
                for f in faces:
                    if scv[list(f), 2].min() > 0.3:
                        shadow_list.append([(float(sproj[i, 0]), float(sproj[i, 1])) for i in f])

            for f in faces:
                idxs = list(f)
                if cv[idxs, 2].min() <= 0.3:
                    continue
                p0, p1, p2 = wv[idxs[0]], wv[idxs[1]], wv[idxs[2]]
                normal = np.cross(p1 - p0, p2 - p0)
                nlen = np.linalg.norm(normal)
                if nlen < 1e-8:
                    continue
                normal /= nlen
                # Backface cull relative to camera
                face_center = wv[idxs].mean(axis=0)
                view_dir = cam_pos - face_center
                if np.dot(normal, view_dir) <= 0:
                    continue
                view_dir /= np.linalg.norm(view_dir)
                diff = max(0.0, float(np.dot(normal, light_dir)))
                half_v = light_dir + view_dir
                hn = np.linalg.norm(half_v)
                spec = max(0.0, float(np.dot(normal, half_v / hn))) ** 18 if hn > 1e-6 else 0.0
                shade = 0.24 + 0.72 * diff
                col = (
                    int(min(255, base_rgb[0] * shade + 190 * spec * 0.45)),
                    int(min(255, base_rgb[1] * shade + 210 * spec * 0.45)),
                    int(min(255, base_rgb[2] * shade + 240 * spec * 0.45)),
                )
                depth = float(cv[idxs, 2].mean())
                poly = [(float(proj[i, 0]), float(proj[i, 1])) for i in idxs]
                draw_list.append((depth, poly, col))

        try:
            for fi in range(total_frames):
                t = fi / float(fps)
                prog = fi / max(1, total_frames - 1)

                # Smooth orbiting 3D camera with dolly & gentle elevation wave
                cam_ang = prog * math.pi * 1.35 - 0.55
                cam_dist = 6.3 + math.sin(t * 1.4) * 0.65
                cam_pos = np.array([math.sin(cam_ang) * cam_dist, 2.35 + math.sin(t * 1.1) * 0.35, math.cos(cam_ang) * cam_dist], dtype=np.float64)
                target = np.array([0.0, 1.55, 0.0], dtype=np.float64)
                view_r = _look_at(cam_pos, target)

                frame = grad.copy()
                draw = ImageDraw.Draw(frame)

                # 1. Draw 3D perspective floor grid (real depth plane at y=0)
                grid_col = (
                    min(255, bg_top[0] + 32),
                    min(255, bg_top[1] + 44),
                    min(255, bg_top[2] + 62),
                )
                for g in range(-6, 7):
                    a1 = _cam_transform(np.array([[g, 0.0, -6.0], [g, 0.0, 6.0]]), cam_pos, view_r)
                    a2 = _cam_transform(np.array([[-6.0, 0.0, g], [6.0, 0.0, g]]), cam_pos, view_r)
                    for seg in (a1, a2):
                        if seg[:, 2].min() > 0.35:
                            p2d, _ = _project(seg)
                            draw.line([(float(p2d[0, 0]), float(p2d[0, 1])), (float(p2d[1, 0]), float(p2d[1, 1]))], fill=grid_col, width=2 if g == 0 else 1)

                # 2. Articulated 3D character kinematics + floating rotating 3D objects
                bob = abs(math.sin(t * 4.2)) * 0.18
                torso_rot = _rot_y(math.sin(t * 1.5) * 0.25)
                torso_pos = np.array([0.0, 1.62 + bob, 0.0])

                head_rot = torso_rot @ _rot_y(math.sin(t * 2.2) * 0.32) @ _rot_z(math.sin(t * 2.8) * 0.08)
                head_pos = torso_pos + torso_rot @ np.array([0.0, 1.02, 0.0])

                r_arm_rot = torso_rot @ _rot_z(-2.1 + math.sin(t * 7.5) * 0.42 if action == "wave" else -0.35 + math.sin(t * 5.0) * 0.35)
                r_arm_pos = torso_rot @ np.array([0.58, 0.30 + (0.18 if action == "wave" else 0.0), 0.0]) + torso_pos

                l_arm_rot = torso_rot @ _rot_x(math.sin(t * 4.8) * 0.55) @ _rot_z(0.18)
                l_arm_pos = torso_pos + torso_rot @ np.array([-0.58, 0.14, 0.0])

                l_leg_rot = torso_rot @ _rot_x(-math.sin(t * 4.2) * 0.42)
                r_leg_rot = torso_rot @ _rot_x(math.sin(t * 4.2) * 0.42)
                l_leg_pos = np.array([-0.24, 0.62 + bob * 0.35, 0.0])
                r_leg_pos = np.array([0.24, 0.62 + bob * 0.35, 0.0])

                draw_list: list[tuple[float, list[tuple[float, float]], tuple[int, int, int]]] = []
                shadow_list: list[list[tuple[float, float]]] = []

                _add_mesh(draw_list, shadow_list, torso_v, torso_f, torso_rot, torso_pos, body_col, cam_pos, view_r)
                _add_mesh(draw_list, shadow_list, head_v, head_f, head_rot, head_pos, skin_col, cam_pos, view_r)
                for side in (-1, 1):
                    eye_pos = head_pos + head_rot @ np.array([side * 0.15, 0.06, 0.36])
                    _add_mesh(draw_list, shadow_list, eye_v, eye_f, head_rot, eye_pos, (15, 23, 42), cam_pos, view_r, cast_shadow=False)
                _add_mesh(draw_list, shadow_list, arm_v, arm_f, l_arm_rot, l_arm_pos, body_col, cam_pos, view_r)
                _add_mesh(draw_list, shadow_list, arm_v, arm_f, r_arm_rot, r_arm_pos, body_col, cam_pos, view_r)
                _add_mesh(draw_list, shadow_list, leg_v, leg_f, l_leg_rot, l_leg_pos, dark_col, cam_pos, view_r)
                _add_mesh(draw_list, shadow_list, leg_v, leg_f, r_leg_rot, r_leg_pos, dark_col, cam_pos, view_r)

                # Orbiting 3D Data Cubes for genuine spatial depth & multi-object motion
                orbit_r = 2.15
                c1_pos = np.array([math.cos(t * 1.6) * orbit_r, 1.2 + math.sin(t * 3.0) * 0.35, math.sin(t * 1.6) * orbit_r])
                c2_pos = np.array([math.cos(t * 1.6 + math.pi) * orbit_r, 2.1 + math.cos(t * 2.4) * 0.3, math.sin(t * 1.6 + math.pi) * orbit_r])
                _add_mesh(draw_list, shadow_list, cube_v, cube_f, _rot_y(t * 2.2) @ _rot_x(t * 1.4), c1_pos, prop_col, cam_pos, view_r)
                _add_mesh(draw_list, shadow_list, small_cube_v, small_cube_f, _rot_y(-t * 2.8) @ _rot_z(t * 1.8), c2_pos, gold_col, cam_pos, view_r)

                # Render cast shadows first on floor plane
                sh_col = (max(0, bg_top[0] // 2), max(0, bg_top[1] // 2), max(0, bg_top[2] // 2))
                for sp in shadow_list:
                    if len(sp) >= 3:
                        draw.polygon(sp, fill=sh_col)

                # Painter's algorithm: farthest polygons first
                draw_list.sort(key=lambda item: item[0], reverse=True)
                for _, poly, col in draw_list:
                    draw.polygon(poly, fill=col, outline=(max(0, col[0] - 20), max(0, col[1] - 20), max(0, col[2] - 20)))

                # Minimal HUD badge
                draw.rounded_rectangle([24, 24, min(width - 24, 340), 62], radius=12, fill=(10, 15, 26))
                draw.text((40, 34), "CAIF PROCEDURAL 3D  •  24 FPS", fill=body_col, font=font_small)
                draw.text((28, 76), title[:40], fill=(248, 250, 252), font=font_title)
                draw.text((28, height - 48), f"Camera Orbit {math.degrees(cam_ang):.0f}° · Lights + Shadows · Frame {fi + 1}/{total_frames}", fill=(148, 163, 184), font=font_small)

                proc.stdin.write(frame.tobytes())

            proc.stdin.close()
            ret = proc.wait(timeout=180)
            stderr_fh.close()
            stderr_out = stderr_log.read_text(encoding="utf-8", errors="ignore") if stderr_log.exists() else ""
            if stderr_log.exists():
                try:
                    stderr_log.unlink()
                except OSError:
                    pass
            if ret != 0 or not output_mp4.exists() or output_mp4.stat().st_size < 1000:
                return {"ok": False, "status": "render_failed", "error": f"FFmpeg exited {ret}: {stderr_out[-400:]}"}
            return {
                "ok": True,
                "status": "completed",
                "backend": "caif_procedural_3d",
                "path": str(output_mp4),
                "width": width,
                "height": height,
                "fps": fps,
                "total_frames": total_frames,
                "duration_sec": round(total_frames / float(fps), 2),
                "size_bytes": output_mp4.stat().st_size,
            }
        except Exception as exc:
            try:
                proc.kill()
            except Exception:
                pass
            try:
                stderr_fh.close()
            except Exception:
                pass
            return {"ok": False, "status": "render_failed", "error": str(exc)[:500]}

    def render(
        self,
        script_path: Path,
        output_mp4: Path,
        category_id: str,
        duration_sec: int = 5,
        fps: int = 24,
        width: int = 720,
        height: int = 1280,
        action: str = "wave",
        audio_path: Path | None = None,
        title: str = "CAIF Procedural 3D Scene",
        character_name: str = "Pipeline Mentor",
        environment: str = "studio_stage",
        prompt: str = "",
        timeout: int = 300,
        allow_fallback: bool = False,
    ) -> dict[str, Any]:
        # Always generate the real executable Blender bpy script
        self.build_scene_script(
            script_path, output_mp4, category_id, duration_sec, fps, width, height, action,
            character_name=character_name, environment=environment, prompt=prompt,
        )
        blender = self.cfg.resolve_blender()
        blender_error = ""
        if blender:
            import shutil
            frames_dir = output_mp4.resolve().with_suffix(".blender_frames")
            output_mp4.parent.mkdir(parents=True, exist_ok=True)
            ffmpeg = self.cfg.resolve_ffmpeg()
            try:
                proc = subprocess.run(
                    [blender, "--background", "--python-exit-code", "1", "--python", str(script_path)],
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                )
                pngs = sorted(frames_dir.glob("frame_*.png")) if frames_dir.exists() else []
                if proc.returncode == 0 and pngs and ffmpeg:
                    cmd = [
                        ffmpeg, "-y", "-loglevel", "warning", "-nostats",
                        "-framerate", str(fps), "-start_number", "1",
                        "-i", str(frames_dir / "frame_%04d.png"),
                    ]
                    if audio_path and audio_path.is_file():
                        cmd += ["-i", str(audio_path)]
                    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
                    if audio_path and audio_path.is_file():
                        cmd += ["-c:a", "aac", "-b:a", "128k", "-af", "apad", "-shortest"]
                    cmd.append(str(output_mp4))
                    enc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                    if enc.returncode == 0 and output_mp4.exists() and output_mp4.stat().st_size > 1000:
                        return {
                            "ok": True,
                            "status": "completed",
                            "backend": "blender_bpy",
                            "fallback_used": False,
                            "blender_installed": True,
                            "blender_path": blender,
                            "path": str(output_mp4),
                            "script_path": str(script_path),
                            "width": width,
                            "height": height,
                            "fps": fps,
                            "total_frames": len(pngs),
                            "duration_sec": round(len(pngs) / float(fps), 2),
                            "size_bytes": output_mp4.stat().st_size,
                        }
                    blender_error = (enc.stderr or "FFmpeg encode of Blender PNG frames failed")[-300:]
                else:
                    blender_error = (proc.stderr or proc.stdout or f"Blender exit {proc.returncode}")[-300:]
            except Exception as exc:
                blender_error = str(exc)[:300]
            finally:
                if frames_dir.exists():
                    shutil.rmtree(frames_dir, ignore_errors=True)

        # Never silently downgrade unless caller explicitly opted into allow_fallback=True
        if not allow_fallback:
            err_msg = (
                blender_error
                or ("Blender executable not found on this machine. Refusing to silently downgrade to procedural or 2D fallback." if not blender else "Blender 3D render failed without producing output MP4.")
            )
            return {
                "ok": False,
                "status": "blocked_missing_blender" if not blender else "failed",
                "backend": "blender_bpy",
                "fallback_used": False,
                "blender_installed": bool(blender),
                "blender_path": blender or "",
                "script_path": str(script_path),
                "error": err_msg,
                "blender_error": blender_error,
            }

        # Explicit fallback ONLY when allow_fallback=True
        sw_res = self.render_procedural_3d_mp4(
            output_mp4=output_mp4,
            category_id=category_id,
            duration_sec=duration_sec,
            fps=fps,
            width=width,
            height=height,
            action=action,
            audio_path=audio_path,
            title=title,
        )
        sw_res["script_path"] = str(script_path)
        sw_res["blender_installed"] = bool(blender)
        sw_res["blender_path"] = blender or ""
        sw_res["fallback_used"] = True
        sw_res["blender_error"] = blender_error
        return sw_res

    def render_claymation_preview(
        self,
        output_mp4: Path,
        script_path: Path,
        duration_sec: int = 5,
        quality_preset: str = "balanced",
        mood: str = "kids",
        audio_path: Path | None = None,
        scene_variant: str = "establishing",
    ) -> dict[str, Any]:
        """Render an optional stop-motion Claymation 3D preview via Blender 5.3.1 (CPU/UHD-620 tuned)."""
        import shutil
        cfg = get_settings()
        blender = cfg.resolve_blender()
        ffmpeg = cfg.resolve_ffmpeg()
        if not blender or not ffmpeg:
            return {"ok": False, "error": f"Blender ({bool(blender)}) or FFmpeg ({bool(ffmpeg)}) unavailable."}
        preset = CLAYMATION_QUALITY_PRESETS.get(quality_preset, CLAYMATION_QUALITY_PRESETS["balanced"])
        w, h = preset["width"], preset["height"]
        fstep = preset["frame_step"]
        fps = preset["fps"]
        total_frames = max(12, int(duration_sec * fps))
        frames_dir = output_mp4.parent / f"_clay_frames_{output_mp4.stem}"
        frames_dir.mkdir(parents=True, exist_ok=True)
        script_path.parent.mkdir(parents=True, exist_ok=True)
        output_mp4.parent.mkdir(parents=True, exist_ok=True)

        if mood == "horror":
            palette = ((0.20, 0.16, 0.24), (0.58, 0.20, 0.24), (0.85, 0.72, 0.56))
        elif scene_variant == "journey":
            palette = ((0.38, 0.52, 0.34), (0.86, 0.42, 0.28), (0.96, 0.78, 0.42))
        elif scene_variant == "farewell":
            palette = ((0.64, 0.46, 0.36), (0.86, 0.42, 0.28), (0.96, 0.78, 0.42))
        else:
            palette = ((0.48, 0.36, 0.25), (0.86, 0.42, 0.28), (0.96, 0.78, 0.42))

        if scene_variant == "journey":
            cam_dist, cam_z, cam_ang0, cam_ang1, pitch_deg = 5.4, 1.85, -0.55, 0.42, 83
            hero_expr = "( -1.1 + 2.2 * (f / float(TOTAL_FRAMES)), 0.15 * math.sin(phase * 1.4), abs(math.sin(phase * 1.35)) * 0.36 )"
        elif scene_variant == "farewell":
            cam_dist, cam_z, cam_ang0, cam_ang1, pitch_deg = 3.8, 1.75, 0.18, -0.18, 86
            hero_expr = "( 0.12 * math.sin(phase * 0.7), -0.1, abs(math.sin(phase * 0.9)) * 0.16 )"
        else:
            cam_dist, cam_z, cam_ang0, cam_ang1, pitch_deg = 6.8, 2.25, -0.35, 0.32, 80
            hero_expr = "( 0.28 * math.sin(phase * 0.9), 0.0, abs(math.sin(phase)) * 0.28 )"

        bg_col = (
            (0.14, 0.12, 0.20) if mood == "horror"
            else ((0.76, 0.56, 0.46) if scene_variant == "farewell" else ((0.46, 0.70, 0.86) if scene_variant == "journey" else (0.52, 0.66, 0.78)))
        )

        bpy_code = f'''# CAIF Optional Claymation Style — Blender 5.3.1 bpy (Stop-Motion Stepped, variant={scene_variant})
import bpy, math, os
TOTAL_FRAMES = {total_frames}
frames_dir = r"{str(frames_dir.resolve())}"
os.makedirs(frames_dir, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start = 1
scene.frame_end = {total_frames}
scene.frame_step = {fstep}
scene.render.fps = {fps}
scene.render.resolution_x = {w}
scene.render.resolution_y = {h}
scene.render.resolution_percentage = 100
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.display.shading.background_type = 'VIEWPORT'
scene.display.shading.background_color = {bg_col}
scene.display.shading.show_shadows = True
scene.display.shading.show_cavity = True
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = r"{str(frames_dir.resolve() / 'frame_')}"

def clay_mat(name, rgb):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1.0)
    m.roughness = 0.85
    return m

m_ground = clay_mat("ClayGround", {palette[0]})
m_body = clay_mat("ClayBody", {palette[1]})
m_head = clay_mat("ClaySkin", {palette[2]})
m_eye = clay_mat("ClayEye", (0.05, 0.05, 0.06))
m_tree = clay_mat("ClaySage", (0.34, 0.56, 0.36))
m_trunk = clay_mat("ClayBark", (0.36, 0.23, 0.14))
m_prop = clay_mat("ClaySun", (0.98, 0.82, 0.28))

# Soft miniature clay hill ground
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=7.5, location=(0, 0, -7.2))
gnd = bpy.context.active_object
gnd.data.materials.append(m_ground)
bpy.ops.object.shade_smooth()

# Clay hero character (rounded, hand-sculpted stop-motion wobble — consistent across all scenes!)
bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
hero = bpy.context.active_object
bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=12, radius=0.62, location=(0, 0, 0.92))
body = bpy.context.active_object; body.scale = (0.95, 0.82, 1.15); body.data.materials.append(m_body); body.parent = hero
bpy.ops.object.shade_smooth()
bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=12, radius=0.46, location=(0, 0, 1.88))
head = bpy.context.active_object; head.data.materials.append(m_head); head.parent = hero
bpy.ops.object.shade_smooth()
for ex in (-0.17, 0.17):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.07, location=(ex, -0.41, 1.94))
    eye = bpy.context.active_object; eye.data.materials.append(m_eye); eye.parent = hero
arms = []
for ax in (-0.72, 0.72):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.22, location=(ax, 0, 1.05))
    arm = bpy.context.active_object; arm.scale = (0.7, 0.7, 1.8); arm.data.materials.append(m_body); arm.parent = hero
    bpy.ops.object.shade_smooth()
    arms.append(arm)

# Miniature clay trees & scene-specific props
tree_sets = {{
    "establishing": [(-2.4, 2.2, 1.1), (2.5, 1.9, 0.95), (-1.4, 3.6, 0.8)],
    "journey": [(-3.0, 2.4, 1.2), (0.0, 3.5, 0.95), (2.8, 2.0, 1.15)],
    "farewell": [(-2.1, 2.8, 1.05), (2.0, 2.6, 1.0)],
}}
for tx, ty, sc in tree_sets.get("{scene_variant}", tree_sets["establishing"]):
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.18*sc, depth=1.1*sc, location=(tx, ty, 0.55*sc))
    tr = bpy.context.active_object; tr.data.materials.append(m_trunk)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=0.68*sc, location=(tx, ty, 1.4*sc))
    lf = bpy.context.active_object; lf.data.materials.append(m_tree); bpy.ops.object.shade_smooth()

if "{scene_variant}" == "journey":
    # Little clay stepping stones along the path
    for sx in (-1.5, -0.5, 0.5, 1.5):
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.35, depth=0.1, location=(sx, -0.2, 0.06))
        st = bpy.context.active_object; st.data.materials.append(m_prop)
elif "{scene_variant}" == "farewell":
    # Warm clay sunset lantern orb behind the hero
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.85, location=(0.0, 4.4, 2.5))
    sun = bpy.context.active_object; sun.data.materials.append(m_prop); bpy.ops.object.shade_smooth()

# Stepped stop-motion bounce & wobble (CONSTANT interpolation = authentic claymation feel!)
for f in range(1, {total_frames} + 1, 4):
    phase = f / 12.0
    hero.location = {hero_expr}
    hero.rotation_euler = (0.04 * math.sin(phase * 1.7), 0.05 * math.cos(phase * 1.3), 0.14 * math.sin(phase * 0.8))
    sq = 1.0 - 0.12 * abs(math.sin(phase))
    hero.scale = (1.0 / math.sqrt(sq), 1.0 / math.sqrt(sq), sq)
    hero.keyframe_insert(data_path='location', frame=f)
    hero.keyframe_insert(data_path='rotation_euler', frame=f)
    hero.keyframe_insert(data_path='scale', frame=f)
    if "{scene_variant}" == "farewell":
        arms[1].rotation_euler = (0.0, -2.1 + 0.45 * math.sin(phase * 2.2), 0.0)
        arms[1].keyframe_insert(data_path='rotation_euler', frame=f)
if hero.animation_data and hero.animation_data.action:
    for fcu in getattr(hero.animation_data.action, 'fcurves', []):
        for kp in fcu.keyframe_points:
            kp.interpolation = 'CONSTANT'

# Scene-specific studio camera move
bpy.ops.object.camera_add(location=(0, -{cam_dist}, {cam_z}))
cam = bpy.context.active_object
scene.camera = cam
for f in (1, {total_frames}):
    ang = {cam_ang0} if f == 1 else {cam_ang1}
    cam.location = ({cam_dist} * math.sin(ang), -{cam_dist} * math.cos(ang), {cam_z})
    cam.rotation_euler = (math.radians({pitch_deg}), 0.0, ang)
    cam.keyframe_insert(data_path='location', frame=f)
    cam.keyframe_insert(data_path='rotation_euler', frame=f)

bpy.ops.render.render(animation=True)
'''
        script_path.write_text(bpy_code, encoding="utf-8")
        try:
            proc = subprocess.run([blender, "--background", "--python", str(script_path)], capture_output=True, text=True, timeout=180)
            pngs = sorted(frames_dir.glob("frame_*.png"))
            if proc.returncode != 0 or not pngs:
                return {"ok": False, "error": f"Blender claymation render failed: {proc.stderr[-300:]}"}
            # Encode PNG sequence (held smoothly across frame_step) into playable 24fps MP4
            eff_fps = max(1, round(fps / fstep))
            cmd = [
                ffmpeg, "-y", "-loglevel", "warning",
                "-framerate", str(eff_fps), "-pattern_type", "glob", "-i", str((frames_dir / "frame_*.png").resolve()),
            ]
            # Windows ffmpeg builds sometimes don't support -pattern_type glob -> use concat file!
            list_txt = frames_dir / "list.txt"
            dur_per = 1.0 / eff_fps
            list_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'\nduration {dur_per:.4f}" for p in pngs) + f"\nfile '{pngs[-1].resolve().as_posix()}'\n", encoding="utf-8")
            cmd = [ffmpeg, "-y", "-loglevel", "warning", "-f", "concat", "-safe", "0", "-i", str(list_txt)]
            if audio_path and Path(audio_path).is_file():
                cmd += ["-i", str(audio_path), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-shortest"]
            cmd += ["-vf", f"fps={fps},format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-movflags", "+faststart", str(output_mp4)]
            enc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
            if enc.returncode != 0 or not output_mp4.is_file():
                return {"ok": False, "error": f"FFmpeg encode failed: {enc.stderr[-300:]}"}
            return {
                "ok": True,
                "style": "claymation",
                "quality_preset": quality_preset,
                "backend": "blender_bpy_claymation",
                "frames_rendered": len(pngs),
                "width": w,
                "height": h,
                "fps": fps,
                "output_mp4": str(output_mp4),
                "script_path": str(script_path),
                "size_bytes": output_mp4.stat().st_size,
            }
        finally:
            if frames_dir.exists():
                shutil.rmtree(frames_dir, ignore_errors=True)

    def render_claymation_story(
        self,
        output_mp4: Path,
        work_dir: Path,
        quality_preset: str = "balanced",
        mood: str = "kids",
        audio_path: Path | None = None,
    ) -> dict[str, Any]:
        """Render a complete 3-scene short Claymation story with crossfades, camera changes,
        consistent hero character, audio & FFmpeg final export."""
        import shutil
        cfg = get_settings()
        ffmpeg = cfg.resolve_ffmpeg()
        if not ffmpeg:
            return {"ok": False, "error": "FFmpeg unavailable."}
        work_dir.mkdir(parents=True, exist_ok=True)
        scene_defs = [
            ("scene_01_open", 5, "establishing"),
            ("scene_02_bounce", 5, "journey"),
            ("scene_03_farewell", 5, "farewell"),
        ]
        clips: list[Path] = []
        for sname, sdur, svariant in scene_defs:
            clip_mp4 = work_dir / f"{sname}.mp4"
            sc_py = work_dir / f"{sname}.py"
            r = self.render_claymation_preview(
                output_mp4=clip_mp4, script_path=sc_py, duration_sec=sdur,
                quality_preset=quality_preset, mood=mood, audio_path=None,
                scene_variant=svariant,
            )
            if not r.get("ok"):
                return {"ok": False, "error": f"Claymation {sname} failed: {r.get('error')}"}
            clips.append(clip_mp4)

        # Stitch 3 scenes with smooth 0.5s xfade transitions (total ~14.0s)
        output_mp4.parent.mkdir(parents=True, exist_ok=True)
        xf_filter = (
            "[0:v][1:v]xfade=transition=fade:duration=0.5:offset=4.5[v01];"
            "[v01][2:v]xfade=transition=slideleft:duration=0.5:offset=9.0[vout]"
        )
        cmd = [ffmpeg, "-y", "-loglevel", "warning", "-i", str(clips[0]), "-i", str(clips[1]), "-i", str(clips[2])]
        if audio_path and Path(audio_path).is_file():
            cmd += [
                "-i", str(audio_path),
                "-filter_complex", xf_filter,
                "-map", "[vout]", "-map", "3:a:0",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
                "-shortest", "-movflags", "+faststart", str(output_mp4),
            ]
        else:
            cmd += [
                "-filter_complex", xf_filter, "-map", "[vout]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", str(output_mp4),
            ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if proc.returncode != 0 or not output_mp4.is_file():
            return {"ok": False, "error": f"Claymation assembly failed: {proc.stderr[-300:]}"}
        return {
            "ok": True,
            "style": "claymation_multiscene_story",
            "scenes_rendered": len(clips),
            "transitions": ["fade_0.5s", "slideleft_0.5s"],
            "quality_preset": quality_preset,
            "output_mp4": str(output_mp4),
            "size_bytes": output_mp4.stat().st_size,
        }

from __future__ import annotations

import json
import math
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Callable

from app.catalog import get_category
from app.config import get_settings
from app.services.animator_3d import CHARACTER_PRESETS, ENVIRONMENTS, Blender3DAnimator
from app.services.audio_engine import AudioEngine
from app.services.duration_planner import DurationPlanner
from app.services.ffmpeg_service import FFmpegService
from app.services.production_profiles import build_scene_audio_plan, get_production_profile


SCENE_TEMPLATES: dict[str, list[dict[str, str]]] = {
    "story": [
        {"title": "Opening Hook", "action": "walk", "camera": "wide_establish", "mood": "tense", "beat": "Establish eerie setting and opening mystery hook."},
        {"title": "Discovery", "action": "interact", "camera": "dolly_in", "mood": "curious", "beat": "Character discovers the central clue or anomaly."},
        {"title": "Escalation", "action": "walk", "camera": "orbit_left", "mood": "tense", "beat": "Shadows deepen as pacing accelerates around the hero."},
        {"title": "Confrontation", "action": "talk", "camera": "low_hero", "mood": "tense", "beat": "Dramatic turning point and vocal confrontation."},
        {"title": "Twist & Reveal", "action": "wave", "camera": "orbit_right", "mood": "surprised", "beat": "Unexpected reveal reframes the entire story."},
        {"title": "Ending & Echo", "action": "talk", "camera": "pull_back", "mood": "neutral", "beat": "Final haunting takeaway and closing shot."},
    ],
    "tech": [
        {"title": "Hook & Problem", "action": "wave", "camera": "wide_establish", "mood": "confident", "beat": "Introduce the real-world engineering challenge."},
        {"title": "Source Ingestion", "action": "explain", "camera": "dolly_in", "mood": "confident", "beat": "Walk through raw data arrival and schema checks."},
        {"title": "Transform & Logic", "action": "talk", "camera": "orbit_left", "mood": "happy", "beat": "Highlight core processing, MERGE, and idempotency."},
        {"title": "Interactive Demo", "action": "interact", "camera": "low_hero", "mood": "confident", "beat": "Show moving pipeline components interacting."},
        {"title": "Quality & Scale", "action": "explain", "camera": "orbit_right", "mood": "confident", "beat": "Cover validation, monitoring, and reliability."},
        {"title": "Summary & CTA", "action": "wave", "camera": "pull_back", "mood": "happy", "beat": "Recap key lessons and next step."},
    ],
    "kids": [
        {"title": "Hello Intro", "action": "wave", "camera": "wide_establish", "mood": "happy", "beat": "Cheerful greeting inviting kids to sing and move."},
        {"title": "Verse 1 Bounce", "action": "dance", "camera": "orbit_left", "mood": "happy", "beat": "Playful rhythm dance with colorful floating props."},
        {"title": "Explore & Learn", "action": "walk", "camera": "dolly_in", "mood": "curious", "beat": "Character walks and interacts with bright objects."},
        {"title": "Chorus Dance", "action": "dance", "camera": "orbit_right", "mood": "happy", "beat": "High-energy chorus choreography and camera orbit."},
        {"title": "Call & Response", "action": "talk", "camera": "low_hero", "mood": "happy", "beat": "Fun clap-along gesture interaction."},
        {"title": "Happy Goodbye", "action": "wave", "camera": "pull_back", "mood": "happy", "beat": "Warm smiling farewell wave."},
    ],
}


def build_multiscene_storyboard(
    prompt: str,
    category: str,
    total_duration_sec: int = 120,
    environment: str = "studio_stage",
    character_name: str = "Pipeline Mentor",
) -> list[dict[str, Any]]:
    """Allocate variable pacing durations across a complete arc via DurationPlanner."""
    plan = DurationPlanner().plan(
        prompt=prompt,
        category=category,
        duration_mode="custom_exact",
        custom_duration_sec=max(10, min(1800, int(total_duration_sec))),
        environment=environment,
        character_name=character_name,
    )
    if plan.get("ok"):
        return plan["scene_plan"]
    # Fallback safe guard if caller passed an out-of-range duration
    dur = max(10, min(1800, int(total_duration_sec)))
    tmpl = SCENE_TEMPLATES["tech"]
    n_scenes = min(len(tmpl), 6 if dur >= 90 else (4 if dur >= 45 else 3))
    base_d = dur // n_scenes
    rem = dur - (base_d * n_scenes)
    out = []
    t_cursor = 0
    for i, s in enumerate(tmpl[:n_scenes]):
        sd = base_d + (1 if i < rem else 0)
        out.append({
            "index": i + 1, "title": s["title"], "phase": s["title"].lower(),
            "action": s["action"], "camera": s["camera"], "mood": s["mood"],
            "beat": f"{s['beat']} ({prompt[:60]})", "character_name": character_name,
            "environment": environment, "start_sec": t_cursor, "duration_sec": sd,
        })
        t_cursor += sd
    return out


def _build_scene_bpy(
    scene_spec: dict[str, Any],
    frames_dir: Path,
    category_id: str,
    fps: int,
    width: int,
    height: int,
    frame_step: int = 1,
) -> str:
    """Blender 5.3.1-safe bpy script with consistent character, facial expression, action, camera & shadows."""
    cat = get_category(category_id)
    accent_hex = (cat.get("palette") or ["#0F172A", "#38BDF8"])[1].lstrip("#")
    r, g, b = int(accent_hex[0:2], 16) / 255.0, int(accent_hex[2:4], 16) / 255.0, int(accent_hex[4:6], 16) / 255.0
    ch_name = scene_spec.get("character_name", "Pipeline Mentor")
    c_preset = CHARACTER_PRESETS.get(ch_name, {"body": (r, g, b), "skin": (0.94, 0.78, 0.62), "pants": (0.09, 0.12, 0.18)})
    env = ENVIRONMENTS.get(scene_spec.get("environment", "studio_stage"), ENVIRONMENTS["studio_stage"])

    dur = float(scene_spec.get("duration_sec", 20))
    total_frames = max(12, int(round(dur * fps)))
    action = scene_spec.get("action", "wave")
    camera_mode = scene_spec.get("camera", "orbit_left")
    mood = scene_spec.get("mood", "confident")
    s_idx = int(scene_spec.get("index", 1))
    env_key = scene_spec.get("environment", "studio_stage")
    scene_text_l = f"{scene_spec.get('title', '')} {scene_spec.get('beat', '')} {scene_spec.get('caption', '')}".lower()
    is_horror_station = env_key == "night_horror" or any(k in scene_text_l for k in ("train", "platform", "station", "000", "रेल", "ट्रेन", "प्लेटफ़ॉर्म", "स्टेशन"))
    has_second_char = is_horror_station and (s_idx in (3, 4, 5, 6) or any(k in scene_text_l for k in ("girl", "double", "announcer", "employee", "बच्ची", "हमशक्ल", "कर्मचारी")))
    cam_dist = 10.6 if width >= height else 13.4
    mouth_scale_z = 0.065 if mood == "happy" else (0.035 if mood == "neutral" else 0.05)

    # Distinct camera angles per scene while keeping full-body continuity and headroom
    ang_map = {
        "wide_establish": (-0.35, 0.35, 1.12),
        "dolly_in": (-0.15, 0.18, 0.94),
        "orbit_left": (0.15, -0.50, 1.02),
        "orbit_right": (-0.48, 0.48, 1.02),
        "low_hero": (-0.22, 0.22, 0.98),
        "pull_back": (0.12, -0.22, 1.10),
    }
    a0, a1, dm = ang_map.get(camera_mode, (-0.35, 0.35, 1.0))
    cam_z = 1.75 if camera_mode == "low_hero" else (2.10 if width >= height else 2.05)
    cam_pitch_deg = 89.5 if camera_mode == "low_hero" else 87.5
    bg_rgb = tuple(min(0.24, c * 0.45 + 0.04) for c in env["floor"])

    return f'''# CAIF Production Scene {s_idx}: {scene_spec.get("title", "")} — Blender 5.3.1 bpy
import bpy, math, os

frames_dir = r"{str(frames_dir.resolve())}"
os.makedirs(frames_dir, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start = 1
scene.frame_end = {total_frames}
scene.frame_step = {max(1, int(frame_step))}
scene.render.fps = {fps}
scene.render.resolution_x = {width}
scene.render.resolution_y = {height}
scene.render.resolution_percentage = 100
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.display.shading.background_type = 'VIEWPORT'
scene.display.shading.background_color = {bg_rgb}
scene.display.shading.show_shadows = True
scene.display.shading.show_cavity = True
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = r"{str(frames_dir.resolve() / 'frame_')}"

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

# Consistent environment stage & depth pillars
bpy.ops.mesh.primitive_plane_add(size=28, location=(0, 0, 0))
floor = bpy.context.active_object
floor.data.materials.append(mat_floor)

for px, py, ph in [(-3.8, 4.0, 3.6), (3.8, 4.0, 3.0), (-5.4, 1.5, 2.4), (5.4, 1.5, 2.8)]:
    bpy.ops.mesh.primitive_cylinder_add(radius=0.38, depth=ph, location=(px, py, ph * 0.5))
    pil = bpy.context.active_object
    pil.data.materials.append(mat_pillar)

# Optional horror railway station set (moving Train 000, rails, platform edge, fog banks & second figure)
train_obj = None
fog_objs = []
comp_root = None
if {str(is_horror_station)}:
    mat_rail = make_mat("Rail", (0.28, 0.30, 0.34))
    mat_train = make_mat("TrainBlack", (0.04, 0.04, 0.06))
    mat_lamp = make_mat("Headlight", (1.0, 0.86, 0.45))
    mat_fog = make_mat("FogMist", (0.22, 0.25, 0.34))
    mat_platform = make_mat("PlatformEdge", (0.18, 0.19, 0.24))

    # Raised station platform edge stripe
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 2.15, 0.12))
    plat = bpy.context.active_object
    plat.scale = (20.0, 0.35, 0.24)
    plat.data.materials.append(mat_platform)

    # Steel rails in background
    for ry in (3.1, 4.1):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, ry, 0.06))
        rail = bpy.context.active_object
        rail.scale = (28.0, 0.10, 0.10)
        rail.data.materials.append(mat_rail)

    # Black Train 000 moving across tracks behind the platform
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(-12.0, 3.6, 0.0))
    train_obj = bpy.context.active_object
    train_obj.name = "Train_000"
    for car_i in range(3):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(car_i * -4.2, 0.0, 1.35))
        car = bpy.context.active_object
        car.scale = (3.8, 1.45, 2.2)
        car.data.materials.append(mat_train)
        car.parent = train_obj
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.34, location=(2.0, 0.0, 1.25))
    hl = bpy.context.active_object
    hl.data.materials.append(mat_lamp)
    hl.parent = train_obj

    # Subtle drifting atmospheric fog slabs across the tracks
    for fi, fx in enumerate((-5.0, 0.5, 5.5)):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(fx, 2.5 + (fi % 2) * 0.9, 0.65 + fi * 0.18))
        fg = bpy.context.active_object
        fg.scale = (3.2, 0.18, 0.55)
        fg.data.materials.append(mat_fog)
        fog_objs.append((fg, fx))

if {str(has_second_char)}:
    mat_girl = make_mat("GirlCoat", (0.58, 0.16, 0.22))
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(2.05, 0.35, 0.0))
    comp_root = bpy.context.active_object
    comp_root.name = "CompanionFigure"
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.38, location=(0, 0, 1.05))
    ct = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    ct.scale = (0.85, 0.65, 1.2)
    ct.data.materials.append(mat_girl)
    ct.parent = comp_root
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.30, location=(0, 0, 0))
    ch = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    ch.scale = (1.0 / 0.85, 1.0 / 0.65, 1.0 / 1.2)
    ch.data.materials.append(mat_skin)
    ch.parent = ct
    ch.location = (0, 0, 0.72)
    # Full articulated eyes, mouth, arms & legs on companion figure
    for side in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.052, location=(0, 0, 0))
        ce = bpy.context.active_object
        ce.data.materials.append(mat_dark)
        ce.parent = ch
        ce.location = (side * 0.11, -0.26, 0.06)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.075, depth=0.62, location=(0, 0, 0))
        ca = bpy.context.active_object
        bpy.ops.object.shade_smooth()
        ca.data.materials.append(mat_girl)
        ca.parent = ct
        ca.location = (side * 0.44, 0, 0.08)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.085, depth=0.66, location=(side * 0.14, 0, 0.34))
        cl = bpy.context.active_object
        bpy.ops.object.shade_smooth()
        cl.data.materials.append(mat_dark)
        cl.parent = comp_root

# Colourful cartoon park props (trees & balloons) for Kids productions
park_balloons = []
if "{env_key}" == "kids_park":
    mat_leaf = make_mat("LeafGreen", (0.18, 0.72, 0.30))
    mat_trunk = make_mat("Trunk", (0.42, 0.25, 0.12))
    mat_bal1 = make_mat("BalloonPink", (1.0, 0.36, 0.56))
    mat_bal2 = make_mat("BalloonYellow", (1.0, 0.86, 0.18))
    for tx, ty in [(-4.6, 3.8), (4.6, 3.6)]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=1.6, location=(tx, ty, 0.8))
        tr = bpy.context.active_object
        tr.data.materials.append(mat_trunk)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.95, location=(tx, ty, 2.15))
        lf = bpy.context.active_object
        bpy.ops.object.shade_smooth()
        lf.data.materials.append(mat_leaf)
    for bi, (bx, bm) in enumerate([(-2.8, mat_bal1), (2.8, mat_bal2)]):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.38, location=(bx, 1.5, 2.6))
        bl = bpy.context.active_object
        bpy.ops.object.shade_smooth()
        bl.data.materials.append(bm)
        park_balloons.append((bl, bx, bi))

# Expressive server racks for Tech / Data Engineering productions
if "{env_key}" == "tech_datacenter":
    mat_rack = make_mat("ServerRack", (0.08, 0.12, 0.20))
    mat_led = make_mat("ServerLED", (0.08, 0.86, 0.96))
    for rx in (-4.4, 4.4):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(rx, 3.4, 1.8))
        rk = bpy.context.active_object
        rk.scale = (1.1, 0.7, 3.2)
        rk.data.materials.append(mat_rack)
        for lz in (1.0, 1.8, 2.6):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(rx, 3.02, lz))
            led = bpy.context.active_object
            led.scale = (0.75, 0.04, 0.10)
            led.data.materials.append(mat_led)

# Consistent Full-Body Articulated Mascot (smooth shaded, snug joints, round head)
bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
root = bpy.context.active_object
root.name = "CharacterRoot"

bpy.ops.mesh.primitive_uv_sphere_add(radius=0.55, location=(0, 0, 1.48))
torso = bpy.context.active_object
bpy.ops.object.shade_smooth()
torso.scale = (0.95, 0.65, 1.25)
torso.data.materials.append(mat_body)
torso.parent = root

bpy.ops.mesh.primitive_uv_sphere_add(radius=0.42, location=(0, 0, 0))
head = bpy.context.active_object
bpy.ops.object.shade_smooth()
head.scale = (1.0 / 0.95, 1.0 / 0.65, 1.0 / 1.25)
head.data.materials.append(mat_skin)
head.parent = torso
head.location = (0, 0, 0.80)

for side in (-1, 1):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.072, location=(0, 0, 0))
    eye = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    eye.data.materials.append(mat_dark)
    eye.parent = head
    eye.location = (side * 0.15, -0.37, 0.08)

# Expressive animated mouth (talking / singing / mood)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
mouth = bpy.context.active_object
mouth.scale = (0.14, 0.04, {mouth_scale_z})
mouth.data.materials.append(mat_dark)
mouth.parent = head
mouth.location = (0, -0.405, -0.13)

bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=0.88, location=(0, 0, 0))
l_arm = bpy.context.active_object
bpy.ops.object.shade_smooth()
l_arm.data.materials.append(mat_body)
l_arm.parent = torso
l_arm.location = (-0.61, 0, 0.12)

bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=0.88, location=(0, 0, 0))
r_arm = bpy.context.active_object
bpy.ops.object.shade_smooth()
r_arm.data.materials.append(mat_body)
r_arm.parent = torso
r_arm.location = (0.61, 0, 0.12)

for name, x in [("L_Leg", -0.22), ("R_Leg", 0.22)]:
    bpy.ops.mesh.primitive_cylinder_add(radius=0.13, depth=0.96, location=(x, 0, 0.50))
    leg = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    leg.name = name
    leg.data.materials.append(mat_dark)
    leg.parent = root

# Interactive orbiting 3D props shifted per scene phase
bpy.ops.mesh.primitive_cube_add(size=0.58, location=(2.2, 0.0, 1.3))
cube1 = bpy.context.active_object
cube1.data.materials.append(mat_prop)

bpy.ops.mesh.primitive_cube_add(size=0.42, location=(-2.2, 0.0, 2.0))
cube2 = bpy.context.active_object
cube2.data.materials.append(mat_accent)

phase = {s_idx * 1.1:.2f}
step_kf = max(2, {int(frame_step) * 2})
for f in range(1, {total_frames} + 1, step_kf):
    t = f / {float(fps)} + phase
    if "{action}" == "dance":
        root.location.z = abs(math.sin(t * 4.2)) * 0.16
    elif "{action}" == "jump":
        root.location.z = max(0.0, math.sin(t * 3.8)) * 0.28
    elif "{action}" == "walk":
        root.location.z = abs(math.sin(t * 3.2)) * 0.018
    else:
        # Standing / talk / explain / wave: keep grounded with zero continuous knee bounce!
        root.location.z = 0.0
    if "{action}" == "walk":
        root.location.x = math.sin(t * 1.1) * 1.25
    elif "{action}" == "interact":
        root.location.x = math.sin(t * 0.8) * 0.55
    root.keyframe_insert(data_path="location", frame=f)

    if "{action}" in ("wave", "dance"):
        r_arm.rotation_euler[0] = math.sin(t * 5.2) * 0.85
        l_arm.rotation_euler[0] = -math.sin(t * 4.8) * (0.80 if "{action}" == "dance" else 0.12)
    elif "{action}" == "walk":
        r_arm.rotation_euler[0] = math.sin(t * 3.2) * 0.28
        l_arm.rotation_euler[0] = -math.sin(t * 3.2) * 0.28
    else:
        r_arm.rotation_euler[0] = math.sin(t * 2.4) * 0.18
        l_arm.rotation_euler[0] = -math.sin(t * 2.0) * 0.08
    r_arm.keyframe_insert(data_path="rotation_euler", frame=f)
    l_arm.keyframe_insert(data_path="rotation_euler", frame=f)
    head.rotation_euler[2] = math.sin(t * 1.8) * 0.10
    head.keyframe_insert(data_path="rotation_euler", frame=f)
    mouth.scale[2] = {mouth_scale_z} + (abs(math.sin(t * 9.0)) * 0.08 if "{action}" in ("talk", "explain", "wave") else 0.03)
    mouth.keyframe_insert(data_path="scale", frame=f)

    cube1.location = (math.cos(t * 1.6) * 2.35, math.sin(t * 1.6) * 2.35, 1.35 + math.sin(t * 3.0) * 0.38)
    cube1.rotation_euler = (t * 1.3, t * 2.0, t * 0.7)
    cube1.keyframe_insert(data_path="location", frame=f)
    cube1.keyframe_insert(data_path="rotation_euler", frame=f)
    cube2.location = (math.cos(t * 1.6 + math.pi) * 2.35, math.sin(t * 1.6 + math.pi) * 2.35, 2.05 + math.cos(t * 2.6) * 0.32)
    cube2.rotation_euler = (-t * 1.7, t * 1.1, -t * 1.9)
    cube2.keyframe_insert(data_path="location", frame=f)
    cube2.keyframe_insert(data_path="rotation_euler", frame=f)

    if train_obj is not None:
        u_tr = (f - 1) / max(1, {total_frames} - 1)
        train_obj.location.x = -10.5 + u_tr * 19.0
        train_obj.keyframe_insert(data_path="location", frame=f)
    for fi, (fg, base_fx) in enumerate(fog_objs):
        fg.location.x = base_fx + math.sin(t * 0.45 + fi * 1.7) * 1.6
        fg.keyframe_insert(data_path="location", frame=f)
    if comp_root is not None:
        if "{action}" == "walk":
            comp_root.location.x = 2.05 + math.sin(t * 0.8) * 0.35
            comp_root.location.z = abs(math.sin(t * 2.4)) * 0.015
        else:
            comp_root.location.x = 2.05
            comp_root.location.z = 0.0
        comp_root.keyframe_insert(data_path="location", frame=f)
    for bl, bx, bi in park_balloons:
        bl.location.z = 2.65 + math.sin(t * 2.2 + bi * 2.0) * 0.45
        bl.location.x = bx + math.cos(t * 1.1 + bi) * 0.25
        bl.keyframe_insert(data_path="location", frame=f)

bpy.ops.object.light_add(type='SUN', location=(4, -4, 7))
sun = bpy.context.active_object
sun.data.energy = 3.2

bpy.ops.object.camera_add(location=(0, -{cam_dist * dm:.2f}, {cam_z}), rotation=(math.radians({cam_pitch_deg}), 0, 0))
cam = bpy.context.active_object
cam.data.lens = 38.0
scene.camera = cam
for f in range(1, {total_frames} + 1, step_kf):
    u = (f - 1) / max(1, {total_frames} - 1)
    ang = {a0} + ({a1} - {a0}) * u
    dist = {cam_dist * dm:.2f} + (u * -0.7 if "{camera_mode}" == "dolly_in" else (u * 0.7 if "{camera_mode}" == "pull_back" else 0.0))
    cam.location.x = math.sin(ang) * dist
    cam.location.y = -math.cos(ang) * dist
    cam.location.z = {cam_z} + math.sin(u * math.pi) * 0.18
    cam.rotation_euler = (math.radians({cam_pitch_deg}), 0, ang)
    cam.keyframe_insert(data_path="location", frame=f)
    cam.keyframe_insert(data_path="rotation_euler", frame=f)

bpy.ops.render.render(animation=True)
'''


class BlenderMultiSceneJobRunner:
    """Memory-safe, resumable, cancellable multi-scene Blender 5.3.1 production renderer."""

    def __init__(self) -> None:
        self.cfg = get_settings()

    def create_manifest(
        self,
        job_dir: Path,
        job_id: str,
        prompt: str,
        category: str,
        character_name: str,
        environment: str,
        aspect_ratio: str,
        duration_sec: int,
        width: int = 640,
        height: int = 360,
        fps: int = 24,
        frame_step: int = 2,
        duration_plan: dict[str, Any] | None = None,
        external_audio_path: str = "",
    ) -> dict[str, Any]:
        job_dir.mkdir(parents=True, exist_ok=True)
        scenes = (duration_plan or {}).get("scene_plan") or build_multiscene_storyboard(prompt, category, duration_sec, environment, character_name)
        prof = get_production_profile(category)
        audio_plan = build_scene_audio_plan(
            scenes=scenes,
            category_id=category,
            language=str((duration_plan or {}).get("language") or "en"),
            native_voice_available=False,
            singing_vocal_verified=bool(external_audio_path),
        )
        manifest = {
            "job_id": job_id,
            "prompt": prompt,
            "category": category,
            "production_profile": prof["key"],
            "character_name": character_name,
            "environment": environment,
            "aspect_ratio": aspect_ratio,
            "duration_sec": int(duration_sec),
            "width": width,
            "height": height,
            "fps": fps,
            "frame_step": frame_step,
            "status": "pending",
            "cancel_requested": False,
            "render_engine": "blender_bpy",
            "blender_path": self.cfg.resolve_blender() or "",
            "duration_plan": duration_plan or {},
            "audio_plan": audio_plan,
            "external_audio_path": external_audio_path,
            "scenes": scenes,
            "completed_scenes": [],
            "scene_files": {},
            "progress_pct": 0,
            "current_scene_index": 0,
            "elapsed_sec": 0.0,
            "eta_sec": None,
            "output_mp4": str((self.cfg.media_dir / "video" / f"blender_prod_{job_id[:8]}_{duration_sec}s.mp4").resolve()),
            "audio_wav": str((job_dir / "full_soundtrack.wav").resolve()),
            "ffprobe": {},
            "qa": {},
            "error": "",
        }
        self.save_manifest(job_dir, manifest)
        return manifest

    def save_manifest(self, job_dir: Path, manifest: dict[str, Any]) -> None:
        (job_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    def load_manifest(self, job_dir: Path) -> dict[str, Any]:
        return json.loads((job_dir / "manifest.json").read_text(encoding="utf-8"))

    def run_job(self, job_dir: Path, progress_cb: Callable[[dict[str, Any]], None] | None = None) -> dict[str, Any]:
        manifest = self.load_manifest(job_dir)
        blender = self.cfg.resolve_blender()
        ffmpeg = self.cfg.resolve_ffmpeg()
        if not blender:
            manifest["status"] = "failed"
            manifest["error"] = "Blender executable not found. Refusing to silently substitute procedural fallback."
            self.save_manifest(job_dir, manifest)
            return manifest
        if not ffmpeg:
            manifest["status"] = "failed"
            manifest["error"] = "FFmpeg executable not found."
            self.save_manifest(job_dir, manifest)
            return manifest

        if manifest.get("cancel_requested"):
            manifest["status"] = "cancelled"
            self.save_manifest(job_dir, manifest)
            return manifest

        manifest["status"] = "running"
        manifest["error"] = ""
        manifest["blender_path"] = blender
        self.save_manifest(job_dir, manifest)

        t_start = time.perf_counter()
        scenes = manifest["scenes"]
        n_total = len(scenes)
        fps = int(manifest["fps"])
        frame_step = max(1, int(manifest.get("frame_step", 2)))
        eff_fps = max(1.0, fps / float(frame_step))
        scene_durations: list[float] = []

        for idx, sc in enumerate(scenes):
            # Re-read manifest to respect cancellation requests immediately
            live = self.load_manifest(job_dir)
            if live.get("cancel_requested"):
                manifest["status"] = "cancelled"
                manifest["cancel_requested"] = True
                self.save_manifest(job_dir, manifest)
                return manifest

            s_num = sc["index"]
            scene_mp4 = job_dir / f"scene_{s_num:02d}.mp4"
            if s_num in manifest["completed_scenes"] and scene_mp4.is_file() and scene_mp4.stat().st_size > 1000:
                continue

            manifest["current_scene_index"] = s_num
            manifest["progress_pct"] = int((len(manifest["completed_scenes"]) / max(1, n_total)) * 90)
            self.save_manifest(job_dir, manifest)
            if progress_cb:
                progress_cb(manifest)

            st_t = time.perf_counter()
            frames_dir = job_dir / f"frames_{s_num:02d}"
            sc_py = job_dir / f"scene_{s_num:02d}.py"
            sc_py.write_text(
                _build_scene_bpy(sc, frames_dir, manifest["category"], fps, manifest["width"], manifest["height"], frame_step=frame_step),
                encoding="utf-8",
            )
            try:
                proc = subprocess.run(
                    [blender, "--background", "--python-exit-code", "1", "--python", str(sc_py)],
                    capture_output=True,
                    text=True,
                    timeout=300,
                )
                pngs = sorted(frames_dir.glob("frame_*.png"))
                if proc.returncode != 0 or not pngs:
                    raise RuntimeError((proc.stderr or proc.stdout or f"Blender failed exit {proc.returncode}")[-500:])
                # Encode PNG sequence smoothly to exact target fps (frame_step compensated cleanly)
                concat_list = job_dir / f"frames_{s_num:02d}.txt"
                dur_per_frame = 1.0 / eff_fps
                lines = [f"file '{p.resolve().as_posix()}'\nduration {dur_per_frame:.6f}" for p in pngs]
                lines.append(f"file '{pngs[-1].resolve().as_posix()}'")
                concat_list.write_text("\n".join(lines), encoding="utf-8")

                enc = subprocess.run(
                    [
                        ffmpeg, "-y", "-loglevel", "warning", "-nostats",
                        "-f", "concat", "-safe", "0", "-i", str(concat_list),
                        "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                        "-pix_fmt", "yuv420p", "-t", str(sc["duration_sec"]),
                        str(scene_mp4),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                if enc.returncode != 0 or not scene_mp4.is_file():
                    raise RuntimeError((enc.stderr or "FFmpeg scene encode failed")[-400:])
                manifest["completed_scenes"].append(s_num)
                manifest["scene_files"][str(s_num)] = str(scene_mp4.resolve())
                scene_durations.append(time.perf_counter() - st_t)
                avg_sc = sum(scene_durations) / len(scene_durations)
                remaining = max(0, n_total - len(manifest["completed_scenes"]))
                manifest["elapsed_sec"] = round(time.perf_counter() - t_start, 1)
                manifest["eta_sec"] = round(remaining * avg_sc + 6.0, 1)
                manifest["progress_pct"] = int((len(manifest["completed_scenes"]) / max(1, n_total)) * 90)
                self.save_manifest(job_dir, manifest)
                if progress_cb:
                    progress_cb(manifest)
            except Exception as exc:
                manifest["status"] = "failed"
                manifest["error"] = f"Scene {s_num} failed: {str(exc)[:400]}"
                self.save_manifest(job_dir, manifest)
                return manifest
            finally:
                # Immediately free RAM/disk temp PNG frames after encoding each scene
                if frames_dir.exists():
                    shutil.rmtree(frames_dir, ignore_errors=True)

        # Final step: use provided external song/audio track (never truncated) OR synthesize full-duration soundtrack
        try:
            ext_audio = Path(manifest["external_audio_path"]) if manifest.get("external_audio_path") else None
            if ext_audio and ext_audio.is_file():
                audio_wav = ext_audio
            else:
                mood = "horror" if manifest["category"] in ("horror", "thriller", "mystery", "suspense") else ("kids" if manifest["category"] in ("kids_animated_songs", "nursery_rhymes", "kids_animated_stories", "music_videos", "animated_songs") else "tech")
                audio_wav = Path(manifest["audio_wav"])
                AudioEngine().generate_procedural_music(audio_wav, duration_sec=float(manifest["duration_sec"]), mood=mood)

            concat_mp4_txt = job_dir / "scenes_concat.txt"
            ordered = [manifest["scene_files"][str(sc["index"])] for sc in scenes]
            concat_mp4_txt.write_text("\n".join(f"file '{Path(p).resolve().as_posix()}'" for p in ordered), encoding="utf-8")

            out_mp4 = Path(manifest["output_mp4"])
            out_mp4.parent.mkdir(parents=True, exist_ok=True)
            final_enc = subprocess.run(
                [
                    ffmpeg, "-y", "-loglevel", "warning", "-nostats",
                    "-f", "concat", "-safe", "0", "-i", str(concat_mp4_txt),
                    "-i", str(audio_wav),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-r", str(fps),
                    "-c:a", "aac", "-b:a", "128k", "-af", "apad",
                    "-t", str(manifest["duration_sec"]),
                    "-movflags", "+faststart",
                    str(out_mp4),
                ],
                capture_output=True,
                text=True,
                timeout=240,
            )
            if final_enc.returncode != 0 or not out_mp4.is_file():
                raise RuntimeError((final_enc.stderr or "Final FFmpeg mux failed")[-400:])

            ff = FFmpegService()
            probe = ff.probe(out_mp4)
            blacks = ff.detect_black_frames(out_mp4) if probe.get("ok") else []
            silences = ff.detect_silence(out_mp4) if probe.get("ok") and probe.get("has_audio") else []
            min_req = (manifest.get("duration_plan") or {}).get("min_effective_sec")
            actual_dur = float(probe.get("duration_sec") or 0.0)
            video_dur = float(probe.get("video_duration_sec") or actual_dur)
            audio_dur = float(probe.get("audio_duration_sec") or 0.0)
            av_delta = abs(video_dur - audio_dur) if probe.get("has_audio") else 999.0
            last_phase = str(scenes[-1].get("phase") or scenes[-1].get("title") or "").lower() if scenes else ""
            has_ending = any(k in last_phase for k in ("end", "outro", "closing", "conclusion", "resolution", "next step"))
            min_ok = True if not min_req else (actual_dur + 0.5 >= float(min_req))
            qa_defects = []
            if not probe.get("has_video"):
                qa_defects.append("Missing video stream.")
            if not probe.get("has_audio"):
                qa_defects.append("Missing audio stream.")
            elif av_delta > 1.5:
                qa_defects.append(f"Audio/video stream mismatch: video {video_dur:.2f}s vs audio {audio_dur:.2f}s.")
            if blacks:
                qa_defects.append(f"Detected {len(blacks)} black frame segment(s).")
            if silences:
                qa_defects.append(f"Detected {len(silences)} long silence segment(s).")
            if not min_ok:
                qa_defects.append(f"Actual duration ({actual_dur:.1f}s) is below minimum ({min_req}s).")
            if not has_ending:
                qa_defects.append("Storyboard lacks a complete ending/outro scene.")
            qa = {
                "passed": bool(probe.get("ok")) and len(qa_defects) == 0,
                "actual_duration_sec": actual_dur,
                "video_duration_sec": video_dur,
                "audio_duration_sec": audio_dur,
                "av_sync_delta_sec": round(av_delta, 3) if probe.get("has_audio") else None,
                "expected_duration_sec": float(manifest["duration_sec"]),
                "av_sync_ok": probe.get("has_audio", False) and av_delta <= 1.5,
                "min_duration_satisfied": min_ok,
                "complete_ending": has_ending,
                "scenes_count": len(scenes),
                "black_segments": blacks,
                "silence_segments": silences,
                "defects": qa_defects,
            }
            manifest["ffprobe"] = probe
            manifest["qa"] = qa
            manifest["progress_pct"] = 100
            manifest["eta_sec"] = 0.0
            manifest["elapsed_sec"] = round(time.perf_counter() - t_start, 1)
            if probe.get("ok") and qa["passed"]:
                manifest["status"] = "completed"
            elif probe.get("ok"):
                manifest["status"] = "qa_failed"
                manifest["error"] = "; ".join(qa_defects)
            else:
                manifest["status"] = "failed"
                manifest["error"] = probe.get("error", "FFprobe verification failed.")
            self.save_manifest(job_dir, manifest)
            return manifest
        except Exception as exc:
            manifest["status"] = "failed"
            manifest["error"] = f"Final encode failed: {str(exc)[:400]}"
            self.save_manifest(job_dir, manifest)
            return manifest

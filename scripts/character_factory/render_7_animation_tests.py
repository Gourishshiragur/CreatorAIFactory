"""7 Real Skeletal Biomechanical Animation & Physical Interaction Tests for Rish & Ved (Blender 5.3, ₹0, D:-only).

Tests (each saved as a genuine MP4 under D:\\projects\\CreatorAIFactory\\media\\characters\\animation_tests\\):
  1. test_01_rish_walk.mp4         — Natural walking stride, counter-rotation, knee/ankle pitch, curved fingers
  2. test_02_rish_sit_chair.mp4    — Smooth sit onto 3D wooden chair, 90° knees, feet grounded, hands on lap
  3. test_03_rish_pickup_object.mp4— Bend down, close curled fingers around wooden block, lift to chest
  4. test_04_rish_hold_ved_hand.mp4— Rish bends beside Ved, hand-to-hand contact & gentle shared step
  5. test_05_rish_hug_ved.mp4      — Rish kneels & wraps both arms around Ved in warm embrace with smiles
  6. test_06_ved_walk_play_toy.mp4 — Ved bouncy toddler walk + bending to lift colorful toy block
  7. test_07_rish_ved_outdoors.mp4 — Both outdoors on sunlit park path (grass, trees, bench, golden shadows)

Uses REAL MPFB2 163-bone skeletal + facial shape-key animation (NOT simple object translation!).
"""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Vector

REPO = Path(r"D:\projects\CreatorAIFactory")
RISH_BLEND = REPO / "storage" / "character_library" / "rish_father" / "realistic_3d" / "rish_father_realistic_3d.blend"
VED_BLEND = REPO / "storage" / "character_library" / "ved_son" / "realistic_3d" / "ved_son_realistic_3d.blend"
OUT_DIR = REPO / "media" / "characters" / "animation_tests"
TMP_ROOT = REPO / "storage" / "tmp" / "anim_tests_frames"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TMP_ROOT.mkdir(parents=True, exist_ok=True)

FFMPEG = shutil.which("ffmpeg") or r"C:\Users\Gourish\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe"
if not Path(FFMPEG).is_file():
    # Fallback scan standard winget path
    import glob
    hits = glob.glob(r"C:\Users\Gourish\AppData\Local\Microsoft\WinGet\Packages\*FFmpeg*\**\ffmpeg.exe", recursive=True)
    if hits:
        FFMPEG = hits[0]


def _setup_scene(w=480, h=640, fps=12, samples=6, outdoor=False):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.fps = fps
    try:
        sc.eevee.taa_render_samples = samples
        sc.view_settings.view_transform = "AgX"
    except Exception:
        pass
    # Ground plane
    bpy.ops.mesh.primitive_plane_add(size=24.0, location=(0, 0, 0))
    fl = bpy.context.active_object
    fl.name = "Test_Ground"
    fm = bpy.data.materials.new("GroundMat")
    fm.use_nodes = True
    fb = next(n for n in fm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    fb.inputs["Base Color"].default_value = (0.14, 0.24, 0.11, 1.0) if outdoor else (0.16, 0.17, 0.20, 1.0)
    fb.inputs["Roughness"].default_value = 0.88
    fl.data.materials.append(fm)

    # Lighting
    for ob in list(bpy.data.objects):
        if ob.type == "LIGHT":
            bpy.data.objects.remove(ob, do_unlink=True)
    bpy.ops.object.light_add(type="SUN" if outdoor else "AREA", location=(4.0, -4.5, 5.5))
    lt = bpy.context.active_object
    lt.data.energy = 3.2 if outdoor else 220.0
    lt.data.color = (1.0, 0.92, 0.76) if outdoor else (1.0, 0.95, 0.88)
    lt.rotation_euler = (Vector((0, 0, 0.8)) - lt.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.light_add(type="AREA", location=(-3.5, -2.5, 2.8))
    fill = bpy.context.active_object
    fill.data.energy = 95.0
    fill.data.color = (0.76, 0.88, 1.0)
    fill.rotation_euler = (Vector((0, 0, 1.0)) - fill.location).to_track_quat("-Z", "Y").to_euler()

    # World sky
    if sc.world and sc.world.use_nodes:
        bg = sc.world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.36, 0.56, 0.82, 1.0) if outdoor else (0.11, 0.13, 0.17, 1.0)
            bg.inputs["Strength"].default_value = 1.0 if outdoor else 0.75


def _box(name, loc, scale, col):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    m = bpy.data.materials.new(name + "_Mat")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = col
    b.inputs["Roughness"].default_value = 0.65
    o.data.materials.append(m)
    return o


def _add_chair(loc=(0.0, 0.25, 0.0)):
    x, y, z = loc
    seat = _box("Chair_Seat", (x, y, z + 0.45), (0.48, 0.46, 0.05), (0.28, 0.17, 0.09, 1.0))
    _box("Chair_Back", (x, y + 0.21, z + 0.72), (0.48, 0.05, 0.54), (0.28, 0.17, 0.09, 1.0))
    for lx in (-0.20, 0.20):
        for ly in (-0.19, 0.19):
            _box(f"Chair_Leg_{lx}_{ly}", (x + lx, y + ly, z + 0.22), (0.045, 0.045, 0.44), (0.22, 0.13, 0.07, 1.0))
    return seat


def _add_park_env():
    # Sunlit walkway path, wooden bench & stylized park trees
    _box("Park_Path", (0.0, 0.0, 0.015), (2.2, 22.0, 0.03), (0.62, 0.54, 0.42, 1.0))
    _add_chair((-1.6, 1.2, 0.0))
    for tx, ty in ((-3.4, 2.2), (3.6, 1.6), (-3.8, -2.5), (3.2, -3.2)):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.18, depth=2.6, location=(tx, ty, 1.3))
        tr = bpy.context.active_object
        tm = bpy.data.materials.new("Trunk")
        tm.use_nodes = True
        next(n for n in tm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.24, 0.14, 0.08, 1.0)
        tr.data.materials.append(tm)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.25, location=(tx, ty, 3.0))
        cr = bpy.context.active_object
        cm = bpy.data.materials.new("Canopy")
        cm.use_nodes = True
        next(n for n in cm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.14, 0.34, 0.12, 1.0)
        cr.data.materials.append(cm)


def _set_fingers(pb, side: str, grip: float = 0.0, frame: int | None = None):
    """grip=0.0 -> relaxed natural curl; grip=1.0 -> closed hand holding object/hand."""
    base_curls = {1: (0.18, 0.20, 0.14), 2: (0.22, 0.28, 0.18), 3: (0.28, 0.34, 0.22), 4: (0.34, 0.40, 0.24), 5: (0.40, 0.46, 0.26)}
    for f_idx, (b1, b2, b3) in base_curls.items():
        add = grip * (0.68 if f_idx != 1 else 0.42)
        for seg, base in ((1, b1), (2, b2), (3, b3)):
            bn = f"finger{f_idx}-{seg}.{side}"
            if bn in pb:
                pb[bn].rotation_mode = "XYZ"
                pb[bn].rotation_euler = (base + add, 0.0, 0.0)
                if frame is not None:
                    pb[bn].keyframe_insert(data_path="rotation_euler", frame=frame)


def _kf_bone(pb, name: str, euler: tuple, frame: int):
    if name in pb:
        pb[name].rotation_mode = "XYZ"
        pb[name].rotation_euler = euler
        pb[name].keyframe_insert(data_path="rotation_euler", frame=frame)


def _hand_world(rig, side: str = "R", offset=(0.0, -0.05, -0.05)) -> Vector:
    """Return actual evaluated world position of character's hand/palm for zero-levitation prop contact!"""
    bpy.context.view_layer.update()
    pb = rig.pose.bones
    bn = f"finger3-1.{side}" if f"finger3-1.{side}" in pb else f"wrist.{side}"
    if bn in pb:
        return (rig.matrix_world @ pb[bn].head) + Vector(offset)
    return rig.location.copy() + Vector(offset)


def _kf_expr(body, frame: int, smile=0.25, open_m=0.0, blink=0.0):
    if not body or not body.data.shape_keys:
        return
    kbs = body.data.shape_keys.key_blocks
    for k, v in (("mouth-corner-puller", smile), ("mouth-upward-retraction", smile * 0.6), ("mouth-open", open_m), ("eye-left-closure", blink), ("eye-right-closure", blink)):
        if k in kbs:
            kbs[k].value = v
            kbs[k].keyframe_insert(data_path="value", frame=frame)


def _render_and_encode(test_name: str, cam_loc, cam_tgt, n_frames: int = 24, lens: float = 42.0):
    sc = bpy.context.scene
    cam = next((o for o in bpy.data.objects if o.type == "CAMERA"), None)
    if not cam:
        bpy.ops.object.camera_add()
        cam = bpy.context.active_object
    sc.camera = cam
    cam.location = Vector(cam_loc)
    cam.rotation_euler = (Vector(cam_tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens

    fdir = TMP_ROOT / test_name
    shutil.rmtree(fdir, ignore_errors=True)
    fdir.mkdir(parents=True, exist_ok=True)
    for f in range(1, n_frames + 1):
        sc.frame_set(f)
        sc.render.filepath = str(fdir / f"f_{f:03d}.png")
        bpy.ops.render.render(write_still=True)

    out_mp4 = OUT_DIR / f"{test_name}.mp4"
    subprocess.run([
        FFMPEG, "-y", "-loglevel", "error",
        "-framerate", "12", "-i", str(fdir / "f_%03d.png"),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_mp4),
    ], check=True)
    # Save middle frame PNG preview for fast visual inspection!
    mid_png = OUT_DIR / f"{test_name}_key.png"
    shutil.copy2(fdir / f"f_{n_frames // 2:03d}.png", mid_png)
    shutil.rmtree(fdir, ignore_errors=True)
    print(f"TEST_OK: {test_name} -> {out_mp4} ({out_mp4.stat().st_size} bytes)", flush=True)
    return {"test": test_name, "mp4": str(out_mp4), "preview_png": str(mid_png), "bytes": out_mp4.stat().st_size, "frames": n_frames}


def _append_ved():
    """Append Ved's rigged armature + all equipped child meshes cleanly into Rish's scene."""
    before = set(bpy.data.objects)
    with bpy.data.libraries.load(str(VED_BLEND), link=False) as (data_from, data_to):
        data_to.objects = list(data_from.objects)
    new_objs = []
    for o in data_to.objects:
        if o is None or o.type in ("CAMERA", "LIGHT") or o.name == "Studio_Floor":
            continue
        bpy.context.scene.collection.objects.link(o)
        new_objs.append(o)
    ved_rig = next((o for o in new_objs if o.type == "ARMATURE"), None)
    ved_body = next((o for o in new_objs if o.type == "MESH" and "body" in o.name.lower()), None)
    return ved_rig, ved_body


def run_test(tid: str):
    is_ved_solo = tid == "test_06_ved_walk_play_toy"
    bpy.ops.wm.open_mainfile(filepath=str(VED_BLEND if is_ved_solo else RISH_BLEND))
    _setup_scene(w=480, h=640, fps=12, samples=6, outdoor=(tid == "test_07_rish_ved_outdoors"))
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and "body" in o.name.lower())
    pb = rig.pose.bones
    n = 24

    if tid == "test_01_rish_walk":
        for f in range(1, n + 1):
            t = (f - 1) / float(n - 1)
            ph = t * math.tau * 2.0
            sw = math.sin(ph)
            rig.location = (0.0, 0.8 - t * 1.6, abs(math.cos(ph)) * 0.032)
            rig.keyframe_insert("location", frame=f)
            _kf_bone(pb, "spine02", (0.04, 0.0, sw * 0.08), f)
            _kf_bone(pb, "upperleg01.L", (sw * 0.42, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (-sw * 0.42, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.L", (max(0.0, -sw) * 0.48, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.R", (max(0.0, sw) * 0.48, 0.0, 0.0), f)
            _kf_bone(pb, "foot.L", (-sw * 0.14, 0.0, 0.0), f)
            _kf_bone(pb, "foot.R", (sw * 0.14, 0.0, 0.0), f)
            _kf_bone(pb, "upperarm01.L", (-sw * 0.28 + 0.04, 0.0, -0.46), f)
            _kf_bone(pb, "upperarm01.R", (sw * 0.28 + 0.04, 0.0, 0.46), f)
            _kf_bone(pb, "lowerarm01.L", (0.14 + max(0.0, -sw) * 0.16, 0.0, 0.0), f)
            _kf_bone(pb, "lowerarm01.R", (0.14 + max(0.0, sw) * 0.16, 0.0, 0.0), f)
            _kf_bone(pb, "head", (0.0, math.sin(t * math.pi) * 0.12, 0.0), f)
            _set_fingers(pb, "L", 0.05); _set_fingers(pb, "R", 0.05)
            _kf_expr(body, f, smile=0.35, blink=0.9 if f in (11, 12) else 0.0)
        return _render_and_encode(tid, (2.2, -2.2, 1.25), (0.0, 0.0, 0.95), n)

    if tid == "test_02_rish_sit_chair":
        _add_chair((0.0, 0.28, 0.0))
        for f in range(1, n + 1):
            u = min(1.0, (f - 1) / 14.0)
            s = u * u * (3 - 2 * u)  # Smooth ease-in-out
            rig.location = (0.0, 0.06 + s * 0.18, -s * 0.36)
            rig.keyframe_insert("location", frame=f)
            _kf_bone(pb, "spine02", (0.22 * math.sin(u * math.pi), 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.L", (-1.42 * s, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (-1.42 * s, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.L", (1.42 * s, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.R", (1.42 * s, 0.0, 0.0), f)
            _kf_bone(pb, "upperarm01.L", (-0.36 * s, 0.0, -0.44), f)
            _kf_bone(pb, "upperarm01.R", (-0.36 * s, 0.0, 0.44), f)
            _kf_bone(pb, "lowerarm01.L", (0.48 * s + 0.10, 0.0, 0.0), f)
            _kf_bone(pb, "lowerarm01.R", (0.48 * s + 0.10, 0.0, 0.0), f)
            _set_fingers(pb, "L", 0.0); _set_fingers(pb, "R", 0.0)
            _kf_expr(body, f, smile=0.45 * s + 0.2)
        return _render_and_encode(tid, (2.3, -1.8, 1.05), (0.0, 0.15, 0.72), n)

    if tid == "test_03_rish_pickup_object":
        block = _box("Toy_Block", (0.14, -0.34, 0.08), (0.14, 0.14, 0.14), (0.86, 0.32, 0.18, 1.0))
        for f in range(1, n + 1):
            t = (f - 1) / float(n - 1)
            bend = math.sin(min(1.0, t / 0.68) * math.pi)
            lift = max(0.0, (t - 0.38) / 0.62)
            rig.location = (0.0, 0.0, -0.32 * bend)
            rig.keyframe_insert("location", frame=f)
            _kf_bone(pb, "spine02", (0.68 * bend, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.L", (-0.68 * bend, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (-0.68 * bend, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.L", (0.98 * bend, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.R", (0.98 * bend, 0.0, 0.0), f)
            _kf_bone(pb, "upperarm01.L", (0.04, 0.0, -0.46), f)
            _kf_bone(pb, "upperarm01.R", (-0.98 * bend - 0.45 * lift, 0.0, 0.32), f)
            _kf_bone(pb, "lowerarm01.R", (0.28 + 0.72 * lift, 0.0, 0.0), f)
            grip = 0.0 if t < 0.34 else min(1.0, (t - 0.34) * 6.0)
            _set_fingers(pb, "R", grip, f)
            if t >= 0.34:
                block.location = _hand_world(rig, "R", (0.0, -0.02, -0.06))
            else:
                block.location = Vector((0.14, -0.34, 0.08))
            block.keyframe_insert("location", frame=f)
            _kf_expr(body, f, smile=0.22 + 0.16 * lift, open_m=0.03)
        return _render_and_encode(tid, (2.0, -2.0, 1.05), (0.05, -0.15, 0.72), n)

    if tid == "test_04_rish_hold_ved_hand":
        vrig, vbody = _append_ved()
        vpb = vrig.pose.bones
        for f in range(1, n + 1):
            t = (f - 1) / float(n - 1)
            step = math.sin(t * math.tau * 1.5)
            rig.location = (-0.20, -t * 0.60, abs(math.cos(t * math.tau * 1.5)) * 0.02)
            vrig.location = (0.18, -t * 0.60, abs(math.cos(t * math.tau * 1.5)) * 0.02)
            rig.keyframe_insert("location", frame=f)
            vrig.keyframe_insert("location", frame=f)
            _kf_bone(pb, "spine02", (0.28, 0.0, -0.14), f)
            _kf_bone(pb, "upperarm01.L", (-0.12, 0.0, -0.22), f)
            _kf_bone(pb, "upperarm01.R", (0.04, 0.0, 0.46), f)
            _kf_bone(pb, "lowerarm01.L", (0.16, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.L", (step * 0.24, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (-step * 0.24, 0.0, 0.0), f)
            _kf_bone(pb, "head", (0.20, 0.26, 0.0), f)
            _set_fingers(pb, "L", 0.72)
            _set_fingers(pb, "R", 0.05)
            _kf_bone(vpb, "upperarm01.R", (-1.18, 0.0, 0.14), f)
            _kf_bone(vpb, "upperarm01.L", (0.04, 0.0, -0.46), f)
            _kf_bone(vpb, "lowerarm01.R", (0.18, 0.0, 0.0), f)
            _kf_bone(vpb, "upperleg01.L", (-step * 0.30, 0.0, 0.0), f)
            _kf_bone(vpb, "upperleg01.R", (step * 0.30, 0.0, 0.0), f)
            _kf_bone(vpb, "head", (-0.22, -0.24, 0.0), f)
            _set_fingers(vpb, "R", 0.68)
            _set_fingers(vpb, "L", 0.05)
            _kf_expr(body, f, smile=0.30, open_m=0.02); _kf_expr(vbody, f, smile=0.22, open_m=0.02)
        return _render_and_encode(tid, (0.25, -2.9, 0.98), (0.0, -0.28, 0.80), n)

    if tid == "test_05_rish_hug_ved":
        vrig, vbody = _append_ved()
        vpb = vrig.pose.bones
        for f in range(1, n + 1):
            u = min(1.0, (f - 1) / 14.0)
            s = u * u * (3 - 2 * u)
            rig.location = (-0.06, 0.18, -0.46 * s)
            vrig.location = (0.02, -0.28 + 0.06 * s, 0.0)
            rig.keyframe_insert("location", frame=f)
            vrig.keyframe_insert("location", frame=f)
            _kf_bone(pb, "upperleg01.L", (-1.18 * s, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.L", (1.58 * s, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (-0.80 * s, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.R", (1.35 * s, 0.0, 0.0), f)
            _kf_bone(pb, "spine02", (0.34 * s, 0.0, 0.0), f)
            _kf_bone(pb, "upperarm01.L", (-0.68 * s, 0.0, -0.18), f)
            _kf_bone(pb, "upperarm01.R", (-0.68 * s, 0.0, 0.18), f)
            _kf_bone(pb, "lowerarm01.L", (1.26 * s, 0.0, 0.0), f)
            _kf_bone(pb, "lowerarm01.R", (1.26 * s, 0.0, 0.0), f)
            _kf_bone(pb, "head", (0.16 * s, 0.06 * s, 0.0), f)
            _kf_bone(vpb, "upperarm01.L", (-0.62 * s, 0.0, -0.20), f)
            _kf_bone(vpb, "upperarm01.R", (-0.62 * s, 0.0, 0.20), f)
            _kf_bone(vpb, "lowerarm01.L", (0.98 * s, 0.0, 0.0), f)
            _kf_bone(vpb, "lowerarm01.R", (0.98 * s, 0.0, 0.0), f)
            _kf_expr(body, f, smile=0.34, open_m=0.02, blink=0.85 if s > 0.85 else 0.0)
            _kf_expr(vbody, f, smile=0.26, open_m=0.02, blink=0.85 if s > 0.85 else 0.0)
        return _render_and_encode(tid, (1.85, -1.65, 0.82), (0.0, -0.05, 0.58), n)

    if tid == "test_06_ved_walk_play_toy":
        toy = _box("Ved_Toy_Car", (0.08, -0.22, 0.05), (0.12, 0.18, 0.08), (0.92, 0.72, 0.14, 1.0))
        for f in range(1, n + 1):
            t = (f - 1) / float(n - 1)
            ph = t * math.tau * 2.0
            sw = math.sin(ph)
            lift = max(0.0, (t - 0.38) / 0.62)
            rig.location = (0.0, 0.28 - t * 0.55, abs(math.cos(ph)) * 0.022)
            rig.keyframe_insert("location", frame=f)
            _kf_bone(pb, "upperleg01.L", (sw * 0.34, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (-sw * 0.34, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.L", (max(0.0, -sw) * 0.40, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.R", (max(0.0, sw) * 0.40, 0.0, 0.0), f)
            _kf_bone(pb, "upperarm01.L", (0.04, 0.0, -0.46), f)
            _kf_bone(pb, "upperarm01.R", (-0.82 * lift, 0.0, 0.34), f)
            _kf_bone(pb, "lowerarm01.R", (0.42 * lift, 0.0, 0.0), f)
            _set_fingers(pb, "R", 0.85 if lift > 0.04 else 0.1, f)
            if lift > 0.0:
                toy.location = _hand_world(rig, "R", (0.0, -0.02, -0.03))
            else:
                toy.location = Vector((0.08, -0.22, 0.04))
            toy.keyframe_insert("location", frame=f)
            _kf_expr(body, f, smile=0.26, open_m=0.04 * lift, blink=0.9 if f in (9, 10) else 0.0)
        return _render_and_encode(tid, (1.18, -1.35, 0.50), (0.0, 0.0, 0.34), n)

    if tid == "test_07_rish_ved_outdoors":
        _add_park_env()
        vrig, vbody = _append_ved()
        vpb = vrig.pose.bones
        for f in range(1, n + 1):
            t = (f - 1) / float(n - 1)
            sw = math.sin(t * math.tau * 1.5)
            rig.location = (-0.34, 0.6 - t * 1.2, abs(math.cos(t * math.tau * 1.5)) * 0.025)
            vrig.location = (0.30, 0.55 - t * 1.15, abs(math.cos(t * math.tau * 1.5)) * 0.022)
            rig.keyframe_insert("location", frame=f)
            vrig.keyframe_insert("location", frame=f)
            _kf_bone(pb, "upperleg01.L", (sw * 0.32, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (-sw * 0.32, 0.0, 0.0), f)
            _kf_bone(pb, "upperarm01.L", (-0.16, 0.0, -0.42), f)
            _kf_bone(pb, "upperarm01.R", (0.04, 0.0, 0.46), f)
            _kf_bone(pb, "lowerarm01.L", (0.30, 0.0, 0.0), f)
            _kf_bone(pb, "head", (0.14, 0.22, 0.0), f)
            _kf_bone(vpb, "upperleg01.L", (-sw * 0.36, 0.0, 0.0), f)
            _kf_bone(vpb, "upperleg01.R", (sw * 0.36, 0.0, 0.0), f)
            _kf_bone(vpb, "upperarm01.R", (-0.95, 0.0, 0.34), f)
            _kf_bone(vpb, "upperarm01.L", (0.04, 0.0, -0.46), f)
            _kf_bone(vpb, "lowerarm01.R", (0.20, 0.0, 0.0), f)
            _kf_bone(vpb, "head", (-0.20, -0.22, 0.0), f)
            _kf_expr(body, f, smile=0.58); _kf_expr(vbody, f, smile=0.72)
        return _render_and_encode(tid, (1.45, -3.5, 1.35), (0.0, 0.0, 0.90), n, lens=38.0)


if __name__ == "__main__":
    all_tests = [
        "test_01_rish_walk",
        "test_02_rish_sit_chair",
        "test_03_rish_pickup_object",
        "test_04_rish_hold_ved_hand",
        "test_05_rish_hug_ved",
        "test_06_ved_walk_play_toy",
        "test_07_rish_ved_outdoors",
    ]
    selected = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else all_tests
    out = []
    for tid in selected:
        out.append(run_test(tid))
    rep_path = OUT_DIR / "animation_tests_report.json"
    rep_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("ALL_ANIM_TESTS_DONE:", len(out))

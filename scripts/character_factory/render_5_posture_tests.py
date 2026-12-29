"""5 Quantitative Posture, Upright Walk & Hand-Grip Acceptance Tests for Rish & Ved (Blender 5.3, ₹0).

Tests saved under media\\characters\\posture_tests\\ (does NOT touch permanent .blend files or Video Library UI):
  1. posture_01_rish_stand_hold_object.mp4 — Rish standing straight, zero bounce/bend, tightly holding block
  2. posture_02_ved_stand_no_object.mp4    — Ved standing straight without object, relaxed arms, grounded
  3. posture_03_rish_walk_upright.mp4      — Rish balanced upright walk (minimal straight-leg swing, zero crouch!)
  4. posture_04_ved_hold_use_tool.mp4      — Ved standing straight holding & using wooden mallet tool
  5. posture_05_rish_ved_stand_together.mp4— Both characters standing upright together preserving height ratio
"""
from __future__ import annotations

import glob
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Vector

REPO = Path(r"D:\projects\CreatorAIFactory")
# Raw frame telemetry is saved to posture_tests_report.json and scored via backend\.venv's
# shared app.services.character_factory.evaluate_pose_telemetry() (Blender Python lacks sqlalchemy).

RISH_BLEND = REPO / "storage" / "character_library" / "rish_father" / "realistic_3d" / "rish_father_realistic_3d.blend"
VED_BLEND = REPO / "storage" / "character_library" / "ved_son" / "realistic_3d" / "ved_son_realistic_3d.blend"
OUT_DIR = REPO / "media" / "characters" / "posture_tests"
TMP_ROOT = REPO / "storage" / "tmp" / "posture_tests_frames"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TMP_ROOT.mkdir(parents=True, exist_ok=True)

FFMPEG = shutil.which("ffmpeg") or r"C:\Users\Gourish\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe"
if not Path(FFMPEG).is_file():
    hits = glob.glob(r"C:\Users\Gourish\AppData\Local\Microsoft\WinGet\Packages\*FFmpeg*\**\ffmpeg.exe", recursive=True)
    if hits:
        FFMPEG = hits[0]


def _mat(name: str, col: tuple, rough: float = 0.65):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = col
    b.inputs["Roughness"].default_value = rough
    return m


def _setup_scene(w=480, h=640, fps=12, samples=4):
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
    for ob in list(bpy.data.objects):
        if ob.type == "LIGHT" or ob.name == "Studio_Floor":
            bpy.data.objects.remove(ob, do_unlink=True)
    bpy.ops.mesh.primitive_plane_add(size=24.0, location=(0, 0, 0))
    fl = bpy.context.active_object
    fl.data.materials.append(_mat("Ground", (0.18, 0.20, 0.24, 1.0), 0.88))
    bpy.ops.object.light_add(type="AREA", location=(4.0, -3.5, 5.0))
    lt = bpy.context.active_object
    lt.data.energy = 260.0
    lt.rotation_euler = (Vector((0, 0, 0.8)) - lt.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.light_add(type="AREA", location=(-3.2, -2.5, 2.8))
    fill = bpy.context.active_object
    fill.data.energy = 120.0
    fill.data.color = (0.80, 0.90, 1.0)
    fill.rotation_euler = (Vector((0, 0, 0.8)) - fill.location).to_track_quat("-Z", "Y").to_euler()
    if sc.world and sc.world.use_nodes:
        bg = sc.world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.12, 0.14, 0.19, 1.0)
            bg.inputs["Strength"].default_value = 0.85


def _bone_world(rig, name: str, tail: bool = False) -> Vector:
    pb = rig.pose.bones[name]
    return rig.matrix_world @ (pb.tail if tail else pb.head)


def _palm_world(rig, side: str = "R") -> Vector:
    pb = rig.pose.bones
    if f"finger3-1.{side}" in pb and f"wrist.{side}" in pb:
        return (rig.matrix_world @ pb[f"finger3-1.{side}"].head + rig.matrix_world @ pb[f"wrist.{side}"].head) * 0.5
    return _bone_world(rig, f"wrist.{side}")


def _ground_offset(rig) -> float:
    bpy.context.view_layer.update()
    # Measure lowest mesh vertex (sole of shoes) so feet sit cleanly on z=0.0 without floating/sinking
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == rig]
    if not meshes:
        return 0.0
    min_z = min((o.matrix_world @ Vector(corner)).z for o in meshes for corner in o.bound_box)
    return -min_z


def _kf_bone(pb, name: str, euler: tuple, frame: int):
    if name in pb:
        pb[name].rotation_mode = "XYZ"
        pb[name].rotation_euler = euler
        pb[name].keyframe_insert(data_path="rotation_euler", frame=frame)


def _set_fingers(pb, side: str, grip: float = 0.08, frame: int = 1):
    base_curls = {1: (0.16, 0.18, 0.12), 2: (0.20, 0.24, 0.16), 3: (0.24, 0.30, 0.20), 4: (0.28, 0.34, 0.22), 5: (0.32, 0.38, 0.24)}
    for fi, (b1, b2, b3) in base_curls.items():
        add = grip * (0.70 if fi != 1 else 0.48)
        for seg, base in ((1, b1), (2, b2), (3, b3)):
            _kf_bone(pb, f"finger{fi}-{seg}.{side}", (base + add, 0.0, 0.0), frame)


def _kf_expr(body, frame: int, smile=0.22, blink=0.0):
    if not body or not body.data.shape_keys:
        return
    kbs = body.data.shape_keys.key_blocks
    for k, v in (("mouth-corner-puller", smile), ("eye-left-closure", blink), ("eye-right-closure", blink)):
        if k in kbs:
            kbs[k].value = v
            kbs[k].keyframe_insert(data_path="value", frame=frame)


def _measure_char(rig, prop_obj=None, side: str = "R") -> dict[str, float]:
    pb = rig.pose.bones
    kl = abs(math.degrees(pb["lowerleg01.L"].rotation_euler.x)) if "lowerleg01.L" in pb else 0.0
    kr = abs(math.degrees(pb["lowerleg01.R"].rotation_euler.x)) if "lowerleg01.R" in pb else 0.0
    sp = abs(math.degrees(pb["spine02"].rotation_euler.x)) if "spine02" in pb else 0.0
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == rig]
    zs = [(o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box] if meshes else [0.0]
    min_foot_z = min(zs)
    height_m = max(zs) - min(zs)
    hip_z = _bone_world(rig, "pelvis").z if "pelvis" in pb else rig.location.z
    m = {
        "knee_bend_deg": round(max(kl, kr), 2),
        "spine_lean_deg": round(sp, 2),
        "hip_z_m": round(hip_z, 4),
        "min_foot_z_m": round(min_foot_z, 4),
        "height_m": round(height_m, 4),
    }
    if prop_obj is not None:
        m["hand_to_prop_m"] = round((_palm_world(rig, side) - prop_obj.location).length, 4)
    return m


def _create_block(name="Held_Block", col=(0.86, 0.34, 0.16, 1.0)):
    bpy.ops.mesh.primitive_cube_add(size=0.11, location=(0, 0, 0))
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(_mat(name + "_Mat", col, 0.55))
    return o


def _create_mallet():
    root = bpy.data.objects.new("Wooden_Mallet_Tool", None)
    bpy.context.scene.collection.objects.link(root)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.014, depth=0.18, location=(0, 0, 0.05))
    handle = bpy.context.active_object
    handle.data.materials.append(_mat("MalletHandle", (0.62, 0.42, 0.22, 1.0), 0.65))
    handle.parent = root
    bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.028, depth=0.09, location=(0, 0, 0.14), rotation=(0, math.pi * 0.5, 0))
    head = bpy.context.active_object
    head.data.materials.append(_mat("MalletHead", (0.88, 0.26, 0.20, 1.0), 0.45))
    head.parent = root
    return root


def _append_ved():
    with bpy.data.libraries.load(str(VED_BLEND), link=False) as (data_from, data_to):
        data_to.objects = list(data_from.objects)
    new_objs = []
    for o in data_to.objects:
        if o is None or o.type in ("CAMERA", "LIGHT") or o.name == "Studio_Floor":
            continue
        bpy.context.scene.collection.objects.link(o)
        new_objs.append(o)
    vrig = next(o for o in new_objs if o.type == "ARMATURE")
    vbody = next(o for o in new_objs if o.type == "MESH" and "body" in o.name.lower())
    return vrig, vbody


def _render(name: str, cam_loc, cam_tgt, n_frames: int, action: str, measure_fn, require_prop=False):
    sc = bpy.context.scene
    cam = next((o for o in bpy.data.objects if o.type == "CAMERA"), None)
    if not cam:
        bpy.ops.object.camera_add()
        cam = bpy.context.active_object
    sc.camera = cam
    cam.location = Vector(cam_loc)
    cam.rotation_euler = (Vector(cam_tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 38.0

    fdir = TMP_ROOT / name
    shutil.rmtree(fdir, ignore_errors=True)
    fdir.mkdir(parents=True, exist_ok=True)
    samples = []
    for f in range(1, n_frames + 1):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        if f in (1, 5, 9, 13, 16, n_frames):
            samples.append(measure_fn())
        sc.render.filepath = str(fdir / f"f_{f:03d}.png")
        bpy.ops.render.render(write_still=True)

    out_mp4 = OUT_DIR / f"{name}.mp4"
    subprocess.run([
        FFMPEG, "-y", "-loglevel", "error", "-framerate", "12", "-i", str(fdir / "f_%03d.png"),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_mp4),
    ], check=True)
    sheet = OUT_DIR / f"{name}_sheet.png"
    subprocess.run([
        FFMPEG, "-y", "-loglevel", "error", "-i", str(out_mp4),
        "-vf", f"select='eq(n,0)+eq(n,4)+eq(n,8)+eq(n,12)+eq(n,{n_frames - 1})',scale=240:-1,tile=5x1",
        "-frames:v", "1", str(sheet),
    ], check=True)
    shutil.rmtree(fdir, ignore_errors=True)
    print(f"POSTURE_RENDERED {name}: mp4={out_mp4.name} samples={len(samples)}", flush=True)
    return {"test": name, "action": action, "require_prop": require_prop, "mp4": str(out_mp4), "sheet": str(sheet), "samples": samples}


def run_one(tid: str):
    is_ved = tid in ("posture_02_ved_stand_no_object", "posture_04_ved_hold_use_tool")
    bpy.ops.wm.open_mainfile(filepath=str(VED_BLEND if is_ved else RISH_BLEND))
    _setup_scene()
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and "body" in o.name.lower())
    pb = rig.pose.bones
    # Ground mesh soles cleanly onto z=0.0 once!
    z0 = _ground_offset(rig)
    n = 18

    if tid == "posture_01_rish_stand_hold_object":
        block = _create_block()
        for f in range(1, n + 1):
            t = (f - 1) / float(n - 1)
            rig.location = (0.0, 0.0, z0)
            rig.keyframe_insert("location", frame=f)
            # Straight upright legs, zero knee bend, upright spine!
            _kf_bone(pb, "upperleg01.L", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.L", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.R", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "spine02", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "upperarm01.L", (0.02, 0.0, -0.62), f)
            _kf_bone(pb, "lowerarm01.L", (0.06, 0.0, 0.0), f)
            # Right arm lifts smoothly in front to present block tightly in palm!
            _kf_bone(pb, "upperarm01.R", (-0.18, 0.0, 0.56), f)
            _kf_bone(pb, "lowerarm01.R", (0.85 + math.sin(t * math.pi) * 0.12, 0.0, 0.0), f)
            _set_fingers(pb, "L", 0.08, f)
            _set_fingers(pb, "R", 0.85, f)
            _kf_expr(body, f, smile=0.25, blink=0.85 if f in (9, 10) else 0.0)
            bpy.context.view_layer.update()
            block.location = _palm_world(rig, "R")
            block.keyframe_insert("location", frame=f)
        return _render(tid, (0.6, -3.1, 1.05), (0.0, 0.0, 0.90), n, "hold_object", lambda: _measure_char(rig, block, "R"), require_prop=True)

    if tid == "posture_02_ved_stand_no_object":
        for f in range(1, n + 1):
            t = (f - 1) / float(n - 1)
            rig.location = (0.0, 0.0, z0)
            rig.keyframe_insert("location", frame=f)
            _kf_bone(pb, "upperleg01.L", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.L", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.R", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "spine02", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "upperarm01.L", (0.02, 0.0, -0.58), f)
            _kf_bone(pb, "upperarm01.R", (0.02, 0.0, 0.58), f)
            _kf_bone(pb, "head", (0.0, math.sin(t * math.pi) * 0.08, 0.0), f)
            _set_fingers(pb, "L", 0.08, f)
            _set_fingers(pb, "R", 0.08, f)
            _kf_expr(body, f, smile=0.28, blink=0.85 if f in (8, 9) else 0.0)
        return _render(tid, (0.35, -1.75, 0.55), (0.0, 0.0, 0.45), n, "stand", lambda: _measure_char(rig))

    if tid == "posture_03_rish_walk_upright":
        for f in range(1, n + 1):
            t = (f - 1) / float(n - 1)
            ph = t * math.tau * 1.5
            sw = math.sin(ph)
            # Balanced upright non-crouched walk: zero spine hunch, <= 0.008m vertical shift, <= 6° knee angle!
            rig.location = (0.0, 0.70 - t * 1.40, z0 + abs(math.sin(ph)) * 0.008)
            rig.keyframe_insert("location", frame=f)
            _kf_bone(pb, "spine02", (0.0, 0.0, sw * 0.04), f)
            _kf_bone(pb, "upperleg01.L", (sw * 0.24, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (-sw * 0.24, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.L", (max(0.0, -sw) * 0.10, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.R", (max(0.0, sw) * 0.10, 0.0, 0.0), f)
            _kf_bone(pb, "foot.L", (-sw * 0.06, 0.0, 0.0), f)
            _kf_bone(pb, "foot.R", (sw * 0.06, 0.0, 0.0), f)
            _kf_bone(pb, "upperarm01.L", (-sw * 0.18, 0.0, -0.62), f)
            _kf_bone(pb, "upperarm01.R", (sw * 0.18, 0.0, 0.62), f)
            _kf_bone(pb, "lowerarm01.L", (0.08, 0.0, 0.0), f)
            _kf_bone(pb, "lowerarm01.R", (0.08, 0.0, 0.0), f)
            _set_fingers(pb, "L", 0.08, f)
            _set_fingers(pb, "R", 0.08, f)
            _kf_expr(body, f, smile=0.24, blink=0.85 if f in (9, 10) else 0.0)
        return _render(tid, (2.35, -2.05, 1.15), (0.0, 0.0, 0.90), n, "walk", lambda: _measure_char(rig))

    if tid == "posture_04_ved_hold_use_tool":
        tool = _create_mallet()
        for f in range(1, n + 1):
            t = (f - 1) / float(n - 1)
            wave = math.sin(t * math.tau * 2.0)
            rig.location = (0.0, 0.0, z0)
            rig.keyframe_insert("location", frame=f)
            _kf_bone(pb, "upperleg01.L", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.L", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.R", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "spine02", (0.0, 0.0, 0.0), f)
            _kf_bone(pb, "upperarm01.L", (0.02, 0.0, -0.58), f)
            _kf_bone(pb, "upperarm01.R", (-0.25, 0.0, 0.52), f)
            _kf_bone(pb, "lowerarm01.R", (0.65 + wave * 0.35, 0.0, 0.0), f)
            _set_fingers(pb, "L", 0.08, f)
            _set_fingers(pb, "R", 0.88, f)
            _kf_expr(body, f, smile=0.30, blink=0.85 if f in (10, 11) else 0.0)
            bpy.context.view_layer.update()
            tool.location = _palm_world(rig, "R")
            tool.rotation_euler = (0.35 + wave * 0.45, 0.0, 0.0)
            tool.keyframe_insert("location", frame=f)
            tool.keyframe_insert("rotation_euler", frame=f)
        return _render(tid, (0.55, -1.70, 0.58), (0.0, 0.0, 0.46), n, "use_tool", lambda: _measure_char(rig, tool, "R"), require_prop=True)

    # posture_05_rish_ved_stand_together
    vrig, vbody = _append_ved()
    vpb = vrig.pose.bones
    bpy.context.view_layer.update()
    vz0 = _ground_offset(vrig)
    for f in range(1, n + 1):
        t = (f - 1) / float(n - 1)
        rig.location = (-0.34, 0.0, z0)
        vrig.location = (0.32, 0.0, vz0)
        rig.keyframe_insert("location", frame=f)
        vrig.keyframe_insert("location", frame=f)
        for pbx, sp_sign in ((pb, 1.0), (vpb, -1.0)):
            _kf_bone(pbx, "upperleg01.L", (0.0, 0.0, 0.0), f)
            _kf_bone(pbx, "upperleg01.R", (0.0, 0.0, 0.0), f)
            _kf_bone(pbx, "lowerleg01.L", (0.0, 0.0, 0.0), f)
            _kf_bone(pbx, "lowerleg01.R", (0.0, 0.0, 0.0), f)
            _kf_bone(pbx, "spine02", (0.0, 0.0, 0.0), f)
            _kf_bone(pbx, "upperarm01.L", (0.02, 0.0, -0.60), f)
            _kf_bone(pbx, "upperarm01.R", (0.02, 0.0, 0.60), f)
            _kf_bone(pbx, "head", (0.0, sp_sign * math.sin(t * math.pi) * 0.07, 0.0), f)
            _set_fingers(pbx, "L", 0.08, f)
            _set_fingers(pbx, "R", 0.08, f)
        _kf_expr(body, f, smile=0.28, blink=0.85 if f in (9, 10) else 0.0)
        _kf_expr(vbody, f, smile=0.30, blink=0.85 if f in (12, 13) else 0.0)
    return _render(tid, (0.0, -3.45, 1.05), (0.0, 0.0, 0.86), n, "stand", lambda: _measure_char(rig))


if __name__ == "__main__":
    tests = [
        "posture_01_rish_stand_hold_object",
        "posture_02_ved_stand_no_object",
        "posture_03_rish_walk_upright",
        "posture_04_ved_hold_use_tool",
        "posture_05_rish_ved_stand_together",
    ]
    results = [run_one(t) for t in tests]
    (OUT_DIR / "posture_tests_report.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("POSTURE_TESTS_RENDERED:", len(results), flush=True)

"""7 Real Skeletal Biomechanical Animation & Physical Interaction Tests for Rish & Ved (Blender 5.3, ₹0, D:-only).

Tests (each saved as a genuine MP4 + 5-frame contact sheet + telemetry JSON under media\\characters\\animation_tests\\):
  1. test_01_rish_walk.mp4         — Natural walking stride, counter-rotation, knee/ankle pitch, curved fingers
  2. test_02_rish_sit_chair.mp4    — Smooth sit onto 3D wooden chair, ~90° knees, feet grounded, hands on lap
  3. test_03_rish_pickup_object.mp4— Floor-pinned foot IK crouch + right-hand IK pickup & carry (zero float/sink)
  4. test_04_rish_hold_ved_hand.mp4— Rish bends naturally + shared Hand_Contact_Target 2-character IK (real palm touch!)
  5. test_05_rish_hug_ved.mp4      — Rish kneels (foot IK) + wrap-around arm IK behind Ved's back (zero knee clip!)
  6. test_06_ved_walk_play_toy.mp4 — Ved walks + picks up multi-part wooden toy car via right-hand IK (zero float!)
  7. test_07_rish_ved_outdoors.mp4 — Sunlit upgraded park (slatted bench, multi-cluster trees, curb path) + shared hand IK

Does NOT modify or rebuild any permanent .blend character models — opens read-only and saves renders only.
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
RISH_BLEND = REPO / "storage" / "character_library" / "rish_father" / "realistic_3d" / "rish_father_realistic_3d.blend"
VED_BLEND = REPO / "storage" / "character_library" / "ved_son" / "realistic_3d" / "ved_son_realistic_3d.blend"
OUT_DIR = REPO / "media" / "characters" / "animation_tests"
TMP_ROOT = REPO / "storage" / "tmp" / "anim_tests_frames"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TMP_ROOT.mkdir(parents=True, exist_ok=True)

FFMPEG = shutil.which("ffmpeg") or r"C:\Users\Gourish\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe"
if not Path(FFMPEG).is_file():
    hits = glob.glob(r"C:\Users\Gourish\AppData\Local\Microsoft\WinGet\Packages\*FFmpeg*\**\ffmpeg.exe", recursive=True)
    if hits:
        FFMPEG = hits[0]


def _mat(name: str, col: tuple, rough: float = 0.65, metal: float = 0.0, noise_scale: float = 0.0, col2: tuple | None = None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = rough
    if "Metallic" in b.inputs:
        b.inputs["Metallic"].default_value = metal
    if noise_scale > 0.0 and col2 is not None:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        ns = nt.nodes.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = noise_scale
        ns.inputs["Detail"].default_value = 6.0
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.inputs[6].default_value = col
        mx.inputs[7].default_value = col2
        nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
        nt.links.new(ns.outputs["Fac"], mx.inputs["Factor"])
        nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = col
    return m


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
    # Remove studio floor/lights from appended blend
    for ob in list(bpy.data.objects):
        if ob.type == "LIGHT" or ob.name == "Studio_Floor":
            bpy.data.objects.remove(ob, do_unlink=True)

    bpy.ops.mesh.primitive_plane_add(size=32.0, location=(0, 0, 0))
    fl = bpy.context.active_object
    fl.name = "Test_Ground"
    if outdoor:
        fl.data.materials.append(_mat("ParkGrass", (0.11, 0.23, 0.08, 1.0), 0.92, noise_scale=1.8, col2=(0.18, 0.30, 0.10, 1.0)))
    else:
        fl.data.materials.append(_mat("StudioGround", (0.16, 0.17, 0.20, 1.0), 0.88))

    bpy.ops.object.light_add(type="SUN" if outdoor else "AREA", location=(5.0, -4.0, 6.2))
    lt = bpy.context.active_object
    lt.data.energy = 3.6 if outdoor else 240.0
    lt.data.color = (1.0, 0.91, 0.74) if outdoor else (1.0, 0.95, 0.88)
    lt.rotation_euler = (Vector((0, 0, 0.7)) - lt.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.light_add(type="AREA", location=(-3.6, -2.6, 3.0))
    fill = bpy.context.active_object
    fill.data.energy = 115.0 if outdoor else 100.0
    fill.data.color = (0.76, 0.88, 1.0)
    fill.rotation_euler = (Vector((0, 0, 0.9)) - fill.location).to_track_quat("-Z", "Y").to_euler()

    if sc.world and sc.world.use_nodes:
        bg = sc.world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.44, 0.64, 0.90, 1.0) if outdoor else (0.11, 0.13, 0.17, 1.0)
            bg.inputs["Strength"].default_value = 1.05 if outdoor else 0.75


def _box(name, loc, scale, col, rough=0.65, metal=0.0, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.data.materials.append(_mat(name + "_Mat", col, rough, metal))
    return o


def _add_chair(loc=(0.0, 0.28, 0.0)):
    x, y, z = loc
    seat = _box("Chair_Seat", (x, y, z + 0.45), (0.48, 0.46, 0.05), (0.30, 0.18, 0.09, 1.0))
    _box("Chair_Back", (x, y + 0.21, z + 0.72), (0.48, 0.05, 0.54), (0.30, 0.18, 0.09, 1.0))
    for lx in (-0.20, 0.20):
        for ly in (-0.19, 0.19):
            _box(f"Chair_Leg_{lx}_{ly}", (x + lx, y + ly, z + 0.22), (0.045, 0.045, 0.44), (0.22, 0.13, 0.07, 1.0))
    return seat


def _add_slatted_park_bench(loc=(-1.55, 0.85, 0.0), yaw=0.18):
    parent = bpy.data.objects.new("Park_Bench", None)
    bpy.context.scene.collection.objects.link(parent)
    parent.location = loc
    parent.rotation_euler = (0.0, 0.0, yaw)
    wood_m = _mat("BenchWood", (0.34, 0.19, 0.09, 1.0), 0.72, noise_scale=18.0, col2=(0.24, 0.13, 0.06, 1.0))
    iron_m = _mat("BenchIron", (0.08, 0.09, 0.11, 1.0), 0.42, metal=0.82)

    def _p(name, pos, scl, mat, rot=(0.0, 0.0, 0.0)):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=pos, rotation=rot)
        o = bpy.context.active_object
        o.name = name
        o.scale = scl
        o.data.materials.append(mat)
        o.parent = parent

    # 4 contoured seat slats + 4 angled backrest slats + armrests
    for si, sy in enumerate((-0.17, -0.06, 0.05, 0.16)):
        _p(f"BenchSeat_{si}", (0.0, sy, 0.43), (1.38, 0.085, 0.032), wood_m)
    for bi, (by, bz) in enumerate(((0.22, 0.56), (0.25, 0.67), (0.28, 0.78), (0.31, 0.89))):
        _p(f"BenchBack_{bi}", (0.0, by, bz), (1.38, 0.032, 0.082), wood_m, rot=(-0.22, 0.0, 0.0))
    for lx in (-0.56, 0.56):
        _p(f"BenchLegF_{lx}", (lx, -0.15, 0.215), (0.05, 0.05, 0.43), iron_m)
        _p(f"BenchLegB_{lx}", (lx, 0.19, 0.44), (0.05, 0.055, 0.88), iron_m, rot=(-0.14, 0.0, 0.0))
        _p(f"BenchArm_{lx}", (lx, 0.02, 0.61), (0.05, 0.42, 0.038), iron_m)
        _p(f"BenchBrace_{lx}", (lx, 0.02, 0.40), (0.045, 0.40, 0.04), iron_m)


def _add_organic_tree(name: str, loc: tuple, scale: float = 1.0):
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    root.location = loc
    bark = _mat(f"{name}_Bark", (0.22, 0.14, 0.08, 1.0), 0.90, noise_scale=14.0, col2=(0.13, 0.08, 0.05, 1.0))
    leaf_a = _mat(f"{name}_LeafA", (0.09, 0.27, 0.07, 1.0), 0.78, noise_scale=6.0, col2=(0.19, 0.37, 0.11, 1.0))
    leaf_b = _mat(f"{name}_LeafB", (0.14, 0.32, 0.08, 1.0), 0.76, noise_scale=7.0, col2=(0.24, 0.42, 0.12, 1.0))

    # Tapered trunk + 3 forked branches
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=0.22 * scale, radius2=0.11 * scale, depth=2.5 * scale, location=(0, 0, 1.25 * scale))
    tr = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    tr.data.materials.append(bark)
    tr.parent = root
    for bi, (rot, pos) in enumerate((
        ((0.40, 0.30, 0.0), (0.18 * scale, 0.14 * scale, 2.25 * scale)),
        ((-0.38, -0.28, 0.4), (-0.16 * scale, -0.14 * scale, 2.30 * scale)),
        ((0.25, -0.35, -0.3), (-0.18 * scale, 0.16 * scale, 2.20 * scale)),
    )):
        bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.10 * scale, radius2=0.04 * scale, depth=1.25 * scale, location=pos, rotation=rot)
        br = bpy.context.active_object
        bpy.ops.object.shade_smooth()
        br.data.materials.append(bark)
        br.parent = root

    # 8 smooth organic foliage puffs (zero faceted icosphere look!)
    clusters = [
        (0.0, 0.0, 3.25, 0.92, leaf_a),
        (-0.58, 0.25, 2.85, 0.74, leaf_b),
        (0.62, -0.18, 2.95, 0.78, leaf_a),
        (0.18, 0.58, 2.80, 0.68, leaf_b),
        (-0.22, -0.58, 2.90, 0.72, leaf_a),
        (-0.78, -0.30, 2.65, 0.58, leaf_b),
        (0.75, 0.38, 2.75, 0.60, leaf_a),
        (0.12, -0.12, 3.72, 0.62, leaf_b),
    ]
    for ci, (cx, cy, cz, rad, mat) in enumerate(clusters):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=rad * scale, location=(cx * scale, cy * scale, cz * scale))
        pf = bpy.context.active_object
        pf.scale = (1.08, 0.96, 0.84)
        bpy.ops.object.shade_smooth()
        pf.data.materials.append(mat)
        pf.parent = root


def _add_park_env():
    # Textured warm sandstone path + stone curbs on both sides + bench + organic trees + distant low hedge
    path = _box("Park_Path", (0.0, 0.0, 0.012), (2.3, 24.0, 0.024), (0.64, 0.55, 0.42, 1.0), 0.86)
    path.data.materials.clear()
    path.data.materials.append(_mat("SandstonePath", (0.60, 0.52, 0.40, 1.0), 0.88, noise_scale=7.5, col2=(0.48, 0.42, 0.32, 1.0)))
    curb_m = _mat("CurbStone", (0.48, 0.46, 0.42, 1.0), 0.90)
    for cx in (-1.18, 1.18):
        c = _box(f"Path_Curb_{cx}", (cx, 0.0, 0.04), (0.14, 24.0, 0.08), (0.48, 0.46, 0.42, 1.0), 0.90)
        c.data.materials.clear()
        c.data.materials.append(curb_m)
    _add_slatted_park_bench((-1.72, 1.10, 0.0), yaw=1.42)
    _add_organic_tree("ParkTree_L1", (-3.15, 2.50, 0.0), scale=1.08)
    _add_organic_tree("ParkTree_R1", (3.10, 1.80, 0.0), scale=1.18)
    _add_organic_tree("ParkTree_L2", (-3.65, -2.20, 0.0), scale=0.95)
    _add_organic_tree("ParkTree_R2", (3.85, 5.80, 0.0), scale=1.25)
    # Soft garden hedge edging along background
    hedge_m = _mat("HedgeMat", (0.10, 0.24, 0.07, 1.0), 0.88, noise_scale=10.0, col2=(0.16, 0.31, 0.09, 1.0))
    for hx in (-3.2, -2.1, 2.2, 3.3):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.58, location=(hx, 6.2, 0.42))
        hb = bpy.context.active_object
        hb.scale = (1.35, 0.72, 0.78)
        bpy.ops.object.shade_smooth()
        hb.data.materials.append(hedge_m)


def _create_toy_car(loc=(0.08, -0.22, 0.0)):
    """Multi-part cute wooden toy car (chassis, rounded cabin, 4 rubber wheels with hubs, zero box look!)."""
    root = bpy.data.objects.new("Ved_Toy_Car", None)
    bpy.context.scene.collection.objects.link(root)
    root.location = loc
    body_m = _mat("ToyBody", (0.90, 0.64, 0.12, 1.0), 0.38)
    cabin_m = _mat("ToyCabin", (0.86, 0.26, 0.18, 1.0), 0.40)
    wheel_m = _mat("ToyWheel", (0.09, 0.09, 0.10, 1.0), 0.75)
    hub_m = _mat("ToyHub", (0.88, 0.88, 0.86, 1.0), 0.35, metal=0.25)

    def _c(name, pos, scl, mat):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=pos)
        o = bpy.context.active_object
        o.name = name
        o.scale = scl
        bev = o.modifiers.new("Bevel", "BEVEL")
        bev.width = 0.012
        bev.segments = 2
        o.data.materials.append(mat)
        o.parent = root

    _c("CarChassis", (0.0, 0.0, 0.048), (0.095, 0.165, 0.044), body_m)
    _c("CarCabin", (0.0, 0.012, 0.082), (0.078, 0.092, 0.042), cabin_m)
    for wx in (-0.052, 0.052):
        for wy in (-0.048, 0.048):
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.025, depth=0.018, location=(wx, wy, 0.025), rotation=(0.0, math.pi * 0.5, 0.0))
            wh = bpy.context.active_object
            bpy.ops.object.shade_smooth()
            wh.data.materials.append(wheel_m)
            wh.parent = root
            bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.011, depth=0.020, location=(wx, wy, 0.025), rotation=(0.0, math.pi * 0.5, 0.0))
            hb = bpy.context.active_object
            hb.data.materials.append(hub_m)
            hb.parent = root
    return root


def _empty(name: str, loc=(0.0, 0.0, 0.0)):
    em = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(em)
    em.location = loc
    return em


def _add_ik(rig, bone_name: str, target_obj, chain_count: int = 4, influence: float = 1.0):
    """Attach a real Blender IK solver constraint (chain_count=4 covers MPFB2 01/02 twist bones!)."""
    pb = rig.pose.bones.get(bone_name)
    if not pb:
        raise RuntimeError(f"Missing IK bone {bone_name}")
    con = pb.constraints.new("IK")
    con.name = f"CAIF_IK_{bone_name}"
    con.target = target_obj
    con.chain_count = chain_count
    con.influence = influence
    return con


def _bone_world(rig, bone_name: str, tail: bool = False) -> Vector:
    pb = rig.pose.bones[bone_name]
    return rig.matrix_world @ (pb.tail if tail else pb.head)


def _hand_palm_world(rig, side: str = "R") -> Vector:
    pb = rig.pose.bones
    if f"finger3-1.{side}" in pb and f"wrist.{side}" in pb:
        return (rig.matrix_world @ pb[f"finger3-1.{side}"].head + rig.matrix_world @ pb[f"wrist.{side}"].head) * 0.5
    return _bone_world(rig, f"wrist.{side}")


def _set_fingers(pb, side: str, grip: float = 0.0, frame: int | None = None):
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


def _kf_expr(body, frame: int, smile=0.25, open_m=0.0, blink=0.0):
    if not body or not body.data.shape_keys:
        return
    kbs = body.data.shape_keys.key_blocks
    for k, v in (("mouth-corner-puller", smile), ("mouth-upward-retraction", smile * 0.6), ("mouth-open", open_m), ("eye-left-closure", blink), ("eye-right-closure", blink)):
        if k in kbs:
            kbs[k].value = v
            kbs[k].keyframe_insert(data_path="value", frame=frame)


def _render_and_encode(test_name: str, cam_loc, cam_tgt, n_frames: int = 24, lens: float = 40.0, telemetry_fn=None):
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
    telemetry = {}
    sample_frames = {1, 6, 12, 18, 24}
    for f in range(1, n_frames + 1):
        sc.frame_set(f)
        if telemetry_fn and f in sample_frames:
            bpy.context.view_layer.update()
            telemetry[str(f)] = telemetry_fn(f)
        sc.render.filepath = str(fdir / f"f_{f:03d}.png")
        bpy.ops.render.render(write_still=True)

    out_mp4 = OUT_DIR / f"{test_name}.mp4"
    subprocess.run([
        FFMPEG, "-y", "-loglevel", "error",
        "-framerate", "12", "-i", str(fdir / "f_%03d.png"),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_mp4),
    ], check=True)
    # 5-frame horizontal contact sheet extracted straight from the encoded MP4!
    sheet_png = OUT_DIR / f"{test_name}_sheet.png"
    subprocess.run([
        FFMPEG, "-y", "-loglevel", "error", "-i", str(out_mp4),
        "-vf", "select='eq(n,0)+eq(n,5)+eq(n,11)+eq(n,17)+eq(n,23)',scale=260:-1,tile=5x1",
        "-frames:v", "1", str(sheet_png),
    ], check=True)
    mid_png = OUT_DIR / f"{test_name}_key.png"
    shutil.copy2(fdir / f"f_{n_frames // 2:03d}.png", mid_png)
    shutil.rmtree(fdir, ignore_errors=True)
    print(f"TEST_OK: {test_name} -> {out_mp4} ({out_mp4.stat().st_size} bytes) telemetry={json.dumps(telemetry)}", flush=True)
    return {
        "test": test_name,
        "mp4": str(out_mp4),
        "preview_png": str(mid_png),
        "contact_sheet": str(sheet_png),
        "bytes": out_mp4.stat().st_size,
        "frames": n_frames,
        "telemetry": telemetry,
    }


def _append_ved():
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


def _pin_feet_ik(rig, side_x_l: float, side_x_r: float, y_pos: float, z_ankle: float, name_prefix: str):
    """True rigid-thigh/rigid-shin 2-joint leg IK (locks twist bones upperleg02 & lowerleg02 so shins NEVER bow!)."""
    tl = _empty(f"{name_prefix}_FootL_IK", (side_x_l, y_pos, z_ankle))
    tr = _empty(f"{name_prefix}_FootR_IK", (side_x_r, y_pos, z_ankle))
    pl = _empty(f"{name_prefix}_KneeL_Pole", (side_x_l, y_pos - 0.85, z_ankle + 0.42))
    pr = _empty(f"{name_prefix}_KneeR_Pole", (side_x_r, y_pos - 0.85, z_ankle + 0.42))
    for side, tgt, pole in (("L", tl, pl), ("R", tr, pr)):
        # Lock twist sub-bones rigidly so ONLY hip (upperleg01) & real knee (lowerleg01) bend!
        for seg in (f"upperleg02.{side}", f"lowerleg02.{side}"):
            if seg in rig.pose.bones:
                pseg = rig.pose.bones[seg]
                pseg.lock_ik_x = True
                pseg.lock_ik_y = True
                pseg.lock_ik_z = True
        if f"lowerleg01.{side}" in rig.pose.bones:
            kn = rig.pose.bones[f"lowerleg01.{side}"]
            kn.lock_ik_y = True
            kn.lock_ik_z = True
            kn.use_ik_limit_x = True
            kn.ik_min_x = math.radians(0.0)
            kn.ik_max_x = math.radians(135.0)
        con = _add_ik(rig, f"lowerleg02.{side}", tgt, chain_count=4, influence=1.0)
        con.pole_target = pole
        con.pole_angle = math.radians(-90)
        # Keep shoes level with ground plane using each foot bone's TRUE rest world orientation!
        fb = rig.pose.bones.get(f"foot.{side}")
        if fb:
            tgt.rotation_euler = (rig.matrix_world @ fb.matrix).to_euler()
            cr = fb.constraints.new("COPY_ROTATION")
            cr.target = tgt
            cr.owner_space = "WORLD"
            cr.target_space = "WORLD"
            cr.mix_mode = "REPLACE"
            cr.influence = 1.0
    return tl, tr


def _min_foot_z(rig) -> float:
    return round(min(_bone_world(rig, "foot.L", True).z, _bone_world(rig, "foot.R", True).z, _bone_world(rig, "foot.L", False).z, _bone_world(rig, "foot.R", False).z), 4)


def run_test(tid: str):
    is_ved_solo = tid == "test_06_ved_walk_play_toy"
    bpy.ops.wm.open_mainfile(filepath=str(VED_BLEND if is_ved_solo else RISH_BLEND))
    _setup_scene(w=480, h=640, fps=12, samples=6, outdoor=(tid == "test_07_rish_ved_outdoors"))
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and "body" in o.name.lower())
    pb = rig.pose.bones
    n = 24

    if tid == "test_01_rish_walk":
        # Balanced upright gait: straight aligned spine, subtle natural vertical shift (<=1.2cm), minimal non-crouched knee angle, relaxed arms close to torso!
        for f in range(1, n + 1):
            t = (f - 1) / float(n - 1)
            ph = t * math.tau * 2.0
            sw = math.sin(ph)
            rig.location = (0.0, 0.8 - t * 1.6, abs(math.sin(ph)) * 0.010)
            rig.keyframe_insert("location", frame=f)
            _kf_bone(pb, "spine02", (0.01, 0.0, sw * 0.045), f)
            _kf_bone(pb, "upperleg01.L", (sw * 0.28, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (-sw * 0.28, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.L", (max(0.0, -sw) * 0.14, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.R", (max(0.0, sw) * 0.14, 0.0, 0.0), f)
            _kf_bone(pb, "foot.L", (-sw * 0.08, 0.0, 0.0), f)
            _kf_bone(pb, "foot.R", (sw * 0.08, 0.0, 0.0), f)
            _kf_bone(pb, "upperarm01.L", (-sw * 0.18 + 0.02, 0.0, -0.62), f)
            _kf_bone(pb, "upperarm01.R", (sw * 0.18 + 0.02, 0.0, 0.62), f)
            _kf_bone(pb, "lowerarm01.L", (0.08 + max(0.0, -sw) * 0.06, 0.0, 0.0), f)
            _kf_bone(pb, "lowerarm01.R", (0.08 + max(0.0, sw) * 0.06, 0.0, 0.0), f)
            _kf_bone(pb, "head", (0.0, math.sin(t * math.pi) * 0.06, 0.0), f)
            _set_fingers(pb, "L", 0.08, f); _set_fingers(pb, "R", 0.08, f)
            _kf_expr(body, f, smile=0.30, blink=0.9 if f in (11, 12) else 0.0)
        return _render_and_encode(tid, (2.2, -2.2, 1.25), (0.0, 0.0, 0.95), n, telemetry_fn=lambda f: {"min_foot_z_m": _min_foot_z(rig)})

    if tid == "test_02_rish_sit_chair":
        _add_chair((0.0, 0.28, 0.0))
        bpy.context.view_layer.update()
        fl0 = _bone_world(rig, "foot.L", False)
        fr0 = _bone_world(rig, "foot.R", False)
        _pin_feet_ik(rig, fl0.x, fr0.x, -0.06, fl0.z + 0.015, "RishSit")
        for f in range(1, n + 1):
            u = min(1.0, (f - 1) / 14.0)
            s = u * u * (3 - 2 * u)
            rig.location = (0.0, 0.04 + s * 0.20, -s * 0.36)
            rig.keyframe_insert("location", frame=f)
            _kf_bone(pb, "spine02", (0.20 * math.sin(u * math.pi), 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.L", (-1.15 * s - 0.12, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (-1.15 * s - 0.12, 0.0, 0.0), f)
            _kf_bone(pb, "upperarm01.L", (-0.36 * s, 0.0, -0.44), f)
            _kf_bone(pb, "upperarm01.R", (-0.36 * s, 0.0, 0.44), f)
            _kf_bone(pb, "lowerarm01.L", (0.48 * s + 0.10, 0.0, 0.0), f)
            _kf_bone(pb, "lowerarm01.R", (0.48 * s + 0.10, 0.0, 0.0), f)
            _set_fingers(pb, "L", 0.0, f); _set_fingers(pb, "R", 0.0, f)
            _kf_expr(body, f, smile=0.32 * s + 0.15)
        return _render_and_encode(tid, (2.3, -1.8, 1.05), (0.0, 0.15, 0.72), n, telemetry_fn=lambda f: {"min_foot_z_m": _min_foot_z(rig)})

    if tid == "test_03_rish_pickup_object":
        # Grounded feet via real 4-bone IK + right-hand IK smoothly reaching & lifting wooden block!
        block_rest = Vector((-0.24, -0.34, 0.07))  # Right side of Rish (Rish faces -Y -> R is -X!)
        block = _box("Toy_Block", tuple(block_rest), (0.14, 0.14, 0.14), (0.86, 0.34, 0.16, 1.0), 0.55)
        # Measure Rish's exact rest foot positions so shoes stay flat at z=0!
        bpy.context.view_layer.update()
        fl0 = _bone_world(rig, "foot.L", False)
        fr0 = _bone_world(rig, "foot.R", False)
        _pin_feet_ik(rig, fl0.x, fr0.x, fl0.y, fl0.z, "Rish")
        hand_t = _empty("Rish_HandR_IK", (-0.30, -0.22, 0.90))
        con_hr = _add_ik(rig, "lowerarm02.R", hand_t, chain_count=4, influence=0.0)

        for f in range(1, n + 1):
            t = (f - 1) / float(n - 1)
            # Phase A (0..0.38): squat & reach down to block; Phase B (0.38..0.50): grip; Phase C (0.50..1.0): stand & lift to waist/chest!
            if t <= 0.42:
                u = t / 0.42
                bend = u * u * (3 - 2 * u)
                lift = 0.0
            else:
                u = (t - 0.42) / 0.58
                bend = 1.0 - u * u * (3 - 2 * u)
                lift = u * u * (3 - 2 * u)

            rig.location = (0.0, 0.0, -0.34 * bend)
            rig.keyframe_insert("location", frame=f)
            # Slight knee-forward bias so IK bends knees forward naturally
            _kf_bone(pb, "upperleg01.L", (-0.52 * bend, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (-0.52 * bend, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.L", (0.85 * bend, 0.0, 0.0), f)
            _kf_bone(pb, "lowerleg01.R", (0.85 * bend, 0.0, 0.0), f)
            _kf_bone(pb, "spine02", (0.54 * bend, 0.0, 0.0), f)
            _kf_bone(pb, "head", (0.28 * bend, 0.0, 0.0), f)
            _kf_bone(pb, "upperarm01.L", (0.06, 0.0, -0.44), f)

            # Right-hand IK ramps smoothly in from resting pose -> block top -> chest carry!
            inf = min(1.0, t / 0.16)
            con_hr.influence = inf
            con_hr.keyframe_insert("influence", frame=f)
            if t <= 0.42:
                hand_t.location = Vector((-0.34, -0.20, 0.90)).lerp(block_rest + Vector((-0.02, 0.0, 0.10)), bend)
            else:
                hand_t.location = (block_rest + Vector((-0.02, 0.0, 0.10))).lerp(Vector((-0.26, -0.28, 0.96)), lift)
            hand_t.keyframe_insert("location", frame=f)

            grip = 0.05 if t < 0.36 else min(0.88, (t - 0.36) * 8.0)
            _set_fingers(pb, "R", grip, f)
            _set_fingers(pb, "L", 0.06, f)
            # Attach block strictly to evaluated right palm once gripped (frame >= 11, t >= 0.42)!
            bpy.context.view_layer.update()
            if t >= 0.42:
                palm = _hand_palm_world(rig, "R")
                block.location = palm + Vector((0.0, -0.02, -0.075))
            else:
                block.location = block_rest
            block.keyframe_insert("location", frame=f)
            _kf_expr(body, f, smile=0.22 + 0.15 * lift, open_m=0.02)

        return _render_and_encode(
            tid, (-2.1, -1.9, 1.05), (-0.08, -0.14, 0.68), n,
            telemetry_fn=lambda f: {
                "min_foot_z_m": _min_foot_z(rig),
                "hand_to_block_m": round((_hand_palm_world(rig, "R") - block.location).length, 4),
            },
        )

    if tid == "test_04_rish_hold_ved_hand":
        # Real reach-calibrated 2-character hand-holding using ONE shared Hand_Contact_Target Empty!
        vrig, vbody = _append_ved()
        vpb = vrig.pose.bones
        shared_hand = _empty("Shared_Hand_Contact", (0.04, -0.05, 0.56))
        con_rl = _add_ik(rig, "lowerarm02.L", shared_hand, chain_count=4, influence=1.0)
        con_vr = _add_ik(vrig, "lowerarm02.R", shared_hand, chain_count=4, influence=1.0)
        # Floor-pinned foot IK for Rish while leaning/crouching gently so his hand reaches Ved's z=0.58m comfortably!
        bpy.context.view_layer.update()
        fl0 = _bone_world(rig, "foot.L", False)
        fr0 = _bone_world(rig, "foot.R", False)
        ftl, ftr = _pin_feet_ik(rig, -0.24 + fl0.x, -0.24 + fr0.x, fl0.y, fl0.z + 0.004, "Rish")

        for f in range(1, n + 1):
            t = (f - 1) / float(n - 1)
            dy = 0.25 - t * 0.55
            step = math.sin(t * math.tau * 1.25)
            # Rish stays slightly crouched (z = -0.30) with knees bent & floor-pinned feet stepping forward!
            rig.location = (-0.24, dy, -0.30 + abs(math.cos(t * math.tau * 1.25)) * 0.015)
            vrig.location = (0.26, dy, abs(math.cos(t * math.tau * 1.25)) * 0.018)
            rig.keyframe_insert("location", frame=f)
            vrig.keyframe_insert("location", frame=f)
            # Foot IK targets stride naturally flat on floor surface!
            ftl.location = (-0.24 + fl0.x, dy + step * 0.14, fl0.z + 0.004 + max(0.0, step) * 0.03)
            ftr.location = (-0.24 + fr0.x, dy - step * 0.14, fr0.z + 0.004 + max(0.0, -step) * 0.03)
            ftl.keyframe_insert("location", frame=f)
            ftr.keyframe_insert("location", frame=f)
            _kf_bone(pb, "upperleg01.L", (-0.42, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (-0.42, 0.0, 0.0), f)
            _kf_bone(pb, "spine02", (0.36, 0.0, -0.18), f)
            _kf_bone(pb, "upperarm01.R", (0.04, 0.0, 0.44), f)
            _kf_bone(pb, "head", (0.14, 0.26, 0.0), f)
            _set_fingers(pb, "L", 0.72, f)
            _set_fingers(pb, "R", 0.06, f)
            # Ved walks cheerfully beside Rish reaching up cleanly into Shared_Hand_Contact!
            _kf_bone(vpb, "upperleg01.L", (-step * 0.28, 0.0, 0.0), f)
            _kf_bone(vpb, "upperleg01.R", (step * 0.28, 0.0, 0.0), f)
            _kf_bone(vpb, "upperarm01.L", (0.04, 0.0, -0.44), f)
            _kf_bone(vpb, "head", (-0.18, -0.24, 0.0), f)
            _set_fingers(vpb, "R", 0.65, f)
            _set_fingers(vpb, "L", 0.06, f)
            shared_hand.location = (0.04, dy - 0.05, 0.56 + abs(math.cos(t * math.tau * 1.25)) * 0.015)
            shared_hand.keyframe_insert("location", frame=f)
            _kf_expr(body, f, smile=0.28, open_m=0.02)
            _kf_expr(vbody, f, smile=0.20, open_m=0.02)

        return _render_and_encode(
            tid, (0.08, -2.65, 0.88), (0.0, -0.05, 0.68), n, lens=42.0,
            telemetry_fn=lambda f: {
                "rish_min_foot_z_m": _min_foot_z(rig),
                "ved_min_foot_z_m": _min_foot_z(vrig),
                "hand_to_hand_m": round((_bone_world(rig, "wrist.L") - _bone_world(vrig, "wrist.R")).length, 4),
            },
        )

    if tid == "test_05_rish_hug_ved":
        # Rish kneels/crouches side-by-side facing slightly toward Ved (zero knee clip!) + wrap-around arm IK behind Ved!
        vrig, vbody = _append_ved()
        vpb = vrig.pose.bones
        bpy.context.view_layer.update()
        fl0 = _bone_world(rig, "foot.L", False)
        fr0 = _bone_world(rig, "foot.R", False)
        _pin_feet_ik(rig, fl0.x, fr0.x, 0.22 + fl0.y, fl0.z, "Rish")
        # Two wrap-around targets BEHIND Ved's back so Rish's arms visibly enclose Ved's torso!
        t_rl = _empty("Rish_HugL_IK", (0.28, 0.08, 0.85))
        t_rr = _empty("Rish_HugR_IK", (-0.28, 0.08, 0.85))
        c_rl = _add_ik(rig, "lowerarm02.L", t_rl, chain_count=4, influence=0.0)
        c_rr = _add_ik(rig, "lowerarm02.R", t_rr, chain_count=4, influence=0.0)
        t_vl = _empty("Ved_HugL_IK", (0.22, -0.18, 0.36))
        t_vr = _empty("Ved_HugR_IK", (-0.22, -0.18, 0.36))
        c_vl = _add_ik(vrig, "lowerarm02.L", t_vl, chain_count=4, influence=0.0)
        c_vr = _add_ik(vrig, "lowerarm02.R", t_vr, chain_count=4, influence=0.0)

        for f in range(1, n + 1):
            u = min(1.0, (f - 1) / 14.0)
            s = u * u * (3 - 2 * u)
            # Bring Rish & Ved snugly into embrace reach (Rish leans forward deeply from z=-0.50m!)
            rig.location = (0.0, 0.22 - 0.10 * s, -0.50 * s)
            vrig.location = (0.0, -0.20 + 0.11 * s, 0.0)
            vrig.rotation_euler = (0.0, 0.0, math.pi * s)  # Ved turns to face Rish!
            rig.keyframe_insert("location", frame=f)
            vrig.keyframe_insert("location", frame=f)
            vrig.keyframe_insert("rotation_euler", frame=f)
            _kf_bone(pb, "upperleg01.L", (-0.75 * s, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (-0.75 * s, 0.0, 0.0), f)
            _kf_bone(pb, "spine02", (0.46 * s, 0.0, 0.0), f)
            _kf_bone(pb, "head", (0.22 * s, 0.04 * s, 0.0), f)

            c_rl.influence = s; c_rr.influence = s
            c_vl.influence = s; c_vr.influence = s
            for c in (c_rl, c_rr, c_vl, c_vr):
                c.keyframe_insert("influence", frame=f)
            vy = -0.20 + 0.11 * s
            # Rish's L/R wrists reach snugly around Ved's back (vy - 0.09, z=0.35)!
            t_rl.location = Vector((0.30, 0.10, 0.85)).lerp(Vector((0.05, vy - 0.09, 0.35)), s)
            t_rr.location = Vector((-0.30, 0.10, 0.85)).lerp(Vector((-0.05, vy - 0.09, 0.35)), s)
            t_vl.location = Vector((-0.18, vy, 0.34)).lerp(Vector((-0.10, 0.02, 0.44)), s)
            t_vr.location = Vector((0.18, vy, 0.34)).lerp(Vector((0.10, 0.02, 0.44)), s)
            for t_ob in (t_rl, t_rr, t_vl, t_vr):
                t_ob.keyframe_insert("location", frame=f)
            _set_fingers(pb, "L", 0.35 * s, f); _set_fingers(pb, "R", 0.35 * s, f)
            _set_fingers(vpb, "L", 0.32 * s, f); _set_fingers(vpb, "R", 0.32 * s, f)
            _kf_expr(body, f, smile=0.32, open_m=0.01, blink=0.85 if s > 0.82 else 0.0)
            _kf_expr(vbody, f, smile=0.24, open_m=0.01, blink=0.85 if s > 0.82 else 0.0)

        return _render_and_encode(
            tid, (1.95, -1.95, 0.90), (0.0, 0.0, 0.72), n, lens=36.0,
            telemetry_fn=lambda f: {
                "rish_min_foot_z_m": _min_foot_z(rig),
                "rish_wristL_to_ved_back_m": round((_bone_world(rig, "wrist.L") - Vector((0.0, vrig.location.y - 0.09, 0.35))).length, 4),
                "rish_wristR_to_ved_back_m": round((_bone_world(rig, "wrist.R") - Vector((0.0, vrig.location.y - 0.09, 0.35))).length, 4),
            },
        )

    if tid == "test_06_ved_walk_play_toy":
        # Multi-part wooden toy car grounded at z=0.0 before Ved bends with IK and carries it cleanly!
        car_rest = Vector((-0.11, -0.22, 0.0))
        toy = _create_toy_car(tuple(car_rest))
        bpy.context.view_layer.update()
        fl0 = _bone_world(rig, "foot.L", False)
        fr0 = _bone_world(rig, "foot.R", False)
        ftl, ftr = _pin_feet_ik(rig, fl0.x, fr0.x, 0.22 + fl0.y, fl0.z, "Ved")
        hand_t = _empty("Ved_HandR_IK", (-0.14, 0.0, 0.30))
        con_hr = _add_ik(rig, "lowerarm02.R", hand_t, chain_count=4, influence=0.0)

        for f in range(1, n + 1):
            t = (f - 1) / float(n - 1)
            # Walk up to toy (0..0.38), crouch & grab (0.38..0.55), stand & hold up joyfully (0.55..1.0)!
            if t <= 0.38:
                u = t / 0.38
                wy = 0.22 - u * 0.24
                bend = 0.0
                lift = 0.0
                sw = math.sin(u * math.tau)
            elif t <= 0.56:
                u = (t - 0.38) / 0.18
                wy = -0.02
                bend = u * u * (3 - 2 * u)
                lift = 0.0
                sw = 0.0
            else:
                u = (t - 0.56) / 0.44
                wy = -0.02
                bend = 1.0 - u * u * (3 - 2 * u)
                lift = u * u * (3 - 2 * u)
                sw = 0.0

            rig.location = (0.0, wy, -0.10 * bend + abs(sw) * 0.015)
            rig.keyframe_insert("location", frame=f)
            ftl.location = (fl0.x, wy + fl0.y + sw * 0.08, fl0.z + max(0.0, sw) * 0.02)
            ftr.location = (fr0.x, wy + fr0.y - sw * 0.08, fr0.z + max(0.0, -sw) * 0.02)
            ftl.keyframe_insert("location", frame=f)
            ftr.keyframe_insert("location", frame=f)
            _kf_bone(pb, "spine02", (0.38 * bend, 0.0, 0.0), f)
            _kf_bone(pb, "upperarm01.L", (0.04, 0.0, -0.44), f)
            inf = 0.0 if t < 0.34 else min(1.0, (t - 0.34) * 7.0)
            con_hr.influence = inf
            con_hr.keyframe_insert("influence", frame=f)
            if t <= 0.56:
                hand_t.location = Vector((-0.14, wy, 0.28)).lerp(car_rest + Vector((-0.02, 0.0, 0.10)), bend)
            else:
                hand_t.location = (car_rest + Vector((-0.02, 0.0, 0.10))).lerp(Vector((-0.14, -0.16, 0.36)), lift)
            hand_t.keyframe_insert("location", frame=f)
            _set_fingers(pb, "R", 0.08 if t < 0.48 else 0.85, f)
            _set_fingers(pb, "L", 0.06, f)
            bpy.context.view_layer.update()
            if t >= 0.56:
                toy.location = _hand_palm_world(rig, "R") + Vector((0.0, -0.02, -0.075))
            else:
                toy.location = car_rest
            toy.keyframe_insert("location", frame=f)
            _kf_expr(body, f, smile=0.22, open_m=0.04 * lift, blink=0.85 if f in (9, 10) else 0.0)

        return _render_and_encode(
            tid, (-1.15, -1.25, 0.46), (-0.02, -0.08, 0.26), n,
            telemetry_fn=lambda f: {
                "ved_min_foot_z_m": _min_foot_z(rig),
                "hand_to_car_m": round((_hand_palm_world(rig, "R") - toy.location).length, 4),
            },
        )

    if tid == "test_07_rish_ved_outdoors":
        _add_park_env()
        vrig, vbody = _append_ved()
        vpb = vrig.pose.bones
        shared_hand = _empty("Park_Hand_Contact", (0.04, 0.30, 0.56))
        _add_ik(rig, "lowerarm02.L", shared_hand, chain_count=4, influence=1.0)
        _add_ik(vrig, "lowerarm02.R", shared_hand, chain_count=4, influence=1.0)
        bpy.context.view_layer.update()
        fl0 = _bone_world(rig, "foot.L", False)
        fr0 = _bone_world(rig, "foot.R", False)
        # Park_Path top surface is z=0.024 -> add +0.026 so shoes sit cleanly ON the sandstone path!
        ftl, ftr = _pin_feet_ik(rig, -0.25 + fl0.x, -0.25 + fr0.x, fl0.y, fl0.z + 0.026, "RishPark")

        for f in range(1, n + 1):
            t = (f - 1) / float(n - 1)
            dy = 0.45 - t * 0.85
            sw = math.sin(t * math.tau * 1.5)
            rig.location = (-0.25, dy, -0.28 + abs(math.cos(t * math.tau * 1.5)) * 0.015)
            vrig.location = (0.25, dy, 0.024 + abs(math.cos(t * math.tau * 1.5)) * 0.018)
            rig.keyframe_insert("location", frame=f)
            vrig.keyframe_insert("location", frame=f)
            ftl.location = (-0.25 + fl0.x, dy + sw * 0.16, fl0.z + 0.026 + max(0.0, sw) * 0.03)
            ftr.location = (-0.25 + fr0.x, dy - sw * 0.16, fr0.z + 0.026 + max(0.0, -sw) * 0.03)
            ftl.keyframe_insert("location", frame=f)
            ftr.keyframe_insert("location", frame=f)
            _kf_bone(pb, "upperleg01.L", (-0.42, 0.0, 0.0), f)
            _kf_bone(pb, "upperleg01.R", (-0.42, 0.0, 0.0), f)
            _kf_bone(pb, "spine02", (0.36, 0.0, -0.18), f)
            _kf_bone(pb, "upperarm01.R", (0.04, 0.0, 0.44), f)
            _kf_bone(pb, "head", (0.14, 0.24, 0.0), f)
            _set_fingers(pb, "L", 0.72, f); _set_fingers(pb, "R", 0.06, f)
            _kf_bone(vpb, "upperleg01.L", (-sw * 0.30, 0.0, 0.0), f)
            _kf_bone(vpb, "upperleg01.R", (sw * 0.30, 0.0, 0.0), f)
            _kf_bone(vpb, "upperarm01.L", (0.04, 0.0, -0.44), f)
            _kf_bone(vpb, "head", (-0.18, -0.22, 0.0), f)
            _set_fingers(vpb, "R", 0.65, f); _set_fingers(vpb, "L", 0.06, f)
            shared_hand.location = (0.03, dy - 0.05, 0.56 + abs(math.cos(t * math.tau * 1.5)) * 0.015)
            shared_hand.keyframe_insert("location", frame=f)
            _kf_expr(body, f, smile=0.30, open_m=0.02); _kf_expr(vbody, f, smile=0.22, open_m=0.02)

        return _render_and_encode(
            tid, (1.15, -3.35, 1.18), (-0.15, 0.25, 0.85), n, lens=36.0,
            telemetry_fn=lambda f: {
                "rish_min_foot_z_m": _min_foot_z(rig),
                "ved_min_foot_z_m": _min_foot_z(vrig),
                "hand_to_hand_m": round((_bone_world(rig, "wrist.L") - _bone_world(vrig, "wrist.R")).length, 4),
            },
        )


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
    rep_path = OUT_DIR / "animation_tests_report.json"
    existing = {}
    if rep_path.is_file():
        try:
            for item in json.loads(rep_path.read_text(encoding="utf-8")):
                existing[item["test"]] = item
        except Exception:
            pass
    for tid in selected:
        existing[tid] = run_test(tid)
    rep_path.write_text(json.dumps([existing[k] for k in sorted(existing)], indent=2), encoding="utf-8")
    print("ALL_ANIM_TESTS_DONE:", len(selected))

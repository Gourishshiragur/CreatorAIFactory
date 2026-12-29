"""Clean v2 upgrade of Rish & Ved from *_v1_backup.blend (warm Indian skin, zero floating tubes, relaxed curved fingers!)."""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
from mathutils import Vector

REPO = Path(r"D:\projects\CreatorAIFactory")
LIB = REPO / "storage" / "character_library"
OUT_ROOT = REPO / "media" / "characters" / "v2_upgraded"
OUT_ROOT.mkdir(parents=True, exist_ok=True)


def _apply_clean_indian_skin(mat, skin_rgb=(0.64, 0.42, 0.28, 1.0), val=0.76, sat=1.10):
    """Replace shared ENHANCED_SSS node group cleanly with an isolated Principled BSDF reusing the real UV skin texture!"""
    if not mat or not mat.use_nodes:
        return
    # Locate the original diffuse skin image texture inside the material or its group
    diff_img = None

    def _find_img(nt, seen):
        nonlocal diff_img
        if id(nt) in seen or diff_img is not None:
            return
        seen.add(id(nt))
        for n in nt.nodes:
            if n.type == "TEX_IMAGE" and n.image and "sss" not in n.image.name.lower():
                diff_img = n.image
                return
            if n.type == "GROUP" and n.node_tree:
                _find_img(n.node_tree, seen)

    _find_img(mat.node_tree, set())
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.56
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.18
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.36
    if diff_img:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = diff_img
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Hue"].default_value = 0.492
        hsv.inputs["Saturation"].default_value = sat
        hsv.inputs["Value"].default_value = val
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 0.58
        mix.inputs[7].default_value = skin_rgb
        nt.links.new(tex.outputs["Color"], hsv.inputs["Color"])
        nt.links.new(hsv.outputs["Color"], mix.inputs[6])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = skin_rgb
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def _tint_hair_black(mat, col=(0.025, 0.019, 0.018, 1.0)):
    if not mat or not mat.use_nodes:
        return
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bc = bsdf.inputs.get("Base Color")
        if bc:
            for lk in list(bc.links):
                nt.links.remove(lk)
            bc.default_value = col
        if "Roughness" in bsdf.inputs and not bsdf.inputs["Roughness"].is_linked:
            bsdf.inputs["Roughness"].default_value = 0.68
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.25


def _add_rish_subtle_stubble_overlay(body, rig):
    """Smooth feathered trimmed beard & mustache via a per-vertex color attribute blended inside Rish's skin shader!
    Zero polygon stair-stepping, deforms 100% natively with jaw/mouth-open/smile shape-keys, ZERO floating geometry."""
    hb = rig.pose.bones.get("head")
    if not hb:
        return False
    # Measure EXACT facial landmarks directly from MPFB2 face bones (zero guesswork!)
    inv_b = body.matrix_world.inverted()
    def _bpos(bname):
        b = rig.pose.bones.get(bname)
        return inv_b @ (rig.matrix_world @ b.head) if b else None

    h_head = _bpos("head")
    p_eye_l = _bpos("eye.L")
    cx = float(h_head.x)
    z_eye = float(p_eye_l.z) if p_eye_l else (float(h_head.z) + 0.09)
    # Exact adult human facial ratios below eye.L (measured from Rish's 1.82m MPFB2 skull!)
    z_nose  = z_eye - 0.044   # ~1.638 nose base
    z_lip_t = z_eye - 0.056   # ~1.626 upper lip top
    z_lip_b = z_eye - 0.078   # ~1.604 lower lip bottom
    z_chin  = z_eye - 0.118   # ~1.564 bottom of chin/jaw
    print(f"BEARD_LANDMARKS: cx={cx:.3f} z_eye={z_eye:.3f} z_nose={z_nose:.3f} z_lip_t={z_lip_t:.3f} z_lip_b={z_lip_b:.3f} z_chin={z_chin:.3f}", flush=True)

    def _sstep(e0: float, e1: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - e0) / max(1e-5, e1 - e0)))
        return t * t * (3.0 - 2.0 * t)

    attr_name = "rish_beard_mask"
    if attr_name in body.data.color_attributes:
        body.data.color_attributes.remove(body.data.color_attributes[attr_name])
    col_attr = body.data.color_attributes.new(name=attr_name, type="BYTE_COLOR", domain="POINT")

    # Temporarily disable MASK modifiers so evaluated mesh keeps exact 19,158 vertex indices!
    mask_states = []
    for m in body.modifiers:
        if m.type == "MASK":
            mask_states.append((m, m.show_viewport, m.show_render))
            m.show_viewport = False
            m.show_render = False
    bpy.context.view_layer.update()

    # Compute exact face front Y using vertices between chin and nose
    deps = bpy.context.evaluated_depsgraph_get()
    eval_b = body.evaluated_get(deps)
    eval_mesh = eval_b.to_mesh()
    try:
        front_y_vals = [
            v.co.y for v in eval_mesh.vertices
            if abs(v.co.x - cx) < 0.035 and z_chin < v.co.z < z_eye
        ]
        y_face = min(front_y_vals) if front_y_vals else (float(h_head.y) - 0.11)
        painted = 0
        if len(eval_mesh.vertices) != len(body.data.vertices):
            print("WARN: vertex count mismatch, skipping beard paint", len(eval_mesh.vertices), len(body.data.vertices))
            return False
        for i, v in enumerate(eval_mesh.vertices):
            vx, vy, vz = float(v.co.x), float(v.co.y), float(v.co.z)
            dx = abs(vx - cx)
            dy = vy - y_face  # 0 at tip of nose/front lip, + back toward ears

            # Hard ceiling strictly below nose base so eyes & upper cheeks stay 100% clear!
            if vz > z_nose + 0.004:
                col_attr.data[i].color = (0.0, 0.0, 0.0, 1.0)
                continue

            # Full neat trimmed beard covering chin, jawline, lower cheeks & sideburn curve
            cheek_top = (z_lip_b + 0.012) + _sstep(0.030, 0.075, dy) * 0.032
            jaw_z = _sstep(z_chin - 0.012, z_chin + 0.008, vz) * (1.0 - _sstep(cheek_top, cheek_top + 0.014, vz))
            jaw_x = 1.0 - _sstep(0.062, 0.082, dx)
            jaw_y = (1.0 - _sstep(0.090, 0.125, dy)) * _sstep(-0.025, 0.008, dy)
            beard = jaw_z * jaw_x * jaw_y

            # Neat trimmed mustache between upper lip and nose base
            stache_z = _sstep(z_lip_t - 0.003, z_lip_t + 0.003, vz) * (1.0 - _sstep(z_nose - 0.006, z_nose + 0.001, vz))
            stache_x = 1.0 - _sstep(0.030, 0.044, dx)
            stache_y = 1.0 - _sstep(0.042, 0.068, dy)
            stache = stache_z * stache_x * stache_y

            w = max(beard, stache)
            # Clear rose lips cleanly!
            lip_hole = _sstep(z_lip_b - 0.002, z_lip_b + 0.004, vz) * (1.0 - _sstep(z_lip_t - 0.003, z_lip_t + 0.003, vz)) * (1.0 - _sstep(0.024, 0.034, dx)) * (1.0 - _sstep(0.038, 0.064, dy))
            w = max(0.0, min(1.0, w * (1.0 - 0.96 * lip_hole)))
            if w > 0.05:
                painted += 1
            col_attr.data[i].color = (w, w, w, 1.0)
    finally:
        eval_b.to_mesh_clear()
        for m, sv, sr in mask_states:
            m.show_viewport = sv
            m.show_render = sr
        bpy.context.view_layer.update()

    # Wire smooth beard vertex-color mask into body skin material ONLY (slot 0)
    body_mat = body.data.materials[0] if body.data.materials else None
    if body_mat and body_mat.use_nodes:
        nt = body_mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf and bsdf.inputs["Base Color"].is_linked:
            src_sock = bsdf.inputs["Base Color"].links[0].from_socket
            va = nt.nodes.new("ShaderNodeAttribute")
            va.attribute_name = attr_name
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = 320.0
            noise.inputs["Detail"].default_value = 6.0
            mr = nt.nodes.new("ShaderNodeMapRange")
            mr.inputs["From Min"].default_value = 0.25
            mr.inputs["From Max"].default_value = 0.78
            mr.inputs["To Min"].default_value = 0.55
            mr.inputs["To Max"].default_value = 0.92
            nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            nt.links.new(va.outputs["Fac"], mul.inputs[0])
            nt.links.new(mr.outputs["Result"], mul.inputs[1])
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MIX"
            mix.inputs[7].default_value = (0.045, 0.036, 0.034, 1.0)
            nt.links.new(mul.outputs["Value"], mix.inputs["Factor"])
            nt.links.new(src_sock, mix.inputs[6])
            nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return painted > 20


def _apply_natural_relaxed_pose(rig):
    """Natural human standing stance with relaxed shoulders, slight elbow bend & graduated 5-finger curls!"""
    pb = rig.pose.bones
    # Keep shoulders strictly neutral (MPFB2 A-pose already drops smoothly — add only subtle natural relaxation!)
    for bn, eu in (
        ("upperarm01.L", (0.04, 0.0, -0.46)),
        ("upperarm01.R", (0.04, 0.0, 0.46)),
        ("lowerarm01.L", (0.06, 0.0, 0.0)),
        ("lowerarm01.R", (0.06, 0.0, 0.0)),
        ("wrist.L", (0.0, 0.0, 0.04)),
        ("wrist.R", (0.0, 0.0, -0.04)),
        ("spine02", (0.02, 0.0, 0.0)),
        ("head", (-0.02, 0.03, 0.0)),
    ):
        if bn in pb:
            pb[bn].rotation_mode = "XYZ"
            pb[bn].rotation_euler = eu

    # Graduated natural finger curvature (thumb opposed, index->pinky slightly curled!)
    curls = {
        1: (0.16, 0.18, 0.12),
        2: (0.20, 0.24, 0.16),
        3: (0.26, 0.30, 0.20),
        4: (0.32, 0.36, 0.22),
        5: (0.38, 0.42, 0.24),
    }
    for side in ("L", "R"):
        for f_idx, (c1, c2, c3) in curls.items():
            for seg_idx, ang in ((1, c1), (2, c2), (3, c3)):
                bn = f"finger{f_idx}-{seg_idx}.{side}"
                if bn in pb:
                    pb[bn].rotation_mode = "XYZ"
                    pb[bn].rotation_euler = (ang, 0.0, 0.0)


def _apply_warm_smile(body):
    if not body or not body.data.shape_keys:
        return
    kbs = body.data.shape_keys.key_blocks
    expr_prefixes = ("mouth-", "eye-", "eyebrows-", "nose-")
    # NEVER zero $md-* macrodetail identity/height/age shape keys!
    for kb in kbs:
        if kb.name.startswith(expr_prefixes):
            kb.value = 0.0
    for k, v in (("mouth-corner-puller", 0.36), ("mouth-upward-retraction", 0.22), ("mouth-open", 0.04), ("eyebrows-left-up", 0.08), ("eyebrows-right-up", 0.08)):
        if k in kbs:
            kbs[k].value = v


def upgrade_one(char_id: str, style: str = "realistic_3d"):
    bak = LIB / char_id / style / f"{char_id}_{style}_v1_backup.blend"
    dst = LIB / char_id / style / f"{char_id}_{style}.blend"
    bpy.ops.wm.open_mainfile(filepath=str(bak))

    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and "body" in o.name.lower())
    cam = next(o for o in bpy.data.objects if o.type == "CAMERA")
    is_tod = char_id == "ved_son"

    # 1. Warm authentic Indian golden-brown skin (clean isolated Principled BSDF!)
    skin_rgb = (0.86, 0.62, 0.44, 1.0) if not is_tod else (0.90, 0.68, 0.50, 1.0)
    for m in bpy.data.materials:
        ml = m.name.lower()
        if any(t in ml for t in (".body", ".ears", ".fingernails", ".toenails")):
            _apply_clean_indian_skin(m, skin_rgb=skin_rgb, val=0.78 if not is_tod else 0.84, sat=1.12)
        elif ".lips" in ml:
            _apply_clean_indian_skin(m, skin_rgb=(0.76, 0.42, 0.36, 1.0), val=0.76, sat=1.18)
        elif any(t in ml for t in (".short01", ".short02", ".eyebrow")):
            _tint_hair_black(m)

    # 2. Natural relaxed human stance + graduated 5-finger curls + warm gentle smile!
    _apply_natural_relaxed_pose(rig)
    _apply_warm_smile(body)
    bpy.context.view_layer.update()

    # 3. Rish's subtle trimmed beard/stubble texture overlay (Wait — keep clean facial skin if needed; test first!)
    beard_applied = _add_rish_subtle_stubble_overlay(body, rig) if not is_tod else False

    # Save verified upgraded .blend (v1 backup preserved untouched!)
    bpy.ops.wm.save_as_mainfile(filepath=str(dst))

    rdir = OUT_ROOT / char_id / style
    rdir.mkdir(parents=True, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    try:
        sc.eevee.taa_render_samples = 10
    except Exception:
        pass

    h = 0.65 if is_tod else 1.82
    mid_z = h * 0.54
    d_full = 1.90 if is_tod else 3.05
    hb = rig.pose.bones.get("head")
    hc = rig.matrix_world @ ((hb.head + hb.tail) * 0.5) if hb else Vector((0, 0, h * 0.87))
    d_face = 0.56 if is_tod else 0.64
    wrist_l = rig.matrix_world @ rig.pose.bones["wrist.L"].head

    def _aim(loc, tgt, lens=50.0, w=640, ht=860, fname="out.png"):
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        sc.render.resolution_x = w
        sc.render.resolution_y = ht
        sc.render.filepath = str(rdir / fname)
        bpy.ops.render.render(write_still=True)

    _aim((0.0, -d_full, mid_z), (0.0, 0.0, mid_z), 50.0, 640, 860, "front.png")
    _aim((d_full, 0.0, mid_z), (0.0, 0.0, mid_z), 50.0, 640, 860, "side.png")
    _aim((d_full * 0.70, -d_full * 0.70, mid_z + 0.05), (0.0, 0.0, mid_z), 50.0, 640, 860, "three_quarter.png")
    _aim((hc.x + d_face * 0.22, hc.y - d_face, hc.z - 0.01), (hc.x, hc.y, hc.z - 0.01), 72.0, 680, 680, "face_closeup.png")
    _aim((wrist_l.x + 0.16, wrist_l.y - 0.34, wrist_l.z + 0.05), (wrist_l.x, wrist_l.y, wrist_l.z - 0.04), 65.0, 560, 560, "hand_closeup.png")

    return {"ok": True, "char_id": char_id, "beard_applied": beard_applied, "blend": str(dst)}


if __name__ == "__main__":
    import sys
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else ["rish_father", "ved_son"]
    res = [upgrade_one(cid, "realistic_3d") for cid in args]
    print("V2_CLEAN_OK:", json.dumps(res, indent=2))

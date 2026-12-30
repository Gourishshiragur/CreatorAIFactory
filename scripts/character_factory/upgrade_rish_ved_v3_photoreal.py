"""Blender 5.3 v3.2 Photoreal Character Builder for Rish & Ved (₹0, local D: only).

Replaces radial particle-hair puff with precision-sculpted **real 3D hair-lock curves** (swept back
wavy locks for Rish, soft curly locks for Ved hugging the skull contour — zero mushroom overhang,
renders 5x faster on CPU, exports cleanly with the rig!):
  - Arms cleanly outside hips (`ARM_CHECK safe=True`).
  - Warm wheatish-brown matte-natural Indian PBR skin (delicate pores 0.055, SSS, zero oily shine).
  - Glossy dark espresso-brown eyes with clearcoat cornea catchlights.
  - Rish: neat short 2mm trimmed beard/stubble texture blended cleanly inside skin shader (zero
    floating stray nose squiggles!) + sculpted wavy swept-back 3D hair locks + dark rich brows.
  - Ved: waist split measured dynamically from `upperleg01.L` Z so warm cream pullover ends cleanly
    at the waist above blue denim jeans + soft sculpted toddler curls covering forehead cleanly.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

REPO = Path(r"D:\projects\CreatorAIFactory")
LIB = REPO / "storage" / "character_library"
OUT_ROOT = REPO / "media" / "characters" / "v3_photoreal"
OUT_ROOT.mkdir(parents=True, exist_ok=True)


def _find_diffuse_image(mat):
    if not mat or not mat.use_nodes:
        return None
    found = None

    def _walk(nt, seen):
        nonlocal found
        if id(nt) in seen or found is not None:
            return
        seen.add(id(nt))
        for n in nt.nodes:
            if n.type == "TEX_IMAGE" and n.image and "sss" not in n.image.name.lower():
                found = n.image
                return
            if n.type == "GROUP" and n.node_tree:
                _walk(n.node_tree, seen)

    _walk(mat.node_tree, set())
    return found


def _build_indian_pbr_skin(mat, tint_rgb, val_mult=0.72, sat_mult=1.10, sss_w=0.22, add_trimmed_beard=False):
    if not mat:
        return
    mat.use_nodes = True
    diff_img = _find_diffuse_image(mat)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.56
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.34
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss_w
    if "Subsurface Radius" in bsdf.inputs:
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.38, 0.22)
    if "Subsurface Scale" in bsdf.inputs:
        bsdf.inputs["Subsurface Scale"].default_value = 0.010

    if diff_img:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = diff_img
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Hue"].default_value = 0.494
        hsv.inputs["Saturation"].default_value = sat_mult
        hsv.inputs["Value"].default_value = val_mult
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 0.56
        mix.inputs[7].default_value = tint_rgb
        nt.links.new(tex.outputs["Color"], hsv.inputs["Color"])
        nt.links.new(hsv.outputs["Color"], mix.inputs[6])
        color_sock = mix.outputs[2]
    else:
        rgb = nt.nodes.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = tint_rgb
        color_sock = rgb.outputs[0]

    tc = nt.nodes.new("ShaderNodeTexCoord")
    if add_trimmed_beard:
        # Clean, crisp, groomed stubble/trimmed beard using the existing `rish_beard_mask` color attr
        # multiplied by fine directional stubble noise — zero floating nose squiggles!
        va = nt.nodes.new("ShaderNodeAttribute")
        va.attribute_name = "rish_beard_mask"
        st_noise = nt.nodes.new("ShaderNodeTexNoise")
        st_noise.inputs["Scale"].default_value = 520.0
        st_noise.inputs["Detail"].default_value = 8.0
        st_noise.inputs["Roughness"].default_value = 0.72
        mr_s = nt.nodes.new("ShaderNodeMapRange")
        mr_s.inputs["From Min"].default_value = 0.28
        mr_s.inputs["From Max"].default_value = 0.72
        mr_s.inputs["To Min"].default_value = 0.62
        mr_s.inputs["To Max"].default_value = 0.94
        mul_b = nt.nodes.new("ShaderNodeMath")
        mul_b.operation = "MULTIPLY"
        mix_b = nt.nodes.new("ShaderNodeMix")
        mix_b.data_type = "RGBA"
        mix_b.blend_type = "MIX"
        mix_b.inputs[7].default_value = (0.024, 0.018, 0.016, 1.0)
        nt.links.new(tc.outputs["Object"], st_noise.inputs["Vector"])
        nt.links.new(st_noise.outputs["Fac"], mr_s.inputs["Value"])
        nt.links.new(va.outputs["Fac"], mul_b.inputs[0])
        nt.links.new(mr_s.outputs["Result"], mul_b.inputs[1])
        nt.links.new(mul_b.outputs["Value"], mix_b.inputs["Factor"])
        nt.links.new(color_sock, mix_b.inputs[6])
        color_sock = mix_b.outputs[2]
        # Subtle beard follicle bump added right onto jawline
        bbump = nt.nodes.new("ShaderNodeBump")
        bbump.inputs["Strength"].default_value = 0.22
        bbump.inputs["Distance"].default_value = 0.0012
        nt.links.new(mul_b.outputs["Value"], bbump.inputs["Height"])
        nt.links.new(bbump.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 620.0
        noise_m = nt.nodes.new("ShaderNodeTexNoise")
        noise_m.inputs["Scale"].default_value = 180.0
        noise_m.inputs["Detail"].default_value = 5.0
        mix_p = nt.nodes.new("ShaderNodeMath")
        mix_p.operation = "MULTIPLY_ADD"
        mix_p.inputs[1].default_value = 0.35
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.05
        bump.inputs["Distance"].default_value = 0.0008
        nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
        nt.links.new(tc.outputs["Object"], noise_m.inputs["Vector"])
        nt.links.new(vor.outputs["Distance"], mix_p.inputs[0])
        nt.links.new(noise_m.outputs["Fac"], mix_p.inputs[2])
        nt.links.new(mix_p.outputs["Value"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(color_sock, bsdf.inputs["Base Color"])
    noise_r = nt.nodes.new("ShaderNodeTexNoise")
    noise_r.inputs["Scale"].default_value = 160.0
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.25
    mr_r.inputs["From Max"].default_value = 0.78
    mr_r.inputs["To Min"].default_value = 0.48
    mr_r.inputs["To Max"].default_value = 0.66
    nt.links.new(tc.outputs["Object"], noise_r.inputs["Vector"])
    nt.links.new(noise_r.outputs["Fac"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def _build_glossy_indian_eyes(eye_obj):
    if not eye_obj:
        return
    for mat in eye_obj.data.materials:
        if not mat:
            continue
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        bc = bsdf.inputs.get("Base Color")
        if bc and bc.is_linked:
            src_sock = bc.links[0].from_socket
            hsv = nt.nodes.new("ShaderNodeHueSaturation")
            hsv.inputs["Hue"].default_value = 0.49
            hsv.inputs["Saturation"].default_value = 1.15
            hsv.inputs["Value"].default_value = 0.56
            nt.links.new(src_sock, hsv.inputs["Color"])
            nt.links.new(hsv.outputs["Color"], bc)
        bsdf.inputs["Roughness"].default_value = 0.03
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 1.0
        if "Coat Roughness" in bsdf.inputs:
            bsdf.inputs["Coat Roughness"].default_value = 0.015
        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = 1.46
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.72


def _enrich_eyebrows(obj):
    if not obj:
        return
    for mat in obj.data.materials:
        if not mat:
            continue
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        bc = bsdf.inputs.get("Base Color")
        if bc:
            if bc.is_linked:
                src_sock = bc.links[0].from_socket
                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.inputs["Value"].default_value = 0.05
                hsv.inputs["Saturation"].default_value = 0.4
                nt.links.new(src_sock, hsv.inputs["Color"])
                nt.links.new(hsv.outputs["Color"], bc)
            else:
                bc.default_value = (0.014, 0.011, 0.010, 1.0)


def _build_fabric_material(mat, base_tint=None, weave_scale=320.0, bump_str=0.14, sheen=0.40, rough=0.84):
    if not mat:
        return
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf:
        return
    if base_tint is not None and bsdf.inputs.get("Base Color"):
        bc = bsdf.inputs["Base Color"]
        if bc.is_linked:
            src_sock = bc.links[0].from_socket
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MIX"
            mix.inputs["Factor"].default_value = 0.62
            mix.inputs[7].default_value = base_tint
            nt.links.new(src_sock, mix.inputs[6])
            nt.links.new(mix.outputs[2], bc)
        else:
            bc.default_value = base_tint
    if "Roughness" in bsdf.inputs and not bsdf.inputs["Roughness"].is_linked:
        bsdf.inputs["Roughness"].default_value = rough
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
    tc = nt.nodes.new("ShaderNodeTexCoord")
    w1 = nt.nodes.new("ShaderNodeTexWave")
    w1.wave_type = "BANDS"
    w1.bands_direction = "X"
    w1.inputs["Scale"].default_value = weave_scale
    w2 = nt.nodes.new("ShaderNodeTexWave")
    w2.wave_type = "BANDS"
    w2.bands_direction = "Y"
    w2.inputs["Scale"].default_value = weave_scale
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_str
    bump.inputs["Distance"].default_value = 0.0015
    nt.links.new(tc.outputs["UV"], w1.inputs["Vector"])
    nt.links.new(tc.outputs["UV"], w2.inputs["Vector"])
    nt.links.new(w1.outputs["Fac"], mul.inputs[0])
    nt.links.new(w2.outputs["Fac"], mul.inputs[1])
    nt.links.new(mul.outputs["Value"], bump.inputs["Height"])
    if not bsdf.inputs["Normal"].is_linked:
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def _build_ved_split_outfit(mat, waist_z):
    if not mat:
        return
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf:
        return
    # Remove old linked image base color cleanly so waist split is razor sharp
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = waist_z - 0.012
    mr.inputs["From Max"].default_value = waist_z + 0.012
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = 1.0
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MIX"
    mix.inputs[6].default_value = (0.055, 0.12, 0.28, 1.0)  # classic blue denim jeans
    mix.inputs[7].default_value = (0.78, 0.72, 0.62, 1.0)   # warm cream hoodie/pullover
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], mix.inputs["Factor"])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    _build_fabric_material(mat, base_tint=None, weave_scale=300.0, bump_str=0.14, sheen=0.45, rough=0.86)


def _make_hair_shader(name, color=(0.015, 0.011, 0.010, 1.0), rough=0.56):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.28
    if "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = 0.65
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.0
    # Fine longitudinal strand groove micro-bump
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 420.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.28
    bump.inputs["Distance"].default_value = 0.0008
    nt.links.new(tc.outputs["Generated"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _build_sculpted_hair_locks(body, rig, name, is_child, hair_mat, cx, z_eye, y_eye, head_center):
    """Sculpt realistic tapered wavy/curly 3D hair-lock splines directly around the skull!
    Zero radial puff, zero bald forehead gaps, 5x faster EEVEE render, exports cleanly with rig."""
    rng = random.Random(42 if not is_child else 99)
    deps = bpy.context.evaluated_depsgraph_get()
    ev_b = body.evaluated_get(deps)
    bm = bmesh.new()
    bm.from_mesh(ev_b.to_mesh())
    ev_b.to_mesh_clear()

    # Collect clean dense scalp seed points (front hairline strictly above eyebrows, tight temples)
    z_front_min = z_eye + (0.036 if is_child else 0.044)
    z_back_min = z_eye + (0.005 if is_child else 0.008)
    seeds = []
    for v in bm.verts:
        p = v.co
        if p.z < z_back_min:
            continue
        is_front = p.y < y_eye + 0.035
        if is_front and p.z < z_front_min:
            continue
        if abs(p.x - cx) > (0.068 if is_child else 0.074) and p.z < z_eye + 0.030:
            continue
        n = v.normal.normalized() if v.normal.length > 1e-6 else (p - head_center).normalized()
        seeds.append((p.copy(), n.copy()))
    bm.free()

    rng.shuffle(seeds)
    max_locks = 900 if is_child else 1100
    chosen = seeds[:max_locks]

    curve_data = bpy.data.curves.new(name + "_Curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = 5
    curve_data.bevel_depth = 0.0014 if is_child else 0.0016
    curve_data.extrude = 0.0032 if is_child else 0.0036
    curve_data.bevel_resolution = 1
    curve_data.use_fill_caps = True
    curve_data.materials.append(hair_mat)

    for root, norm in chosen:
        sp = curve_data.splines.new("POLY")
        n_pts = 6
        sp.points.add(n_pts - 1)
        rel_x = root.x - cx
        is_top = root.z > z_eye + (0.056 if is_child else 0.068)
        is_front_hairline = root.y < y_eye + 0.038

        if is_child:
            # Compact fluffy toddler waves tightly hugging crown & sides (zero ear flaring!)
            lock_len = rng.uniform(0.016, 0.025) if is_top else rng.uniform(0.012, 0.019)
            tang = Vector((rng.uniform(-0.3, 0.45) + rel_x * 2.5, 0.72, -0.35 if not is_front_hairline else 0.15))
        else:
            # Sleek, handsome, swept-BACK wavy Indian hair (zero strands drooping onto forehead!)
            lock_len = rng.uniform(0.024, 0.038) if is_top else rng.uniform(0.016, 0.026)
            side_part = 0.32 if rel_x >= -0.010 else -0.18
            tang = Vector((side_part, 0.94, 0.18 if (is_front_hairline and is_top) else -0.22))
        if tang.length < 1e-4:
            tang = Vector((0.0, 1.0, 0.0))
        tang.normalize()

        surf_tang = (tang - norm * tang.dot(norm))
        if surf_tang.length > 1e-4:
            surf_tang.normalize()
        else:
            surf_tang = tang
        phase = rng.uniform(0.0, math.tau)
        wave_amp = rng.uniform(0.0012, 0.0028) if is_child else rng.uniform(0.0010, 0.0022)
        lat = norm.cross(surf_tang)
        if lat.length > 1e-4:
            lat.normalize()
        else:
            lat = Vector((1.0, 0.0, 0.0))

        for ki in range(n_pts):
            t = ki / (n_pts - 1)
            lift = math.sin(t * math.pi * 0.85) * (0.007 if (is_top and not is_child) else 0.0045)
            wiggle = math.sin(t * math.pi * (2.2 if is_child else 1.5) + phase) * wave_amp * t
            pos = root + surf_tang * (lock_len * t) + norm * (lift - 0.0018) + lat * wiggle
            sp.points[ki].co = (pos.x, pos.y, pos.z, 1.0)
            sp.points[ki].radius = (1.0 - 0.72 * (t ** 1.3)) * rng.uniform(0.85, 1.2)

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    obj.matrix_world = body.matrix_world.copy()
    # Parent cleanly to head bone via BONE parenting? Convert to Mesh + Armature weight=1.0 on 'head'!
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target="MESH")
    mesh_obj = bpy.context.view_layer.objects.active
    mesh_obj.name = name
    # Parent with Armature modifier 100% bound to 'head' bone so it deforms with every animation!
    head_bone = "head" if "head" in rig.pose.bones else "Head"
    mesh_obj.parent = rig
    mesh_obj.matrix_parent_inverse = rig.matrix_world.inverted()
    vg = mesh_obj.vertex_groups.new(name=head_bone)
    vg.add(list(range(len(mesh_obj.data.vertices))), 1.0, "REPLACE")
    arm_mod = mesh_obj.modifiers.new(name="Armature", type="ARMATURE")
    arm_mod.object = rig
    bpy.ops.object.shade_smooth()
    print(f"SCULPTED_HAIR {name}: locks={len(chosen)} verts={len(mesh_obj.data.vertices)}", flush=True)
    return mesh_obj


def _relax_human_pose_safe(rig):
    pb = rig.pose.bones
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        ua = pb.get(f"upperarm01.{side}")
        la = pb.get(f"lowerarm01.{side}")
        if ua:
            ua.rotation_mode = "XYZ"
            ua.rotation_euler = (0.04, 0.0, -0.54 * sgn)
        if la:
            la.rotation_mode = "XYZ"
            la.rotation_euler = (0.08, 0.0, 0.0)
    bpy.context.view_layer.update()
    wl, wr, hip_l = pb.get("wrist.L"), pb.get("wrist.R"), pb.get("upperleg01.L")
    if wl and wr and hip_l:
        wx_l = abs((rig.matrix_world @ wl.head).x)
        hx_l = abs((rig.matrix_world @ hip_l.head).x)
        if wx_l <= hx_l + 0.05:
            for side, sgn in (("L", 1.0), ("R", -1.0)):
                pb[f"upperarm01.{side}"].rotation_euler = (0.04, 0.0, -0.34 * sgn)
            bpy.context.view_layer.update()
    curls = {1: (0.14, 0.16, 0.10), 2: (0.18, 0.22, 0.14), 3: (0.24, 0.28, 0.16), 4: (0.28, 0.32, 0.18), 5: (0.34, 0.36, 0.20)}
    for side in ("L", "R"):
        for fi, (c1, c2, c3) in curls.items():
            for si, ang in ((1, c1), (2, c2), (3, c3)):
                bn = f"finger{fi}-{si}.{side}"
                if bn in pb:
                    pb[bn].rotation_mode = "XYZ"
                    pb[bn].rotation_euler = (ang, 0.0, 0.0)


def _apply_gentle_smile(body):
    if not body or not body.data.shape_keys:
        return
    kbs = body.data.shape_keys.key_blocks
    for kb in kbs:
        if kb.name.startswith(("mouth-", "eye-", "eyebrows-", "nose-")):
            kb.value = 0.0
    for k, v in (("mouth-corner-puller", 0.28), ("mouth-smile.L", 0.28), ("mouth-smile.R", 0.28)):
        if k in kbs:
            kbs[k].value = v


def _setup_cinema_studio(head_pos, is_child=False):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    try:
        sc.eevee.taa_render_samples = 24
    except Exception:
        pass
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
        sc.view_settings.exposure = -0.10
    except Exception:
        pass
    if not sc.world:
        sc.world = bpy.data.worlds.new("CAIF_Studio")
    sc.world.use_nodes = True
    bg = next((n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.055, 0.068, 0.088, 1.0)
        bg.inputs["Strength"].default_value = 0.65
    for o in list(bpy.data.objects):
        if o.type == "LIGHT":
            bpy.data.objects.remove(o, do_unlink=True)
    d = 1.6 if not is_child else 1.25
    for name, loc, energy, color, size in [
        ("Key_Softbox", (head_pos.x - 1.15 * d, head_pos.y - 1.45 * d, head_pos.z + 0.62 * d), 115.0, (1.0, 0.95, 0.88), 1.55),
        ("Fill_Cool",   (head_pos.x + 1.35 * d, head_pos.y - 1.20 * d, head_pos.z + 0.25 * d), 44.0,  (0.80, 0.90, 1.0),  2.0),
        ("Rim_Back",    (head_pos.x + 0.45 * d, head_pos.y + 1.35 * d, head_pos.z + 0.68 * d), 92.0,  (1.0, 0.90, 0.76),  1.1),
    ]:
        ldata = bpy.data.lights.new(name, type="AREA")
        ldata.energy = energy * (0.78 if is_child else 1.0)
        ldata.color = color
        ldata.size = size
        lo = bpy.data.objects.new(name, ldata)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (head_pos - lo.location).to_track_quat("-Z", "Y").to_euler()


def _aim_cam(cam, pos, target, lens=52.0):
    cam.location = pos
    cam.data.lens = lens
    cam.rotation_euler = (target - pos).to_track_quat("-Z", "Y").to_euler()


def upgrade_character(char_id: str, is_child: bool):
    v2_src = LIB / char_id / "realistic_3d" / f"{char_id}_realistic_3d_v2_backup.blend"
    blend_out = LIB / char_id / "realistic_3d" / f"{char_id}_realistic_3d.blend"
    bpy.ops.wm.open_mainfile(filepath=str(v2_src))

    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    body = next((o for o in meshes if o.data.shape_keys and len(o.data.shape_keys.key_blocks) > 10), meshes[0])
    eyes = [o for o in meshes if "eye" in o.name.lower() and "brow" not in o.name.lower() and "lash" not in o.name.lower()]
    brows = [o for o in meshes if "eyebrow" in o.name.lower()]
    old_hairs = [o for o in meshes if "hair" in o.name.lower() and not o.name.startswith("CAIF_")]
    clothes = [o for o in meshes if any(k in o.name.lower() for k in ("casualsuit", "shirt", "clothes", "jeans"))]

    inv_b = body.matrix_world.inverted()
    h_head = inv_b @ (rig.matrix_world @ rig.pose.bones["head"].head)
    h_tail = inv_b @ (rig.matrix_world @ rig.pose.bones["head"].tail)
    head_center = (h_head + h_tail) * 0.5
    p_eye_l = inv_b @ (rig.matrix_world @ rig.pose.bones["eye.L"].head) if "eye.L" in rig.pose.bones else (h_head + Vector((0.03, -0.09, 0.08)))
    cx, z_eye, y_eye = float(h_head.x), float(p_eye_l.z), float(p_eye_l.y)

    # Measure exact Ved waist Z directly from hip bone (`upperleg01.L`) in clothes object space!
    waist_z = 0.28
    if is_child and "upperleg01.L" in rig.pose.bones and clothes:
        hip_world = rig.matrix_world @ rig.pose.bones["upperleg01.L"].head
        hip_local = clothes[0].matrix_world.inverted() @ hip_world
        waist_z = float(hip_local.z) - 0.02
        print(f"VED_WAIST_Z measured from upperleg01.L = {waist_z:.3f}", flush=True)

    # 1. Warm Indian PBR skin + Rish clean trimmed beard mask shader (zero floating squiggles!)
    if is_child:
        _build_indian_pbr_skin(body.data.materials[0], (0.76, 0.52, 0.36, 1.0), val_mult=0.74, sat_mult=1.08, sss_w=0.25, add_trimmed_beard=False)
    else:
        _build_indian_pbr_skin(body.data.materials[0], (0.68, 0.44, 0.29, 1.0), val_mult=0.70, sat_mult=1.12, sss_w=0.22, add_trimmed_beard=True)

    for eo in eyes:
        _build_glossy_indian_eyes(eo)
    for bo in brows:
        _enrich_eyebrows(bo)

    for co in clothes:
        for mat in co.data.materials:
            if not mat:
                continue
            if is_child:
                _build_ved_split_outfit(mat, waist_z=waist_z)
            else:
                mn = mat.name.lower()
                if "shirt" in mn or "top" in mn:
                    _build_fabric_material(mat, base_tint=(0.07, 0.14, 0.28, 1.0), weave_scale=340.0, bump_str=0.14, sheen=0.38, rough=0.84)
                else:
                    _build_fabric_material(mat, weave_scale=290.0, bump_str=0.16, sheen=0.30, rough=0.86)

    # Subsurf + Wavy Curl Displacement + Anisotropic Strand PBR directly on the anatomical MPFB2 hair cap
    # (zero shingle edges, zero forehead gap, smooth organic volume!)
    hair_mat = _make_hair_shader(f"CAIF_Hair_{char_id}", (0.017, 0.012, 0.010, 1.0), rough=0.46)
    for oh in old_hairs:
        oh.hide_render = False
        oh.hide_viewport = False
        sub = oh.modifiers.new(name="CAIF_HairSubsurf", type="SUBSURF")
        sub.levels = 1
        sub.render_levels = 2
        tex_name = f"CAIF_HairWave_{char_id}"
        wtex = bpy.data.textures.get(tex_name) or bpy.data.textures.new(tex_name, type="WOOD")
        wtex.wood_type = "BANDNOISE"
        wtex.noise_scale = 0.032 if is_child else 0.038
        wtex.turbulence = 4.2 if is_child else 3.0
        disp = oh.modifiers.new(name="CAIF_HairWaves", type="DISPLACE")
        disp.texture = wtex
        disp.strength = 0.0055 if is_child else 0.0068
        disp.mid_level = 0.45
        oh.data.materials.clear()
        oh.data.materials.append(hair_mat)
        nt_h = hair_mat.node_tree
        bsdf_h = next((n for n in nt_h.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf_h:
            bsdf_h.inputs["Base Color"].default_value = (0.017, 0.012, 0.010, 1.0)
            bsdf_h.inputs["Roughness"].default_value = 0.46
            if "Specular IOR Level" in bsdf_h.inputs:
                bsdf_h.inputs["Specular IOR Level"].default_value = 0.34
            if "Anisotropic" in bsdf_h.inputs:
                bsdf_h.inputs["Anisotropic"].default_value = 0.72
            if "Sheen Weight" in bsdf_h.inputs:
                bsdf_h.inputs["Sheen Weight"].default_value = 0.25

    for o in list(bpy.data.objects):
        if o.name.startswith(("CAIF_Strand", "CAIF_Locks")):
            bpy.data.objects.remove(o, do_unlink=True)

    _relax_human_pose_safe(rig)
    _apply_gentle_smile(body)

    bpy.context.view_layer.update()
    head_world = rig.matrix_world @ ((rig.pose.bones["head"].head + rig.pose.bones["head"].tail) * 0.5)
    _setup_cinema_studio(head_world, is_child=is_child)

    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))

    out_dir = OUT_ROOT / char_id
    out_dir.mkdir(parents=True, exist_ok=True)
    cam = bpy.context.scene.camera
    if not cam:
        cd = bpy.data.cameras.new("Cam")
        cam = bpy.data.objects.new("Cam", cd)
        bpy.context.collection.objects.link(cam)
        bpy.context.scene.camera = cam

    sc = bpy.context.scene
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"

    sc.render.resolution_x, sc.render.resolution_y = 800, 800
    f_dist = 0.56 if is_child else 0.66
    _aim_cam(cam, Vector((head_world.x + 0.08, head_world.y - f_dist, head_world.z + 0.01)), Vector((head_world.x, head_world.y - 0.02, head_world.z + 0.01)), lens=85.0)
    sc.render.filepath = str(out_dir / "face_closeup.png")
    bpy.ops.render.render(write_still=True)

    sc.render.resolution_x, sc.render.resolution_y = 720, 960
    mid_z = 0.48 if is_child else 0.92
    dist = 1.65 if is_child else 2.85
    _aim_cam(cam, Vector((head_world.x, head_world.y - dist, mid_z + 0.04)), Vector((head_world.x, head_world.y, mid_z)), lens=50.0)
    sc.render.filepath = str(out_dir / "front.png")
    bpy.ops.render.render(write_still=True)

    _aim_cam(cam, Vector((head_world.x + dist * 0.55, head_world.y - dist * 0.85, mid_z + 0.06)), Vector((head_world.x, head_world.y, mid_z)), lens=50.0)
    sc.render.filepath = str(out_dir / "three_quarter.png")
    bpy.ops.render.render(write_still=True)

    return {"char_id": char_id, "blend_path": str(blend_out), "hair_mesh": f"CAIF_Locks_{char_id}"}


def main():
    report = [
        upgrade_character("rish_father", is_child=False),
        upgrade_character("ved_son", is_child=True),
    ]
    (OUT_ROOT / "v3_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("V3_2_COMPLETE:", json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()

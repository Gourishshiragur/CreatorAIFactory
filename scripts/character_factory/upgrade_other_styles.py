"""Upgrade stylised_3d, clay_3d, and cartoon_2d packs to match the Rish & Ved reference board wardrobes,
warm Indian skin tones, matte black hair, relaxed lowered arms, and fix cartoon_2d viseme camera aim!
Runs strictly inside D:\\projects\\CreatorAIFactory on ₹0 local Blender 5.3.1."""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import bpy
from mathutils import Vector

REPO = Path(r"D:\projects\CreatorAIFactory")
LIB = REPO / "storage" / "character_library"
OUT_ROOT = REPO / "media" / "characters" / "v2_upgraded"
OUT_ROOT.mkdir(parents=True, exist_ok=True)


def _split_top_bottom_shader(mat, top_rgb, bot_rgb, waist_z: float, stripe_red_white=False, clay_bump=False, cel=False):
    """Replace monochrome jumpsuit material with clean waist-split top/pants shader matching the reference board!"""
    if not mat:
        return
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.78 if clay_bump else (0.62 if not cel else 0.90)
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.14 if clay_bump else 0.25

    texc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(texc.outputs["Object"], sep.inputs["Vector"])

    # Soft smooth waist transition (top shirt vs pants/shorts)
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.clamp = True
    mr.inputs["From Min"].default_value = waist_z - 0.015
    mr.inputs["From Max"].default_value = waist_z + 0.015
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])

    if stripe_red_white:
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "Z"
        wave.inputs["Scale"].default_value = 16.0
        wave.inputs["Distortion"].default_value = 0.2
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "CONSTANT"
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (0.78, 0.16, 0.14, 1.0)
        ramp.color_ramp.elements[1].position = 0.50
        ramp.color_ramp.elements[1].color = (0.95, 0.94, 0.92, 1.0)
        nt.links.new(texc.outputs["Object"], wave.inputs["Vector"])
        nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
        top_sock = ramp.outputs["Color"]
    else:
        top_node = nt.nodes.new("ShaderNodeRGB")
        top_node.outputs[0].default_value = top_rgb
        top_sock = top_node.outputs[0]

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MIX"
    mix.inputs[6].default_value = bot_rgb
    nt.links.new(mr.outputs["Result"], mix.inputs["Factor"])
    nt.links.new(top_sock, mix.inputs[7])

    if cel:
        # Clean stylized shading feed into Principled BSDF (keeps Grease/Freestyle ink outlines intact!)
        bsdf.inputs["Roughness"].default_value = 0.88
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    else:
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])

    if clay_bump:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 85.0
        noise.inputs["Detail"].default_value = 5.0
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.16
        bump.inputs["Distance"].default_value = 0.002
        nt.links.new(texc.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def _tint_skin_simple(mat, rgb, clay=False):
    if not mat:
        return
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf:
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    # Disconnect shared group texture if present -> clean warm matte tone for stylised/clay/2D
    for lk in list(bsdf.inputs["Base Color"].links):
        nt.links.remove(lk)
    bsdf.inputs["Base Color"].default_value = rgb
    bsdf.inputs["Roughness"].default_value = 0.68 if clay else 0.56
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.18 if clay else 0.30


def _tint_hair_matte_black(mat):
    if not mat:
        return
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        for lk in list(bsdf.inputs["Base Color"].links):
            nt.links.remove(lk)
        bsdf.inputs["Base Color"].default_value = (0.025, 0.020, 0.018, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.68


def _tint_shoes(mat, rgb):
    if not mat:
        return
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        for lk in list(bsdf.inputs["Base Color"].links):
            nt.links.remove(lk)
        bsdf.inputs["Base Color"].default_value = rgb
        bsdf.inputs["Roughness"].default_value = 0.62


def _apply_relaxed_pose(rig):
    pb = rig.pose.bones
    for bn, eu in (
        ("upperarm01.L", (0.04, 0.0, -0.46)),
        ("upperarm01.R", (0.04, 0.0, 0.46)),
        ("lowerarm01.L", (0.06, 0.0, 0.0)),
        ("lowerarm01.R", (0.06, 0.0, 0.0)),
        ("head", (-0.02, 0.03, 0.0)),
    ):
        if bn in pb:
            pb[bn].rotation_mode = "XYZ"
            pb[bn].rotation_euler = eu
    curls = {1: (0.16, 0.18, 0.12), 2: (0.20, 0.24, 0.16), 3: (0.26, 0.30, 0.20), 4: (0.32, 0.36, 0.22), 5: (0.38, 0.42, 0.24)}
    for side in ("L", "R"):
        for f_idx, (c1, c2, c3) in curls.items():
            for seg_idx, ang in ((1, c1), (2, c2), (3, c3)):
                bn = f"finger{f_idx}-{seg_idx}.{side}"
                if bn in pb:
                    pb[bn].rotation_mode = "XYZ"
                    pb[bn].rotation_euler = (ang, 0.0, 0.0)


SPECS = {
    ("rish_father", "stylised_3d"): {"waist_z": 1.02, "top": (0.10, 0.20, 0.36, 1.0), "bot": (0.64, 0.52, 0.36, 1.0), "shoe": (0.90, 0.90, 0.88, 1.0), "skin": (0.66, 0.43, 0.28, 1.0), "clay": False, "cel": False, "stripe": False},
    ("rish_father", "clay_3d"):     {"waist_z": 1.02, "top": (0.13, 0.38, 0.36, 1.0), "bot": (0.62, 0.50, 0.34, 1.0), "shoe": (0.28, 0.16, 0.10, 1.0), "skin": (0.68, 0.44, 0.29, 1.0), "clay": True,  "cel": False, "stripe": False},
    ("rish_father", "cartoon_2d"):  {"waist_z": 1.02, "top": (0.16, 0.36, 0.64, 1.0), "bot": (0.10, 0.16, 0.28, 1.0), "shoe": (0.30, 0.18, 0.11, 1.0), "skin": (0.72, 0.48, 0.33, 1.0), "clay": False, "cel": True,  "stripe": False},
    ("ved_son",     "stylised_3d"): {"waist_z": 0.25, "top": (0.86, 0.62, 0.12, 1.0), "bot": (0.14, 0.28, 0.48, 1.0), "shoe": (0.92, 0.92, 0.92, 1.0), "skin": (0.72, 0.48, 0.34, 1.0), "clay": False, "cel": False, "stripe": False},
    ("ved_son",     "clay_3d"):     {"waist_z": 0.25, "top": (0.72, 0.20, 0.14, 1.0), "bot": (0.14, 0.28, 0.48, 1.0), "shoe": (0.58, 0.18, 0.14, 1.0), "skin": (0.74, 0.50, 0.35, 1.0), "clay": True,  "cel": False, "stripe": False},
    ("ved_son",     "cartoon_2d"):  {"waist_z": 0.25, "top": (0.78, 0.16, 0.14, 1.0), "bot": (0.14, 0.28, 0.48, 1.0), "shoe": (0.76, 0.20, 0.16, 1.0), "skin": (0.76, 0.52, 0.37, 1.0), "clay": False, "cel": True,  "stripe": True},
}


def upgrade_style(char_id: str, style: str):
    cfg = SPECS[(char_id, style)]
    blend_path = LIB / char_id / style / f"{char_id}_{style}.blend"
    bak_path = LIB / char_id / style / f"{char_id}_{style}_v1_backup.blend"
    if not bak_path.is_file():
        shutil.copy2(blend_path, bak_path)
    bpy.ops.wm.open_mainfile(filepath=str(bak_path))

    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and "body" in o.name.lower())
    cam = next(o for o in bpy.data.objects if o.type == "CAMERA")
    is_tod = char_id == "ved_son"

    for m in bpy.data.materials:
        ml = m.name.lower()
        if any(t in ml for t in (".body", ".ears", ".fingernails", ".toenails")):
            _tint_skin_simple(m, cfg["skin"], clay=cfg["clay"])
        elif ".lips" in ml:
            _tint_skin_simple(m, (0.58, 0.30, 0.26, 1.0), clay=cfg["clay"])
        elif any(t in ml for t in (".short01", ".short02", ".eyebrow")):
            _tint_hair_matte_black(m)
        elif "casualsuit" in ml or "shirt" in ml or "clothes" in ml:
            _split_top_bottom_shader(m, cfg["top"], cfg["bot"], cfg["waist_z"], stripe_red_white=cfg["stripe"], clay_bump=cfg["clay"], cel=cfg["cel"])
        elif "shoe" in ml:
            _tint_shoes(m, cfg["shoe"])

    _apply_relaxed_pose(rig)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    # Render updated front view (+ fixed mouth viseme closeup for cartoon_2d!)
    rdir = OUT_ROOT / char_id / style
    rdir.mkdir(parents=True, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    try:
        sc.eevee.taa_render_samples = 8
    except Exception:
        pass
    h = 0.65 if is_tod else 1.82
    d_full = 1.90 if is_tod else 3.05
    cam.location = Vector((0.0, -d_full, h * 0.54))
    cam.rotation_euler = (Vector((0.0, 0.0, h * 0.54)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 50.0
    sc.render.resolution_x = 560
    sc.render.resolution_y = 760
    sc.render.filepath = str(rdir / "front.png")
    bpy.ops.render.render(write_still=True)

    # Fix cartoon_2d mouth viseme camera aim (hc.z - 0.09 -> centers mouth instead of eyes/nose!)
    if style == "cartoon_2d":
        hb = rig.pose.bones.get("head")
        hc = rig.matrix_world @ ((hb.head + hb.tail) * 0.5) if hb else Vector((0, 0, h * 0.87))
        tgt_z = hc.z - (0.045 if is_tod else 0.09)
        cam.location = Vector((hc.x, hc.y - (0.34 if is_tod else 0.42), tgt_z))
        cam.rotation_euler = (Vector((hc.x, hc.y, tgt_z)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = 82.0
        sc.render.resolution_x = 480
        sc.render.resolution_y = 320
        kbs = body.data.shape_keys.key_blocks if body.data.shape_keys else None
        if kbs and "mouth-open" in kbs:
            kbs["mouth-open"].value = 0.55
        sc.render.filepath = str(LIB / char_id / "cartoon_2d" / "renders" / "mouth_viseme_sheet.png")
        bpy.ops.render.render(write_still=True)

    return {"ok": True, "char_id": char_id, "style": style, "front_png": str(rdir / "front.png")}


if __name__ == "__main__":
    out = [upgrade_style(cid, st) for (cid, st) in SPECS]
    print("OTHER_STYLES_OK:", json.dumps(out, indent=2))

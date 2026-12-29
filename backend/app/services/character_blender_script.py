"""Blender 5.3 + MPFB2 Headless Character Factory Builder (CC0-1.0, ₹0 Local).

Invoked via:
  blender.exe --background --python-exit-code 1 --python backend/app/services/character_blender_script.py -- <char_id> <style> [render_turntable:1|0]

Creates genuine anatomical rigged 3D human characters (NEVER spheres/cylinders!):
  - MPFB2 MakeHuman base mesh + South Asian / Indian proportions & age macrodetails
  - Real CC0-1.0 eyes, eyebrows, eyelashes, teeth, tongue, hair, casual clothes & shoes
  - Full MPFB2 `default` skeleton with interpolated weights on all fitted clothing/hair
  - Real MPFB2 facial expression & lip-sync shape-keys (34 unit folders)
  - 4 cohesive styles from identical identity: realistic_3d, stylised_3d, clay_3d, cartoon_2d (NPR)
  - Saves permanent .blend + .glb + 7 views + expression_sheet.png + optional turntable.mp4
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Vector

# Parse CLI args after `--`
argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
CHAR_ID = argv[0] if len(argv) > 0 else "father_arjun_35"
STYLE = argv[1] if len(argv) > 1 else "realistic_3d"
DO_TURNTABLE = (argv[2] == "1") if len(argv) > 2 else True

REPO_ROOT = Path(r"D:\projects\CreatorAIFactory")
CC0_ROOT = REPO_ROOT / "storage" / "character_assets_cc0" / "mpfb_data"
LIB_ROOT = REPO_ROOT / "storage" / "character_library" / CHAR_ID / STYLE
RENDERS_DIR = LIB_ROOT / "renders"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
LIB_ROOT.mkdir(parents=True, exist_ok=True)

from bl_ext.blender_org.mpfb.services.humanservice import HumanService
from bl_ext.blender_org.mpfb.services.targetservice import TargetService

# Locate MPFB2 bundled expression unit targets
MPFB_EXT_DATA = Path(bpy.utils.user_resource("EXTENSIONS")) / "blender_org" / "mpfb" / "data"
EXPR_UNITS_DIR = MPFB_EXT_DATA / "targets" / "expression" / "units"

SPECS = {
    "father_arjun_35": {
        "display_name": "Arjun (Indian Father, 35)",
        "age_years": 35,
        "macro": {
            "gender": 1.0,
            "age": 0.62,
            "muscle": 0.56,
            "weight": 0.52,
            "height": 0.58,
            "proportions": 0.55,
            "cupsize": 0.0,
            "firmness": 0.5,
            "race": {"asian": 0.46, "african": 0.28, "caucasian": 0.26},
        },
        "skin": "skins/middleage_asian_male/middleage_asian_male.mhmat",
        "skin_tint": (0.58, 0.36, 0.23, 1.0),
        "hair": "hair/short01/short01.mhclo",
        "eyebrows": "eyebrows/eyebrow005/eyebrow005.mhclo",
        "eyelashes": "eyelashes/eyelashes01/eyelashes01.mhclo",
        "clothes": ["clothes/male_casualsuit01/male_casualsuit01.mhclo"],
        "shoes": "clothes/shoes03/shoes03.mhclo",
        "shirt_color": (0.14, 0.36, 0.44, 1.0),
        "pants_color": (0.48, 0.40, 0.28, 1.0),
        "hair_color": (0.02, 0.015, 0.015, 1.0),
        "shoe_color": (0.18, 0.10, 0.06, 1.0),
        "cam_full_dist": 3.05,
        "cam_full_z_ratio": 0.54,
        "cam_face_dist": 0.66,
    },
    "son_aarav_02": {
        "display_name": "Aarav (Indian Boy, 2, Autistic)",
        "age_years": 2,
        "macro": {
            "gender": 1.0,
            "age": 0.04,
            "muscle": 0.42,
            "weight": 0.58,
            "height": 0.08,
            "proportions": 0.48,
            "cupsize": 0.0,
            "firmness": 0.5,
            "race": {"asian": 0.46, "african": 0.28, "caucasian": 0.26},
        },
        "skin": "skins/young_asian_male/young_asian_male.mhmat",
        "skin_tint": (0.64, 0.41, 0.27, 1.0),
        "hair": "hair/short02/short02.mhclo",
        "eyebrows": "eyebrows/eyebrow003/eyebrow003.mhclo",
        "eyelashes": "eyelashes/eyelashes01/eyelashes01.mhclo",
        "clothes": ["clothes/male_casualsuit03/male_casualsuit03.mhclo"],
        "shoes": "clothes/shoes02/shoes02.mhclo",
        "shirt_color": (0.82, 0.54, 0.14, 1.0),
        "pants_color": (0.14, 0.22, 0.36, 1.0),
        "hair_color": (0.02, 0.015, 0.02, 1.0),
        "shoe_color": (0.72, 0.70, 0.66, 1.0),
        "cam_full_dist": 1.85,
        "cam_full_z_ratio": 0.53,
        "cam_face_dist": 0.56,
    },
}

SPEC = SPECS[CHAR_ID]


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_render_engine(samples: int = 16, w: int = 720, h: int = 960):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    try:
        sc.eevee.taa_render_samples = samples
    except Exception:
        pass
    try:
        sc.view_settings.view_transform = "AgX" if STYLE != "cartoon_2d" else "Standard"
        sc.view_settings.exposure = 0.15 if STYLE != "cartoon_2d" else 0.0
    except Exception:
        pass


def get_world_bbox(objs):
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type != "MESH" or o.hide_render:
            continue
        for corner in o.bound_box:
            wc = o.matrix_world @ Vector(corner)
            mins.x = min(mins.x, wc.x)
            mins.y = min(mins.y, wc.y)
            mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x)
            maxs.y = max(maxs.y, wc.y)
            maxs.z = max(maxs.z, wc.z)
    return mins, maxs


def find_head_center(rig, basemesh):
    if rig and rig.type == "ARMATURE":
        for bn in ("head", "Head", "DEF-head"):
            if bn in rig.pose.bones:
                pb = rig.pose.bones[bn]
                wc = rig.matrix_world @ ((pb.head + pb.tail) * 0.5)
                return Vector((wc.x, wc.y, wc.z))
    bmin, bmax = get_world_bbox([basemesh])
    h = bmax.z - bmin.z
    ratio = 0.87 if SPEC["age_years"] > 10 else 0.80
    return Vector(((bmin.x + bmax.x) * 0.5, (bmin.y + bmax.y) * 0.5, bmin.z + h * ratio))


def tint_material_base_color(mat, color, roughness=None, sss=None, is_hair=False):
    if not mat or not mat.use_nodes:
        return
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bc = bsdf.inputs.get("Base Color")
        if bc and bc.is_linked:
            src = bc.links[0].from_socket
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY" if not is_hair else "MIX"
            mix.inputs["Factor"].default_value = 0.78 if not is_hair else 0.94
            mix.inputs[7].default_value = color
            nt.links.new(src, mix.inputs[6])
            nt.links.new(mix.outputs[2], bc)
        elif bc:
            bc.default_value = color
        if roughness is not None and "Roughness" in bsdf.inputs and not bsdf.inputs["Roughness"].is_linked:
            bsdf.inputs["Roughness"].default_value = roughness
        if sss is not None and "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = sss
        return
    # MPFB2 ENHANCED_SSS uses a ShaderNodeGroup — tint inside or override its diffuse texture cleanly
    for n in nt.nodes:
        if n.type == "GROUP":
            for inp in n.inputs:
                if inp.name.lower() in ("color", "base color", "skin color", "diffuse", "diffuse color"):
                    if inp.is_linked:
                        src = inp.links[0].from_socket
                        mix = nt.nodes.new("ShaderNodeMix")
                        mix.data_type = "RGBA"
                        mix.blend_type = "MULTIPLY"
                        mix.inputs["Factor"].default_value = 0.80
                        mix.inputs[7].default_value = color
                        nt.links.new(src, mix.inputs[6])
                        nt.links.new(mix.outputs[2], inp)
                    else:
                        inp.default_value = color


def make_clay_material(name: str, base_rgba: tuple, bump_strength: float = 0.28):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = base_rgba
    bsdf.inputs["Roughness"].default_value = 0.72
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.16
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.08
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.55

    # Procedural handmade clay fingerprint ridges + soft thumb indentations
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise_d = nt.nodes.new("ShaderNodeTexNoise")
    noise_d.inputs["Scale"].default_value = 34.0
    noise_d.inputs["Detail"].default_value = 6.0
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "RINGS"
    wave.rings_direction = "SPHERICAL"
    wave.inputs["Scale"].default_value = 26.0
    wave.inputs["Distortion"].default_value = 6.5
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 18.0
    mix_b = nt.nodes.new("ShaderNodeMix")
    mix_b.data_type = "FLOAT"
    mix_b.inputs["Factor"].default_value = 0.42
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.0025

    nt.links.new(tc.outputs["Object"], noise_d.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], mix_b.inputs[2])
    nt.links.new(vor.outputs["Distance"], mix_b.inputs[3])
    nt.links.new(mix_b.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_toon_material(name: str, base_rgba: tuple):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
    diff.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    s2r = nt.nodes.new("ShaderNodeShaderToRGB")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    elems = ramp.color_ramp.elements
    sh_col = (base_rgba[0] * 0.56, base_rgba[1] * 0.54, base_rgba[2] * 0.62, 1.0)
    hi_col = (min(1.0, base_rgba[0] * 1.12), min(1.0, base_rgba[1] * 1.12), min(1.0, base_rgba[2] * 1.10), 1.0)
    elems[0].position = 0.0
    elems[0].color = sh_col
    elems[1].position = 0.36
    elems[1].color = base_rgba
    e2 = ramp.color_ramp.elements.new(0.78)
    e2.color = hi_col
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(diff.outputs["BSDF"], s2r.inputs["Shader"])
    nt.links.new(s2r.outputs["Color"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_outline_material():
    mat = bpy.data.materials.new(name="CAIF_Ink_Outline")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (0.04, 0.03, 0.05, 1.0)
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mat.use_backface_culling = True
    return mat


def add_toon_outline(obj, outline_mat, thickness: float = 0.0045):
    if obj.type != "MESH":
        return
    if outline_mat.name not in [m.name for m in obj.data.materials if m]:
        obj.data.materials.append(outline_mat)
    slot_idx = len(obj.data.materials) - 1
    mod = obj.modifiers.new(name="CAIF_ToonOutline", type="SOLIDIFY")
    mod.thickness = -thickness
    mod.offset = -1.0
    mod.use_flip_normals = True
    mod.material_offset = slot_idx


def load_expression_shapekeys(basemesh) -> list[str]:
    loaded = []
    if not EXPR_UNITS_DIR.is_dir():
        return loaded
    wanted_names = {
        "eye-left-closure", "eye-right-closure", "eye-left-opened-up", "eye-right-opened-up",
        "eyebrows-left-up", "eyebrows-right-up", "eyebrows-left-down", "eyebrows-right-down",
        "eyebrows-left-inner-up", "eyebrows-right-inner-up",
        "mouth-open", "mouth-corner-puller", "mouth-upward-retraction", "mouth-depression",
        "mouth-protusion", "mouth-pursing", "mouth-compression", "mouth-retraction",
        "nose-left-elevation", "nose-right-elevation",
    }
    seen = set()
    for p in sorted(EXPR_UNITS_DIR.rglob("*.target.gz")):
        nm = p.stem.replace(".target", "")
        if nm in wanted_names and nm not in seen:
            try:
                TargetService.load_target(basemesh, str(p), weight=0.0, name=nm)
                loaded.append(nm)
                seen.add(nm)
            except Exception as exc:
                print(f"WARN target {nm}: {exc}")
    return loaded


def set_expression(basemesh, expr_name: str):
    if not basemesh.data.shape_keys:
        return
    kbs = basemesh.data.shape_keys.key_blocks
    for kb in kbs:
        if kb.name != "Basis" and any(kb.name.startswith(p) for p in ("eye-", "eyebrows-", "mouth-", "nose-")):
            kb.value = 0.0

    def _set(k: str, v: float):
        if k in kbs:
            kbs[k].value = v

    if expr_name == "smiling":
        _set("mouth-corner-puller", 0.50)
        _set("mouth-upward-retraction", 0.34)
        _set("mouth-open", 0.06)
        _set("eyebrows-left-up", 0.14)
        _set("eyebrows-right-up", 0.14)
    elif expr_name == "speaking":
        _set("mouth-open", 0.65)
        _set("mouth-retraction", 0.30)
        _set("eyebrows-left-up", 0.20)
        _set("eyebrows-right-up", 0.20)
    elif expr_name == "worried":
        _set("eyebrows-left-inner-up", 0.85)
        _set("eyebrows-right-inner-up", 0.85)
        _set("eyebrows-left-down", 0.35)
        _set("eyebrows-right-down", 0.35)
        _set("mouth-depression", 0.78)
    elif expr_name == "surprised":
        _set("eyebrows-left-up", 0.95)
        _set("eyebrows-right-up", 0.95)
        _set("eye-left-opened-up", 0.85)
        _set("eye-right-opened-up", 0.85)
        _set("mouth-open", 0.75)
        _set("mouth-pursing", 0.25)
    elif expr_name == "crying":
        _set("eye-left-closure", 0.90)
        _set("eye-right-closure", 0.90)
        _set("eyebrows-left-inner-up", 0.95)
        _set("eyebrows-right-inner-up", 0.95)
        _set("mouth-depression", 0.92)
        _set("mouth-open", 0.35)
    elif expr_name == "viseme_O":
        _set("mouth-open", 0.55)
        _set("mouth-protusion", 0.85)
        _set("mouth-pursing", 0.90)
    elif expr_name == "viseme_A":
        _set("mouth-open", 0.88)
    elif expr_name == "viseme_E":
        _set("mouth-retraction", 0.85)
        _set("mouth-open", 0.30)
    elif expr_name == "viseme_I":
        _set("mouth-retraction", 0.95)
        _set("mouth-open", 0.14)
    elif expr_name == "viseme_U":
        _set("mouth-protusion", 0.95)
        _set("mouth-pursing", 0.95)
        _set("mouth-open", 0.22)
    elif expr_name == "viseme_MBP":
        _set("mouth-compression", 0.95)
    elif expr_name == "viseme_FV":
        _set("mouth-compression", 0.65)
        _set("mouth-retraction", 0.45)


def setup_studio_lighting_and_backdrop(bmin, bmax):
    sc = bpy.context.scene
    world = bpy.data.worlds.new("CAIF_StudioWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        if STYLE == "clay_3d":
            bg.inputs["Color"].default_value = (0.14, 0.12, 0.11, 1.0)
            bg.inputs["Strength"].default_value = 0.75
        elif STYLE == "cartoon_2d":
            bg.inputs["Color"].default_value = (0.16, 0.22, 0.32, 1.0)
            bg.inputs["Strength"].default_value = 1.0
        else:
            bg.inputs["Color"].default_value = (0.09, 0.11, 0.15, 1.0)
            bg.inputs["Strength"].default_value = 0.85

    h = max(0.6, bmax.z - bmin.z)
    cx, cy = (bmin.x + bmax.x) * 0.5, (bmin.y + bmax.y) * 0.5

    # Studio floor plane catching grounded contact shadows
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=max(3.5, h * 2.5), location=(cx, cy, bmin.z))
    floor = bpy.context.active_object
    floor.name = "Studio_Floor"
    fmat = bpy.data.materials.new("Studio_Floor_Mat")
    fmat.use_nodes = True
    fbsdf = next((n for n in fmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if fbsdf:
        fbsdf.inputs["Base Color"].default_value = (0.16, 0.17, 0.21, 1.0) if STYLE != "clay_3d" else (0.24, 0.21, 0.19, 1.0)
        fbsdf.inputs["Roughness"].default_value = 0.82
    floor.data.materials.append(fmat)

    def _add_area(name, loc, target, energy, color, size):
        bpy.ops.object.light_add(type="AREA", location=loc)
        lt = bpy.context.active_object
        lt.name = name
        lt.data.energy = energy * (h / 1.75) ** 1.4
        lt.data.color = color
        lt.data.size = size
        direction = Vector(target) - lt.location
        lt.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lt

    tgt = (cx, cy, bmin.z + h * 0.62)
    _add_area("Key_Softbox", (cx + h * 1.15, cy - h * 1.45, bmin.z + h * 1.18), tgt, 185.0, (1.0, 0.94, 0.86), h * 0.72)
    _add_area("Fill_Cool", (cx - h * 1.25, cy - h * 1.15, bmin.z + h * 0.82), tgt, 68.0, (0.78, 0.88, 1.0), h * 0.85)
    _add_area("Rim_Back", (cx - h * 0.45, cy + h * 1.55, bmin.z + h * 1.22), tgt, 145.0, (1.0, 0.90, 0.76), h * 0.62)


def aim_camera(cam, loc, target, lens=50.0):
    cam.location = Vector(loc)
    direction = Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def build_character():
    clear_scene()
    set_render_engine(samples=12, w=680, h=920)

    # 1. Real anatomical MakeHuman/MPFB2 base mesh (zero spheres/cylinders!)
    basemesh = HumanService.create_human(
        mask_helpers=True,
        detailed_helpers=True,
        extra_vertex_groups=True,
        feet_on_ground=True,
        scale=0.1,
        macro_detail_dict=SPEC["macro"],
    )
    basemesh.name = f"{CHAR_ID}_body"

    # Subtle stylized proportion boost for stylised_3d (head & eye scale)
    rig = HumanService.add_builtin_rig(basemesh, "default", import_weights=True)
    rig.name = f"{CHAR_ID}_rig"

    # 2. Load real photographic skin texture first
    skin_path = CC0_ROOT / SPEC["skin"]
    if skin_path.is_file():
        HumanService.set_character_skin(str(skin_path), basemesh, skin_type="ENHANCED_SSS")

    # 3. Equip real CC0 eyes, eyebrows, eyelashes, teeth, tongue, hair, everyday clothes & shoes
    equipped = []

    def _equip(rel_path, atype, name_tag):
        fp = CC0_ROOT / rel_path
        if fp.is_file():
            obj = HumanService.add_mhclo_asset(
                str(fp), basemesh, asset_type=atype, set_up_rigging=True, interpolate_weights=True, import_weights=True
            )
            if obj:
                obj.name = f"{CHAR_ID}_{name_tag}"
                equipped.append((name_tag, obj))
                return obj
        return None

    eyes_obj = _equip("eyes/high-poly/high-poly.mhclo", "Eyes", "eyes")
    _equip(SPEC["eyebrows"], "Eyebrows", "eyebrows")
    _equip(SPEC["eyelashes"], "Eyelashes", "eyelashes")
    _equip("teeth/teeth_base/teeth_base.mhclo", "Teeth", "teeth")
    _equip("tongue/tongue01/tongue01.mhclo", "Tongue", "tongue")
    hair_obj = _equip(SPEC["hair"], "Hair", "hair")
    for idx, cp in enumerate(SPEC["clothes"]):
        _equip(cp, "Clothes", f"clothes_{idx}")
    shoes_obj = _equip(SPEC["shoes"], "Clothes", "shoes")

    # Apply brown iris material onto eyes if available
    if eyes_obj and eyes_obj.data.materials:
        brown_tex = CC0_ROOT / "eyes" / "materials" / "brown_eye.png"
        if brown_tex.is_file():
            for mat in eyes_obj.data.materials:
                if mat and mat.use_nodes:
                    for n in mat.node_tree.nodes:
                        if n.type == "TEX_IMAGE":
                            try:
                                n.image = bpy.data.images.load(str(brown_tex), check_existing=True)
                            except Exception:
                                pass

    # 4. Load real MPFB2 facial expression shape-keys!
    expr_keys = load_expression_shapekeys(basemesh)

    # 5. Apply Style-Specific Materials (preserving IDENTICAL character anatomy & rig!)
    if STYLE == "realistic_3d":
        for mat in basemesh.data.materials:
            tint_material_base_color(mat, SPEC["skin_tint"], roughness=0.46, sss=0.22)
        if hair_obj:
            for mat in hair_obj.data.materials:
                tint_material_base_color(mat, SPEC["hair_color"], roughness=0.52, is_hair=True)
        for tag, ob in equipped:
            if tag.startswith("clothes"):
                for mat in ob.data.materials:
                    tint_material_base_color(mat, SPEC["shirt_color"], roughness=0.80)
            elif tag == "shoes":
                for mat in ob.data.materials:
                    tint_material_base_color(mat, SPEC["shoe_color"], roughness=0.58)
    elif STYLE == "stylised_3d":
        for mat in basemesh.data.materials:
            tint_material_base_color(mat, SPEC["skin_tint"], roughness=0.38, sss=0.32)
        if hair_obj:
            for mat in hair_obj.data.materials:
                tint_material_base_color(mat, SPEC["hair_color"], roughness=0.42, is_hair=True)
        for tag, ob in equipped:
            if tag.startswith("clothes"):
                c = SPEC["shirt_color"]
                vivid = (min(1.0, c[0] * 1.25), min(1.0, c[1] * 1.25), min(1.0, c[2] * 1.25), 1.0)
                for mat in ob.data.materials:
                    tint_material_base_color(mat, vivid, roughness=0.62)
            elif tag == "shoes":
                for mat in ob.data.materials:
                    tint_material_base_color(mat, SPEC["shoe_color"], roughness=0.44)
        # Subtle expressive stylized eye & head proportion lift
        if rig and "head" in rig.pose.bones:
            rig.pose.bones["head"].scale = (1.06, 1.06, 1.06)
    elif STYLE == "clay_3d":
        # Stop-motion handmade clay across every surface with procedural fingerprint ridges!
        clay_skin = make_clay_material("Clay_Skin", SPEC["skin_tint"], bump_strength=0.30)
        clay_hair = make_clay_material("Clay_Hair", SPEC["hair_color"], bump_strength=0.36)
        clay_clothes = make_clay_material("Clay_Clothes", SPEC["shirt_color"], bump_strength=0.32)
        clay_shoes = make_clay_material("Clay_Shoes", SPEC["shoe_color"], bump_strength=0.28)
        basemesh.data.materials.clear()
        basemesh.data.materials.append(clay_skin)
        for tag, ob in equipped:
            if tag == "hair" or tag in ("eyebrows", "eyelashes"):
                ob.data.materials.clear()
                ob.data.materials.append(clay_hair)
            elif tag.startswith("clothes"):
                ob.data.materials.clear()
                ob.data.materials.append(clay_clothes)
            elif tag == "shoes":
                ob.data.materials.clear()
                ob.data.materials.append(clay_shoes)
    elif STYLE == "cartoon_2d":
        outline_mat = make_outline_material()
        toon_skin = make_toon_material("Toon_Skin", SPEC["skin_tint"])
        toon_hair = make_toon_material("Toon_Hair", SPEC["hair_color"])
        toon_clothes = make_toon_material("Toon_Clothes", SPEC["shirt_color"])
        toon_shoes = make_toon_material("Toon_Shoes", SPEC["shoe_color"])
        basemesh.data.materials.clear()
        basemesh.data.materials.append(toon_skin)
        add_toon_outline(basemesh, outline_mat, thickness=0.0038 if SPEC["age_years"] > 10 else 0.0028)
        for tag, ob in equipped:
            if tag == "hair" or tag in ("eyebrows",):
                ob.data.materials.clear()
                ob.data.materials.append(toon_hair)
                add_toon_outline(ob, outline_mat, thickness=0.003)
            elif tag.startswith("clothes"):
                ob.data.materials.clear()
                ob.data.materials.append(toon_clothes)
                add_toon_outline(ob, outline_mat, thickness=0.004)
            elif tag == "shoes":
                ob.data.materials.clear()
                ob.data.materials.append(toon_shoes)
                add_toon_outline(ob, outline_mat, thickness=0.003)

    # Keep clean natural MPFB2 A-pose (zero awkward twisted arm rotation!)
    if rig and rig.type == "ARMATURE":
        for bn in ("upperarm01.L", "upperarm01.R"):
            if bn in rig.pose.bones:
                rig.pose.bones[bn].rotation_mode = "XYZ"
                rig.pose.bones[bn].rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    all_meshes = [basemesh] + [ob for _, ob in equipped]
    bmin, bmax = get_world_bbox(all_meshes)
    height_m = round(bmax.z - bmin.z, 3)
    center_x = (bmin.x + bmax.x) * 0.5
    center_y = (bmin.y + bmax.y) * 0.5
    mid_z = bmin.z + height_m * SPEC["cam_full_z_ratio"]
    head_c = find_head_center(rig, basemesh)

    setup_studio_lighting_and_backdrop(bmin, bmax)

    # Camera setup
    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
    cam.name = "CAIF_Cam"
    bpy.context.scene.camera = cam

    # Save permanent rigged .blend file!
    blend_path = LIB_ROOT / f"{CHAR_ID}_{STYLE}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    # Export portable .glb (skeleton + facial shape-keys!)
    glb_path = LIB_ROOT / f"{CHAR_ID}_{STYLE}.glb"
    try:
        bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format="GLB", export_yup=True, export_morph=True, export_skins=True)
    except Exception as exc:
        print(f"WARN glb export: {exc}")

    # Render required views!
    d_full = SPEC["cam_full_dist"]
    d_face = SPEC["cam_face_dist"]
    views = {
        "front": ((center_x, center_y - d_full, mid_z), (center_x, center_y, mid_z), 50.0, 680, 920, "smiling"),
        "side": ((center_x + d_full, center_y, mid_z), (center_x, center_y, mid_z), 50.0, 680, 920, "neutral"),
        "back": ((center_x, center_y + d_full, mid_z), (center_x, center_y, mid_z), 50.0, 680, 920, "neutral"),
        "three_quarter": ((center_x + d_full * 0.72, center_y - d_full * 0.72, mid_z + 0.06), (center_x, center_y, mid_z), 50.0, 680, 920, "smiling"),
        "full_body": ((center_x - d_full * 0.55, center_y - d_full * 0.90, mid_z + 0.04), (center_x, center_y, mid_z), 48.0, 720, 980, "smiling"),
        "face_closeup": ((head_c.x + d_face * 0.25, head_c.y - d_face, head_c.z + 0.01), (head_c.x, head_c.y, head_c.z), 75.0, 720, 720, "smiling"),
    }
    rendered = {}
    for vname, (loc, tgt, lens, w, h, ex) in views.items():
        set_expression(basemesh, ex)
        sc = bpy.context.scene
        sc.render.resolution_x = w
        sc.render.resolution_y = h
        aim_camera(cam, loc, tgt, lens=lens)
        out_p = RENDERS_DIR / f"{vname}.png"
        sc.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        rendered[vname] = str(out_p)

    # Render 6 real facial expression close-ups -> assemble expression_sheet.png
    expr_list = ["neutral", "smiling", "speaking", "worried", "surprised", "crying"]
    expr_tmp = []
    for ex in expr_list:
        set_expression(basemesh, ex)
        sc = bpy.context.scene
        sc.render.resolution_x = 420
        sc.render.resolution_y = 420
        aim_camera(cam, (head_c.x + d_face * 0.14, head_c.y - d_face * 1.04, head_c.z), (head_c.x, head_c.y, head_c.z), lens=72.0)
        ep = RENDERS_DIR / f"_expr_{ex}.png"
        sc.render.filepath = str(ep)
        bpy.ops.render.render(write_still=True)
        expr_tmp.append((ex, str(ep)))

    # Render mouth visemes for cartoon_2d
    viseme_tmp = []
    if STYLE == "cartoon_2d":
        for vis in ("neutral", "viseme_A", "viseme_E", "viseme_I", "viseme_O", "viseme_U", "viseme_MBP", "viseme_FV"):
            set_expression(basemesh, vis)
            sc = bpy.context.scene
            sc.render.resolution_x = 320
            sc.render.resolution_y = 260
            aim_camera(cam, (head_c.x, head_c.y - d_face * 0.72, head_c.z - 0.04), (head_c.x, head_c.y, head_c.z - 0.04), lens=85.0)
            vp = RENDERS_DIR / f"_vis_{vis}.png"
            sc.render.filepath = str(vp)
            bpy.ops.render.render(write_still=True)
            viseme_tmp.append((vis, str(vp)))

    # Render real 3D orbiting camera turntable MP4 (24 frames -> 2.0s smooth orbit verifying real 3D!)
    turntable_mp4 = ""
    if DO_TURNTABLE and STYLE != "cartoon_2d":
        set_expression(basemesh, "smiling")
        tt_dir = RENDERS_DIR / "_tt_frames"
        tt_dir.mkdir(exist_ok=True)
        n_tt = 16
        sc = bpy.context.scene
        sc.render.resolution_x = 480
        sc.render.resolution_y = 640
        for fi in range(n_tt):
            ang = (fi / float(n_tt)) * math.tau
            lx = center_x + math.sin(ang) * d_full * 1.02
            ly = center_y - math.cos(ang) * d_full * 1.02
            aim_camera(cam, (lx, ly, mid_z + 0.08), (center_x, center_y, mid_z), lens=48.0)
            sc.render.filepath = str(tt_dir / f"frame_{fi:03d}.png")
            bpy.ops.render.render(write_still=True)
        turntable_mp4 = str(RENDERS_DIR / "turntable.mp4")

    # Save exact metadata JSON for parent Python script to stitch sheets + FFmpeg encode turntable
    meta = {
        "ok": True,
        "char_id": CHAR_ID,
        "style": STYLE,
        "blend_path": str(blend_path),
        "glb_path": str(glb_path) if glb_path.is_file() else "",
        "height_m": height_m,
        "vertex_count_body": len(basemesh.data.vertices),
        "rig_bones": len(rig.data.bones) if rig and rig.type == "ARMATURE" else 0,
        "facial_shapekeys": expr_keys,
        "equipped_assets": [t for t, _ in equipped],
        "rendered_views": rendered,
        "expression_frames": expr_tmp,
        "viseme_frames": viseme_tmp,
        "turntable_mp4": turntable_mp4,
    }
    (LIB_ROOT / "build_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("CAIF_BUILD_OK:", json.dumps({"char_id": CHAR_ID, "style": STYLE, "bones": meta["rig_bones"], "verts": meta["vertex_count_body"], "expr_keys": len(expr_keys), "height_m": height_m}))


if __name__ == "__main__":
    build_character()

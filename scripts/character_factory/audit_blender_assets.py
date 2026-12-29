"""Programmatic Blender 5.3 audit of all 8 .blend character assets (meshes, UVs, textures, bones, shape-keys)."""
from __future__ import annotations

import json
from pathlib import Path
import bpy

REPO = Path(r"D:\projects\CreatorAIFactory")
LIB = REPO / "storage" / "character_library"
RESULTS = []

for cid in ("rish_father", "ved_son"):
    for st in ("realistic_3d", "stylised_3d", "clay_3d", "cartoon_2d"):
        bp = LIB / cid / st / f"{cid}_{st}.blend"
        if not bp.is_file():
            RESULTS.append({"char_id": cid, "style": st, "ok": False, "error": f"Missing {bp}"})
            continue
        bpy.ops.wm.open_mainfile(filepath=str(bp))
        meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.name != "Studio_Floor"]
        armatures = [o for o in bpy.data.objects if o.type == "ARMATURE"]
        total_verts = sum(len(o.data.vertices) for o in meshes)
        body = next((o for o in meshes if "body" in o.name.lower()), None)
        uv_count = len(body.data.uv_layers) if body else 0
        sk_count = len(body.data.shape_keys.key_blocks) - 1 if (body and body.data.shape_keys) else 0
        bones = len(armatures[0].data.bones) if armatures else 0
        mat_count = len(bpy.data.materials)
        img_count = len([im for im in bpy.data.images if im.name != "Render Result"])
        # Verify at least one real facial expression key actually deforms vertices!
        deform_delta = 0.0
        if body and body.data.shape_keys and "mouth-open" in body.data.shape_keys.key_blocks:
            basis = body.data.shape_keys.key_blocks["Basis"]
            mo = body.data.shape_keys.key_blocks["mouth-open"]
            deform_delta = max((mo.data[i].co - basis.data[i].co).length for i in range(len(basis.data)))
        RESULTS.append({
            "char_id": cid,
            "style": st,
            "ok": bones >= 100 and uv_count >= 1 and sk_count >= 15 and deform_delta > 0.005,
            "blend_path": str(bp),
            "blend_mb": round(bp.stat().st_size / (1024 * 1024), 2),
            "mesh_objects": len(meshes),
            "total_vertices": total_verts,
            "body_uv_layers": uv_count,
            "materials": mat_count,
            "images_textures": img_count,
            "rig_bones": bones,
            "facial_shapekeys": sk_count,
            "mouth_open_max_deform_m": round(deform_delta, 4),
        })

out = REPO / "storage" / "tmp" / "blender_8asset_audit.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(RESULTS, indent=2), encoding="utf-8")
print("BLENDER_8ASSET_AUDIT:", json.dumps(RESULTS, indent=2))

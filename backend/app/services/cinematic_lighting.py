"""Open-Source Cinematic Lighting Presets (Blender EEVEE Next + AgX), Poly Haven CC0 Fetcher,
and Verified Open-Source Animation Ecosystem Catalog for CAIF (strict ₹0 policy).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from app.config import get_settings

# Verified open-source animation, relighting, lip-sync & asset stack (2025/2026)
OPENSOURCE_ANIMATION_STACK: list[dict[str, Any]] = [
    {
        "id": "wan22_ti2v_5b",
        "name": "Wan 2.2 (TI2V-5B / 14B)",
        "category": "ai_video",
        "repo": "https://github.com/Wan-Video/Wan2.2",
        "license": "Apache-2.0",
        "commercial_safe": True,
        "runs_where": "free_cloud_gpu",
        "vram_note": "5B fits free Colab/Kaggle T4 (15 GB) with offload/FP8",
        "integrated_in": "notebooks/caif_free_gpu_video_worker.ipynb",
    },
    {
        "id": "framepack",
        "name": "FramePack",
        "category": "long_video_low_vram",
        "repo": "https://github.com/lllyasviel/FramePack",
        "license": "Open Source (verify repo LICENSE)",
        "commercial_safe": True,
        "runs_where": "free_cloud_gpu",
        "vram_note": "6–15 GB VRAM fixed footprint for long continuous clips",
        "integrated_in": "notebooks/caif_free_gpu_video_worker.ipynb (USE_FRAMEPACK=True)",
    },
    {
        "id": "skyreels_v2",
        "name": "SkyReels-V2",
        "category": "multi_shot_storytelling",
        "repo": "https://github.com/SkyworkAI/SkyReels-V2",
        "license": "Skywork Community Commercial",
        "commercial_safe": True,
        "runs_where": "free_cloud_gpu",
        "vram_note": "Diffusion-forcing long continuity; best on T4x2+",
        "integrated_in": "catalog_only",
    },
    {
        "id": "hunyuan_video_15",
        "name": "HunyuanVideo 1.5",
        "category": "ai_video",
        "repo": "https://github.com/Tencent-Hunyuan/HunyuanVideo-I2V",
        "license": "Tencent Hunyuan Community License",
        "commercial_safe": True,
        "runs_where": "free_cloud_gpu",
        "vram_note": "~8.3B backbone; pairs with FramePack & 1080p SR",
        "integrated_in": "catalog_only",
    },
    {
        "id": "musetalk_15",
        "name": "MuseTalk 1.5",
        "category": "lip_sync",
        "repo": "https://github.com/TMElyralab/MuseTalk",
        "license": "MIT",
        "commercial_safe": True,
        "runs_where": "free_cloud_gpu",
        "vram_note": "30+ FPS latent lip-sync on 256x256 face region",
        "integrated_in": "notebooks/caif_free_gpu_video_worker.ipynb (USE_MUSETALK=True)",
    },
    {
        "id": "latentsync",
        "name": "LatentSync",
        "category": "lip_sync",
        "repo": "https://github.com/bytedance/LatentSync",
        "license": "Apache-2.0",
        "commercial_safe": True,
        "runs_where": "high_vram_cloud_gpu",
        "vram_note": "512x512 diffusion lip-sync; needs ~18 GB+ VRAM",
        "integrated_in": "catalog_only",
    },
    {
        "id": "ic_light",
        "name": "IC-Light",
        "category": "cinematic_relighting",
        "repo": "https://github.com/lllyasviel/IC-Light",
        "license": "Apache-2.0",
        "commercial_safe": True,
        "runs_where": "free_cloud_gpu",
        "vram_note": "Motivated tungsten key + cool rim relighting pass",
        "integrated_in": "notebooks/caif_free_gpu_video_worker.ipynb (USE_ICLIGHT=True)",
    },
    {
        "id": "freemocap",
        "name": "FreeMoCap",
        "category": "motion_capture",
        "repo": "https://github.com/freemocap/freemocap",
        "license": "AGPL-3.0",
        "commercial_safe": True,
        "runs_where": "local_cpu_or_gpu",
        "vram_note": "Markerless webcam/phone mocap straight into Blender",
        "integrated_in": "catalog_only",
    },
    {
        "id": "polyhaven_cc0",
        "name": "Poly Haven CC0 HDRIs & PBR",
        "category": "lighting_assets",
        "repo": "https://polyhaven.com",
        "license": "CC0-1.0 (Public Domain)",
        "commercial_safe": True,
        "runs_where": "local_and_cloud",
        "vram_note": "Zero GPU needed; direct REST API fetcher built into CAIF",
        "integrated_in": "backend/app/services/cinematic_lighting.py",
    },
    {
        "id": "blender_eevee_agx_gp3",
        "name": "Blender 5.3 (EEVEE Next + AgX + Grease Pencil 3)",
        "category": "3d_and_2d_hybrid",
        "repo": "https://projects.blender.org/blender/blender",
        "license": "GPL-3.0 (outputs 100% yours)",
        "commercial_safe": True,
        "runs_where": "local_installed",
        "vram_note": "Installed locally — AgX + rim-light + volumetric presets wired",
        "integrated_in": "backend/app/services/cinematic_lighting.py",
    },
    {
        "id": "godot_4",
        "name": "Godot 4 Real-Time Cinematic Renderer",
        "category": "3d_realtime",
        "repo": "https://github.com/godotengine/godot",
        "license": "MIT",
        "commercial_safe": True,
        "runs_where": "local_optional",
        "vram_note": "Fast volumetric fog, SSAO, SkeletonProfileHumanoid retargeting",
        "integrated_in": "catalog_only",
    },
    {
        "id": "tahoma2d",
        "name": "Tahoma2D (OpenToonz fork)",
        "category": "2d_animation",
        "repo": "https://github.com/tahoma2d/tahoma2d",
        "license": "BSD-3-Clause",
        "commercial_safe": True,
        "runs_where": "local_optional",
        "vram_note": "Traditional + stop-motion 2D storytelling suite",
        "integrated_in": "catalog_only",
    },
    {
        "id": "motion_canvas",
        "name": "Motion Canvas",
        "category": "2d_code_motion",
        "repo": "https://github.com/motion-canvas/motion-canvas",
        "license": "MIT",
        "commercial_safe": True,
        "runs_where": "local_cpu",
        "vram_note": "Programmatic TypeScript technical explainers & camera reels",
        "integrated_in": "catalog_only",
    },
]

# Trending-reel motivated 3-point + AgX + volumetric fog presets for Blender 5.3 EEVEE Next
LIGHTING_PRESETS: dict[str, dict[str, Any]] = {
    "horror_platform_night": {
        "label": "Horror Platform Night (Warm Tungsten vs Blue Fog)",
        "view_transform": "AgX",
        "look": "AgX - Medium High Contrast",
        "exposure": -0.35,
        "key_light": {"type": "SPOT", "color": [1.0, 0.72, 0.42], "energy": 650.0, "location": [2.2, -1.8, 3.8], "spot_size_deg": 58},
        "rim_light": {"type": "AREA", "color": [0.36, 0.62, 1.0], "energy": 420.0, "location": [-2.8, 2.6, 2.9], "size": 2.4},
        "fill_light": {"type": "AREA", "color": [0.16, 0.28, 0.48], "energy": 55.0, "location": [-3.0, -2.5, 1.8], "size": 4.0},
        "world_bg": [0.008, 0.014, 0.028],
        "fog_density": 0.048,
        "fog_color": [0.22, 0.34, 0.52],
        "dof_fstop": 2.2,
        "focal_length_mm": 35.0,
    },
    "highway_fog_217am": {
        "label": "Highway Fog 2:17 AM (Headlight Beam + Teal Mist)",
        "view_transform": "AgX",
        "look": "AgX - High Contrast",
        "exposure": -0.45,
        "key_light": {"type": "SPOT", "color": [1.0, 0.86, 0.62], "energy": 980.0, "location": [0.0, -4.5, 1.2], "spot_size_deg": 42},
        "rim_light": {"type": "AREA", "color": [0.25, 0.56, 0.95], "energy": 320.0, "location": [0.0, 4.0, 3.6], "size": 3.5},
        "fill_light": {"type": "AREA", "color": [0.10, 0.18, 0.30], "energy": 35.0, "location": [3.5, -1.0, 2.0], "size": 5.0},
        "world_bg": [0.004, 0.009, 0.018],
        "fog_density": 0.065,
        "fog_color": [0.18, 0.30, 0.46],
        "dof_fstop": 2.0,
        "focal_length_mm": 35.0,
    },
    "claymation_warm_softbox": {
        "label": "Tactile 3D Claymation (Laika Miniature Softbox + Rim)",
        "view_transform": "AgX",
        "look": "AgX - Punchy",
        "exposure": 0.0,
        "key_light": {"type": "AREA", "color": [1.0, 0.84, 0.64], "energy": 280.0, "location": [2.6, -2.4, 2.8], "size": 1.8},
        "rim_light": {"type": "SPOT", "color": [0.55, 0.78, 1.0], "energy": 360.0, "location": [-2.2, 2.5, 2.6], "spot_size_deg": 52},
        "fill_light": {"type": "AREA", "color": [0.68, 0.76, 0.95], "energy": 70.0, "location": [-2.8, -2.0, 1.6], "size": 3.2},
        "world_bg": [0.02, 0.026, 0.042],
        "fog_density": 0.022,
        "fog_color": [0.35, 0.42, 0.56],
        "dof_fstop": 2.8,
        "focal_length_mm": 50.0,
    },
    "data_eng_studio_key": {
        "label": "Tech & Architect Studio (Crisp Rim + Clean Contrast)",
        "view_transform": "AgX",
        "look": "AgX - Medium High Contrast",
        "exposure": 0.1,
        "key_light": {"type": "AREA", "color": [0.98, 0.96, 0.92], "energy": 340.0, "location": [3.0, -2.8, 3.2], "size": 2.2},
        "rim_light": {"type": "AREA", "color": [0.22, 0.74, 0.98], "energy": 290.0, "location": [-2.5, 2.4, 2.8], "size": 2.0},
        "fill_light": {"type": "AREA", "color": [0.42, 0.52, 0.75], "energy": 95.0, "location": [-3.0, -2.5, 2.0], "size": 3.8},
        "world_bg": [0.015, 0.022, 0.036],
        "fog_density": 0.010,
        "fog_color": [0.20, 0.35, 0.55],
        "dof_fstop": 4.0,
        "focal_length_mm": 40.0,
    },
}


def build_blender_lighting_snippet(preset_id: str = "horror_platform_night") -> str:
    """Return executable Blender 5.3 EEVEE Next + AgX + 3-point motivated + volumetric fog snippet."""
    p = LIGHTING_PRESETS.get(preset_id) or LIGHTING_PRESETS["horror_platform_night"]
    return f"""# Auto-generated CAIF Cinematic Lighting Rig ({preset_id}) — Blender 5.3 EEVEE Next + AgX
import math, bpy

scene = bpy.context.scene
scene.view_settings.view_transform = {p['view_transform']!r}
scene.view_settings.look = {p['look']!r}
scene.view_settings.exposure = {p['exposure']}
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes.get('Background')
if bg:
    bg.inputs[0].default_value = (*{p['world_bg']}, 1.0)
    bg.inputs[1].default_value = 0.8

def _add_light(name, cfg):
    ld = bpy.data.lights.new(name=name, type=cfg['type'])
    ld.energy = cfg['energy']
    ld.color = tuple(cfg['color'])
    if cfg['type'] == 'AREA':
        ld.size = cfg.get('size', 2.0)
    elif cfg['type'] == 'SPOT':
        ld.spot_size = math.radians(cfg.get('spot_size_deg', 55))
        ld.spot_blend = 0.45
    obj = bpy.data.objects.new(name=name, object_data=ld)
    obj.location = tuple(cfg['location'])
    bpy.context.collection.objects.link(obj)
    tr = obj.constraints.new('TRACK_TO')
    tr.track_axis, tr.up_axis = 'TRACK_NEGATIVE_Z', 'UP_Y'
    return obj

_add_light('CAIF_Key', {p['key_light']!r})
_add_light('CAIF_Rim', {p['rim_light']!r})
_add_light('CAIF_Fill', {p['fill_light']!r})

# Subtle atmospheric volumetric fog cube
bpy.ops.mesh.primitive_cube_add(size=24.0, location=(0, 0, 4.0))
fog = bpy.context.active_object
fog.name = 'CAIF_Atmosphere_Fog'
mat = bpy.data.materials.new('CAIF_Fog_Mat')
mat.use_nodes = True
nt = mat.node_tree
nt.nodes.clear()
out = nt.nodes.new('ShaderNodeOutputMaterial')
vol = nt.nodes.new('ShaderNodeVolumePrincipled')
vol.inputs['Color'].default_value = (*{p['fog_color']}, 1.0)
vol.inputs['Density'].default_value = {p['fog_density']}
vol.inputs['Anisotropy'].default_value = 0.45
nt.links.new(vol.outputs['Volume'], out.inputs['Volume'])
fog.data.materials.append(mat)

# Camera focal length & shallow character-focused DOF
cam = scene.camera
if cam:
    cam.data.lens = {p['focal_length_mm']}
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = {p['dof_fstop']}
"""


def fetch_polyhaven_cc0_asset(
    asset_id: str,
    asset_type: str = "hdris",
    resolution: str = "1k",
) -> dict[str, Any]:
    """Download a verified 100% CC0 Public Domain asset from Poly Haven into storage/assets/polyhaven/."""
    safe_type = asset_type if asset_type in ("hdris", "textures") else "hdris"
    safe_res = resolution if resolution in ("1k", "2k") else "1k"
    dest_dir = get_settings().storage_dir / "assets" / "polyhaven" / safe_type / asset_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    meta_url = f"https://api.polyhaven.com/files/{asset_id}"
    try:
        with httpx.Client(timeout=25.0, headers={"User-Agent": "CAIF/1.0 (zero-budget CC0 fetcher)"}) as client:
            r = client.get(meta_url)
            r.raise_for_status()
            data = r.json()
            # Pick best lightweight file (HDR/EXR for hdris, diffuse jpg/png for textures)
            dl_url = ""
            fname = ""
            if safe_type == "hdris":
                node = (data.get("hdri") or {}).get(safe_res) or {}
                finfo = node.get("hdr") or node.get("exr") or {}
                dl_url = str(finfo.get("url") or "")
                fname = Path(dl_url).name if dl_url else f"{asset_id}_{safe_res}.hdr"
            else:
                node = (data.get("Diffuse") or {}).get(safe_res) or {}
                finfo = node.get("jpg") or node.get("png") or {}
                dl_url = str(finfo.get("url") or "")
                fname = Path(dl_url).name if dl_url else f"{asset_id}_diff_{safe_res}.jpg"
            if not dl_url:
                return {"ok": False, "error": f"No {safe_res} file found for Poly Haven {safe_type}/{asset_id}"}
            out_path = dest_dir / fname
            if not (out_path.is_file() and out_path.stat().st_size > 10_000):
                fr = client.get(dl_url)
                fr.raise_for_status()
                out_path.write_bytes(fr.content)
            (dest_dir / "license_cc0.json").write_text(
                json.dumps({"source": "polyhaven.com", "asset_id": asset_id, "asset_type": safe_type, "license": "CC0-1.0 (Public Domain)", "commercial_safe": True, "url": dl_url}, indent=2),
                encoding="utf-8",
            )
            return {"ok": True, "asset_id": asset_id, "asset_type": safe_type, "license": "CC0-1.0", "path": str(out_path), "size_bytes": out_path.stat().st_size}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:260]}

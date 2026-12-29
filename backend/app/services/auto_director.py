"""Autonomous Topic-to-Production Director for CAIF (strict ₹0 policy, research-first).

Every time a user requests a video (even just one sentence!), Auto-Director:
1. ALWAYS runs `run_dynamic_internet_research()` FIRST across free public sources (GitHub,
   Hugging Face Models & Spaces, Hacker News, Poly Haven CC0, Wikimedia, optional YouTube v3)
   and extracts the Viral-Reel Cinematic Grammar (hook, camera, lighting, atmosphere FX, sound arc).
2. Honors explicit user style requests automatically (`2d` / `3d` / `claymation` / `cinematic` / `auto`).
3. Selects category, language default (Hindi for stories, English for kids songs/tech), duration (>=180s stories).
4. Selects best AgX + 3-point motivated + volumetric fog lighting preset & trending free voice cast.
5. Safely auto-ensures lightweight CC0-1.0 Poly Haven HDRI/PBR lighting assets locally (NEVER executes
   untrusted repo code or installs multi-GB CUDA weights onto an Intel CPU laptop!).
6. Builds the 8s Native-Audio Director Shot Pack & reports live execution readiness honestly.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.providers.secrets_and_policy import get_secret
from app.services.audio_engine import TRENDING_NARRATION_VOICES
from app.services.cinematic_lighting import (
    LIGHTING_PRESETS,
    OPENSOURCE_ANIMATION_STACK,
    fetch_polyhaven_cc0_asset,
)
from app.services.internet_research_engine import (
    detect_requested_style,
    run_dynamic_internet_research,
)
from app.services.production_script import build_director_shot_pack

# Safe, lightweight CC0-1.0 lighting presets auto-fetched per mood (static HDRI/JPG only — zero code execution!)
SAFE_CC0_DEFAULTS: dict[str, list[tuple[str, str]]] = {
    "horror_platform_night": [("moonless_golf", "hdris"), ("concrete_floor_worn_001", "textures")],
    "highway_fog_217am": [("moonless_golf", "hdris")],
    "claymation_warm_softbox": [("concrete_floor_worn_001", "textures")],
    "data_eng_studio_key": [("concrete_floor_worn_001", "textures")],
}


def _classify_topic(topic: str, explicit_category: str = "", explicit_style: str = "") -> dict[str, Any]:
    low = (topic or "").lower()
    cat = (explicit_category or "").strip().lower()
    if not cat:
        if any(k in low for k in ("kid", "rhyme", "nursery", "poem", "song", "children")):
            cat = "kids_animated_songs"
        elif any(k in low for k in ("sql", "spark", "pyspark", "databricks", "azure", "adf", "delta", "kafka", "etl", "data engineer", "python", "rag", "mcp", "langgraph", "architecture")):
            cat = "data_engineering"
        elif any(k in low for k in ("ghost", "horror", "bhoot", "platform", "haunted", "thriller", "scary", "midnight", "2:17", "raat", "shaitan")):
            cat = "horror"
        elif any(k in low for k in ("father", "mother", "autism", "tear", "emotional", "struggle", "job", "motivation", "inspire", "heartwarming", "पिता", "माँ", "आँसू", "बेटा")):
            cat = "motivational"
        else:
            cat = "horror" if any("\u0900" <= ch <= "\u097F" for ch in topic) else "documentary"

    detected = detect_requested_style(topic, explicit_mode=explicit_style)
    style_mode = detected["style_mode"]
    # Map style intent to CAIF visual_style & animation_mode
    if style_mode == "2d_cinematic":
        vis_style, anim_mode = "shinkai_2d_cinematic", "2d_procedural"
    elif style_mode == "3d_cinematic":
        vis_style, anim_mode = "pixar_3d_cinematic", "blender_bpy"
    elif style_mode == "claymation":
        vis_style, anim_mode = "claymation", "blender_bpy"
    elif style_mode == "dual_2d_and_3d":
        vis_style, anim_mode = "dual_2d_and_3d", "auto_best_quality"
    elif style_mode == "photorealistic_cinema":
        vis_style, anim_mode = "photorealistic_cinema", "auto_best_quality"
    else:
        vis_style, anim_mode = "dark_cinematic" if cat == "horror" else "warm_sunset", "auto_best_quality"

    if cat == "horror":
        lighting = "highway_fog_217am" if any(k in low for k in ("bike", "highway", "road", "car", "2:17", "drive")) else "horror_platform_night"
        return {
            "category": cat,
            "language": "hi",
            "visual_style": vis_style,
            "animation_mode": anim_mode,
            "style_detection": detected,
            "camera_preset": "slow_dolly_in",
            "lighting_preset": lighting,
            "min_duration_sec": 180,
            "target_duration_sec": 210,
            "voice_lead": "Charon (narrator) + Enceladus (whispers) + Orus/Fenrir (lead) + Aoede (girl)",
            "music_mood": "horror",
            "recommended_stack_ids": ["wan22_ti2v_5b", "framepack", "ic_light", "musetalk_15", "polyhaven_cc0", "blender_eevee_agx_gp3"],
        }
    if cat == "kids_animated_songs":
        return {
            "category": cat,
            "language": "en",
            "visual_style": "claymation" if detected["explicit_clay"] else vis_style,
            "animation_mode": anim_mode,
            "style_detection": detected,
            "camera_preset": "subtle_handheld_tracking",
            "lighting_preset": "claymation_warm_softbox",
            "min_duration_sec": 120,
            "target_duration_sec": 150,
            "voice_lead": "Genuine singing required (SVS/manual vocal — never label TTS as singing)",
            "music_mood": "kids",
            "recommended_stack_ids": ["blender_eevee_agx_gp3", "polyhaven_cc0", "tahoma2d", "wan22_ti2v_5b"],
        }
    if cat == "data_engineering":
        return {
            "category": cat,
            "language": "en",
            "visual_style": "motion_graphics_3d" if style_mode == "auto_best_quality" else vis_style,
            "animation_mode": anim_mode,
            "style_detection": detected,
            "camera_preset": "slow_dolly_in",
            "lighting_preset": "data_eng_studio_key",
            "min_duration_sec": 120,
            "target_duration_sec": 240,
            "voice_lead": "Charon / Orus (clear warm explainer narrator)",
            "music_mood": "tech",
            "recommended_stack_ids": ["motion_canvas", "blender_eevee_agx_gp3", "polyhaven_cc0", "godot_4"],
        }
    is_emotional = cat in ("motivational", "emotional_stories", "motivational_stories")
    return {
        "category": cat,
        "language": "hi",
        "visual_style": vis_style,
        "animation_mode": anim_mode,
        "style_detection": detected,
        "camera_preset": "slow_dolly_in",
        "lighting_preset": "claymation_warm_softbox" if detected["explicit_clay"] else "data_eng_studio_key",
        "min_duration_sec": 180,
        "target_duration_sec": 220,
        "voice_lead": "Charon (warm narrator) + Orus (father/lead) + Aoede (child)",
        "music_mood": "emotional" if is_emotional else "uplifting",
        "recommended_stack_ids": ["wan22_ti2v_5b", "ic_light", "musetalk_15", "polyhaven_cc0", "blender_eevee_agx_gp3", "tahoma2d"],
    }


def auto_direct_topic(
    topic: str,
    title: str = "",
    category: str = "",
    language: str = "",
    style_mode: str = "",
    auto_fetch_cc0: bool = True,
    probe_github: bool = True,
    enable_network: bool = True,
    db: Session | None = None,
) -> dict[str, Any]:
    """Turn a single topic prompt into a research-backed, zero-budget, resource-aware production plan."""
    clean_topic = (topic or "").strip()
    if not clean_topic:
        return {"ok": False, "error": "Topic is required."}

    plan = _classify_topic(clean_topic, explicit_category=category, explicit_style=style_mode)
    resolved_lang = (language or plan["language"]).strip() or "hi"
    resolved_title = (title or clean_topic[:64]).strip()
    lighting_id = plan["lighting_preset"]

    # 1. ALWAYS run live multi-source internet & viral-reel research FIRST!
    internet_research = run_dynamic_internet_research(
        topic=clean_topic,
        category=plan["category"],
        style_mode=style_mode or plan["style_detection"]["style_mode"],
        language=resolved_lang,
        enable_network=enable_network and probe_github,
    )

    # 2. Resolve verified open-source tool cards
    stack_by_id = {x["id"]: x for x in OPENSOURCE_ANIMATION_STACK}
    selected_stack = [stack_by_id[i] for i in plan["recommended_stack_ids"] if i in stack_by_id]

    # 3. Safe CC0 asset bootstrap (static HDRI/JPG only — zero arbitrary code execution!)
    cc0_assets: list[dict[str, Any]] = []
    cfg = get_settings()
    for asset_id, asset_type in SAFE_CC0_DEFAULTS.get(lighting_id, []):
        local_dir = cfg.storage_dir / "assets" / "polyhaven" / asset_type / asset_id
        existing = [p for p in local_dir.glob("*") if p.suffix.lower() in (".hdr", ".exr", ".jpg", ".png")] if local_dir.is_dir() else []
        if existing:
            cc0_assets.append({"asset_id": asset_id, "asset_type": asset_type, "status": "already_installed", "path": str(existing[0]), "license": "CC0-1.0"})
        elif auto_fetch_cc0:
            res = fetch_polyhaven_cc0_asset(asset_id, asset_type, "1k")
            cc0_assets.append({"asset_id": asset_id, "asset_type": asset_type, "status": "auto_installed" if res.get("ok") else "unavailable", "path": res.get("path", ""), "license": "CC0-1.0", "error": res.get("error", "")})
        else:
            cc0_assets.append({"asset_id": asset_id, "asset_type": asset_type, "status": "not_checked", "license": "CC0-1.0"})

    # 4. Check live free cloud/key readiness (never leaks values!)
    hf_ready = bool(get_secret("HF_TOKEN"))
    gem_ready = bool(get_secret("GEMINI_API_KEY"))
    colab_ready = bool((cfg.colab_video_api_url or "").strip())
    if colab_ready:
        video_route = "READY_FREE_CLOUD_COLAB_WAN22"
    elif hf_ready:
        video_route = "READY_FREE_HF_ZEROGPU_LTX"
    else:
        video_route = "READY_IN_APP_CINEMATIC_COMPOSITOR"
    voice_route = "READY_GEMINI_TTS_TRENDING" if gem_ready else "READY_LOCAL_PIPER_OFFLINE"

    # 5. Build 8s Director Shot Pack preview (>= min_duration_sec)
    pack = build_director_shot_pack(
        raw_text=clean_topic,
        title=resolved_title,
        category=plan["category"],
        language=resolved_lang,
        clip_duration_sec=8.0,
        min_total_sec=float(plan["min_duration_sec"]),
        camera_preset=plan["camera_preset"],
    )

    return {
        "ok": True,
        "topic": clean_topic,
        "title": resolved_title,
        "zero_budget_enforced": True,
        "auto_decisions": {
            **plan,
            "language": resolved_lang,
            "lighting_label": LIGHTING_PRESETS[lighting_id]["label"],
            "voice_ranking_top": TRENDING_NARRATION_VOICES[0]["name"],
        },
        "live_readiness": {
            "video_route": video_route,
            "voice_route": voice_route,
            "hf_token_configured": hf_ready,
            "gemini_key_configured": gem_ready,
            "colab_worker_configured": colab_ready,
        },
        "internet_research": internet_research,
        "viral_cinematic_grammar": internet_research.get("viral_cinematic_grammar"),
        "selected_opensource_stack": selected_stack,
        "cc0_assets_prepared": cc0_assets,
        "trending_github_discovered": internet_research.get("github_repos", []),
        "director_pack_summary": {
            "shot_count": pack["shot_count"],
            "total_duration_sec": pack["total_duration_sec"],
            "lip_sync_shot_count": pack["lip_sync_shot_count"],
            "meets_min_duration": pack["meets_min_duration"],
        },
        "director_pack_markdown": pack["markdown"],
        "safety_policy": (
            "Research runs read-only across free public internet sources (GitHub, Hugging Face, Hacker News, "
            "Poly Haven CC0, Wikimedia, optional YouTube v3). Heavy CUDA models run inside "
            "notebooks/caif_free_gpu_video_worker.ipynb — never blindly executed or billed on your laptop."
        ),
    }

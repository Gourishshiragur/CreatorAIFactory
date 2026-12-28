from __future__ import annotations

from typing import Any


PRODUCTION_PROFILES: dict[str, dict[str, Any]] = {
    "horror": {
        "key": "horror",
        "environment": "night_horror",
        "default_engine": "blender_bpy",
        "default_character": "Detective Vera",
        "lighting": "low_key_moonlight_shadows",
        "atmosphere": "fog_and_moving_train",
        "music_mood": "horror",
        "ambience": "train_rumble_and_cold_wind",
        "camera_style": "slow_push_low_hero_suspense",
        "acting_style": "tense_cautious_expressive",
        "requires_singing": False,
        "sfx_palette": ["footsteps_echo", "whisper_layer", "metallic_screech", "horror_impact_stinger", "heartbeat_pulse"],
    },
    "mystery": {
        "key": "mystery",
        "environment": "night_horror",
        "default_engine": "blender_bpy",
        "default_character": "Detective Vera",
        "lighting": "noir_contrast_shadows",
        "atmosphere": "subtle_mist_pillars",
        "music_mood": "mystery",
        "ambience": "distant_clock_and_hall_tone",
        "camera_style": "orbit_reveal_dolly_in",
        "acting_style": "investigative_expressive",
        "requires_singing": False,
        "sfx_palette": ["clock_tick", "page_turn", "clue_chime", "tension_riser"],
    },
    "emotional": {
        "key": "emotional",
        "environment": "studio_stage",
        "default_engine": "blender_bpy",
        "default_character": "Pipeline Mentor",
        "lighting": "warm_soft_key",
        "atmosphere": "soft_depth_bokeh",
        "music_mood": "uplifting",
        "ambience": "warm_room_tone",
        "camera_style": "gentle_dolly_and_pull_back",
        "acting_style": "empathetic_measured_gestures",
        "requires_singing": False,
        "sfx_palette": ["soft_swell", "gentle_chime"],
    },
    "kids": {
        "key": "kids",
        "environment": "kids_park",
        "default_engine": "blender_bpy",
        "default_character": "Sunny Cub",
        "lighting": "bright_colorful_cartoon",
        "atmosphere": "colorful_park_trees_balloons",
        "music_mood": "kids",
        "ambience": "cheerful_park_breeze",
        "camera_style": "playful_orbit_wide",
        "acting_style": "bouncy_dancing_smiling",
        "requires_singing": True,
        "sfx_palette": ["playful_pop", "sparkle_chime", "clap_beat", "whoosh"],
    },
    "tech": {
        "key": "tech",
        "environment": "tech_datacenter",
        "default_engine": "blender_bpy",
        "default_character": "Pipeline Mentor",
        "lighting": "crisp_studio_tech",
        "atmosphere": "server_racks_data_packets",
        "music_mood": "tech",
        "ambience": "subtle_datacenter_hum",
        "camera_style": "clean_dolly_and_orbit",
        "acting_style": "confident_explainer",
        "requires_singing": False,
        "sfx_palette": ["data_whoosh", "node_ping", "soft_chime"],
    },
}


def get_production_profile(category_id: str) -> dict[str, Any]:
    cid = (category_id or "").lower()
    if cid in ("horror", "suspense"):
        return PRODUCTION_PROFILES["horror"]
    if cid in ("mystery", "thriller"):
        return PRODUCTION_PROFILES["mystery"]
    if cid in ("emotional_stories", "motivational_stories", "entertainment"):
        return PRODUCTION_PROFILES["emotional"]
    if cid in ("kids_animated_songs", "nursery_rhymes", "kids_animated_stories", "music_videos", "animated_songs"):
        return {**PRODUCTION_PROFILES["kids"], "requires_singing": cid != "kids_animated_stories"}
    return PRODUCTION_PROFILES["tech"]


def build_scene_audio_plan(
    scenes: list[dict[str, Any]],
    category_id: str,
    language: str = "en",
    native_voice_available: bool = False,
    singing_vocal_verified: bool = False,
) -> dict[str, Any]:
    """Build a complete, honest per-scene audio direction plan (dialogue, voice, music, ambience, SFX, mix)."""
    prof = get_production_profile(category_id)
    sfx_pal = prof["sfx_palette"]
    cues: list[dict[str, Any]] = []
    t_cursor = 0.0
    for idx, sc in enumerate(scenes):
        dur = float(sc.get("duration_sec") or 10.0)
        phase = str(sc.get("phase") or "scene").lower()
        # Dynamic volume curve per narrative/musical phase
        mus_vol = 0.28 if phase in ("climax", "chorus", "chorus_final") else (0.14 if phase in ("beginning", "intro") else 0.20)
        amb_vol = 0.22 if prof["key"] == "horror" else 0.10
        sfx_list = [
            {"type": sfx_pal[idx % len(sfx_pal)], "at_sec": round(t_cursor + 0.5, 2), "volume": 0.45}
        ]
        if phase in ("climax", "twist", "chorus"):
            sfx_list.append({"type": sfx_pal[(idx + 1) % len(sfx_pal)], "at_sec": round(t_cursor + dur * 0.6, 2), "volume": 0.60})
        cues.append({
            "scene_index": sc.get("index", idx + 1),
            "scene_title": sc.get("title", f"Scene {idx + 1}"),
            "start_sec": round(t_cursor, 2),
            "duration_sec": dur,
            "dialogue_text": str(sc.get("caption") or sc.get("beat") or ""),
            "voice_identity": f"{sc.get('character_name', prof['default_character'])} ({language})",
            "voice_status": "native_tts_ready" if native_voice_available else f"unavailable_{language}_voice",
            "music_mood": prof["music_mood"],
            "music_volume": mus_vol,
            "ambience": prof["ambience"],
            "ambience_volume": amb_vol,
            "sfx_events": sfx_list,
            "transition": "crossfade_0.4s" if idx > 0 else "fade_in_0.5s",
        })
        t_cursor += dur

    limitations: list[str] = []
    if not native_voice_available and language != "en":
        limitations.append(f"No native '{language}' desktop TTS voice installed; spoken dialogue NOT faked with English TTS.")
    if prof["requires_singing"] and not singing_vocal_verified:
        limitations.append("Genuine sung vocal track unavailable under ₹0 policy; speech is NEVER substituted for singing.")

    return {
        "profile_key": prof["key"],
        "total_duration_sec": round(t_cursor, 2),
        "language": language,
        "requires_singing": prof["requires_singing"],
        "singing_vocal_verified": singing_vocal_verified,
        "native_voice_available": native_voice_available,
        "music_mood": prof["music_mood"],
        "ambience": prof["ambience"],
        "scene_cues": cues,
        "limitations": limitations,
        "mix_note": "Layered procedural ambience + dynamic music curve + timed transition SFX synthesized via local AudioEngine/FFmpeg.",
    }

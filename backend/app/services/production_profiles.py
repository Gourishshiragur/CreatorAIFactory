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


from app.services.production_script import strip_non_spoken_directions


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
        raw_dlg = str(sc.get("dialogue") or "")
        clean_dlg = strip_non_spoken_directions(raw_dlg)
        cues.append({
            "scene_index": sc.get("index", idx + 1),
            "scene_title": sc.get("title", f"Scene {idx + 1}"),
            "start_sec": round(t_cursor, 2),
            "duration_sec": dur,
            "visual_beat": str(sc.get("beat") or sc.get("caption") or ""),
            "dialogue_text": clean_dlg,  # Strictly spoken dialogue only — NEVER visual beat/camera notes!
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


class ProductionDirectorManager:
    """Single creative manager deciding visual engine priority (Cinematic AI → 3D Blender → 2D Last),
    music tune & intensity, SFX/ambience palette, voice plan, camera style & pacing per content type."""

    DEFAULT_WATERFALL = [
        {"tier": 1, "engine": "ai_video_cloud", "provider": "hf_zerogpu_video", "label": "Cinematic AI Video (First Choice)"},
        {"tier": 2, "engine": "blender_bpy", "provider": "blender_3d_local", "label": "Blender 3D Animation (Second Choice)"},
        {"tier": 3, "engine": "2d_procedural", "provider": "caif_2d_animator", "label": "High-End 2D Procedural (Last Option Only)"},
    ]

    def plan_content_direction(
        self,
        category_id: str,
        title: str = "",
        prompt: str = "",
        language: str = "hi",
        explicit_engine: str = "auto_best_quality",
    ) -> dict[str, Any]:
        cid = (category_id or "").lower()
        hay = f"{cid} {title} {prompt}".lower()
        prof = get_production_profile(cid)

        # Smart content-based mood & music tune detection (catches horror/thriller keywords even in general categories!)
        if any(k in hay for k in ("horror", "ghost", "train 000", "platform 0", "भूत", "डरावना", "खौफ", "scary", "haunted", "demon", "thriller")):
            music_mood = "horror"
            music_volume = 0.62
            music_desc = "Theatrical horror-thriller score: beating sub-bass braam, bowed tritone screech, accelerating dread pulse, waterphone stingers & cold wind."
            pacing = "slow_build_to_shock_climax"
            visual_style = "Photorealistic dark Indian cinema — wet fog, chiaroscuro amber/teal lighting, shadows, realistic human acting."
            sfx_palette = ["train_rumble", "whisper_wind", "footsteps", "heartbeat", "door_slam", "horror_impact"]
            voice_roles = ["man", "announcer", "girl", "supernatural"]
        elif any(k in hay for k in ("mystery", "detective", "suspense", "secret", "crime", "रहस्य")):
            music_mood = "mystery"
            music_volume = 0.42
            music_desc = "Noir suspense pulse with low minor chords, tense swells & subtle clock/hall ambience."
            pacing = "clue_reveal_suspense"
            visual_style = "Cinematic noir contrast, controlled dolly reveals, dramatic silhouettes & shallow depth of field."
            sfx_palette = ["whisper_wind", "footsteps", "heartbeat", "riser"]
            voice_roles = ["man", "narrator", "announcer"]
        elif prof["key"] == "kids":
            music_mood = "kids"
            music_volume = 0.48
            music_desc = "Bright cheerful bouncy major-key melody (arpeggios + playful rhythm). Actual singing required for songs (never speech)."
            pacing = "energetic_playful_beats"
            visual_style = "Vibrant colorful cinematic 3D/AI animation, expressive cheerful characters, sunny environments & smooth dancing."
            sfx_palette = ["pop", "chime", "whoosh"]
            voice_roles = ["girl", "narrator"]
        elif prof["key"] == "tech":
            music_mood = "tech"
            music_volume = 0.22
            music_desc = "Clean minimal modern pulse kept low under crisp technical narration & code walkthroughs."
            pacing = "clear_structured_explainer"
            visual_style = "Cinematic intro hook paired with high-contrast animated architecture diagrams & source-grounded code demos."
            sfx_palette = ["whoosh", "chime", "pop"]
            voice_roles = ["narrator", "man"]
        else:
            music_mood = "uplifting"
            music_volume = 0.36
            music_desc = "Warm emotional swelling chords with gentle dynamic build toward the closing message."
            pacing = "story_arc_emotional_build"
            visual_style = "Warm golden-hour cinematic realism, expressive faces, natural depth & smooth camera motion."
            sfx_palette = ["whoosh", "chime"]
            voice_roles = ["man", "narrator", "girl"]

        # Always keep Cinematic AI Video FIRST -> Blender 3D SECOND -> 2D Procedural LAST!
        waterfall = list(self.DEFAULT_WATERFALL)
        if explicit_engine and explicit_engine != "auto_best_quality":
            chosen = next((w for w in waterfall if w["engine"] == explicit_engine), waterfall[0])
            ordered = [chosen] + [w for w in waterfall if w["engine"] != explicit_engine]
        else:
            ordered = waterfall

        voice_engine = "piper_tts_hindi" if language.lower().startswith("hi") else ("windows_sapi5_or_groq_orpheus" if language.lower().startswith("en") else f"pending_native_{language}")
        rationale = (
            f"For '{prof['key']}' content, ProductionDirectorManager prioritizes Cinematic AI Video first, "
            f"Blender 3D second, and 2D Procedural strictly as the last option. "
            f"Selected '{music_mood}' score (vol {music_volume}) with {len(sfx_palette)} SFX cues and '{voice_engine}' voice routing."
        )
        return {
            "profile_key": prof["key"],
            "language": language,
            "visual_style": visual_style,
            "lighting": prof["lighting"],
            "camera_style": prof["camera_style"],
            "pacing": pacing,
            "visual_priority_waterfall": ordered,
            "primary_engine": ordered[0]["engine"],
            "last_resort_engine": "2d_procedural",
            "music": {
                "mood": music_mood,
                "volume": music_volume,
                "description": music_desc,
                "requires_singing": prof["requires_singing"],
            },
            "sfx_palette": sfx_palette,
            "ambience": prof["ambience"],
            "voice_direction": {
                "provider": voice_engine,
                "roles": voice_roles,
                "note": "Hindi defaults to verified Piper ONNX (rohan/priyamvada); English/Kids Songs never substitute speech for singing.",
            },
            "rationale": rationale,
        }

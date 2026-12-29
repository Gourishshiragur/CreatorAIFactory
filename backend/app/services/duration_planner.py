from __future__ import annotations

import math
from typing import Any

from app.catalog import FORMAT_PROFILES, get_category

# Content-specific guidelines (recommendations, NOT hard maximum caps).
# Format: (min_rec_sec, default_target_sec, typical_high_sec, arc_type, label)
CONTENT_DURATION_GUIDELINES: dict[str, tuple[int, int, int, str, str]] = {
    "kids_animated_songs": (120, 150, 240, "song", "Kids' songs: min 2 min, normally 2–4 min"),
    "nursery_rhymes": (120, 140, 180, "song", "Nursery rhymes: 2–3 min"),
    "music_videos": (120, 180, 300, "song", "Music videos: match complete original song duration"),
    "animated_songs": (120, 165, 240, "song", "Animated songs: match complete original song duration"),
    "kids_animated_stories": (180, 240, 480, "story", "Kids' animated stories: 3–8 min"),
    "horror": (120, 360, 720, "story", "Horror stories: min 2 min, normally 5–12 min"),
    "thriller": (300, 480, 900, "story", "Thriller: 5–15 min"),
    "mystery": (300, 480, 900, "story", "Mystery: 5–15 min"),
    "suspense": (300, 420, 900, "story", "Suspense: 5–15 min"),
    "emotional_stories": (180, 300, 480, "story", "Emotional stories: 3–8 min"),
    "motivational_stories": (120, 210, 300, "story", "Motivational stories: 2–5 min"),
    "entertainment": (120, 240, 480, "story", "Entertainment: 2–8 min"),
    "technology": (300, 420, 900, "tech", "Technology videos: 5–15 min"),
    "artificial_intelligence": (300, 480, 900, "tech", "AI videos: 5–15 min"),
    "science_education": (300, 420, 900, "tech", "Science & education: 5–15 min"),
    "data_engineering": (300, 480, 1200, "tech", "Data Engineering tutorials: 5–20 min"),
    "interview_preparation": (300, 420, 900, "tech", "Interview prep: 5–15 min"),
    "career_guidance": (240, 360, 720, "tech", "Career guidance: 4–12 min"),
    "trending_subjects": (180, 300, 600, "tech", "Trending subjects: 3–10 min"),
    "discovered_trends": (180, 300, 600, "tech", "Discovered trends: 3–10 min"),
}

# Variable pacing weights per narrative / musical / educational arc beat.
# Notice: suspense hooks, climaxes, choruses, and deep demos breathe naturally
# instead of robotic equal splitting.
ARC_TEMPLATES: dict[str, list[dict[str, Any]]] = {
    "story": [
        {"title": "Opening Hook & Atmosphere", "phase": "beginning", "action": "walk", "camera": "wide_establish", "mood": "tense", "weight": 0.90, "beat": "Establish eerie setting, stakes, and opening hook."},
        {"title": "Inciting Discovery", "phase": "beginning", "action": "interact", "camera": "dolly_in", "mood": "curious", "weight": 1.00, "beat": "Character uncovers the anomaly or central clue."},
        {"title": "Rising Tension", "phase": "development", "action": "walk", "camera": "orbit_left", "mood": "tense", "weight": 1.15, "beat": "Environment shifts as clues deepen and pacing builds."},
        {"title": "Investigation & Setback", "phase": "development", "action": "talk", "camera": "orbit_right", "mood": "tense", "weight": 1.10, "beat": "A disturbing discovery raises stakes and doubt."},
        {"title": "Climax & Confrontation", "phase": "climax", "action": "talk", "camera": "low_hero", "mood": "tense", "weight": 1.35, "beat": "Peak dramatic confrontation and turning point."},
        {"title": "Twist & Reveal", "phase": "climax", "action": "wave", "camera": "dolly_in", "mood": "surprised", "weight": 1.05, "beat": "Unexpected reveal reframes everything before."},
        {"title": "Aftermath & Resolution", "phase": "ending", "action": "walk", "camera": "orbit_left", "mood": "neutral", "weight": 0.85, "beat": "Consequences settle as tension exhales."},
        {"title": "Final Echo & Closing Shot", "phase": "ending", "action": "talk", "camera": "pull_back", "mood": "neutral", "weight": 0.85, "beat": "Complete haunting takeaway and clear ending."},
    ],
    "tech": [
        {"title": "Hook & Real Problem", "phase": "beginning", "action": "wave", "camera": "wide_establish", "mood": "confident", "weight": 0.85, "beat": "Define the concrete engineering problem and goal."},
        {"title": "Architecture Overview", "phase": "beginning", "action": "explain", "camera": "dolly_in", "mood": "confident", "weight": 1.00, "beat": "Map components, data flow, and system boundaries."},
        {"title": "Source Ingestion", "phase": "development", "action": "interact", "camera": "orbit_left", "mood": "confident", "weight": 1.15, "beat": "Trace raw input, schema checks, and watermarks."},
        {"title": "Core Transform & Logic", "phase": "development", "action": "talk", "camera": "low_hero", "mood": "happy", "weight": 1.35, "beat": "Walk through MERGE, idempotency, and business logic."},
        {"title": "Edge Cases & Quality Checks", "phase": "development", "action": "explain", "camera": "orbit_right", "mood": "confident", "weight": 1.15, "beat": "Cover retries, data quality, and failure handling."},
        {"title": "Scale & Optimization", "phase": "climax", "action": "interact", "camera": "dolly_in", "mood": "confident", "weight": 1.10, "beat": "Explain partitioning, performance, and cost awareness."},
        {"title": "Live Demo Recap", "phase": "ending", "action": "talk", "camera": "orbit_left", "mood": "happy", "weight": 0.90, "beat": "Summarize real output and interview takeaways."},
        {"title": "Conclusion & Next Step", "phase": "ending", "action": "wave", "camera": "pull_back", "mood": "happy", "weight": 0.75, "beat": "Close cleanly with actionable takeaway."},
    ],
    "song": [
        {"title": "Musical Intro", "phase": "intro", "action": "wave", "camera": "wide_establish", "mood": "happy", "weight": 0.65, "beat": "Establish tempo, melody motif, and joyful welcome."},
        {"title": "Verse 1", "phase": "verse", "action": "walk", "camera": "orbit_left", "mood": "happy", "weight": 1.15, "beat": "Introduce lyrics theme and character actions."},
        {"title": "Chorus 1", "phase": "chorus", "action": "dance", "camera": "orbit_right", "mood": "happy", "weight": 1.25, "beat": "Catchy sing-along hook with energetic choreography."},
        {"title": "Verse 2", "phase": "verse", "action": "interact", "camera": "dolly_in", "mood": "curious", "weight": 1.15, "beat": "Expand playful imagery and learning beats."},
        {"title": "Chorus 2", "phase": "chorus", "action": "dance", "camera": "low_hero", "mood": "happy", "weight": 1.20, "beat": "Repetition reinforces melody and movement."},
        {"title": "Bridge & Breakdown", "phase": "bridge", "action": "walk", "camera": "orbit_left", "mood": "curious", "weight": 0.95, "beat": "Musical contrast before the call-and-response."},
        {"title": "Call & Response", "phase": "bridge", "action": "talk", "camera": "dolly_in", "mood": "happy", "weight": 0.90, "beat": "Clap-along interactive moment with kids."},
        {"title": "Final Chorus Lift", "phase": "chorus", "action": "dance", "camera": "orbit_right", "mood": "happy", "weight": 1.30, "beat": "Energetic climax chorus with full stage motion."},
        {"title": "Musical Outro", "phase": "outro", "action": "wave", "camera": "pull_back", "mood": "happy", "weight": 0.70, "beat": "Warm smiling farewell resolving cleanly on tonic."},
    ],
}

COMPLEXITY_EXPAND_TERMS = (
    "complete", "full", "deep dive", "tutorial", "course", "walkthrough", "epic",
    "chapter", "multi-scene", "end-to-end", "step by step", "pipeline", "architecture",
    "detailed", "extended", "mystery", "investigation", "twist", "horror story",
)
COMPLEXITY_COMPACT_TERMS = ("quick", "short", "brief", "teaser", "promo", "recap", "hook only", "mini")

# Categories that must never be silently truncated below 120 seconds for final films.
CINEMATIC_MIN_120_CATEGORIES = frozenset({
    "horror", "thriller", "mystery", "suspense",
    "emotional_stories", "motivational_stories", "kids_animated_stories",
    "kids_animated_songs", "nursery_rhymes", "music_videos", "animated_songs",
})


def required_min_duration_for_category(category_id: str, format_profile: str = "youtube_long") -> int:
    """Return mandatory minimum final-film duration (seconds) for a category."""
    cid = (category_id or "").lower()
    if cid in CINEMATIC_MIN_120_CATEGORIES:
        if format_profile in ("youtube_short", "instagram_reel") and cid not in ("horror", "thriller", "mystery", "suspense"):
            return 30
        return 120
    return 120 if format_profile == "youtube_long" else 30


# Calibrated from real measured Blender 5.3.1 CPU render on Intel i5-8350U / UHD 620 / 16 GB RAM:
# 120s @ 640x360, frame_step=2 took ~197s (~1.64s wall-clock per video second).
BLENDER_CPU_SEC_PER_VIDEO_SEC = 1.65
PROC_2D_SEC_PER_VIDEO_SEC = 0.55


def _fmt_mmss(sec: int | float) -> str:
    s = int(round(sec))
    return f"{s // 60}m {s % 60:02d}s"


def _allocate_weighted_durations(template: list[dict[str, Any]], total_sec: int) -> list[int]:
    """Allocate integer durations proportional to narrative/musical pacing weights summing EXACTLY to total_sec."""
    n = len(template)
    w_sum = sum(float(s["weight"]) for s in template) or float(n)
    raw = [total_sec * (float(s["weight"]) / w_sum) for s in template]
    # Keep every scene at least 4s so transitions never strobe
    min_scene = 4 if total_sec >= n * 4 else 1
    floors = [max(min_scene, int(math.floor(x))) for x in raw]
    diff = total_sec - sum(floors)
    remainders = sorted(range(n), key=lambda i: (raw[i] - math.floor(raw[i])), reverse=True)
    idx = 0
    while diff > 0:
        floors[remainders[idx % n]] += 1
        diff -= 1
        idx += 1
    idx = 0
    # If floor clamp pushed sum above total_sec, trim largest scenes
    while diff < 0:
        cand = sorted(range(n), key=lambda i: floors[i], reverse=True)[0]
        if floors[cand] <= 1:
            break
        floors[cand] -= 1
        diff += 1
        idx += 1
    return floors


class DurationPlanner:
    """Intelligent Duration Planner for CAIF's Lead Orchestrator.

    Analyzes category, prompt complexity, audience, platform limits, story arc,
    and actual song audio length to recommend complete, well-paced video durations
    without imposing a fixed 120-second limit.
    """

    def plan(
        self,
        prompt: str,
        category: str,
        platform: str = "youtube_long",
        aspect_ratio: str = "16:9",
        duration_mode: str = "ai_decide",
        custom_duration_sec: int | None = None,
        min_duration_sec: int | None = None,
        preferred_duration_sec: int | None = None,
        max_duration_sec: int | None = None,
        target_age_group: str = "",
        actual_audio_duration_sec: float | None = None,
        song_structure: list[str] | None = None,
        script_word_count: int = 0,
        render_engine: str = "blender_bpy",
        character_name: str = "Pipeline Mentor",
        environment: str = "studio_stage",
    ) -> dict[str, Any]:
        cat = get_category(category)
        cat_id = cat["id"]
        min_rec, default_target, high_rec, arc_type, guideline_label = CONTENT_DURATION_GUIDELINES.get(
            cat_id, (120, 240, 600, "tech", "General video: 2–10 min")
        )
        # Horror & cinematic thriller/mystery/suspense stories MUST have an absolute minimum
        # of 120s for final assembled films, regardless of platform or custom short defaults.
        hard_min_floor = required_min_duration_for_category(cat_id, platform)
        if cat_id in ("horror", "thriller", "mystery", "suspense"):
            min_rec = max(min_rec, 120)
            default_target = max(default_target, 300)
        is_song = arc_type == "song" or bool(cat.get("requires_singing"))
        is_story = arc_type == "story"

        fmt = FORMAT_PROFILES.get(platform, FORMAT_PROFILES["youtube_long"])
        platform_limit = fmt.get("max_duration_sec") if platform in ("youtube_short", "instagram_reel") else None
        if aspect_ratio == "9:16" and platform == "youtube_short":
            platform_limit = 180  # Current YouTube Shorts platform limit (3 minutes)

        reasons: list[str] = [guideline_label]

        # Validate impossible user constraint combinations honestly
        if min_duration_sec is not None and max_duration_sec is not None and min_duration_sec > max_duration_sec:
            return {
                "ok": False,
                "conflict": True,
                "error": f"Impossible duration constraints: minimum ({min_duration_sec}s) exceeds maximum ({max_duration_sec}s).",
                "duration_mode": duration_mode,
            }
        if platform_limit is not None and min_duration_sec is not None and min_duration_sec > platform_limit:
            return {
                "ok": False,
                "conflict": True,
                "error": (
                    f"Platform conflict: requested minimum ({min_duration_sec}s) exceeds "
                    f"{fmt['name']} limit ({platform_limit}s). Switch platform to YouTube Long-Form or lower the minimum."
                ),
                "duration_mode": duration_mode,
                "platform_limit_sec": platform_limit,
            }
        if is_song and actual_audio_duration_sec and max_duration_sec is not None and math.ceil(actual_audio_duration_sec) > max_duration_sec:
            return {
                "ok": False,
                "conflict": True,
                "error": (
                    f"Song truncation blocked: complete song audio is {actual_audio_duration_sec:.1f}s, which exceeds "
                    f"maximum ({max_duration_sec}s). CAIF never truncates a song to fit a shorter cap."
                ),
                "duration_mode": duration_mode,
            }
        if duration_mode == "custom_exact" and custom_duration_sec is not None:
            if min_duration_sec is not None and custom_duration_sec < min_duration_sec:
                return {
                    "ok": False,
                    "conflict": True,
                    "error": f"Custom exact duration ({custom_duration_sec}s) is below requested minimum ({min_duration_sec}s).",
                    "duration_mode": duration_mode,
                }
            if max_duration_sec is not None and custom_duration_sec > max_duration_sec:
                return {
                    "ok": False,
                    "conflict": True,
                    "error": f"Custom exact duration ({custom_duration_sec}s) exceeds requested maximum ({max_duration_sec}s).",
                    "duration_mode": duration_mode,
                }
            if is_song and actual_audio_duration_sec and custom_duration_sec < math.floor(actual_audio_duration_sec):
                return {
                    "ok": False,
                    "conflict": True,
                    "error": (
                        f"Custom exact duration ({custom_duration_sec}s) would truncate the complete song "
                        f"({actual_audio_duration_sec:.1f}s). Increase duration or switch to AI Decide."
                    ),
                    "duration_mode": duration_mode,
                }
            if platform_limit is not None and custom_duration_sec > platform_limit:
                return {
                    "ok": False,
                    "conflict": True,
                    "error": f"Custom exact duration ({custom_duration_sec}s) exceeds {fmt['name']} limit ({platform_limit}s).",
                    "duration_mode": duration_mode,
                    "platform_limit_sec": platform_limit,
                }

        # --- Determine target duration ---
        prompt_l = (prompt or "").lower()
        word_count = len((prompt or "").split())
        effective_min = min_duration_sec if min_duration_sec is not None else min_rec
        effective_max = max_duration_sec

        if duration_mode == "custom_exact" and custom_duration_sec is not None:
            target_sec = int(custom_duration_sec)
            reasons.append(f"Honoring explicit custom exact duration of {target_sec}s ({_fmt_mmss(target_sec)}).")
        elif is_song and actual_audio_duration_sec and actual_audio_duration_sec > 0:
            # Song rule: match complete audio track duration, NEVER truncate!
            target_sec = int(math.ceil(actual_audio_duration_sec))
            reasons.append(
                f"Matched strictly to the complete song audio track ({actual_audio_duration_sec:.1f}s) so intro, verses, chorus, bridge, and outro finish cleanly without truncation."
            )
            if target_sec < effective_min:
                reasons.append(f"Note: song audio ({target_sec}s) is shorter than guideline minimum ({effective_min}s); extend song verses/chorus rather than padding silent video.")
        else:
            # Intelligent AI Decide analysis
            target_sec = int(preferred_duration_sec) if preferred_duration_sec else default_target
            if preferred_duration_sec:
                reasons.append(f"Anchored around preferred duration ({preferred_duration_sec}s).")

            # Adjust by prompt complexity & script length
            expand_hits = sum(1 for kw in COMPLEXITY_EXPAND_TERMS if kw in prompt_l)
            compact_hits = sum(1 for kw in COMPLEXITY_COMPACT_TERMS if kw in prompt_l)
            if word_count >= 25 or expand_hits >= 2:
                boost = min(high_rec - default_target, 90 * max(1, expand_hits - 1)) if high_rec > default_target else 60
                target_sec += max(45, boost // 2)
                reasons.append(f"Increased duration for rich prompt complexity ({word_count} words, {expand_hits} depth cues).")
            elif compact_hits > 0 and min_duration_sec is None and not is_song:
                target_sec = max(min_rec, target_sec - 60)
                reasons.append("Tightened pacing because prompt requests a shorter/focused format.")

            if script_word_count > 40:
                # ~135 spoken words per minute + breathing room for visual beats
                script_est = int(math.ceil((script_word_count / 135.0) * 60.0 + 18))
                if script_est > target_sec:
                    target_sec = script_est
                    reasons.append(f"Expanded to {script_est}s to cover full script ({script_word_count} words) without rushing.")

            if target_age_group:
                age_l = target_age_group.lower()
                if any(tok in age_l for tok in ("2-4", "toddler", "preschool", "3-5")):
                    target_sec = min(target_sec, 180 if is_song else 240)
                    reasons.append(f"Kept engaging pacing suitable for age group '{target_age_group}'.")

            if platform_limit is not None and target_sec > platform_limit:
                target_sec = platform_limit
                reasons.append(f"Fitted within {fmt['name']} platform limit ({platform_limit}s).")

            # Apply user min/max constraints cleanly (guidelines are NOT hard max caps!)
            if cat_id in ("horror", "thriller", "mystery", "suspense") and target_sec < 120:
                target_sec = 120
                reasons.append("Enforced mandatory 120-second minimum for horror/cinematic final films.")
            if target_sec < effective_min:
                if platform_limit is not None and effective_min > platform_limit and cat_id not in ("horror", "thriller", "mystery", "suspense"):
                    target_sec = platform_limit
                    reasons.append(f"Capped to {fmt['name']} limit ({platform_limit}s); guideline min ({effective_min}s) requires long-form.")
                else:
                    target_sec = effective_min
                    reasons.append(f"Raised to meet minimum duration requirement ({effective_min}s).")
            if effective_max is not None and target_sec > effective_max:
                if cat_id in ("horror", "thriller", "mystery", "suspense") and effective_max < 120:
                    return {
                        "ok": False,
                        "conflict": True,
                        "error": (
                            f"Duration policy blocked: maximum ({effective_max}s) is below the mandatory 120s "
                            f"minimum for horror/cinematic final films. Use preview rendering for short clips."
                        ),
                        "duration_mode": duration_mode,
                        "min_required_sec": 120,
                    }
                target_sec = effective_max
                reasons.append(f"Capped to requested maximum duration ({effective_max}s).")
        if duration_mode == "custom_exact" and cat_id in ("horror", "thriller", "mystery", "suspense") and target_sec < 120:
            # Explicit conflict — do not silently produce a 5s/16s final horror film
            return {
                "ok": False,
                "conflict": True,
                "error": (
                    f"Duration policy blocked: horror/cinematic final films require at least 120s "
                    f"(received {target_sec}s). Use preview rendering for short technical tests."
                ),
                "duration_mode": duration_mode,
                "min_required_sec": 120,
            }

            # For songs without pre-generated audio, ensure minimum 2 minutes (unless user explicitly overrode platform)
            if is_song and platform_limit is None and min_duration_sec is None and target_sec < 120:
                target_sec = 120
                reasons.append("Enforced 2-minute minimum guideline for complete song structure (intro, verses, chorus, bridge, outro).")

        # --- Build variable-paced storyboard plan ---
        template_pool = ARC_TEMPLATES[arc_type]
        if is_song and song_structure:
            # Map song sections directly to storyboard beats
            chosen = []
            for idx, sec_name in enumerate(song_structure):
                base_tmpl = template_pool[min(idx, len(template_pool) - 1)]
                chosen.append({
                    **base_tmpl,
                    "title": sec_name.replace("_", " ").title(),
                    "phase": sec_name,
                })
        elif target_sec >= 240:
            chosen = list(template_pool)
        elif target_sec >= 120:
            # Pick complete arc (hook -> development -> climax -> ending, never truncated)
            if arc_type == "song":
                chosen = [template_pool[i] for i in (0, 1, 2, 3, 4, 6, 7, 8)]
            elif arc_type == "story":
                chosen = [template_pool[i] for i in (0, 1, 2, 4, 5, 7)]
            else:
                chosen = [template_pool[i] for i in (0, 1, 2, 3, 5, 7)]
        else:
            # Compact complete 4-scene arc for Shorts/Reels/previews
            if arc_type == "song":
                chosen = [template_pool[i] for i in (0, 1, 2, 8)]
            elif arc_type == "story":
                chosen = [template_pool[i] for i in (0, 2, 4, 7)]
            else:
                chosen = [template_pool[i] for i in (0, 2, 3, 7)]

        durations = _allocate_weighted_durations(chosen, target_sec)
        scenes: list[dict[str, Any]] = []
        t_cursor = 0
        for i, (tmpl, sd) in enumerate(zip(chosen, durations)):
            scenes.append({
                "index": i + 1,
                "title": tmpl["title"],
                "phase": tmpl["phase"],
                "action": tmpl["action"],
                "camera": tmpl["camera"],
                "mood": tmpl["mood"],
                "weight": tmpl["weight"],
                "beat": f"{tmpl['beat']} ({prompt[:64]})" if prompt else tmpl["beat"],
                "character_name": character_name,
                "environment": environment,
                "start_sec": t_cursor,
                "duration_sec": sd,
            })
            t_cursor += sd

        sec_rate = BLENDER_CPU_SEC_PER_VIDEO_SEC if render_engine == "blender_bpy" else PROC_2D_SEC_PER_VIDEO_SEC
        est_render_sec = round(target_sec * sec_rate + 8.0, 1)

        return {
            "ok": True,
            "conflict": False,
            "error": "",
            "category": cat_id,
            "category_name": cat["name"],
            "content_group": arc_type,
            "is_song": is_song,
            "is_story": is_story,
            "requires_singing": bool(cat.get("requires_singing")),
            "platform": platform,
            "platform_name": fmt["name"],
            "platform_limit_sec": platform_limit,
            "aspect_ratio": aspect_ratio,
            "duration_mode": duration_mode,
            "recommended_duration_sec": target_sec,
            "recommended_duration_label": _fmt_mmss(target_sec),
            "min_effective_sec": (
                max(hard_min_floor, effective_min)
                if cat_id in ("horror", "thriller", "mystery", "suspense")
                else (effective_min if platform_limit is None else min(effective_min, platform_limit))
            ),
            "max_effective_sec": effective_max,
            "guideline_label": guideline_label,
            "planned_scenes_count": len(scenes),
            "complete_arc_sections": [s["phase"] for s in scenes],
            "estimated_render_sec": est_render_sec,
            "estimated_render_label": _fmt_mmss(est_render_sec),
            "render_engine": render_engine,
            "reasoning": " ".join(reasons),
            "reasons": reasons,
            "scene_plan": scenes,
            "audio_duration_matched": bool(is_song and actual_audio_duration_sec),
            "singing_gate_note": (
                "Genuine sung vocal track required; ordinary spoken TTS is blocked from substituting for singing."
                if is_song else ""
            ),
        }

    def plan_adaptive_production_strategy(
        self,
        title: str,
        category: str,
        requested_duration_sec: int,
        style: str = "auto",
        model_max_clip_sec: float = 4.0,
        completed_scene_indices: list[int] | None = None,
        character_ids: list[str] | None = None,
        voice_identity: str = "Orus",
        environment_id: str = "default_story_env",
    ) -> dict[str, Any]:
        """Universal adaptive video generation strategy (Option A direct vs Option B multi-scene + resume)."""
        import math

        req_dur = max(4, int(requested_duration_sec))
        clip_cap = max(1.0, float(model_max_clip_sec))
        done_set = set(completed_scene_indices or [])

        if req_dur <= clip_cap:
            strategy = "OPTION_A_DIRECT_COMPLETE"
            n_scenes = 1
        else:
            strategy = "OPTION_B_MULTI_SCENE_CONNECTED"
            n_scenes = int(math.ceil(req_dur / clip_cap))

        scenes: list[dict[str, Any]] = []
        cursor = 0.0
        for idx in range(1, n_scenes + 1):
            dur = round(min(clip_cap, req_dur - cursor), 2)
            status = "completed" if idx in done_set else "pending"
            scenes.append({
                "scene_index": idx,
                "start_sec": round(cursor, 2),
                "end_sec": round(cursor + dur, 2),
                "duration_sec": dur,
                "status": status,
                "continues_from_scene": idx - 1 if idx > 1 else None,
                "character_ids": character_ids or [],
                "environment_id": environment_id,
                "voice_identity": voice_identity,
                "visual_style": style,
                "transition_in": "none" if idx == 1 else "continuity_crossfade",
            })
            cursor += dur

        completed_count = sum(1 for s in scenes if s["status"] == "completed")
        remaining = [s["scene_index"] for s in scenes if s["status"] != "completed"]
        actual_generated_sec = round(sum(s["duration_sec"] for s in scenes if s["status"] == "completed"), 2)

        return {
            "ok": True,
            "title": title,
            "category": category,
            "style": style,
            "strategy": strategy,
            "model_max_clip_sec": clip_cap,
            "requested_duration_sec": req_dur,
            "actual_generated_duration_sec": actual_generated_sec,
            "planned_scenes_count": n_scenes,
            "completed_scenes_count": completed_count,
            "remaining_scenes_count": len(remaining),
            "next_resume_scene_index": remaining[0] if remaining else None,
            "is_complete_film": (completed_count == n_scenes and actual_generated_sec + 0.5 >= req_dur),
            "never_label_preview_as_complete": True,
            "continuity_lock": {
                "character_ids": character_ids or [],
                "environment_id": environment_id,
                "voice_identity": voice_identity,
                "visual_style": style,
                "chronology_enforced": True,
            },
            "scenes": scenes,
            "zero_budget_enforced": True,
        }

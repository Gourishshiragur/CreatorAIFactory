"""Multi-source, zero-budget dynamic internet & viral-reel research engine for CAIF.

Every time a user requests a video inside CAIF, this engine runs FIRST:
1. Detects explicit style intent from the user prompt (`2d`, `3d`, `claymation`, `cinematic`, `auto`).
2. Queries live, free, legitimate public APIs (read-only, zero billing, zero scraping/CAPTCHA bypass):
   - GitHub open-source repositories (animation, video, lip-sync, voice, SFX, music)
   - Hugging Face open models (video, image, TTS, audio)
   - Hugging Face open Spaces (free community demos)
   - Hacker News Algolia API (recent open-source breakdowns & workflows)
   - Poly Haven CC0-1.0 public HDRI/texture catalog
   - Wikimedia open knowledge search (factual/cultural grounding)
   - Official YouTube Data API v3 search (ONLY if YOUTUBE_API_KEY is configured; honestly skipped otherwise)
3. Produces a Viral-Reel & Cinematic Production Grammar (hook 0-3s, shot pacing, camera movement,
   lighting/reflections, atmospheric particles, color grade, sound-design arc, voice pacing).
4. Caches every research run under `storage/research_cache/` with full source statuses & timestamps.

STRICT SAFETY: Never downloads/executes untrusted repo code, never enables billing, never invents
results when a source is offline or rate-limited.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from app.config import get_settings
from app.providers.secrets_and_policy import get_secret


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", (text or "topic").lower()).strip("_")
    return (s or "topic")[:48]


def detect_requested_style(topic: str, explicit_mode: str = "") -> dict[str, Any]:
    """Honor explicit user style requests (`2d` / `3d` / `claymation` / `cinematic` / `auto`)."""
    low = (topic or "").lower()
    exp = (explicit_mode or "").strip().lower()

    has_2d = bool(re.search(r"\b(2d|anime|shinkai|ghibli|painted|illustration|cartoon)\b", low))
    has_3d = bool(re.search(r"\b(3d|pixar|blender|cgi|unreal|godot|maya)\b", low))
    has_clay = any(k in low for k in ("claymation", "clay animation", "stop motion", "stop-motion", "clay style", "clay "))
    has_cinematic = any(k in low for k in ("cinematic", "cinema", "realistic", "photorealistic", "arri", "anamorphic", "reel", "viral", "film", "shadow", "reflection", "lighting"))

    if exp in ("2d_procedural", "2d_cinematic", "2d"):
        style_mode = "2d_cinematic"
        reason = "Explicitly selected 2D mode"
    elif exp in ("claymation", "clay"):
        style_mode = "claymation"
        reason = "Explicitly selected Claymation mode"
    elif exp in ("blender_bpy", "3d_cinematic", "3d"):
        style_mode = "3d_cinematic"
        reason = "Explicitly selected 3D mode"
    elif exp in ("photorealistic_cinema", "ai_video_cloud"):
        style_mode = "photorealistic_cinema"
        reason = "Explicitly selected photorealistic AI cinema mode"
    elif has_clay:
        style_mode = "claymation"
        reason = "Detected 'clay / claymation / stop-motion' in prompt"
    elif has_2d and not has_3d:
        style_mode = "2d_cinematic"
        reason = "Detected '2D / anime / painted' in prompt"
    elif has_3d and not has_2d:
        style_mode = "3d_cinematic"
        reason = "Detected '3D / Pixar / Blender' in prompt"
    elif has_2d and has_3d:
        style_mode = "dual_2d_and_3d"
        reason = "User requested BOTH 2D and 3D editions of the same story"
    elif has_cinematic:
        style_mode = "photorealistic_cinema"
        reason = "Detected 'cinematic / realistic / film' in prompt"
    else:
        style_mode = "auto_best_quality"
        reason = "No rigid style specified; auto-picking best free cinematic route"

    return {
        "style_mode": style_mode,
        "explicit_2d": has_2d or style_mode in ("2d_cinematic", "dual_2d_and_3d"),
        "explicit_3d": has_3d or style_mode in ("3d_cinematic", "dual_2d_and_3d"),
        "explicit_clay": has_clay or style_mode == "claymation",
        "viral_cinematic_mode": has_cinematic or style_mode in ("photorealistic_cinema", "2d_cinematic", "3d_cinematic", "dual_2d_and_3d"),
        "selection_reason": reason,
    }


def build_viral_cinematic_grammar(category: str, style_mode: str, topic: str = "") -> dict[str, Any]:
    """Structured viral-reel & cinema grammar injected into script, lighting, animation & audio."""
    low = (topic or "").lower()
    is_emotional = category in ("motivational", "emotional_stories", "motivational_stories") or any(
        k in low for k in ("father", "mother", "autism", "tear", "emotional", "struggle", "job", "family", "पिता", "माँ", "आँसू", "बेटा")
    )
    is_horror = category in ("horror", "thriller", "mystery", "suspense")
    is_rain = any(k in low for k in ("rain", "monsoon", "storm", "wet", "बारिश", "भीग"))

    if is_horror:
        return {
            "archetype": "viral_horror_cinema_reel",
            "hook_0_3s": "Cold-open sound cue (distant whistle/whisper) + tight shadow-lit eye close-up before title.",
            "shot_pacing_sec": [4.0, 6.0, 8.0],
            "lighting_recipe": "High-contrast chiaroscuro: cool cyan-blue fog vs single warm sodium/amber practical rim light, wet ground specular reflections.",
            "camera_grammar": ["slow_dolly_in", "low_angle_static", "subtle_handheld_tracking", "mirror_reflection_reveal"],
            "atmosphere_fx": ["fog_drift", "rain_streaks"] if is_rain else ["fog_drift", "cold_vignette"],
            "color_grade": "Teal-blue shadows, crushed blacks with preserved rim detail, subtle 35mm film grain (AgX Punchy).",
            "sound_design_arc": "Eerie sub-bass drone -> whispered breathing -> silence drop before scare -> sharp impact stinger.",
            "voice_pacing": "Slow deliberate suspense cadence with <short pause> beats before reveals (Enceladus whisper + Charon narrator).",
            "music_mood": "horror",
            "sfx_layers": ["whisper_wind", "heartbeat", "horror_impact"],
            "ending_retention_cue": "Final mirror/phone twist + 3s lingering ambient silence before fade-to-black.",
        }
    if is_emotional:
        return {
            "archetype": "viral_emotional_story_reel",
            "hook_0_3s": "Warm close-up of tired eyes softening into a smile in golden window sunbeams + soft solo piano note.",
            "shot_pacing_sec": [6.0, 8.0, 10.0],
            "lighting_recipe": "Motivated golden-hour sunlight through sheer curtains & cool midnight laptop blue during struggle; realistic floor/mirror specular reflections & glossy eyes.",
            "camera_grammar": ["slow_dolly_in", "intimate_over_shoulder", "mirror_tear_close_up", "golden_sunset_hug_push"],
            "atmosphere_fx": ["golden_dust_motes", "rain_streaks", "warm_sunlight_shimmer"],
            "color_grade": "Cool desaturated blues in struggle scenes warming into rich amber-gold in Act 3 resolution (AgX).",
            "sound_design_arc": "Sparse intimate piano (Am-F-C-G) -> soft rain wash -> hopeful silence beat -> warm cello/strings swell (C-G-Fmaj7-Am7).",
            "voice_pacing": "Unhurried tender storytelling with natural pauses at ellipses; soft child/dialogue lines lifted cleanly above piano.",
            "music_mood": "emotional",
            "sfx_layers": ["rain", "phone_chime"],
            "ending_retention_cue": "Golden embrace with glistening happy tears + one heartfelt takeaway line lingering over final chord.",
        }
    if category == "kids_animated_songs":
        return {
            "archetype": "viral_kids_story_song",
            "hook_0_3s": "Bright bouncing character waving directly at camera with catchy opening chime.",
            "shot_pacing_sec": [3.0, 4.5, 6.0],
            "lighting_recipe": "Soft dual softbox key/fill with cheerful pastel rim light and crisp eye catchlights.",
            "camera_grammar": ["gentle_bounce_zoom", "wide_establishing_pan", "smiling_closeup"],
            "atmosphere_fx": ["golden_dust_motes"],
            "color_grade": "Clean saturated primaries, soft shadow roll-off, zero muddy darks.",
            "sound_design_arc": "Bouncy rhythmic melody + clean vocal/singing lead + playful chime/pop transitions.",
            "voice_pacing": "Clear warm expressive cadence; note singing requires genuine SVS/vocal track (never label TTS as singing).",
            "music_mood": "kids",
            "sfx_layers": ["chime", "pop"],
            "ending_retention_cue": "Cheerful wave-out with musical cadence.",
        }
    if category == "data_engineering":
        return {
            "archetype": "viral_tech_explainer_reel",
            "hook_0_3s": "Real production incident question + animated data flow bottleneck visual.",
            "shot_pacing_sec": [4.0, 6.0, 8.0],
            "lighting_recipe": "Clean dark studio key lighting with crisp cyan/emerald accent rim lights for high code readability.",
            "camera_grammar": ["slow_dolly_in", "diagram_pan_left_right", "zoom_to_bottleneck"],
            "atmosphere_fx": ["subtle_grid_glow"],
            "color_grade": "High-contrast slate background with vibrant readable node colors.",
            "sound_design_arc": "Subtle modern pulse bed + crisp whoosh/pop cues aligned to diagram state transitions.",
            "voice_pacing": "Confident clear architect explanation — zero fluff, concrete numbers and failure causes.",
            "music_mood": "tech",
            "sfx_layers": ["whoosh", "pop", "chime"],
            "ending_retention_cue": "Concrete checklist takeaway + next architectural upgrade prompt.",
        }
    return {
        "archetype": f"viral_{style_mode}_story",
        "hook_0_3s": "Strong visual contrast frame + intriguing spoken hook in first 3 seconds.",
        "shot_pacing_sec": [5.0, 7.0, 9.0],
        "lighting_recipe": "Motivated 3-point lighting with warm key, cool fill shadow, and visible surface reflections.",
        "camera_grammar": ["slow_dolly_in", "gentle_pan", "close_up_emotion"],
        "atmosphere_fx": ["golden_dust_motes"],
        "color_grade": "AgX natural cinema roll-off with clean contrast and atmospheric depth.",
        "sound_design_arc": "Minimal intro -> rising emotional/tension bed -> clear climax -> smooth fade-out.",
        "voice_pacing": "Natural conversational pauses with clear presence normalized around -14 LUFS.",
        "music_mood": "uplifting",
        "sfx_layers": ["whoosh", "chime"],
        "ending_retention_cue": "Memorable closing frame + concise takeaway.",
    }


def _safe_get_json(client: httpx.Client, url: str, params: dict[str, Any] | None = None, headers: dict[str, str] | None = None) -> tuple[int, Any, str]:
    try:
        r = client.get(url, params=params, headers=headers)
        if r.status_code != 200:
            return r.status_code, None, f"HTTP {r.status_code}"
        return 200, r.json(), ""
    except Exception as exc:
        return 0, None, str(exc)[:180]


def _search_queries_for(category: str, style_mode: str, language: str) -> dict[str, str]:
    if style_mode in ("2d_cinematic", "dual_2d_and_3d"):
        gh_q = "2d animation"
        hf_q = "anime video"
    elif style_mode == "claymation":
        gh_q = "blender animation"
        hf_q = "claymation"
    elif style_mode == "3d_cinematic":
        gh_q = "blender python"
        hf_q = "3d animation"
    elif category == "data_engineering":
        gh_q = "manim"
        hf_q = "tts"
    else:
        gh_q = "text to video"
        hf_q = "image-to-video"

    hn_q = "open source video animation"
    if language == "hi":
        hf_tts_q = "hindi tts"
    else:
        hf_tts_q = "text to speech"
    return {"github": gh_q, "hf_video": hf_q, "hf_tts": hf_tts_q, "hn": hn_q}


def run_dynamic_internet_research(
    topic: str,
    category: str = "",
    style_mode: str = "",
    language: str = "hi",
    timeout: float = 6.0,
    enable_network: bool = True,
) -> dict[str, Any]:
    """Execute live multi-source free internet research & return structured findings + viral grammar."""
    clean_topic = (topic or "").strip()
    detected = detect_requested_style(clean_topic, explicit_mode=style_mode)
    resolved_style = detected["style_mode"]
    resolved_cat = (category or "").strip().lower()
    if not resolved_cat:
        low_t = clean_topic.lower()
        if any(k in low_t for k in ("kid", "rhyme", "nursery", "poem", "song")):
            resolved_cat = "kids_animated_songs"
        elif any(k in low_t for k in ("sql", "spark", "pyspark", "databricks", "azure", "adf", "delta", "kafka", "etl", "python", "rag", "mcp", "langgraph")):
            resolved_cat = "data_engineering"
        elif any(k in low_t for k in ("ghost", "horror", "bhoot", "platform", "haunted", "thriller", "scary", "midnight", "2:17")):
            resolved_cat = "horror"
        elif any(k in low_t for k in ("father", "mother", "autism", "tear", "emotional", "struggle", "job", "motivation", "heartwarming", "पिता", "माँ", "आँसू", "बेटा")):
            resolved_cat = "motivational"
        else:
            resolved_cat = "documentary"
    grammar = build_viral_cinematic_grammar(resolved_cat, resolved_style, clean_topic)
    queries = _search_queries_for(resolved_cat, resolved_style, language)

    source_statuses: list[dict[str, Any]] = []
    github_repos: list[dict[str, Any]] = []
    hf_models: list[dict[str, Any]] = []
    hf_spaces: list[dict[str, Any]] = []
    hn_articles: list[dict[str, Any]] = []
    polyhaven_hdris: list[dict[str, Any]] = []
    wiki_context: list[dict[str, Any]] = []
    youtube_refs: list[dict[str, Any]] = []

    if enable_network:
        ua = {"User-Agent": "CreatorAIFactory/2.0 (https://github.com/Gourishshiragur/CreatorAIFactory; local-creator-tool)"}
        with httpx.Client(timeout=timeout, headers=ua, follow_redirects=True) as client:
            # 1. GitHub Open-Source Repositories
            code, data, err = _safe_get_json(
                client,
                "https://api.github.com/search/repositories",
                params={"q": f"{queries['github']} stars:>100", "sort": "stars", "order": "desc", "per_page": 5},
                headers={"Accept": "application/vnd.github+json"},
            )
            if code == 200 and isinstance(data, dict):
                for it in data.get("items") or []:
                    github_repos.append({
                        "name": it.get("full_name", ""),
                        "stars": int(it.get("stargazers_count") or 0),
                        "license": (it.get("license") or {}).get("spdx_id") or "VERIFY",
                        "url": it.get("html_url", ""),
                        "description": (it.get("description") or "")[:140],
                        "auto_installed": False,
                    })
                source_statuses.append({"source": "github_repos", "ok": True, "count": len(github_repos)})
            else:
                source_statuses.append({"source": "github_repos", "ok": False, "error": err or f"HTTP {code}"})

            # 2. Hugging Face Open Models (video + Hindi/expressive TTS)
            for label, q in (("hf_models_visual", queries["hf_video"]), ("hf_models_voice", queries["hf_tts"])):
                code, data, err = _safe_get_json(
                    client,
                    "https://huggingface.co/api/models",
                    params={"search": q, "sort": "downloads", "direction": "-1", "limit": 4},
                )
                if code == 200 and isinstance(data, list):
                    for m in data:
                        hf_models.append({
                            "id": m.get("id", ""),
                            "kind": "voice" if "voice" in label else "visual",
                            "downloads": int(m.get("downloads") or 0),
                            "likes": int(m.get("likes") or 0),
                            "pipeline_tag": m.get("pipeline_tag") or "",
                            "url": f"https://huggingface.co/{m.get('id', '')}",
                        })
                    source_statuses.append({"source": label, "ok": True, "count": len(data)})
                else:
                    source_statuses.append({"source": label, "ok": False, "error": err or f"HTTP {code}"})

            # 3. Hugging Face Spaces (free community demos)
            code, data, err = _safe_get_json(
                client,
                "https://huggingface.co/api/spaces",
                params={"search": queries["hf_video"], "sort": "likes", "direction": "-1", "limit": 4},
            )
            if code == 200 and isinstance(data, list):
                for sp in data:
                    hf_spaces.append({
                        "id": sp.get("id", ""),
                        "likes": int(sp.get("likes") or 0),
                        "sdk": sp.get("sdk") or "",
                        "url": f"https://huggingface.co/spaces/{sp.get('id', '')}",
                    })
                source_statuses.append({"source": "hf_spaces", "ok": True, "count": len(hf_spaces)})
            else:
                source_statuses.append({"source": "hf_spaces", "ok": False, "error": err or f"HTTP {code}"})

            # 4. Hacker News community discussions & open-source workflows
            code, data, err = _safe_get_json(
                client,
                "https://hn.algolia.com/api/v1/search",
                params={"query": queries["hn"], "tags": "story", "hitsPerPage": 4},
            )
            if code == 200 and isinstance(data, dict):
                for h in data.get("hits") or []:
                    if h.get("title"):
                        hn_articles.append({
                            "title": str(h.get("title"))[:140],
                            "points": int(h.get("points") or 0),
                            "url": h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                        })
                source_statuses.append({"source": "hacker_news", "ok": True, "count": len(hn_articles)})
            else:
                source_statuses.append({"source": "hacker_news", "ok": False, "error": err or f"HTTP {code}"})

            # 5. Poly Haven CC0-1.0 live HDRI catalog (sample top matching lighting environments)
            code, data, err = _safe_get_json(client, "https://api.polyhaven.com/assets", params={"t": "hdris"})
            if code == 200 and isinstance(data, dict):
                kw = ("night", "dark", "moon") if resolved_cat == "horror" else ("sunrise", "sunset", "morning", "warm", "studio")
                for aid, meta in data.items():
                    cats = " ".join((meta.get("categories") or [])) + " " + " ".join((meta.get("tags") or []))
                    if any(k in (aid + " " + cats).lower() for k in kw):
                        polyhaven_hdris.append({
                            "id": aid,
                            "name": meta.get("name") or aid,
                            "license": "CC0-1.0",
                            "url": f"https://polyhaven.com/a/{aid}",
                        })
                        if len(polyhaven_hdris) >= 4:
                            break
                source_statuses.append({"source": "polyhaven_cc0", "ok": True, "count": len(polyhaven_hdris)})
            else:
                source_statuses.append({"source": "polyhaven_cc0", "ok": False, "error": err or f"HTTP {code}"})

            # 6. Wikimedia open knowledge search (factual grounding)
            wiki_term = " ".join(re.findall(r"[A-Za-z]{3,}", clean_topic)[:4]) or resolved_cat.replace("_", " ")
            code, data, err = _safe_get_json(
                client,
                "https://en.wikipedia.org/w/api.php",
                params={"action": "opensearch", "search": wiki_term, "limit": 3, "namespace": 0, "format": "json"},
            )
            if code == 200 and isinstance(data, list) and len(data) >= 4:
                for t_lbl, desc, url in zip(data[1], data[2], data[3]):
                    wiki_context.append({"title": t_lbl, "summary": desc[:160], "url": url})
                source_statuses.append({"source": "wikimedia", "ok": True, "count": len(wiki_context)})
            else:
                source_statuses.append({"source": "wikimedia", "ok": False, "error": err or f"HTTP {code}"})

            # 7. Official YouTube Data API v3 viral reference search (ONLY if YOUTUBE_API_KEY configured)
            yt_key = get_secret("YOUTUBE_API_KEY")
            if yt_key:
                yt_q = f"{resolved_cat.replace('_', ' ')} cinematic {'hindi' if language == 'hi' else ''} story"
                code, data, err = _safe_get_json(
                    client,
                    "https://www.googleapis.com/youtube/v3/search",
                    params={"part": "snippet", "q": yt_q, "type": "video", "order": "viewCount", "maxResults": 4, "key": yt_key},
                )
                if code == 200 and isinstance(data, dict):
                    for v in data.get("items") or []:
                        sn = v.get("snippet") or {}
                        vid = (v.get("id") or {}).get("videoId") or ""
                        youtube_refs.append({
                            "title": (sn.get("title") or "")[:120],
                            "channel": sn.get("channelTitle") or "",
                            "url": f"https://www.youtube.com/watch?v={vid}" if vid else "",
                        })
                    source_statuses.append({"source": "youtube_data_v3", "ok": True, "count": len(youtube_refs)})
                else:
                    source_statuses.append({"source": "youtube_data_v3", "ok": False, "error": err or f"HTTP {code}"})
            else:
                source_statuses.append({"source": "youtube_data_v3", "ok": False, "skipped": True, "error": "YOUTUBE_API_KEY not configured (official read-only search skipped)"})
    else:
        source_statuses.append({"source": "network_disabled", "ok": False, "skipped": True, "error": "Offline mode requested — using local viral-reel cinema playbook only."})

    now_iso = datetime.now(timezone.utc).isoformat()
    result: dict[str, Any] = {
        "ok": True,
        "researched_at": now_iso,
        "topic": clean_topic,
        "category": resolved_cat,
        "language": language,
        "style_detection": detected,
        "viral_cinematic_grammar": grammar,
        "sources_checked": source_statuses,
        "sources_succeeded": sum(1 for s in source_statuses if s.get("ok")),
        "sources_total": len(source_statuses),
        "github_repos": github_repos,
        "hf_models": hf_models,
        "hf_spaces": hf_spaces,
        "hn_articles": hn_articles,
        "polyhaven_hdris": polyhaven_hdris,
        "wiki_context": wiki_context,
        "youtube_references": youtube_refs,
        "zero_budget_enforced": True,
        "safety_note": (
            "All discovery is read-only across free public APIs. No paid APIs, no scraping/CAPTCHA bypass, "
            "and no blind execution of downloaded code."
        ),
    }

    # Persist cache artifact for auditability inside the app
    try:
        cache_dir = get_settings().storage_dir / "research_cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_path = cache_dir / f"{_slugify(clean_topic)}_{resolved_style}.json"
        cache_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        result["cache_path"] = str(cache_path)
    except Exception:
        pass

    return result

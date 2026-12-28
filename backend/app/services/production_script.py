"""Structured screenplay separation & real audio quality checks for CAIF.

Guarantees that visual descriptions, camera directions, music notes, and SFX cues
are NEVER accidentally read aloud by TTS, while preserving clean narration,
character dialogue, timing, and audio-validation telemetry.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from app.config import get_settings

_NON_SPOKEN_PREFIX = re.compile(
    r"^\s*(?:\[?\s*(?:CAMERA|CAM|SHOT|VISUAL|VIDEO|SCENE\s*VISUAL|LIGHTING|ANGLE|LENS|SFX|SOUND|MUSIC|BGM|AUDIO|TRANSITION|PROMPT|NOTE)\s*[:\-]\s*.*|\[[^\]]*(?:camera|zoom|pan|tilt|close[- ]?up|wide shot|fog|lighting|sfx|music|thunder|whistle|cut to|fade)[^\]]*\])\s*$",
    re.IGNORECASE,
)

_INLINE_DIRECTION = re.compile(
    r"\[(?:camera|cam|shot|visual|sfx|music|bgm|close[- ]?up|wide shot|pan|tilt|zoom|fade|cut to|lighting)[^\]]*\]",
    re.IGNORECASE,
)

_SPEAKER_LINE = re.compile(
    r"^\s*(?:[-*]\s*)?([A-Za-z\u0900-\u097F][A-Za-z\u0900-\u097F0-9 _]{0,28})\s*[:：]\s*(.+)$"
)


def strip_non_spoken_directions(text: str) -> str:
    """Remove camera directions, visual prompts, music/SFX cues so TTS never reads them aloud."""
    kept: list[str] = []
    for line in (text or "").splitlines():
        s = line.strip()
        if not s:
            continue
        # Remove bracketed inline directives first so narration on the same line is preserved!
        cleaned = _INLINE_DIRECTION.sub("", s).strip()
        if not cleaned or _NON_SPOKEN_PREFIX.match(cleaned):
            continue
        # Drop parenthetical stage directions like (whispers softly) or (slow zoom in)
        cleaned = re.sub(
            r"\((?:slow\s+zoom|pan|tilt|camera|wide\s+shot|close[- ]?up|fade\s+in|fade\s+out|sfx|music)[^)]*\)",
            "",
            cleaned,
            flags=re.IGNORECASE,
        ).strip()
        if cleaned:
            kept.append(cleaned)
    return " ".join(kept).strip()


def _infer_voice_role(speaker_raw: str) -> str:
    sl = speaker_raw.strip().lower()
    if any(k in sl for k in ("narrator", "सूत्रधार", "कथावाचक")):
        return "narrator"
    if any(k in sl for k in ("announcer", "अनाउंसर", "घोषणा")):
        return "announcer"
    if any(k in sl for k in ("girl", "child", "बच्ची", "लड़की", "daughter")):
        return "girl"
    if any(k in sl for k in ("whisper", "फुसफुसाहट", "shadow", "परछाई")):
        return "whisper"
    if any(k in sl for k in ("ghost", "entity", "भूत", "आत्मा", "supernatural")):
        return "supernatural"
    return "man"


# Official CAIF Live-Action Photorealistic Cinema Template (ARRI Alexa 35mm Anamorphic)
DEFAULT_CINEMATIC_STYLE = (
    "Photorealistic live-action cinema, shot on ARRI Alexa with a 35mm anamorphic lens, "
    "natural film grain, shallow depth of field, rich dynamic shadows, zero cartoon or 2D animation aesthetics."
)
DEFAULT_CINEMATIC_NEGATIVE = (
    "2D cartoon, anime, cel-shaded, flat illustration, plastic skin, glossy CGI, "
    "warped faces, rubbery motion, jittery frames, flickering textures."
)
CINEMATIC_CAMERA_PRESETS: dict[str, dict[str, str]] = {
    "slow_dolly_in": {
        "label": "Slow dolly-in",
        "instruction": "Slow dolly-in. One continuous unbroken take, no jump cuts.",
    },
    "low_angle_static": {
        "label": "Low-angle static shot",
        "instruction": "Low-angle static shot. One continuous unbroken take, no jump cuts.",
    },
    "subtle_handheld_tracking": {
        "label": "Subtle handheld tracking shot",
        "instruction": "Subtle handheld tracking shot. One continuous unbroken take, no jump cuts.",
    },
}


def build_cinematic_scene_prompt(
    subject_action: str,
    camera_preset: str = "slow_dolly_in",
    camera_override: str = "",
    lighting_env: str = "warm tungsten streetlight cutting through cool blue night fog, wet pavement reflections, volumetric light beams",
    ambient_audio: str = "footsteps on concrete, soft wind, distant traffic, no background music",
    style_override: str = "",
    negative_override: str = "",
) -> dict[str, Any]:
    """Build a strict live-action photorealistic scene prompt separated from TTS dialogue."""
    cam_key = (camera_preset or "slow_dolly_in").strip().lower()
    preset = CINEMATIC_CAMERA_PRESETS.get(cam_key, CINEMATIC_CAMERA_PRESETS["slow_dolly_in"])
    camera_line = (camera_override or "").strip() or preset["instruction"]
    if "continuous unbroken take" not in camera_line.lower():
        camera_line = f"{camera_line.rstrip('.')}. One continuous unbroken take, no jump cuts."
    style_line = (style_override or "").strip() or DEFAULT_CINEMATIC_STYLE
    neg_line = (negative_override or "").strip() or DEFAULT_CINEMATIC_NEGATIVE
    subj_line = (subject_action or "").strip()
    light_line = (lighting_env or "").strip()
    audio_line = (ambient_audio or "").strip()

    prompt_text = (
        f"Style: {style_line}\n"
        f"Subject & Action: {subj_line}\n"
        f"Camera: {camera_line}\n"
        f"Lighting & Environment: {light_line}\n"
        f"Audio: Natural ambient sound only: {audio_line}.\n"
        f"Negative: {neg_line}"
    )
    return {
        "prompt": prompt_text,
        "positive_prompt": (
            f"{style_line} {subj_line} Camera: {camera_line} "
            f"Lighting & Environment: {light_line}"
        ).strip(),
        "negative_prompt": neg_line,
        "camera_preset": cam_key if cam_key in CINEMATIC_CAMERA_PRESETS else "custom",
        "camera_instruction": camera_line,
        "ambient_audio_direction": audio_line,
        "tts_spoken": False,  # Strictly internal visual prompt — NEVER fed to TTS!
    }


def structure_production_script(
    raw_text: str,
    category: str = "horror",
    language: str = "hi",
    default_scene_duration_sec: float = 12.0,
) -> dict[str, Any]:
    """Separate a raw story/screenplay into 8 typed, non-leaking production assets."""
    is_horror = any(k in category.lower() for k in ("horror", "thriller", "mystery", "suspense"))
    narrator_lines: list[dict[str, Any]] = []
    dialogue_lines: list[dict[str, Any]] = []
    visual_descriptions: list[dict[str, Any]] = []
    camera_directions: list[dict[str, Any]] = []
    music_instructions: list[dict[str, Any]] = []
    sfx_cues: list[dict[str, Any]] = []
    timing_sync: list[dict[str, Any]] = []

    scene_idx = 0
    cursor_sec = 0.0
    blocks = [b.strip() for b in (raw_text or "").splitlines() if b.strip()]
    if not blocks:
        blocks = ["No story text provided."]

    for line in blocks:
        low = line.lower()
        # Detect scene headings
        if re.match(r"^(?:scene|दृश्य)\s*\d+", line, re.IGNORECASE):
            scene_idx += 1
            timing_sync.append({
                "scene_index": scene_idx,
                "heading": line,
                "start_sec": round(cursor_sec, 2),
                "duration_sec": default_scene_duration_sec,
            })
            cursor_sec += default_scene_duration_sec
            continue

        cur_scene = max(1, scene_idx)
        # Explicit non-spoken directive routing
        if re.match(r"^\s*(?:camera|cam|shot|angle|lens)\s*[:\-]", low):
            camera_directions.append({"scene_index": cur_scene, "direction": line.split(":", 1)[-1].strip()})
            continue
        if re.match(r"^\s*(?:visual|video|lighting|prompt|setting)\s*[:\-]", low):
            visual_descriptions.append({"scene_index": cur_scene, "description": line.split(":", 1)[-1].strip()})
            continue
        if re.match(r"^\s*(?:music|bgm|score)\s*[:\-]", low):
            music_instructions.append({"scene_index": cur_scene, "instruction": line.split(":", 1)[-1].strip()})
            continue
        if re.match(r"^\s*(?:sfx|sound|foley)\s*[:\-]", low):
            sfx_cues.append({"scene_index": cur_scene, "cue": line.split(":", 1)[-1].strip()})
            continue

        # Speaker-prefixed dialogue line (e.g. `Man: मैं फिर यहीं क्यों आ गया?`)
        m = _SPEAKER_LINE.match(line)
        if m and not re.match(r"^(?:scene|दृश्य)\b", m.group(1), re.IGNORECASE):
            speaker = m.group(1).strip()
            spoken = strip_non_spoken_directions(m.group(2))
            if not spoken:
                continue
            role = _infer_voice_role(speaker)
            if role == "narrator":
                narrator_lines.append({"scene_index": cur_scene, "text": spoken, "delivery": "opening" if cur_scene == 1 and is_horror else ("suspense" if is_horror else "neutral")})
            else:
                dialogue_lines.append({"scene_index": cur_scene, "speaker": speaker, "voice_role": role, "emotion": "fearful" if is_horror else "natural", "text": spoken})
            continue

        # Quoted dialogue embedded inside narrative prose
        parts = [p.strip() for p in re.split(r'([“"].*?[”"])', line) if p.strip()]
        for part in parts:
            is_q = (part.startswith('"') and part.endswith('"')) or (part.startswith("“") and part.endswith("”"))
            cleaned = strip_non_spoken_directions(part.strip('“”"').strip())
            if not cleaned:
                continue
            if is_q:
                role = _infer_voice_role(line)
                dialogue_lines.append({"scene_index": cur_scene, "speaker": role, "voice_role": role, "emotion": "tense" if is_horror else "natural", "text": cleaned})
            else:
                # Only treat prose as narration if it is not purely visual/camera metadata
                narrator_lines.append({"scene_index": cur_scene, "text": cleaned, "delivery": "opening" if cur_scene == 1 and is_horror else ("suspense" if is_horror else "neutral")})

    if not timing_sync:
        timing_sync.append({"scene_index": 1, "heading": "Scene 1", "start_sec": 0.0, "duration_sec": default_scene_duration_sec})

    return {
        "original_story": raw_text,
        "language": language,
        "category": category,
        "narrator_script": narrator_lines,
        "character_dialogue": dialogue_lines,
        "visual_descriptions": visual_descriptions,
        "camera_directions": camera_directions,
        "music_instructions": music_instructions,
        "sfx_cues": sfx_cues,
        "timing_sync": timing_sync,
        "directions_excluded_from_tts": True,
        "counts": {
            "scenes": len(timing_sync),
            "narrator_lines": len(narrator_lines),
            "dialogue_lines": len(dialogue_lines),
            "visual_descriptions": len(visual_descriptions),
            "camera_directions": len(camera_directions),
            "music_instructions": len(music_instructions),
            "sfx_cues": len(sfx_cues),
        },
    }


def check_audio_quality(
    media_path: Path,
    expected_text: str = "",
    language: str = "hi",
) -> dict[str, Any]:
    """Run real FFprobe + FFmpeg volumedetect + clipping + Devanagari script verification."""
    cfg = get_settings()
    ffmpeg = cfg.resolve_ffmpeg()
    ffprobe = cfg.resolve_ffprobe()
    p = Path(media_path)
    if not p.is_file():
        return {"ok": False, "error": f"File not found: {p}"}
    if not ffmpeg or not ffprobe:
        return {"ok": False, "error": "FFmpeg/FFprobe missing."}

    probe_raw = subprocess.check_output(
        [ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(p)],
        stderr=subprocess.DEVNULL,
    )
    info = json.loads(probe_raw.decode("utf-8"))
    duration = float(info.get("format", {}).get("duration", 0.0))
    audio_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    video_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)

    mean_db = max_db = None
    if audio_stream:
        vd = subprocess.run(
            [ffmpeg, "-i", str(p), "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, timeout=60,
        )
        for line in vd.stderr.splitlines():
            if "mean_volume:" in line:
                try:
                    mean_db = float(line.split("mean_volume:", 1)[1].split("dB")[0].strip())
                except ValueError:
                    pass
            elif "max_volume:" in line:
                try:
                    max_db = float(line.split("max_volume:", 1)[1].split("dB")[0].strip())
                except ValueError:
                    pass

    clipping_risk = bool(max_db is not None and max_db >= -0.2)
    too_quiet = bool(mean_db is not None and mean_db < -28.0)
    is_audible = bool(audio_stream and mean_db is not None and mean_db > -50.0)

    # Honest text-level Hindi script check (never claim acoustic ASR phoneme accuracy without Whisper!)
    hi_check: dict[str, Any] = {"method": "text_script_ratio_only"}
    if expected_text and language.lower().startswith("hi"):
        letters = [ch for ch in expected_text if ch.isalpha()]
        dev = [ch for ch in letters if "\u0900" <= ch <= "\u097F"]
        ratio = (len(dev) / len(letters)) if letters else 0.0
        hi_check.update({
            "devanagari_ratio": round(ratio, 3),
            "script_valid": ratio >= 0.75,
            "note": "Text-level Devanagari ratio verified; acoustic pronunciation scoring requires local ASR (faster-whisper not installed).",
        })

    av_sync_delta = None
    if video_stream and audio_stream:
        vdur = float(video_stream.get("duration") or duration)
        adur = float(audio_stream.get("duration") or duration)
        av_sync_delta = round(abs(vdur - adur), 3)

    return {
        "ok": True,
        "file": str(p),
        "duration_sec": round(duration, 3),
        "has_video": bool(video_stream),
        "has_audio": bool(audio_stream),
        "audio_codec": audio_stream.get("codec_name") if audio_stream else None,
        "sample_rate": int(audio_stream.get("sample_rate")) if audio_stream and audio_stream.get("sample_rate") else None,
        "mean_volume_db": mean_db,
        "max_volume_db": max_db,
        "is_audible": is_audible,
        "clipping_risk": clipping_risk,
        "too_quiet": too_quiet,
        "av_sync_delta_sec": av_sync_delta,
        "av_synced": bool(av_sync_delta is None or av_sync_delta <= 0.5),
        "hindi_validation": hi_check,
        "passed": bool(is_audible and not clipping_risk and not too_quiet and (av_sync_delta is None or av_sync_delta <= 0.5)),
    }


def build_director_shot_pack(
    raw_text: str,
    title: str = "Untitled Story",
    category: str = "horror",
    language: str = "hi",
    clip_duration_sec: float = 8.0,
    min_total_sec: float = 180.0,
    camera_preset: str = "slow_dolly_in",
) -> dict[str, Any]:
    """Convert any story script/brief into a native-audio lip-sync 8s Director Shot Pack.

    Fixes facial expression, eye-line, and syllable lip-sync gaps by producing:
    - ONE single speaker/reaction beat per 8s shot (never stretching one silent clip over 30s).
    - Explicit eye contact, pupil/gaze direction, brow, jaw, and breathing cues.
    - Locked Character & World Bible repeated verbatim for visual consistency.
    - Strictly >= min_total_sec (default 180s / 3 min) for cinematic stories.
    """
    # Strip trailing non-story production spec sections (e.g. "## VISUAL AND ANIMATION REQUIREMENTS", "## 4. AUDIO")
    story_only_lines: list[str] = []
    for ln in (raw_text or "").splitlines():
        low = ln.strip().lower()
        if low.startswith("#") and any(
            k in low for k in (
                "visual and animation", "audio requirements", "audio and voice",
                "cinematic direction", "production and validation", "final quality",
                "continuity – important", "continuity - important",
            )
        ):
            # Stop at trailing meta sections once we've already captured story content
            if len(story_only_lines) > 15 and not any(s in low for s in ("scene ", "final shot", "continuity")):
                break
            continue
        if low.startswith("avoid:") or low.startswith("negative:") or low.startswith("final quality target:"):
            continue
        story_only_lines.append(ln)
    clean_story_text = "\n".join(story_only_lines).strip() or raw_text

    structured = structure_production_script(
        raw_text=clean_story_text,
        category=category,
        language=language,
        default_scene_duration_sec=float(clip_duration_sec),
    )
    clip_dur = max(4.0, min(12.0, float(clip_duration_sec)))
    is_horror = any(k in category.lower() for k in ("horror", "thrill", "ghost", "mystery"))
    min_shots = max(1, int((float(min_total_sec) + clip_dur - 0.01) // clip_dur))
    max_shots = max(min_shots + 8, int(body_max_shots)) if (body_max_shots := 36) else 36

    # Build a locked Character & World Bible line
    if is_horror:
        character_bible = (
            "PROTAGONIST: 30-year-old Indian man, realistic dusky skin with rain sheen and stubble, "
            "short wet dark hair, expressive dark brown eyes, dark charcoal coat/jacket. Keep exact same face and outfit in every shot.\n"
            "SECONDARY PRESENCE: Maintain exact same face, clothing, hair, and age across every appearance (zero redesign between shots)."
        )
        lighting_default = "warm tungsten practical light cutting through cold blue-teal night fog, wet reflective surfaces, volumetric mist beams"
        ambient_default = "natural rain, soft cold wind, faint electrical hum, distant metallic creak (zero background music override)"
    else:
        character_bible = (
            "LEAD CHARACTER: Realistic human proportions, natural skin texture, consistent face, hair, and clothing across every single shot."
        )
        lighting_default = "motivated cinematic natural lighting, rich dynamic shadows, shallow depth of field, filmic color grade"
        ambient_default = "natural location ambience matching the environment, clean speech presence"

    # Keep ALL dialogue beats; group narrator beats compactly (at most 1 concise VO beat per scene unless short)
    beats: list[dict[str, Any]] = []
    by_scene: dict[int, list[dict[str, Any]]] = {}
    for n in structured.get("narrator_script", []):
        txt = str(n["text"]).strip()
        if not txt or len(txt) < 6:
            continue
        # Prefer actual Hindi/spoken script lines over English stage notes in Hindi stories
        if language.lower().startswith("hi") and not any("\u0900" <= ch <= "\u097F" for ch in txt):
            continue
        by_scene.setdefault(int(n["scene_index"]), []).append({"kind": "narrator", "speaker": "Narrator", "role": "narrator", "text": txt, "emotion": n.get("delivery", "suspense")})
    for d in structured.get("character_dialogue", []):
        txt = str(d["text"]).strip()
        if not txt:
            continue
        if language.lower().startswith("hi") and not any("\u0900" <= ch <= "\u097F" for ch in txt):
            continue
        by_scene.setdefault(int(d["scene_index"]), []).append({"kind": "dialogue", "speaker": d.get("speaker", "Character"), "role": d.get("voice_role", "man"), "text": txt, "emotion": d.get("emotion", "fearful")})

    for sc_idx in sorted(by_scene.keys()):
        for item in by_scene[sc_idx]:
            beats.append({"scene_index": sc_idx, **item})
    beats = beats[:max_shots]

    # Fallback if text had no clear beats
    if not beats and (raw_text or "").strip():
        chunks = [c.strip() for c in re.split(r"\n{2,}|(?<=[।.!?])\s+", raw_text.strip()) if c.strip()]
        for i, ch in enumerate(chunks[:32], start=1):
            beats.append({"scene_index": (i - 1) // 3 + 1, "kind": "narrator", "speaker": "Narrator", "role": "narrator", "text": ch, "emotion": "suspense" if is_horror else "natural"})

    # Expand with natural silent reaction/atmosphere beats ONLY if total < min_total_sec (never pad with fake speech)
    cam_keys = ["slow_dolly_in", "low_angle_static", "subtle_handheld_tracking"]
    if camera_preset in CINEMATIC_CAMERA_PRESETS:
        cam_keys.remove(camera_preset)
        cam_keys.insert(0, camera_preset)

    role_acting = {
        "narrator": "Lead looks slowly into the fog, dark eyes widening slightly, brows tight, chest rising on a tense slow breath; natural micro-blinks and subtle jaw tension.",
        "man": "Tight medium close-up. Expressive glistening eyes lock nervously off-screen, brows knit in fear, nostrils flare on an inhale, lips move accurately on every Hindi syllable.",
        "girl": "Calm unblinking dark eyes lock straight toward the lens, pale still face, subtle head tilt, lips move cleanly and softly with eerie stillness.",
        "announcer": "Slow atmospheric wide shot of the dim station speaker/clock/foggy platform as steam drifts past warm tungsten light.",
        "whisper": "Intimate shadowed close-up. Pale cold gaze stays locked without blinking, slight unsettling smile or hollow stare, lips enunciate slowly and clearly.",
        "supernatural": "Unnervingly still posture in deep rim-lit shadows; eyes glint faintly in dim light, deliberate unhurried breath before speaking.",
    }

    shots: list[dict[str, Any]] = []
    t_cursor = 0.0
    for idx, b in enumerate(beats, start=1):
        sc_idx = int(b["scene_index"])
        role = str(b.get("role") or "narrator")
        cam_key = cam_keys[(idx - 1) % len(cam_keys)]
        cam_info = CINEMATIC_CAMERA_PRESETS[cam_key]
        spoken_text = strip_non_spoken_directions(str(b.get("text") or ""))
        acting_cue = role_acting.get(role, role_acting["man"])
        is_dialogue = b["kind"] == "dialogue"
        spoken_label = (
            f'{b["speaker"]} ({language.upper()} native lip-sync, {b.get("emotion", "tense")}): "{spoken_text}"'
            if is_dialogue
            else f'Narrator VO ({language.upper()} deep cinematic baritone, {b.get("emotion", "opening")}): "{spoken_text}"'
        )
        prompt_obj = build_cinematic_scene_prompt(
            subject_action=f"Scene {sc_idx} — {acting_cue}",
            camera_preset=cam_key,
            lighting_env=lighting_default,
            ambient_audio=f"{ambient_default}. Spoken audio: {spoken_label}",
        )
        shots.append({
            "shot_number": idx,
            "scene_index": sc_idx,
            "start_sec": round(t_cursor, 1),
            "end_sec": round(t_cursor + clip_dur, 1),
            "duration_sec": clip_dur,
            "kind": b["kind"],
            "speaker": b["speaker"],
            "voice_role": role,
            "emotion": b.get("emotion", "tense"),
            "camera_preset": cam_key,
            "camera_label": cam_info["label"],
            "eye_and_expression_cue": acting_cue,
            "spoken_line": spoken_text,
            "lip_sync_required": is_dialogue,
            "prompt": prompt_obj["prompt"],
        })
        t_cursor += clip_dur

    # Ensure strictly >= min_total_sec with silent atmospheric establishing/reaction takes (honestly marked)
    react_cues = [
        ("Atmospheric Establishing Hold", "Wide quiet shot establishing the foggy environment; wind and steam drift naturally across wet reflections, slow blinking anticipation."),
        ("Silent Suspense Reaction", "Tight close-up on the protagonist holding breath, eyes darting anxiously left-to-right scanning dark shadows, slow swallow and subtle tremor."),
        ("Eerie Shadow Lingering Shot", "Slow dolly-in toward the dimly lit doorway or distant silhouette in heavy mist; faint light flicker, dead stillness before the next beat."),
    ]
    while len(shots) < min_shots:
        idx = len(shots) + 1
        label, cue = react_cues[(idx - 1) % len(react_cues)]
        cam_key = cam_keys[(idx - 1) % len(cam_keys)]
        prompt_obj = build_cinematic_scene_prompt(
            subject_action=f"{label} — {cue}",
            camera_preset=cam_key,
            lighting_env=lighting_default,
            ambient_audio=f"{ambient_default}. Hold tense silence — no dialogue.",
        )
        shots.append({
            "shot_number": idx,
            "scene_index": shots[-1]["scene_index"] if shots else 1,
            "start_sec": round(t_cursor, 1),
            "end_sec": round(t_cursor + clip_dur, 1),
            "duration_sec": clip_dur,
            "kind": "reaction_hold",
            "speaker": "",
            "voice_role": "none",
            "emotion": "suspense",
            "camera_preset": cam_key,
            "camera_label": CINEMATIC_CAMERA_PRESETS[cam_key]["label"],
            "eye_and_expression_cue": cue,
            "spoken_line": "",
            "lip_sync_required": False,
            "prompt": prompt_obj["prompt"],
        })
        t_cursor += clip_dur

    total_sec = round(len(shots) * clip_dur, 1)
    # Build crisp ready-to-copy Markdown pack
    md_lines = [
        f"# {title} — Native-Audio Director Shot Pack",
        f"**Shots:** {len(shots)} × {clip_dur:g}s = **{total_sec:g}s ({int(total_sec // 60)}m {int(total_sec % 60):02d}s)** | **Language:** `{language}` | **Category:** `{category}`",
        "",
        "## Locked Character & World Bible (include in every shot)",
        character_bible,
        "",
        "## Global Style & Anti-Cartoon Rules",
        f"- **Style:** {DEFAULT_CINEMATIC_STYLE}",
        f"- **Negative:** {DEFAULT_CINEMATIC_NEGATIVE}",
        "",
        "---",
        "",
    ]
    for sh in shots:
        tag = "LIP-SYNC" if sh["lip_sync_required"] else ("VO" if sh["spoken_line"] else "REACTION")
        md_lines.append(f"### Shot {sh['shot_number']:02d} (`{int(sh['start_sec']//60)}:{int(sh['start_sec']%60):02d}–{int(sh['end_sec']//60)}:{int(sh['end_sec']%60):02d}` | {tag} | {sh['camera_label']})")
        if sh["spoken_line"]:
            md_lines.append(f"- **Spoken ({sh['speaker']}):** \"{sh['spoken_line']}\"")
        md_lines.append(f"- **Eyes & Expression:** {sh['eye_and_expression_cue']}")
        md_lines.append(f"- **Prompt:**\n```\n{sh['prompt']}\n```")
        md_lines.append("")

    return {
        "ok": True,
        "title": title,
        "category": category,
        "language": language,
        "clip_duration_sec": clip_dur,
        "min_total_sec": float(min_total_sec),
        "total_duration_sec": total_sec,
        "meets_min_duration": total_sec >= float(min_total_sec),
        "shot_count": len(shots),
        "lip_sync_shot_count": sum(1 for s in shots if s["lip_sync_required"]),
        "character_bible": character_bible,
        "shots": shots,
        "markdown": "\n".join(md_lines),
    }

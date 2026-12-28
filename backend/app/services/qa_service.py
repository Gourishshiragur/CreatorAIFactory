from __future__ import annotations

from pathlib import Path
from typing import Any

from app.database.models import ContentProject, MediaAsset
from app.services.ffmpeg_service import FFmpegService
from app.services.script_validator import validate_language_script


class QualityAssuranceService:
    """Inspects rendered videos, audio, aspect ratios, licensing & safety."""

    def __init__(self) -> None:
        self.ff = FFmpegService()

    def inspect_project_video(
        self,
        project: ContentProject,
        video_path: Path,
        assets: list[MediaAsset],
        monetized_channel: bool = False,
        scenes_count: int = 0,
        min_duration_sec: float | None = None,
        expected_audio_duration_sec: float | None = None,
        scene_plan: list[dict[str, Any]] | None = None,
        require_complete_ending: bool = False,
        script_text: str = "",
        expected_language: str = "",
        expected_engine: str = "",
        actual_video_provider: str = "",
        expected_min_scenes: int = 0,
        voice_language_match: bool | None = None,
        require_dialogue_audio: bool = False,
    ) -> dict[str, Any]:
        checks: dict[str, Any] = {}
        defects: list[str] = []
        revision_stage = ""

        # 1. File existence & size
        exists = video_path.exists() and video_path.stat().st_size > 1000
        checks["file_exists"] = exists
        if not exists:
            defects.append("Final video file is missing or smaller than 1 KB.")
            return {
                "overall_score": 0.0,
                "passed": False,
                "checks": checks,
                "defects": defects,
                "copyright_passed": False,
                "safety_passed": True,
                "revision_stage": "video_rendering",
            }

        # 2. FFprobe stream inspection
        probe = self.ff.probe(video_path)
        checks["probe"] = probe
        score = 100.0

        if not probe.get("ok"):
            defects.append(f"FFprobe error: {probe.get('error')}")
            score -= 50
            revision_stage = "video_rendering"
        else:
            if not probe.get("has_video"):
                defects.append("Missing video stream.")
                score -= 40
                revision_stage = "video_rendering"
            if not probe.get("has_audio"):
                defects.append("Missing audio track.")
                score -= 25
                revision_stage = revision_stage or "audio_production"
            if probe.get("duration_sec", 0) < 2.0:
                defects.append("Video duration is shorter than 2 seconds.")
                score -= 20
                revision_stage = revision_stage or "storyboard"
            if min_duration_sec is not None and probe.get("duration_sec", 0.0) + 0.5 < float(min_duration_sec):
                defects.append(
                    f"Video duration ({probe.get('duration_sec', 0.0):.1f}s) is below required minimum ({min_duration_sec:.1f}s)."
                )
                score -= 30
                revision_stage = revision_stage or "duration_planning"
            checks["min_duration_satisfied"] = (
                True if min_duration_sec is None else (probe.get("duration_sec", 0.0) + 0.5 >= float(min_duration_sec))
            )
            if expected_audio_duration_sec is not None and probe.get("has_audio"):
                actual_v = float(probe.get("video_duration_sec") or probe.get("duration_sec", 0.0))
                actual_a = float(probe.get("audio_duration_sec") or probe.get("duration_sec", 0.0))
                sync_delta = abs(actual_v - float(expected_audio_duration_sec))
                stream_delta = abs(actual_v - actual_a)
                checks["video_duration_sec"] = round(actual_v, 3)
                checks["audio_duration_sec"] = round(actual_a, 3)
                checks["av_sync_delta_sec"] = round(max(sync_delta, stream_delta), 3)
                if sync_delta > 1.5 or stream_delta > 1.5:
                    defects.append(
                        f"Audio/video duration mismatch: video {actual_v:.2f}s, audio {actual_a:.2f}s, expected {expected_audio_duration_sec:.2f}s."
                    )
                    score -= 15
                    revision_stage = revision_stage or "audio_production"
            if require_complete_ending and scene_plan:
                last_phase = str(scene_plan[-1].get("phase") or scene_plan[-1].get("title") or "").lower()
                has_ending = any(k in last_phase for k in ("end", "outro", "closing", "conclusion", "resolution", "next step"))
                checks["complete_ending"] = has_ending
                if not has_ending:
                    defects.append("Storyboard lacks a complete ending / outro scene.")
                    score -= 15
                    revision_stage = revision_stage or "storyboard"
            # Resolution / aspect check
            w, h = probe.get("width", 0), probe.get("height", 0)
            checks["resolution_match"] = False
            if w and h:
                expected_ratio = {"9:16": 9 / 16, "16:9": 16 / 9, "1:1": 1.0}.get(project.aspect_ratio, 9 / 16)
                actual_ratio = w / float(h)
                if abs(actual_ratio - expected_ratio) < 0.08:
                    checks["resolution_match"] = True
                else:
                    defects.append(f"Aspect ratio mismatch: got {w}x{h}, expected {project.aspect_ratio}.")
                    score -= 15
                    revision_stage = revision_stage or "video_rendering"

            # Black frame & silence checks
            blacks = self.ff.detect_black_frames(video_path)
            checks["black_segments"] = blacks
            if blacks:
                defects.append(f"Detected {len(blacks)} extended black segment(s).")
                score -= 12
                revision_stage = revision_stage or "animation"

            silences = self.ff.detect_silence(video_path) if probe.get("has_audio") else []
            checks["long_silences"] = silences
            if silences:
                defects.append(f"Detected {len(silences)} long silence segment(s) >2.5s.")
                score -= 10
                revision_stage = revision_stage or "audio_production"

            if probe.get("has_audio"):
                loudness = self.ff.measure_loudness(video_path)
                checks["audio_loudness"] = loudness
                mean_db = loudness.get("mean_volume_db")
                max_db = loudness.get("max_volume_db")
                if mean_db is not None and mean_db < -38.0:
                    defects.append(f"Audio track is effectively silent (mean_volume {mean_db:.1f} dB).")
                    score -= 35
                    revision_stage = revision_stage or "audio_production"
                elif require_dialogue_audio and mean_db is not None and mean_db < -22.5:
                    defects.append(
                        f"Audio track is too quiet for mastered dialogue/SFX (mean_volume {mean_db:.1f} dB; expected >= -22.5 dB)."
                    )
                    score -= 25
                    revision_stage = revision_stage or "audio_production"
                if max_db is not None and max_db >= -0.2:
                    checks["clipping_risk"] = True
                    defects.append(
                        f"Audio clipping detected (max_volume {max_db:.1f} dB >= -0.2 dBTP). Apply true-peak limiter."
                    )
                    score -= 20
                    revision_stage = revision_stage or "audio_production"
                else:
                    checks["clipping_risk"] = False

        # 3. Scene continuity, screenplay completeness & minimum motion beats
        checks["scene_count"] = scenes_count
        if expected_min_scenes > 0 and scenes_count < expected_min_scenes:
            defects.append(f"Incomplete screenplay coverage: rendered {scenes_count} scene(s), expected at least {expected_min_scenes}.")
            score -= 35
            revision_stage = revision_stage or "storyboard"
        elif scenes_count < 2:
            defects.append("Fewer than 2 storyboard scenes; pacing may feel flat.")
            score -= 5

        # 3b. Language & anti-chatter script validation
        if script_text and expected_language:
            lang_chk = validate_language_script(script_text, expected_language)
            checks["language_validation"] = lang_chk
            if not lang_chk["valid"]:
                defects.append(f"Script language check failed: {lang_chk['reason']}")
                score -= 35
                revision_stage = revision_stage or "scriptwriting"

        # 3c. Voice language honesty check (do not claim Hindi voice complete if only English SAPI5 ran)
        if voice_language_match is False:
            checks["voice_language_match"] = False
            defects.append(f"Voice language mismatch: no native '{expected_language}' TTS voice verified.")
            score -= 15
            revision_stage = revision_stage or "voice_tts"
        elif voice_language_match is True:
            checks["voice_language_match"] = True

        # 3d. Renderer match check (block silent downgrade e.g. blender_bpy -> caif_2d_animator)
        if expected_engine in ("blender_bpy", "3d_blender") and actual_video_provider and actual_video_provider != "blender_bpy":
            checks["renderer_match"] = False
            defects.append(f"Renderer mismatch: project requested '{expected_engine}', but rendered video used '{actual_video_provider}'.")
            score -= 40
            revision_stage = revision_stage or "animation"
        elif expected_engine:
            checks["renderer_match"] = True

        # 4. Copyright / Provenance / License check
        copyright_passed = True
        unlicensed = [a.title or a.file_path for a in assets if not a.license_type]
        if unlicensed:
            copyright_passed = False
            defects.append(f"Assets missing license provenance: {', '.join(unlicensed[:3])}")
            score -= 20
            revision_stage = revision_stage or "media_generation"

        if monetized_channel:
            nc_assets = [a.title or a.file_path for a in assets if not a.commercial_safe]
            if nc_assets:
                copyright_passed = False
                defects.append(f"Non-commercial asset(s) blocked on monetized channel: {', '.join(nc_assets[:3])}")
                score -= 25
                revision_stage = revision_stage or "copyright_safety"

        checks["assets_checked"] = len(assets)
        safety_passed = True
        if project.category in ("kids_animated_songs", "nursery_rhymes", "kids_animated_stories"):
            banned = ["murder", "blood", "kill", "weapon", "suicide"]
            haystack = f"{project.title} {project.topic}".lower()
            if any(b in haystack for b in banned):
                safety_passed = False
                defects.append("Kids category safety filter triggered on title/topic.")
                score -= 40
                revision_stage = "scriptwriting"

        final_score = round(max(0.0, min(100.0, score)), 1)
        hard_fail = any(
            k in d.lower()
            for d in defects
            for k in (
                "missing video stream",
                "missing audio track",
                "effectively silent",
                "too quiet for mastered dialogue",
                "below required minimum",
                "renderer mismatch",
                "script language check failed",
                "incomplete screenplay coverage",
                "voice language mismatch",
            )
        )
        passed = final_score >= 70.0 and copyright_passed and safety_passed and not hard_fail
        return {
            "overall_score": final_score,
            "passed": passed,
            "checks": checks,
            "defects": defects,
            "copyright_passed": copyright_passed,
            "safety_passed": safety_passed,
            "revision_stage": "" if passed else (revision_stage or "review"),
        }

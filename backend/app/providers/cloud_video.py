from __future__ import annotations

import base64
import json
import os
import subprocess
from pathlib import Path
from typing import Any

import httpx

from app.config import get_settings
from app.services.ffmpeg_service import FFmpegService


POSTURE_AND_GRIP_NEGATIVE_PROMPT = (
    "bent knees while standing, squatting, crouching, hunched spine, leaning awkwardly, "
    "unbalanced walk, wobbly gait, exaggerated knee bend walking, bouncing while standing, "
    "floating props, detached objects, objects passing through hands, wrong finger placement, "
    "sliding feet, hovering feet, changing body proportions, inconsistent height, wrong outfit"
)

REALISTIC_CINEMATIC_NEGATIVE = (
    "cartoon, anime, 3d mannequin, primitive shapes, clay figure, plastic skin, low poly, "
    "roblox, minecraft, toy, doll, cel shaded, illustrated, slideshow, static image, blurry, "
    "deformed face, extra limbs, distorted hands, overexposed, watermark, text overlay, subtitles, "
    + POSTURE_AND_GRIP_NEGATIVE_PROMPT
)

# Dedicated stop-motion claymation negative prompt (distinct from 2D cartoon & flat CGI!)
CLAYMATION_NEGATIVE_PROMPT = (
    "2d cartoon, flat vector, anime, cel shaded, glossy plastic cgi, smooth unreal engine skin, "
    "photorealistic human skin, slideshow, static still frame, blurry, deformed hands, extra fingers, "
    "watermark, text overlay, subtitles, inconsistent character face, changing clothes, "
    + POSTURE_AND_GRIP_NEGATIVE_PROMPT
)

CLAYMATION_STYLE_TOKENS = (
    "handcrafted stop-motion 3D claymation film, Aardman and Laika inspired tactile plasticine clay, "
    "subtle visible thumbprints and sculpting tool marks, matte warm clay shader with soft subsurface scattering, "
    "expressive articulated eyes, sculpted eyebrows and mouth shapes, miniature handcrafted set props, "
    "practical miniature softbox lighting, rich shadows, shallow depth of field tilt-shift lens, "
    "authentic 12fps stepped stop-motion cadence"
)


class CloudVideoAdapter:
    """Modular adapter for legitimately free cloud-GPU & open-weight realistic video endpoints.

    Supports ₹0 realistic human cinematic video generation when the local laptop GPU is insufficient:
      1. Kaggle Free GPU (`GPU T4 x2`, ~30 hrs/week, phone verify only — no credit card).
      2. Google Colab Free T4 (`15 GB VRAM`, no credit card) running `notebooks/caif_free_gpu_video_worker.ipynb`.
      3. Optional Hugging Face ZeroGPU Space (~5 GPU-min/day free prototype quota; queue/SLA caveats).
      4. Manual Free Daily Web Credits (Kling AI / PixVerse web UI only — no free developer API).

    Hard-blocks paid APIs (Gemini Veo, Runway, Luma, Kling API, Replicate, fal.ai).
    """

    def list_candidates(self) -> list[dict[str, Any]]:
        cfg = get_settings()
        colab_url = (os.getenv("COLAB_VIDEO_API_URL", "") or cfg.colab_video_api_url).strip()
        hf_space = (os.getenv("HF_VIDEO_SPACE_URL", "") or cfg.hf_video_space_id).strip()
        nb_path = Path(__file__).resolve().parents[3] / "notebooks" / "caif_free_gpu_video_worker.ipynb"
        return [
            {
                "id": "hf_zerogpu_video",
                "name": f"HF ZeroGPU Video ({hf_space} — Unattended API)",
                "license": "LTX Community License (free <$10M rev; verify model card)",
                "status": "available",
                "endpoint": hf_space,
                "commercial_safe": True,
                "requires_credit_card": False,
                "unattended": True,
                "api_mode": "gradio_client_unattended",
                "notes": (
                    "PRIMARY AUTONOMOUS ₹0 ENGINE: Verified live via gradio_client (T2V/I2V/V2V, ~14s/clip at 768×480). "
                    "No browser or manual step needed. ~2–5 free GPU-min/day (~2–10 clips/day; optional free HF_TOKEN increases quota)."
                ),
            },
            {
                "id": "colab_open_video",
                "name": "Self-Hosted GPU Endpoint (COLAB_VIDEO_API_URL)",
                "license": "Apache-2.0 (Wan 2.2) / LTX Community (<$10M)",
                "status": "configured" if colab_url else "optional_worker",
                "endpoint": colab_url,
                "notebook_path": str(nb_path),
                "commercial_safe": True,
                "requires_credit_card": False,
                "unattended": bool(colab_url),
                "api_mode": "http_endpoint",
                "notes": (
                    "Optional self-hosted Wan 2.2 worker. NOTE: Free Google Colab ToS restricts unattended headless tunneling — "
                    "use only with interactive sessions or dedicated authorized GPUs."
                ),
            },
            {
                "id": "kaggle_t4x2_batch",
                "name": "Kaggle Free Dual T4 (Batch ML Note)",
                "license": "Apache-2.0 (Wan 2.2) / LTX Community (<$10M)",
                "status": "requires_one_time_setup",
                "endpoint": "",
                "notebook_path": str(nb_path),
                "commercial_safe": True,
                "requires_credit_card": False,
                "unattended": False,
                "api_mode": "kaggle_batch_policy_limited",
                "notes": (
                    "Requires one-time kaggle.json + phone verification. Kaggle ToS restricts general-purpose backend hosting "
                    "or continuous polling; use responsibly for occasional ML/batch experiments only."
                ),
            },
            {
                "id": "kling_pixverse_web_free",
                "name": "Kling AI / PixVerse Web UI (Manual Only — Not Primary)",
                "license": "Check platform free-tier terms",
                "status": "manual_web_only",
                "endpoint": "https://klingai.com",
                "commercial_safe": False,
                "requires_credit_card": False,
                "unattended": False,
                "api_mode": "manual_import",
                "notes": "Excluded from autonomous production (no free developer API).",
            },
        ]

    def generate_via_hf_zerogpu(
        self,
        prompt: str,
        output_mp4: Path,
        duration_sec: float = 3.0,
        width: int = 768,
        height: int = 480,
        seed: int = 42,
        negative_prompt: str = REALISTIC_CINEMATIC_NEGATIVE,
        reference_image_path: Path | None = None,
        space_id: str = "",
    ) -> dict[str, Any]:
        """Unattended ₹0 AI video generation via official gradio_client on HF ZeroGPU (LTX-Video Distilled).

        Supports BOTH text-to-video (/text_to_video) and image-to-video (/image_to_video) for character continuity.
        """
        import shutil
        import time

        from app.providers.secrets_and_policy import get_secret
        cfg = get_settings()
        target_space = (space_id or os.getenv("HF_VIDEO_SPACE_URL", "") or cfg.hf_video_space_id or "Lightricks/ltx-video-distilled").strip()
        hf_token = (get_secret("HF_TOKEN") or cfg.hf_token or "").strip() or None
        dur = max(1.0, min(8.0, float(duration_sec)))
        # Ensure multiples of 32 for LTX-Video latent grid
        w = max(256, min(1024, (int(width) // 32) * 32))
        h = max(256, min(1024, (int(height) // 32) * 32))
        try:
            from gradio_client import Client, handle_file

            t0 = time.time()
            client = Client(target_space, token=hf_token, verbose=False)
            use_i2v = bool(reference_image_path and Path(reference_image_path).is_file())
            if use_i2v:
                res = client.predict(
                    prompt=prompt,
                    negative_prompt=negative_prompt,
                    input_image_filepath=handle_file(str(Path(reference_image_path).resolve())),
                    input_video_filepath=None,
                    height_ui=h,
                    width_ui=w,
                    mode="image-to-video",
                    duration_ui=dur,
                    ui_frames_to_use=9,
                    seed_ui=int(seed),
                    randomize_seed=False,
                    ui_guidance_scale=1.0,
                    improve_texture_flag=True,
                    api_name="/image_to_video",
                )
            else:
                res = client.predict(
                    prompt=prompt,
                    negative_prompt=negative_prompt,
                    input_image_filepath=None,
                    input_video_filepath=None,
                    height_ui=h,
                    width_ui=w,
                    mode="text-to-video",
                    duration_ui=dur,
                    ui_frames_to_use=9,
                    seed_ui=int(seed),
                    randomize_seed=False,
                    ui_guidance_scale=1.0,
                    improve_texture_flag=True,
                    api_name="/text_to_video",
                )
            vid_entry = res[0] if isinstance(res, (list, tuple)) else res
            vid_src = vid_entry.get("video") if isinstance(vid_entry, dict) else vid_entry
            if not vid_src or not Path(vid_src).is_file():
                return {"ok": False, "status": "failed", "provider": "hf_zerogpu_video", "error": f"No video file returned by {target_space}"}
            output_mp4.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(vid_src), str(output_mp4))
            probe = FFmpegService().probe(output_mp4)
            return {
                "ok": bool(probe.get("ok") and probe.get("has_video")),
                "provider": "hf_zerogpu_video",
                "space_id": target_space,
                "mode": "image_to_video" if use_i2v else "text_to_video",
                "path": str(output_mp4),
                "size_bytes": output_mp4.stat().st_size,
                "elapsed_sec": round(time.time() - t0, 1),
                "ffprobe": probe,
            }
        except Exception as exc:
            err = str(exc)
            low = err.lower()
            is_quota = any(k in low for k in ("quota", "exceeded", "429", "no gpu", "zerogpu", "queue is full", "too many requests"))
            return {
                "ok": False,
                "status": "quota_exceeded" if is_quota else "failed",
                "provider": "hf_zerogpu_video",
                "space_id": target_space,
                "error": err[:350],
            }

    def generate_via_wan21_i2v(
        self,
        input_image_path: Path,
        prompt: str,
        output_mp4: Path,
        duration_sec: float = 2.0,
        width: int = 768,
        height: int = 480,
        seed: int = 42,
        negative_prompt: str = CLAYMATION_NEGATIVE_PROMPT,
    ) -> dict[str, Any]:
        """Unattended ₹0 Image-to-Video via verified `multimodalart/wan2-1-fast` (`/generate_video`)."""
        import shutil
        import time

        if not Path(input_image_path).is_file():
            return {"ok": False, "status": "failed", "provider": "hf_wan21_fast_i2v", "error": "Input anchor image missing."}
        from app.providers.secrets_and_policy import get_secret
        cfg = get_settings()
        hf_token = (get_secret("HF_TOKEN") or cfg.hf_token or "").strip() or None
        dur = max(1.0, min(5.0, float(duration_sec)))
        w = max(256, min(896, (int(width) // 32) * 32))
        h = max(256, min(896, (int(height) // 32) * 32))
        try:
            from gradio_client import Client, handle_file

            t0 = time.time()
            client = Client("multimodalart/wan2-1-fast", token=hf_token, verbose=False)
            res = client.predict(
                input_image=handle_file(str(Path(input_image_path).resolve())),
                prompt=prompt,
                height=h,
                width=w,
                negative_prompt=negative_prompt or REALISTIC_CINEMATIC_NEGATIVE,
                duration_seconds=dur,
                guidance_scale=1.0,
                steps=4,
                seed=int(seed),
                randomize_seed=False,
                api_name="/generate_video",
            )
            vid_entry = res[0] if isinstance(res, (list, tuple)) else res
            vid_src = vid_entry.get("video") if isinstance(vid_entry, dict) else vid_entry
            if not vid_src or not Path(vid_src).is_file():
                return {"ok": False, "status": "failed", "provider": "hf_wan21_fast_i2v", "error": "No video returned by wan2-1-fast."}
            output_mp4.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(vid_src), str(output_mp4))
            probe = FFmpegService().probe(output_mp4)
            return {
                "ok": bool(probe.get("ok") and probe.get("has_video")),
                "provider": "hf_wan21_fast_i2v",
                "space_id": "multimodalart/wan2-1-fast",
                "mode": "image_to_video",
                "path": str(output_mp4),
                "size_bytes": output_mp4.stat().st_size,
                "elapsed_sec": round(time.time() - t0, 1),
                "ffprobe": probe,
            }
        except Exception as exc:
            err = str(exc)
            low = err.lower()
            is_quota = any(k in low for k in ("quota", "exceeded", "429", "no gpu", "zerogpu", "queue is full", "too many requests"))
            return {
                "ok": False,
                "status": "quota_exceeded" if is_quota else "failed",
                "provider": "hf_wan21_fast_i2v",
                "space_id": "multimodalart/wan2-1-fast",
                "error": err[:350],
            }

    def check_endpoint_health(self, endpoint_url: str = "") -> dict[str, Any]:
        url = (endpoint_url or os.getenv("COLAB_VIDEO_API_URL", "")).strip().rstrip("/")
        if not url:
            return {"ok": False, "status": "not_configured", "error": "COLAB_VIDEO_API_URL is empty."}
        try:
            with httpx.Client(timeout=12.0) as client:
                r = client.get(f"{url}/health")
                r.raise_for_status()
                return {"ok": True, "status": "online", "endpoint": url, "worker": r.json()}
        except Exception as exc:
            return {"ok": False, "status": "unreachable", "endpoint": url, "error": str(exc)[:250]}

    def generate_via_colab_endpoint(
        self,
        prompt: str,
        output_mp4: Path,
        duration_sec: float = 3.0,
        width: int = 832,
        height: int = 480,
        fps: int = 16,
        seed: int = 42,
        negative_prompt: str = REALISTIC_CINEMATIC_NEGATIVE,
        reference_image_path: Path | None = None,
        endpoint_override: str = "",
    ) -> dict[str, Any]:
        """Request one real open-weight AI video clip (T2V or I2V) from a free Colab/Kaggle worker."""
        url = (endpoint_override or os.getenv("COLAB_VIDEO_API_URL", "")).strip().rstrip("/")
        if not url:
            return {
                "ok": False,
                "status": "not_configured",
                "error": (
                    "No free GPU worker URL configured. Run notebooks/caif_free_gpu_video_worker.ipynb "
                    "on free Google Colab T4 or Kaggle T4 x2, then set COLAB_VIDEO_API_URL."
                ),
            }
        num_frames = max(17, min(81, int(round(duration_sec * fps)) // 4 * 4 + 1))
        payload: dict[str, Any] = {
            "prompt": prompt,
            "negative_prompt": negative_prompt,
            "width": int(width),
            "height": int(height),
            "num_frames": num_frames,
            "fps": int(fps),
            "seed": int(seed),
        }
        if reference_image_path and reference_image_path.is_file():
            payload["image_base64"] = base64.b64encode(reference_image_path.read_bytes()).decode("ascii")
        try:
            with httpx.Client(timeout=600.0) as client:
                r = client.post(f"{url}/generate", json=payload)
                if r.status_code == 429:
                    return {"ok": False, "status": "quota_exceeded", "error": "HTTP 429 rate limited."}
                r.raise_for_status()
                output_mp4.parent.mkdir(parents=True, exist_ok=True)
                output_mp4.write_bytes(r.content)
            probe = FFmpegService().probe(output_mp4)
            return {
                "ok": bool(probe.get("ok") and probe.get("has_video")),
                "provider": "colab_open_video",
                "path": str(output_mp4),
                "size_bytes": output_mp4.stat().st_size,
                "ffprobe": probe,
            }
        except Exception as exc:
            return {"ok": False, "status": "failed", "error": str(exc)[:300]}

    def build_scene_prompt_pack(
        self,
        project_title: str,
        category: str,
        language: str,
        scenes: list[dict[str, Any]],
        aspect_ratio: str = "16:9",
        character_bible: str = "",
        output_json: Path | None = None,
    ) -> dict[str, Any]:
        """Generate consistent, realistic human cinematic scene prompts for free GPU video workers."""
        width, height = (480, 832) if aspect_ratio == "9:16" else (832, 480)
        style_lock = (
            "photorealistic Indian cinematic film still, shot on 35mm anamorphic lens, natural skin texture, "
            "realistic human proportions and facial micro-expressions, volumetric night mist, dramatic chiaroscuro lighting, "
            "color graded teal and sodium amber, film grain, 24fps cinema motion"
        )
        if not character_bible:
            if "horror" in category.lower() or "train" in project_title.lower():
                character_bible = (
                    "Consistent characters across all scenes: (1) Arjun, 32-year-old South Asian man with short damp black hair, "
                    "light stubble, tired dark eyes, wearing a weathered charcoal wool jacket over a faded navy shirt; "
                    "(2) Ananya, 7-year-old South Asian girl with braided black hair, pale quiet expression, wearing a dusty maroon frock; "
                    "(3) Deserted Indian railway Platform 0 at 2:15 AM, wet concrete floor, rusting iron pillars, flickering sodium lamps, "
                    "thick ground fog, menacing matte-black vintage locomotive numbered 000 with warm dim headlight."
                )
            else:
                character_bible = (
                    "Consistent photorealistic human characters across all shots, natural clothing folds, "
                    "realistic lighting continuity and filmic depth of field."
                )

        from app.services.character_factory import build_animation_prompt_block

        pack_scenes: list[dict[str, Any]] = []
        for idx, sc in enumerate(scenes, start=1):
            desc = str(sc.get("visual_description") or sc.get("description") or sc.get("title") or "").strip()
            cam = str(sc.get("camera") or "slow cinematic dolly push-in").strip()
            dur = max(3.0, float(sc.get("duration_sec") or 5.0))
            act = str(sc.get("action") or ("walk" if "walk" in desc.lower() else "stand"))
            prop = str(sc.get("prop") or "")
            low_ctx = f"{project_title} {character_bible} {desc}".lower()
            chars_here = []
            if any(k in low_ctx for k in ("rish", "rig", "father")):
                chars_here.append("rish_father")
            if any(k in low_ctx for k in ("ved", "son", "toddler")):
                chars_here.append("ved_son")
            posture_block = build_animation_prompt_block(chars_here, action=act, prop_name=prop, framing="full_body")
            full_prompt = f"{desc}. {character_bible}. {posture_block['positive']}. Camera: {cam}. {style_lock}."
            pack_scenes.append({
                "scene_index": idx,
                "title": str(sc.get("title") or f"Scene {idx}"),
                "duration_sec": round(dur, 2),
                "width": width,
                "height": height,
                "fps": 16,
                "num_frames": 49 if dur >= 3.5 else 33,
                "seed": 1000 + idx,
                "prompt": full_prompt,
                "negative_prompt": REALISTIC_CINEMATIC_NEGATIVE,
                "posture_qa_note": posture_block["qa_note"],
                "dialogue_hi": str(sc.get("dialogue") or ""),
                "audio_cue": str(sc.get("audio_cue") or ""),
                "output_filename": f"scene_{idx:02d}.mp4",
            })

        pack = {
            "schema": "caif_cloud_video_prompt_pack_v1",
            "project_title": project_title,
            "category": category,
            "language": language,
            "aspect_ratio": aspect_ratio,
            "recommended_model": "Wan-AI/Wan2.2-TI2V-5B-Diffusers",
            "fast_model_option": "Lightricks/LTX-Video",
            "notebook": "notebooks/caif_free_gpu_video_worker.ipynb",
            "zero_budget_platforms": ["Kaggle GPU T4 x2 (~30 hrs/wk free)", "Google Colab Free T4"],
            "character_bible": character_bible,
            "scene_count": len(pack_scenes),
            "scenes": pack_scenes,
        }
        if output_json:
            output_json.parent.mkdir(parents=True, exist_ok=True)
            output_json.write_text(json.dumps(pack, ensure_ascii=False, indent=2), encoding="utf-8")
            pack["saved_to"] = str(output_json)
        return pack

    def extract_last_frame(self, video_mp4: Path, out_png: Path) -> bool:
        """Extract the final visible frame from a generated clip for character-consistent I2V chaining."""
        ffmpeg = get_settings().resolve_ffmpeg()
        if not ffmpeg or not Path(video_mp4).is_file():
            return False
        out_png.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [ffmpeg, "-y", "-loglevel", "error", "-sseof", "-0.08", "-i", str(video_mp4), "-frames:v", "1", str(out_png)],
            capture_output=True, text=True, timeout=30,
        )
        return proc.returncode == 0 and out_png.is_file() and out_png.stat().st_size > 1000

    def generate_chained_story_clips(
        self,
        scenes: list[dict[str, Any]],
        work_dir: Path,
        output_mp4: Path,
        duration_per_clip: float = 3.0,
        width: int = 768,
        height: int = 480,
        space_id: str = "",
    ) -> dict[str, Any]:
        """Quota-aware, resumable last-frame I2V scene chaining + FFmpeg merge (strictly ₹0).

        - Scene 1 uses text-to-video with the ARRI Alexa 35mm anamorphic prompt.
        - Scene N+1 conditions on Scene N's extracted final PNG frame (/image_to_video) to keep the
          exact same human character face, clothing, lighting, and location across shots.
        - Checkpoints every completed clip to `work_dir/manifest.json` so hitting ZeroGPU quota
          stops cleanly without paid APIs or cartoon fallbacks, resuming next window automatically.
        """
        from app.services.production_script import build_cinematic_scene_prompt

        work_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = work_dir / "manifest.json"
        completed_clips: list[str] = []
        last_frame: Path | None = None
        stopped_reason = ""
        stopped_at_scene: int | None = None

        for idx, sc in enumerate(scenes, 1):
            clip_path = work_dir / f"scene_{idx:02d}.mp4"
            frame_path = work_dir / f"scene_{idx:02d}_last.png"
            if clip_path.is_file() and clip_path.stat().st_size > 5000:
                completed_clips.append(str(clip_path))
                if not frame_path.is_file():
                    self.extract_last_frame(clip_path, frame_path)
                if frame_path.is_file():
                    last_frame = frame_path
                continue

            built = build_cinematic_scene_prompt(
                subject_action=str(sc.get("subject_action") or sc.get("prompt") or ""),
                camera_preset=str(sc.get("camera_preset") or "slow_dolly_in"),
                camera_override=str(sc.get("camera_override") or ""),
                lighting_env=str(sc.get("lighting_env") or "warm tungsten streetlight cutting through cool blue night fog, wet pavement reflections, volumetric light beams"),
                ambient_audio=str(sc.get("ambient_audio") or "soft cold wind, subtle ambient footsteps, no background music"),
            )
            res = self.generate_via_hf_zerogpu(
                prompt=built["positive_prompt"],
                output_mp4=clip_path,
                duration_sec=float(sc.get("duration_sec") or duration_per_clip),
                width=width,
                height=height,
                negative_prompt=built["negative_prompt"],
                reference_image_path=last_frame if idx > 1 else None,
                space_id=space_id,
            )
            if not res.get("ok") or not clip_path.is_file():
                stopped_reason = str(res.get("error") or res.get("status") or "Free cloud quota exhausted")
                stopped_at_scene = idx
                break
            completed_clips.append(str(clip_path))
            if self.extract_last_frame(clip_path, frame_path):
                last_frame = frame_path

        manifest = {
            "total_scenes": len(scenes),
            "completed_count": len(completed_clips),
            "completed_clips": completed_clips,
            "last_frame_path": str(last_frame) if last_frame else "",
            "stopped_at_scene": stopped_at_scene,
            "stopped_reason": stopped_reason,
            "status": "COMPLETE" if len(completed_clips) == len(scenes) else "PARTIAL_QUOTA_WAIT",
        }
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        # Merge all completed clips so far into a continuous playable MP4 (zero cartoon substitution!)
        merged_ok = False
        if completed_clips:
            ffmpeg = get_settings().resolve_ffmpeg()
            if ffmpeg:
                concat_txt = work_dir / "concat_list.txt"
                concat_txt.write_text(
                    "\n".join(f"file '{Path(c).resolve().as_posix()}'" for c in completed_clips),
                    encoding="utf-8",
                )
                output_mp4.parent.mkdir(parents=True, exist_ok=True)
                proc = subprocess.run(
                    [
                        ffmpeg, "-y", "-loglevel", "warning",
                        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "24",
                        "-an", "-movflags", "+faststart", str(output_mp4),
                    ],
                    capture_output=True, text=True, timeout=180,
                )
                merged_ok = proc.returncode == 0 and output_mp4.is_file()

        return {
            **manifest,
            "merged_ok": merged_ok,
            "output_mp4": str(output_mp4) if merged_ok else "",
            "manifest_path": str(manifest_path),
            "zero_budget_enforced": True,
        }

    def assemble_cinematic_film(
        self,
        clips: list[Path],
        output_mp4: Path,
        master_audio_wav: Path | None = None,
        width: int = 1280,
        height: int = 720,
        fps: int = 24,
        min_duration_sec: float | None = None,
        is_preview: bool = False,
    ) -> dict[str, Any]:
        """Normalize, stitch real cloud-rendered MP4 clips and mux CAIF's verified Hindi master audio.

        Never silently labels a short clip (below min_duration_sec) as a completed final film.
        """
        cfg = get_settings()
        ffmpeg = cfg.resolve_ffmpeg()
        if not ffmpeg:
            return {"ok": False, "error": "FFmpeg not found."}
        valid = [Path(c) for c in clips if Path(c).is_file() and Path(c).stat().st_size > 1000]
        if not valid:
            return {"ok": False, "error": "No valid MP4 clips provided for assembly."}

        output_mp4.parent.mkdir(parents=True, exist_ok=True)
        temp_dir = output_mp4.parent / "_caif_assemble_tmp"
        temp_dir.mkdir(parents=True, exist_ok=True)
        norm_files: list[Path] = []
        try:
            # 1. Normalize each clip to identical resolution, fps, pixel format (no audio yet)
            for idx, clip in enumerate(valid):
                norm_out = temp_dir / f"norm_{idx:03d}.mp4"
                vf = (
                    f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                    f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black,"
                    f"fps={fps},format=yuv420p"
                )
                proc = subprocess.run(
                    [ffmpeg, "-y", "-loglevel", "warning", "-i", str(clip), "-an", "-vf", vf,
                     "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(norm_out)],
                    capture_output=True, text=True, timeout=180,
                )
                if proc.returncode != 0 or not norm_out.is_file():
                    return {"ok": False, "error": f"Failed normalizing {clip.name}: {proc.stderr[-300:]}"}
                norm_files.append(norm_out)

            # 2. Concat video streams
            concat_txt = temp_dir / "concat.txt"
            concat_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in norm_files), encoding="utf-8")
            stitched = temp_dir / "stitched.mp4"
            proc = subprocess.run(
                [ffmpeg, "-y", "-loglevel", "warning", "-f", "concat", "-safe", "0",
                 "-i", str(concat_txt), "-c", "copy", str(stitched)],
                capture_output=True, text=True, timeout=120,
            )
            if proc.returncode != 0 or not stitched.is_file():
                return {"ok": False, "error": f"Concat failed: {proc.stderr[-300:]}"}

            # Check video duration BEFORE muxing so we flag any truncation of master audio honestly
            ff = FFmpegService()
            vid_probe = ff.probe(stitched)
            vid_dur = float(vid_probe.get("duration_sec") or 0.0)
            audio_dur = 0.0
            audio_truncated = False

            # 3. Mux mastered Hindi dialogue + horror SFX track if supplied
            if master_audio_wav and Path(master_audio_wav).is_file():
                aud_probe = ff.probe(Path(master_audio_wav))
                audio_dur = float(aud_probe.get("duration_sec") or 0.0)
                if audio_dur > vid_dur + 1.0:
                    audio_truncated = True
                cmd = [
                    ffmpeg, "-y", "-loglevel", "warning",
                    "-i", str(stitched), "-i", str(master_audio_wav),
                    "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
                    "-shortest", "-movflags", "+faststart", str(output_mp4),
                ]
            else:
                cmd = [ffmpeg, "-y", "-loglevel", "warning", "-i", str(stitched), "-c", "copy", "-movflags", "+faststart", str(output_mp4)]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if proc.returncode != 0 or not output_mp4.is_file():
                return {"ok": False, "error": f"Final mux failed: {proc.stderr[-300:]}"}

            probe = ff.probe(output_mp4)
            actual_dur = float(probe.get("duration_sec") or 0.0)
            loudness = ff.measure_loudness(output_mp4) if probe.get("has_audio") else {"ok": False}
            duration_shortfall = bool(
                min_duration_sec is not None and actual_dur + 0.5 < float(min_duration_sec)
            )
            asset_role = "preview" if (is_preview or duration_shortfall) else "final"
            return {
                "ok": bool(probe.get("ok") and probe.get("has_video")),
                "provider": "cloud_video_assembled",
                "clips_count": len(valid),
                "output_path": str(output_mp4),
                "size_bytes": output_mp4.stat().st_size,
                "duration_sec": round(actual_dur, 3),
                "audio_input_duration_sec": round(audio_dur, 3),
                "audio_truncated": audio_truncated,
                "min_duration_sec": float(min_duration_sec) if min_duration_sec is not None else None,
                "duration_shortfall": duration_shortfall,
                "asset_role": asset_role,
                "ffprobe": probe,
                "loudness": loudness,
            }
        finally:
            for p in list(temp_dir.glob("*")):
                try:
                    p.unlink()
                except OSError:
                    pass
            try:
                temp_dir.rmdir()
            except OSError:
                pass

    def plan_claymation_production(
        self,
        prompt: str,
        strategy: str = "auto",
        mood: str = "mystery",
        duration_sec: int = 16,
        characters: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Build a character- & scene-continuous 3D Claymation production plan + honest engine route.

        Never silently substitutes primitive Blender shapes when AI claymation generation is requested.
        """
        cfg = get_settings()
        from app.providers.secrets_and_policy import get_secret
        hf_token_set = bool((get_secret("HF_TOKEN") or cfg.hf_token or "").strip())
        colab_url = (os.getenv("COLAB_VIDEO_API_URL", "") or cfg.colab_video_api_url).strip()
        ai_cloud_ready = hf_token_set or bool(colab_url)

        char_bible = characters or [
            {
                "id": "char_lead",
                "name": "Little Clay Boy",
                "proportions": "1:3.5 stylized miniature stop-motion ratio, rounded shoulders, oversized expressive hands",
                "clothing": "matte mustard-yellow knitted clay raincoat with wooden buttons, muddy boots",
                "face_rig": "large glossy bead eyes, sculpted arched clay eyebrows, swappable clay mouth shapes",
                "clay_signature": "subtle thumbprints on coat hem, matte terracotta skin with soft subsurface glow",
            },
            {
                "id": "char_shadow",
                "name": "Mysterious Doorway Shadow",
                "proportions": "tall slender silhouette, slightly hunched handcrafted clay arms",
                "clothing": "charcoal wool-textured clay cloak, warm rim-light halo",
                "face_rig": "wide curious glowing clay eyes, subtle head-tilt expression",
                "clay_signature": "rougher spatula-carved texture contrasting against lead character",
            },
        ]

        # Build 4-beat emotional & camera continuity shots matching the prompt
        mood_light = (
            "cool rainy indigo moonlight with warm amber window spill, miniature puddle reflections, drifting mist"
            if mood in ("horror", "mystery", "thriller")
            else "warm golden softbox miniature daylight, soft bounced shadows, cozy crafted depth of field"
        )
        raw_prompt = (prompt or "").strip() or (
            "A little clay boy walks through a rainy village at night, notices a mysterious glowing house, "
            "his expression shifts from curiosity to fear, and the door slowly opens revealing a strange shadow."
        )
        shot_dur = max(3.0, min(5.0, round(float(duration_sec) / 4.0, 1)))
        beats = [
            ("Establishing Walk", "curious", "wide tracking dolly left-to-right, shallow tilt-shift DOF", "rain droplets glistening on miniature cobblestones, character trudging forward holding lantern"),
            ("Discovery of Glowing House", "wonder_to_curiosity", "slow push-in over-the-shoulder shot", "warm amber glow spilling from crooked wooden door, eyebrows lift gently, head tilts"),
            ("Fear Reaction Close-Up", "curiosity_to_fear", "intimate close-up, subtle handheld stop-motion shake", "eyes widen, sculpted eyebrows pinch upward, hand pulls back near chest, rain intensifies"),
            ("Door Opens & Shadow Reveal", "fear_and_suspense", "low-angle reverse shot framing doorway", "door creaks open slowly revealing tall strange clay shadow reaching slightly outward, dramatic rim light"),
        ]
        scenes = []
        for idx, (label, emotion, camera, action) in enumerate(beats, start=1):
            anchor_note = (
                "Start frame — generate hero keyframe first for I2V consistency."
                if idx == 1
                else f"Condition on last frame / character ref from Scene {idx - 1} to maintain identical clay face, raincoat & proportions."
            )
            scenes.append({
                "scene_number": idx,
                "title": label,
                "duration_sec": shot_dur,
                "emotion": emotion,
                "camera": camera,
                "characters_present": [c["name"] for c in char_bible[: (2 if idx == 4 else 1)]],
                "continuity_anchor": anchor_note,
                "positive_prompt": (
                    f"{CLAYMATION_STYLE_TOKENS}. Story beat: {label}. {action}. "
                    f"Characters: {char_bible[0]['name']} ({char_bible[0]['clothing']}; {char_bible[0]['face_rig']}). "
                    f"Lighting: {mood_light}. Context: {raw_prompt[:280]}"
                ),
                "negative_prompt": CLAYMATION_NEGATIVE_PROMPT,
            })

        # Honest strategy routing (no silent downgrade!)
        req_strat = (strategy or "auto").lower()
        if req_strat == "local_blender_claymation":
            selected = "local_blender_claymation"
            status = "local_ready"
            note = (
                "User explicitly chose local Blender 5.3.1 stepped stop-motion engine. Runs locally at ₹0; "
                "produces stylized rounded clay prototype characters (NOT Aardman/Laika sculpted texture or AI diffusion)."
            )
        elif ai_cloud_ready:
            selected = req_strat if req_strat in ("ai_text_to_video", "ai_image_to_video", "hybrid") else "ai_image_to_video"
            status = "free_cloud_available"
            note = (
                "Free cloud endpoint/token detected. Prefer Image-to-Video chaining (last-frame conditioning) "
                "for maximum clay character face & outfit continuity across all 4 scenes."
            )
        else:
            selected = "queue_waiting_ai_claymation"
            status = "authentication_required"
            note = (
                "Requested genuine AI-generated tactile claymation (not flat cartoon or primitive shapes). "
                "Local Intel UHD 620 cannot run diffusion video models, and HF_TOKEN is not yet configured. "
                "Refusing to silently replace AI claymation with primitive Blender shapes! "
                "Add a free read-only HF_TOKEN in Provider Management (no card) to unlock Lightricks/ltx-video-distilled ZeroGPU, "
                "OR explicitly select `local_blender_claymation` for a stylized local prototype."
            )

        return {
            "ok": True,
            "requested_strategy": req_strat,
            "selected_strategy": selected,
            "status": status,
            "style_distinct_from_cartoon": True,
            "style_tokens": CLAYMATION_STYLE_TOKENS,
            "negative_prompt": CLAYMATION_NEGATIVE_PROMPT,
            "character_continuity_bible": char_bible,
            "scenes": scenes,
            "total_duration_sec": round(shot_dur * len(scenes), 1),
            "ai_cloud_ready": ai_cloud_ready,
            "local_blender_fallback_note": "Preserved as explicit opt-in alternative only — never substituted silently.",
            "reason": note,
            "limitations": [
                "Free ZeroGPU quotas cap daily clip count (~2–10 short clips/day without paid credits).",
                "Cross-scene clay face consistency works best with I2V reference chaining; minor drift is still possible.",
                "Local Blender 5.3.1 fallback yields stepped primitive/rounded clay figures, not sculpted cinema claymation.",
            ],
        }

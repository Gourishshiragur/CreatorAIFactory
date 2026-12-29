from __future__ import annotations

import logging
import math
import subprocess
from pathlib import Path
from typing import Any, Callable

from app.catalog import get_category
from app.config import get_settings

logger = logging.getLogger(__name__)


def _hex_rgb(hx: str, default: tuple[int, int, int] = (56, 189, 248)) -> tuple[int, int, int]:
    s = (hx or "").lstrip("#")
    if len(s) == 6:
        try:
            return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
        except ValueError:
            pass
    return default


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (int(c1[0] + (c2[0] - c1[0]) * t), int(c1[1] + (c2[1] - c1[1]) * t), int(c1[2] + (c2[2] - c1[2]) * t))


def _load_font(size: int, bold: bool = False):
    from PIL import ImageFont
    candidates = [
        r"C:\Windows\Fonts\NirmalaB.ttf" if bold else r"C:\Windows\Fonts\Nirmala.ttf",
        r"C:\Windows\Fonts\Nirmala.ttc",
        r"C:\Windows\Fonts\mangalb.ttf" if bold else r"C:\Windows\Fonts\mangal.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\consolab.ttf" if bold else r"C:\Windows\Fonts\consola.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size, index=1 if (bold and path.lower().endswith(".ttc")) else 0)
            except Exception:
                try:
                    return ImageFont.truetype(path, size)
                except Exception:
                    continue
    return ImageFont.load_default()


def _load_mono_font(size: int):
    from PIL import ImageFont
    for path in [r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\cour.ttf"]:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return _load_font(size)


class Procedural2DAnimator:
    """Real frame-by-frame procedural 2D character & scene animation engine.

    Renders genuine moving animation (NO static slideshows):
      - Articulated skeletal character rig (head, blinking eyes, expressive brows,
        audio-envelope-driven lip-sync mouth, torso breathing, swinging arms/legs
        for walk, dance, wave, explain, jump, tense idle).
      - Multi-layer parallax backgrounds, moving clouds/stars/particles, soft lighting,
        ground contact shadows, camera breathing/pan/zoom transitions.
      - Data Engineering mode: animated pipeline DAG nodes with glowing traveling
        data packets, SCD Type 2 timeline row animation, and code walkthrough overlay.
    """

    def __init__(self) -> None:
        self.cfg = get_settings()

    def is_available(self) -> tuple[bool, str]:
        if not self.cfg.resolve_ffmpeg():
            return False, "FFmpeg binary not available"
        try:
            import PIL  # noqa: F401
            return True, "ready"
        except ImportError:
            return False, "Pillow is not installed in backend/.venv (install backend/requirements.txt)"

    def render_animated_video(
        self,
        output_mp4: Path,
        scenes: list[dict[str, Any]],
        character: dict[str, Any],
        category_id: str,
        width: int = 720,
        height: int = 1280,
        fps: int = 24,
        lipsync_envelope: list[float] | None = None,
        audio_path: Path | None = None,
        subtitle_srt_path: Path | None = None,
        title: str = "Creator AI Factory",
        animation_mode: str = "2d_procedural",
        code_snippet: str = "",
        diagram_nodes: list[str] | None = None,
        progress_cb: Callable[[int, str], None] | None = None,
    ) -> dict[str, Any]:
        ok, reason = self.is_available()
        if not ok:
            return {"ok": False, "error": reason}

        from PIL import Image, ImageDraw

        ffmpeg = self.cfg.resolve_ffmpeg()
        assert ffmpeg is not None
        output_mp4.parent.mkdir(parents=True, exist_ok=True)
        cat = get_category(category_id)
        palette = [_hex_rgb(c) for c in cat.get("palette", ["#0F172A", "#38BDF8", "#34D399", "#F59E0B"])]
        bg_top = palette[0]
        accent = palette[1]
        accent2 = palette[2] if len(palette) > 2 else (52, 211, 153)
        highlight = palette[3] if len(palette) > 3 else (251, 191, 36)
        bg_bottom = _lerp_color(bg_top, accent, 0.25)

        if not scenes:
            scenes = [{"index": 1, "duration_sec": 8.0, "action": "explain", "mood": "neutral", "caption": title, "heading": title}]

        total_dur = sum(max(1.5, float(s.get("duration_sec", 4.0))) for s in scenes)
        total_frames = max(fps, int(round(total_dur * fps)))

        # Precompute deterministic stars/particles
        import random
        rng = random.Random(hash(title) & 0xFFFFFFFF)
        particles = [
            {"x": rng.random(), "y": rng.random(), "r": rng.uniform(2, 6), "speed": rng.uniform(0.03, 0.14), "phase": rng.uniform(0, 6.28)}
            for _ in range(36)
        ]

        # Precompute base vertical gradient once for speed on i5-8350U
        grad_base = Image.new("RGB", (width, height))
        gdraw = ImageDraw.Draw(grad_base)
        for y in range(height):
            u = y / max(1, height - 1)
            c = _lerp_color(bg_top, bg_bottom, u)
            gdraw.line([(0, y), (width, y)], fill=c)

        font_title = _load_font(max(20, int(width * 0.044)), bold=True)
        font_cap = _load_font(max(16, int(width * 0.034)), bold=True)
        font_small = _load_font(max(12, int(width * 0.024)), bold=False)
        font_mono = _load_mono_font(max(11, int(width * 0.021)))

        # Build SRT subtitle file alongside video
        if subtitle_srt_path:
            self._write_srt(subtitle_srt_path, scenes)

        # Spawn FFmpeg receiving raw RGB frames piped directly (zero temp PNG disk churn!)
        # Log stderr to file with -loglevel warning -nostats to prevent OS pipe-buffer deadlock.
        stderr_log = output_mp4.with_suffix(".ffmpeg.log")
        cmd = [
            ffmpeg,
            "-y",
            "-loglevel", "warning",
            "-nostats",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{width}x{height}",
            "-pix_fmt", "rgb24",
            "-r", str(fps),
            "-i", "-",
        ]
        if audio_path and audio_path.is_file():
            cmd += ["-i", str(audio_path)]
        cmd += [
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "24",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
        ]
        if audio_path and audio_path.is_file():
            cmd += ["-c:a", "aac", "-b:a", "128k", "-af", "apad", "-shortest"]
        cmd.append(str(output_mp4))

        stderr_fh = stderr_log.open("wb")
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=stderr_fh)
        assert proc.stdin is not None

        # Map each frame to its active scene
        scene_windows: list[tuple[int, int, dict[str, Any]]] = []
        cursor = 0
        for s in scenes:
            n = max(fps, int(round(float(s.get("duration_sec", 4.0)) * fps)))
            scene_windows.append((cursor, cursor + n, s))
            cursor += n
        total_frames = cursor

        char_style = character.get("style_spec", {}) if character else {}
        skin = _hex_rgb(char_style.get("skin", "#F5CBA7"))
        shirt = _hex_rgb(char_style.get("outfit", cat.get("palette", ["", "#38BDF8"])[1]))
        pants = _hex_rgb(char_style.get("pants", "#1E293B"))
        hair = _hex_rgb(char_style.get("hair", "#1F2937"))
        char_name = (character or {}).get("name") or cat.get("default_character", "Host")

        is_de = animation_mode == "hybrid_de_diagram" or category_id in ("data_engineering", "interview_preparation")
        is_kids = bool(cat.get("made_for_kids"))
        is_dark = category_id in ("horror", "thriller", "mystery", "suspense")

        try:
            for f_idx in range(total_frames):
                t = f_idx / float(fps)
                # Find active scene
                scene = scenes[-1]
                s_local = 0.0
                s_dur = 4.0
                for start_f, end_f, sc in scene_windows:
                    if start_f <= f_idx < end_f:
                        scene = sc
                        s_local = (f_idx - start_f) / float(fps)
                        s_dur = max(0.5, (end_f - start_f) / float(fps))
                        break

                mouth_open = 0.0
                if lipsync_envelope and f_idx < len(lipsync_envelope):
                    mouth_open = lipsync_envelope[f_idx]
                else:
                    # Speech cadence fallback synced softly while caption exists
                    mouth_open = max(0.0, math.sin(t * 14.0) * 0.45 + math.sin(t * 6.3) * 0.25)

                frame = grad_base.copy()
                draw = ImageDraw.Draw(frame)

                # --- Layer 1: Parallax sky, celestial / lighting glow & particles ---
                cam_x = math.sin(t * 0.45) * width * 0.025
                sun_x = int(width * 0.78 - cam_x * 1.4)
                sun_y = int(height * 0.16 + math.sin(t * 0.6) * 8)
                glow_r = int(min(width, height) * (0.20 if is_dark else 0.16))
                glow_col = _lerp_color(bg_top, highlight if not is_dark else accent, 0.45)
                draw.ellipse([sun_x - glow_r, sun_y - glow_r, sun_x + glow_r, sun_y + glow_r], fill=glow_col)
                inner_r = int(glow_r * 0.48)
                draw.ellipse([sun_x - inner_r, sun_y - inner_r, sun_x + inner_r, sun_y + inner_r], fill=highlight if is_kids else _lerp_color(glow_col, (255, 255, 255), 0.35))

                # Animated clouds / particles
                for p in particles:
                    px = ((p["x"] + t * p["speed"] * (0.5 if is_dark else 0.3)) % 1.1 - 0.05) * width
                    py = (p["y"] * 0.72 + math.sin(t * 1.8 + p["phase"]) * 0.02) * height
                    r = p["r"] * (1.0 + 0.25 * math.sin(t * 3.0 + p["phase"]))
                    pcol = accent2 if (hash(p["phase"]) % 2 == 0) else highlight
                    draw.ellipse([px - r, py - r, px + r, py + r], fill=_lerp_color(bg_top, pcol, 0.7))

                # Parallax horizon hills / skyline
                ground_y = int(height * (0.76 if not is_de else 0.80))
                hill_col1 = _lerp_color(bg_top, (0, 0, 0), 0.25)
                hill_col2 = _lerp_color(bg_top, accent, 0.14)
                pts1 = [(0, height)]
                pts2 = [(0, height)]
                for x in range(0, width + 40, 40):
                    y1 = ground_y - 45 + math.sin((x + t * 28) * 0.011) * 26
                    y2 = ground_y - 16 + math.sin((x + t * 48) * 0.018 + 1.4) * 18
                    pts1.append((x, y1))
                    pts2.append((x, y2))
                pts1.append((width, height))
                pts2.append((width, height))
                draw.polygon(pts1, fill=hill_col1)
                draw.polygon(pts2, fill=hill_col2)
                draw.rectangle([0, ground_y + 18, width, height], fill=_lerp_color(bg_top, (10, 14, 24), 0.55))

                # --- Layer 2: Header badge & Scene Heading ---
                badge_text = f"{cat['name'].upper()}  •  SCENE {scene.get('index', 1)}"
                draw.rounded_rectangle([24, 24, min(width - 24, 24 + len(badge_text) * 10 + 36), 62], radius=14, fill=(15, 23, 42))
                draw.text((40, 34), badge_text, fill=accent, font=font_small)

                heading = str(scene.get("heading") or title)[:44]
                draw.text((28, 78), heading, fill=(248, 250, 252), font=font_title)

                # --- Layer 3: Data Engineering Animated Pipeline Diagram (when DE mode) ---
                if is_de:
                    nodes = diagram_nodes or ["Source DB", "Bronze Raw", "Silver SCD2", "Gold Mart"]
                    self._draw_animated_pipeline(draw, nodes, width, height, t, accent, accent2, highlight, font_small, font_mono, code_snippet)

                # --- Layer 4: Articulated 2D Character Rig ---
                action = str(scene.get("action", "explain" if is_de else ("dance" if is_kids else "walk")))
                mood = str(scene.get("mood", "happy" if is_kids else ("tense" if is_dark else "confident")))
                char_scale = min(width, height) / (900.0 if is_de else 680.0)
                if action == "walk":
                    cx = width * (0.25 + 0.50 * ((s_local / s_dur) % 1.0))
                elif is_de:
                    cx = width * 0.19
                else:
                    cx = width * 0.50 + math.sin(t * 1.1) * width * 0.04
                cy = ground_y + 18

                self._draw_character(
                    draw=draw,
                    cx=cx,
                    ground_y=cy,
                    scale=char_scale,
                    t=t,
                    action=action,
                    mood=mood,
                    mouth_open=mouth_open,
                    skin=skin,
                    shirt=shirt,
                    pants=pants,
                    hair=hair,
                    accent=highlight,
                )

                # Character nameplate
                draw.text((max(18, cx - 48), cy + 16), char_name, fill=(203, 213, 225), font=font_small)

                # --- Layer 5: Scene Caption / Subtitle bar ---
                caption = str(scene.get("caption") or scene.get("narration") or "")[:120]
                if caption:
                    lines = self._wrap_text(caption, max_chars=36 if width < 900 else 64)
                    bar_h = 34 + len(lines) * int(max(22, width * 0.042))
                    bar_y = height - bar_h - 32
                    draw.rounded_rectangle([24, bar_y, width - 24, height - 24], radius=18, fill=(9, 13, 22))
                    draw.rounded_rectangle([24, bar_y, 32, height - 24], radius=4, fill=accent)
                    for li, line in enumerate(lines[:3]):
                        draw.text((48, bar_y + 16 + li * int(max(22, width * 0.042))), line, fill=(248, 250, 252), font=font_cap)

                # --- Layer 6: Smooth fade-in / fade-out transition ---
                edge_fade = 0.0
                if s_local < 0.25:
                    edge_fade = 1.0 - s_local / 0.25
                elif s_local > s_dur - 0.25:
                    edge_fade = (s_local - (s_dur - 0.25)) / 0.25
                if edge_fade > 0.02:
                    overlay = Image.new("RGB", (width, height), (0, 0, 0))
                    frame = Image.blend(frame, overlay, min(0.85, edge_fade * 0.7))

                # Progress bar on bottom edge
                prog = (f_idx + 1) / float(total_frames)
                draw = ImageDraw.Draw(frame)
                draw.rectangle([0, height - 6, int(width * prog), height], fill=accent)

                proc.stdin.write(frame.tobytes())
                if progress_cb and f_idx % max(1, total_frames // 10) == 0:
                    progress_cb(int(prog * 100), f"Rendering 2D frame {f_idx + 1}/{total_frames}")

            proc.stdin.close()
            ret = proc.wait(timeout=180)
            stderr_fh.close()
            stderr_out = stderr_log.read_text(encoding="utf-8", errors="ignore") if stderr_log.exists() else ""
            if stderr_log.exists():
                try:
                    stderr_log.unlink()
                except OSError:
                    pass
            if ret != 0 or not output_mp4.exists() or output_mp4.stat().st_size < 1000:
                return {"ok": False, "error": f"FFmpeg exited with code {ret}: {stderr_out[-400:]}"}
            return {
                "ok": True,
                "path": str(output_mp4),
                "width": width,
                "height": height,
                "fps": fps,
                "total_frames": total_frames,
                "duration_sec": round(total_frames / float(fps), 2),
                "size_bytes": output_mp4.stat().st_size,
                "subtitle_path": str(subtitle_srt_path) if subtitle_srt_path and subtitle_srt_path.exists() else "",
            }
        except Exception as exc:
            try:
                proc.kill()
            except Exception:
                pass
            try:
                stderr_fh.close()
            except Exception:
                pass
            return {"ok": False, "error": str(exc)[:500]}

    def _draw_character(
        self,
        draw,
        cx: float,
        ground_y: float,
        scale: float,
        t: float,
        action: str,
        mood: str,
        mouth_open: float,
        skin: tuple[int, int, int],
        shirt: tuple[int, int, int],
        pants: tuple[int, int, int],
        hair: tuple[int, int, int],
        accent: tuple[int, int, int],
    ) -> None:
        # Contact shadow
        sw = 62 * scale
        draw.ellipse([cx - sw, ground_y - 10 * scale, cx + sw, ground_y + 10 * scale], fill=(8, 12, 20))

        # Action kinematics
        bob = 0.0
        leg_swing = 0.0
        l_arm_ang = -0.35
        r_arm_ang = 0.35
        head_tilt = math.sin(t * 2.0) * 3.0
        if action == "walk":
            bob = abs(math.sin(t * 6.5)) * 12 * scale
            leg_swing = math.sin(t * 6.5) * 28 * scale
            l_arm_ang = -math.sin(t * 6.5) * 0.65
            r_arm_ang = math.sin(t * 6.5) * 0.65
        elif action == "dance":
            bob = abs(math.sin(t * 8.0)) * 22 * scale
            leg_swing = math.sin(t * 4.0) * 18 * scale
            l_arm_ang = -1.1 + math.sin(t * 8.0) * 0.55
            r_arm_ang = 1.1 - math.cos(t * 8.0) * 0.55
            head_tilt = math.sin(t * 4.0) * 7.0
        elif action == "wave":
            bob = math.sin(t * 3.2) * 5 * scale
            l_arm_ang = -0.25
            r_arm_ang = -2.2 + math.sin(t * 9.0) * 0.45
        elif action == "explain":
            bob = math.sin(t * 3.0) * 4 * scale
            l_arm_ang = -0.55 + math.sin(t * 3.8) * 0.25
            r_arm_ang = -1.25 + math.sin(t * 4.8) * 0.35
        else:
            bob = math.sin(t * 2.8) * 4 * scale

        hip_y = ground_y - 95 * scale - bob
        shoulder_y = hip_y - 96 * scale
        head_y = shoulder_y - 54 * scale
        limb_w = max(4, int(18 * scale))

        # Legs (animated joints)
        l_knee_x = cx - 18 * scale + leg_swing * 0.55
        l_foot_x = cx - 22 * scale + leg_swing
        r_knee_x = cx + 18 * scale - leg_swing * 0.55
        r_foot_x = cx + 22 * scale - leg_swing
        draw.line([(cx - 16 * scale, hip_y), (l_knee_x, hip_y + 46 * scale), (l_foot_x, ground_y - 6 * scale)], fill=pants, width=limb_w)
        draw.line([(cx + 16 * scale, hip_y), (r_knee_x, hip_y + 46 * scale), (r_foot_x, ground_y - 6 * scale)], fill=pants, width=limb_w)
        # Shoes
        draw.rounded_rectangle([l_foot_x - 16 * scale, ground_y - 14 * scale, l_foot_x + 20 * scale, ground_y + 2 * scale], radius=6, fill=accent)
        draw.rounded_rectangle([r_foot_x - 16 * scale, ground_y - 14 * scale, r_foot_x + 20 * scale, ground_y + 2 * scale], radius=6, fill=accent)

        # Torso
        draw.rounded_rectangle([cx - 38 * scale, shoulder_y, cx + 38 * scale, hip_y + 12 * scale], radius=int(20 * scale), fill=shirt)
        draw.rounded_rectangle([cx - 16 * scale, shoulder_y + 18 * scale, cx + 16 * scale, shoulder_y + 42 * scale], radius=8, fill=accent)

        # Arms (articulated shoulder -> elbow -> hand)
        arm_len = 46 * scale
        for side, ang in [(-1, l_arm_ang), (1, r_arm_ang)]:
            sx = cx + side * 38 * scale
            sy = shoulder_y + 14 * scale
            ex = sx + side * abs(math.sin(ang)) * arm_len + side * 6 * scale
            ey = sy + math.cos(ang) * arm_len
            hx = ex + side * math.sin(ang + 0.35 * side) * arm_len * 0.82
            hy = ey + math.cos(ang + 0.35 * side) * arm_len * 0.72
            draw.line([(sx, sy), (ex, ey), (hx, hy)], fill=shirt, width=max(4, int(14 * scale)))
            hr = 10 * scale
            draw.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=skin)

        # Head + hair
        hr_x = 46 * scale
        hr_y = 48 * scale
        hx_c = cx + head_tilt * 0.7
        draw.ellipse([hx_c - hr_x, head_y - hr_y, hx_c + hr_x, head_y + hr_y], fill=skin)
        draw.pieslice([hx_c - hr_x - 2, head_y - hr_y - 6, hx_c + hr_x + 2, head_y + 6 * scale], 180, 360, fill=hair)

        # Blinking eyes (periodic real blink every ~3.4s)
        blinking = (t % 3.4) > 3.24
        eye_y = head_y - 6 * scale
        for side in (-1, 1):
            ex = hx_c + side * 17 * scale
            if blinking:
                draw.line([(ex - 8 * scale, eye_y), (ex + 8 * scale, eye_y)], fill=(15, 23, 42), width=max(2, int(3 * scale)))
            else:
                er = 7 * scale
                draw.ellipse([ex - er, eye_y - er, ex + er, eye_y + er], fill=(255, 255, 255))
                pr = 4 * scale
                draw.ellipse([ex - pr + 1, eye_y - pr, ex + pr + 1, eye_y + pr], fill=(15, 23, 42))
            # Expressive eyebrows
            brow_tilt = -4 * scale if mood == "tense" else (3 * scale if mood == "happy" else 0)
            draw.line(
                [(ex - 10 * scale, eye_y - 16 * scale + brow_tilt * side), (ex + 10 * scale, eye_y - 16 * scale - brow_tilt * side)],
                fill=hair,
                width=max(2, int(4 * scale)),
            )

        # Lip-sync mouth driven by audio RMS envelope
        my = head_y + 20 * scale
        mw = 16 * scale
        mh = (3 + 14 * max(0.0, min(1.0, mouth_open))) * scale
        if mouth_open > 0.14:
            draw.ellipse([hx_c - mw, my - mh * 0.45, hx_c + mw, my + mh], fill=(127, 29, 29), outline=(15, 23, 42), width=2)
            # Subtle teeth highlight
            draw.rectangle([hx_c - mw * 0.65, my - mh * 0.35, hx_c + mw * 0.65, my - mh * 0.05], fill=(248, 250, 252))
        else:
            curve = 6 * scale if mood == "happy" else (-4 * scale if mood == "tense" else 2 * scale)
            draw.arc([hx_c - mw, my - 6 * scale, hx_c + mw, my + max(4, abs(curve)) + 4 * scale], 10 if curve >= 0 else 190, 170 if curve >= 0 else 350, fill=(15, 23, 42), width=max(2, int(3 * scale)))

    def _draw_animated_pipeline(
        self,
        draw,
        nodes: list[str],
        width: int,
        height: int,
        t: float,
        accent: tuple[int, int, int],
        accent2: tuple[int, int, int],
        highlight: tuple[int, int, int],
        font_small,
        font_mono,
        code_snippet: str,
    ) -> None:
        left = int(width * 0.33) if width >= 900 else int(width * 0.08)
        right = width - 36
        top = int(height * 0.19)
        usable_w = max(200, right - left)
        n = max(2, min(5, len(nodes)))
        box_w = min(170, int(usable_w / n - 18))
        box_h = 54
        gap = (usable_w - box_w * n) / max(1, n - 1) if n > 1 else 0

        # Draw edges + glowing moving data packets
        centers = []
        for i in range(n):
            bx = int(left + i * (box_w + gap))
            by = top + 28
            centers.append((bx + box_w // 2, by + box_h // 2))
            if i < n - 1:
                nx = int(left + (i + 1) * (box_w + gap))
                ey = by + box_h // 2
                draw.line([(bx + box_w, ey), (nx, ey)], fill=accent, width=4)
                # Animated traveling packet dot
                u = (t * 0.9 + i * 0.31) % 1.0
                px = bx + box_w + (nx - (bx + box_w)) * u
                draw.ellipse([px - 7, ey - 7, px + 7, ey + 7], fill=highlight)

        # Draw pipeline nodes
        for i in range(n):
            bx = int(left + i * (box_w + gap))
            by = top + 28
            pulse = (int(t * 2) % n) == i
            border = highlight if pulse else accent2
            draw.rounded_rectangle([bx, by, bx + box_w, by + box_h], radius=12, fill=(15, 23, 42), outline=border, width=3)
            label = nodes[i][:16]
            draw.text((bx + 12, by + 18), label, fill=(248, 250, 252), font=font_small)

        # Animated SCD2 / Pipeline Row Table or Real Code Snippet Card
        card_top = top + 114
        card_bot = int(height * 0.68)
        if card_bot - card_top > 90:
            draw.rounded_rectangle([left, card_top, right, card_bot], radius=16, fill=(10, 15, 28), outline=(51, 65, 85), width=2)
            draw.text((left + 16, card_top + 12), "SOURCE-GROUNDED CODE WALKTHROUGH", fill=accent2, font=font_small)
            if code_snippet.strip():
                lines = code_snippet.splitlines()[:10]
                active_line = int(t * 1.4) % max(1, len(lines))
                y = card_top + 42
                for li, ln in enumerate(lines):
                    if y > card_bot - 22:
                        break
                    if li == active_line:
                        draw.rectangle([left + 8, y - 2, right - 8, y + 20], fill=(30, 41, 59))
                    draw.text((left + 18, y), ln[:68], fill=(226, 232, 240) if li == active_line else (148, 163, 184), font=font_mono)
                    y += 22
            else:
                # Animated batch/stream rows
                y = card_top + 46
                for row_i in range(4):
                    if y > card_bot - 26:
                        break
                    active = (int(t * 2) % 4) == row_i
                    state_txt = "CURRENT=true" if row_i == 3 or (row_i == int(t) % 3) else "EXPIRED=false"
                    col = accent2 if "true" in state_txt else (100, 116, 139)
                    draw.rounded_rectangle([left + 16, y, right - 16, y + 26], radius=6, fill=(30, 41, 59) if active else (15, 23, 42))
                    draw.text((left + 26, y + 6), f"id=10{row_i}  v={row_i + 1}  valid_from=2026-12-0{row_i + 1}  {state_txt}", fill=col, font=font_mono)
                    y += 34

    def generate_thumbnail(
        self,
        output_png: Path,
        title: str,
        category_id: str,
        subtitle: str = "Creator AI Factory",
        width: int = 1280,
        height: int = 720,
    ) -> dict[str, Any]:
        ok, reason = self.is_available()
        if not ok:
            return {"ok": False, "error": reason}
        from PIL import Image, ImageDraw
        cat = get_category(category_id)
        palette = [_hex_rgb(c) for c in cat.get("palette", ["#0F172A", "#38BDF8", "#34D399", "#F59E0B"])]
        img = Image.new("RGB", (width, height))
        draw = ImageDraw.Draw(img)
        for y in range(height):
            c = _lerp_color(palette[0], _lerp_color(palette[0], palette[1], 0.35), y / max(1, height - 1))
            draw.line([(0, y), (width, y)], fill=c)
        # Bold accent circle + badge
        draw.ellipse([width - 420, -80, width + 120, 460], fill=_lerp_color(palette[0], palette[1], 0.45))
        font_badge = _load_font(28, bold=True)
        font_big = _load_font(72, bold=True)
        font_sub = _load_font(34, bold=False)
        draw.rounded_rectangle([64, 64, 480, 126], radius=18, fill=(15, 23, 42))
        draw.text((92, 79), cat["name"].upper()[:24], fill=palette[1], font=font_badge)
        lines = self._wrap_text(title, max_chars=24)
        y = 180
        for ln in lines[:3]:
            draw.text((68, y + 4), ln, fill=(0, 0, 0), font=font_big)
            draw.text((64, y), ln, fill=(255, 255, 255), font=font_big)
            y += 90
        draw.text((66, height - 110), subtitle[:54], fill=palette[2] if len(palette) > 2 else (203, 213, 225), font=font_sub)
        self._draw_character(
            draw=draw,
            cx=width - 210,
            ground_y=height - 50,
            scale=1.6,
            t=0.5,
            action="wave",
            mood="happy",
            mouth_open=0.35,
            skin=(245, 203, 167),
            shirt=palette[1],
            pants=(30, 41, 59),
            hair=(31, 41, 55),
            accent=palette[3] if len(palette) > 3 else (251, 191, 36),
        )
        output_png.parent.mkdir(parents=True, exist_ok=True)
        img.save(output_png, format="PNG")
        return {"ok": True, "path": str(output_png), "width": width, "height": height, "size_bytes": output_png.stat().st_size}

    def _wrap_text(self, text: str, max_chars: int = 36) -> list[str]:
        words = (text or "").split()
        lines: list[str] = []
        cur = ""
        for w in words:
            if len(cur) + len(w) + 1 <= max_chars:
                cur = (cur + " " + w).strip()
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    def _write_srt(self, path: Path, scenes: list[dict[str, Any]]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        t = 0.0
        blocks = []
        for idx, sc in enumerate(scenes, start=1):
            dur = max(1.5, float(sc.get("duration_sec", 4.0)))
            txt = str(sc.get("caption") or sc.get("narration") or sc.get("heading") or "").strip()
            if not txt:
                txt = f"Scene {idx}"
            blocks.append(f"{idx}\n{self._srt_ts(t)} --> {self._srt_ts(t + dur)}\n{txt}\n")
            t += dur
        path.write_text("\n".join(blocks), encoding="utf-8")

    def _srt_ts(self, sec: float) -> str:
        ms = int(round((sec % 1) * 1000))
        s = int(sec) % 60
        m = (int(sec) // 60) % 60
        h = int(sec) // 3600
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

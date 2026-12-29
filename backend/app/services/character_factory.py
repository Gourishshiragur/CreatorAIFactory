"""Creator AI Factory — Permanent Reusable Character Library & 2D Layered Rig Builder.

Manages two permanent Indian characters in four animation styles at strictly ₹0:
  - `rish_father` — Rish (Indian father, ~35 years old)
  - `ved_son`     — Ved (Indian toddler boy, ~2 years old, autistic — respectfully depicted)

Reuses existing SQLite `CharacterProfile` table and stores all permanent assets inside
`storage/character_library/{char_id}/{realistic_3d|stylised_3d|clay_3d|cartoon_2d}/`.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import CharacterProfile


def character_library_root() -> Path:
    p = get_settings().storage_dir / "character_library"
    p.mkdir(parents=True, exist_ok=True)
    return p


CHARACTER_SPECS: dict[str, dict[str, Any]] = {
    "rish_father": {
        "char_id": "rish_father",
        "name": "Rish",
        "display_name": "Rish (Indian Father, 35)",
        "previous_ids": ["father_arjun_35"],
        "archetype": "indian_father_adult",
        "age_years": 35,
        "height_m": 1.76,
        "gender": "male",
        "ethnicity": "Indian (South Asian)",
        "hair": "Short thick natural black hair with clean taper",
        "facial_features": "Warm brown eyes, defined brows, natural jawline, light neat stubble, gentle smile lines",
        "clothing": "Everyday slate-teal collared cotton shirt (rolled sleeves), warm beige chinos, brown leather loafers",
        "personality": "Warm, patient, protective, emotionally expressive everyday father",
        "voice_profile": {"preferred_gemini_voice": "Orus", "piper_fallback": "hi_IN-rohan-medium.onnx", "register": "warm_baritone_hi_en"},
        "palette": {
            "skin": (198, 144, 106),
            "skin_shadow": (158, 106, 74),
            "skin_hi": (222, 174, 136),
            "hair": (26, 22, 22),
            "hair_hi": (58, 48, 46),
            "iris": (78, 44, 24),
            "shirt": (54, 104, 122),
            "shirt_shadow": (34, 70, 84),
            "shirt_hi": (88, 142, 162),
            "pants": (182, 160, 128),
            "pants_shadow": (140, 118, 90),
            "shoes": (84, 52, 34),
            "collar": (236, 232, 222),
            "bg_a": (28, 36, 52),
            "bg_b": (52, 66, 88),
        },
        "proportions_2d": {
            "head_rx": 62, "head_ry": 74, "neck_w": 36, "neck_h": 34,
            "shoulder_w": 116, "torso_h": 196, "hip_w": 92,
            "arm_len": 182, "arm_w": 34, "leg_len": 250, "leg_w": 42,
            "is_toddler": False,
        },
    },
    "ved_son": {
        "char_id": "ved_son",
        "name": "Ved",
        "display_name": "Ved (Indian Boy, 2, Autistic)",
        "previous_ids": ["son_aarav_02"],
        "archetype": "indian_toddler_boy",
        "age_years": 2,
        "height_m": 0.88,
        "gender": "male",
        "ethnicity": "Indian (South Asian)",
        "hair": "Soft dark black wavy toddler hair with gentle side tuft",
        "facial_features": "Natural 2-year-old toddler proportions, warm expressive dark brown eyes, soft rosy cheeks, cute button nose, gentle ears",
        "clothing": "Cozy mustard-amber cotton t-shirt with small embroidered star, soft navy toddler joggers, little cream-and-teal sneakers",
        "personality": "Curious, observant, affectionate, uniquely expressive — autistic identity represented respectfully with natural human features and zero stereotypes",
        "respectful_representation_note": "No exaggerated or stereotypical facial features or behaviours. Natural, dignified, loving Indian toddler design matching real age-2 anatomy.",
        "voice_profile": {"preferred_gemini_voice": "Puck", "piper_fallback": "hi_IN-priyamvada-medium.onnx", "register": "gentle_toddler_hi_en"},
        "palette": {
            "skin": (208, 156, 118),
            "skin_shadow": (170, 118, 84),
            "skin_hi": (232, 186, 150),
            "hair": (24, 20, 22),
            "hair_hi": (56, 46, 48),
            "iris": (64, 36, 20),
            "shirt": (218, 156, 48),
            "shirt_shadow": (176, 118, 28),
            "shirt_hi": (244, 194, 92),
            "pants": (46, 62, 94),
            "pants_shadow": (30, 42, 68),
            "shoes": (228, 224, 214),
            "collar": (248, 232, 186),
            "bg_a": (34, 42, 58),
            "bg_b": (64, 78, 98),
        },
        "proportions_2d": {
            "head_rx": 74, "head_ry": 78, "neck_w": 28, "neck_h": 18,
            "shoulder_w": 76, "torso_h": 122, "hip_w": 70,
            "arm_len": 106, "arm_w": 28, "leg_len": 124, "leg_w": 34,
            "is_toddler": True,
        },
    },
}


def _load_font(size: int, bold: bool = False):
    from PIL import ImageFont
    cands = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for p in cands:
        if Path(p).is_file():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _grad_bg(w: int, h: int, c1: tuple[int, int, int], c2: tuple[int, int, int]):
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (w, h))
    dr = ImageDraw.Draw(img)
    for y in range(h):
        u = y / max(1, h - 1)
        col = tuple(int(c1[i] * (1.0 - u) + c2[i] * u) for i in range(3)) + (255,)
        dr.line([(0, y), (w, y)], fill=col)
    return img


def _draw_2d_character_canvas(
    spec: dict[str, Any],
    view: str = "front",
    expression: str = "neutral",
    viseme: str | None = None,
    w: int = 800,
    h: int = 1080,
    transparent: bool = False,
    layers_only: str | None = None,
):
    """Render high-craft cel-shaded 2D animated-film character view or isolated transparent animation layer."""
    from PIL import Image, ImageDraw, ImageFilter

    p = spec["palette"]
    pr = spec["proportions_2d"]
    is_tod = pr["is_toddler"]
    skin = p["skin"] + (255,)
    skin_sh = p["skin_shadow"] + (255,)
    skin_hi = p["skin_hi"] + (255,)
    hair = p["hair"] + (255,)
    hair_hi = p["hair_hi"] + (255,)
    iris = p["iris"] + (255,)
    shirt = p["shirt"] + (255,)
    shirt_sh = p["shirt_shadow"] + (255,)
    shirt_hi = p["shirt_hi"] + (255,)
    pants = p["pants"] + (255,)
    pants_sh = p["pants_shadow"] + (255,)
    shoes = p["shoes"] + (255,)
    collar = p["collar"] + (255,)
    line_col = (28, 22, 24, 255)

    hrx, hry = pr["head_rx"], pr["head_ry"]
    nw, nh = pr["neck_w"], pr["neck_h"]
    sw, th, hw = pr["shoulder_w"], pr["torso_h"], pr["hip_w"]
    alen, aw = pr["arm_len"], pr["arm_w"]
    llen, lw = pr["leg_len"], pr["leg_w"]

    cx = w // 2
    total_h = (hry * 2) + nh + th + llen + 36
    top_y = max(70, (h - total_h) // 2 + (40 if not is_tod else 10))
    head_cy = top_y + hry
    neck_top = head_cy + hry - 14
    sh_y = neck_top + nh
    hip_y = sh_y + th
    foot_y = hip_y + llen

    base = Image.new("RGBA", (w, h), (0, 0, 0, 0)) if transparent else _grad_bg(w, h, p["bg_a"], p["bg_b"])

    # Soft studio floor & grounded contact shadow
    if not transparent and not layers_only:
        fd = ImageDraw.Draw(base)
        fd.ellipse([cx - int(sw * 1.35), foot_y - 6, cx + int(sw * 1.35), foot_y + 42], fill=(12, 16, 26, 115))
        rim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        rd = ImageDraw.Draw(rim)
        rd.ellipse([cx - 240, head_cy - 180, cx + 240, hip_y + 120], fill=(shirt_hi[0], shirt_hi[1], shirt_hi[2], 32))
        base.alpha_composite(rim.resize((w // 4, h // 4)).filter(ImageFilter.GaussianBlur(8)).resize((w, h), Image.BILINEAR))

    is_back = view == "back"
    is_side = view == "side"
    is_3q = view == "three_quarter"
    x_shift = 12 if is_3q else (24 if is_side else 0)
    show_both_eyes = not is_side
    torso_rx = int(sw * (0.58 if is_side else (0.86 if is_3q else 1.0)))

    def _want(name: str) -> bool:
        return layers_only is None or layers_only == name

    # --- Layer: legs ---
    if _want("leg_left") or _want("leg_right"):
        leg_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ld = ImageDraw.Draw(leg_layer)
        sides = [0] if is_side else ([-1, 1] if layers_only is None else ([-1] if layers_only == "leg_left" else [1]))
        for s in sides:
            lx = cx + s * int(hw * 0.48)
            col_l = pants if s >= 0 else pants_sh
            ld.rounded_rectangle([lx - lw // 2, hip_y - 10, lx + lw // 2, foot_y - 12], radius=lw // 2, fill=col_l, outline=line_col, width=3)
            # Subtle fabric crease highlight
            ld.line([(lx - lw // 5, hip_y + 24), (lx - lw // 5, foot_y - 36)], fill=(min(255, col_l[0] + 22), min(255, col_l[1] + 22), min(255, col_l[2] + 22), 180), width=3)
            # Shoes / sneakers
            sx0 = lx - lw // 2 - (4 if is_side else 6)
            sx1 = lx + lw // 2 + (30 if (is_side or (is_3q and s >= 0)) else 10)
            ld.rounded_rectangle([sx0, foot_y - 24, sx1, foot_y + 16], radius=14, fill=shoes, outline=line_col, width=3)
            # Sole
            sole_c = (44, 126, 134, 255) if is_tod else (54, 34, 22, 255)
            ld.rounded_rectangle([sx0, foot_y + 4, sx1, foot_y + 16], radius=6, fill=sole_c, outline=line_col, width=2)
        base.alpha_composite(leg_layer)

    # --- Layer: arms ---
    def _draw_arm(s: int):
        al = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ad = ImageDraw.Draw(al)
        ax = cx + s * (torso_rx - 10)
        ay = sh_y + 18
        if is_side:
            ax = cx + 6
        end_x = ax + s * (16 if not is_side else 8)
        end_y = ay + alen
        sleeve_end_y = ay + int(alen * (0.42 if is_tod else 0.56))
        # Upper sleeve
        ad.line([(ax, ay), (ax + s * 8, sleeve_end_y)], fill=shirt if s >= 0 else shirt_sh, width=aw + 8)
        # Rolled cuff
        ad.rounded_rectangle([ax + s * 8 - (aw // 2 + 6), sleeve_end_y - 10, ax + s * 8 + (aw // 2 + 6), sleeve_end_y + 10], radius=8, fill=shirt_hi, outline=line_col, width=3)
        # Forearm skin
        ad.line([(ax + s * 8, sleeve_end_y + 6), (end_x, end_y - 22)], fill=skin if s >= 0 else skin_sh, width=int(aw * 0.88))
        # Hand palm + thumb silhouette
        ad.ellipse([end_x - int(aw * 0.58), end_y - 32, end_x + int(aw * 0.58), end_y + 8], fill=skin, outline=line_col, width=3)
        ad.ellipse([end_x - s * int(aw * 0.52) - 8, end_y - 20, end_x - s * int(aw * 0.52) + 8, end_y - 2], fill=skin, outline=line_col, width=2)
        return al

    if _want("arm_left") and not is_side:
        base.alpha_composite(_draw_arm(-1))

    # --- Layer: torso ---
    if _want("torso"):
        tl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        td = ImageDraw.Draw(tl)
        # Hip waistband
        td.rounded_rectangle([cx - int(hw * (0.62 if is_side else 0.96)), hip_y - 18, cx + int(hw * (0.62 if is_side else 0.96)), hip_y + 34], radius=16, fill=pants, outline=line_col, width=3)
        # Torso shirt polygon
        top_w = torso_rx
        bot_w = int(hw * (0.62 if is_side else 0.98))
        td.polygon([
            (cx - top_w, sh_y + 8),
            (cx + top_w, sh_y + 8),
            (cx + bot_w, hip_y),
            (cx - bot_w, hip_y),
        ], fill=shirt, outline=line_col, width=3)
        # Soft shaded left fold + sunlit right rim
        td.polygon([
            (cx - top_w + 4, sh_y + 12),
            (cx - int(top_w * 0.25), sh_y + 12),
            (cx - int(bot_w * 0.30), hip_y - 4),
            (cx - bot_w + 4, hip_y - 4),
        ], fill=shirt_sh)
        td.line([(cx + top_w - 6, sh_y + 16), (cx + bot_w - 6, hip_y - 8)], fill=shirt_hi, width=5)

        if not is_back:
            if not is_tod:
                # Crisp collared casual shirt + button placket
                td.polygon([(cx - 34, sh_y + 4), (cx + x_shift * 0.5, sh_y + 44), (cx - 10, sh_y + 52)], fill=collar, outline=line_col, width=2)
                td.polygon([(cx + 34, sh_y + 4), (cx + x_shift * 0.5, sh_y + 44), (cx + 10, sh_y + 52)], fill=collar, outline=line_col, width=2)
                td.line([(cx + x_shift * 0.5, sh_y + 44), (cx + x_shift * 0.5, hip_y - 4)], fill=shirt_sh, width=4)
                for bi in range(4):
                    by = sh_y + 62 + bi * 34
                    td.ellipse([cx + x_shift * 0.5 - 5, by - 5, cx + x_shift * 0.5 + 5, by + 5], fill=collar, outline=line_col, width=2)
                # Chest pocket
                if not is_side:
                    td.rounded_rectangle([cx + 24, sh_y + 68, cx + 68, sh_y + 114], radius=6, fill=shirt_sh, outline=line_col, width=2)
                # Leather belt + brass buckle
                td.rectangle([cx - bot_w + 2, hip_y - 16, cx + bot_w - 2, hip_y + 6], fill=(72, 46, 30, 255), outline=line_col, width=2)
                td.rounded_rectangle([cx + x_shift * 0.5 - 14, hip_y - 18, cx + x_shift * 0.5 + 14, hip_y + 8], radius=4, fill=(212, 178, 96, 255), outline=line_col, width=2)
            else:
                # Cute toddler crew-neck collar + small embroidered star badge
                td.arc([cx - 32, sh_y - 8, cx + 32, sh_y + 26], start=0, end=180, fill=collar, width=10)
                if not is_side:
                    sx, sy = cx + 22, sh_y + 48
                    pts = []
                    for i in range(10):
                        ang = math.radians(i * 36 - 90)
                        rr = 14 if i % 2 == 0 else 6
                        pts.append((sx + math.cos(ang) * rr, sy + math.sin(ang) * rr))
                    td.polygon(pts, fill=(255, 240, 190, 255), outline=line_col, width=2)
        base.alpha_composite(tl)

    if _want("arm_right"):
        base.alpha_composite(_draw_arm(1))

    # --- Layer: neck & head ---
    if _want("head"):
        hl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        hd = ImageDraw.Draw(hl)
        # Neck
        hd.rounded_rectangle([cx - nw // 2, neck_top - 4, cx + nw // 2, sh_y + 18], radius=10, fill=skin_sh, outline=line_col, width=3)
        # Ears
        if not is_side:
            for s in (-1, 1):
                ex = cx + s * (hrx - 4)
                hd.ellipse([ex - 14, head_cy - 18, ex + 14, head_cy + 20], fill=skin, outline=line_col, width=3)
                hd.arc([ex - 8, head_cy - 8, ex + 8, head_cy + 10], start=210 if s < 0 else -30, end=130 if s < 0 else 130, fill=skin_sh, width=3)
        # Head silhouette (soft round toddler cheeks vs mature tapered jawline)
        hd.ellipse([cx - hrx, head_cy - hry, cx + hrx, head_cy + hry], fill=skin, outline=line_col, width=3)
        if not is_back:
            # Subtle cheek highlight / shadow modeling
            hd.arc([cx - hrx + 4, head_cy - hry + 4, cx + hrx - 4, head_cy + hry - 4], start=105, end=255, fill=skin_sh, width=8)
            hd.arc([cx - hrx + 6, head_cy - hry + 6, cx + hrx - 6, head_cy + hry - 6], start=295, end=65, fill=skin_hi, width=5)
            if is_side:
                # Side profile ear + nose bridge
                hd.ellipse([cx - 26, head_cy - 14, cx - 2, head_cy + 22], fill=skin, outline=line_col, width=3)
                hd.polygon([(cx + hrx - 10, head_cy - 10), (cx + hrx + 18, head_cy + 16), (cx + hrx - 4, head_cy + 22)], fill=skin, outline=line_col, width=3)
            # Subtle neat stubble shadow for 35-year-old father Arjun
            if not is_tod:
                st = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                std = ImageDraw.Draw(st)
                std.pieslice([cx - hrx + 8, head_cy + 10, cx + hrx - 8, head_cy + hry - 2], start=18, end=162, fill=(46, 36, 34, 48))
                hl.alpha_composite(st)
            # Soft rosy cheeks on toddler Aarav
            if is_tod and not is_side:
                ck = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                ckd = ImageDraw.Draw(ck)
                for s in (-1, 1):
                    ckx = cx + x_shift + s * 36
                    ckd.ellipse([ckx - 16, head_cy + 10, ckx + 16, head_cy + 28], fill=(238, 128, 118, 66))
                hl.alpha_composite(ck)
            # Nose (front / 3q)
            if not is_side:
                nx = cx + x_shift * 0.9
                ny = head_cy + (8 if is_tod else 14)
                hd.arc([nx - (9 if is_tod else 10), ny - 6, nx + (9 if is_tod else 10), ny + 10], start=15, end=165, fill=skin_sh, width=3)
        base.alpha_composite(hl)

    # --- Layer: hair ---
    if _want("hair"):
        hlr = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        hrd = ImageDraw.Draw(hlr)
        if is_back:
            hrd.ellipse([cx - hrx - 6, head_cy - hry - 10, cx + hrx + 6, head_cy + hry - 24], fill=hair, outline=line_col, width=3)
            hrd.arc([cx - hrx + 14, head_cy - hry + 14, cx + hrx - 14, head_cy + 10], start=200, end=340, fill=hair_hi, width=6)
        else:
            # Sculpted hair cap + soft textured locks / tuft
            hrd.pieslice([cx - hrx - 6, head_cy - hry - 14, cx + hrx + 6, head_cy + hry - 34], start=162, end=378, fill=hair, outline=line_col, width=3)
            if is_tod:
                # Cute soft wavy toddler side tuft
                hrd.polygon([(cx - 24, head_cy - hry + 4), (cx - 4, head_cy - hry - 28), (cx + 18, head_cy - hry + 2)], fill=hair, outline=line_col, width=3)
                hrd.polygon([(cx + 12, head_cy - hry + 4), (cx + 32, head_cy - hry - 18), (cx + 46, head_cy - hry + 12)], fill=hair, outline=line_col, width=3)
            else:
                # Classic Indian dad swept hair volume
                hrd.polygon([(cx - hrx + 4, head_cy - hry + 26), (cx - 18, head_cy - hry - 22), (cx + 32, head_cy - hry - 14), (cx + hrx + 2, head_cy - hry + 26)], fill=hair, outline=line_col, width=3)
            hrd.arc([cx - hrx + 18, head_cy - hry + 8, cx + hrx - 18, head_cy - 10], start=208, end=330, fill=hair_hi, width=6)
        base.alpha_composite(hlr)

    # --- Layer: eyes & eyebrows ---
    if not is_back and (_want("eyes_open") or _want("eyes_closed")):
        el = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ed = ImageDraw.Draw(el)
        ey = head_cy + (2 if is_tod else -2)
        ex_offsets = [36] if is_side else [-26, 26]
        ew = 14 if is_tod else 13
        eh = 17 if is_tod else 13
        if expression == "surprised":
            eh = int(eh * 1.25)
        elif expression in ("happy", "smiling"):
            eh = int(eh * 0.90)
        closed = layers_only == "eyes_closed" or expression == "crying"
        for ox in ex_offsets:
            ec = cx + x_shift + ox
            if closed:
                ed.arc([ec - ew, ey - 4, ec + ew, ey + 12], start=10, end=170, fill=line_col, width=4)
                if expression == "crying":
                    # Gentle tear drop
                    ed.ellipse([ec + 8, ey + 12, ec + 16, ey + 28], fill=(128, 200, 255, 220))
            else:
                ed.ellipse([ec - ew, ey - eh, ec + ew, ey + eh], fill=(250, 250, 252, 255), outline=line_col, width=3)
                ir = 8 if is_tod else 7
                ed.ellipse([ec - ir + (3 if is_side else 0), ey - ir, ec + ir + (3 if is_side else 0), ey + ir], fill=iris)
                ed.ellipse([ec - 4 + (3 if is_side else 0), ey - 4, ec + 4 + (3 if is_side else 0), ey + 4], fill=(14, 12, 14, 255))
                ed.ellipse([ec - 5 + (3 if is_side else 0), ey - 6, ec, ey - 1], fill=(255, 255, 255, 255))
                ed.arc([ec - ew - 1, ey - eh - 1, ec + ew + 1, ey + 6], start=185, end=355, fill=line_col, width=4)
            # Eyebrows by expression
            if layers_only != "eyes_closed":
                by = ey - eh - 10
                tilt = 0
                if expression in ("worried", "crying"):
                    tilt = -7 if ox < 0 else 7
                elif expression == "surprised":
                    by -= 8
                elif expression in ("happy", "smiling"):
                    by -= 3
                ed.line([(ec - ew - 2, by + tilt), (ec + ew + 2, by - tilt)], fill=hair, width=6 if not is_tod else 4)
        base.alpha_composite(el)

    # --- Layer: mouth / viseme ---
    if not is_back and (_want("mouth_rest") or _want("mouth_open")):
        ml = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        md = ImageDraw.Draw(ml)
        mx = cx + (hrx - 16 if is_side else x_shift)
        my = head_cy + (38 if is_tod else 42)
        v = viseme or ("open" if layers_only == "mouth_open" else expression)
        if v in ("A", "open", "speaking", "surprised"):
            rw = 16 if v == "surprised" else 20
            rh = 18 if v == "surprised" else 14
            md.ellipse([mx - rw, my - rh, mx + rw, my + rh], fill=(128, 42, 46, 255), outline=line_col, width=3)
            md.pieslice([mx - rw + 4, my - rh + 2, mx + rw - 4, my + 2], start=180, end=360, fill=(248, 244, 240, 240))
        elif v == "E":
            md.rounded_rectangle([mx - 22, my - 8, mx + 22, my + 8], radius=8, fill=(248, 244, 240, 255), outline=line_col, width=3)
        elif v == "I":
            md.rounded_rectangle([mx - 20, my - 5, mx + 20, my + 5], radius=5, fill=(248, 244, 240, 255), outline=line_col, width=3)
        elif v in ("O", "U"):
            rr = 14 if v == "O" else 9
            md.ellipse([mx - rr, my - rr, mx + rr, my + rr], fill=(116, 38, 42, 255), outline=line_col, width=3)
        elif v == "F/V":
            md.rounded_rectangle([mx - 16, my - 5, mx + 16, my + 6], radius=4, fill=(248, 244, 240, 255), outline=line_col, width=3)
            md.line([(mx - 16, my + 2), (mx + 16, my + 2)], fill=(158, 72, 68, 255), width=4)
        elif v in ("M/B/P", "neutral", "rest"):
            md.arc([mx - 18, my - 10, mx + 18, my + 8], start=20, end=160, fill=line_col, width=4)
        elif v in ("happy", "smiling"):
            md.pieslice([mx - 22, my - 12, mx + 22, my + 16], start=0, end=180, fill=(138, 48, 52, 255), outline=line_col, width=3)
            md.pieslice([mx - 16, my - 10, mx + 16, my + 4], start=0, end=180, fill=(248, 244, 240, 255))
        elif v in ("crying", "worried"):
            md.arc([mx - 18, my, mx + 18, my + 22], start=195, end=345, fill=line_col, width=4)
        else:
            md.arc([mx - 16, my - 8, mx + 16, my + 8], start=20, end=160, fill=line_col, width=4)
        base.alpha_composite(ml)

    if not transparent and not layers_only:
        d = ImageDraw.Draw(base)
        lbl = f"{spec['display_name']}  ·  2D Cartoon  ·  {view.replace('_', ' ').title()}"
        if expression != "neutral":
            lbl += f" ({expression})"
        d.text((w // 2, h - 38), lbl, font=_load_font(20, bold=True), fill=(236, 242, 252, 225), anchor="mm")
    return base


def build_2d_character_pack(char_id: str) -> dict[str, Any]:
    """Generate complete 2D Cartoon character pack: 7 views, expression sheet, viseme sheet, layers & rig JSON."""
    from PIL import Image, ImageDraw

    spec = CHARACTER_SPECS[char_id]
    out_dir = character_library_root() / char_id / "cartoon_2d"
    layers_dir = out_dir / "layers"
    out_dir.mkdir(parents=True, exist_ok=True)
    layers_dir.mkdir(parents=True, exist_ok=True)

    # Core required views
    files: dict[str, str] = {}
    for view in ("front", "side", "back", "three_quarter"):
        img = _draw_2d_character_canvas(spec, view=view, expression="smiling" if view == "front" else "neutral")
        p = out_dir / f"{view}.png"
        img.save(p, "PNG")
        files[view] = str(p)

    # Full-body preview copy
    fb_path = out_dir / "full_body.png"
    _draw_2d_character_canvas(spec, view="three_quarter", expression="smiling").save(fb_path, "PNG")
    files["full_body"] = str(fb_path)

    # Facial close-up (cropped tight around head + shoulders)
    front_full = _draw_2d_character_canvas(spec, view="front", expression="smiling", w=900, h=1200)
    pr = spec["proportions_2d"]
    crop_box = (240, 120 if not pr["is_toddler"] else 180, 660, 560 if not pr["is_toddler"] else 620)
    closeup = front_full.crop(crop_box).resize((720, 720), Image.BILINEAR)
    cu_d = ImageDraw.Draw(closeup)
    cu_d.text((360, 686), f"{spec['name']} — Facial Close-Up (2D)", font=_load_font(22, bold=True), fill=(242, 246, 255, 235), anchor="mm")
    cu_path = out_dir / "face_closeup.png"
    closeup.save(cu_path, "PNG")
    files["face_closeup"] = str(cu_path)

    # Expression sheet (6 labeled expressions in 3x2 grid)
    exprs = ["neutral", "smiling", "speaking", "worried", "surprised", "crying"]
    sheet = Image.new("RGBA", (1500, 1020), (24, 30, 44, 255))
    sd = ImageDraw.Draw(sheet)
    sd.text((750, 34), f"{spec['display_name']} — 2D Facial Expression Sheet", font=_load_font(28, bold=True), fill=(245, 248, 255, 255), anchor="mm")
    for idx, ex in enumerate(exprs):
        col, row = idx % 3, idx // 3
        im = _draw_2d_character_canvas(spec, view="front", expression=ex, w=800, h=1080)
        head_crop = im.crop((220, 120 if not pr["is_toddler"] else 190, 580, 500 if not pr["is_toddler"] else 560)).resize((440, 410), Image.BILINEAR)
        px = 45 + col * 485
        py = 78 + row * 462
        sheet.paste(head_crop, (px, py))
        sd.rounded_rectangle([px, py, px + 440, py + 410], radius=12, outline=(120, 165, 220, 180), width=2)
        sd.text((px + 220, py + 430), ex.upper(), font=_load_font(20, bold=True), fill=(255, 220, 140, 255), anchor="mm")
    es_path = out_dir / "expression_sheet.png"
    sheet.save(es_path, "PNG")
    files["expression_sheet"] = str(es_path)

    # Lip-sync mouth viseme sheet (8 standard visemes: 4x2 grid)
    visemes = ["rest", "A", "E", "I", "O", "U", "M/B/P", "F/V"]
    vs = Image.new("RGBA", (1400, 760), (22, 28, 40, 255))
    vd = ImageDraw.Draw(vs)
    vd.text((700, 34), f"{spec['display_name']} — Lip-Sync Mouth Viseme Sheet", font=_load_font(26, bold=True), fill=(245, 248, 255, 255), anchor="mm")
    for idx, vis in enumerate(visemes):
        col, row = idx % 4, idx // 4
        im = _draw_2d_character_canvas(spec, view="front", expression="neutral", viseme=vis, w=800, h=1080)
        mcrop = im.crop((290, 290 if not pr["is_toddler"] else 340, 510, 460 if not pr["is_toddler"] else 510)).resize((300, 250), Image.BILINEAR)
        px = 45 + col * 332
        py = 88 + row * 320
        vs.paste(mcrop, (px, py))
        vd.rounded_rectangle([px, py, px + 300, py + 250], radius=12, outline=(120, 165, 220, 180), width=2)
        vd.text((px + 150, py + 278), f"VISEME: {vis}", font=_load_font(20, bold=True), fill=(165, 232, 188, 255), anchor="mm")
    vs_path = out_dir / "mouth_viseme_sheet.png"
    vs.save(vs_path, "PNG")
    files["mouth_viseme_sheet"] = str(vs_path)

    # Separate transparent animation layers
    layer_names = ["head", "hair", "torso", "arm_left", "arm_right", "leg_left", "leg_right", "eyes_open", "eyes_closed", "mouth_rest", "mouth_open"]
    layer_files: dict[str, str] = {}
    for ln in layer_names:
        lim = _draw_2d_character_canvas(spec, view="front", transparent=True, layers_only=ln)
        lp = layers_dir / f"{ln}.png"
        lim.save(lp, "PNG")
        layer_files[ln] = str(lp)

    rig_meta = {
        "char_id": char_id,
        "format": "cartoon_2d",
        "license": "original_caif_artwork",
        "commercial_safe": True,
        "z_order": ["leg_left", "leg_right", "arm_left", "torso", "arm_right", "head", "hair", "eyes_open", "mouth_rest"],
        "layer_files": layer_files,
        "expressions_supported": exprs,
        "visemes_supported": visemes,
        "compatible_actions": ["walk", "run", "sit", "stand", "talk", "smile", "cry", "hug", "hold_hands", "interact", "lip_sync"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    rig_path = out_dir / f"{char_id}_2d_rig.json"
    rig_path.write_text(json.dumps(rig_meta, indent=2), encoding="utf-8")

    return {"ok": True, "format": "cartoon_2d", "files": files, "layers_count": len(layer_files), "rig_json": str(rig_path)}


def register_character_library_in_db(db: Session, workspace_id: str, char_id: str, manifest: dict[str, Any]) -> CharacterProfile:
    """Upsert permanent reusable character into existing SQLite `CharacterProfile` table."""
    spec = CHARACTER_SPECS[char_id]
    chash = hashlib.sha256(json.dumps({"id": char_id, "age": spec["age_years"], "clothes": spec["clothing"]}, sort_keys=True).encode()).hexdigest()[:16]
    row = db.query(CharacterProfile).filter(CharacterProfile.workspace_id == workspace_id, CharacterProfile.name == spec["display_name"]).first()
    style_spec = {
        "char_id": char_id,
        "age_years": spec["age_years"],
        "ethnicity": spec["ethnicity"],
        "hair": spec["hair"],
        "clothing": spec["clothing"],
        "library_manifest": str(character_library_root() / char_id / "manifest.json"),
        "formats_available": list((manifest.get("formats") or {}).keys()),
    }
    if row:
        row.archetype = spec["archetype"]
        row.style_spec = style_spec
        row.voice_profile = spec["voice_profile"]
        row.consistency_hash = chash
    else:
        row = CharacterProfile(
            workspace_id=workspace_id,
            name=spec["display_name"],
            archetype=spec["archetype"],
            style_spec=style_spec,
            voice_profile=spec["voice_profile"],
            consistency_hash=chash,
        )
        db.add(row)
    db.commit()
    db.refresh(row)
    return row


def list_library_characters() -> list[dict[str, Any]]:
    root = character_library_root()
    out: list[dict[str, Any]] = []
    for mp in sorted(root.glob("*/manifest.json")):
        try:
            out.append(json.loads(mp.read_text(encoding="utf-8")))
        except Exception:
            continue
    return out


# ---------------------------------------------------------------------------
# SHARED POSTURE, WALK, GRIP & CONSISTENCY RULES + QUANTITATIVE QA VALIDATOR
# (Reused by Blender renderers, cloud_video prompt packs, and pytest QA.)
# ---------------------------------------------------------------------------

CHARACTER_POSTURE_RULES: dict[str, dict[str, float]] = {
    "stand": {
        "max_knee_bend_deg": 8.0,
        "max_spine_lean_deg": 6.0,
        "max_vertical_bounce_m": 0.015,
        "max_foot_z_abs_m": 0.030,
        "max_hand_to_prop_m": 0.065,
    },
    "walk": {
        # Balanced upright walking gait — forbids crouched/bent-knee exaggerated walk!
        "max_knee_bend_deg": 12.0,
        "max_spine_lean_deg": 6.0,
        "max_vertical_bounce_m": 0.018,
        "max_foot_z_abs_m": 0.045,
        "max_hand_to_prop_m": 0.065,
    },
    "hold_object": {
        "max_knee_bend_deg": 8.0,
        "max_spine_lean_deg": 6.0,
        "max_vertical_bounce_m": 0.015,
        "max_foot_z_abs_m": 0.030,
        "max_hand_to_prop_m": 0.065,
    },
    "use_tool": {
        "max_knee_bend_deg": 8.0,
        "max_spine_lean_deg": 8.0,
        "max_vertical_bounce_m": 0.015,
        "max_foot_z_abs_m": 0.030,
        "max_hand_to_prop_m": 0.065,
    },
}


def build_animation_prompt_block(
    char_ids: list[str],
    action: str = "stand",
    prop_name: str = "",
    framing: str = "full_body",
) -> dict[str, str]:
    """Generate shared structured posture, gait, grip & identity prompt instructions.

    NOTE: Prompts reduce defects in AI video models but NEVER guarantee perfection
    by themselves — pair every generated clip with frame/telemetry QA inspection.
    """
    act = (action or "stand").lower()
    char_notes = []
    for cid in char_ids:
        key = "rish_father" if cid.lower() in ("rish", "rig", "rish_father", "father") else (
            "ved_son" if cid.lower() in ("ved", "ved_son", "son") else cid
        )
        spec = CHARACTER_SPECS.get(key)
        if spec:
            char_notes.append(
                f"{spec['display_name']} ({spec['height_m']}m tall, {spec['hair']}, {spec['clothing']})"
            )
    identity_lock = (
        "Preserve exact original character designs, heights (Rish 1.76m, Ved 0.88m), faces, hairstyles, "
        "and outfits across every frame using existing character reference images: "
        + "; ".join(char_notes)
    ) if char_notes else "Preserve exact original character reference identity, heights, and outfits."

    if act == "walk":
        motion_lock = (
            "Smooth balanced upright walking gait with straight spine, level shoulders, natural arm swing close "
            "to torso, calm minimal straight-leg stride without crouched or bent-knee walking, feet meeting ground naturally."
        )
    elif act in ("sit", "sitting"):
        motion_lock = "Seated naturally upright with hips supported, knees ~90 degrees, feet grounded flat on floor."
    else:
        motion_lock = (
            "Standing completely upright with straight legs, aligned knees, straight spine, level relaxed shoulders, "
            "balanced body weight, both feet planted flat on ground, zero bouncing, zero crouching or squatting."
        )

    grip_lock = (
        f"Hands visibly wrap and firmly grip the {prop_name} with natural curved fingers and thumb; "
        f"zero floating, zero gap, zero hand clipping through the {prop_name}."
    ) if prop_name else "Hands relaxed naturally at sides with slight gentle finger curvature."

    frame_lock = (
        "Full-body wide framing showing head to shoes clearly so posture, legs, and grounded feet remain fully visible."
        if framing == "full_body" else "Medium framing preserving upper body posture and visible hand grip."
    )

    negative = (
        "bent knees while standing, squatting, crouching, hunched spine, leaning awkwardly, unbalanced walk, "
        "wobbly gait, exaggerated knee bend walking, bouncing while standing, floating props, detached objects, "
        "objects passing through hands, wrong finger placement, sliding feet, hovering feet, changing proportions, "
        "inconsistent height, wrong outfit, deformed face, extra fingers"
    )
    return {
        "positive": f"{identity_lock}. {motion_lock} {grip_lock} {frame_lock}",
        "negative": negative,
        "qa_note": "Prompt guidance only — verify actual frames with evaluate_pose_telemetry() / visual inspection.",
    }


def evaluate_pose_telemetry(
    samples: list[dict[str, float]],
    action: str = "stand",
    require_prop: bool = False,
) -> dict[str, Any]:
    """Validate sampled frame telemetry against biomechanics posture, gait & grip thresholds."""
    rules = CHARACTER_POSTURE_RULES.get(action, CHARACTER_POSTURE_RULES["stand"])
    if not samples:
        return {"passed": False, "action": action, "defects": ["No frame telemetry samples provided."], "metrics": {}}

    knee_vals = [float(s.get("knee_bend_deg", 0.0)) for s in samples]
    spine_vals = [abs(float(s.get("spine_lean_deg", 0.0))) for s in samples]
    hip_z_vals = [float(s.get("hip_z_m", 0.0)) for s in samples]
    foot_z_vals = [float(s.get("min_foot_z_m", 0.0)) for s in samples]
    prop_vals = [float(s.get("hand_to_prop_m", 0.0)) for s in samples if "hand_to_prop_m" in s]
    heights = [float(s.get("height_m", 0.0)) for s in samples if float(s.get("height_m", 0.0)) > 0.0]

    max_knee = max(knee_vals)
    max_spine = max(spine_vals)
    bounce = max(hip_z_vals) - min(hip_z_vals)
    max_foot_err = max(abs(z) for z in foot_z_vals)
    max_prop_dist = max(prop_vals) if prop_vals else 0.0
    height_drift = (max(heights) - min(heights)) if len(heights) >= 2 else 0.0

    defects: list[str] = []
    if max_knee > rules["max_knee_bend_deg"]:
        defects.append(f"Knee bend {max_knee:.1f} deg exceeds limit {rules['max_knee_bend_deg']:.1f} deg for '{action}'.")
    if max_spine > rules["max_spine_lean_deg"]:
        defects.append(f"Spine lean {max_spine:.1f} deg exceeds limit {rules['max_spine_lean_deg']:.1f} deg.")
    if bounce > rules["max_vertical_bounce_m"]:
        defects.append(f"Vertical bounce {bounce:.4f} m exceeds limit {rules['max_vertical_bounce_m']:.4f} m.")
    if max_foot_err > rules["max_foot_z_abs_m"]:
        defects.append(f"Foot grounding error {max_foot_err:.4f} m exceeds limit {rules['max_foot_z_abs_m']:.4f} m.")
    if require_prop:
        if not prop_vals:
            defects.append("Missing hand_to_prop_m telemetry for held-object validation.")
        elif max_prop_dist > rules["max_hand_to_prop_m"]:
            defects.append(f"Hand-to-prop gap {max_prop_dist:.4f} m exceeds grip limit {rules['max_hand_to_prop_m']:.4f} m.")
    if height_drift > 0.03:
        defects.append(f"Character height drifted {height_drift:.4f} m across frames.")

    return {
        "passed": len(defects) == 0,
        "action": action,
        "metrics": {
            "max_knee_bend_deg": round(max_knee, 2),
            "max_spine_lean_deg": round(max_spine, 2),
            "vertical_bounce_m": round(bounce, 4),
            "max_foot_ground_err_m": round(max_foot_err, 4),
            "max_hand_to_prop_m": round(max_prop_dist, 4) if prop_vals else None,
            "height_drift_m": round(height_drift, 4),
        },
        "defects": defects,
    }

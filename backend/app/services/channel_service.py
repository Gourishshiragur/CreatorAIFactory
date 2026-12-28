from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.catalog import THREE_CHANNELS
from app.config import get_settings
from app.database.models import Channel


def _hex(hx: str, default: tuple[int, int, int] = (56, 189, 248)) -> tuple[int, int, int]:
    s = (hx or "").lstrip("#")
    if len(s) == 6:
        try:
            return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
        except ValueError:
            pass
    return default


def generate_channel_branding_assets(channel: Channel) -> dict[str, str]:
    """Generate original branded Logo (512x512), Banner (1280x720), and Watermark (256x256) PNGs."""
    from PIL import Image, ImageDraw, ImageFont

    out_dir = get_settings().media_dir / "images" / "branding" / channel.channel_key
    out_dir.mkdir(parents=True, exist_ok=True)
    cols = [_hex(c) for c in (channel.brand_colors or ["#0B1220", "#38BDF8", "#34D399", "#F59E0B"])]
    bg, c1, c2 = cols[0], cols[1], cols[2] if len(cols) > 2 else cols[1]
    c3 = cols[3] if len(cols) > 3 else (251, 191, 36)

    def _font(sz: int, bold: bool = True):
        for p in ([r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"] if bold else [r"C:\Windows\Fonts\segoeui.ttf"]):
            if Path(p).exists():
                try:
                    return ImageFont.truetype(p, sz)
                except Exception:
                    continue
        return ImageFont.load_default()

    # 1. Logo (512x512)
    logo_path = out_dir / "logo.png"
    logo = Image.new("RGB", (512, 512), bg)
    ld = ImageDraw.Draw(logo)
    ld.ellipse([36, 36, 476, 476], outline=c1, width=18)
    ld.ellipse([86, 86, 426, 426], fill=c1)
    ld.ellipse([116, 116, 396, 396], fill=bg)
    initials = "".join(w[0].upper() for w in channel.name.split()[:2]) or "CA"
    ld.text((170, 178), initials, fill=c3, font=_font(132, True))
    ld.rounded_rectangle([140, 340, 372, 386], radius=16, fill=c2)
    ld.text((176, 349), f"CH {channel.slot_number} • CAIF", fill=bg, font=_font(24, True))
    logo.save(logo_path, "PNG")

    # 2. Banner (1280x720 scaled YouTube channel banner preview)
    banner_path = out_dir / "banner.png"
    banner = Image.new("RGB", (1280, 720), bg)
    bd = ImageDraw.Draw(banner)
    for y in range(720):
        u = y / 719.0
        col = (int(bg[0] * (1 - u * 0.3) + c1[0] * u * 0.25), int(bg[1] * (1 - u * 0.3) + c1[1] * u * 0.25), int(bg[2] * (1 - u * 0.3) + c1[2] * u * 0.25))
        bd.line([(0, y), (1280, y)], fill=col)
    bd.ellipse([920, -140, 1460, 400], outline=c2, width=12)
    bd.ellipse([980, 380, 1340, 740], fill=(c1[0] // 2, c1[1] // 2, c1[2] // 2))
    bd.rounded_rectangle([84, 190, 310, 236], radius=16, fill=c1)
    bd.text((112, 199), f"CHANNEL {channel.slot_number}", fill=bg, font=_font(24, True))
    bd.text((84, 258), channel.name, fill=(248, 250, 252), font=_font(76, True))
    bd.text((84, 368), channel.tagline[:76], fill=c3, font=_font(28, False))
    bd.rounded_rectangle([84, 444, 1080, 452], radius=4, fill=c2)
    bd.text((84, 474), "Original Content • Creator AI Factory", fill=(203, 213, 225), font=_font(22, False))
    banner.save(banner_path, "PNG")

    # 3. Watermark (256x256 RGBA)
    wm_path = out_dir / "watermark.png"
    wm = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wm)
    wd.rounded_rectangle([24, 24, 232, 232], radius=44, fill=(*c1, 215), outline=(*c3, 255), width=8)
    wd.text((64, 72), initials, fill=(*bg, 255), font=_font(88, True))
    wm.save(wm_path, "PNG")

    return {"logo_path": str(logo_path), "banner_path": str(banner_path), "watermark_path": str(wm_path)}


PLAYLIST_NAMES = {
    "tech_data_eng": "Technology & Data Engineering",
    "stories_entertainment": "Stories & Entertainment",
    "kids_songs_music": "Kids, Songs & Music",
}


def seed_three_channels(db: Session, workspace_id: str) -> list[Channel]:
    """Ensure the 3 organized playlist sections / future channel slots exist."""
    result: list[Channel] = []
    for ch_def in THREE_CHANNELS:
        ch = db.query(Channel).filter(Channel.channel_key == ch_def["channel_key"]).first()
        pname = PLAYLIST_NAMES.get(ch_def["channel_key"], ch_def["name"])
        if not ch:
            ch = Channel(
                workspace_id=workspace_id,
                channel_key=ch_def["channel_key"],
                slot_number=ch_def["slot_number"],
                name=ch_def["name"],
                name_suggestions=ch_def["name_suggestions"],
                tagline=ch_def["tagline"],
                description=ch_def["description"],
                about_section=ch_def["about_section"],
                brand_colors=ch_def["brand_colors"],
                typography=ch_def["typography"],
                seo_keywords=ch_def["seo_keywords"],
                made_for_kids_default=ch_def["made_for_kids_default"],
                daily_publish_target=1,
                auto_publish_enabled=False,
                playlist_name=pname,
                is_playlist_section=True,
                setup_completed=False,
            )
            db.add(ch)
            db.commit()
            db.refresh(ch)
        elif not ch.playlist_name:
            ch.playlist_name = pname
            ch.is_playlist_section = True
            db.commit()
        if not ch.logo_path or not Path(ch.logo_path).exists():
            paths = generate_channel_branding_assets(ch)
            ch.logo_path = paths["logo_path"]
            ch.banner_path = paths["banner_path"]
            ch.watermark_path = paths["watermark_path"]
            db.commit()
            db.refresh(ch)
        result.append(ch)
    return result


def build_setup_checklist(channel: Channel) -> list[dict[str, Any]]:
    return [
        {"step": "1. Connect Existing YouTube Channel (Google OAuth 2.0)", "done": bool(channel.connected_account_id), "note": "CAIF inspects your existing channel, stats & playlists — no need to create 3 new channels."},
        {"step": f"2. Organize Playlist Section: '{channel.playlist_name or channel.name}'", "done": bool(channel.playlist_id_ext), "note": "Auto-assigned for uploads in this category; separate channel ready later if analytics warrant."},
        {"step": "3. Apply Section Branding & SEO Metadata", "done": bool(channel.logo_path and Path(channel.logo_path).exists()), "note": f"{len(channel.seo_keywords)} keywords & PNG artwork ready"},
        {"step": "4. Autonomous Production & Private Test Uploads", "done": False, "note": "Routine production runs autonomously; initial uploads default to private."},
        {"step": "5. Explicitly Authorize Autonomous Public Publishing (Optional)", "done": bool(channel.auto_publish_enabled), "note": "Only enabled after you explicitly opt in inside Channel Manager / Settings."},
    ]

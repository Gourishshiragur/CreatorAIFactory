"""Organize & verify ALL Character Factory assets strictly inside D:\\projects\\CreatorAIFactory\\."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

REPO = Path(r"D:\projects\CreatorAIFactory")
SRC_LIB = REPO / "storage" / "character_library"
DST_MEDIA = REPO / "media" / "characters"
DST_PREV = REPO / "media" / "character_previews"
DST_DL = REPO / "storage" / "character_downloads"
DST_TMP = REPO / "storage" / "tmp"

for d in (DST_MEDIA, DST_PREV, DST_DL, DST_TMP):
    d.mkdir(parents=True, exist_ok=True)

# Move downloaded CC0 zips strictly into storage/character_downloads/
old_zips = REPO / "storage" / "character_assets_cc0" / "_zips"
if old_zips.is_dir():
    for z in old_zips.glob("*.zip"):
        dest = DST_DL / z.name
        if not dest.exists():
            shutil.move(str(z), str(dest))
    try:
        old_zips.rmdir()
    except OSError:
        pass

# Mirror exact required layout: media/characters/{father|son}/{stylized_3d|clay_3d|2d|realistic_3d}
char_map = {"father_arjun_35": "father", "son_aarav_02": "son"}
style_map = {
    "stylised_3d": "stylized_3d",
    "clay_3d": "clay_3d",
    "cartoon_2d": "2d",
    "realistic_3d": "realistic_3d",
}

summary = {}
for cid, short_name in char_map.items():
    summary[short_name] = {}
    for src_st, dst_st in style_map.items():
        sdir = SRC_LIB / cid / src_st
        ddir = DST_MEDIA / short_name / dst_st
        ddir.mkdir(parents=True, exist_ok=True)
        if not sdir.is_dir():
            summary[short_name][dst_st] = {"exists": False}
            continue
        copied = 0
        # Copy permanent .blend, .glb, build_meta.json, layers & renders (skip temp _*)
        for item in sdir.glob("*"):
            if item.is_file() and not item.name.startswith("_"):
                shutil.copy2(item, ddir / item.name)
                copied += 1
        rsrc = sdir / "renders"
        if rsrc.is_dir():
            rdst = ddir / "renders"
            rdst.mkdir(exist_ok=True)
            for item in rsrc.glob("*"):
                if item.is_file() and not item.name.startswith("_"):
                    shutil.copy2(item, rdst / item.name)
                    copied += 1
                    # Copy key previews into media/character_previews/
                    if item.name in ("front.png", "three_quarter.png", "expression_sheet.png", "mouth_viseme_sheet.png", "turntable.mp4"):
                        shutil.copy2(item, DST_PREV / f"{short_name}_{dst_st}_{item.name}")
        lsrc = sdir / "layers"
        if lsrc.is_dir():
            ldst = ddir / "layers"
            ldst.mkdir(exist_ok=True)
            for item in lsrc.glob("*.png"):
                shutil.copy2(item, ldst / item.name)
                copied += 1
        bm = ddir / "build_meta.json"
        meta = json.loads(bm.read_text(encoding="utf-8")) if bm.is_file() else {}
        summary[short_name][dst_st] = {
            "exists": True,
            "files_copied": copied,
            "bones": meta.get("rig_bones", 0),
            "verts": meta.get("vertex_count_body", 0),
            "expr_keys": len(meta.get("facial_shapekeys", [])),
            "has_blend": (ddir / f"{cid}_{src_st}.blend").is_file(),
            "has_glb": (ddir / f"{cid}_{src_st}.glb").is_file(),
            "has_turntable": (ddir / "renders" / "turntable.mp4").is_file(),
        }

dl_sizes = {z.name: round(z.stat().st_size / (1024 * 1024), 1) for z in DST_DL.glob("*.zip")}
d_free = round(shutil.disk_usage("D:\\").free / (1024 ** 3), 2)
print(json.dumps({
    "ok": True,
    "media_characters_root": str(DST_MEDIA),
    "previews_root": str(DST_PREV),
    "downloads_root": str(DST_DL),
    "downloads_mb": dl_sizes,
    "d_free_gb_after": d_free,
    "summary": summary,
}, indent=2))

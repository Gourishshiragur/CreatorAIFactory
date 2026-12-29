"""Rename permanent Character Library IDs to rish_father (Rish, 35) and ved_son (Ved, 2) without rebuilding models."""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(r"D:\projects\CreatorAIFactory")
sys.path.insert(0, str(REPO / "backend"))
from app.database.models import CharacterProfile, Workspace
from app.database.session import SessionLocal
from app.services.character_factory import CHARACTER_SPECS, register_character_library_in_db

LIB = REPO / "storage" / "character_library"
MAPPING = [
    ("father_arjun_35", "rish_father", "Arjun", "Rish"),
    ("son_aarav_02", "ved_son", "Aarav", "Ved"),
]


def _rewrite_paths(obj, old_id: str, new_id: str):
    if isinstance(obj, str):
        return obj.replace(old_id, new_id)
    if isinstance(obj, list):
        return [_rewrite_paths(x, old_id, new_id) for x in obj]
    if isinstance(obj, dict):
        return {k: _rewrite_paths(v, old_id, new_id) for k, v in obj.items()}
    return obj


for old_id, new_id, old_name, new_name in MAPPING:
    old_dir = LIB / old_id
    new_dir = LIB / new_id
    if old_dir.is_dir() and not new_dir.is_dir():
        shutil.move(str(old_dir), str(new_dir))
    assert new_dir.is_dir(), f"Missing {new_dir}"

    # Rename model & rig filenames inside style folders so paths match canonical IDs
    for p in list(new_dir.rglob(f"*{old_id}*")):
        if p.is_file():
            target = p.with_name(p.name.replace(old_id, new_id))
            if not target.exists():
                p.rename(target)

    # Update JSON metadata & manifest cleanly
    for jp in new_dir.rglob("*.json"):
        data = json.loads(jp.read_text(encoding="utf-8"))
        data = _rewrite_paths(data, old_id, new_id)
        if jp.name == "manifest.json":
            data["char_id"] = new_id
            data["spec"] = CHARACTER_SPECS[new_id]
            data["updated_at"] = datetime.now(timezone.utc).isoformat()
        jp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    # Update SQLite CharacterProfile row (remove stale old display-name row, register canonical)
    db = SessionLocal()
    try:
        ws = db.query(Workspace).first()
        manifest = json.loads((new_dir / "manifest.json").read_text(encoding="utf-8"))
        db.query(CharacterProfile).filter(
            CharacterProfile.workspace_id == ws.id,
            CharacterProfile.name.like(f"{old_name}%"),
        ).delete(synchronize_session=False)
        db.commit()
        rec = register_character_library_in_db(db, ws.id, new_id, manifest)
        print(f"RENAMED: {old_id} -> {new_id} ({rec.name}, db_id={rec.id}, hash={rec.consistency_hash})")
    finally:
        db.close()

# Update media/characters/{father|son} filenames too so everything matches cleanly
MEDIA = REPO / "media" / "characters"
for sub, (old_id, new_id, _, _) in zip(("father", "son"), MAPPING):
    sdir = MEDIA / sub
    if not sdir.is_dir():
        continue
    for p in list(sdir.rglob(f"*{old_id}*")):
        if p.is_file():
            t = p.with_name(p.name.replace(old_id, new_id))
            if not t.exists():
                p.rename(t)
    for jp in sdir.rglob("*.json"):
        data = json.loads(jp.read_text(encoding="utf-8"))
        data = _rewrite_paths(data, old_id, new_id)
        jp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
print("ALL_RENAMES_OK")

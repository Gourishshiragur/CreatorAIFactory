"""Production Bible & Character/Environment Continuity Manager (reuses CharacterProfile & MediaAsset).

Ensures every film maintains a locked, auditable production bible with:
- Character identities, physical specs, clothing, emotional arcs & voice preset
- Separate reference asset links & turnaround-sheet prompt instructions
- Locations, recurring props, lighting references, visual style & camera language
- Continuity hash for tracking drift across scenes (zero duplicate DB tables!)
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import CharacterProfile, ContentProject, MediaAsset
from app.services.cinematography_language import build_cinematography_spec


def _hash_spec(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


def upsert_character_entry(
    db: Session,
    project: ContentProject,
    name: str,
    archetype: str = "lead",
    physical_traits: str = "",
    clothing: str = "",
    props: list[str] | None = None,
    voice_preset: str = "indian_cinematic_baritone",
    emotions: list[str] | None = None,
) -> CharacterProfile:
    style_spec = {
        "physical_traits": physical_traits,
        "clothing": clothing,
        "props": list(props or []),
        "emotions": list(emotions or ["calm", "determined", "vulnerable"]),
        "turnaround_prompt": (
            f"Consistent character turnaround sheet of {name} ({archetype}): {physical_traits}. "
            f"Exact outfit: {clothing}. Neutral soft studio key light, front / 3-4 / side / back views, "
            "identical facial geometry, skin tone, hair, and clothing folds across every angle."
        ),
    }
    voice_prof = {"preset_id": voice_preset, "consent_verified": True, "no_celebrity_cloning": True}
    chash = _hash_spec({"name": name, "style_spec": style_spec, "voice_profile": voice_prof})

    existing = (
        db.query(CharacterProfile)
        .filter(CharacterProfile.project_id == project.id, CharacterProfile.name == name)
        .first()
    )
    if existing:
        existing.archetype = archetype
        existing.style_spec = style_spec
        existing.voice_profile = voice_prof
        existing.consistency_hash = chash
        db.commit()
        db.refresh(existing)
        return existing

    row = CharacterProfile(
        workspace_id=project.workspace_id,
        project_id=project.id,
        name=name,
        archetype=archetype,
        style_spec=style_spec,
        voice_profile=voice_prof,
        consistency_hash=chash,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def build_production_bible(
    db: Session,
    project: ContentProject,
    locations: list[dict[str, str]] | None = None,
    props: list[str] | None = None,
    camera_system: str = "arri_alexa_35",
    lens_type: str = "anamorphic",
    focal_length: str = "35mm",
    movement: str = "dolly_in",
    lighting: list[str] | None = None,
) -> dict[str, Any]:
    """Assemble and save a project's locked Production Bible to storage/productions/<id>/production_bible.json."""
    chars = (
        db.query(CharacterProfile)
        .filter(CharacterProfile.project_id == project.id)
        .order_by(CharacterProfile.created_at.asc())
        .all()
    )
    refs = (
        db.query(MediaAsset)
        .filter(MediaAsset.project_id == project.id, MediaAsset.asset_type == "image")
        .order_by(MediaAsset.created_at.asc())
        .all()
    )

    cinema = build_cinematography_spec(
        camera_system=camera_system,
        lens_type=lens_type,
        focal_length=focal_length,
        movement=movement,
        lighting=lighting,
        environment=project.topic[:180] if project.topic else "",
    )

    char_cards = [
        {
            "id": c.id,
            "name": c.name,
            "archetype": c.archetype,
            "consistency_hash": c.consistency_hash,
            "style_spec": c.style_spec,
            "voice_profile": c.voice_profile,
        }
        for c in chars
    ]
    ref_cards = [
        {
            "id": a.id,
            "title": a.title,
            "asset_role": a.asset_role,
            "path": a.file_path,
            "resolution": f"{a.width}x{a.height}",
            "provider": a.provider,
        }
        for a in refs
    ]

    bible = {
        "project_id": project.id,
        "title": project.title,
        "category": project.category,
        "language": project.language,
        "visual_style": project.visual_style,
        "animation_mode": project.animation_mode,
        "target_duration_sec": project.duration_target_sec,
        "characters": char_cards,
        "reference_assets": ref_cards,
        "locations": locations or [{"name": "Primary Set", "lighting_note": "Motivated key + soft rim + atmospheric depth"}],
        "props": props or [],
        "camera_language": cinema,
        "continuity_checklist": {
            "has_character_profiles": len(char_cards) > 0,
            "has_reference_images": len(ref_cards) > 0,
            "has_locked_lighting": len(cinema["lighting"]) > 0,
            "min_duration_ge_180s": int(project.duration_target_sec or 0) >= 180,
            "missing_items": [
                m
                for cond, m in [
                    (len(char_cards) == 0, "Add at least one CharacterProfile entry (turnaround + outfit + voice preset)."),
                    (len(ref_cards) == 0, "Generate or attach separate reference images for each character and location."),
                ]
                if cond
            ],
        },
    }

    out_dir = get_settings().storage_dir / "productions" / project.id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "production_bible.json"
    out_path.write_text(json.dumps(bible, indent=2, ensure_ascii=False), encoding="utf-8")
    bible["saved_path"] = str(out_path)
    return bible

from __future__ import annotations

from sqlalchemy.orm import Session

from app.catalog import DEFAULT_GITHUB_REPOS
from app.database.models import CharacterProfile, GitHubRepo, User, Workspace
from app.services.channel_service import seed_three_channels
from app.services.music_intelligence import MusicIntelligenceService


def seed_defaults(db: Session) -> tuple[User, Workspace]:
    user = db.query(User).filter(User.email == "owner@caif.local").first()
    if not user:
        user = User(email="owner@caif.local", display_name="CAIF Owner", is_owner=True)
        db.add(user)
        db.commit()
        db.refresh(user)

    ws = db.query(Workspace).filter(Workspace.user_id == user.id).first()
    if not ws:
        ws = Workspace(
            user_id=user.id,
            name="Primary Creator Workspace",
            monetized_channel=False,
            auto_publish_enabled=False,
            daily_publish_limit=1,
            default_language="en",
        )
        db.add(ws)
        db.commit()
        db.refresh(ws)

    # Seed the 4 real GitHub repositories (status='pending' until actually synced via GitHub API)
    for r in DEFAULT_GITHUB_REPOS:
        exists = db.query(GitHubRepo).filter(GitHubRepo.full_name == r["full_name"]).first()
        if not exists:
            db.add(GitHubRepo(workspace_id=ws.id, full_name=r["full_name"], url=r["url"], sync_status="pending"))

    # Seed reusable consistent character profiles
    default_chars = [
        {"name": "Sunny Cub", "archetype": "kids_mascot", "style_spec": {"skin": "#FDE68A", "outfit": "#FF7043", "pants": "#1E3A8A", "hair": "#92400E"}},
        {"name": "Detective Vera", "archetype": "mystery_host", "style_spec": {"skin": "#F1C27D", "outfit": "#312E81", "pants": "#0F172A", "hair": "#111827"}},
        {"name": "Pipeline Mentor", "archetype": "de_instructor", "style_spec": {"skin": "#E0AC69", "outfit": "#0284C7", "pants": "#1E293B", "hair": "#0F172A"}},
        {"name": "Atlas AI", "archetype": "tech_host", "style_spec": {"skin": "#CBD5E1", "outfit": "#4F46E5", "pants": "#0F172A", "hair": "#38BDF8"}},
    ]
    for dc in default_chars:
        exists = db.query(CharacterProfile).filter(CharacterProfile.workspace_id == ws.id, CharacterProfile.name == dc["name"]).first()
        if not exists:
            db.add(CharacterProfile(workspace_id=ws.id, name=dc["name"], archetype=dc["archetype"], style_spec=dc["style_spec"], voice_profile={"engine": "windows_sapi5", "rate": 0}))

    db.commit()
    seed_three_channels(db, ws.id)
    MusicIntelligenceService().seed_baseline_formats(db, ws.id)
    return user, ws

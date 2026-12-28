from __future__ import annotations

from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.database.models import MusicTrend

# Honest baseline format research (explicitly marked is_live_api=False)
BASELINE_MUSIC_FORMATS: list[dict[str, Any]] = [
    {
        "title": "Action-Verb Counting Rhymes (1-10) with Dance Callouts",
        "artist_or_source": "Evergreen Kids Format Pattern",
        "language": "en",
        "genre": "nursery_rhyme",
        "audience": "toddlers_3_6",
        "trend_direction": "evergreen_strong",
        "evidence": "High replayability format: call-and-response + simple counting + physical motion cues.",
        "copyright_status": "format_pattern_only",
        "licensing_status": "requires_original_composition",
        "original_opportunity": "Compose original C-major bouncy counting song with Sunny Cub choreography.",
    },
    {
        "title": "Hindi Colours & Animals Sing-Along Short",
        "artist_or_source": "Regional Kids Music Pattern",
        "language": "hi",
        "genre": "kids_educational",
        "audience": "kids_3_8",
        "trend_direction": "rising",
        "evidence": "Growing demand for bilingual/Hindi original educational children's rhymes.",
        "copyright_status": "format_pattern_only",
        "licensing_status": "requires_original_composition",
        "original_opportunity": "Original Hindi lyrics + clap-and-jump chorus with vibrant 2D animal characters.",
    },
    {
        "title": "Kannada Nursery Rhyme & Morning Routine Song",
        "artist_or_source": "Regional Kids Music Pattern",
        "language": "kn",
        "genre": "nursery_rhyme",
        "audience": "kids_3_8",
        "trend_direction": "underserved_gap",
        "evidence": "Low supply of polished original Kannada animated nursery rhymes relative to English.",
        "copyright_status": "format_pattern_only",
        "licensing_status": "requires_original_composition",
        "original_opportunity": "Original Kannada melody & lyrics teaching morning habits / counting.",
    },
    {
        "title": "Atmospheric Dark Drone & Tension Risers for Horror Shorts",
        "artist_or_source": "Channel 2 Sound Design Pattern",
        "language": "en",
        "genre": "horror_ambient",
        "audience": "teens_adults",
        "trend_direction": "steady_strong",
        "evidence": "Low-frequency sub drones + timed silence drops sharpen horror retention hooks.",
        "copyright_status": "original_sound_design",
        "licensing_status": "local_procedural_safe",
        "original_opportunity": "Generate directly via CAIF procedural audio engine (mood='horror').",
    },
]


class MusicIntelligenceService:
    """Dedicated Music & Song Trend Intelligence. Never copies copyrighted songs/lyrics/melodies."""

    def seed_baseline_formats(self, db: Session, workspace_id: str) -> None:
        for item in BASELINE_MUSIC_FORMATS:
            exists = db.query(MusicTrend).filter(MusicTrend.workspace_id == workspace_id, MusicTrend.title == item["title"]).first()
            if not exists:
                db.add(MusicTrend(workspace_id=workspace_id, is_live_api=False, **item))
        db.commit()

    def scan_live_music_trends(self, db: Session, workspace_id: str, query: str = "kids song OR nursery rhyme OR music trend", language: str = "en") -> dict[str, Any]:
        """Queries public GDELT DOC 2.0 API for live music trend headlines (never fabricates)."""
        url = "https://api.gdeltproject.org/api/v2/doc/doc"
        params = {"query": query, "mode": "artlist", "maxrecords": "6", "format": "json", "sort": "hybridrel"}
        try:
            with httpx.Client(timeout=12.0) as client:
                r = client.get(url, params=params)
                r.raise_for_status()
                articles = r.json().get("articles", [])
            added = 0
            for a in articles:
                title = str(a.get("title", "")).strip()[:220]
                if not title:
                    continue
                if db.query(MusicTrend).filter(MusicTrend.workspace_id == workspace_id, MusicTrend.title == title).first():
                    continue
                db.add(MusicTrend(
                    workspace_id=workspace_id,
                    title=title,
                    artist_or_source=str(a.get("domain", "gdelt_news")),
                    language=language,
                    genre="music_trend",
                    audience="general",
                    trend_direction="live_signal",
                    evidence=f"Retrieved live from GDELT DOC 2.0 ({a.get('seendate', '')}).",
                    source_url=str(a.get("url", "")),
                    copyright_status="reference_only_do_not_copy",
                    licensing_status="requires_original_composition",
                    original_opportunity="Study mood/format trend only — compose original melody & lyrics.",
                    is_live_api=True,
                ))
                added += 1
            db.commit()
            return {"ok": True, "added": added, "source": "gdelt_doc_api"}
        except Exception as exc:
            return {"ok": False, "added": 0, "source": "gdelt_doc_api", "error": str(exc)[:300]}

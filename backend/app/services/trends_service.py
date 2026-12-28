from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import ContentIdea
from app.providers.base import record_provider_call

logger = logging.getLogger(__name__)


def score_topic(
    title: str,
    category: str,
    source_signal: float = 65.0,
    has_code_repo: bool = False,
    free_local_ready: bool = True,
) -> tuple[float, dict[str, Any]]:
    """Transparent 9-factor opportunity scoring rubric (never guarantees virality)."""
    t = title.lower()
    is_edu = category in ("data_engineering", "artificial_intelligence", "technology", "science_education", "interview_preparation", "career_guidance")
    is_kids = category in ("kids_animated_songs", "nursery_rhymes", "kids_animated_stories")
    is_story = category in ("horror", "thriller", "mystery", "suspense", "emotional_stories", "motivational_stories")

    trend_velocity = round(min(100.0, max(25.0, source_signal)), 1)
    audience_demand = round(min(98.0, 62.0 + (18.0 if is_kids or is_story else 12.0 if is_edu else 8.0) + (8.0 if len(t) > 18 else 0)), 1)
    competition = round(68.0 if is_kids else (54.0 if is_edu else 60.0), 1)  # Higher = tougher competition
    originality = round(84.0 if has_code_repo else (74.0 if is_edu else 70.0), 1)
    retention_potential = round(82.0 if is_story else (78.0 if is_kids else 75.0), 1)
    shareability = round(78.0 if (is_story or is_kids) else 72.0, 1)
    subscriber_conversion = round(86.0 if has_code_repo else (80.0 if is_edu else 68.0), 1)
    production_feasibility = round(90.0 if free_local_ready else 45.0, 1)
    free_resources = round(92.0 if free_local_ready else 30.0, 1)

    weighted = (
        trend_velocity * 0.16
        + audience_demand * 0.14
        + (100.0 - competition) * 0.08
        + originality * 0.14
        + retention_potential * 0.12
        + shareability * 0.08
        + subscriber_conversion * 0.10
        + production_feasibility * 0.10
        + free_resources * 0.08
    )
    breakdown = {
        "trend_velocity": trend_velocity,
        "audience_demand": audience_demand,
        "competition_difficulty": competition,
        "originality": originality,
        "retention_potential": retention_potential,
        "shareability": shareability,
        "subscriber_conversion": subscriber_conversion,
        "production_feasibility": production_feasibility,
        "free_resource_availability": free_resources,
        "disclaimer": "Heuristic opportunity score based on available signals; virality is never guaranteed.",
    }
    return round(weighted, 1), breakdown


class TrendDiscoveryService:
    """Queries legitimate free public sources for real trends — never fabricates API output."""

    def __init__(self) -> None:
        self.cfg = get_settings()

    def fetch_wikimedia_top(self, db: Session | None = None, limit: int = 8) -> dict[str, Any]:
        """Official Wikimedia REST API top English Wikipedia articles (free, no key)."""
        day = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y/%m/%d")
        url = f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access/{day}"
        headers = {"User-Agent": "CreatorAIFactory/1.0 (https://github.com/Gourishshiragur; local-creator-tool)"}
        try:
            with httpx.Client(timeout=12.0, headers=headers) as client:
                r = client.get(url)
                r.raise_for_status()
                articles = r.json().get("items", [{}])[0].get("articles", [])
            if db:
                record_provider_call(db, "wikimedia_pageviews", "trends", units=1.0, status_code=r.status_code)
            skip_prefixes = ("Main_Page", "Special:", "Wikipedia:", "File:", "Portal:", "Help:", "Template:")
            items = []
            for a in articles:
                art = str(a.get("article", ""))
                if not art or art.startswith(skip_prefixes):
                    continue
                views = int(a.get("views", 0))
                title = art.replace("_", " ")
                items.append({
                    "title": title,
                    "source": "wikimedia_pageviews",
                    "source_url": f"https://en.wikipedia.org/wiki/{quote(art)}",
                    "views": views,
                    "signal": min(98.0, 50.0 + (views / 50000.0)),
                    "category": self._classify_topic(title),
                })
                if len(items) >= limit:
                    break
            return {"ok": True, "source": "wikimedia_pageviews", "items": items}
        except Exception as exc:
            if db:
                record_provider_call(db, "wikimedia_pageviews", "trends", error=str(exc), status_code=0)
            return {"ok": False, "source": "wikimedia_pageviews", "items": [], "error": str(exc)[:300]}

    def fetch_gdelt_trends(self, query: str = "artificial intelligence OR data engineering", db: Session | None = None, limit: int = 6) -> dict[str, Any]:
        """Free GDELT DOC 2.0 API (respect pacing ~1 req/5s)."""
        url = "https://api.gdeltproject.org/api/v2/doc/doc"
        params = {"query": query, "mode": "artlist", "maxrecords": str(limit), "format": "json", "sort": "hybridrel"}
        try:
            with httpx.Client(timeout=15.0) as client:
                r = client.get(url, params=params)
                if r.status_code == 429:
                    if db:
                        record_provider_call(db, "gdelt_doc_api", "trends", error="HTTP 429 pacing limit", status_code=429, cooldown_seconds=30)
                    return {"ok": False, "source": "gdelt_doc_api", "items": [], "error": "GDELT throttled (HTTP 429). Retry shortly."}
                r.raise_for_status()
                arts = r.json().get("articles", [])
            if db:
                record_provider_call(db, "gdelt_doc_api", "trends", units=1.0, status_code=r.status_code)
            items = []
            for a in arts[:limit]:
                title = str(a.get("title", "")).strip()
                if not title:
                    continue
                items.append({
                    "title": title[:220],
                    "source": "gdelt_doc_api",
                    "source_url": str(a.get("url", "")),
                    "signal": 74.0,
                    "category": self._classify_topic(title),
                })
            return {"ok": True, "source": "gdelt_doc_api", "items": items}
        except Exception as exc:
            if db:
                record_provider_call(db, "gdelt_doc_api", "trends", error=str(exc), status_code=0)
            return {"ok": False, "source": "gdelt_doc_api", "items": [], "error": str(exc)[:300]}

    def fetch_youtube_most_popular(self, region_code: str = "IN", db: Session | None = None, limit: int = 8) -> dict[str, Any]:
        """Official YouTube Data API v3 videos.list?chart=mostPopular (1 unit/call)."""
        if not self.cfg.youtube_api_key:
            return {"ok": False, "source": "youtube_data_v3", "items": [], "error": "YOUTUBE_API_KEY not configured in .env"}
        url = "https://www.googleapis.com/youtube/v3/videos"
        params = {"part": "snippet,statistics", "chart": "mostPopular", "regionCode": region_code, "maxResults": limit, "key": self.cfg.youtube_api_key}
        try:
            with httpx.Client(timeout=12.0) as client:
                r = client.get(url, params=params)
                r.raise_for_status()
                rows = r.json().get("items", [])
            if db:
                record_provider_call(db, "youtube_data_v3", "trends", units=1.0, status_code=r.status_code)
            items = []
            for v in rows:
                sn = v.get("snippet", {})
                st = v.get("statistics", {})
                views = int(st.get("viewCount", 0))
                title = str(sn.get("title", "")).strip()
                vid = v.get("id", "")
                items.append({
                    "title": title[:220],
                    "source": "youtube_data_v3",
                    "source_url": f"https://www.youtube.com/watch?v={vid}" if vid else "",
                    "views": views,
                    "signal": min(99.0, 58.0 + (views / 100000.0)),
                    "category": self._classify_topic(title),
                })
            return {"ok": True, "source": "youtube_data_v3", "items": items}
        except Exception as exc:
            if db:
                record_provider_call(db, "youtube_data_v3", "trends", error=str(exc), status_code=0)
            return {"ok": False, "source": "youtube_data_v3", "items": [], "error": str(exc)[:300]}

    def fetch_public_rss(self, feed_url: str = "https://hnrss.org/frontpage", source_label: str = "hacker_news_rss", db: Session | None = None, limit: int = 6) -> dict[str, Any]:
        """Free public RSS/Atom ingestion via feedparser (zero API key required)."""
        try:
            import feedparser
            with httpx.Client(timeout=12.0, headers={"User-Agent": "CreatorAIFactory/1.0"}) as client:
                r = client.get(feed_url)
                r.raise_for_status()
                parsed = feedparser.parse(r.text)
            if db:
                record_provider_call(db, source_label, "trends", units=1.0, status_code=r.status_code)
            items = []
            for entry in parsed.entries[:limit]:
                title = str(getattr(entry, "title", "")).strip()
                link = str(getattr(entry, "link", ""))
                if not title:
                    continue
                items.append({
                    "title": title[:220],
                    "source": source_label,
                    "source_url": link,
                    "signal": 72.0,
                    "category": self._classify_topic(title),
                })
            return {"ok": True, "source": source_label, "items": items}
        except Exception as exc:
            if db:
                record_provider_call(db, source_label, "trends", error=str(exc), status_code=0)
            return {"ok": False, "source": source_label, "items": [], "error": str(exc)[:300]}

    def discover_and_store(
        self,
        db: Session,
        workspace_id: str,
        query: str = "artificial intelligence OR data engineering",
        language: str = "en",
        category_override: str | None = None,
    ) -> dict[str, Any]:
        from app.catalog import route_category_to_channel
        results = [
            self.fetch_wikimedia_top(db=db, limit=6),
            self.fetch_gdelt_trends(query=query, db=db, limit=5),
            self.fetch_public_rss(db=db, limit=5),
        ]
        if self.cfg.youtube_api_key:
            results.append(self.fetch_youtube_most_popular(db=db, limit=6))

        saved: list[dict[str, Any]] = []
        errors: list[str] = []
        for res in results:
            if not res.get("ok"):
                errors.append(f"{res['source']}: {res.get('error', 'failed')}")
                continue
            for item in res.get("items", []):
                title = item["title"]
                exists = (
                    db.query(ContentIdea)
                    .filter(ContentIdea.workspace_id == workspace_id, ContentIdea.title == title)
                    .first()
                )
                if exists:
                    continue
                cat = category_override or item.get("category", "trending_subjects")
                ch_key = route_category_to_channel(cat)
                score, breakdown = score_topic(title=title, category=cat, source_signal=item.get("signal", 70.0))
                idea = ContentIdea(
                    workspace_id=workspace_id,
                    title=title,
                    category=cat,
                    channel_key=ch_key,
                    language=language,
                    source=item["source"],
                    source_url=item.get("source_url", ""),
                    rationale=f"Discovered from live public source ({item['source']}). Routed to {ch_key}. Scored {score}/100 across 9 opportunity factors.",
                    opportunity_score=score,
                    score_breakdown=breakdown,
                    is_real_data=True,
                    status="recommended",
                )
                db.add(idea)
                db.commit()
                db.refresh(idea)
                saved.append({"id": idea.id, "title": idea.title, "score": score, "source": idea.source, "category": idea.category, "channel_key": ch_key})
        return {"saved_count": len(saved), "ideas": saved, "source_errors": errors, "sources_checked": [r["source"] for r in results], "checked_at": datetime.now(timezone.utc).isoformat()}

    def _classify_topic(self, text: str) -> str:
        t = text.lower()
        if any(k in t for k in ("spark", "databricks", "etl", "pipeline", "sql", "warehouse", "delta lake", "kafka", "airflow", "scd")):
            return "data_engineering"
        if any(k in t for k in ("ai", "artificial intelligence", "llm", "gpt", "gemini", "robot", "neural", "model")):
            return "artificial_intelligence"
        if any(k in t for k in ("tech", "software", "chip", "cloud", "cyber", "python", "app")):
            return "technology"
        if any(k in t for k in ("space", "nasa", "physics", "biology", "science", "climate", "quantum")):
            return "science_education"
        if any(k in t for k in ("horror", "ghost", "haunted")):
            return "horror"
        if any(k in t for k in ("mystery", "crime", "detective")):
            return "mystery"
        if any(k in t for k in ("music", "song", "album", "concert")):
            return "music_videos"
        if any(k in t for k in ("kids", "rhyme", "cartoon", "nursery")):
            return "kids_animated_stories"
        return "trending_subjects"

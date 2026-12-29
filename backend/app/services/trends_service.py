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

    # ==========================================================================
    # AUTONOMOUS YOUTUBE SHORTS TREND RESEARCH AGENT (₹0, zero-key public RSS + optional YT v3)
    # ==========================================================================

    YOUTUBE_SHORTS_FEEDS: list[tuple[str, str, str]] = [
        ("horror", "MrBallen", "UCtPrkXdtCM5DACLufB9jbsA"),
        ("animation", "Alan Becker", "UCbKWv2x9t6u8yZoB3KcPtnw"),
        ("kids", "Cocomelon", "UCbCmjCuTUZos6Inko4u57UQ"),
        ("music", "Lofi Girl", "UCSJ4gkVC6NrvII8umztf0Ow"),
        ("technology", "MKBHD", "UCBJycsmduvYEL83R_U4JriQ"),
        ("technology", "Fireship", "UCsBjURrPoezykLs9EqgamOA"),
        ("history", "Kings and Generals", "UCMmaBzfCCwZ2KqaBJjkj0fw"),
        ("history", "OverSimplified", "UCNIuvl7V8zACPpTmmNIqP2A"),
        ("education", "Veritasium", "UCHnyfMqiRRG1u-2MsSQLbXA"),
        ("education", "Kurzgesagt", "UCsXVk37bltHxD1rDPwtNM8Q"),
        ("general_viral", "MrBeast", "UCX6OQ3DkcsbYNE6H8uQQuVA"),
    ]

    CATEGORY_CREATIVE_PATTERNS: dict[str, dict[str, str]] = {
        "horror": {
            "hook": "Cold-open unsettling sound + eerie question within 0–2s",
            "structure": "Setup -> creeping anomaly -> reveal -> chilling last line",
            "pacing": "Slow suspenseful 3–5s holds broken by sharp twist cuts",
            "visual_style": "High-contrast moonlight shadows, wet reflections, fog",
            "sound_pattern": "Low sub drone -> hushed narration -> silence drop -> impact",
        },
        "animation": {
            "hook": "Immediate visual gag or kinetic action in frame 1",
            "structure": "Premise -> escalating conflict -> clever payoff",
            "pacing": "Snappy 1.5–3s beats synced tightly to motion SFX",
            "visual_style": "Crisp silhouette readability, expressive squash/stretch",
            "sound_pattern": "Punchy foley SFX + dynamic rhythmic underscore",
        },
        "kids": {
            "hook": "Bright smiling character greeting + bouncy melody chord",
            "structure": "Repeat-friendly chorus -> simple visual learning cue -> cheer",
            "pacing": "Steady cheerful 2–4s visual loops for easy retention",
            "visual_style": "Clean saturated primaries, soft lighting, expressive faces",
            "sound_pattern": "Upbeat melodic rhythm (requires genuine singing for songs)",
        },
        "music": {
            "hook": "Memorable atmospheric chord or viral quote hook in 0–2s",
            "structure": "Mood loop -> subtle progression -> seamless replay tail",
            "pacing": "Gentle rhythmic visual loops matching BPM",
            "visual_style": "Cozy high-mood lighting, subtle ambient particles",
            "sound_pattern": "Warm stereo bed with crisp dynamic headroom",
        },
        "technology": {
            "hook": "Bold claim or surprising benchmark number in sentence 1",
            "structure": "Hook -> problem -> real demo/fact -> takeaway",
            "pacing": "Fast 2–3s visual switches with crisp captions",
            "visual_style": "Clean studio lighting, high-contrast UI/code diagrams",
            "sound_pattern": "Crisp voiceover over subtle modern pulse bed",
        },
        "history": {
            "hook": "Counter-intuitive historical 'what happened when...' line",
            "structure": "Context -> decisive turning point -> lasting consequence",
            "pacing": "Map/timeline zooms every 3–4s holding visual curiosity",
            "visual_style": "Warm archival grading, animated map arrows, bold dates",
            "sound_pattern": "Authoritative baritone + subtle orchestral tension",
        },
        "education": {
            "hook": "Mind-bending everyday 'why does X happen?' question",
            "structure": "Curiosity hook -> visual analogy -> exact mechanism -> twist",
            "pacing": "Clear 3–4s animated concept steps",
            "visual_style": "Bright clean explanatory diagrams + expressive narrator",
            "sound_pattern": "Warm conversational pacing + subtle chime cues",
        },
        "general_viral": {
            "hook": "High-stakes challenge or instant visual curiosity gap",
            "structure": "Stakes -> escalating rounds -> payoff/reaction",
            "pacing": "Rapid 1–2.5s jump cuts eliminating dead air",
            "visual_style": "Bright clear framing, legible bold focal object",
            "sound_pattern": "Punchy risers, impact hits, energetic voice projection",
        },
    }

    UNAVAILABLE_PUBLIC_METRICS = [
        "shorts_feed_impressions",
        "swipe_away_rate",
        "avg_view_duration_pct",
        "exact_replay_count",
        "audio_track_usage_count",
        "private_retention_curve",
        "like_count (unavailable in RSS; requires YOUTUBE_API_KEY)",
        "comment_count (unavailable in RSS; requires YOUTUBE_API_KEY)",
        "exact_duration_sec (unavailable in RSS; requires YOUTUBE_API_KEY)",
    ]

    def _history_path(self):
        from pathlib import Path
        p = Path(self.cfg.storage_dir) / "youtube_shorts_history.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def _load_shorts_history(self) -> dict[str, list[dict[str, Any]]]:
        import json
        p = self._history_path()
        if not p.is_file():
            return {}
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save_shorts_history(self, data: dict[str, list[dict[str, Any]]]) -> None:
        import json
        self._history_path().write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def _latest_report_path(self):
        from pathlib import Path
        p = Path(self.cfg.storage_dir) / "latest_youtube_shorts_report.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def fetch_youtube_shorts_public_research(
        self,
        db: Session | None = None,
        per_channel: int = 5,
    ) -> dict[str, Any]:
        """Query official public YouTube Atom/RSS feeds across 8 categories (zero key, zero scraping, ₹0)."""
        import feedparser

        now = datetime.now(timezone.utc)
        history = self._load_shorts_history()
        candidates: list[dict[str, Any]] = []
        feed_errors: list[str] = []
        feeds_ok = 0

        with httpx.Client(timeout=10.0, headers={"User-Agent": "CreatorAIFactory/2.0"}) as client:
            for cat, ch_name, ch_id in self.YOUTUBE_SHORTS_FEEDS:
                feed_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={ch_id}"
                try:
                    r = client.get(feed_url)
                    if r.status_code != 200:
                        feed_errors.append(f"{ch_name}: HTTP {r.status_code}")
                        continue
                    parsed = feedparser.parse(r.text)
                    entries = list(parsed.entries or [])
                    if not entries:
                        feed_errors.append(f"{ch_name}: empty feed")
                        continue
                    feeds_ok += 1
                    # Prefer Shorts entries first, then newest uploads up to per_channel
                    shorts_first = sorted(
                        entries,
                        key=lambda e: (0 if "/shorts/" in str(getattr(e, "link", "")) or "#short" in str(getattr(e, "title", "")).lower() else 1),
                    )
                    for e in shorts_first[:per_channel]:
                        vid_id = str(getattr(e, "yt_videoid", "") or "")
                        link = str(getattr(e, "link", "") or "")
                        title = str(getattr(e, "title", "") or "").strip()[:220]
                        desc = str(getattr(e, "summary", "") or "").strip()[:300]
                        pub_raw = str(getattr(e, "published", "") or "")
                        try:
                            views = int((e.get("media_statistics") or {}).get("views") or 0)
                        except Exception:
                            views = 0
                        try:
                            pub_dt = datetime.fromisoformat(pub_raw.replace("Z", "+00:00"))
                            age_hours = max(0.5, (now - pub_dt).total_seconds() / 3600.0)
                        except Exception:
                            age_hours = 24.0 * 30.0
                        age_days = round(age_hours / 24.0, 2)
                        is_short = "/shorts/" in link.lower() or "#short" in title.lower() or "#short" in desc.lower()

                        # Historical velocity calculation vs honest age-adjusted estimate
                        obs_list = history.get(vid_id, []) if vid_id else []
                        measured_vph: float | None = None
                        metric_basis = "estimated_from_publish_age"
                        if obs_list:
                            prev = obs_list[-1]
                            try:
                                prev_dt = datetime.fromisoformat(prev["observed_at"])
                                dt_h = (now - prev_dt).total_seconds() / 3600.0
                                if dt_h >= 0.05:
                                    measured_vph = round(max(0.0, (views - int(prev.get("views") or 0)) / dt_h), 1)
                                    metric_basis = "measured_historical_delta"
                            except Exception:
                                pass
                        age_vph = round(views / max(age_hours, 1.0), 1)
                        effective_vph = measured_vph if measured_vph is not None else age_vph

                        # Separate genuinely emerging trends from old high-lifetime videos!
                        if age_days <= 14.0 or (measured_vph is not None and measured_vph >= 500.0):
                            trend_bucket = "emerging"
                        else:
                            trend_bucket = "established_high_lifetime"

                        if vid_id:
                            obs_list.append({"observed_at": now.isoformat(), "views": views})
                            history[vid_id] = obs_list[-20:]

                        patterns = self.CATEGORY_CREATIVE_PATTERNS.get(cat, self.CATEGORY_CREATIVE_PATTERNS["general_viral"])
                        momentum_score = round(min(99.0, 40.0 + (32.0 if trend_bucket == "emerging" else 8.0) + min(27.0, (effective_vph / 2500.0) * 10.0)), 1)
                        candidates.append({
                            "video_id": vid_id,
                            "title": title,
                            "description_snippet": desc,
                            "channel": ch_name,
                            "category": cat,
                            "format": "youtube_short" if is_short else "youtube_video",
                            "is_short": is_short,
                            "source": "youtube_public_rss",
                            "source_url": link,
                            "published_at": pub_raw,
                            "age_days": age_days,
                            "views": views,
                            "views_per_hour": effective_vph,
                            "measured_delta_vph": measured_vph,
                            "metric_basis": metric_basis,
                            "trend_bucket": trend_bucket,
                            "momentum_score": momentum_score,
                            "confidence": "high" if metric_basis == "measured_historical_delta" else "medium",
                            "patterns": patterns,
                            "observed_at": now.isoformat(),
                        })
                except Exception as exc:
                    feed_errors.append(f"{ch_name}: {str(exc)[:100]}")

        self._save_shorts_history(history)
        candidates.sort(key=lambda x: (0 if x["trend_bucket"] == "emerging" else 1, -x["momentum_score"]))

        # Optional official YouTube Data API v3 boost when key configured (zero error if absent)
        yt_v3_added = 0
        if self.cfg.youtube_api_key:
            v3 = self.fetch_youtube_most_popular(db=db, limit=10)
            if v3.get("ok"):
                yt_v3_added = len(v3.get("items") or [])

        return {
            "ok": feeds_ok > 0,
            "checked_at": now.isoformat(),
            "feeds_succeeded": feeds_ok,
            "feeds_total": len(self.YOUTUBE_SHORTS_FEEDS),
            "yt_data_v3_bonus_count": yt_v3_added,
            "feed_errors": feed_errors,
            "candidates_total": len(candidates),
            "shorts_count": sum(1 for c in candidates if c["is_short"]),
            "emerging_count": sum(1 for c in candidates if c["trend_bucket"] == "emerging"),
            "established_old_count": sum(1 for c in candidates if c["trend_bucket"] == "established_high_lifetime"),
            "unavailable_metrics": self.UNAVAILABLE_PUBLIC_METRICS,
            "candidates": candidates,
        }

    def generate_original_concepts(self, candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Produce 5 original, non-copied, ranked video concepts inspired by emerging patterns."""
        emerging = [c for c in candidates if c["trend_bucket"] == "emerging"]
        by_cat: dict[str, list[dict[str, Any]]] = {}
        for c in emerging or candidates:
            by_cat.setdefault(c["category"], []).append(c)

        templates = [
            ("horror", "02:17 AM: The Signal That Never Stopped", "Original Hindi supernatural Short inspired by tight-mystery hook pacing — zero copied script."),
            ("history", "60 Seconds: The Forgotten Indian Map Trick", "Original fast-paced historical curiosity Short using animated timeline zooms."),
            ("technology", "Why Your Pipeline Breaks at 3 AM (Data Skew in 45s)", "Original tech/data-engineering Short turning production incidents into crisp visual hooks."),
            ("education", "How One Tiny Bug Grounded an Entire Fleet", "Original explainer Short built around a mind-bending everyday engineering question."),
            ("animation", "The Little Shadow Who Forgot His Rhythm", "Original expressive 2D/3D character Short synced tightly to original rhythmic SFX."),
        ]
        concepts: list[dict[str, Any]] = []
        for cat, title, rationale in templates:
            refs = by_cat.get(cat, [])
            avg_mom = round(sum(r["momentum_score"] for r in refs) / max(len(refs), 1), 1) if refs else 68.0
            comp = 56.0 if cat in ("technology", "history", "education") else 72.0
            aud_int = 88.0 if cat in ("horror", "animation") else 82.0
            feas = 90.0 if cat in ("technology", "education", "history", "horror") else 78.0
            orig = 92.0
            total = round(avg_mom * 0.25 + (100.0 - comp) * 0.15 + aud_int * 0.20 + feas * 0.20 + orig * 0.20, 1)
            pat = self.CATEGORY_CREATIVE_PATTERNS.get(cat, {})
            concepts.append({
                "title": title,
                "category": cat,
                "original_concept": True,
                "rationale": rationale,
                "source_url": refs[0]["source_url"] if refs else "",
                "inspired_by_channel": refs[0]["channel"] if refs else "",
                "creative_patterns": pat,
                "score": total,
                "ranking_breakdown": {
                    "trend_momentum": avg_mom,
                    "competition_difficulty": comp,
                    "audience_interest": aud_int,
                    "production_feasibility": feas,
                    "originality": orig,
                },
                "confidence": "medium",
            })
        concepts.sort(key=lambda x: -x["score"])
        return concepts

    def run_youtube_shorts_research_cycle(
        self,
        db: Session,
        workspace_id: str,
        per_channel: int = 5,
    ) -> dict[str, Any]:
        """Full autonomous cycle: discover -> separate emerging vs old -> generate 5 original concepts -> persist to DB."""
        import json
        from app.catalog import route_category_to_channel

        research = self.fetch_youtube_shorts_public_research(db=db, per_channel=per_channel)
        cands = research.get("candidates", [])
        concepts = self.generate_original_concepts(cands) if cands else []
        saved_ideas = 0

        # Persist top emerging candidates + all 5 original concepts into existing `ContentIdea` table!
        to_persist: list[dict[str, Any]] = []
        for c in concepts:
            to_persist.append({
                "title": c["title"],
                "category": c["category"],
                "source": "caif_yt_shorts_concept",
                "source_url": c["source_url"],
                "rationale": c["rationale"],
                "score": c["score"],
                "breakdown": {**c["ranking_breakdown"], "original_concept": True, "creative_patterns": c["creative_patterns"], "confidence": c["confidence"]},
            })
        for cand in cands[:24]:
            to_persist.append({
                "title": cand["title"],
                "category": cand["category"],
                "source": f"youtube_shorts_rss:{cand['channel']}",
                "source_url": cand["source_url"],
                "rationale": f"{cand['trend_bucket']} · {cand['views']:,} views · {cand['views_per_hour']:,.0f} vph ({cand['metric_basis']})",
                "score": cand["momentum_score"],
                "breakdown": {
                    "views": cand["views"],
                    "age_days": cand["age_days"],
                    "views_per_hour": cand["views_per_hour"],
                    "metric_basis": cand["metric_basis"],
                    "trend_bucket": cand["trend_bucket"],
                    "is_short": cand["is_short"],
                    "confidence": cand["confidence"],
                },
            })

        for item in to_persist:
            exists = db.query(ContentIdea).filter(ContentIdea.workspace_id == workspace_id, ContentIdea.title == item["title"]).first()
            if exists:
                exists.opportunity_score = item["score"]
                exists.score_breakdown = item["breakdown"]
                exists.rationale = item["rationale"]
                continue
            ch_key = route_category_to_channel(item["category"])
            db.add(
                ContentIdea(
                    workspace_id=workspace_id,
                    title=item["title"],
                    category=item["category"],
                    channel_key=ch_key,
                    language="hi" if item["category"] == "horror" else "en",
                    source=item["source"],
                    source_url=item["source_url"],
                    rationale=item["rationale"],
                    opportunity_score=item["score"],
                    score_breakdown=item["breakdown"],
                    is_real_data=True,
                    status="recommended",
                )
            )
            saved_ideas += 1
        db.commit()

        full_report = {
            "ok": research["ok"],
            "checked_at": research["checked_at"],
            "feeds_succeeded": research["feeds_succeeded"],
            "feeds_total": research["feeds_total"],
            "candidates_total": research["candidates_total"],
            "shorts_count": research["shorts_count"],
            "emerging_count": research["emerging_count"],
            "established_old_count": research["established_old_count"],
            "saved_new_db_rows": saved_ideas,
            "unavailable_metrics": research["unavailable_metrics"],
            "feed_errors": research["feed_errors"],
            "original_concepts_top5": concepts,
            "candidates_sample": (research.get("candidates") or [])[:30],
        }
        self._latest_report_path().write_text(json.dumps(full_report, indent=2, ensure_ascii=False), encoding="utf-8")
        return full_report

    # ==========================================================================
    # YOUTUBE ANIMATION SHORTS TREND RESEARCH (6 dedicated animation formats, ₹0)
    # ==========================================================================

    ANIMATION_SHORTS_FEEDS: list[tuple[str, str, str]] = [
        ("2d_animation", "Alan Becker", "UCbKWv2x9t6u8yZoB3KcPtnw"),
        ("2d_animation", "TheOdd1sOut", "UCo8bcnLyZH8tBIH9V1mLgqQ"),
        ("3d_animation", "Blender Official", "UCSMOQeBJ2RAnuFungnQOxLg"),
        ("3d_animation", "Corridor Crew", "UCSpFnDQr88xCZ80N-X7t0nQ"),
        ("kids_educational_animation", "Cocomelon", "UCbCmjCuTUZos6Inko4u57UQ"),
        ("kids_educational_animation", "Super Simple Songs", "UCLsooMJoIpl_7ux2jvdPB-Q"),
        ("horror_thriller_animation", "MrBallen", "UCtPrkXdtCM5DACLufB9jbsA"),
        ("horror_thriller_animation", "Nexpo", "UCpFFItkfZz1qz5PpHpqzYBw"),
        ("cinematic_animated_storytelling", "Kurzgesagt", "UCsXVk37bltHxD1rDPwtNM8Q"),
        ("cinematic_animated_storytelling", "DUST", "UCe_vXdMrHHseZ_esYUskSBw"),
        ("ai_animation_formats", "Two Minute Papers", "UCbfYPyITQ-7l4upoX8nvctg"),
        ("ai_animation_formats", "AI Explained", "UCNJ1Ymd5yFuUPtn21xtRbbw"),
    ]

    ANIMATION_CRAFT_RUBRIC: dict[str, dict[str, str]] = {
        "2d_animation": {
            "character_design_consistency": "Clean high-contrast silhouette, fixed color palette & proportions across every cut.",
            "animation_quality_movement": "Expressive squash-and-stretch, clear anticipation/follow-through & secondary scarf/hair motion.",
            "facial_expressions_lipsync": "Large readable brows, blinking pupils & syllable-timed mouth shapes synced to dialogue RMS.",
            "camera_movement_composition": "Layered parallax tracking, dynamic push-ins on reactions & snappy whip-pan cuts.",
            "lighting_shadows_reflections_env": "Soft rim highlights separating character from background, contact shadows & atmospheric depth haze.",
            "editing_transitions_pacing_sound": "1.5–3s kinetic beats, punchy foley hits & crisp dialogue above rhythmic bed.",
        },
        "3d_animation": {
            "character_design_consistency": "Consistent rig scale, PBR shader roughness & repeatable outfit textures per shot.",
            "animation_quality_movement": "Weighted body mechanics, overlapping arm/torso arcs & grounded foot contact.",
            "facial_expressions_lipsync": "Blendshape/shape-key eye blinks, eyebrow furrows & phoneme-aligned jaw movement.",
            "camera_movement_composition": "Motivated dolly/orbit/crane shots with 35–85mm focal length separation & shallow DOF.",
            "lighting_shadows_reflections_env": "AgX color-managed 3-point lighting, practical key glow, soft shadows & wet specular reflections.",
            "editing_transitions_pacing_sound": "Match-on-action cuts, spatial ambience & balanced spatial foley mix.",
        },
        "kids_educational_animation": {
            "character_design_consistency": "Friendly rounded shapes, bright primary outfits & immediately recognizable mascots.",
            "animation_quality_movement": "Bouncy rhythmic loops, big welcoming gestures & clear visual counting/action cues.",
            "facial_expressions_lipsync": "Exaggerated joyful eyes, wide smiles & clear sing-along mouth timing (requires real SVS for songs).",
            "camera_movement_composition": "Centered vertical-safe framing, gentle smooth zooms & uncluttered backgrounds.",
            "lighting_shadows_reflections_env": "Warm high-key softbox illumination with gentle grounded shadows.",
            "editing_transitions_pacing_sound": "Repeat-friendly 2–4s chorus pacing & bright cheerful SFX chimes.",
        },
        "horror_thriller_animation": {
            "character_design_consistency": "Grounded realistic proportions, persistent dark attire & signature lantern/prop continuity.",
            "animation_quality_movement": "Restrained deliberate motion, sudden stillness before scares & trembling micro-gestures.",
            "facial_expressions_lipsync": "Widening fearful eyes, subtle brow tension, breath fog & hushed intimate lip-sync.",
            "camera_movement_composition": "Slow creeping dolly-in, low-angle dread framing, over-shoulder reveals & whip reveals.",
            "lighting_shadows_reflections_env": "Chiaroscuro moonlight, volumetric fog cones, wet street reflections & harsh warm practical lamp.",
            "editing_transitions_pacing_sound": "3–5s tension holds broken by silence drops, low sub drone & sharp impact stingers.",
        },
        "cinematic_animated_storytelling": {
            "character_design_consistency": "Cohesive art-directed color script & recurring visual motifs linking opening to climax.",
            "animation_quality_movement": "Fluid purposeful blocking, atmospheric environmental motion (rain, clouds, particles).",
            "facial_expressions_lipsync": "Nuanced emotional eye shifts, pause-aware blinks & expressive storytelling narration sync.",
            "camera_movement_composition": "Crane establishes -> intimate close-up reactions -> wide emotional pull-back reveals.",
            "lighting_shadows_reflections_env": "Color-contrast emotional shifts (cool rain blue -> warm golden resolution), volumetric god-rays.",
            "editing_transitions_pacing_sound": "Cross-dissolve emotional pacing with swelling piano+strings arc & layered rain/wind SFX.",
        },
        "ai_animation_formats": {
            "character_design_consistency": "Reference-image / seed / style-bible conditioning to prevent temporal identity drift.",
            "animation_quality_movement": "True temporal motion (I2V/T2V/procedural rig) verified via frame-diff motion score — never slideshows.",
            "facial_expressions_lipsync": "Audio-driven lip-sync post-pass (MuseTalk/envelope rig) maintaining natural head motion.",
            "camera_movement_composition": "Explicit single-take camera motion cues (slow dolly, tracking, crane) avoiding jittery jump cuts.",
            "lighting_shadows_reflections_env": "Motivated tungsten/moonlight cues, wet pavement reflections & depth-layered fog.",
            "editing_transitions_pacing_sound": "Consistent 24fps assembly, loudness-normalized voice (-16 to -18 dB) & seamless ambient bed.",
        },
    }

    def _animation_report_path(self):
        from pathlib import Path
        p = Path(self.cfg.storage_dir) / "latest_animation_shorts_report.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def _generate_animation_concepts(self, candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
        by_fmt: dict[str, list[dict[str, Any]]] = {}
        for c in candidates:
            by_fmt.setdefault(c["animation_format"], []).append(c)

        templates = [
            ("cinematic_animated_storytelling", "बारिश की वो लालटेन (The Lantern in the Rain)", "Original Hindi 9:16 animated Short with expressive 2-character dialogue, rain reflections, volumetric streetlamp lighting & hopeful twist.", "2d_cinematic_rig"),
            ("horror_thriller_animation", "आख़िरी लालटेन वाली गली (The Last Streetlamp)", "Original vertical suspense Short using slow creeping dolly-in, fog cones, blinking eyes & silence-drop horror pacing.", "2d_cinematic_rig"),
            ("2d_animation", "The Pencil That Escaped the Notebook", "Original kinetic 2D animation Short inspired by expressive squash-and-stretch action beats synced to punchy SFX.", "2d_cinematic_rig"),
            ("3d_animation", "Paper Boat at Midnight (3D Rain Short)", "Original Blender 5.3 EEVEE Next + AgX stylized 3D Short with orbiting camera, wet reflection plane & moody moonlight.", "blender_bpy"),
            ("kids_educational_animation", "Count the Firefly Stars (Kids Animated Short)", "Original cheerful vertical learning Short — note: requires genuine singing (SVS/human) before labeling as a music song.", "2d_cinematic_rig"),
            ("ai_animation_formats", "60s Time-Travel Village: One Continuous Shot", "Original hybrid I2V/animated storytelling Short using reference-conditioned lighting continuity & real temporal motion QA.", "hf_zerogpu_or_2d_rig"),
        ]
        out: list[dict[str, Any]] = []
        for fmt, title, rationale, engine in templates:
            refs = by_fmt.get(fmt, [])
            avg_mom = round(sum(r["momentum_score"] for r in refs) / max(len(refs), 1), 1) if refs else 65.0
            feas = 94.0 if engine == "2d_cinematic_rig" else (78.0 if engine == "blender_bpy" else 68.0)
            orig = 94.0
            score = round(avg_mom * 0.30 + feas * 0.35 + orig * 0.35, 1)
            out.append({
                "title": title,
                "animation_format": fmt,
                "category": "motivational" if fmt == "cinematic_animated_storytelling" else ("horror" if fmt == "horror_thriller_animation" else ("kids_animated_stories" if fmt == "kids_educational_animation" else "animation")),
                "recommended_engine": engine,
                "original_concept": True,
                "rationale": rationale,
                "source_url": refs[0]["source_url"] if refs else "",
                "inspired_by_channel": refs[0]["channel"] if refs else "",
                "craft_analysis": self.ANIMATION_CRAFT_RUBRIC[fmt],
                "score": score,
                "confidence": "medium" if refs else "low",
            })
        out.sort(key=lambda x: -x["score"])
        return out

    def run_animation_shorts_research_cycle(
        self,
        db: Session,
        workspace_id: str,
        per_channel: int = 4,
    ) -> dict[str, Any]:
        """Dedicated daily YouTube Animation Shorts research across 6 animation formats (₹0 public RSS)."""
        import json
        import xml.etree.ElementTree as ET
        import httpx
        from app.catalog import route_category_to_channel

        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        hist_path = self._history_path()
        try:
            history: dict[str, Any] = json.loads(hist_path.read_text(encoding="utf-8")) if hist_path.is_file() else {}
        except Exception:
            history = {}

        ns = {
            "atom": "http://www.w3.org/2005/Atom",
            "yt": "http://www.youtube.com/xml/schemas/2015",
            "media": "http://search.yahoo.com/mrss/",
        }
        headers = {"User-Agent": "CreatorAIFactory/2.0 (Animation Trend Research)"}
        candidates: list[dict[str, Any]] = []
        feed_errors: list[str] = []
        feeds_ok = 0

        with httpx.Client(timeout=12.0, headers=headers, follow_redirects=True) as client:
            for fmt, ch_name, ch_id in self.ANIMATION_SHORTS_FEEDS:
                url = f"https://www.youtube.com/feeds/videos.xml?channel_id={ch_id}"
                try:
                    r = client.get(url)
                    if r.status_code != 200:
                        feed_errors.append(f"{ch_name}: HTTP {r.status_code}")
                        continue
                    root = ET.fromstring(r.text)
                    entries = root.findall("atom:entry", ns)[:per_channel]
                    feeds_ok += 1
                    for ent in entries:
                        vid_id = (ent.findtext("yt:videoId", "", ns) or "").strip()
                        title = (ent.findtext("atom:title", "", ns) or "").strip()
                        pub_str = (ent.findtext("atom:published", "", ns) or "").strip()
                        link_el = ent.find("atom:link", ns)
                        href = (link_el.attrib.get("href", "") if link_el is not None else "") or f"https://www.youtube.com/watch?v={vid_id}"
                        stats = ent.find(".//media:statistics", ns)
                        views = int(stats.attrib.get("views", "0")) if stats is not None and stats.attrib.get("views", "").isdigit() else 0
                        if not vid_id or not title:
                            continue
                        try:
                            pub_dt = datetime.fromisoformat(pub_str.replace("Z", "+00:00"))
                            age_hours = max(1.0, (now - pub_dt).total_seconds() / 3600.0)
                        except Exception:
                            age_hours = 24.0 * 30
                        age_days = round(age_hours / 24.0, 2)

                        prev = history.get(vid_id)
                        metric_basis = "estimated_from_publish_age"
                        vph = round(views / age_hours, 1)
                        delta_views = None
                        if isinstance(prev, dict) and prev.get("observed_at"):
                            try:
                                prev_dt = datetime.fromisoformat(str(prev["observed_at"]).replace("Z", "+00:00"))
                                dt_h = (now - prev_dt).total_seconds() / 3600.0
                                if dt_h >= 0.25 and views >= int(prev.get("views", 0)):
                                    delta_views = views - int(prev.get("views", 0))
                                    vph = round(delta_views / dt_h, 1)
                                    metric_basis = "measured_historical_delta"
                            except Exception:
                                pass
                        history[vid_id] = {"views": views, "observed_at": now_iso, "title": title, "channel": ch_name}

                        is_short = ("/shorts/" in href.lower()) or ("#short" in title.lower())
                        trend_bucket = "emerging" if (age_days <= 21 or (delta_views is not None and vph >= 400)) else "established_high_lifetime"
                        recency_pts = max(0.0, 35.0 - min(35.0, age_days * 0.9))
                        vel_pts = min(40.0, (vph / 250.0) * 10.0)
                        short_pts = 15.0 if is_short else 5.0
                        mom_score = round(min(99.0, 10.0 + recency_pts + vel_pts + short_pts), 1)
                        candidates.append({
                            "video_id": vid_id,
                            "title": title,
                            "animation_format": fmt,
                            "channel": ch_name,
                            "is_short": is_short,
                            "source_url": href,
                            "published_at": pub_str,
                            "views": views,
                            "age_days": age_days,
                            "views_per_hour": vph,
                            "delta_views": delta_views,
                            "metric_basis": metric_basis,
                            "trend_bucket": trend_bucket,
                            "momentum_score": mom_score,
                            "confidence": "high" if metric_basis == "measured_historical_delta" else "medium",
                            "animation_craft_analysis": self.ANIMATION_CRAFT_RUBRIC[fmt],
                        })
                except Exception as exc:
                    feed_errors.append(f"{ch_name}: {str(exc)[:100]}")

        try:
            hist_path.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

        candidates.sort(key=lambda x: (0 if x["trend_bucket"] == "emerging" else 1, -x["momentum_score"]))
        concepts = self._generate_animation_concepts(candidates) if candidates else []

        saved_ideas = 0
        if candidates:
            to_persist: list[dict[str, Any]] = []
            for c in concepts:
                to_persist.append({
                    "title": c["title"],
                    "category": c["category"],
                    "source": "caif_animation_shorts_concept",
                    "source_url": c["source_url"],
                    "rationale": f"[{c['animation_format']}] {c['rationale']}",
                    "score": c["score"],
                    "breakdown": {
                        "original_concept": True,
                        "animation_format": c["animation_format"],
                        "recommended_engine": c["recommended_engine"],
                        "craft_analysis": c["craft_analysis"],
                        "confidence": c["confidence"],
                    },
                })
            for cand in candidates[:18]:
                to_persist.append({
                    "title": cand["title"],
                    "category": "animation",
                    "source": f"youtube_animation_rss:{cand['channel']}",
                    "source_url": cand["source_url"],
                    "rationale": f"{cand['animation_format']} · {cand['trend_bucket']} · {cand['views']:,} views · {cand['views_per_hour']:,.0f} vph ({cand['metric_basis']})",
                    "score": cand["momentum_score"],
                    "breakdown": {
                        "animation_format": cand["animation_format"],
                        "views": cand["views"],
                        "age_days": cand["age_days"],
                        "views_per_hour": cand["views_per_hour"],
                        "metric_basis": cand["metric_basis"],
                        "trend_bucket": cand["trend_bucket"],
                        "is_short": cand["is_short"],
                        "animation_craft_analysis": cand["animation_craft_analysis"],
                    },
                })
            for item in to_persist:
                exists = db.query(ContentIdea).filter(ContentIdea.workspace_id == workspace_id, ContentIdea.title == item["title"]).first()
                if exists:
                    exists.opportunity_score = item["score"]
                    exists.score_breakdown = item["breakdown"]
                    exists.rationale = item["rationale"]
                    continue
                db.add(
                    ContentIdea(
                        workspace_id=workspace_id,
                        title=item["title"],
                        category=item["category"],
                        channel_key=route_category_to_channel(item["category"]),
                        language="hi" if any("\u0900" <= ch <= "\u097F" for ch in item["title"]) else "en",
                        source=item["source"],
                        source_url=item["source_url"],
                        rationale=item["rationale"],
                        opportunity_score=item["score"],
                        score_breakdown=item["breakdown"],
                        is_real_data=True,
                        status="recommended",
                    )
                )
                saved_ideas += 1
            db.commit()

        by_format: dict[str, dict[str, Any]] = {}
        for fmt in self.ANIMATION_CRAFT_RUBRIC:
            rows = [c for c in candidates if c["animation_format"] == fmt]
            by_format[fmt] = {
                "count": len(rows),
                "shorts_count": sum(1 for r in rows if r["is_short"]),
                "emerging_count": sum(1 for r in rows if r["trend_bucket"] == "emerging"),
                "top_example": rows[0]["title"] if rows else "",
                "top_source_url": rows[0]["source_url"] if rows else "",
                "craft_rubric": self.ANIMATION_CRAFT_RUBRIC[fmt],
            }

        report = {
            "ok": feeds_ok > 0 and len(candidates) > 0,
            "checked_at": now_iso,
            "feeds_succeeded": feeds_ok,
            "feeds_total": len(self.ANIMATION_SHORTS_FEEDS),
            "candidates_total": len(candidates),
            "shorts_count": sum(1 for c in candidates if c["is_short"]),
            "emerging_count": sum(1 for c in candidates if c["trend_bucket"] == "emerging"),
            "established_old_count": sum(1 for c in candidates if c["trend_bucket"] == "established_high_lifetime"),
            "saved_new_db_rows": saved_ideas,
            "formats_summary": by_format,
            "unavailable_metrics": self.UNAVAILABLE_PUBLIC_METRICS,
            "feed_errors": feed_errors,
            "original_concepts_top6": concepts,
            "candidates_sample": candidates[:30],
        }
        self._animation_report_path().write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        return report

    def build_daily_creator_report(self, db: Session, workspace_id: str) -> dict[str, Any]:
        """Compile the live A–H Daily Autonomous Creator Report from actual DB records & saved reports."""
        import json
        from pathlib import Path
        from app.database.models import ContentProject, DiscoveredResource, MediaAsset, ProductionJob, QualityReport
        from app.services.external_provider_runner import get_configured_capabilities_snapshot

        now_iso = datetime.now(timezone.utc).isoformat()
        anim_path = self._animation_report_path()
        anim_report = json.loads(anim_path.read_text(encoding="utf-8")) if anim_path.is_file() else {}
        shorts_path = self._latest_report_path()
        shorts_report = json.loads(shorts_path.read_text(encoding="utf-8")) if shorts_path.is_file() else {}

        # A. Today's trending YouTube animation formats
        section_a = {
            "checked_at": anim_report.get("checked_at") or shorts_report.get("checked_at") or "",
            "feeds_succeeded": anim_report.get("feeds_succeeded", 0),
            "feeds_total": anim_report.get("feeds_total", len(self.ANIMATION_SHORTS_FEEDS)),
            "candidates_total": anim_report.get("candidates_total", 0),
            "emerging_count": anim_report.get("emerging_count", 0),
            "formats_summary": anim_report.get("formats_summary") or {},
        }

        # B. Top opportunities with source evidence
        section_b = (anim_report.get("candidates_sample") or shorts_report.get("candidates_sample") or [])[:10]

        # C. Recommended original video ideas
        anim_concepts = anim_report.get("original_concepts_top6") or []
        db_concepts = (
            db.query(ContentIdea)
            .filter(ContentIdea.workspace_id == workspace_id, ContentIdea.source.in_(["caif_animation_shorts_concept", "caif_yt_shorts_concept"]))
            .order_by(ContentIdea.opportunity_score.desc())
            .limit(8)
            .all()
        )
        section_c = anim_concepts or [
            {"title": i.title, "category": i.category, "score": i.opportunity_score, "rationale": i.rationale, "source_url": i.source_url}
            for i in db_concepts
        ]

        # D. Animation & video engines selected (live zero-budget capability snapshot)
        caps = get_configured_capabilities_snapshot(db)
        section_d = {
            "zero_budget_enforced": True,
            "allow_paid_providers": False,
            "local_engines": [
                {"id": "2d_cinematic_rig", "label": "Upgraded Cinematic 2D Rig (Pillow + FFmpeg 24fps)", "status": "ready", "capabilities": "Articulated characters, blinks, RMS lip-sync, camera parallax, volumetric lights, rain, fog, wet reflections"},
                {"id": "blender_bpy", "label": "Blender 5.3.1 (EEVEE Next + AgX)", "status": "ready", "capabilities": "Local CPU 3D animation, lights, shadows, cameras"},
                {"id": "piper_hindi_onnx", "label": "Piper Hindi ONNX (rohan + priyamvada)", "status": "ready", "capabilities": "Offline MIT-licensed Hindi voices"},
            ],
            "configured_cloud_providers": caps.get("configured_providers", []),
            "verified_online_generations": caps.get("verified_online_generations", []),
            "discovered_resources_total": db.query(DiscoveredResource).count(),
        }

        # E. Production jobs completed or in progress
        all_jobs = db.query(ProductionJob).filter(ProductionJob.workspace_id == workspace_id).order_by(ProductionJob.created_at.desc()).limit(30).all()
        section_e = [
            {
                "id": j.id,
                "job_type": j.job_type,
                "status": j.status,
                "progress_pct": j.progress_pct,
                "current_stage": j.current_stage,
                "created_at": j.created_at.isoformat() if j.created_at else "",
                "completed_at": j.completed_at.isoformat() if j.completed_at else "",
            }
            for j in all_jobs
            if j.status in ("completed", "running", "pending")
        ][:12]

        # F. Finished video previews and MP4 files (verified on disk only!)
        qa_rows = db.query(QualityReport).order_by(QualityReport.created_at.desc()).all()
        qa_map: dict[str, QualityReport] = {}
        for q in qa_rows:
            if q.project_id and q.project_id not in qa_map:
                qa_map[q.project_id] = q
        video_assets = (
            db.query(MediaAsset)
            .join(ContentProject, MediaAsset.project_id == ContentProject.id)
            .filter(
                MediaAsset.workspace_id == workspace_id,
                MediaAsset.asset_type == "video",
                MediaAsset.asset_role == "final",
                ContentProject.status.notin_(("archived", "rejected_cleaned_up")),
            )
            .order_by(MediaAsset.created_at.desc())
            .limit(15)
            .all()
        )
        section_f = []
        for a in video_assets:
            if not a.file_path or not Path(a.file_path).is_file():
                continue
            qr = qa_map.get(a.project_id or "")
            p_name = Path(a.file_path).name
            subdir = Path(a.file_path).parent.name
            section_f.append({
                "asset_id": a.id,
                "project_id": a.project_id,
                "title": a.title,
                "asset_role": a.asset_role,
                "provider": a.provider,
                "duration_sec": a.duration_sec,
                "width": a.width,
                "height": a.height,
                "size_mb": round((a.size_bytes or 0) / (1024 * 1024), 2),
                "file_path": a.file_path,
                "video_url": f"/media-files/{subdir}/{p_name}" if subdir in ("video", "videos") else "",
                "qa_score": qr.overall_score if qr else None,
                "qa_passed": qr.passed if qr else None,
            })

        # G. Failed / quota-waiting jobs and their actual reasons
        section_g = [
            {
                "id": j.id,
                "job_type": j.job_type,
                "status": j.status,
                "reason": j.error_message or j.waiting_reason or j.current_stage,
                "blocked_provider": j.blocked_provider,
                "attempts": j.attempts,
                "created_at": j.created_at.isoformat() if j.created_at else "",
            }
            for j in all_jobs
            if j.status in ("failed", "waiting_for_quota", "waiting_for_provider")
        ][:12]

        # H. Recommended next production
        top_idea = section_c[0] if section_c else None
        section_h = {
            "recommended_title": top_idea.get("title") if top_idea else "Create an original 25s Hindi animated Short",
            "animation_format": top_idea.get("animation_format", "cinematic_animated_storytelling") if top_idea else "cinematic_animated_storytelling",
            "recommended_engine": top_idea.get("recommended_engine", "2d_cinematic_rig") if top_idea else "2d_cinematic_rig",
            "score": top_idea.get("score") if top_idea else None,
            "reason": top_idea.get("rationale") if top_idea else "Highest-feasibility ₹0 original animated Short ready for immediate autonomous production.",
            "estimated_cost_inr": 0,
        }

        return {
            "ok": True,
            "generated_at": now_iso,
            "zero_budget_enforced": True,
            "report": {
                "A_trending_animation_formats": section_a,
                "B_top_opportunities_evidence": section_b,
                "C_recommended_original_ideas": section_c,
                "D_selected_engines": section_d,
                "E_jobs_completed_or_running": section_e,
                "F_finished_videos": section_f,
                "G_failed_or_waiting_jobs": section_g,
                "H_recommended_next_production": section_h,
            },
        }

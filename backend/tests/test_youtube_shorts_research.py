from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.database.models import Workspace
from app.database.session import SessionLocal
from app.main import app
from app.services.scheduler import ensure_daily_youtube_shorts_job
from app.services.trends_service import TrendDiscoveryService


def _fake_atom(video_id: str, title: str, published_iso: str, views: int, is_short: bool = True) -> str:
    url = f"https://www.youtube.com/shorts/{video_id}" if is_short else f"https://www.youtube.com/watch?v={video_id}"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/">
  <entry>
    <yt:videoId>{video_id}</yt:videoId>
    <title>{title}</title>
    <link rel="alternate" href="{url}"/>
    <published>{published_iso}</published>
    <media:group>
      <media:description>Sample public metadata</media:description>
      <media:community><media:statistics views="{views}"/></media:community>
    </media:group>
  </entry>
</feed>"""


def test_shorts_emerging_vs_old_and_velocity_delta(tmp_path):
    svc = TrendDiscoveryService()
    recent_iso = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    old_iso = (datetime.now(timezone.utc) - timedelta(days=250)).isoformat()

    def fake_get(url, *args, **kwargs):
        r = MagicMock()
        r.status_code = 200
        if "UCtPrkXdtCM5DACLufB9jbsA" in url:
            r.text = _fake_atom("vid_new_1", "New Horror Short #shorts", recent_iso, 50000, True)
        else:
            r.text = _fake_atom("vid_old_1", "Old Classic Video", old_iso, 5000000, False)
        return r

    fake_client = MagicMock()
    fake_client.__enter__.return_value = fake_client
    fake_client.__exit__.return_value = False
    fake_client.get.side_effect = fake_get

    with (
        patch.object(svc, "_history_path", return_value=tmp_path / "hist.json"),
        patch("httpx.Client", return_value=fake_client),
    ):
        r1 = svc.fetch_youtube_shorts_public_research(per_channel=2)
        assert r1["ok"] is True
        by_id = {c["video_id"]: c for c in r1["candidates"]}
        assert by_id["vid_new_1"]["trend_bucket"] == "emerging"
        assert by_id["vid_new_1"]["metric_basis"] == "estimated_from_publish_age"
        assert by_id["vid_old_1"]["trend_bucket"] == "established_high_lifetime"
        assert "shorts_feed_impressions" in r1["unavailable_metrics"]

        concepts = svc.generate_original_concepts(r1["candidates"])
        assert len(concepts) == 5
        assert all(c["original_concept"] is True for c in concepts)
        assert concepts[0]["score"] >= concepts[-1]["score"]


def test_daily_schedule_idempotent_and_api_latest():
    db = SessionLocal()
    try:
        ws = db.query(Workspace).first()
        j1 = ensure_daily_youtube_shorts_job(db, ws.id)
        j2 = ensure_daily_youtube_shorts_job(db, ws.id)
        assert j1 is not None and j1.id == j2.id
    finally:
        db.close()

    client = TestClient(app)
    r = client.get("/api/trends/shorts-latest")
    assert r.status_code == 200 and r.json()["ok"] is True

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import Base, DiscoveredResource, DiscoverySource
from app.providers.intelligence import ProviderIntelligenceService


def _mem_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_dynamic_seed_never_overwrites_and_unverified_never_auto_trusted():
    db = _mem_db()
    svc = ProviderIntelligenceService()
    try:
        s1 = svc.seed_default_sources_if_empty(db)
        assert s1["added_sources"] >= 6
        assert s1["added_resources"] >= 20
        # Calling again adds zero duplicates
        s2 = svc.seed_default_sources_if_empty(db)
        assert s2["added_sources"] == 0 and s2["added_resources"] == 0

        # Add a brand-new dynamic provider via DB record ONLY (zero code edits!)
        new_prov = DiscoveredResource(
            resource_key="dyn_test_free_video",
            name="Dynamic Free Video Test",
            adapter_type="gradio_space",
            endpoint_url="https://example.org/api/free-video",
            capabilities=["video"],
            classification="FREE_CLOUD_COMPUTE",
            verification_status="pending_verification",
            production_enabled=False,
            card_required=False,
            commercial_safe=True,
            quality_score=99.0,
        )
        db.add(new_prov)
        db.commit()

        # MUST NOT be selected while pending_verification!
        best_before = svc.select_best_verified_resource(db, "video")
        assert best_before["selected"]["resource_key"] != "dyn_test_free_video"

        # Once verified & enabled -> immediately becomes top choice without code edits!
        new_prov.verification_status = "verified"
        new_prov.production_enabled = True
        new_prov.last_checked_at = datetime.now(timezone.utc) - timedelta(hours=48)
        db.commit()
        best_after = svc.select_best_verified_resource(db, "video")
        assert best_after["selected"]["resource_key"] == "dyn_test_free_video"

        # Simulate endpoint turning PAID (HTTP 402) during scheduled recheck -> auto-disabled & fallback chosen!
        mock_resp = MagicMock(status_code=402)
        with patch("httpx.get", return_value=mock_resp):
            rechk = svc.recheck_existing_resources(db, stale_hours=24, limit=5)
        assert "dyn_test_free_video" in rechk["auto_disabled"]
        db.refresh(new_prov)
        assert new_prov.verification_status == "paid_blocked"
        assert new_prov.production_enabled is False

        fallback = svc.select_best_verified_resource(db, "video")
        assert fallback["ok"] is True
        assert fallback["selected"]["resource_key"] != "dyn_test_free_video"
    finally:
        db.close()


def test_dynamic_discovery_saves_new_hf_space_as_pending_only():
    db = _mem_db()
    svc = ProviderIntelligenceService()
    try:
        db.add(DiscoverySource(
            source_key="hf_test_src",
            source_type="hf_space_search",
            target="video",
            label="Test HF Search",
            enabled=True,
            check_interval_hours=24,
        ))
        db.commit()
        fake_resp = MagicMock(status_code=200)
        fake_resp.json.return_value = [{"id": "example/brand-new-video-space", "likes": 420}]
        with patch("httpx.get", return_value=fake_resp):
            out = svc.run_dynamic_discovery(db, max_sources=1, respect_schedule=False)
        assert out["newly_discovered_count"] == 1
        row = db.query(DiscoveredResource).filter(DiscoveredResource.resource_key == "hf_space_example_brand-new-video-space").first()
        assert row is not None
        assert row.verification_status == "pending_verification"
        assert row.production_enabled is False  # NEVER auto-trusted!
    finally:
        db.close()

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.services.auto_director import auto_direct_topic

client = TestClient(app)


def test_auto_direct_classifies_horror_topic_and_enforces_3min():
    res = auto_direct_topic(
        topic="एक सुनसान रेलवे स्टेशन पर रात 12 बजे भूतहा ट्रेन आती है",
        auto_fetch_cc0=False,
        probe_github=False,
    )
    assert res["ok"] is True
    assert res["zero_budget_enforced"] is True
    assert res["auto_decisions"]["category"] == "horror"
    assert res["auto_decisions"]["language"] == "hi"
    assert res["auto_decisions"]["min_duration_sec"] >= 180
    assert res["auto_decisions"]["lighting_preset"] == "horror_platform_night"
    assert res["director_pack_summary"]["total_duration_sec"] >= 180
    assert "moonless_golf" in {a["asset_id"] for a in res["cc0_assets_prepared"]}


def test_auto_direct_classifies_data_eng_and_kids():
    de = auto_direct_topic(topic="Explain PySpark shuffle skew and AQE tuning", auto_fetch_cc0=False, probe_github=False)
    assert de["auto_decisions"]["category"] == "data_engineering"
    assert de["auto_decisions"]["lighting_preset"] == "data_eng_studio_key"

    kids = auto_direct_topic(topic="Cheerful nursery rhyme song for kids about stars", auto_fetch_cc0=False, probe_github=False)
    assert kids["auto_decisions"]["category"] == "kids_animated_songs"
    assert kids["auto_decisions"]["language"] == "en"
    assert kids["auto_decisions"]["lighting_preset"] == "claymation_warm_softbox"


def test_auto_direct_endpoint():
    r = client.post(
        "/api/production/auto-direct",
        json={"topic": "Night highway motorcycle ghost thriller 2:17 AM", "auto_fetch_cc0": False, "probe_github": False},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["ok"] is True
    assert d["auto_decisions"]["lighting_preset"] == "highway_fog_217am"
    assert len(d["selected_opensource_stack"]) >= 4
    assert "safety_policy" in d

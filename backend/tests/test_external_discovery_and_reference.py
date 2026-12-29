from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.services.external_provider_runner import (
    BUCKET_DEMO_ONLY,
    BUCKET_LOCAL_GPU,
    BUCKET_PAID_ONLY,
    BUCKET_QUOTA_LIMITED,
    BUCKET_UNAVAILABLE,
    classify_external_resource,
)
from app.services.reference_studio import (
    analyze_reference_image,
    analyze_reference_url,
    build_original_blueprint,
    match_generation_engine,
)


def test_7_bucket_classification_honesty():
    assert classify_external_resource(is_paid=True) == BUCKET_PAID_ONLY
    assert classify_external_resource(reachable=False) == BUCKET_UNAVAILABLE
    assert classify_external_resource(has_public_space=True, quota_limited=True) == BUCKET_QUOTA_LIMITED
    assert classify_external_resource(has_public_space=True, quota_limited=False) == BUCKET_DEMO_ONLY
    assert classify_external_resource(has_public_space=False, requires_gpu_weights=True, license_str="Apache-2.0") == BUCKET_LOCAL_GPU


def test_instagram_url_honestly_blocked_and_upload_requested():
    res = analyze_reference_url("https://www.instagram.com/reel/Cxyz12345/")
    assert res["ok"] is False
    assert res["accessible"] is False
    assert res["action_required"] == "upload_mp4"
    assert "will NOT pretend" in res["error"]


def test_reference_image_and_15_point_blueprint(tmp_path: Path):
    img = tmp_path / "ref.jpg"
    Image.new("RGB", (640, 360), (20, 30, 80)).save(img, "JPEG")
    an = analyze_reference_image(img)
    assert an["ok"] is True
    assert an["color_and_lighting"]["color_temp"] == "cool_blue_cyan"
    bp = build_original_blueprint(an, original_topic="Original midnight thriller", reference_style="2d")
    assert len(bp["blueprint_15_points"]) == 15
    assert "original" in bp["originality_policy"].lower()
    assert bp["engine_matching"]["selected_visual_engine"] is not None


def test_engine_matching_singing_safety():
    m = match_generation_engine(reference_style="kids", needs_singing=True)
    assert "NEVER be used as singing" in m["singing_warning"]


def test_reference_and_external_endpoints():
    client = TestClient(app)
    r = client.post("/api/reference/match-engine", json={"reference_style": "3d", "needs_hindi_voice": True})
    assert r.status_code == 200 and r.json()["selected_visual_engine"] is not None
    ig = client.post("/api/reference/analyze-url", json={"url": "https://instagram.com/reel/test/"})
    assert ig.status_code == 200 and ig.json()["analysis"]["action_required"] == "upload_mp4"
    cc = client.get("/api/providers/configured-capabilities")
    assert cc.status_code == 200
    body = cc.json()
    assert body["zero_budget_enforced"] is True and body["allow_paid_providers"] is False
    assert body["configured_count"] >= 2
    import re
    raw = str(body)
    assert not re.search(r"AIza[0-9A-Za-z\-_]{20,}", raw)
    assert not re.search(r"hf_[0-9A-Za-z]{20,}", raw)
    assert not re.search(r"gsk_[0-9A-Za-z]{20,}", raw)

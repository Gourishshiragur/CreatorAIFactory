from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.services.cinematic_lighting import (
    LIGHTING_PRESETS,
    OPENSOURCE_ANIMATION_STACK,
    build_blender_lighting_snippet,
)

client = TestClient(app)


def test_opensource_stack_and_lighting_endpoints():
    r1 = client.get("/api/animation/opensource-stack")
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["ok"] is True and d1["zero_budget_enforced"] is True
    ids = {x["id"] for x in d1["stack"]}
    assert {"wan22_ti2v_5b", "framepack", "musetalk_15", "ic_light", "polyhaven_cc0", "blender_eevee_agx_gp3"}.issubset(ids)

    r2 = client.get("/api/animation/lighting-presets?preset_id=horror_platform_night")
    assert r2.status_code == 200
    d2 = r2.json()
    assert "AgX" in d2["blender_bpy_snippet"]
    assert "ShaderNodeVolumePrincipled" in d2["blender_bpy_snippet"]
    assert "use_dof = True" in d2["blender_bpy_snippet"]

    for pid in LIGHTING_PRESETS:
        snip = build_blender_lighting_snippet(pid)
        assert "CAIF_Key" in snip and "CAIF_Rim" in snip
    assert len(OPENSOURCE_ANIMATION_STACK) >= 12

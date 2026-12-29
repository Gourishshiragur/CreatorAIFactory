from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.agents.registry import AGENT_MAP
from app.database.models import Base, User, Workspace
from app.services.hybrid_animation_router import HybridAnimationRouter
from app.workflows.orchestrator import CAIFOrchestrator


def _mem_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_director_producer_gate_strict_style_matching():
    r = HybridAnimationRouter()

    # Realistic human AI video -> ONLY genuine AI video approved; 2D / 3D / slideshow HARD-BLOCKED!
    real_payload = {"title": "Platform 0", "topic": "Realistic live-action human horror film shot on ARRI Alexa 35mm", "category": "horror"}
    assert r.director_producer_gate(real_payload, "ai_video_gen")["approved"] is True
    assert r.director_producer_gate(real_payload, "animation_2d")["approved"] is False
    assert r.director_producer_gate(real_payload, "animation_3d")["approved"] is False
    assert r.director_producer_gate(real_payload, "static_image_slideshow")["approved"] is False

    # Clay motion -> clay AI video or blender_clay_3d approved; flat 2D HARD-BLOCKED!
    clay_payload = {"title": "Clay Story", "topic": "Handmade stop-motion clay motion film about father and son"}
    assert r.director_producer_gate(clay_payload, "ai_video_gen")["approved"] is True
    assert r.director_producer_gate(clay_payload, "blender_clay_3d")["approved"] is True
    assert r.director_producer_gate(clay_payload, "animation_2d")["approved"] is False

    # 3D animation -> Blender 3D / AI video approved; 2D HARD-BLOCKED!
    d3_payload = {"title": "3D Kids", "topic": "3D animation Pixar style story", "category": "kids_animated_stories"}
    assert r.director_producer_gate(d3_payload, "animation_3d")["approved"] is True
    assert r.director_producer_gate(d3_payload, "animation_2d")["approved"] is False

    # 2D animation -> 2D or 2D-locked AI video approved; 3D HARD-BLOCKED!
    d2_payload = {"title": "Shinkai Short", "topic": "Emotional 2D anime Shinkai story about autism father and son", "visual_style": "2d_anime"}
    assert r.director_producer_gate(d2_payload, "animation_2d")["approved"] is True
    assert r.director_producer_gate(d2_payload, "ai_video_gen")["approved"] is True
    assert r.director_producer_gate(d2_payload, "animation_3d")["approved"] is False

    # Sample quality checks block static slideshow / low motion / clipping / failed posture even on matching engine!
    bad_sample = {"is_static_slideshow": True, "motion_score": 0.4, "clipping_risk": True, "posture_qa_passed": False}
    rep = AGENT_MAP["lead_orchestrator"].review_template_before_full_render(real_payload, "ai_video_gen", sample_meta=bad_sample)
    assert rep["approved"] is False
    assert rep["decision"] == "rejected_hold_for_match"
    assert len(rep["defects"]) == 4

    good_sample = {"is_static_slideshow": False, "motion_score": 14.2, "clipping_risk": False, "posture_qa_passed": True, "rendered_style": "realistic_human_ai"}
    ok_rep = AGENT_MAP["lead_orchestrator"].review_template_before_full_render(real_payload, "ai_video_gen", sample_meta=good_sample)
    assert ok_rep["approved"] is True and ok_rep["decision"] == "auto_approved"


def test_orchestrator_halts_before_wasting_render_on_style_mismatch():
    db = _mem_db()
    try:
        u = User(email="dir@caif.local", display_name="Director")
        db.add(u)
        db.flush()
        ws = Workspace(user_id=u.id, name="Main")
        db.add(ws)
        db.commit()

        # User asked for realistic human live-action horror, mode erroneously set to 2d_procedural!
        res = CAIFOrchestrator().run_workflow(
            db=db,
            workspace_id=ws.id,
            job_type="full_production",
            payload={
                "title": "Realistic Horror Check",
                "topic": "Photorealistic live-action human horror film, no cartoon",
                "category": "horror",
                "animation_mode": "2d_procedural",
            },
            # Skip earlier stages so test hits the Director/Producer gate directly in <10ms!
            initial_state={
                "_completed_steps": [
                    "lead_orchestrator", "provider_intelligence", "research", "fact_check",
                    "content_strategist", "scriptwriter_lyrics", "duration_planning",
                    "storyboard", "character_design", "voice_tts", "music", "sound_design",
                ]
            },
        )
        assert res["ok"] is False
        assert res["waiting_step"] == "animation_2d"
        assert "Style mismatch" in res["waiting_reason"]
        assert res["context_state"]["director_gate_report"]["approved"] is False
    finally:
        db.close()

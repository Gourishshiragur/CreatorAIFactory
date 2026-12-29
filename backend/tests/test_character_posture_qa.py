from __future__ import annotations

from app.providers.cloud_video import (
    CLAYMATION_NEGATIVE_PROMPT,
    POSTURE_AND_GRIP_NEGATIVE_PROMPT,
    REALISTIC_CINEMATIC_NEGATIVE,
    CloudVideoAdapter,
)
from app.services.character_factory import (
    build_animation_prompt_block,
    evaluate_pose_telemetry,
)


def test_shared_prompt_blocks_and_negative_prompts():
    # RIG alias maps cleanly to permanent rish_father identity
    blk = build_animation_prompt_block(["rig", "ved"], action="walk", prop_name="wooden block", framing="full_body")
    assert "Rish (Indian Father, 35)" in blk["positive"]
    assert "Ved (Indian Boy, 2, Autistic)" in blk["positive"]
    assert "without crouched or bent-knee walking" in blk["positive"]
    assert "wooden block" in blk["positive"]
    assert "Full-body wide framing" in blk["positive"]
    assert "floating props" in blk["negative"]
    assert "NEVER guarantee" in blk["qa_note"] or "verify actual frames" in blk["qa_note"]

    assert POSTURE_AND_GRIP_NEGATIVE_PROMPT in REALISTIC_CINEMATIC_NEGATIVE
    assert POSTURE_AND_GRIP_NEGATIVE_PROMPT in CLAYMATION_NEGATIVE_PROMPT

    pack = CloudVideoAdapter().build_scene_prompt_pack(
        project_title="Rish and Ved Morning Walk",
        category="family",
        language="hi",
        scenes=[{"title": "Walking together", "visual_description": "Rish walks holding a wooden toy beside Ved", "action": "walk", "prop": "wooden toy"}],
    )
    assert "1.76m" in pack["scenes"][0]["prompt"]
    assert "0.88m" in pack["scenes"][0]["prompt"]
    assert "bent knees while standing" in pack["scenes"][0]["negative_prompt"]


def test_pose_telemetry_validator_rejects_defects_and_passes_clean_motion():
    # Clean upright standing holding object -> PASS
    good_stand = [
        {"knee_bend_deg": 0.0, "spine_lean_deg": 0.5, "hip_z_m": 0.96, "min_foot_z_m": 0.004, "hand_to_prop_m": 0.012, "height_m": 1.76},
        {"knee_bend_deg": 1.0, "spine_lean_deg": 0.8, "hip_z_m": 0.96, "min_foot_z_m": 0.005, "hand_to_prop_m": 0.015, "height_m": 1.76},
    ]
    assert evaluate_pose_telemetry(good_stand, action="hold_object", require_prop=True)["passed"] is True

    # Bent knee / squatting / bouncing standing -> FAIL
    bad_stand = [
        {"knee_bend_deg": 24.0, "spine_lean_deg": 12.0, "hip_z_m": 0.96, "min_foot_z_m": 0.08, "hand_to_prop_m": 0.14, "height_m": 1.76},
        {"knee_bend_deg": 18.0, "spine_lean_deg": 4.0, "hip_z_m": 0.88, "min_foot_z_m": 0.00, "hand_to_prop_m": 0.02, "height_m": 1.65},
    ]
    res = evaluate_pose_telemetry(bad_stand, action="hold_object", require_prop=True)
    assert res["passed"] is False
    assert len(res["defects"]) == 6

    # Balanced upright walk (minimal straight-leg bend <= 12 deg) -> PASS
    good_walk = [
        {"knee_bend_deg": 0.0, "spine_lean_deg": 0.0, "hip_z_m": 0.96, "min_foot_z_m": 0.00, "height_m": 1.76},
        {"knee_bend_deg": 5.7, "spine_lean_deg": 0.5, "hip_z_m": 0.968, "min_foot_z_m": 0.012, "height_m": 1.76},
    ]
    assert evaluate_pose_telemetry(good_walk, action="walk")["passed"] is True

    # Crouched / bent-knee exaggerated walk (27.5 deg old bug!) -> FAIL
    bad_walk = [
        {"knee_bend_deg": 27.5, "spine_lean_deg": 2.3, "hip_z_m": 0.96, "min_foot_z_m": 0.0, "height_m": 1.76},
        {"knee_bend_deg": 12.0, "spine_lean_deg": 1.0, "hip_z_m": 0.992, "min_foot_z_m": 0.01, "height_m": 1.76},
    ]
    wres = evaluate_pose_telemetry(bad_walk, action="walk")
    assert wres["passed"] is False
    assert any("Knee bend" in d for d in wres["defects"])
    assert any("bounce" in d for d in wres["defects"])

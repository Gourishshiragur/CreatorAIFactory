"""Schema helper & validator ensuring every Academy lesson has genuine Lessons A–G depth."""

from __future__ import annotations

from typing import Any


def build_lesson(
    *,
    module_number: int,
    lesson_number: int,
    slug: str,
    title: str,
    difficulty: str,
    estimated_minutes: int,
    a_simple: str,
    a_definition: str,
    a_why: str,
    a_analogy: str,
    a_where_used: list[str],
    a_prerequisites: list[str],
    b_architecture: str,
    b_components: list[str],
    b_internal_execution: str,
    b_data_flow: str,
    b_lifecycle: list[str],
    b_diagram: str,
    c_objective: str,
    c_scenario: str,
    c_input_data: str,
    c_steps: list[str],
    c_language: str,
    c_lab_runner: str,  # "sql" | "python" | "simulation" | "manual"
    c_sim_type: str = "",
    c_starter_code: str,
    c_code: str,
    c_line_by_line: list[tuple[str, str]],
    c_expected_output: str,
    c_validation: str,
    c_solution_explanation: str,
    d_scenarios: list[str],
    d_prod_arch: str,
    d_scalability: str,
    d_reliability: str,
    d_security: str,
    d_governance: str,
    d_monitoring: str,
    d_cost: str,
    e_failures: list[dict[str, str]],
    f_alternatives: list[dict[str, str]],
    f_tech_selection: str,
    f_capacity: str,
    f_perf_tradeoffs: str,
    f_adr_note: str,
    g_mcqs: list[dict[str, Any]],
    g_coding_task: str,
    g_debugging_challenge: str,
    g_scenario_question: str,
    g_interviews: list[dict[str, str]],
    g_design_challenge: str,
    caif_source_refs: list[dict[str, str]],
    references: list[dict[str, str]],
) -> dict[str, Any]:
    return {
        "module_number": module_number,
        "lesson_number": lesson_number,
        "slug": slug,
        "title": title,
        "difficulty": difficulty,
        "estimated_minutes": estimated_minutes,
        "lesson_a_foundation": {
            "simple_explanation": a_simple,
            "technical_definition": a_definition,
            "why_it_exists": a_why,
            "real_world_analogy": a_analogy,
            "where_used": a_where_used,
            "prerequisites": a_prerequisites,
        },
        "lesson_b_internal": {
            "architecture": b_architecture,
            "components": b_components,
            "internal_execution": b_internal_execution,
            "data_flow": b_data_flow,
            "lifecycle": b_lifecycle,
            "diagram": b_diagram,
        },
        "lesson_c_handson": {
            "objective": c_objective,
            "scenario": c_scenario,
            "input_data": c_input_data,
            "steps": c_steps,
            "language": c_language,
            "lab_runner": c_lab_runner,
            "sim_type": c_sim_type,
            "starter_code": c_starter_code,
            "code": c_code,
            "line_by_line": [{"lines": k, "explanation": v} for k, v in c_line_by_line],
            "expected_output": c_expected_output,
            "validation": c_validation,
            "solution_explanation": c_solution_explanation,
        },
        "lesson_d_enterprise": {
            "scenarios": d_scenarios,
            "production_architecture": d_prod_arch,
            "scalability": d_scalability,
            "reliability": d_reliability,
            "security": d_security,
            "governance": d_governance,
            "monitoring": d_monitoring,
            "cost": d_cost,
        },
        "lesson_e_troubleshooting": {
            "common_failures": e_failures,
        },
        "lesson_f_architect": {
            "alternatives": f_alternatives,
            "technology_selection": f_tech_selection,
            "capacity_planning": f_capacity,
            "performance_tradeoffs": f_perf_tradeoffs,
            "adr_note": f_adr_note,
        },
        "lesson_g_assessment": {
            "mcqs": g_mcqs,
            "coding_task": g_coding_task,
            "debugging_challenge": g_debugging_challenge,
            "scenario_question": g_scenario_question,
            "interview_qa": g_interviews,
            "design_challenge": g_design_challenge,
        },
        "caif_source_refs": caif_source_refs,
        "references": references,
        "content_version": "2.0",
        "verified_date": "2026-12-28",
    }


def validate_lesson_dict(lesson: dict[str, Any]) -> list[str]:
    """Return list of validation errors if a lesson lacks required depth or answer keys."""
    errs: list[str] = []
    for k in (
        "lesson_a_foundation",
        "lesson_b_internal",
        "lesson_c_handson",
        "lesson_d_enterprise",
        "lesson_e_troubleshooting",
        "lesson_f_architect",
        "lesson_g_assessment",
    ):
        if not lesson.get(k):
            errs.append(f"Missing section {k}")
    c = lesson.get("lesson_c_handson", {})
    if len(str(c.get("code", "")).strip()) < 20:
        errs.append("lesson_c_handson.code too short")
    if not c.get("line_by_line"):
        errs.append("lesson_c_handson.line_by_line empty")
    g = lesson.get("lesson_g_assessment", {})
    mcqs = g.get("mcqs") or []
    if len(mcqs) < 2:
        errs.append("lesson_g_assessment.mcqs must contain at least 2 validated questions")
    for idx, q in enumerate(mcqs):
        if not isinstance(q.get("answer_index"), int) or not q.get("options"):
            errs.append(f"MCQ {idx} missing answer_index or options")
    if not g.get("interview_qa"):
        errs.append("lesson_g_assessment.interview_qa empty")
    return errs

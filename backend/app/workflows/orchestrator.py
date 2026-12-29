from __future__ import annotations

import logging
import os
from typing import Any, Callable, TypedDict

from sqlalchemy.orm import Session

from app.agents.base import AgentContext
from app.agents.registry import AGENT_MAP
from app.config import get_settings

logger = logging.getLogger(__name__)


class WorkflowState(TypedDict, total=False):
    payload: dict[str, Any]
    context_state: dict[str, Any]
    completed_steps: list[str]
    failed_step: str
    waiting_step: str
    waiting_reason: str
    error: str
    ok: bool


def _has_langgraph() -> bool:
    try:
        import langgraph.graph  # noqa: F401
        return True
    except ImportError:
        return False


class CAIFOrchestrator:
    """Executes real multi-agent workflows via LangGraph (with SQLite checkpoint safety)
    or deterministic sequential runner if LangGraph package is not yet installed.
    """

    def __init__(self) -> None:
        self.cfg = get_settings()
        os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")

    def run_workflow(
        self,
        db: Session,
        workspace_id: str,
        job_type: str,
        payload: dict[str, Any],
        job_id: str | None = None,
        project_id: str | None = None,
        initial_state: dict[str, Any] | None = None,
        progress_cb: Callable[[int, str], None] | None = None,
    ) -> dict[str, Any]:
        steps = self._select_steps(job_type, payload)
        ctx = AgentContext(db=db, workspace_id=workspace_id, job_id=job_id, project_id=project_id, state=dict(initial_state or {}))
        done: list[str] = list(ctx.state.get("_completed_steps", []))
        engine_name = "langgraph" if _has_langgraph() else "sequential_fallback"

        def _exec_step(step_key: str) -> dict[str, Any]:
            if step_key == "duration_planning":
                orch_agent = AGENT_MAP["lead_orchestrator"]
                if progress_cb:
                    progress_cb(30, "Planning optimal video duration (Lead Orchestrator)")
                dp = orch_agent.plan_duration(payload, ctx)
                return {
                    "ok": bool(dp.get("ok")),
                    "waiting": False,
                    "error": dp.get("error", ""),
                    "output": dp,
                }
            if step_key == "animation_auto":
                # Single shared Autonomous Hybrid Animation Router (laptop benchmark + ₹0 cloud discovery)
                from app.services.hybrid_animation_router import HybridAnimationRouter

                cat_id = str(payload.get("category") or "horror")
                dur_sec = int(ctx.state.get("planned_duration_sec") or payload.get("duration_target_sec") or 120)
                route_dec = HybridAnimationRouter().route(
                    category_id=cat_id,
                    duration_sec=dur_sec,
                    explicit_preference="auto",
                    live_probe=False,
                )
                ctx.state["hybrid_route"] = route_dec
                tier = route_dec.get("route_tier", "")

                # Never silently downgrade realistic human cinema to primitive Blender mannequins!
                if tier == "E_queue_waiting" and not route_dec.get("allow_silent_mannequin_downgrade"):
                    return {
                        "ok": False,
                        "waiting": True,
                        "error": f"{route_dec.get('reason', '')} Next: {route_dec.get('next_action', '')}".strip(),
                        "output": route_dec,
                    }

                if tier == "C_free_cloud_gpu":
                    plan_order = [(1, "ai_video_gen", "Free Cloud GPU (AI Video)")]
                elif tier == "A_local_2d":
                    plan_order = [(3, "animation_2d", "Local 2D Procedural Engine")]
                else:
                    plan_order = [
                        (2, "animation_3d", "Local Blender 3D Animation"),
                        (3, "animation_2d", "Local 2D Procedural Rig"),
                    ]

                # Director & Producer strict template gate — NEVER silently downgrade mismatched engines!
                orch_agent = AGENT_MAP["lead_orchestrator"]
                sample_meta = ctx.state.get("sample_meta") if isinstance(ctx.state.get("sample_meta"), dict) else None
                filtered_plan = []
                gate_rejections: list[str] = []
                for tier_num, agent_key, label in plan_order:
                    gate = orch_agent.review_template_before_full_render(payload, agent_key, ctx=ctx, sample_meta=sample_meta)
                    if gate["approved"]:
                        filtered_plan.append((tier_num, agent_key, label))
                    else:
                        gate_rejections.append(gate["reason"])
                if not filtered_plan:
                    return {
                        "ok": False,
                        "waiting": True,
                        "error": " | ".join(gate_rejections) or "Director/Producer gate rejected mismatched template.",
                        "output": {"blocked_by": "director_producer_gate", "rejections": gate_rejections, "hybrid_route": route_dec},
                    }
                plan_order = filtered_plan

                reasons: list[str] = []
                for tier_num, agent_key, label in plan_order:
                    if progress_cb:
                        progress_cb(60 + (tier_num * 5), f"Running Tier {tier_num}: {label}")
                    res = AGENT_MAP[agent_key].run(payload, ctx, max_retries=0)
                    if res.ok:
                        ctx.state["actual_tier_used"] = tier_num
                        ctx.state["actual_video_agent"] = agent_key
                        ctx.state["fallback_reasons"] = reasons
                        if tier_num >= 2 and ctx.state.get("scene_clips"):
                            ctx.state["partial_preview_clips"] = list(ctx.state["scene_clips"])
                            ctx.state["scene_clips"] = []
                        return {"ok": True, "waiting": False, "error": "", "output": {**res.output, "tier": tier_num, "hybrid_route": route_dec, "fallback_reasons": reasons}}
                    if agent_key == "ai_video_gen" and res.waiting:
                        # Preserve completed clips & queue cleanly to resume next quota window — NO mannequin downgrade!
                        return {"ok": False, "waiting": True, "error": res.error, "output": {**res.output, "hybrid_route": route_dec}}
                    if agent_key == "ai_video_gen" and ctx.state.get("scene_clips"):
                        ctx.state["partial_preview_clips"] = list(ctx.state["scene_clips"])
                        ctx.state["scene_clips"] = []
                    reasons.append(f"{label}: {res.error[:140]}")
                return {"ok": False, "waiting": False, "error": " | ".join(reasons), "output": {"fallback_reasons": reasons, "hybrid_route": route_dec}}
            # Director & Producer gate before ANY explicit video-generation step runs!
            if step_key in ("animation_2d", "animation_3d", "ai_video_gen"):
                sample_meta = ctx.state.get("sample_meta") if isinstance(ctx.state.get("sample_meta"), dict) else None
                gate = AGENT_MAP["lead_orchestrator"].review_template_before_full_render(payload, step_key, ctx=ctx, sample_meta=sample_meta)
                if not gate["approved"]:
                    return {
                        "ok": False,
                        "waiting": True,
                        "error": gate["reason"],
                        "output": {"blocked_by": "director_producer_gate", "gate": gate},
                    }
            agent = AGENT_MAP[step_key]
            idx = steps.index(step_key)
            if progress_cb:
                progress_cb(int((idx / max(1, len(steps))) * 95), f"Running {agent.spec.name}")
            res = agent.run(payload, ctx, max_retries=1)
            return {
                "ok": res.ok,
                "waiting": res.waiting,
                "error": res.error,
                "output": res.output,
            }

        if _has_langgraph():
            from langgraph.graph import END, START, StateGraph

            graph = StateGraph(WorkflowState)

            def make_node(s_key: str):
                def _node(st: WorkflowState) -> WorkflowState:
                    if st.get("failed_step") or st.get("waiting_step"):
                        return st
                    if s_key in st.get("completed_steps", []):
                        return st
                    out = _exec_step(s_key)
                    completed = list(st.get("completed_steps", []))
                    if out["waiting"]:
                        return {**st, "waiting_step": s_key, "waiting_reason": out["error"], "ok": False, "context_state": dict(ctx.state)}
                    if not out["ok"]:
                        return {**st, "failed_step": s_key, "error": out["error"], "ok": False, "context_state": dict(ctx.state)}
                    completed.append(s_key)
                    ctx.state["_completed_steps"] = completed
                    if job_id:
                        try:
                            from app.services.academy_production_observer import observe_job_async
                            observe_job_async(job_id, event_type="stage_completed", stage_hint=s_key)
                        except Exception:
                            pass
                    return {**st, "completed_steps": completed, "context_state": dict(ctx.state), "ok": True}
                return _node

            prev = START
            for sk in steps:
                graph.add_node(sk, make_node(sk))
                graph.add_edge(prev, sk)
                prev = sk
            graph.add_edge(prev, END)
            compiled = graph.compile()
            final_state = compiled.invoke({
                "payload": payload,
                "context_state": dict(ctx.state),
                "completed_steps": done,
                "failed_step": "",
                "waiting_step": "",
                "waiting_reason": "",
                "error": "",
                "ok": True,
            })
        else:
            final_state: WorkflowState = {
                "payload": payload,
                "context_state": dict(ctx.state),
                "completed_steps": done,
                "failed_step": "",
                "waiting_step": "",
                "waiting_reason": "",
                "error": "",
                "ok": True,
            }
            for sk in steps:
                if sk in final_state["completed_steps"]:
                    continue
                out = _exec_step(sk)
                if out["waiting"]:
                    final_state["waiting_step"] = sk
                    final_state["waiting_reason"] = out["error"]
                    final_state["ok"] = False
                    break
                if not out["ok"]:
                    final_state["failed_step"] = sk
                    final_state["error"] = out["error"]
                    final_state["ok"] = False
                    break
                final_state["completed_steps"].append(sk)
                ctx.state["_completed_steps"] = final_state["completed_steps"]
            final_state["context_state"] = dict(ctx.state)

        if progress_cb and final_state.get("ok"):
            progress_cb(100, "Workflow completed")

        # Bounded autonomous QA self-repair (max 1 targeted retry on audio/video defect)
        if (
            final_state.get("ok")
            and "quality_assurance" in final_state.get("completed_steps", [])
            and not final_state.get("context_state", {}).get("qa_passed", True)
            and not payload.get("_qa_retry_done")
        ):
            rev_stage = str(final_state.get("context_state", {}).get("qa_revision_stage") or "")
            if rev_stage in ("audio_production", "voice_tts", "sound_design"):
                retry_steps = ["sound_design", "video_director_editor", "quality_assurance"]
                for rs in retry_steps:
                    ctx.state = dict(final_state.get("context_state", {}))
                    AGENT_MAP[rs].run(payload, ctx, max_retries=1)
                    final_state["context_state"] = dict(ctx.state)
                final_state["context_state"]["_qa_auto_retried"] = rev_stage

        return {
            "engine": engine_name,
            "ok": bool(final_state.get("ok")),
            "completed_steps": final_state.get("completed_steps", []),
            "failed_step": final_state.get("failed_step", ""),
            "waiting_step": final_state.get("waiting_step", ""),
            "waiting_reason": final_state.get("waiting_reason", ""),
            "error": final_state.get("error", ""),
            "context_state": final_state.get("context_state", {}),
        }

    def _select_steps(self, job_type: str, payload: dict[str, Any]) -> list[str]:
        if job_type == "trend_discovery":
            return ["lead_orchestrator", "trend_intelligence", "competitor_intelligence", "audience_intelligence"]
        if job_type == "de_course":
            return ["de_instructor", "code_demonstration", "course_builder"]
        if job_type == "analytics_loop":
            return ["analytics", "growth_optimisation"]
        if job_type == "render_3d":
            return ["lead_orchestrator", "provider_intelligence", "character_design", "animation_3d"]
        if job_type == "ai_video":
            return ["lead_orchestrator", "provider_intelligence", "ai_video_gen"]
        # Default: full_production
        mode = str(payload.get("animation_mode") or "auto_best_quality")
        if mode == "auto_best_quality":
            anim_step = "animation_auto"
        elif mode in ("blender_bpy", "3d_blender"):
            anim_step = "animation_3d"
        elif mode == "ai_video_cloud":
            anim_step = "ai_video_gen"
        else:
            anim_step = "animation_2d"
        return [
            "lead_orchestrator",
            "provider_intelligence",
            "research",
            "fact_check",
            "content_strategist",
            "scriptwriter_lyrics",
            "duration_planning",
            "storyboard",
            "character_design",
            "voice_tts",
            "music",
            "sound_design",
            anim_step,
            "video_director_editor",
            "quality_assurance",
            "copyright_safety",
            "thumbnail",
            "seo",
            "publishing",
        ]

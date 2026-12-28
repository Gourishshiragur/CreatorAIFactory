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
        mode = str(payload.get("animation_mode") or "blender_bpy")
        anim_step = "animation_3d" if mode in ("blender_bpy", "3d_blender") else ("ai_video_gen" if mode == "ai_video_cloud" else "animation_2d")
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

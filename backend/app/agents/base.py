from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.database.models import AgentExecution


@dataclass
class AgentSpec:
    number: int
    key: str
    name: str
    group: str
    responsibility: str
    tools: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "number": self.number,
            "key": self.key,
            "name": self.name,
            "group": self.group,
            "responsibility": self.responsibility,
            "tools": self.tools,
            "depends_on": self.depends_on,
        }


@dataclass
class AgentContext:
    db: Session
    workspace_id: str
    job_id: str | None = None
    project_id: str | None = None
    state: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentResult:
    ok: bool
    output: dict[str, Any] = field(default_factory=dict)
    execution_mode: str = "local_tool"  # llm_cloud, llm_ollama, local_tool, local_rule_engine, api_external
    provider_used: str = "local"
    tool_calls: list[str] = field(default_factory=list)
    error: str = ""
    waiting: bool = False


class BaseAgent(ABC):
    spec: AgentSpec

    @abstractmethod
    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        raise NotImplementedError

    def run(self, payload: dict[str, Any], ctx: AgentContext, max_retries: int = 1) -> AgentResult:
        t0 = time.perf_counter()
        exec_row = AgentExecution(
            job_id=ctx.job_id,
            project_id=ctx.project_id,
            agent_number=self.spec.number,
            agent_key=self.spec.key,
            agent_name=self.spec.name,
            status="running",
            input_summary={k: str(v)[:180] for k, v in list(payload.items())[:8]},
        )
        ctx.db.add(exec_row)
        ctx.db.commit()
        ctx.db.refresh(exec_row)

        last_result = AgentResult(ok=False, error="Agent did not execute")
        retries = 0
        for attempt in range(max_retries + 1):
            try:
                res = self.execute(payload, ctx)
                last_result = res
                if res.ok or res.waiting:
                    break
                retries = attempt + 1
            except Exception as exc:
                last_result = AgentResult(ok=False, error=str(exc)[:500])
                retries = attempt + 1

        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        exec_row.status = "waiting" if last_result.waiting else ("completed" if last_result.ok else "failed")
        exec_row.execution_mode = last_result.execution_mode
        exec_row.provider_used = last_result.provider_used
        exec_row.output_summary = {k: (v if isinstance(v, (int, float, bool)) else str(v)[:240]) for k, v in list(last_result.output.items())[:10]}
        exec_row.tool_calls = last_result.tool_calls
        exec_row.error_message = last_result.error
        exec_row.retry_count = retries
        exec_row.duration_ms = elapsed_ms
        exec_row.completed_at = datetime.now(timezone.utc)
        ctx.db.commit()
        return last_result

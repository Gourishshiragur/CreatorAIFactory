# Hands-On Production Engineering Workbench — Delivery & Verification Report

**Workspace:** `D:\projects\CreatorAIFactory`  
**Budget:** ₹0 strictly enforced.  
**Safety:** Isolated replay sandbox — zero mutation of live/active production jobs.

## Delivered Features

1. **Isolated Replay Database Table** ([models.py](file:///D:/projects/CreatorAIFactory/backend/app/database/models.py)): Added `AcademyEngineeringReplay` (`academy_engineering_replays`) via `Base.metadata.create_all` — zero alterations to existing tables or user progress.
2. **Workbench Engine** ([academy_workbench.py](file:///D:/projects/CreatorAIFactory/backend/app/services/academy_workbench.py)):
   - **7-Hop End-to-End Data Trace** (`production_jobs.payload` → `content_projects` → `agent_executions` → `media_assets` → `quality_reports` → `publishing_records` → `analytics_records`), secret-redacted.
   - **Performance Bottlenecks Profile:** Stages ranked by `duration_ms`, `%` of total runtime, and retry overhead.
   - **Live Read-Only Diagnostic SQLite Queries:** Explicit allowlist of 9 non-secret tables (`users`/credentials/tokens/PRAGMA/DDL/multi-statement hard-blocked), secret-redacted results, 50-row cap, plus 4 job-scoped SQL presets.
   - **Production Safety Guard:** Rejects replaying any active `status == "running"` job (`HTTP 409`).
   - **Independent Root-Cause Gate:** Server strictly hides `suggested_root_cause` & `suggested_fix_notes` until the learner submits their own diagnosis (`>= 20` chars).
   - **AST-Guarded Fix & Test Replay Sandbox:** Blocks imports, dunder attrs, `os`/`sys`/`subprocess`/`open`/`exec`/`eval`; executes modified stage code + learner assertions; returns **Before vs After** comparison (`live_production_mutated: False`).
   - **Safe Change-Proposal Export:** PR review checklist (`auto_deployed: False`) following normal branch → pytest → owner review → deploy workflow.
   - **9-Axis Practical Engineering Evaluation:** Honest evidence-only scoring across all 9 practical abilities (reading explanations alone scores `0%`).
3. **New API Routes** ([routes.py](file:///D:/projects/CreatorAIFactory/backend/app/api/routes.py)):
   - `GET /api/academy/workbench/job/{job_id}`
   - `POST /api/academy/workbench/run-sql`
   - `POST /api/academy/workbench/replays`
   - `POST /api/academy/workbench/replays/{replay_id}/diagnose`
   - `POST /api/academy/workbench/replays/{replay_id}/execute`
   - `GET /api/academy/workbench/replays/{replay_id}/proposal`
   - `GET /api/academy/engineering-evaluation`
4. **UI Integration** ([AcademyWorkbenchPanel.tsx](file:///D:/projects/CreatorAIFactory/frontend/src/components/AcademyWorkbenchPanel.tsx), [AcademyProductionPanel.tsx](file:///D:/projects/CreatorAIFactory/frontend/src/components/AcademyProductionPanel.tsx), [EnterpriseAcademyView.tsx](file:///D:/projects/CreatorAIFactory/frontend/src/components/EnterpriseAcademyView.tsx), [api.ts](file:///D:/projects/CreatorAIFactory/frontend/src/api.ts)):
   - New **Hands-on Workbench** tab under `Live CAIF Data` + **Debug in Workbench** button directly from `Live Production Experience`.
   - **9-Axis Practical Engineering Evaluation** rendered inside `Mentor & Portfolio → Portfolio`.
   - Dropdown `<select>` synced (`limit=60` + fallback `<option>` when `wb.job.id` lies outside top 60).

## Verification Results

- **Pytest:** `25 passed in 14.49s` (including new [test_academy_workbench.py](file:///D:/projects/CreatorAIFactory/backend/tests/test_academy_workbench.py) proving read-only SQL guards, secret redaction, HTTP 409 block on active running jobs, hidden root-cause gate, AST sandbox blocking, failing starter vs passing fix Before/After comparison, non-mutation of `ProductionJob`, `auto_deployed: False`, and honest 9-axis anti-inflation scoring).
- **Frontend Build:** `npm --prefix frontend run build` → `✓ built in 13.77s` (re-verified cleanly after dropdown sync fix).
- **Live Browser End-to-End Verification (`http://127.0.0.1:5173/`):** All **11/11** checks **PASS**, `0` HTTP 4xx/5xx, `0` console errors:
  - `Debug in Workbench` opened `PySpark Incremental Load Test` (`c1a0855e`), 7-hop trace, bottlenecks (`animation_2d` `7709 ms / 35.8%`, `music` `5238 ms / 24.3%`).
  - Live diagnostic SQL returned `READ_ONLY_LIVE_SQLITE · 18 row(s) · 5.47 ms`.
  - Isolated replay created for `duration_planning` with root cause hidden → diagnosis submitted (`37.5%`, solution unlocked) → buggy starter failed (`AssertionError: Expected >= 180.0s, got 8.0s`, `Live mutated: false`) → patched fix passed (`PASS: planned total = 180.0 sec`, `1.85 ms`, `Live mutated: false`) → PR proposal exported (`Auto-Deployed: false`, `READY FOR PR REVIEW`).
  - `9-Axis Practical Engineering Evaluation` updated live (`21.1%` overall during test). Automated smoke-test replay rows were cleaned afterward so the owner's personal portfolio starts cleanly at real learner state (`0%`).

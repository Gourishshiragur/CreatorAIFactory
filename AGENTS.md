# Creator AI Factory — Project Constitution

## 1. Project Identity
Creator AI Factory (CAIF) is an independent, AI-powered content creation and publishing platform.

Primary objective: Help the owner research, create, edit, quality-check and publish original videos to YouTube and Instagram.

Build for personal creator use first, with an architecture that can support multiple creators in a future cloud deployment.

## 2. Project Isolation
- This is a completely new project.
- Never modify, delete, overwrite or replace DataDoctorAI.
- Never modify the existing Google AI Studio application.
- Do not reuse another project's repository or credentials.
- All CAIF code must remain inside this repository unless explicitly approved.

## 3. Strict Zero-Budget Policy
- Development and runtime budget: INR 0.
- Use free and open-source software and legitimately available free tiers.
- No paid APIs, subscriptions, credits or paid fallback providers.
- Never enable automatic purchases or billing.
- Never silently switch to a paid provider.
- Clearly show provider availability, free limits and usage.
- Disable integrations that require payment or billing.
- Never bypass provider restrictions or terms of service.
- Be honest about limitations of free AI video generation.

## 4. Core Capabilities
The platform should progressively support:

1. Trend and topic research across multiple content categories.
2. Evidence-based idea evaluation.
3. Research and fact-checking.
4. Original script, lyric and storyboard generation.
5. Scene planning and media generation.
6. Narration, music and sound-effect integration.
7. Video editing and audio synchronization.
8. Subtitles, transitions and thumbnails.
9. Independent quality and safety checks.
10. YouTube and Instagram publishing through official APIs.
11. Analytics and performance feedback.

## 5. Agentic Architecture
Build genuine tool-using agents, not prompt-only agents.

Planned agent responsibilities:
- Lead Orchestrator
- Trend Research
- Research and Fact-check
- Script and Storyboard
- Media Generation
- Audio Production
- Video Editing
- Quality and Safety
- Publishing
- Analytics

Agents must have:
- Typed inputs and outputs.
- Defined responsibilities.
- Real tool execution.
- Persistent job state.
- Error handling and retries.
- Execution logs and traceability.
- Human approval checkpoints where required.

Never claim an agent completed an operation unless the operation actually succeeded.

## 6. Technology Direction
Preferred architecture:
- Frontend: React, TypeScript and Vite.
- Backend: Python and FastAPI.
- Agent orchestration: LangGraph.
- Initial database: SQLite.
- Cloud-compatible database design: PostgreSQL.
- Media processing: FFmpeg and FFprobe.
- Background execution: Python workers initially.
- Deployment: Docker-ready architecture.
- Source control: Git.

Use Python 3.12 as the primary backend runtime.

Do not introduce unnecessary technologies or dependencies.

## 7. Media Provider Rules
- Use provider-neutral adapters.
- Evaluate legitimate free options before integration.
- Support local media processing.
- Do not assume unlimited free AI image, audio or video generation.
- Record media provenance and licensing information.
- Do not use unauthorized downloads or copyrighted material.

## 8. Publishing and Account Security
- Use official YouTube and Instagram APIs.
- Use OAuth for account connections.
- Never request or store account passwords.
- Store tokens securely.
- Start with private or test publishing.
- Require explicit owner approval before enabling public auto-publishing.
- Prevent duplicate publishing.
- Keep publishing activity auditable.

## 9. Future Multi-user Support
Design for future:
- User isolation.
- Multiple creator accounts per user.
- Independent workspaces.
- Per-user OAuth connections.
- Job and storage isolation.
- Usage quotas and cost tracking.

Do not prioritize SaaS monetization over the owner's creator workflow.

## 10. Development Discipline
- Work incrementally.
- Inspect existing files before editing.
- Never overwrite files without understanding their purpose.
- Explain significant architectural decisions.
- Add tests for important functionality.
- Run tests before declaring a task complete.
- Keep Git commits small and meaningful.
- Do not proceed to the next phase without reviewing the previous phase.
- Never fabricate integrations, test results or capabilities.

## 11. Development Phases
Aligned with `docs/ROADMAP.md` (9-phase roadmap):

Phase 1: Foundation — repository inspection, requirements, architecture, free-provider matrix.

Phase 2: Application foundation — backend, frontend, SQLite WAL database, health checks.

Phase 3: Agentic orchestration — LangGraph workflows, 30 typed agents, persistent state.

Phase 4: Research and content creation — trend discovery, scoring, scripts, storyboards.

Phase 5: Hybrid provider system & media production — Ollama, free-tier cloud adapters, quotas, TTS, audio.

Phase 6: Real animation & video production — procedural 2D animation, Blender 3D, FFmpeg rendering, QA.

Phase 7: Publishing — YouTube OAuth/upload (private-first), Instagram official API / export packs.

Phase 8: Analytics & Data Engineering Academy — channel feedback loop, real GitHub repo ingestion & courses.

Phase 9: Reliability & production readiness — automated tests, persistence checks, Docker/PostgreSQL readiness.

## 12. First Development Rule
Do not generate the entire application in one operation.

Start with architecture, inspect the environment, document decisions and wait for owner review before implementing Phase 2.

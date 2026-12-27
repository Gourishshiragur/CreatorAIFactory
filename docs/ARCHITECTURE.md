# Creator AI Factory — System Architecture

## 1. Architecture Overview

Creator AI Factory is a modular, agentic content production system.

High-level workflow:

Creator Request
    |
    v
Lead Orchestrator
    |
    +--> Trend Research Agent
    |
    +--> Research and Fact-check Agent
    |
    +--> Script and Storyboard Agent
    |
    +--> Media Generation Agent
    |
    +--> Audio Production Agent
    |
    +--> Video Editing Agent
    |
    +--> Quality and Safety Agent
    |
    +--> Publishing Agent
    |
    +--> Analytics Agent
    |
    v
Final Content and Performance Feedback

Agents communicate through structured inputs, outputs and persistent job state.

## 2. Application Components

### Frontend
React + TypeScript + Vite.

Responsibilities:
- Creator workspace.
- Content category selection.
- Project and job management.
- Agent execution visibility.
- Media preview.
- Approval workflows.
- Publishing controls.
- Analytics.

### Backend
Python + FastAPI.

Responsibilities:
- Authentication.
- API endpoints.
- Project management.
- Agent execution.
- Provider integrations.
- Media processing coordination.
- Publishing and analytics.

### Agent Orchestration
LangGraph.

Responsibilities:
- Workflow execution.
- Agent coordination.
- Conditional routing.
- Retry handling.
- Human approval checkpoints.
- Execution state persistence.

### Database
SQLite initially, with PostgreSQL-compatible design.

Core entities:
- Users
- Workspaces
- ConnectedAccounts
- ContentProjects
- ContentIdeas
- ResearchRecords
- Scripts
- Storyboards
- MediaAssets
- ProductionJobs
- AgentExecutions
- QualityReports
- PublishingRecords
- AnalyticsRecords
- ProviderUsage

### Media Engine
FFmpeg and FFprobe.

Responsibilities:
- Video assembly.
- Audio synchronization.
- Narration integration.
- Music and sound effects.
- Subtitles.
- Transitions.
- Aspect ratio conversion.
- Thumbnail preparation.
- Final rendering.

## 3. Agent Execution Model

Each agent must have:
- A defined responsibility.
- Typed input and output schemas.
- Explicit tool permissions.
- Execution status.
- Start and completion timestamps.
- Error details.
- Retry policy.
- Traceable outputs.

The orchestrator must support:
- Sequential execution.
- Parallel execution where appropriate.
- Conditional routing.
- Failed-job recovery.
- Human approval.
- Cancellation.

## 4. Media Provider Architecture

Use provider adapters rather than hardcoding one AI provider.

Each adapter must expose:
- Provider identity.
- Supported capabilities.
- Availability.
- Free-tier restrictions.
- Usage information.
- Licensing and provenance information.
- Error handling.

Unavailable or paid-only services must remain disabled.

## 5. Publishing Architecture

YouTube and Instagram integrations must use official supported APIs.

Publishing workflow:
1. Prepare final media.
2. Run quality checks.
3. Prepare metadata.
4. Request owner approval.
5. Verify account permissions.
6. Publish using the official API.
7. Record platform response.
8. Verify publication status.

Public auto-publishing must be explicitly enabled by the owner.

## 6. Security

- Keep credentials outside source code.
- Use environment variables and secure secret storage.
- Never expose OAuth tokens to the frontend.
- Enforce workspace ownership.
- Validate uploaded files.
- Audit sensitive operations.
- Restrict agent tool permissions.
- Require approval for consequential actions.

## 7. Deployment Direction

Initial development:
- Local Windows development.
- Local SQLite database.
- Local media processing.
- Local background workers.

Future deployment:
- Docker containers.
- PostgreSQL.
- Separate worker processes.
- Cloud-compatible object storage.
- Secure OAuth callback configuration.
- Tenant isolation.

Cloud deployment must not introduce paid services under the zero-budget policy.

## 8. Important Constraints

- No unlimited free AI generation assumptions.
- No paid API fallbacks.
- No fabricated agent execution.
- No automatic public publishing without permission.
- No modifications to unrelated projects.
- No dependency on vidIQ for core functionality.

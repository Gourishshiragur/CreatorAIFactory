from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import (
    AcademyIncident,
    AcademyLesson,
    AcademyLessonProgress,
    AcademyModule,
    AcademyProgress,
    AgentExecution,
    ArchitectureDecisionRecord,
    EngineeringExperience,
    ProductionJob,
    QualityReport,
    SimulationAttempt,
)
from app.providers.secrets_and_policy import redact_secrets_in_text
from app.services.academy_curriculum import get_all_lessons, validate_lesson_dict

# All 24 structured modules across Data Engineering (1-13), GenAI (14-17), and Agentic AI & MCP (18-24)
CURRICULUM_SEED: list[dict[str, Any]] = [
    (1, "data_engineering", "de-fundamentals", "Data Engineering Fundamentals", "foundation",
     "Understand the end-to-end data lifecycle, OLTP vs OLAP, ETL vs ELT, batch vs streaming, and lakehouse foundations.",
     ["Data Lifecycle", "OLTP vs OLAP", "ETL vs ELT", "Batch vs Streaming", "Lakes vs Warehouses vs Lakehouses", "Data Modelling", "Data Quality", "Governance"],
     ["https://learn.microsoft.com/azure/architecture/data-guide/"]),
    (2, "data_engineering", "sql-beginner-to-advanced", "SQL — Beginner to Advanced", "foundation",
     "Master analytical SQL, CTEs, window functions, execution plans, indexing, MERGE, incremental loading, and SCD Type 1/2.",
     ["CTEs & Subqueries", "Window Functions (ROW_NUMBER/RANK/DENSE_RANK)", "Execution Plans & Indexes", "Transactions", "Deduplication", "MERGE & SCD1/SCD2"],
     ["https://duckdb.org/docs/sql/introduction"]),
    (3, "data_engineering", "python-for-de", "Python for Data Engineering", "foundation",
     "Build reliable Python ingestion, REST API clients, pagination, retries, validation, Parquet/JSON handling, Pandas, and pytest.",
     ["JSON/CSV/XML/Parquet", "REST APIs & Pagination", "Retries & Error Handling", "Logging", "Data Validation", "Pandas & PySpark", "pytest"],
     ["https://docs.python.org/3.12/"]),
    (4, "data_engineering", "enterprise-data-architecture", "Enterprise Data Architecture", "intermediate",
     "Design Medallion (Bronze/Silver/Gold), star/snowflake schemas, Data Vault, CDC, data contracts, lineage, and schema evolution.",
     ["Medallion (Bronze/Silver/Gold)", "Star & Snowflake Schemas", "Data Vault", "CDC", "Data Contracts", "Lineage & Schema Evolution"],
     ["https://learn.microsoft.com/azure/databricks/lakehouse/medallion"]),
    (5, "data_engineering", "azure-fundamentals", "Azure Fundamentals for DE", "foundation",
     "Configure ADLS Gen2, Blob Storage, Azure SQL, Key Vault, Managed Identities, Service Principals, RBAC, networking, and cost controls.",
     ["Resource Groups", "ADLS Gen2", "Azure SQL", "Key Vault", "Managed Identities & RBAC", "Networking", "Cost Management"],
     ["https://learn.microsoft.com/azure/storage/blobs/data-lake-storage-introduction"]),
    (6, "data_engineering", "azure-data-factory", "Azure Data Factory — Complete Training", "intermediate",
     "Build metadata-driven ADF pipelines with parameters, expressions, IRs, Copy Activity, watermarks, control tables, and CI/CD.",
     ["Pipelines & Linked Services", "Integration Runtime / SHIR", "Copy Activity & REST", "ForEach / Lookup / Get Metadata", "Watermarks & Control Tables", "CI/CD"],
     ["https://learn.microsoft.com/azure/data-factory/"]),
    (7, "data_engineering", "azure-databricks", "Azure Databricks — Complete Training", "intermediate",
     "Operate clusters, workflows, Unity Catalog, Delta transaction logs, Time Travel, Change Data Feed, security, and deployment.",
     ["Workspace & Compute", "Unity Catalog", "Delta Transaction Log", "ACID & Time Travel", "Change Data Feed", "Workflows & Security"],
     ["https://learn.microsoft.com/azure/databricks/"]),
    (8, "data_engineering", "pyspark-deep-technical", "PySpark — Deep Technical Training", "advanced",
     "Diagnose DAGs, shuffles, broadcast vs sort-merge joins, AQE, data skew, OOM, GC, Spark UI, and physical execution plans.",
     ["Driver & Executors", "Jobs/Stages/Tasks", "Lazy Evaluation & DAG", "Shuffle & Joins", "AQE & Skew Handling", "Spark UI & Tuning"],
     ["https://spark.apache.org/docs/latest/"]),
    (9, "data_engineering", "delta-lake-cdc", "Delta Lake and CDC", "advanced",
     "Implement reliable ACID MERGE/UPSERT, SCD1/SCD2, late-arriving data, OPTIMIZE, Z-ORDER/Liquid Clustering, VACUUM, and concurrency.",
     ["ACID & _delta_log", "MERGE & UPSERT", "SCD Type 1 & Type 2", "Late-Arriving Data", "OPTIMIZE / VACUUM / Liquid Clustering", "Concurrent Writes"],
     ["https://docs.delta.io/latest/"]),
    (10, "data_engineering", "streaming-data-engineering", "Streaming Data Engineering", "advanced",
     "Architect Kafka/Event Hubs pipelines with Structured Streaming, checkpointing, watermarks, deduplication, and backpressure recovery.",
     ["Kafka & Event Hubs", "Structured Streaming", "Checkpointing & Watermarks", "Event-Time Processing", "Exactly-Once Limits", "Backpressure"],
     ["https://spark.apache.org/docs/latest/structured-streaming-programming-guide.html"]),
    (11, "data_engineering", "advanced-data-engineering", "Advanced Data Engineering", "architect",
     "Scale Parquet internals, compression, data observability, data contracts, data mesh, data fabric, and multi-cloud platforms.",
     ["Parquet Internals", "Compression", "Data Observability", "Data Contracts", "Data Mesh vs Fabric", "Multi-Cloud"],
     ["https://parquet.apache.org/docs/"]),
    (12, "data_engineering", "devops-dataops", "DevOps and DataOps", "intermediate",
     "Automate Git workflows, pull requests, GitHub Actions, Azure DevOps, IaC, secrets management, automated testing, and rollbacks.",
     ["Git & Branching", "GitHub Actions", "Azure DevOps", "IaC", "Secrets Management", "Testing & Rollback"],
     ["https://docs.github.com/actions"]),
    (13, "data_engineering", "enterprise-de-architecture", "Enterprise Data Engineering Architecture", "architect",
     "Gather requirements, estimate throughput/latency/DR (RPO/RTO), design secure multi-region lakehouses, and defend cost trade-offs.",
     ["Volume & Latency Sizing", "Availability & DR (RPO/RTO)", "Security & Governance", "Cost Optimization", "Batch + Streaming Coexistence", "Trade-offs"],
     ["https://learn.microsoft.com/azure/well-architected/"]),
    # GenAI Track (14-17)
    (14, "genai", "ai-fundamentals", "AI Fundamentals", "foundation",
     "Connect AI, Machine Learning, Deep Learning, NLP, Computer Vision, LLMs, training vs inference, and evaluation metrics.",
     ["AI / ML / DL Map", "NLP & Vision", "Training vs Inference", "Supervised / Unsupervised / RL", "Model Evaluation"],
     ["https://developers.google.com/machine-learning/crash-course"]),
    (15, "genai", "llm-genai-engineering", "LLM and Generative AI Engineering", "intermediate",
     "Understand tokens, transformers, attention, sampling, structured outputs, tool calling, quantization, LoRA/QLoRA, and guardrails.",
     ["Tokens & Transformers", "Attention & Context Windows", "Structured Outputs", "Function/Tool Calling", "Quantization & LoRA/QLoRA", "Hallucinations & Guardrails"],
     ["https://huggingface.co/learn"]),
    (16, "genai", "rag-enterprise-knowledge", "RAG and Enterprise Knowledge Systems", "advanced",
     "Engineer the complete 15-stage RAG lifecycle: ingestion, chunking, embeddings, hybrid search, reranking, citations, security, and eval.",
     ["Chunking & Metadata", "Embeddings & Vector DBs", "Hybrid Search & Reranking", "Query Rewriting", "Citation Validation", "RAG Security & Eval"],
     ["https://docs.llamaindex.ai/"]),
    (17, "genai", "ai-application-engineering", "AI Application Engineering", "intermediate",
     "Ship Python + FastAPI AI apps with async streaming, provider abstraction, DB persistence, auth, observability, and security.",
     ["FastAPI & Async", "Provider Abstraction", "Streaming Responses", "DB Persistence", "Auth & Sessions", "Monitoring & Security"],
     ["https://fastapi.tiangolo.com/"]),
    # Agentic AI & MCP Track (18-24)
    (18, "agentic_ai", "agentic-ai-fundamentals", "Agentic AI Fundamentals", "foundation",
     "Distinguish rule automation from genuine tool-using autonomous agents executing PLAN → ACT → OBSERVE → EVALUATE → REPLAN.",
     ["PLAN→ACT→OBSERVE→EVALUATE→REPLAN", "Tool Execution", "Memory & State", "Checkpointing", "Human-in-the-Loop", "Failure Recovery"],
     ["https://langchain-ai.github.io/langgraph/"]),
    (19, "agentic_ai", "langgraph-deep-training", "LangGraph — Deep Training", "advanced",
     "Build typed StateGraphs, conditional edges, reducers, checkpointing, interrupts, subgraphs, fan-out/fan-in, retries, and tracing.",
     ["StateGraph & Reducers", "Conditional Edges", "Checkpointing & Interrupts", "Subgraphs & Fan-Out/In", "Retries & Timeouts", "Execution Tracing"],
     ["https://langchain-ai.github.io/langgraph/"]),
    (20, "agentic_ai", "mcp-protocol", "MCP — Model Context Protocol", "advanced",
     "Architect MCP hosts, clients, servers, tools, resources, prompts, transports, security, and compare MCP vs REST vs function calling.",
     ["Hosts / Clients / Servers", "Tools / Resources / Prompts", "Transports & Lifecycle", "Auth & Security", "MCP vs REST vs Function Calling"],
     ["https://modelcontextprotocol.io/"]),
    (21, "agentic_ai", "agent-memory-knowledge", "AI Agent Memory and Knowledge", "advanced",
     "Design short-term, episodic, semantic, procedural, vector, and knowledge-graph memory with summarization, conflict resolution, and privacy.",
     ["Short/Long-Term Memory", "Episodic / Semantic / Procedural", "Vector & Graph Memory", "Summarization", "Conflicts & Privacy"],
     ["https://langchain-ai.github.io/langgraph/concepts/memory/"]),
    (22, "agentic_ai", "multi-agent-systems", "Multi-Agent Systems (CAIF Case Study)", "architect",
     "Design supervisor-worker, hierarchical, and specialist multi-agent architectures using CAIF's actual 30-agent orchestration as case study.",
     ["Supervisor-Worker", "Delegation & Message Passing", "Shared State", "Conflict Resolution", "Parallel Aggregation", "CAIF Case Study"],
     ["https://langchain-ai.github.io/langgraph/concepts/multi_agent/"]),
    (23, "agentic_ai", "production-agentic-ai", "Production Agentic AI Engineering", "architect",
     "Operate reliable model routers, zero-budget policies, fallbacks, backoff, circuit breakers, queues, caching, tracing, and cost controls.",
     ["Model Routing & Fallbacks", "Rate Limits & Circuit Breakers", "Async Queues & Concurrency", "Observability & Prompt Versioning", "Cost Optimization"],
     ["https://fastapi.tiangolo.com/"]),
    (24, "agentic_ai", "ai-testing-eval-security", "AI Testing, Evaluation and Security", "architect",
     "Protect production AI with golden datasets, faithfulness/tool-accuracy evals, prompt-injection defense, least privilege, secrets, and audit logs.",
     ["Golden Datasets & Regression", "RAG Faithfulness & Tool Accuracy", "LLM-as-Judge Limits", "Prompt Injection & Jailbreaks", "Least Privilege & Secret Mgmt", "Audit Logs"],
     ["https://owasp.org/www-project-top-10-for-large-language-model-applications/"]),
]

INCIDENTS_SEED: list[dict[str, Any]] = [
    {
        "incident_key": "caif_missing_uuid_500",
        "domain": "ops",
        "title": "CAIF Live Incident: HTTP 500 NameError (missing `import uuid` in FastAPI router)",
        "severity": "high",
        "source_type": "actual_caif_execution",
        "confidence": "confirmed",
        "details": {
            "what_happened": "Newly added REST endpoints calling `uuid.uuid4()` threw `NameError: name 'uuid' is not defined` (HTTP 500).",
            "why": "Helper function edits assumed `uuid` was imported at module scope in `backend/app/api/routes.py`.",
            "business_impact": "Dynamic resource registration & reference image uploads would crash when invoked.",
            "symptoms": "HTTP 500 Internal Server Error; plain-text body without structured error type.",
            "logs_metrics": "Python NameError in FastAPI route handler.",
            "investigation_steps": ["Inspect route imports", "Add structured global exception handler", "Run TestClient regression test across all UUID-using routes."],
            "root_cause": "Missing module-level `import uuid` plus lack of structured JSON 500 exception logging.",
            "evidence": "Verified in `backend/app/api/routes.py` and fixed + covered by `backend/tests/test_stories_workflow_500.py`.",
            "resolution_options": "Import `uuid` at module top level; add global FastAPI exception handler logging full traceback.",
            "code_example": "import uuid\n# plus @app.exception_handler(Exception) logging traceback and returning structured JSON",
            "validation": "25/25 pytest passed including `test_uuid_endpoints_do_not_throw_http_500`.",
            "prevention": "Run route smoke tests with `TestClient` + static lint (`ruff`/pyflakes) in CI.",
            "perf_implications": "Zero runtime overhead.",
            "cost_implications": "₹0.",
            "interview_questions": ["How do you prevent unimported-symbol 500s in FastAPI?", "What should a global exception handler log vs return?"],
            "architect_lessons": "Fail loudly with structured logs internally; never swallow exceptions into fake 200 OKs.",
        },
    },
    {
        "incident_key": "caif_duration_5s_truncation",
        "domain": "agentic",
        "title": "CAIF Live Incident: 120s+ Horror Request Produced 5–10s Video via `-shortest` & Waterfall Leak",
        "severity": "critical",
        "source_type": "actual_caif_execution",
        "confidence": "confirmed",
        "details": {
            "what_happened": "Platform Number 0 Part 2 produced 5.9s/10.16s clips instead of >=120s despite explicit minimum duration.",
            "why": "Partial Tier-1 AI preview clips leaked into `VideoDirectorEditorAgent` which muxed with FFmpeg `-shortest`, cutting longer Hindi audio tracks short.",
            "business_impact": "Incomplete story videos marked final; broken viewer experience.",
            "symptoms": "FFprobe duration 5.9s/10.16s; QA skipped `120s` floor on `auto_best_quality` mode.",
            "logs_metrics": "audio_input_duration > video_duration; `asset_role` incorrectly set to `final`.",
            "investigation_steps": ["Trace duration from UI → Orchestrator → AI/3D Agent → FFmpeg assembler → QA.", "Inspect `asset_role` and `-shortest` flags."],
            "root_cause": "4 compounding bugs: `or 4` fallback in `Animation3DAgent`, leaked `scene_clips` in orchestrator fallback, unchecked `-shortest`, and narrow QA `if` condition.",
            "evidence": "Fixed in `duration_planner.py`, `cloud_video.py`, `orchestrator.py`, `registry.py`, `qa_service.py`.",
            "resolution_options": "Enforce hard 120s floor across all modes, separate `preview` vs `final`, clear partial clips on fallback, block short finals in QA.",
            "code_example": "if tier == 'E_queue_waiting' and not route_dec['allow_silent_mannequin_downgrade']: return {'waiting': True}",
            "validation": "8/8 regression tests in `test_duration_enforcement.py` + 140.0s verified MP4.",
            "prevention": "Defense-in-depth validation at planner, assembler, and QA gates.",
            "perf_implications": "Avoids wasted renders of truncated videos.",
            "cost_implications": "Saves limited daily free cloud GPU quota.",
            "interview_questions": ["Why is defense-in-depth needed in multi-agent workflows?", "How do you separate preview artifacts from production finals?"],
            "architect_lessons": "Never let a downstream stage implicitly downgrade quality or truncate upstream inputs.",
        },
    },
    {
        "incident_key": "ingestion_http_429_backoff",
        "domain": "ingestion",
        "title": "API Outage / HTTP 429 Rate Limit Storm During Batch Ingestion",
        "severity": "high",
        "source_type": "verified_industry_case",
        "confidence": "confirmed",
        "details": {
            "what_happened": "Parallel ingestion workers saturated a third-party REST API quota causing cascading HTTP 429 failures.",
            "why": "Unbounded concurrency and immediate retries amplified traffic during throttle windows.",
            "business_impact": "Stale Silver/Gold tables and missed SLA windows.",
            "symptoms": "Spike in HTTP 429 responses, increasing task runtime, empty partition loads.",
            "logs_metrics": "Retry-After headers, p99 latency spikes, 429/200 ratio > 30%.",
            "investigation_steps": ["Check concurrency vs documented RPM.", "Inspect `Retry-After` header handling.", "Verify idempotent checkpointing."],
            "root_cause": "Missing token-bucket rate limiter and jittered exponential backoff.",
            "evidence": "Standard REST resilience pattern (Microsoft Learn / Azure Architecture).",
            "resolution_options": "Cap concurrency, honor `Retry-After`, add exponential backoff + jitter, checkpoint per page.",
            "code_example": "wait = min(60, (2 ** attempt)) + random.uniform(0, 0.5)",
            "validation": "Replay ingestion against mock 429 endpoint and verify zero dropped records.",
            "prevention": "Central quota tracker + circuit breaker + dead-letter queue.",
            "perf_implications": "Smoother steady throughput beats retry storms.",
            "cost_implications": "Prevents wasted compute and duplicate API charges.",
            "interview_questions": ["Difference between fixed retry and exponential backoff with jitter?", "How do you make paginated ingestion idempotent?"],
            "architect_lessons": "Retries without backoff turn minor hiccups into self-inflicted DDoS.",
        },
    },
    {
        "incident_key": "spark_data_skew_oom",
        "domain": "spark",
        "title": "PySpark Shuffle Explosion, Data Skew & Executor OOM (99% Task Stuck)",
        "severity": "critical",
        "source_type": "verified_industry_case",
        "confidence": "confirmed",
        "details": {
            "what_happened": "One Spark task in a join stage ran 45 minutes while 199 other tasks finished in 10 seconds, ending in Executor OOM.",
            "why": "Hot join key (`NULL` or default customer ID) routed millions of rows to a single reducer partition.",
            "business_impact": "Nightly batch ETL missed downstream BI refresh SLA.",
            "symptoms": "Spark UI shows max task time >> median; massive Shuffle Spill (Disk); Exit code 137 / OOM.",
            "logs_metrics": "Stage Skew ratio > 20x; GC time > 25%; executor heartbeats lost.",
            "investigation_steps": ["Open Spark UI → Stages → Event Timeline & Summary Metrics.", "Run `groupBy(join_key).count().orderBy(desc('count'))`."],
            "root_cause": "Skewed join key without broadcast, AQE skew handling, or key salting.",
            "evidence": "Apache Spark official AQE & performance tuning documentation.",
            "resolution_options": "Enable AQE (`skewJoin.enabled`), broadcast small table, filter/separate NULL keys, or salt hot keys.",
            "code_example": "spark.conf.set('spark.sql.adaptive.enabled', 'true')\nspark.conf.set('spark.sql.adaptive.skewJoin.enabled', 'true')",
            "validation": "Verify task duration distribution balanced in Spark UI & zero disk spill.",
            "prevention": "Track top-1% key cardinality during Bronze→Silver quality checks.",
            "perf_implications": "Stage time dropped from 45 min to ~2 min in typical skewed joins.",
            "cost_implications": "Fewer oversized clusters and DBUs wasted on stalled jobs.",
            "interview_questions": ["How do you diagnose skew vs GC vs driver OOM in Spark UI?", "When does salting help vs hurt?"],
            "architect_lessons": "Always check data distribution before throwing bigger executors at a slow job.",
        },
    },
    {
        "incident_key": "delta_concurrent_merge_conflict",
        "domain": "delta",
        "title": "Delta Lake `ConcurrentAppendException` / Failed SCD2 MERGE",
        "severity": "high",
        "source_type": "verified_industry_case",
        "confidence": "confirmed",
        "details": {
            "what_happened": "Two overlapping jobs executed `MERGE` against the same Delta partition, failing with `ConcurrentAppendException`.",
            "why": "Optimistic concurrency control detects overlapping file writes on identical partitions.",
            "business_impact": "Partial orchestration state and delayed Gold metrics.",
            "symptoms": "Error references `_delta_log` commit version conflict.",
            "logs_metrics": "DESCRIBE HISTORY shows competing writes within seconds.",
            "investigation_steps": ["Run `DESCRIBE HISTORY table_name`.", "Check trigger schedules & partition predicate isolation."],
            "root_cause": "Unserialized writes touching the same partition without disjoint predicates.",
            "evidence": "Delta Lake Concurrency Control documentation.",
            "resolution_options": "Serialize writers via workflow lock, use disjoint partition predicates, or enable row-level concurrency where supported.",
            "code_example": "MERGE INTO gold.dim_cust t USING updates s ON t.id = s.id AND t.region = 'IN'",
            "validation": "Confirm single atomic commit per batch window and zero duplicate active SCD2 rows.",
            "prevention": "Enforce single-writer-per-table pattern or explicit partition ownership.",
            "perf_implications": "Avoids wasted retry compute on large MERGE scans.",
            "cost_implications": "Reduces duplicate shuffle DBUs.",
            "interview_questions": ["How does Delta's optimistic concurrency control work?", "How do you recover safely after a failed MERGE?"],
            "architect_lessons": "ACID prevents corruption, not scheduling mistakes.",
        },
    },
    {
        "incident_key": "adf_watermark_partial_load",
        "domain": "adf",
        "title": "ADF Incremental Watermark Advanced Past Uncommitted Partial Load",
        "severity": "critical",
        "source_type": "verified_industry_case",
        "confidence": "confirmed",
        "details": {
            "what_happened": "ADF Copy Activity partially failed after updating the control-table watermark, silently skipping missed rows forever.",
            "why": "Watermark update executed on a parallel branch or before sink verification succeeded.",
            "business_impact": "Silent data loss in financial reporting tables.",
            "symptoms": "Pipeline shows green after retry, but source vs target row counts diverge.",
            "logs_metrics": "Reconciliation count mismatch; control table `last_watermark` ahead of max target timestamp.",
            "investigation_steps": ["Compare source `MAX(updated_at)` & `COUNT(*)` vs Bronze/Silver.", "Inspect ADF activity dependencies."],
            "root_cause": "Watermark updated unconditionally instead of strictly on `On Success` after reconciliation.",
            "evidence": "Azure Data Factory incremental load pattern best practices.",
            "resolution_options": "Gate watermark Stored Procedure strictly on `Success` dependency of Copy + Count Validation.",
            "code_example": "UPDATE etl_control SET watermark = @new_wm WHERE table_name = @tbl AND @rows_target >= @rows_source;",
            "validation": "Backfill gap window idempotently with MERGE and verify zero reconciliation drift.",
            "prevention": "Automated daily row-count & hash reconciliation alerts.",
            "perf_implications": "Minimal metadata query cost.",
            "cost_implications": "Prevents costly emergency historical backfills.",
            "interview_questions": ["How do you design an idempotent watermark + control table in ADF?", "How do you handle late-arriving records?"],
            "architect_lessons": "Silent data loss is far worse than a loudly failed pipeline.",
        },
    },
    {
        "incident_key": "sql_deadlock_missing_index",
        "domain": "sql",
        "title": "SQL Query Timeout & Missing Covering Index Causing Full Table Scan",
        "severity": "high",
        "source_type": "verified_industry_case",
        "confidence": "confirmed",
        "details": {
            "what_happened": "Analytical lookup query regressed from 40 ms to 28 s after table grew past 50M rows.",
            "why": "Non-SARGable predicate (`WHERE YEAR(created_at) = 2026`) disabled index seek.",
            "business_impact": "API timeouts and connection-pool exhaustion.",
            "symptoms": "High CPU, blocking sessions, slow query log alerts.",
            "logs_metrics": "EXPLAIN shows `Seq Scan` instead of `Index Range Scan`.",
            "investigation_steps": ["Run `EXPLAIN ANALYZE`.", "Check function wrapping on indexed columns.", "Check cardinality."],
            "root_cause": "Function applied directly to indexed column forced full table scan.",
            "evidence": "Standard relational execution-plan optimization.",
            "resolution_options": "Rewrite as half-open range (`>= '2026-01-01' AND < '2027-01-01'`) + composite index.",
            "code_example": "SELECT id, amount FROM orders WHERE created_at >= '2026-01-01' AND created_at < '2027-01-01';",
            "validation": "Confirm `Index Only Scan` / `< 50ms` p95 latency.",
            "prevention": "Include `EXPLAIN` checks in PR reviews for hot queries.",
            "perf_implications": "Orders-of-magnitude latency reduction.",
            "cost_implications": "Avoids premature vertical DB scaling.",
            "interview_questions": ["What makes a SQL predicate SARGable?", "How do you diagnose deadlocks?"],
            "architect_lessons": "Read the execution plan before guessing.",
        },
    },
    {
        "incident_key": "streaming_consumer_lag_poison_msg",
        "domain": "streaming",
        "title": "Kafka Consumer Lag Spike Caused by Poison Message Retry Loop",
        "severity": "high",
        "source_type": "verified_industry_case",
        "confidence": "confirmed",
        "details": {
            "what_happened": "One malformed JSON event stalled an entire Kafka partition indefinitely.",
            "why": "Consumer retried deserialization error forever instead of routing to Dead-Letter Queue (DLQ).",
            "business_impact": "Real-time fraud alerts delayed by hours.",
            "symptoms": "Partition offset stuck; consumer lag rising linearly while other partitions stay healthy.",
            "logs_metrics": "Repeating `JSONDecodeError` on identical offset.",
            "investigation_steps": ["Inspect lag per partition.", "Sample stuck offset payload.", "Verify schema validation gate."],
            "root_cause": "No DLQ or schema registry contract enforcement.",
            "evidence": "Apache Kafka / Structured Streaming production pattern.",
            "resolution_options": "Route poison events to DLQ with error metadata + alert; commit offset cleanly.",
            "code_example": "try: parse(msg) except ValueError as e: send_dlq(msg, reason=str(e))",
            "validation": "Lag drains cleanly; poison message captured for replay after fix.",
            "prevention": "Schema contracts + DLQ monitoring from day one.",
            "perf_implications": "Prevents single bad row from blocking millions.",
            "cost_implications": "Eliminates stuck consumer autoscaling waste.",
            "interview_questions": ["How does a DLQ preserve data integrity?", "Compare at-least-once vs exactly-once semantics."],
            "architect_lessons": "Never assume upstream producers will never send garbage.",
        },
    },
    {
        "incident_key": "genai_rag_wrong_citations",
        "domain": "genai",
        "title": "Enterprise RAG Returning Plausible But Wrong Citations (Chunking & Hybrid Failure)",
        "severity": "high",
        "source_type": "verified_industry_case",
        "confidence": "confirmed",
        "details": {
            "what_happened": "RAG assistant answered policy questions with outdated rules while citing an unrelated PDF page.",
            "why": "Naive fixed-character chunking split tables/headers from rules; dense-only search missed exact error codes.",
            "business_impact": "Trust loss and compliance risk.",
            "symptoms": "Faithfulness score dropped on golden eval set; missing exact identifier matches.",
            "logs_metrics": "Low Recall@5 on keyword-heavy queries.",
            "investigation_steps": ["Inspect top-k retrieved chunks vs ground-truth document.", "Test BM25 + dense hybrid search + metadata date filters."],
            "root_cause": "Poor chunking + no hybrid search + no reranking or version metadata filter.",
            "evidence": "Enterprise RAG evaluation benchmarks.",
            "resolution_options": "Structure-aware chunking, hybrid BM25+vector search, cross-encoder rerank, active-version metadata filter, strict citation grounding.",
            "code_example": "filter={'is_active': True, 'effective_year': 2026}",
            "validation": "Measure Recall@5 & Faithfulness on 50-question golden dataset.",
            "prevention": "Automated RAG regression suite on every ingestion/chunking change.",
            "perf_implications": "Reranking top-20 → top-5 adds ~100ms, dramatically improving precision.",
            "cost_implications": "Smaller high-signal context reduces LLM tokens.",
            "interview_questions": ["When does BM25 beat dense embeddings?", "How do you measure hallucination vs retrieval failure?"],
            "architect_lessons": "90% of 'LLM problems' in RAG are actually data-engineering/retrieval problems.",
        },
    },
    {
        "incident_key": "agentic_infinite_loop_mcp",
        "domain": "agentic",
        "title": "Autonomous Agent Infinite Tool-Call Loop & Prompt Injection Risk",
        "severity": "critical",
        "source_type": "verified_industry_case",
        "confidence": "confirmed",
        "details": {
            "what_happened": "Agent repeatedly called a failing MCP tool with identical arguments until hitting timeout/quota.",
            "why": "No max-iteration guard, no identical-call cycle detection, and no bounded human-approval gate on destructive tools.",
            "business_impact": "Exhausted free API quota and risk of unsafe side effects.",
            "symptoms": "Repeated identical entries in `agent_executions` trace.",
            "logs_metrics": "Retry count rising; zero state progression between steps.",
            "investigation_steps": ["Trace tool inputs/outputs per step.", "Inspect stop condition & permission boundaries."],
            "root_cause": "Missing recursion limit, circuit breaker, and least-privilege tool allow-list.",
            "evidence": "LangGraph recursion limits & OWASP LLM Top 10.",
            "resolution_options": "Set strict `max_retries`/recursion limit, hash recent tool calls to break cycles, sanitize untrusted content, require owner approval for side effects.",
            "code_example": "graph.invoke(state, config={'recursion_limit': 25})",
            "validation": "Simulate failing MCP server and confirm graceful `waiting`/`failed` halt.",
            "prevention": "Explicit state-transition invariants + audit logs + secret redaction.",
            "perf_implications": "Caps runaway latency.",
            "cost_implications": "Protects zero-budget / API quota ceilings.",
            "interview_questions": ["How do you defend an agent against indirect prompt injection?", "What belongs in human-in-the-loop approval?"],
            "architect_lessons": "Autonomous agents require stronger guardrails than deterministic scripts, not weaker ones.",
        },
    },
    {
        "incident_key": "adf_lookup_5000_truncation",
        "domain": "adf",
        "title": "ADF Metadata `Lookup` Silently Hits 5,000-Row / 4 MB Limit at Month-End",
        "severity": "high",
        "source_type": "verified_industry_case",
        "confidence": "confirmed",
        "details": {
            "what_happened": "Metadata-driven ADF `Lookup` activity failed or missed tables once `etl_control_tables` grew past 5,000 active rows.",
            "why": "ADF `Lookup` has a hard platform ceiling of 5,000 rows or 4 MB payload per call.",
            "business_impact": "Missing domain tables went unnoticed in downstream executive reporting.",
            "symptoms": "Error mentioning `The size of Lookup output exceeds 4 MB` or exactly 5,000 iterations inside `ForEach`.",
            "logs_metrics": "`Lookup` output `count == 5000`; `ForEach` items match 5,000 instead of total active table count.",
            "investigation_steps": ["Check `SELECT COUNT(*) FROM etl_control_tables WHERE is_active = 1`.", "Inspect `Lookup` JSON output size.", "Check `ForEach` item count."],
            "root_cause": "Single unbounded `Lookup` query fed directly into `ForEach` without domain/batch pagination.",
            "evidence": "Official Microsoft Azure Data Factory Service Limits documentation.",
            "resolution_options": "Partition control rows by `domain` or `batch_id` (< 4,000 rows per call) or switch orchestration metadata loop to Databricks.",
            "code_example": "SELECT * FROM etl_control_tables WHERE is_active = 1 AND batch_id = @pipeline().parameters.batch_id;",
            "validation": "Run reconciliation comparing `expected_active_tables == audited_table_runs`.",
            "prevention": "Alert when any single `Lookup` query reaches > 3,500 rows or 3 MB.",
            "perf_implications": "Smaller domain-scoped batches also reduce blast radius and speed retries.",
            "cost_implications": "Avoids re-running all 5,000+ tables when 1 batch fails.",
            "interview_questions": ["Name 3 hard service limits in Azure Data Factory.", "How do you scale metadata-driven ingestion beyond 5,000 tables?"],
            "architect_lessons": "Always check platform service ceilings and design pagination before hitting them in production.",
        },
    },
    {
        "incident_key": "adf_shir_ha_queue_backlog",
        "domain": "adf",
        "title": "ADF Self-Hosted IR (SHIR) Queue Backlog & Parquet Copy `JavaNotFoundException`",
        "severity": "high",
        "source_type": "verified_industry_case",
        "confidence": "confirmed",
        "details": {
            "what_happened": "After patching one Windows SHIR VM, nightly on-prem SQL Server → ADLS Parquet loads queued for hours and half crashed with `JavaNotFoundException`.",
            "why": "Single active SHIR node became overloaded during patching, and Node 2 was missing 64-bit Java JRE required for Parquet encoding.",
            "business_impact": "Morning BI refresh delayed by 4 hours.",
            "symptoms": "`Queued` status in ADF Monitor for > 30 min; intermittent `JavaNotFoundException` depending on which SHIR node picked up the task.",
            "logs_metrics": "SHIR `Queue Length > 20`; Node 2 CPU 5%, Node 1 CPU 99%.",
            "investigation_steps": ["Check Monitor → Integration Runtimes → Nodes.", "Test `where java` and `Test-NetConnection -Port 1433` on EVERY SHIR node.", "Review Windows Event Viewer SHIR logs."],
            "root_cause": "Unbalanced manual VM build caused configuration drift between SHIR Node 1 and Node 2.",
            "evidence": "Official Microsoft ADF Self-Hosted IR HA & Parquet prerequisites docs.",
            "resolution_options": "Install 64-bit JRE + VC++ runtime on ALL SHIR nodes, verify port `1433` firewall rules on every node, restart IR service, and drain queue.",
            "code_example": "Test-NetConnection -ComputerName sql-erp.corp.local -Port 1433",
            "validation": "Run test Parquet Copy pinned/validated across every node with zero queue buildup.",
            "prevention": "Build SHIR nodes from identical IaC/Packer golden images + keep minimum 2 nodes dedicated to Prod.",
            "perf_implications": "2 balanced nodes double throughput and enable zero-downtime OS patching.",
            "cost_implications": "Prevents over-scaling DBUs/DIUs trying to mask an on-prem SHIR bottleneck.",
            "interview_questions": ["Why does CSV work on SHIR while Parquet fails?", "How do you achieve HA and zero-downtime patching for SHIR?"],
            "architect_lessons": "Identical node drift turns an HA pair into a random 50%-failure coin flip.",
        },
    },
    {
        "incident_key": "databricks_autoloader_schema_drift",
        "domain": "databricks",
        "title": "Databricks Auto Loader (`cloudFiles`) Schema Drift & `_rescued_data` Spike",
        "severity": "high",
        "source_type": "verified_industry_case",
        "confidence": "confirmed",
        "details": {
            "what_happened": "Upstream API changed `amount` from `DOUBLE` to string `\"$45.00\"`, triggering a silent spike in `_rescued_data` while numeric aggregations dropped those orders.",
            "why": "Auto Loader protected the pipeline from crashing by rescuing mismatched types into `_rescued_data`, but nobody had an alert on `_rescued_data` count!",
            "business_impact": "Daily revenue under-reported by 12% until Finance caught it.",
            "symptoms": "Job status green (`SUCCEEDED`), yet `SUM(amount)` dropped sharply.",
            "logs_metrics": "`COUNT(*) WHERE _rescued_data IS NOT NULL` jumped from 0 to 18,400 rows.",
            "investigation_steps": ["Query `SELECT _rescued_data FROM prod.bronze.orders WHERE _rescued_data IS NOT NULL LIMIT 20`.", "Check `schemaLocation` history.", "Trace upstream API release notes."],
            "root_cause": "Missing data-quality expectation/alert on `_rescued_data` + missing upstream schema contract.",
            "evidence": "Databricks Auto Loader rescued data documentation.",
            "resolution_options": "Add parsing/normalization in Silver (`REGEXP_REPLACE`) for affected records, backfill impacted window, and alert immediately when `_rescued_data > 0.1%`.",
            "code_example": "SELECT COUNT(*) AS rescued_cnt FROM prod.bronze.orders WHERE _rescued_data IS NOT NULL",
            "validation": "Confirm `rescued_cnt` returns to baseline and Finance revenue reconciles 100%.",
            "prevention": "Treat non-zero `_rescued_data` as a Sev-2 data-contract violation with automated alerting.",
            "perf_implications": "Avoids expensive full-Bronze reloads when fixing parser logic in Silver.",
            "cost_implications": "Prevents bad business decisions driven by silently missing rows.",
            "interview_questions": ["How does Auto Loader handle unexpected new columns vs type mismatches?", "Why isn't green job status enough to guarantee data correctness?"],
            "architect_lessons": "Rescued data prevents crashes, but only alerting prevents silent financial drift.",
        },
    },
    {
        "incident_key": "databricks_cluster_policy_cost_spike",
        "domain": "databricks",
        "title": "Databricks 4× Monthly DBU Spike (Idle All-Purpose Clusters & Spot Driver Evictions)",
        "severity": "high",
        "source_type": "verified_industry_case",
        "confidence": "confirmed",
        "details": {
            "what_happened": "Monthly Azure Databricks bill jumped 4× after two teams ran scheduled jobs on shared All-Purpose clusters with auto-terminate disabled.",
            "why": "Missing Cluster Policies allowed uncapped workers, `autotermination_minutes = 0`, and Spot eviction loops retrying giant jobs from scratch.",
            "business_impact": "Cloud FinOps budget overrun.",
            "symptoms": "Surprise invoice; `system.billing.usage` shows `ALL_PURPOSE` > 70% of total DBUs.",
            "logs_metrics": "Repeated `SPOT_INSTANCE_TERMINATION` driver crashes in cluster event logs.",
            "investigation_steps": ["Query `system.billing.usage` grouped by `sku_name`, `cluster_id`, `run_as`.", "Check `autotermination_minutes` and `first_on_demand` settings."],
            "root_cause": "Lack of enforced Cluster Policies and automated daily DBU spike alerts.",
            "evidence": "Azure Databricks FinOps & Cluster Policy best practices.",
            "resolution_options": "Migrate prod workflows to ephemeral Job Compute, enforce Cluster Policies (`autotermination <= 30`, `first_on_demand: 1`, `max_workers`), and add daily spike alert (>1.5× 7-day baseline).",
            "code_example": "SELECT sku_name, SUM(usage_quantity) AS dbus FROM system.billing.usage GROUP BY 1 ORDER BY 2 DESC;",
            "validation": "Confirm `JOBS` / `SQL` share > 75% and monthly spend drops back within budget.",
            "prevention": "No production job merges in CI/CD without a `policy_id` and Service Principal `run_as`.",
            "perf_implications": "Isolated Job Compute eliminates noisy-neighbor contention too.",
            "cost_implications": "Typically saves 50–80% on runaway Databricks spend.",
            "interview_questions": ["How do you cut a Databricks bill in half without slowing pipelines?", "Why must Driver stay On-Demand when workers use Spot?"],
            "architect_lessons": "FinOps guardrails must be enforced in code (`Cluster Policies`), not slide decks.",
        },
    },
    {
        "incident_key": "delta_vacuum_broke_time_travel",
        "domain": "delta",
        "title": "Delta Lake `VACUUM RETAIN 0 HOURS` Broke Live Readers & Time Travel",
        "severity": "critical",
        "source_type": "verified_industry_case",
        "confidence": "confirmed",
        "details": {
            "what_happened": "An engineer disabled `retentionDurationCheck.enabled` and ran `VACUUM ... RETAIN 0 HOURS` during business hours to save storage space.",
            "why": "Physically deleted Parquet files still referenced by concurrent BI snapshots and recent Time Travel versions.",
            "business_impact": "BI queries crashed with `FileNotFoundException`; inability to roll back a bad afternoon load.",
            "symptoms": "`FileNotFoundException` mid-SELECT and failed `RESTORE TABLE TO VERSION AS OF`.",
            "logs_metrics": "`DESCRIBE HISTORY` shows `VACUUM START` with `retentionHours = 0`.",
            "investigation_steps": ["Check `DESCRIBE HISTORY` for `VACUUM` entry and actor.", "Verify ADLS blob soft-delete retention window."],
            "root_cause": "Override of Delta's default 168-hour safety guard in production.",
            "evidence": "Delta Lake `VACUUM` safety documentation.",
            "resolution_options": "Restore deleted blobs from ADLS soft-delete if within window; otherwise rebuild affected table cleanly from immutable Bronze.",
            "code_example": "VACUUM prod.silver.orders RETAIN 168 HOURS; -- keep default safety guard!",
            "validation": "Confirm latest snapshot + Time Travel query succeed cleanly without missing files.",
            "prevention": "Block `retentionDurationCheck.enabled = false` in Cluster Policies + enable ADLS 14-day soft delete.",
            "perf_implications": "Prevents chaotic emergency full rebuilds.",
            "cost_implications": "7-day retention storage cost is tiny compared to a Sev-1 outage.",
            "interview_questions": ["What does `VACUUM` do vs `OPTIMIZE`?", "Why is `RETAIN 0 HOURS` dangerous on active Delta tables?"],
            "architect_lessons": "Safety guards exist because someone already lost data turning them off.",
        },
    },
    {
        "incident_key": "azure_adls_403_private_endpoint",
        "domain": "azure",
        "title": "Azure ADLS Gen2 `403 AuthorizationPermissionMismatch` & Private DNS Resolution Outage",
        "severity": "critical",
        "source_type": "verified_industry_case",
        "confidence": "confirmed",
        "details": {
            "what_happened": "After hardening prod ADLS Gen2 (`publicNetworkAccess: Disabled`), every ADF and Databricks job failed with `403` / `Firewall blocked`.",
            "why": "Two classic Azure misconfigs: callers held control-plane `Contributor` (not data-plane `Storage Blob Data Contributor`), and spoke VNet lacked link to `privatelink.dfs.core.windows.net`.",
            "business_impact": "Complete ingestion & analytics outage during prod cutover.",
            "symptoms": "`403 AuthorizationPermissionMismatch` or `This request is not authorized to perform this operation`.",
            "logs_metrics": "`nslookup acct.dfs.core.windows.net` returned public IP `20.x.x.x` instead of private IP `10.x.x.x`.",
            "investigation_steps": ["Run `nslookup <acct>.dfs.core.windows.net` from compute subnet.", "Check PE `Connection state == Approved`.", "Check caller Managed Identity data-plane RBAC & POSIX ACLs."],
            "root_cause": "Confused control-plane RBAC with data-plane RBAC and omitted Private DNS Zone VNet link.",
            "evidence": "Official Microsoft ADLS Gen2 Access Control & Private Link DNS docs.",
            "resolution_options": "Link VNet to `privatelink.dfs.core.windows.net`, approve Private Endpoint, assign `Storage Blob Data Contributor` (or `Reader`), and wait 2–5 min for IAM cache refresh.",
            "code_example": "nslookup proddata.dfs.core.windows.net  # MUST resolve to 10.x.x.x!",
            "validation": "Confirm both ADF and Databricks read/write `abfss://` successfully with `publicNetworkAccess: Disabled`.",
            "prevention": "Codify DNS Zone Groups + data-plane RBAC in Terraform/Bicep + post-deploy smoke test.",
            "perf_implications": "Traffic stays inside Azure backbone (<1 ms intra-region).",
            "cost_implications": "Zero public egress exposure and clean compliance audit.",
            "interview_questions": ["Why does `Contributor` fail to read ADLS files?", "Which Private DNS Zone is required for `abfss://`?"],
            "architect_lessons": "In Zero-Trust Azure, DNS + data-plane RBAC cause 80% of cutover incidents — always test both first.",
        },
    },
]

ADRS_SEED: list[dict[str, Any]] = [
    ("ADR-001", "SQLite WAL Initially with PostgreSQL-Compatible SQLAlchemy Models", "accepted",
     "Need zero-cost, zero-infra local persistence on Windows while staying ready for future multi-user cloud PostgreSQL.",
     ["Postgres-only Docker requirement", "JSON flat files", "SQLite WAL + SQLAlchemy 2.0"],
     "Use SQLite in WAL mode via SQLAlchemy ORM with explicit foreign keys and workspace isolation columns.",
     "Runs immediately at ₹0 on a 16 GB laptop without Docker overhead; cleanly portable to PostgreSQL.",
     "Single-writer throughput limits compared to managed Postgres.",
     "Must keep migrations additive and avoid SQLite-only SQL syntax.",
     ["backend/app/database/session.py", "backend/app/database/models.py"]),
    ("ADR-002", "Strict ₹0 Cost Policy Enforced in Backend Code", "accepted",
     "Prevent accidental billing, card-required trials, or silent paid fallback routes.",
     ["UI toggle only", "Warn on paid calls", "Hard backend `ZeroCostPolicy.assert_allowed()`"],
     "Block all paid/retired/trial provider IDs and non-`:free` OpenRouter models inside backend policy code.",
     "UI warnings can be bypassed by retries or background workers; backend policy guarantees ₹0.",
     "Some flagship video models queue or require free tokens instead of instant rendering.",
     "Prioritizes safety over instant cloud availability.",
     ["backend/app/providers/secrets_and_policy.py"]),
    ("ADR-003", "Offline MIT Piper Hindi ONNX Over Windows SAPI5", "accepted",
     "Windows desktop lacked native Hindi SAPI5 voices, risking silent or fake English narration.",
     ["Fall back to English SAPI5", "Paid cloud TTS", "MIT Piper ONNX + FFmpeg character/baritone shaping"],
     "Route all Hindi (`hi`) synthesis to local Piper ONNX (`rohan` baritone + `priyamvada`), returning HTTP 503 if synthesis fails.",
     "Verified real synthesis checks duration & loudness; zero cost, zero internet required, 5 distinct roles.",
     "TTS lacks true human organic acting/breathing compared to studio actors.",
     "Requires ~126 MB local model storage.",
     ["backend/app/services/audio_engine.py"]),
    ("ADR-004", "Honest Hybrid Animation Router (No Silent Mannequin Downgrade)", "accepted",
     "Intel UHD 620 laptop cannot run diffusion video models locally; realistic human horror silently fell back to primitive mannequins.",
     ["Always render Blender primitives", "Always require manual Colab", "Autonomous router queueing `E_queue_waiting` when cloud GPU unavailable"],
     "Select `A_local_2d` / `B_local_blender_3d` / `C_free_cloud_gpu` / `E_queue_waiting` honestly per category requirements.",
     "Protects output credibility while maximizing local laptop speed for diagrams, voices, audio, and assembly.",
     "Photoreal >=120s films pause cleanly until a free `HF_TOKEN` or GPU worker is available.",
     "Requires clear status indicators instead of fake completion.",
     ["backend/app/services/hybrid_animation_router.py", "backend/app/workflows/orchestrator.py"]),
    ("ADR-005", "Hard Singing Verification Gate for Kids Songs", "accepted",
     "Prevent spoken TTS from masquerading as sung children's vocals.",
     ["Narrate lyrics over backing track", "Paid Suno/Udio API", "Strict `verify_vocal_is_singing()` gate keeping status honestly pending"],
     "Export original lyrics, MIDI, MusicXML, and instrumental backing; block video completion until genuine singing is verified.",
     "Honesty and ₹0 compliance outweigh shipping fake spoken songs.",
     "Full sung kids song videos remain pending a verified free SVS voicebank.",
     "Clear user messaging under Advanced Settings.",
     ["backend/app/services/song_composer.py", "backend/app/services/svs_adapter.py"]),
]


class AcademyService:
    """Extends CAIF's existing Learning Centre with persistent curriculum, incident library,
    autonomous experience capture from existing execution tables, ADRs & safe source explorer."""

    def __init__(self) -> None:
        self.cfg = get_settings()

    def seed_academy_if_empty(self, db: Session) -> dict[str, int]:
        added_mod = 0
        if db.query(AcademyModule).count() == 0:
            for num, track, slug, title, level, summary, topics, docs in CURRICULUM_SEED:
                db.add(AcademyModule(
                    module_number=num, track=track, slug=slug, title=title, level=level,
                    summary=summary, topics=topics, source_docs=docs,
                    lesson_content={
                        "learning_objectives": [f"Explain core concepts of {title}.", f"Build or diagnose a real workflow using {topics[0]}.", "Apply enterprise security, cost, and reliability trade-offs."],
                        "business_context": summary,
                        "simple_explanation": f"{title} teaches you step-by-step how production systems actually handle {topics[0]} and {topics[-1]} under real load.",
                        "why_it_exists": "Without these patterns, pipelines suffer silent data loss, runaway costs, outages, or unmaintainable glue code.",
                        "common_mistakes": [f"Ignoring failure recovery and idempotency in {title}.", "Treating lab demos as production-ready without monitoring or testing."],
                        "lab_task": f"Inspect a related module inside CAIF Source Explorer or your GitHub repos and map {topics[0]} to actual code lines.",
                        "interview_questions": [f"Walk through an enterprise architecture decision involving {title}.", f"What is the #1 production failure mode in {topics[0]}?"],
                    },
                ))
                added_mod += 1
            db.commit()

        added_inc = 0
        existing_keys = {k[0] for k in db.query(AcademyIncident.incident_key).all()}
        for inc in INCIDENTS_SEED:
            if inc["incident_key"] not in existing_keys:
                db.add(AcademyIncident(**inc))
                added_inc += 1
        if added_inc:
            db.commit()

        added_adr = 0
        existing_adrs = {a[0] for a in db.query(ArchitectureDecisionRecord.adr_code).all()}
        for code, title, status, prob, alts, dec, reason, cons, trade, refs in ADRS_SEED:
            if code not in existing_adrs:
                db.add(ArchitectureDecisionRecord(
                    adr_code=code, title=title, status=status, problem=prob,
                    alternatives=alts, decision=dec, reasoning=reason,
                    consequences=cons, trade_offs=trade, code_refs=refs,
                ))
                added_adr += 1
        if added_adr:
            db.commit()

        added_lessons = 0
        existing_slugs = {s[0] for s in db.query(AcademyLesson.slug).all()}
        for ldict in get_all_lessons():
            if ldict["slug"] not in existing_slugs:
                errs = validate_lesson_dict(ldict)
                if not errs:
                    db.add(AcademyLesson(**ldict))
                    added_lessons += 1
        if added_lessons:
            db.commit()

        return {"added_modules": added_mod, "added_incidents": added_inc, "added_adrs": added_adr, "added_lessons": added_lessons}

    def capture_caif_experiences(self, db: Session, limit: int = 40) -> dict[str, Any]:
        """Autonomously derive redacted, deduplicated journal entries directly from existing CAIF tables."""
        self.seed_academy_if_empty(db)
        added = 0
        updated = 0
        # Track fingerprints inserted in this same batch so SQLAlchemy never hits UNIQUE IntegrityError on flush!
        by_fp: dict[str, EngineeringExperience] = {
            e.fingerprint: e for e in db.query(EngineeringExperience).all()
        }

        def _record_or_bump(fp: str, **kwargs: Any) -> None:
            nonlocal added, updated
            existing = by_fp.get(fp)
            if existing is not None:
                existing.occurrences = (existing.occurrences or 1) + 1
                updated += 1
                return
            row = EngineeringExperience(fingerprint=fp, **kwargs)
            db.add(row)
            by_fp[fp] = row
            added += 1

        # 1. Capture meaningful successes, retries, failures, bottlenecks & waits from AgentExecution
        execs = db.query(AgentExecution).order_by(AgentExecution.started_at.desc()).limit(limit).all()
        for ex in execs:
            has_retry = bool(ex.retry_count and ex.retry_count > 0)
            is_slow = bool(ex.duration_ms and ex.duration_ms > 10000)
            is_error = ex.status == "failed"
            is_wait = ex.status == "waiting"
            raw_err = redact_secrets_in_text(str(ex.error_message or ""))[:400]
            err_l = raw_err.lower()
            is_resource_exhaust = any(k in err_l for k in ("oom", "out of memory", "memory", "quota", "429", "disk space", "timeout"))
            is_video_fail = is_error and any(k in (ex.agent_key or "").lower() for k in ("animation", "video", "blender", "render"))
            is_provider_fail = is_error and any(k in err_l for k in ("provider", "api", "http", "connection", "unavailable", "rate limit"))

            if is_error:
                outcome = "failure"
                cat_lbl = (
                    "Resource Exhaustion" if is_resource_exhaust
                    else ("Video Render Failure" if is_video_fail
                          else ("Provider Failure" if is_provider_fail else "Agent Failure"))
                )
            elif is_wait:
                outcome = "recovery"
                cat_lbl = "Waiting / Quota Hold"
            elif has_retry:
                outcome = "recovery"
                cat_lbl = "Retry & Recovery"
            elif is_slow:
                outcome = "optimization"
                cat_lbl = "Performance Bottleneck"
            else:
                outcome = "success"
                cat_lbl = "Successful Execution"

            fp = hashlib.sha256(f"exec:{ex.agent_key}:{ex.status}:{cat_lbl}:{raw_err[:80]}".encode()).hexdigest()[:32]
            _record_or_bump(
                fp,
                execution_id=ex.id,
                agent_or_component=f"{ex.agent_name} ({ex.agent_key})",
                technology=ex.provider_used or ex.execution_mode or "caif",
                title=f"[{cat_lbl}] {ex.agent_name}: {ex.status.upper()} ({ex.provider_used or ex.execution_mode})",
                outcome=outcome,
                source_type="actual_caif_execution",
                confidence="confirmed",
                symptoms=f"Agent status '{ex.status}' in {ex.duration_ms} ms (retries: {ex.retry_count}).",
                evidence=raw_err or f"Recorded in `agent_executions` row `{ex.id[:8]}` ({ex.duration_ms} ms, retries={ex.retry_count}).",
                root_cause=(
                    raw_err[:200] if is_error
                    else ("Transient failure required automatic retry before completing." if has_retry
                          else ("Execution exceeded 10s latency threshold or waited on free quota." if (is_slow or is_wait)
                                else "Nominal execution within expected latency and quality bounds."))
                ),
                resolution=(
                    "Inspect logs, verify free provider quota/hardware headroom, remediate root cause, and re-run with tests."
                    if (is_error or is_wait)
                    else ("Review retry backoff and idempotency guards to prevent duplicate side effects." if has_retry
                          else ("Profile hot stage or tune batch/preset parameters for Intel UHD 620 / 16 GB RAM." if is_slow
                                else "Capture baseline latency & output metrics for regression monitoring."))
                ),
                lessons=(
                    "Architect Prevention: Enforce circuit breakers, strict retry classification (429/503 vs 400/404), and resource headroom checks before scheduling heavyweight jobs."
                ),
                source_code_refs=["backend/app/agents/registry.py", "backend/app/workflows/orchestrator.py"],
            )

        # 2. Capture failed QualityReports (never fake root causes!)
        qrs = db.query(QualityReport).order_by(QualityReport.created_at.desc()).limit(20).all()
        for qr in qrs:
            if qr.passed:
                continue
            defects_txt = redact_secrets_in_text("; ".join(str(d) for d in (qr.defects or [])))[:500]
            fp = hashlib.sha256(f"qa:{qr.revision_stage}:{defects_txt[:90]}".encode()).hexdigest()[:32]
            _record_or_bump(
                fp,
                execution_id=qr.id,
                agent_or_component="QualityAssuranceService",
                technology="ffmpeg+ffprobe+qa",
                title=f"QA Gate Blocked Render (score {qr.overall_score}/100, stage: {qr.revision_stage or 'review'})",
                outcome="failure",
                source_type="actual_caif_execution",
                confidence="confirmed",
                symptoms=defects_txt or "QA report failed validation.",
                evidence=f"QualityReport `{qr.id[:8]}` on project `{str(qr.project_id)[:8]}` (passed=False).",
                root_cause=defects_txt[:220] or "Unresolved QA defect.",
                resolution=f"Revisit `{qr.revision_stage or 'pipeline'}` stage, fix defects, re-render, and re-run QA.",
                lessons="Hard QA gates prevent defective or silent outputs from reaching publishing.",
                source_code_refs=["backend/app/services/qa_service.py"],
            )

        # 3. Capture failed/waiting ProductionJobs
        jobs = db.query(ProductionJob).filter(ProductionJob.status.in_(["failed", "waiting_for_quota", "waiting_for_provider"])).limit(20).all()
        for j in jobs:
            msg = redact_secrets_in_text(str(j.error_message or j.waiting_reason or ""))[:400]
            fp = hashlib.sha256(f"job:{j.job_type}:{j.status}:{msg[:80]}".encode()).hexdigest()[:32]
            _record_or_bump(
                fp,
                execution_id=j.id,
                agent_or_component=f"ProductionJob ({j.job_type})",
                technology=j.blocked_provider or "scheduler",
                title=f"Job {j.status}: {j.job_type}",
                outcome="recovery" if "waiting" in j.status else "failure",
                source_type="actual_caif_execution",
                confidence="confirmed",
                symptoms=msg or f"Job entered status `{j.status}` at stage `{j.current_stage}`.",
                evidence=f"ProductionJob `{j.id[:8]}` attempts={j.attempts}/{j.max_attempts}.",
                root_cause=msg[:200] or "See scheduler logs.",
                resolution="Queue resumes automatically when eligible free quota/provider returns.",
                lessons="Persistent job queues prevent lost work across restarts and quota windows.",
                source_code_refs=["backend/app/services/scheduler.py"],
            )

        db.commit()
        return {"ok": True, "added": added, "deduplicated_updates": updated, "total_journal_entries": db.query(EngineeringExperience).count()}

    def explore_caif_source(self, rel_path: str = "") -> dict[str, Any]:
        """Safe read-only CAIF Source Code Explorer restricted strictly to backend/app/ and frontend/src/."""
        allowed_roots = [
            ("backend/app", (self.cfg.repo_root / "backend" / "app").resolve()),
            ("frontend/src", (self.cfg.repo_root / "frontend" / "src").resolve()),
        ]
        if not rel_path:
            files: list[dict[str, Any]] = []
            for prefix, root in allowed_roots:
                if not root.exists():
                    continue
                for p in sorted(root.rglob("*")):
                    if not p.is_file() or "__pycache__" in p.parts:
                        continue
                    if p.suffix.lower() in (".py", ".ts", ".tsx", ".css"):
                        rel = f"{prefix}/{p.relative_to(root).as_posix()}"
                        files.append({"path": rel, "size_bytes": p.stat().st_size, "ext": p.suffix.lower()})
            return {"ok": True, "mode": "index", "file_count": len(files), "files": files[:150]}

        clean_rel = rel_path.replace("\\", "/").lstrip("/")
        if ".." in clean_rel or any(bad in clean_rel.lower() for bad in (".env", "secret", "token", ".enc", ".db")):
            return {"ok": False, "error": "Access denied by source-explorer safety policy."}
        target = (self.cfg.repo_root / clean_rel).resolve()
        if not any(str(target).startswith(str(root)) for _, root in allowed_roots):
            return {"ok": False, "error": "Path outside allowed read-only source roots (backend/app, frontend/src)."}
        if not target.is_file():
            return {"ok": False, "error": "File not found."}
        text = target.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        return {
            "ok": True,
            "mode": "file",
            "path": clean_rel,
            "line_count": len(lines),
            "truncated": len(lines) > 350,
            "content": "\n".join(lines[:350]),
        }

    def get_overview(self, db: Session) -> dict[str, Any]:
        self.seed_academy_if_empty(db)
        mods = db.query(AcademyModule).all()
        progs = db.query(AcademyProgress).all()
        completed_mods = sum(1 for p in progs if p.item_type == "module" and p.completed)
        saved_count = sum(1 for p in progs if p.saved)
        by_track = {"data_engineering": 0, "genai": 0, "agentic_ai": 0}
        for m in mods:
            by_track[m.track] = by_track.get(m.track, 0) + 1
        completed_ids = {p.item_id for p in progs if p.item_type == "module" and p.completed}
        next_mod = next((m for m in sorted(mods, key=lambda x: x.module_number) if m.id not in completed_ids), None)
        return {
            "modules_total": len(mods),
            "modules_by_track": by_track,
            "incidents_total": db.query(AcademyIncident).count(),
            "journal_total": db.query(EngineeringExperience).count(),
            "adrs_total": db.query(ArchitectureDecisionRecord).count(),
            "completed_modules": completed_mods,
            "saved_items": saved_count,
            "recommended_next": (
                {"id": next_mod.id, "module_number": next_mod.module_number, "title": next_mod.title, "track": next_mod.track, "level": next_mod.level}
                if next_mod else None
            ),
            "recent_experiences": [
                {"id": e.id, "title": e.title, "outcome": e.outcome, "confidence": e.confidence, "agent": e.agent_or_component}
                for e in db.query(EngineeringExperience).order_by(EngineeringExperience.created_at.desc()).limit(5).all()
            ],
            "recent_incidents": [
                {"id": i.id, "title": i.title, "domain": i.domain, "severity": i.severity, "source_type": i.source_type}
                for i in db.query(AcademyIncident).order_by(AcademyIncident.created_at.desc()).limit(5).all()
            ],
        }

    # ------------------------------------------------------------------
    # INTERACTIVE INCIDENT SIMULATIONS (progressive evidence disclosure)
    # ------------------------------------------------------------------

    def list_simulations(self, db: Session) -> list[dict[str, Any]]:
        """Return interactive simulations WITHOUT revealing root cause or solutions upfront."""
        sims = [
            {
                "key": "sim_spark_skew_99",
                "title": "Spark Nightly ETL Stuck at 199/200 Tasks & Executor OOM",
                "domain": "spark",
                "difficulty": "intermediate",
                "provenance_label": "Industry — Verified Public Case Study",
                "brief": "Your company's 2 AM banking ledger join job suddenly stalls at 99% completion for 45 minutes before failing with Exit Code 137. Downstream regulatory dashboards are delayed.",
                "clues": [
                    {"id": "logs", "label": "Executor Logs", "content": "ERROR CoarseGrainedExecutorBackend: Executor 7 lost (Exit code 137, container killed by YARN/K8s OOMKiller). GC overhead limit exceeded."},
                    {"id": "metrics", "label": "Spark UI Metrics", "content": "Stage 14 (SortMergeJoin): median task duration = 11s, p75 = 18s, max task duration = 2,640s (199/200 complete). Shuffle Spill (Disk) on task 142 = 41.8 GB."},
                    {"id": "code", "label": "PySpark Snippet", "content": "joined = txns.join(customers, 'customer_id', 'left')  # NULL & guest customer_id rows NOT filtered"},
                    {"id": "data", "label": "Data Profile", "content": "SELECT customer_id, COUNT(*) FROM txns GROUP BY 1 ORDER BY 2 DESC LIMIT 3 -> (NULL: 18,400,000), ('GUEST': 9,200,000), ('C-8812': 4,100)"},
                ],
                "keywords": ["skew", "null", "salting", "aqe", "broadcast", "partition", "oom", "shuffle"],
                "expert_root_cause": "Extreme data skew on NULL and 'GUEST' customer_id values sent ~27.6M rows into a single reducer partition during SortMergeJoin, exhausting executor memory.",
                "levels": {
                    "level1_immediate": "Isolate NULL/GUEST rows from the skewed join temporarily (or rerun with higher executor memory only to meet morning SLA), clearly marking as temporary relief.",
                    "level2_engineering": "Split NULL/default keys into a separate path, union after join, enable `spark.sql.adaptive.enabled=true` and `skewJoin.enabled=true`, and add unit tests covering skewed distributions.",
                    "level3_architect": "Enforce Bronze→Silver key-distribution observability (alert when top-1% key share > 5%), standardize join contracts, and avoid nullable surrogate keys in fact tables.",
                },
                "senior_perspective": "Never resize clusters blindly before inspecting Spark UI task duration distribution and top-key cardinality.",
                "architect_perspective": "Data skew is an upstream data-modeling and contract issue first, and a Spark tuning issue second.",
            },
            {
                "key": "sim_caif_duration_trunc",
                "title": "CAIF Horror Film Truncated to 5.9 Seconds Despite 120s Minimum",
                "domain": "agentic",
                "difficulty": "intermediate",
                "provenance_label": "CAIF — Actual Execution Evidence",
                "brief": "A user requested a >=120s Hindi horror film using `auto_best_quality` mode. The system finished and stored a 5.9s MP4 with `asset_role='final'` and cut off the Hindi narration mid-sentence.",
                "clues": [
                    {"id": "logs", "label": "Orchestrator Trace", "content": "Tier 1 `ai_video_gen` returned waiting=True (2 clips / 10s rendered). Fallback entered Tier 2 `animation_3d` (rendered 140s), then `video_director_editor` ran."},
                    {"id": "metrics", "label": "FFprobe Output", "content": "master_audio_wav: 25.4s, output_mp4 video_stream: 5.9s, audio_stream: 5.9s, asset_role: 'final'."},
                    {"id": "code", "label": "FFmpeg Mux Command", "content": "ffmpeg -i stitched.mp4 -i master_audio.wav -c:v copy -c:a aac -shortest output.mp4"},
                    {"id": "qa", "label": "QA Gate Condition", "content": "is_horror_long = proj.category == 'horror' and proj.animation_mode in ('blender_bpy', '3d_blender')  # Missed auto_best_quality!"},
                ],
                "keywords": ["shortest", "state", "leak", "scene_clips", "preview", "final", "qa", "auto_best_quality", "floor", "minimum"],
                "expert_root_cause": "Partial Tier-1 `scene_clips` leaked in shared LangGraph state into `VideoDirectorEditorAgent`, which ran `-shortest` (truncating longer audio), while QA bypassed the 120s minimum for `auto_best_quality` mode.",
                "levels": {
                    "level1_immediate": "Demote the 5.9s asset from `final` to `preview` and mark the project `blocked` so it cannot reach publishing.",
                    "level2_engineering": "Clear partial `scene_clips` on fallback, flag `duration_shortfall` + `audio_truncated` in assembler, enforce hard 120s floor across ALL modes in QA, add regression tests.",
                    "level3_architect": "Introduce typed artifact-role invariants (`preview` vs `final`), defense-in-depth duration validation at every pipeline boundary, and automated post-render FFprobe gates.",
                },
                "senior_perspective": "Shared mutable state across fallback branches is a classic multi-agent bug — clear stale outputs on transition.",
                "architect_perspective": "Never trust one stage's gate; enforce contract invariants at planner, assembler, and QA independently.",
            },
            {
                "key": "sim_rag_wrong_policy",
                "title": "Enterprise RAG Assistant Citing Outdated Policy PDF & Missing Error Codes",
                "domain": "genai",
                "difficulty": "advanced",
                "provenance_label": "Laboratory — Simulated Scenario",
                "brief": "Employees complain the internal HR/IT RAG chatbot answers exact error-code queries incorrectly and cites a superseded 2023 policy instead of 2026.",
                "clues": [
                    {"id": "logs", "label": "Retrieval Log", "content": "Query: 'ERR-4092 timeout reset'. Top-3 cosine matches returned generic networking paragraphs (similarity 0.61-0.64). Actual ERR-4092 table missed entirely."},
                    {"id": "metrics", "label": "Evaluation Metrics", "content": "Golden Eval (50 Qs): Exact-code Recall@5 = 0.28, Date-freshness accuracy = 0.54, Faithfulness = 0.72."},
                    {"id": "code", "label": "Ingestion Config", "content": "chunk_size=1000, chunk_overlap=0, metadata={'source': filename}, search_mode='dense_only'"},
                    {"id": "data", "label": "Index Inventory", "content": "Vector DB contains both `policy_2023.pdf` and `policy_2026.pdf` with no `is_active` flag or superseding rule."},
                ],
                "keywords": ["hybrid", "bm25", "chunk", "metadata", "filter", "rerank", "version", "active", "recall", "table"],
                "expert_root_cause": "Fixed naive chunking broke tables/headers, dense-only embeddings missed exact error codes, and missing lifecycle metadata allowed superseded 2023 documents into top-k context.",
                "levels": {
                    "level1_immediate": "Delete or quarantine `policy_2023.pdf` vectors from the active index and re-test policy answers.",
                    "level2_engineering": "Switch to structure-aware chunking with overlap, add `is_active` + `effective_year` metadata filters, enable BM25+vector hybrid search + cross-encoder reranking.",
                    "level3_architect": "Build a versioned incremental RAG ingestion pipeline with golden-dataset regression tests gating every chunking/embedding release.",
                },
                "senior_perspective": "Most 'hallucination' bugs in RAG are actually retrieval, chunking, and data-lifecycle bugs.",
                "architect_perspective": "Treat vector indexes like production Gold tables: versioned, auditable, incrementally synced, and regression-tested.",
            },
            {
                "key": "sim_agent_loop_mcp",
                "title": "Autonomous Agent Exhausted API Quota in Infinite MCP Tool Loop",
                "domain": "agentic",
                "difficulty": "advanced",
                "provenance_label": "Industry — Verified Public Case Study",
                "brief": "An agent tasked with fetching GitHub issues kept invoking the same failing MCP tool 80 times in 90 seconds, exhausting free daily quota and hanging the worker.",
                "clues": [
                    {"id": "logs", "label": "Agent Trace", "content": "Step 12..80: tool=`github_get_issue`, args={'num': 9999}, result='HTTP 404 Not Found' (identical hash repeated 68 times)."},
                    {"id": "metrics", "label": "Quota Telemetry", "content": "RPM spiked to 58/min (limit 30). Remaining daily quota dropped to 0. Zero state changes between step 12 and 80."},
                    {"id": "code", "label": "Graph Invoke", "content": "compiled.invoke(state)  # no recursion_limit, no tool-call deduplication or circuit breaker"},
                    {"id": "security", "label": "Permission Check", "content": "Agent token also held `delete_issue` scope unused by the read-only task."},
                ],
                "keywords": ["loop", "recursion", "limit", "circuit", "breaker", "backoff", "hash", "dedup", "least privilege", "permission", "scope"],
                "expert_root_cause": "Missing recursion limit, identical-call cycle detection, error backoff, and least-privilege tool scoping turned a simple 404 into a runaway retry loop.",
                "levels": {
                    "level1_immediate": "Kill the stuck execution, revoke/scope down the token to read-only, and clear the poisoned job state.",
                    "level2_engineering": "Set `recursion_limit`, hash `(tool_name, args)` to halt on repeated identical failures, classify 404 as non-retryable, and add unit test simulating MCP outage.",
                    "level3_architect": "Centralize circuit breakers, token-bucket quota enforcement, least-privilege MCP tool allow-lists, and human approval boundaries for all side-effect tools.",
                },
                "senior_perspective": "Distinguish retryable errors (429/503) from permanent errors (400/404) before retrying.",
                "architect_perspective": "Agent autonomy must scale with observability, hard budget bounds, and blast-radius isolation.",
            },
        ]
        # Attach latest attempt summary per simulation (without leaking answers prematurely!)
        out = []
        for s in sims:
            attempts = db.query(SimulationAttempt).filter(SimulationAttempt.target_key == s["key"]).order_by(SimulationAttempt.created_at.desc()).all()
            out.append({
                "key": s["key"],
                "title": s["title"],
                "domain": s["domain"],
                "difficulty": s["difficulty"],
                "provenance_label": s["provenance_label"],
                "brief": s["brief"],
                "clues": s["clues"],
                "attempt_count": len(attempts),
                "best_score": max((a.evaluation_score for a in attempts), default=None),
            })
        return out

    def _get_sim_def(self, key: str) -> dict[str, Any] | None:
        # Full internal definitions reused cleanly by calling list logic
        defs = {
            "sim_spark_skew_99": (
                "spark",
                ["skew", "null", "salting", "aqe", "broadcast", "partition", "oom", "shuffle"],
                "Extreme data skew on NULL and 'GUEST' customer_id values sent ~27.6M rows into one reducer partition during SortMergeJoin, triggering Executor OOM.",
                {
                    "level1_immediate": "Isolate NULL/GUEST rows temporarily or boost executor memory to meet SLA while flagging as temporary relief.",
                    "level2_engineering": "Split NULL/default keys, enable AQE skewJoin, union back cleanly, and test against skewed fixture.",
                    "level3_architect": "Add Bronze→Silver cardinality observability & join-key data contracts.",
                },
                "Check Spark UI task duration distribution & key counts before resizing clusters.",
                "Data skew is a data-modeling/contract problem first, Spark tuning second.",
            ),
            "sim_caif_duration_trunc": (
                "agentic",
                ["shortest", "state", "leak", "scene_clips", "preview", "final", "qa", "auto_best_quality", "floor", "minimum"],
                "Partial Tier-1 `scene_clips` leaked in shared state into `VideoDirectorEditorAgent` running FFmpeg `-shortest`, while QA skipped the 120s floor on `auto_best_quality`.",
                {
                    "level1_immediate": "Demote short clip to `preview` and mark project `blocked`.",
                    "level2_engineering": "Clear partial `scene_clips` on fallback, flag `duration_shortfall`, enforce 120s floor across ALL modes, add regression tests.",
                    "level3_architect": "Typed artifact roles (`preview` vs `final`) + defense-in-depth duration gates at every pipeline boundary.",
                },
                "Clear stale shared-state outputs on every fallback transition.",
                "Never rely on a single stage's QA gate; enforce invariants at planner, assembler, and QA.",
            ),
            "sim_rag_wrong_policy": (
                "genai",
                ["hybrid", "bm25", "chunk", "metadata", "filter", "rerank", "version", "active", "recall", "table"],
                "Fixed naive chunking broke tables, dense-only search missed exact error codes, and missing lifecycle metadata allowed superseded 2023 policies into context.",
                {
                    "level1_immediate": "Quarantine `policy_2023.pdf` vectors and validate active responses.",
                    "level2_engineering": "Structure-aware chunking + overlap, `is_active` metadata filter, BM25+dense hybrid search + reranking.",
                    "level3_architect": "Versioned incremental RAG ingestion with golden-dataset regression tests.",
                },
                "Most 'hallucination' bugs in RAG are actually retrieval and data-lifecycle bugs.",
                "Treat vector indexes like production Gold tables: versioned, auditable, regression-tested.",
            ),
            "sim_agent_loop_mcp": (
                "agentic",
                ["loop", "recursion", "limit", "circuit", "breaker", "backoff", "hash", "dedup", "least privilege", "permission", "scope"],
                "Missing recursion limit, identical-call cycle detection, error classification, and least-privilege tool scoping turned a 404 into a runaway quota-draining loop.",
                {
                    "level1_immediate": "Terminate stuck run and scope down token to read-only.",
                    "level2_engineering": "Enforce `recursion_limit`, hash `(tool, args)` to break cycles, stop retrying 404s, add outage test.",
                    "level3_architect": "Central circuit breakers, quota trackers, least-privilege MCP allow-lists, and human approval boundaries.",
                },
                "Classify errors into retryable (429/503) vs permanent (400/404).",
                "Higher autonomy requires stricter hard bounds and blast-radius isolation.",
            ),
        }
        if key not in defs:
            return None
        domain, kws, rc, levels, sr, arch = defs[key]
        return {"domain": domain, "keywords": kws, "root_cause": rc, "levels": levels, "senior": sr, "architect": arch}

    def submit_simulation(
        self,
        db: Session,
        target_key: str,
        hypothesis: str,
        unlocked_clues: list[str],
        level1: str,
        level2: str,
        level3: str,
    ) -> dict[str, Any]:
        sdef = self._get_sim_def(target_key)
        if not sdef:
            return {"ok": False, "error": f"Unknown simulation key: {target_key}"}
        combined = f"{hypothesis} {level1} {level2} {level3}".lower()
        hits = [kw for kw in sdef["keywords"] if kw in combined]
        kw_score = min(55.0, (len(hits) / max(3, len(sdef["keywords"]) * 0.5)) * 55.0)
        level_score = (15.0 if len(level1.strip()) >= 15 else 0.0) + (15.0 if len(level2.strip()) >= 15 else 0.0) + (15.0 if len(level3.strip()) >= 15 else 0.0)
        total = round(min(100.0, kw_score + level_score), 1)
        feedback = {
            "matched_concepts": hits,
            "expert_root_cause": sdef["root_cause"],
            "expert_levels": sdef["levels"],
            "senior_perspective": sdef["senior"],
            "architect_perspective": sdef["architect"],
            "note": "Honest keyword + 3-level completeness rubric (not a substitute for peer architect review).",
        }
        row = SimulationAttempt(
            attempt_type="incident_simulation",
            target_key=target_key,
            domain=sdef["domain"],
            unlocked_clues=unlocked_clues,
            hypothesis=hypothesis[:3000],
            level1_immediate=level1[:2000],
            level2_engineering=level2[:2000],
            level3_architect=level3[:2000],
            evaluation_score=total,
            feedback=feedback,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return {"ok": True, "attempt_id": row.id, "score": total, "feedback": feedback}

    def list_design_challenges(self) -> list[dict[str, Any]]:
        return [
            {
                "key": "arch_banking_cdc",
                "title": "Design a Scalable Banking CDC & SCD2 Lakehouse Platform",
                "domain": "data_engineering",
                "difficulty": "architect",
                "requirements": "Capture 50M daily core-banking updates with < 2 min lag, preserve full regulatory SCD2 history, support exact-point Time Travel audits, RPO < 5 min, strict PII masking.",
                "prompt": "Outline: (1) Ingestion & CDC pattern, (2) Bronze/Silver/Gold schema & SCD2 MERGE, (3) Security/RBAC/PII governance, (4) Failure handling & DR, (5) Cost & trade-offs.",
            },
            {
                "key": "arch_enterprise_rag",
                "title": "Architect an Enterprise RAG Knowledge Platform with Zero Hallucinated Citations",
                "domain": "genai",
                "difficulty": "architect",
                "requirements": "Index 250K versioned internal PDFs/docs, handle ACL document permissions, hybrid keyword+semantic search, automated faithfulness evals, strict citation grounding.",
                "prompt": "Outline: (1) Ingestion/chunking/versioning, (2) Hybrid retrieval & reranking, (3) Per-user ACL security, (4) Evaluation & drift monitoring, (5) Cost & latency trade-offs.",
            },
            {
                "key": "arch_secure_multi_agent",
                "title": "Design a Secure Multi-Agent Automation System Using LangGraph & MCP",
                "domain": "agentic_ai",
                "difficulty": "architect",
                "requirements": "Supervisor delegating across 5 specialist agents via MCP tools, strict ₹0/budget ceiling, human approval on destructive actions, crash-safe checkpoints, prompt-injection defense.",
                "prompt": "Outline: (1) StateGraph topology & reducers, (2) MCP security & least-privilege scopes, (3) Checkpointing & failure recovery, (4) Loop/quota guardrails, (5) Observability & evals.",
            },
        ]

    def submit_design_challenge(self, db: Session, target_key: str, domain: str, response_text: str, tradeoffs_text: str) -> dict[str, Any]:
        text_l = f"{response_text} {tradeoffs_text}".lower()
        rubric_groups = {
            "requirements_nfr": ("latency", "rpo", "rto", "sla", "throughput", "volume", "scale"),
            "data_or_state_model": ("scd2", "bronze", "silver", "gold", "schema", "checkpoint", "reducer", "chunk", "vector"),
            "reliability_failure": ("retry", "dlq", "backoff", "circuit", "fallback", "idempotent", "fail"),
            "security_governance": ("rbac", "pii", "acl", "secret", "vault", "least", "permission", "injection", "audit"),
            "cost_tradeoffs": ("cost", "trade-off", "tradeoff", "budget", "alternative", "latency"),
        }
        covered = {k: any(tok in text_l for tok in toks) for k, toks in rubric_groups.items()}
        score = round((sum(1 for v in covered.values() if v) / len(rubric_groups)) * 100.0, 1)
        row = SimulationAttempt(
            attempt_type="design_challenge",
            target_key=target_key,
            domain=domain,
            hypothesis=response_text[:6000],
            level3_architect=tradeoffs_text[:3000],
            evaluation_score=score,
            feedback={"rubric_coverage": covered, "note": "Demonstrated rubric coverage — review missing pillars before claiming architect competency."},
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return {"ok": True, "attempt_id": row.id, "score": score, "rubric_coverage": covered}

    def get_competencies(self, db: Session) -> dict[str, Any]:
        """Compute HONEST demonstrated competencies from real simulation & design submissions ONLY."""
        attempts = db.query(SimulationAttempt).all()
        progs = db.query(AcademyProgress).all()
        by_domain: dict[str, list[float]] = {}
        for a in attempts:
            by_domain.setdefault(a.domain, []).append(float(a.evaluation_score))
        tracks = [
            ("spark", "PySpark & Performance Tuning"),
            ("data_engineering", "Data Engineering Architecture"),
            ("genai", "GenAI & RAG Systems"),
            ("agentic", "Agentic AI Debugging & Guardrails"),
            ("agentic_ai", "Multi-Agent System Design"),
        ]
        matrix = []
        for dom, label in tracks:
            scores = by_domain.get(dom, [])
            avg = round(sum(scores) / len(scores), 1) if scores else 0.0
            level = (
                "Architect (Demonstrated)" if (len(scores) >= 2 and avg >= 85.0)
                else ("Practitioner" if (len(scores) >= 1 and avg >= 60.0)
                      else ("Attempted" if len(scores) >= 1 else "Not Demonstrated Yet"))
            )
            matrix.append({"domain": dom, "label": label, "attempts": len(scores), "avg_score": avg, "level": level})
        weakest = next((m for m in matrix if m["attempts"] == 0 or m["avg_score"] < 70.0), None)
        return {
            "total_practical_attempts": len(attempts),
            "modules_marked_read": sum(1 for p in progs if p.item_type == "module" and p.completed),
            "note": "Architect-level competency is NEVER awarded just for reading modules — only demonstrated simulations & design reviews count.",
            "matrix": matrix,
            "recommended_next_challenge": weakest["label"] if weakest else "All tracked competencies demonstrated!",
        }

    # ------------------------------------------------------------------
    # EXECUTABLE LOCAL DUCKDB SQL LAB (Strict read-only, zero cost)
    # ------------------------------------------------------------------

    def run_sql_lab(self, query: str) -> dict[str, Any]:
        """Execute a real read-only SQL query against an in-memory DuckDB Banking/Orders dataset."""
        import re
        import time
        import duckdb

        q = (query or "").strip().rstrip(";")
        if not q:
            return {"ok": False, "error": "SQL query is empty."}
        # Strict read-only guard: allow ONLY SELECT / WITH / EXPLAIN and forbid destructive / filesystem statements
        first_tok = q.split()[0].upper()
        if first_tok not in ("SELECT", "WITH", "EXPLAIN"):
            return {"ok": False, "error": "Only read-only SELECT, WITH, or EXPLAIN queries are permitted in the lab sandbox."}
        if re.search(r"\b(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE|ATTACH|DETACH|COPY|PRAGMA|READ_CSV|READ_PARQUET|HTTP)\b", q, re.I):
            return {"ok": False, "error": "Forbidden statement in read-only SQL lab sandbox."}

        con = duckdb.connect(":memory:")
        try:
            con.execute("""
                CREATE TABLE customers (customer_id VARCHAR, name VARCHAR, segment VARCHAR, city VARCHAR, is_current BOOLEAN, valid_from DATE);
                INSERT INTO customers VALUES
                  ('C001','Aarav','Retail','Bengaluru',true,'2025-01-01'),
                  ('C002','Meera','Premier','Mumbai',true,'2025-03-10'),
                  ('C002','Meera','Standard','Mumbai',false,'2024-01-01'),
                  ('C003','Rohan','SMB','Pune',true,'2025-06-01'),
                  ('GUEST','Guest Pool','Anon','NA',true,'2024-01-01');
                CREATE TABLE orders (order_id INT, customer_id VARCHAR, amount DOUBLE, status VARCHAR, created_at DATE);
                INSERT INTO orders VALUES
                  (101,'C001',1200.0,'PAID','2026-01-05'),
                  (102,'C002',4500.0,'PAID','2026-01-06'),
                  (103,'C001',800.0,'FAILED','2026-01-07'),
                  (104,NULL,300.0,'PAID','2026-01-07'),
                  (105,'GUEST',150.0,'PAID','2026-01-08'),
                  (106,'GUEST',220.0,'PAID','2026-01-08'),
                  (107,'C003',9800.0,'PAID','2026-01-10'),
                  (108,'C002',3100.0,'PAID','2026-01-12');
            """)
            t0 = time.perf_counter()
            rel = con.execute(q)
            cols = [d[0] for d in (rel.description or [])]
            rows = [[str(v) if v is not None else None for v in r] for r in rel.fetchmany(50)]
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return {"ok": True, "execution_mode_label": "ACTUAL EXECUTION", "engine": f"DuckDB {duckdb.__version__} (in-memory)", "columns": cols, "rows": rows, "row_count": len(rows), "elapsed_ms": ms}
        except Exception as exc:
            return {"ok": False, "error": str(exc)[:300]}
        finally:
            con.close()

    def get_coverage_matrix(self, db: Session) -> dict[str, Any]:
        """Honest 14-domain Engineering Lifecycle Coverage Matrix with explicit observability gaps."""
        exp_rows = db.query(EngineeringExperience).all()
        inc_domains = {i.domain for i in db.query(AcademyIncident).all()}
        att_domains = {a.domain for a in db.query(SimulationAttempt).all()}
        has_caif_exp = len(exp_rows) > 0

        domains = [
            ("Multi-Source Ingestion", "ingestion", True, False, True, "API/DB/Kafka patterns covered; external SaaS logs unavailable locally."),
            ("Data Integration & Drift", "ingestion", True, True, False, "Schema drift & dedup covered; live warehouse drift monitor external."),
            ("Storage & Delta Lake", "delta", True, False, False, "SQLite WAL observed locally; cloud ADLS/Delta logs unavailable locally."),
            ("Processing (SQL/PySpark)", "spark", True, True, True, "Executable DuckDB SQL Lab live; PySpark skew simulation live."),
            ("Transformation (ETL/SCD2)", "delta", True, True, False, "SCD2 & MERGE covered; SQL Lab includes live SCD2 customer rows."),
            ("Orchestration (ADF/Workflows)", "adf", True, False, False, "CAIF scheduler observed; external Azure ADF Run logs unavailable."),
            ("Cloud Infrastructure (Azure)", "ops", True, False, False, "Architecture covered; zero paid cloud accounts attached."),
            ("Streaming (Kafka/Watermarks)", "streaming", True, True, False, "Interactive Kafka DLQ animation live; external broker unavailable."),
            ("Governance (Unity Catalog)", "delta", True, False, False, "RBAC/PII design covered; live Unity Catalog external."),
            ("DevOps / CI/CD & IaC", "ops", True, False, False, "Git/GitHub Actions covered; live deploy logs external."),
            ("Production Ops & Recovery", "ops", True, False, False, "Real CAIF execution failures captured in Experience Journal."),
            ("GenAI / RAG / Vector Search", "genai", True, True, True, "Hybrid RAG animation + simulation + design challenge live."),
            ("Agentic AI / MCP / LangGraph", "agentic", True, True, True, "Live CAIF agent traces + loop simulation + real 5s-truncation case."),
            ("Enterprise Architecture", "agentic_ai", True, True, True, "ADRs + 3 enterprise design challenges + honest competency rubric."),
        ]
        rows = []
        for label, dom, theory, animated, lab_or_ch, obs_note in domains:
            caif_real = has_caif_exp and dom in ("ops", "agentic")
            rows.append({
                "domain": label,
                "theory_covered": theory,
                "animated_explanation": animated,
                "incident_available": dom in inc_domains,
                "practical_lab_or_challenge": lab_or_ch,
                "actual_caif_experience": caif_real,
                "learner_practiced": dom in att_domains,
                "honest_status": (
                    "Actual CAIF experience recorded" if caif_real
                    else ("Simulated incident completed" if dom in att_domains
                          else ("Theory covered" if theory else "Not yet covered"))
                ),
                "observability_note": obs_note,
            })
        return {
            "total_domains": len(rows),
            "caif_live_sources_connected": ["agent_executions", "quality_reports", "production_jobs", "audit_logs"],
            "external_sources_not_connected": ["Azure Data Factory Run Logs", "Databricks Spark UI / Cluster Logs", "Apache Kafka Broker Metrics", "Unity Catalog Lineage API"],
            "matrix": rows,
        }

    # ------------------------------------------------------------------
    # SAFE PYTHON DE LAB & LOCAL PIPELINE SIMULATORS (Clearly Labeled)
    # ------------------------------------------------------------------

    def run_python_lab(self, code: str) -> dict[str, Any]:
        """Execute a restricted local Python 3.12 Data Engineering lab snippet safely."""
        import ast
        import io
        import time
        from contextlib import redirect_stdout

        src = (code or "").strip()
        if not src:
            return {"ok": False, "error": "Python code is empty."}
        if len(src) > 4000:
            return {"ok": False, "error": "Lab snippet exceeds 4,000 char limit."}

        # AST safety check: disallow imports, dunders, file/network/OS access
        try:
            tree = ast.parse(src)
        except SyntaxError as exc:
            return {"ok": False, "error": f"SyntaxError: {exc}"}

        forbidden_names = {"open", "eval", "exec", "compile", "__import__", "input", "breakpoint", "globals", "locals", "vars"}
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                return {"ok": False, "error": "Imports are blocked inside the sandboxed Python DE lab."}
            if isinstance(node, ast.Name) and node.id in forbidden_names:
                return {"ok": False, "error": f"Disallowed builtin '{node.id}' in lab sandbox."}
            if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
                return {"ok": False, "error": "Dunder attribute access is disallowed in lab sandbox."}

        safe_builtins = {
            "len": len, "range": range, "list": list, "dict": dict, "set": set, "tuple": tuple,
            "str": str, "int": int, "float": float, "bool": bool, "sum": sum, "min": min,
            "max": max, "sorted": sorted, "enumerate": enumerate, "zip": zip, "round": round,
            "abs": abs, "any": any, "all": all, "print": print,
        }
        sample_events = [
            {"id": 1, "cust": "C001", "amt": 1200.0, "ts": "2026-01-01T10:00:00Z"},
            {"id": 2, "cust": "C002", "amt": 4500.0, "ts": "2026-01-01T10:01:00Z"},
            {"id": 2, "cust": "C002", "amt": 4500.0, "ts": "2026-01-01T10:01:05Z"},
            {"id": 3, "cust": None, "amt": 300.0, "ts": "2026-01-01T10:02:00Z"},
        ]
        env = {"__builtins__": safe_builtins, "events": sample_events}
        buf = io.StringIO()
        t0 = time.perf_counter()
        try:
            with redirect_stdout(buf):
                exec(compile(tree, "<de_lab>", "exec"), env, env)
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return {
                "ok": True,
                "execution_mode_label": "ACTUAL EXECUTION",
                "engine": "Python 3.12 (restricted sandbox, local)",
                "stdout": buf.getvalue()[:3000],
                "result": repr(env.get("result"))[:600] if "result" in env else None,
                "elapsed_ms": ms,
            }
        except Exception as exc:
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}", "stdout": buf.getvalue()[:1000]}

    def run_pipeline_simulator(self, sim_type: str = "delta_scd2_merge") -> dict[str, Any]:
        """Functional local simulations clearly labeled SIMULATION for cloud-only DE tech."""
        import duckdb

        if sim_type == "spark_skew_aqe":
            # Real mathematical partition distribution across 200 reducers (before vs after splitting NULL/GUEST)
            total_rows = 30_000_000
            null_rows = 18_400_000
            guest_rows = 9_200_000
            normal_rows = total_rows - null_rows - guest_rows
            before_max = null_rows + (normal_rows // 200)
            after_max = (normal_rows // 200) + 120_000  # split + salted hot keys across 200 tasks
            return {
                "ok": True,
                "execution_mode_label": "LOCAL SIMULATION",
                "mode": "SIMULATION",
                "sim_type": "spark_skew_aqe",
                "note": "Local Python mathematical simulation (PySpark is NOT installed in backend/.venv; JDK 17 IS present).",
                "before": {"partitions": 200, "median_rows_per_task": normal_rows // 200, "max_rows_single_task": before_max, "skew_ratio": round(before_max / (normal_rows // 200), 1), "est_oom_risk": True},
                "after_aqe_split": {"partitions": 200, "median_rows_per_task": normal_rows // 200, "max_rows_single_task": after_max, "skew_ratio": round(after_max / (normal_rows // 200), 1), "est_oom_risk": False},
            }

        if sim_type == "adf_watermark_partial_load":
            return {
                "ok": True,
                "execution_mode_label": "LOCAL SIMULATION",
                "mode": "SIMULATION",
                "sim_type": "adf_watermark_partial_load",
                "note": "Local ADF orchestration simulation (no Azure subscription connected).",
                "broken_flow": {
                    "steps": ["Lookup Watermark (2026-01-01)", "Copy Activity (PARTIAL FAIL: 420/1000 rows)", "Update Watermark (ADVANCED to 2026-01-02 — WRONG!)"],
                    "data_loss_rows": 580,
                },
                "fixed_flow": {
                    "steps": ["Lookup Watermark (2026-01-01)", "Copy Activity (1000/1000 rows)", "Reconcile Counts (1000 == 1000 ✓)", "On-Success Update Watermark (2026-01-02)"],
                    "data_loss_rows": 0,
                },
            }

        # Default: real in-memory DuckDB SCD Type 2 + Delta Time Travel simulation
        con = duckdb.connect(":memory:")
        try:
            con.execute("""
                CREATE TABLE dim_v0 (customer_id VARCHAR, segment VARCHAR, is_current BOOLEAN, valid_from DATE, valid_to DATE, version INT);
                INSERT INTO dim_v0 VALUES
                  ('C001','Retail',true,'2025-01-01','9999-12-31',0),
                  ('C002','Standard',true,'2025-01-01','9999-12-31',0);
                CREATE TABLE dim_v1 AS SELECT * FROM dim_v0;
                UPDATE dim_v1 SET is_current=false, valid_to='2026-01-10' WHERE customer_id='C002' AND is_current=true;
                INSERT INTO dim_v1 VALUES ('C002','Premier',true,'2026-01-11','9999-12-31',1);
                INSERT INTO dim_v1 VALUES ('C003','SMB',true,'2026-01-11','9999-12-31',1);
            """)
            v0 = [list(map(str, r)) for r in con.execute("SELECT * FROM dim_v0 ORDER BY customer_id").fetchall()]
            v1 = [list(map(str, r)) for r in con.execute("SELECT * FROM dim_v1 ORDER BY customer_id, version").fetchall()]
            return {
                "ok": True,
                "execution_mode_label": "LOCAL SIMULATION",
                "mode": "SIMULATION (backed by real DuckDB SQL)",
                "sim_type": "delta_scd2_merge",
                "delta_log_versions": [
                    {"version": 0, "operation": "CREATE TABLE", "rows": v0},
                    {"version": 1, "operation": "MERGE (SCD2 update C002 + insert C003)", "rows": v1},
                ],
                "time_travel_note": "Querying VERSION AS OF 0 returns C002='Standard'; VERSION AS OF 1 returns history + active C002='Premier'.",
            }
        finally:
            con.close()

    # ------------------------------------------------------------------
    # DEEP LESSONS A–G, LESSON PROGRESS, QUIZ VALIDATION & AI TUTOR
    # ------------------------------------------------------------------

    def list_module_lessons(self, db: Session, module_number: int) -> list[dict[str, Any]]:
        self.seed_academy_if_empty(db)
        rows = (
            db.query(AcademyLesson)
            .filter(AcademyLesson.module_number == module_number)
            .order_by(AcademyLesson.lesson_number.asc())
            .all()
        )
        pmap = {
            p.lesson_slug: p
            for p in db.query(AcademyLessonProgress)
            .filter(AcademyLessonProgress.module_number == module_number)
            .all()
        }
        from app.services.engine_capability_registry import classify_lab_execution
        out = []
        for r in rows:
            pr = pmap.get(r.slug)
            c_sec = r.lesson_c_handson or {}
            ebadge = classify_lab_execution(c_sec.get("lab_runner", "manual"), c_sec.get("sim_type", ""), r.module_number)
            out.append({
                "id": r.id,
                "slug": r.slug,
                "module_number": r.module_number,
                "lesson_number": r.lesson_number,
                "title": r.title,
                "difficulty": r.difficulty,
                "estimated_minutes": r.estimated_minutes,
                "lab_runner": c_sec.get("lab_runner", "manual"),
                "execution_mode_label": ebadge["execution_mode_label"],
                "quiz_count": len((r.lesson_g_assessment or {}).get("mcqs") or []),
                "status": pr.status if pr else "not_started",
                "quiz_score": pr.quiz_score if pr else None,
                "quiz_attempts": pr.quiz_attempts if pr else 0,
                "lab_validated": bool(pr.lab_validated) if pr else False,
            })
        return out

    def _find_lesson(self, db: Session, slug_or_id: str) -> AcademyLesson | None:
        self.seed_academy_if_empty(db)
        return (
            db.query(AcademyLesson)
            .filter((AcademyLesson.slug == slug_or_id) | (AcademyLesson.id == slug_or_id))
            .first()
        )

    def get_lesson_detail(self, db: Session, slug_or_id: str) -> dict[str, Any] | None:
        row = self._find_lesson(db, slug_or_id)
        if not row:
            return None
        pr = db.query(AcademyLessonProgress).filter(AcademyLessonProgress.lesson_slug == row.slug).first()

        # Strip MCQ answer_index/explanation until learner actually submits!
        g_raw = dict(row.lesson_g_assessment or {})
        mcqs_public = [
            {"index": i, "question": q["question"], "options": q["options"]}
            for i, q in enumerate(g_raw.get("mcqs") or [])
        ]
        g_public = {**g_raw, "mcqs": mcqs_public}

        # Resolve real live CAIF source excerpts safely (never fabricate files!)
        src_excerpts = []
        for ref in (row.caif_source_refs or []):
            p = str(ref.get("path") or "")
            res = self.explore_caif_source(p) if p else {"ok": False}
            if res.get("ok"):
                excerpt = "\n".join((res.get("content") or "").splitlines()[:40])
                src_excerpts.append({
                    "path": p,
                    "why": ref.get("why", ""),
                    "line_count": res.get("line_count", 0),
                    "excerpt": excerpt,
                    "verified_exists": True,
                })
            else:
                src_excerpts.append({
                    "path": p,
                    "why": ref.get("why", ""),
                    "verified_exists": False,
                    "excerpt": "",
                })

        # Compute prev/next lesson navigation across all 24 modules
        all_nav = [
            {"slug": x.slug, "module_number": x.module_number, "lesson_number": x.lesson_number, "title": x.title}
            for x in db.query(AcademyLesson).order_by(AcademyLesson.module_number.asc(), AcademyLesson.lesson_number.asc()).all()
        ]
        cur_i = next((i for i, x in enumerate(all_nav) if x["slug"] == row.slug), -1)
        prev_l = all_nav[cur_i - 1] if cur_i > 0 else None
        next_l = all_nav[cur_i + 1] if (0 <= cur_i < len(all_nav) - 1) else None

        from app.services.engine_capability_registry import classify_lab_execution
        c_sec = row.lesson_c_handson or {}
        exec_badge = classify_lab_execution(c_sec.get("lab_runner", "manual"), c_sec.get("sim_type", ""), row.module_number)
        return {
            "id": row.id,
            "slug": row.slug,
            "module_number": row.module_number,
            "lesson_number": row.lesson_number,
            "title": row.title,
            "difficulty": row.difficulty,
            "estimated_minutes": row.estimated_minutes,
            "execution_badge": exec_badge,
            "lesson_a_foundation": row.lesson_a_foundation,
            "lesson_b_internal": row.lesson_b_internal,
            "lesson_c_handson": row.lesson_c_handson,
            "lesson_d_enterprise": row.lesson_d_enterprise,
            "lesson_e_troubleshooting": row.lesson_e_troubleshooting,
            "lesson_f_architect": row.lesson_f_architect,
            "lesson_g_assessment": g_public,
            "caif_source_excerpts": src_excerpts,
            "references": row.references,
            "content_version": row.content_version,
            "verified_date": row.verified_date,
            "progress": {
                "status": pr.status if pr else "not_started",
                "quiz_score": pr.quiz_score if pr else None,
                "quiz_attempts": pr.quiz_attempts if pr else 0,
                "lab_validated": bool(pr.lab_validated) if pr else False,
                "notes": pr.notes if pr else "",
            },
            "prev_lesson": prev_l,
            "next_lesson": next_l,
        }

    def mark_lesson_opened(self, db: Session, slug_or_id: str) -> dict[str, Any]:
        """Opening a lesson transitions ONLY `not_started` -> `in_progress` (never `completed`)."""
        row = self._find_lesson(db, slug_or_id)
        if not row:
            return {"ok": False, "error": "Lesson not found"}
        pr = db.query(AcademyLessonProgress).filter(AcademyLessonProgress.lesson_slug == row.slug).first()
        if not pr:
            pr = AcademyLessonProgress(lesson_slug=row.slug, module_number=row.module_number, status="in_progress")
            db.add(pr)
            db.commit()
            db.refresh(pr)
        elif pr.status == "not_started":
            pr.status = "in_progress"
            db.commit()
        return {"ok": True, "slug": row.slug, "status": pr.status}

    def mark_lab_validated(self, db: Session, slug_or_id: str) -> dict[str, Any]:
        row = self._find_lesson(db, slug_or_id)
        if not row:
            return {"ok": False, "error": "Lesson not found"}
        pr = db.query(AcademyLessonProgress).filter(AcademyLessonProgress.lesson_slug == row.slug).first()
        if not pr:
            pr = AcademyLessonProgress(lesson_slug=row.slug, module_number=row.module_number, status="in_progress", lab_validated=True)
            db.add(pr)
        else:
            pr.lab_validated = True
            if pr.status == "not_started":
                pr.status = "in_progress"
        db.commit()
        return {"ok": True, "slug": row.slug, "lab_validated": True, "status": pr.status}

    def submit_lesson_quiz(self, db: Session, slug_or_id: str, answers: dict[str, int]) -> dict[str, Any]:
        """Validate MCQ quiz answers server-side and persist progression across restarts."""
        row = self._find_lesson(db, slug_or_id)
        if not row:
            return {"ok": False, "error": "Lesson not found"}
        mcqs = (row.lesson_g_assessment or {}).get("mcqs") or []
        if not mcqs:
            return {"ok": False, "error": "No MCQs configured for this lesson."}
        correct = 0
        details = []
        for idx, q in enumerate(mcqs):
            raw_ans = answers.get(str(idx)) if str(idx) in answers else answers.get(idx)
            chosen = int(raw_ans) if raw_ans is not None else -1
            expected = int(q["answer_index"])
            is_ok = (chosen == expected)
            if is_ok:
                correct += 1
            details.append({
                "index": idx,
                "chosen_index": chosen,
                "correct_index": expected,
                "is_correct": is_ok,
                "explanation": q.get("explanation", ""),
            })
        score = round((correct / len(mcqs)) * 100.0, 1)
        passed = score >= 70.0
        pr = db.query(AcademyLessonProgress).filter(AcademyLessonProgress.lesson_slug == row.slug).first()
        if not pr:
            pr = AcademyLessonProgress(lesson_slug=row.slug, module_number=row.module_number)
            db.add(pr)
        pr.quiz_attempts = (pr.quiz_attempts or 0) + 1
        pr.quiz_score = score
        pr.last_answers = {str(k): int(v) for k, v in answers.items()}
        pr.status = "assessment_passed" if passed else "revision_required"
        db.commit()
        return {
            "ok": True,
            "slug": row.slug,
            "score": score,
            "correct": correct,
            "total": len(mcqs),
            "passed": passed,
            "status": pr.status,
            "feedback": details,
        }

    def ask_lesson_tutor(
        self,
        db: Session,
        slug_or_id: str,
        question: str,
        level: str = "beginner",
    ) -> dict[str, Any]:
        """Lesson-grounded AI Tutor answering at beginner/intermediate/advanced/architect depth.

        Tries CAIF's free ProviderRegistry (Ollama / free cloud API) first; cleanly falls back
        to a structured lesson-grounded local synthesizer so tutoring works 100% offline at ₹0.
        """
        row = self._find_lesson(db, slug_or_id)
        if not row:
            return {"ok": False, "error": "Lesson not found"}
        q = (question or "").strip()
        if not q:
            return {"ok": False, "error": "Please enter a question for the AI Tutor."}
        lvl = (level or "beginner").lower()
        if lvl not in ("beginner", "intermediate", "advanced", "architect"):
            lvl = "beginner"

        a = row.lesson_a_foundation or {}
        b = row.lesson_b_internal or {}
        c = row.lesson_c_handson or {}
        d = row.lesson_d_enterprise or {}
        e = row.lesson_e_troubleshooting or {}
        f = row.lesson_f_architect or {}
        context_block = (
            f"Lesson: M{row.module_number}.{row.lesson_number} {row.title}\n"
            f"Level requested: {lvl}\n"
            f"Foundation: {a.get('simple_explanation', '')} | Analogy: {a.get('real_world_analogy', '')}\n"
            f"Technical Def: {a.get('technical_definition', '')}\n"
            f"Internal Working: {b.get('internal_execution', '')}\n"
            f"Enterprise: {d.get('production_architecture', '')} | Security: {d.get('security', '')} | Cost: {d.get('cost', '')}\n"
            f"Troubleshooting: {'; '.join(str(x.get('error', '')) + ' -> ' + str(x.get('root_cause', '')) for x in (e.get('common_failures') or [])[:3])}\n"
            f"Architect Selection: {f.get('technology_selection', '')} | Tradeoffs: {f.get('performance_tradeoffs', '')}\n"
            f"Note: Never invent Azure/cloud executions; clearly label simulations."
        )

        # Try free local/cloud LLM via existing ProviderRegistry (graceful offline fallback)
        try:
            from app.providers.registry import ProviderRegistry
            reg = ProviderRegistry()
            prompt = (
                f"You are CAIF's Enterprise Data Engineering & AI Architect Tutor.\n"
                f"Answer the learner's question STRICTLY grounded in this lesson at the '{lvl}' level.\n"
                f"Give a concrete hint/explanation first, connect code/internals where helpful, and state clearly if something is simulated.\n\n"
                f"{context_block}\n\nLearner Question: {q}"
            )
            llm_res = reg.generate_text(prompt, system="Concise, accurate technical mentor. Never fabricate capabilities or live cloud runs.", max_tokens=550, temperature=0.3)
            if llm_res and llm_res.get("ok") and len(str(llm_res.get("text") or "").strip()) >= 40:
                return {
                    "ok": True,
                    "mode": f"live_free_llm ({llm_res.get('provider', 'ollama')})",
                    "level": lvl,
                    "lesson_title": row.title,
                    "answer": str(llm_res["text"]).strip(),
                    "grounded_sections": ["A_Foundation", "B_Internal", "D_Enterprise", "E_Troubleshooting", "F_Architect"],
                }
        except Exception:
            pass

        # Deterministic, lesson-grounded offline tutor synthesizer (₹0, zero internet needed!)
        ql = q.lower()
        parts: list[str] = [f"**[{lvl.title()} Mentor — M{row.module_number}.{row.lesson_number}: {row.title}]**"]
        if any(tok in ql for tok in ("why", "analogy", "what", "basic", "explain", "mean")):
            parts.append(f"**Simple idea:** {a.get('simple_explanation', '')}")
            if a.get("real_world_analogy"):
                parts.append(f"**Analogy:** {a.get('real_world_analogy')}")
            if lvl != "beginner":
                parts.append(f"**Technical precision:** {a.get('technical_definition', '')}")
        elif any(tok in ql for tok in ("internal", "how", "work", "flow", "life", "behind")):
            parts.append(f"**Internal execution:** {b.get('internal_execution', '')}")
            parts.append(f"**Data flow:** {b.get('data_flow', '')}")
        elif any(tok in ql for tok in ("code", "line", "lab", "sql", "python", "run", "hint", "debug", "error", "fail")):
            if any(tok in ql for tok in ("error", "fail", "debug", "crash", "fix")):
                fails = e.get("common_failures") or []
                if fails:
                    f0 = fails[0]
                    parts.append(f"**Likely failure pattern:** {f0.get('error')} — *Root cause:* {f0.get('root_cause')} — *Investigation:* {f0.get('investigation')} — *Permanent fix:* {f0.get('prevention')}")
            lbl = (c.get("line_by_line") or [])[:3]
            if lbl:
                parts.append("**Hint on the key code lines:**\n" + "\n".join(f"- `{x['lines']}` → {x['explanation']}" for x in lbl))
            parts.append(f"**Expected validation:** {c.get('validation', '')}")
        elif lvl == "architect" or any(tok in ql for tok in ("trade", "alt", "cost", "scale", "design", "choose")):
            alts = f.get("alternatives") or []
            if alts:
                parts.append("**Key alternatives:**\n" + "\n".join(f"- **{x['option']}** — Pros: {x['pros']} | Cons: {x['cons']}" for x in alts))
            parts.append(f"**Selection rule:** {f.get('technology_selection', '')}")
            parts.append(f"**Capacity & trade-offs:** {f.get('capacity_planning', '')} {f.get('performance_tradeoffs', '')}")
            parts.append(f"**Enterprise cost & security:** {d.get('cost', '')} {d.get('security', '')}")
        else:
            if lvl == "beginner":
                parts.append(f"{a.get('simple_explanation', '')}\n\n**Analogy:** {a.get('real_world_analogy', '')}")
            elif lvl == "intermediate":
                parts.append(f"{a.get('technical_definition', '')}\n\n**How it executes:** {b.get('internal_execution', '')}")
            else:
                parts.append(f"**Production architecture:** {d.get('production_architecture', '')}\n\n**Performance & reliability:** {d.get('scalability', '')} {d.get('reliability', '')}")
            parts.append(f"**Try this next:** {c.get('objective', '')}")

        parts.append("\n*Source: Grounded directly in this verified CAIF Academy lesson (offline ₹0 tutor mode — zero paid APIs called).*")
        return {
            "ok": True,
            "mode": "offline_lesson_grounded_tutor",
            "level": lvl,
            "lesson_title": row.title,
            "answer": "\n\n".join(parts),
            "grounded_sections": ["A_Foundation", "B_Internal", "C_HandsOn", "D_Enterprise", "E_Troubleshooting", "F_Architect"],
        }

    # ------------------------------------------------------------------
    # PART 3, 4 & 6: INCIDENT LIFECYCLE, EVIDENCE LEVELS & VERSION HISTORY
    # ------------------------------------------------------------------

    INCIDENT_LIFECYCLE = (
        "detected",
        "investigating",
        "root_cause_identified",
        "fix_proposed",
        "fix_implemented",
        "tests_passed",
        "verified_resolved",
    )

    def create_draft_incident_from_experience(self, db: Session, experience_id: str) -> dict[str, Any]:
        """Turn an actual CAIF execution experience into a draft incident case study (state='detected')."""
        from datetime import datetime, timezone

        exp = db.query(EngineeringExperience).filter(EngineeringExperience.id == experience_id).first()
        if not exp:
            return {"ok": False, "error": "EngineeringExperience record not found."}
        inc_key = f"draft_exp_{exp.fingerprint[:24]}"
        existing = db.query(AcademyIncident).filter(AcademyIncident.incident_key == inc_key).first()
        if existing:
            return {"ok": True, "created": False, "incident_id": existing.id, "incident_key": existing.incident_key}

        # Map CAIF component cleanly to relevant curriculum modules
        txt_l = f"{exp.agent_or_component} {exp.title} {exp.symptoms}".lower()
        linked_mods = [22, 23]
        if any(k in txt_l for k in ("duration", "video", "blender", "render", "audio")):
            linked_mods = [17, 19, 22]
        elif any(k in txt_l for k in ("sql", "duckdb", "sqlite")):
            linked_mods = [2, 1]
        elif any(k in txt_l for k in ("provider", "429", "quota", "403", "api")):
            linked_mods = [3, 23]

        now_iso = datetime.now(timezone.utc).isoformat()
        row = AcademyIncident(
            incident_key=inc_key,
            domain="ops",
            title=f"[DRAFT] {exp.title}",
            severity="high" if exp.outcome == "failure" else "medium",
            source_type="actual_caif_execution",
            confidence=exp.confidence or "confirmed",
            details={
                "lifecycle_state": "detected",
                "evidence_level": "actual_caif_incident",
                "linked_modules": linked_mods,
                "regression_test_path": "",
                "what_happened": exp.symptoms,
                "why": "Draft created automatically from CAIF execution evidence — pending investigation.",
                "root_cause": exp.root_cause or "Under investigation (do not assume fixed).",
                "evidence": exp.evidence,
                "level1_immediate": "Pause affected job / inspect logs safely without deleting source data.",
                "level2_engineering": exp.resolution or "Investigate code refs and add regression test.",
                "level3_architect": exp.lessons or "Add invariant gate, circuit breaker, or alert.",
                "version_history": [
                    {"version": 1, "state": "detected", "actor": "caif_production_intel_agent", "note": f"Auto-drafted from experience {exp.id[:8]}", "at": now_iso}
                ],
            },
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return {"ok": True, "created": True, "incident_id": row.id, "incident_key": row.incident_key, "lifecycle_state": "detected"}

    def transition_incident_lifecycle(
        self,
        db: Session,
        incident_id: str,
        next_state: str,
        actor: str = "owner",
        note: str = "",
        regression_test_path: str = "",
        approved: bool = False,
    ) -> dict[str, Any]:
        """Enforce auditable 7-state incident lifecycle. NEVER marks verified_resolved without test + approval!"""
        from datetime import datetime, timezone

        ns = (next_state or "").strip().lower()
        if ns not in self.INCIDENT_LIFECYCLE:
            return {"ok": False, "error": f"Invalid state '{ns}'. Must be one of {list(self.INCIDENT_LIFECYCLE)}."}
        row = db.query(AcademyIncident).filter((AcademyIncident.id == incident_id) | (AcademyIncident.incident_key == incident_id)).first()
        if not row:
            return {"ok": False, "error": "Incident not found."}

        det = dict(row.details or {})
        cur_state = str(det.get("lifecycle_state") or "detected")
        reg_path = (regression_test_path or det.get("regression_test_path") or "").strip()

        if ns == "verified_resolved":
            if cur_state != "tests_passed":
                return {"ok": False, "error": f"Cannot mark 'verified_resolved' directly from '{cur_state}'. Must pass through 'tests_passed' first."}
            if not reg_path:
                return {"ok": False, "error": "Cannot mark 'verified_resolved' without linking a real regression test path."}
            if not (self.cfg.repo_root / reg_path).is_file():
                return {"ok": False, "error": f"Linked regression test file does not exist: {reg_path}"}
            if not approved:
                return {"ok": False, "error": "Explicit approval (`approved=true`) is required to mark an incident verified_resolved."}

        if ns == "tests_passed" and not reg_path:
            return {"ok": False, "error": "Provide a real `regression_test_path` before marking 'tests_passed'."}

        hist = list(det.get("version_history") or [])
        now_iso = datetime.now(timezone.utc).isoformat()
        hist.append({"version": len(hist) + 1, "from_state": cur_state, "state": ns, "actor": actor, "note": note[:500], "at": now_iso})
        det["lifecycle_state"] = ns
        if reg_path:
            det["regression_test_path"] = reg_path
        det["version_history"] = hist
        row.details = det
        # Force SQLAlchemy JSON mutation tracking
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(row, "details")
        db.commit()
        return {"ok": True, "incident_id": row.id, "lifecycle_state": ns, "version": len(hist), "regression_test_path": reg_path}

    # ------------------------------------------------------------------
    # PART 5: STUDY TIME TRACKING & 2-HOUR GUIDED LEARNING SESSION
    # ------------------------------------------------------------------

    def log_lesson_time(self, db: Session, slug_or_id: str, minutes: int) -> dict[str, Any]:
        """Persist actual study minutes spent inside `AcademyLessonProgress.last_answers['_time_spent_min']` (safe zero-migration)."""
        from sqlalchemy.orm.attributes import flag_modified

        row = self._find_lesson(db, slug_or_id)
        if not row:
            return {"ok": False, "error": "Lesson not found."}
        add_min = max(1, min(240, int(minutes or 1)))
        pr = db.query(AcademyLessonProgress).filter(AcademyLessonProgress.lesson_slug == row.slug).first()
        if not pr:
            pr = AcademyLessonProgress(lesson_slug=row.slug, module_number=row.module_number, status="in_progress", last_answers={})
            db.add(pr)
        meta = dict(pr.last_answers or {})
        meta["_time_spent_min"] = int(meta.get("_time_spent_min") or 0) + add_min
        pr.last_answers = meta
        flag_modified(pr, "last_answers")
        db.commit()
        return {"ok": True, "slug": row.slug, "time_spent_minutes": meta["_time_spent_min"]}

    def get_guided_session(self, db: Session, minutes: int = 120) -> dict[str, Any]:
        """Build a concrete 2-hour guided study session selecting next uncompleted/revision-required lesson."""
        self.seed_academy_if_empty(db)
        from app.services.engine_capability_registry import classify_lab_execution

        all_lessons = (
            db.query(AcademyLesson)
            .order_by(AcademyLesson.module_number.asc(), AcademyLesson.lesson_number.asc())
            .all()
        )
        pmap = {p.lesson_slug: p for p in db.query(AcademyLessonProgress).all()}
        # Prioritize revision_required -> in_progress -> not_started
        target = (
            next((l for l in all_lessons if pmap.get(l.slug) and pmap[l.slug].status == "revision_required"), None)
            or next((l for l in all_lessons if pmap.get(l.slug) and pmap[l.slug].status == "in_progress"), None)
            or next((l for l in all_lessons if not pmap.get(l.slug) or pmap[l.slug].status == "not_started"), None)
            or (all_lessons[0] if all_lessons else None)
        )
        if not target:
            return {"ok": False, "error": "No lessons seeded yet."}
        idx = next(i for i, l in enumerate(all_lessons) if l.slug == target.slug)
        next_rec = all_lessons[idx + 1] if idx + 1 < len(all_lessons) else None
        c_sec = target.lesson_c_handson or {}
        ebadge = classify_lab_execution(c_sec.get("lab_runner", "manual"), c_sec.get("sim_type", ""), target.module_number)
        total_study = sum(int((p.last_answers or {}).get("_time_spent_min") or 0) for p in pmap.values())
        scale = float(minutes) / 120.0
        blocks = [
            {"window": f"0–{round(20*scale)}m", "phase": "Teach — Foundation & Internals", "tab": "A & B", "goal": f"Read beginner analogy, technical definition, architecture diagram, and internal execution for '{target.title}'."},
            {"window": f"{round(20*scale)}–{round(55*scale)}m", "phase": f"Practise — Hands-On Lab ({ebadge['execution_mode_label']})", "tab": "C", "goal": c_sec.get("objective", "Complete hands-on lab exercise and verify expected output.")},
            {"window": f"{round(55*scale)}–{round(75*scale)}m", "phase": "Troubleshoot — Production Failures", "tab": "E", "goal": "Walk through common production failures, root causes, and permanent prevention."},
            {"window": f"{round(75*scale)}–{round(95*scale)}m", "phase": "Architect Thinking — Trade-offs & CAIF Source", "tab": "F & CAIF Source", "goal": "Compare alternatives, check cost/security trade-offs, and read verified CAIF source lines."},
            {"window": f"{round(95*scale)}–{round(115*scale)}m", "phase": "Assess — Quiz & Senior Interview Prep", "tab": "G", "goal": "Pass server-validated knowledge check (>= 70%) and practice detailed interview answers."},
            {"window": f"{round(115*scale)}–{minutes}m", "phase": "Revise & Next Topic", "tab": "AI Tutor", "goal": f"Ask AI Tutor about weakest concept, log study time, and queue '{next_rec.title if next_rec else 'Design Challenges'}'."},
        ]
        return {
            "ok": True,
            "session_minutes": minutes,
            "selected_lesson": {
                "slug": target.slug,
                "module_number": target.module_number,
                "lesson_number": target.lesson_number,
                "title": target.title,
                "status": pmap[target.slug].status if target.slug in pmap else "not_started",
                "execution_mode_label": ebadge["execution_mode_label"],
            },
            "next_recommended": (
                {"slug": next_rec.slug, "module_number": next_rec.module_number, "title": next_rec.title}
                if next_rec else None
            ),
            "total_time_logged_minutes": total_study,
            "lessons_passed": sum(1 for p in pmap.values() if p.status == "assessment_passed"),
            "lessons_total": len(all_lessons),
            "blocks": blocks,
        }

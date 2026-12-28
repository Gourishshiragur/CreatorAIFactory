"""Deep Lessons A–G for Data Engineering Modules 1–4."""

from __future__ import annotations

from .schema import build_lesson

LESSONS_DE_1_4: list[dict] = [
    # ------------------------------------------------------------------
    # MODULE 1: DATA ENGINEERING FUNDAMENTALS
    # ------------------------------------------------------------------
    build_lesson(
        module_number=1, lesson_number=1,
        slug="m01-l01-data-lifecycle-oltp-olap",
        title="Data Lifecycle, OLTP vs OLAP & ETL vs ELT",
        difficulty="foundation", estimated_minutes=40,
        a_simple=(
            "Every time someone buys an item online, taps a card, or logs into an app, a tiny piece of data is created. "
            "Data Engineering is the craft of moving, cleaning, storing, and serving that raw operational data reliably "
            "so analysts, dashboards, and AI models can trust it without slowing down the live customer-facing app."
        ),
        a_definition=(
            "The Data Engineering Lifecycle comprises five sequential stages: Generation → Ingestion → Storage → Transformation → Serving, "
            "underpinned by Security, Data Management, DataOps, Architecture, and Orchestration. "
            "OLTP (Online Transaction Processing) databases optimize for high-concurrency, single-row reads/writes; "
            "OLAP (Online Analytical Processing) systems optimize for scanning and aggregating millions of rows across few columns."
        ),
        a_why=(
            "If an analyst runs a heavy 10-year revenue query directly on the live checkout database (OLTP), locks and memory pressure "
            "freeze customer payments. Separating transactional storage from analytical processing keeps apps fast while enabling deep reporting. "
            "ETL transforms data before storing it (crucial when storage was expensive); ELT lands raw data first and transforms inside "
            "cheap, scalable cloud engines so you never lose raw evidence when business rules change."
        ),
        a_analogy=(
            "Think of a busy restaurant: OLTP is the waiter's notepad taking fast individual table orders (row-by-row inserts/updates). "
            "OLAP is the monthly accounting ledger where the owner adds up total pasta sold across 30 days (columnar scan/aggregation). "
            "Trying to run the owner's monthly audit inside the kitchen during dinner rush stops customers from getting food."
        ),
        a_where_used=[
            "E-commerce order-to-analytics pipelines (checkout DB → lakehouse → revenue dashboard)",
            "Banking fraud and regulatory reporting (core banking ledger → Bronze/Silver/Gold)",
            "CAIF itself: SQLite WAL records jobs/assets (OLTP), while DuckDB executes analytical SQL labs (OLAP)",
        ],
        a_prerequisites=["Basic familiarity with tables (rows/columns) and simple SQL SELECT queries."],
        b_architecture=(
            "Operational apps write normalized rows to OLTP (e.g., PostgreSQL, SQL Server, SQLite). An ingestion connector extracts "
            "changes in batches or streams and lands them immutably into Raw/Bronze storage. An analytical engine (DuckDB, Spark, Snowflake) "
            "runs ELT SQL/Python transformations into curated Silver (cleaned, joined, typed) and Gold (aggregated, business-ready) tables "
            "served to BI tools, APIs, and ML features."
        ),
        b_components=[
            "Source Systems (OLTP DBs, SaaS REST APIs, IoT/Kafka events, flat files)",
            "Ingestion Layer (Extract + Load with retries, pagination, watermarks)",
            "Analytical Storage (Row-oriented vs Columnar Parquet/Delta)",
            "Transformation Engine (dbt/SQL, PySpark, Python)",
            "Serving Layer (BI dashboards, reverse ETL, feature stores, RAG indexes)",
        ],
        b_internal_execution=(
            "Why are OLTP and OLAP stored differently on disk? OLTP stores data row-by-row (`[id=1, name='Aarav', amt=1200] [id=2, ...]`), "
            "so inserting or fetching one customer's order reads a single disk page. OLAP stores data column-by-column "
            "(`[amt: 1200, 4500, 800, ...]`), so `SUM(amt)` skips `name` and `address` completely and compresses repeating values tightly "
            "(dictionary/run-length encoding), cutting I/O by 10x–50x."
        ),
        b_data_flow="App Writes → OLTP (Row Store) → Extract/CDC → Raw Landing (Immutable) → Transform (ELT) → Columnar OLAP → BI / ML / AI.",
        b_lifecycle=[
            "1. Generation: Source app commits a business event with a timestamp and primary key.",
            "2. Ingestion: Pipeline pulls only new/changed records using an incremental watermark or CDC log.",
            "3. Storage: Raw payload saved safely with ingestion timestamp (`_ingested_at`) so history is replayable.",
            "4. Transformation: Deduplicate, cast types, handle NULLs, enforce contracts, compute business KPIs.",
            "5. Serving: Expose governed views/marts with documented SLAs and row-count reconciliation.",
        ],
        b_diagram=(
            "[Checkout App] --> [OLTP DB (Row Store)]\n"
            "                        |\n"
            "               Extract / Load (ELT)\n"
            "                        v\n"
            "[Raw Landing / Bronze] --> [SQL/Spark Transform] --> [OLAP Gold (Columnar)]\n"
            "                                                            |\n"
            "                                                [BI Dashboards / ML / AI]"
        ),
        c_objective="Simulate OLTP-to-OLAP ELT transformation in DuckDB SQL: keep raw orders untouched, deduplicate, and serve a clean revenue summary.",
        c_scenario="The preloaded `orders` table contains raw PAID/FAILED orders plus a NULL `customer_id`. Produce a serving-layer revenue summary without mutating raw data.",
        c_input_data="Preloaded DuckDB tables: `customers(customer_id, name, segment, city, is_current, valid_from)` and `orders(order_id, customer_id, amount, status, created_at)`.",
        c_steps=[
            "Inspect raw orders including NULL keys and FAILED statuses.",
            "Build a Silver CTE cleaning `NULL` customer IDs to `'UNKNOWN'` and filtering `status = 'PAID'`.",
            "Build a Gold aggregation computing order count and net revenue per customer segment.",
            "Verify total paid revenue reconciles against the raw table.",
        ],
        c_language="sql", c_lab_runner="sql",
        c_starter_code="SELECT status, COUNT(*) AS cnt, SUM(amount) AS amt FROM orders GROUP BY 1",
        c_code=(
            "WITH silver_orders AS (\n"
            "  SELECT order_id,\n"
            "         COALESCE(customer_id, 'UNKNOWN') AS customer_id,\n"
            "         amount,\n"
            "         created_at\n"
            "  FROM orders\n"
            "  WHERE status = 'PAID'\n"
            "),\n"
            "gold_segment AS (\n"
            "  SELECT COALESCE(c.segment, 'Unassigned') AS segment,\n"
            "         COUNT(s.order_id) AS paid_orders,\n"
            "         ROUND(SUM(s.amount), 2) AS net_revenue\n"
            "  FROM silver_orders s\n"
            "  LEFT JOIN customers c ON s.customer_id = c.customer_id AND c.is_current = true\n"
            "  GROUP BY 1\n"
            ")\n"
            "SELECT * FROM gold_segment ORDER BY net_revenue DESC"
        ),
        c_line_by_line=[
            ("WITH silver_orders AS (...)", "Common Table Expression (CTE) separates cleaning logic from raw source storage (ELT pattern)."),
            ("COALESCE(customer_id, 'UNKNOWN')", "Prevents silent row loss during INNER JOINs by normalizing NULL keys explicitly."),
            ("WHERE status = 'PAID'", "Excludes failed checkout attempts from recognized revenue."),
            ("LEFT JOIN customers c ... AND c.is_current = true", "Joins only active SCD2 dimension rows so revenue is never double-counted across historical rows!"),
            ("ROUND(SUM(s.amount), 2)", "Computes Gold KPI with deterministic decimal precision."),
        ],
        c_expected_output="4 rows ordered by net_revenue descending: SMB (9800.0), Premier (7600.0), Retail (1200.0), Unassigned (670.0 — combining NULL + GUEST).",
        c_validation="Sum of `net_revenue` across all Gold rows must equal `SELECT SUM(amount) FROM orders WHERE status = 'PAID'` (19270.0).",
        c_solution_explanation="By keeping `orders` raw and joining with `c.is_current = true`, we prevent double-counting `C002` (who has 2 historical rows in `customers`) while exposing `Unassigned` revenue clearly instead of dropping it.",
        d_scenarios=[
            "Fintech ledger separating sub-50ms UPI payment writes from nightly RBI compliance reporting.",
            "Retail chain combining POS SQL Server stores, Shopify APIs, and warehouse scans into daily margin KPIs.",
        ],
        d_prod_arch="OLTP DBs → CDC/Debezium or ADF → ADLS Gen2 Raw (Parquet/Delta) → Databricks/dbt ELT → Gold Serving Warehouse → Power BI / ML.",
        d_scalability="Decoupled storage and compute lets OLAP auto-scale horizontally for peak month-end close without resizing OLTP.",
        d_reliability="Immutable raw landing allows full downstream recomputation if a transformation bug is discovered months later.",
        d_security="Apply least-privilege read replicas for extraction; mask PII (email, phone, PAN) before promoting Bronze → Silver.",
        d_governance="Document column ownership, SLAs, and lineage from source table through Gold dashboard metric.",
        d_monitoring="Track freshness lag (`now - max(event_time)`), row-count reconciliation delta, and schema drift alerts.",
        d_cost="ELT saves engineering time and lets you use cheap object storage (~$0.02/GB/month) while shutting down compute when idle.",
        e_failures=[
            {"error": "OLTP DB CPU 100% / checkout timeouts", "symptom": "Customer writes stall during morning reports.", "root_cause": "BI tool queried primary OLTP directly.", "investigation": "Check active DB sessions & blocking locks.", "recovery": "Cancel analytical query; route BI to read replica or OLAP.", "prevention": "Enforce architectural separation & read-only credentials."},
            {"error": "Double-counted revenue after JOIN", "symptom": "Gold total > raw paid total.", "root_cause": "Joined fact table against un-filtered SCD2 dimension history.", "investigation": "Compare `COUNT(*)` before and after join.", "recovery": "Add `AND is_current = true` or point-in-time range join.", "prevention": "Automated reconciliation test comparing Gold sum vs Silver sum."},
            {"error": "Lost historical raw fields after ETL bug", "symptom": "Cannot recompute corrected metric.", "root_cause": "Legacy ETL dropped columns before landing.", "investigation": "Inspect landing zone retention.", "recovery": "Backfill from source DB backups if retained.", "prevention": "Always adopt ELT with immutable raw landing."},
        ],
        f_alternatives=[
            {"option": "ETL (Transform before Load)", "pros": "Less raw storage; PII stripped before entering warehouse.", "cons": "Brittle; business-rule changes force source re-extraction."},
            {"option": "ELT (Load Raw then Transform)", "pros": "Replayable raw history; leverages scalable SQL/Spark compute.", "cons": "Must strictly govern PII inside raw/Bronze zone."},
        ],
        f_tech_selection="Use OLTP (Postgres/Azure SQL/SQLite) for operational transactions; OLAP/Lakehouse (DuckDB locally, Databricks/Snowflake/BigQuery in enterprise) for analytics.",
        f_capacity="Estimate daily raw GB × 365 × retention years × compression ratio (~0.25x for Parquet). Plan compute concurrency for peak BI refresh windows.",
        f_perf_tradeoffs="Normalizing (3NF) speeds OLTP writes and saves space; denormalizing (Star Schema) speeds OLAP reads by eliminating expensive joins.",
        f_adr_note="See CAIF ADR-001: SQLite WAL serves CAIF's operational OLTP state, while DuckDB handles analytical Academy SQL labs cleanly at ₹0.",
        g_mcqs=[
            {"question": "Why should you NOT run heavy 10-year aggregation queries against a live OLTP checkout database?", "options": ["SQL cannot run SUM on OLTP", "Locks, CPU, and disk I/O contention slow down or freeze customer transactions", "OLTP deletes rows after 24 hours", "OLTP only supports JSON"], "answer_index": 1, "explanation": "OLTP is tuned for fast concurrent single-row operations; heavy analytical scans consume buffer pool, CPU, and locks."},
            {"question": "What is the biggest operational advantage of ELT over traditional ETL?", "options": ["It eliminates the need for data quality", "Raw data stays immutably landed so logic bugs can be replayed without re-extracting sources", "It removes all storage costs", "It requires no SQL knowledge"], "answer_index": 1, "explanation": "Keeping raw data immutable allows safe recomputation whenever transformation rules or KPI definitions evolve."},
            {"question": "In the hands-on SQL query, why did we filter `c.is_current = true` inside the LEFT JOIN?", "options": ["To speed up DuckDB syntax parsing", "To prevent duplicate rows and double-counted revenue from SCD2 history", "Because LEFT JOIN requires a boolean", "To drop NULL customers"], "answer_index": 1, "explanation": "Customer C002 has two rows in `customers` (Standard old + Premier current); omitting `is_current = true` duplicates C002's orders."},
        ],
        g_coding_task="Modify the lab SQL to also compute `failed_orders` and `failed_amount` per customer segment alongside paid revenue.",
        g_debugging_challenge="A teammate replaced `LEFT JOIN` with `INNER JOIN` and removed `COALESCE(customer_id, 'UNKNOWN')`. Explain which rows vanish silently and why reconciliation catches it.",
        g_scenario_question="Your startup has 15 GB of Postgres data and 3 analysts. Should you buy a multi-cluster Spark platform today? Defend your answer.",
        g_interviews=[
            {"q": "Explain OLTP vs OLAP in terms of disk storage and workload.", "a": "OLTP uses row-oriented storage optimized for high-concurrency ACID point reads/writes (3NF). OLAP uses columnar storage (Parquet/Delta) optimized for large sequential scans, compression, and vectorized aggregations (Star Schema)."},
            {"q": "When would you still prefer ETL over ELT?", "a": "When strict regulatory rules forbid landing raw PII/PHI into an analytical lake at all (e.g., tokenize/hash in transit), or when edge IoT bandwidth requires pre-aggregating sensor noise before upload."},
        ],
        g_design_challenge="Sketch the full 5-stage Data Lifecycle for a food-delivery app processing 2M orders/day, naming exact OLTP, landing, transform, serving, and reconciliation components.",
        caif_source_refs=[
            {"path": "backend/app/database/session.py", "why": "Real OLTP SQLite WAL configuration keeping concurrent reads smooth."},
            {"path": "backend/app/services/academy_service.py", "why": "Real OLAP DuckDB in-memory analytical SQL runner inside CAIF."},
        ],
        references=[
            {"title": "Azure Data Architecture Guide", "url": "https://learn.microsoft.com/azure/architecture/data-guide/", "version": "current", "verified": "2026-12-28"},
            {"title": "DuckDB SQL Introduction", "url": "https://duckdb.org/docs/sql/introduction", "version": "2.0.1", "verified": "2026-12-28"},
        ],
    ),

    build_lesson(
        module_number=1, lesson_number=2,
        slug="m01-l02-batch-streaming-lakehouse",
        title="Batch vs Streaming & Lakes vs Warehouses vs Lakehouses",
        difficulty="foundation", estimated_minutes=35,
        a_simple=(
            "Not every business needs data in 100 milliseconds. Batch processing moves groups of records on a schedule (hourly/nightly). "
            "Streaming processes every event as it arrives. Meanwhile, data storage evolved from rigid Warehouses (structured SQL only), "
            "to chaotic Data Lakes (cheap files, weak reliability), to Lakehouses (cheap files + database ACID reliability)."
        ),
        a_definition=(
            "Batch processes bounded datasets at scheduled intervals optimizing throughput and cost. Streaming processes unbounded event flows "
            "continuously optimizing latency. A Data Warehouse stores curated structured tables with ACID; a Data Lake stores raw multi-format "
            "files on object storage; a Lakehouse adds a metadata/transaction layer (Delta Lake, Apache Iceberg, Hudi) directly atop lake storage."
        ),
        a_why=(
            "Early Data Lakes became 'data swamps' because two writers updating Parquet files left half-written garbage with no ACID rollback "
            "or schema enforcement. Lakehouses unify the low cost and AI/unstructured support of lakes with the ACID safety and SQL speed of warehouses."
        ),
        a_analogy=(
            "Batch is a delivery truck leaving once every night packed full of parcels (high efficiency, delayed arrival). "
            "Streaming is a motorcycle courier dispatching each parcel immediately (low latency, higher cost per parcel). "
            "A Data Warehouse is a neat bank vault; a Data Lake is an unlabeled warehouse floor; a Lakehouse puts an automated barcode inventory log on the cheap warehouse floor."
        ),
        a_where_used=[
            "Batch: nightly payroll, monthly financial close, daily BI KPIs",
            "Streaming: credit-card fraud detection, live cab tracking, clickstream alerts",
            "Lakehouse: unified BI + ML + GenAI feature stores on ADLS Gen2 / S3 with Delta/Iceberg",
        ],
        a_prerequisites=["Module 1 Lesson 1 (OLTP vs OLAP, ELT)."],
        b_architecture=(
            "A Lakehouse keeps data in open Parquet files on cheap cloud object storage (`s3://` or `abfss://`). "
            "Above those files sits a JSON/Parquet transaction log (`_delta_log` for Delta, `metadata/` for Iceberg) recording exactly which files "
            "belong to table version N. SQL engines, Spark, DuckDB, and Python ML libraries all read the exact same single source of truth."
        ),
        b_components=[
            "Object Storage (ADLS Gen2 / S3 / GCS — durable, cheap, decoupled)",
            "Open File Format (Parquet/ORC — columnar, compressed)",
            "Open Table Format (Delta Lake / Iceberg — ACID, Time Travel, Schema Enforcement)",
            "Catalog / Governance (Unity Catalog, Hive Metastore, Polaris)",
            "Compute Engines (Batch Spark/SQL, Streaming Flink/Structured Streaming, DuckDB)",
        ],
        b_internal_execution=(
            "When a reader queries a Delta Lakehouse table, it first reads the latest transaction log commit JSON to collect the exact list of valid "
            "Parquet files (ignoring uncommitted or deleted files). Thus readers never see half-written batch files — snapshot isolation guarantees "
            "consistent reads even during concurrent writes."
        ),
        b_data_flow="Events → [Kafka/Event Hubs (Streaming)] OR [Scheduled Extract (Batch)] → Parquet Files + Transaction Log (Lakehouse) → BI + ML + AI.",
        b_lifecycle=[
            "1. Decide latency SLA (seconds → streaming, minutes → micro-batch, hours → batch).",
            "2. Land files into object storage wrapped by an open table format.",
            "3. Enforce schema on write in Silver/Gold while keeping Bronze flexible.",
            "4. Run periodic compaction (`OPTIMIZE`) to cure small-file explosion.",
            "5. Serve both SQL BI and Python ML without duplicating data.",
        ],
        b_diagram=(
            "Batch (Hourly/Nightly) ---\\\n"
            "                           +--> [Open Object Storage: Parquet]\n"
            "Stream (Sub-second)    ---/         + [_delta_log ACID Layer]\n"
            "                                              |\n"
            "                           [BI SQL]  [PySpark ML]  [RAG / GenAI]"
        ),
        c_objective="Inspect how a Delta transaction log provides ACID snapshots and Time Travel using the local DuckDB-backed Delta simulator.",
        c_scenario="Customer C002 upgrades from Standard to Premier and C003 joins. Compare Table Version 0 vs Version 1.",
        c_input_data="Local simulator `delta_scd2_merge` representing `_delta_log` commits v0 and v1.",
        c_steps=[
            "Click 'Run in Simulator' or execute SQL querying `customers` history.",
            "Inspect Version 0 rows (before update) vs Version 1 rows (after SCD2 MERGE).",
            "Explain why old files are NOT overwritten in place on object storage.",
        ],
        c_language="python", c_lab_runner="simulation", c_sim_type="delta_scd2_merge",
        c_starter_code="# Use the Simulation Runner button below to execute `delta_scd2_merge`!",
        c_code=(
            "# Conceptual representation of Lakehouse snapshot versioning:\n"
            "version_0_files = ['part-000.parquet']  # C001 Retail, C002 Standard\n"
            "version_1_files = ['part-000.parquet', 'part-001.parquet']  # + C002 Premier, C003 SMB\n"
            "# Atomic commit writes 000001.json listing active files & stats.\n"
            "# Readers pinned to v0 keep seeing C002='Standard' with zero locks!"
        ),
        c_line_by_line=[
            ("version_0_files = [...]", "Object storage files are immutable; updates write NEW Parquet files instead of mutating bytes in place."),
            ("version_1_files = [...]", "Commit v1 references surviving files plus newly written delta files."),
            ("000001.json", "Transaction log entry commits atomically via rename/put-if-absent — either all changes appear or none do."),
        ],
        c_expected_output="JSON showing `delta_log_versions` with Version 0 (2 rows, C002=Standard) and Version 1 (4 rows, C002=Standard inactive + C002=Premier active + C003=SMB).",
        c_validation="Verify `mode` contains `SIMULATION` and Version 1 preserves historical row C002=`Standard` (`is_current=False`).",
        c_solution_explanation="Because object storage is immutable, the metadata log atomically swaps which files form the current snapshot. That gives Warehouses' ACID safety at Data Lake prices.",
        d_scenarios=[
            "Uber/Swiggy style hybrid: streaming computes real-time ETA while hourly batch reconciles driver payouts.",
            "Bank lakehouse storing PDFs/call transcripts in lake volumes alongside Delta financial tables for BI + RAG.",
        ],
        d_prod_arch="Unified Lakehouse (Medallion on ADLS Gen2 + Delta Lake + Unity Catalog) fed by ADF (batch) and Event Hubs (streaming).",
        d_scalability="Object storage scales practically infinitely; compute clusters spin up independently per team/SLA.",
        d_reliability="ACID commits + checkpointed streaming offsets survive sudden worker crashes cleanly.",
        d_security="Storage-level encryption + Unity Catalog table/row/column permissions across both SQL and Python.",
        d_governance="One catalog replaces separate warehouse, lake, and ML dataset permission silos.",
        d_monitoring="Monitor streaming consumer lag, batch SLA freshness, and small-file count per partition.",
        d_cost="Running streaming 24/7 for a dashboard checked once each morning wastes 10x compute cost vs scheduled batch.",
        e_failures=[
            {"error": "Small file explosion (50,000 tiny 2 KB Parquet files)", "symptom": "Queries slow from 2s to 4m.", "root_cause": "Streaming wrote micro-batches every 2 seconds without compaction.", "investigation": "Check file count & average file size in folder.", "recovery": "Run `OPTIMIZE table_name` to compact into 128 MB–1 GB files.", "prevention": "Schedule auto-compaction & pick realistic trigger interval."},
            {"error": "Over-engineered real-time streaming", "symptom": "Cloud bill exploded with zero business benefit.", "root_cause": "Chose 24/7 Kafka+Flink for a daily executive PDF report.", "investigation": "Compare true business SLA vs compute uptime.", "recovery": "Switch to scheduled micro-batch (`Trigger.AvailableNow`).", "prevention": "Always ask: 'What decision changes if this data arrives 1 hour later?'"},
        ],
        f_alternatives=[
            {"option": "Pure Cloud Warehouse", "pros": "Simplest SQL ops, fast BI.", "cons": "Weak unstructured/ML support, proprietary lock-in, higher storage+compute cost."},
            {"option": "Raw Data Lake only", "pros": "Cheapest storage, any format.", "cons": "No ACID, broken partial writes, 'data swamp' governance nightmare."},
            {"option": "Lakehouse (Delta / Iceberg)", "pros": "Open format, ACID, BI + ML + AI on one copy.", "cons": "Needs compaction/vacuum maintenance and governance discipline."},
        ],
        f_tech_selection="Default to batch unless a concrete action requires < 5 min latency. Default to Lakehouse when you need SQL + ML/Python + semi/unstructured data together.",
        f_capacity="Target 128 MB–512 MB Parquet files for Spark/Databricks balance between parallelism and metadata overhead.",
        f_perf_tradeoffs="Streaming lowers latency at higher ops complexity & continuous cost; batch maximizes throughput efficiency.",
        f_adr_note="In CAIF, batch background jobs persist in SQLite (`production_jobs`) while UI status refreshes interactively — picking the simplest latency tier that fits.",
        g_mcqs=[
            {"question": "What problem do Delta Lake and Apache Iceberg solve on top of raw Parquet lakes?", "options": ["They compress JPEG images", "They add ACID transactions, schema enforcement, and snapshot isolation via a transaction log", "They replace all SQL queries", "They make cloud storage free"], "answer_index": 1, "explanation": "Open table formats maintain an atomic transaction log above immutable Parquet files so partial writes never corrupt reads."},
            {"question": "An executive opens a sales dashboard every Monday at 9 AM. Which processing mode is best?", "options": ["24/7 sub-second streaming", "Scheduled batch pipeline (e.g., daily/hourly)", "Manual CSV copy", "No pipeline needed"], "answer_index": 1, "explanation": "Batch satisfies the SLA at a fraction of the engineering complexity and compute cost of continuous streaming."},
        ],
        g_coding_task="Draw a hybrid diagram showing which datasets in a ride-hailing app belong in streaming vs hourly batch vs nightly batch.",
        g_debugging_challenge="A streaming job runs `processingTime='1 second'` into Delta without compaction. After 30 days, analysts report `SELECT COUNT(*)` takes 3 minutes for 10 MB of data. Explain why and fix it.",
        g_scenario_question="CTO asks: 'Should we store our data in a Data Warehouse or a Lakehouse?' Write a 4-point decision framework.",
        g_interviews=[
            {"q": "What is a 'data swamp' and how does a Lakehouse prevent it?", "a": "A raw lake lacking schemas, ACID commits, ownership, or metadata becomes untrustworthy ('swamp'). Lakehouses add transaction logs, schema enforcement, governance catalogs, and quality gates."},
            {"q": "What is micro-batch processing?", "a": "Processing streaming events in tiny scheduled intervals (e.g., every 10–60s or `AvailableNow`), trading milliseconds of latency for dramatically higher throughput and simpler fault recovery."},
        ],
        g_design_challenge="Architect a Lakehouse storage layout for an e-commerce firm storing order tables, web clickstreams, and product images.",
        caif_source_refs=[
            {"path": "backend/app/services/academy_service.py", "why": "Houses `run_pipeline_simulator('delta_scd2_merge')` demonstrating transaction log versioning locally."},
            {"path": "backend/app/services/scheduler.py", "why": "CAIF's batch job queue polling & restart recovery implementation."},
        ],
        references=[
            {"title": "Delta Lake Protocol & Architecture", "url": "https://docs.delta.io/latest/", "version": "latest", "verified": "2026-12-28"},
            {"title": "Databricks Lakehouse Platform Overview", "url": "https://learn.microsoft.com/azure/databricks/lakehouse/", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    build_lesson(
        module_number=1, lesson_number=3,
        slug="m01-l03-modelling-quality-governance",
        title="Data Modelling, Data Quality & Governance Foundations",
        difficulty="foundation", estimated_minutes=30,
        a_simple=(
            "Moving data quickly is useless if the numbers are wrong, duplicated, or leaked to the wrong person. "
            "Data Modelling organizes tables so people understand them; Data Quality checks catch broken values automatically; "
            "Governance controls who can see sensitive fields like phone numbers and tracks where every number came from."
        ),
        a_definition=(
            "Data Modelling structures entities and relationships (grain, facts, dimensions, keys). "
            "Data Quality measures six core dimensions: Accuracy, Completeness, Consistency, Timeliness, Validity, and Uniqueness. "
            "Data Governance encompasses access control (RBAC/ABAC), PII classification, lineage, retention, and regulatory compliance."
        ),
        a_why=(
            "A single silent duplicate row in an orders table overstates revenue by 100%, destroying executive trust in the entire platform. "
            "Poor governance exposes customer Aadhaar/PAN/SSN data, triggering heavy legal fines."
        ),
        a_analogy=(
            "Think of a hospital pharmacy: Modelling organizes shelves clearly (antibiotics vs painkillers). "
            "Quality checks verify expiry dates and seal integrity before dispensing. "
            "Governance locks controlled medicines behind badge access with a signed checkout log."
        ),
        a_where_used=[
            "Defining the grain ('one row per order line item') before writing SQL",
            "Blocking corrupt upstream batches at Silver entry using Great Expectations / Soda / SQL checks",
            "PII masking (hashing emails, hiding salaries) for analytics teams",
        ],
        a_prerequisites=["Module 1 Lessons 1–2."],
        b_architecture=(
            "Quality gates sit between Medallion layers: schema/null/uniqueness checks run immediately after ingestion and before publishing Gold. "
            "Failed rows route to a Quarantine table (never silently dropped). Governance catalogs sit horizontally above every table, "
            "enforcing column masking, row filters, and lineage graphs."
        ),
        b_components=[
            "Grain Definition (most critical modelling contract: 'what does 1 row represent?')",
            "Six Quality Checks (NULLs, duplicates, ranges, referential integrity, freshness, volume drift)",
            "Quarantine / Dead-Letter Table (stores bad records with failure reason for replay)",
            "RBAC/ABAC & PII Tagging (restricts who sees raw email/phone/salary)",
            "Lineage Graph (tracks Source → Bronze → Silver → Gold → Dashboard)",
        ],
        b_internal_execution=(
            "Instead of crashing a whole 10M-row pipeline on 3 bad rows, quality validation splits input into `valid_df` (promoted to Silver) "
            "and `quarantine_df` (written with `_dq_error_reason` + `_batch_id`), emitting an alert if error rate exceeds threshold (e.g., > 1%)."
        ),
        b_data_flow="Incoming Batch → Quality Gate [Pass → Silver/Gold] | [Fail → Quarantine + Alert] + Lineage Event.",
        b_lifecycle=[
            "1. Declare table grain & primary key before coding.",
            "2. Tag sensitive PII columns at creation time.",
            "3. Run automated DQ assertions on every batch.",
            "4. Alert on anomalies (freshness, volume drop > 30%).",
            "5. Audit access logs & purge expired retention records.",
        ],
        b_diagram=(
            "[Bronze Rows]\n"
            "      |\n"
            " [DQ Gate: unique? not null? valid range?]\n"
            "   /                           \\\n"
            " PASS                         FAIL\n"
            "  v                             v\n"
            "[Silver Table]         [Quarantine + Alert]\n"
            "  + RBAC/Masking               + Root Cause"
        ),
        c_objective="Run a 4-check Data Quality audit query in DuckDB SQL catching NULL keys, invalid amounts, orphan IDs, and duplicate dimensions.",
        c_scenario="Before releasing `orders` + `customers` to executives, produce a single pass/fail DQ scorecard.",
        c_input_data="Preloaded DuckDB tables `customers` and `orders`.",
        c_steps=[
            "Check NULL `customer_id` count in `orders`.",
            "Check orphan `customer_id` rows not present in `customers`.",
            "Check duplicate active (`is_current=true`) customer keys.",
            "Return one unified DQ report table with `PASS` / `FAIL` status per rule.",
        ],
        c_language="sql", c_lab_runner="sql",
        c_starter_code="SELECT 'null_customer_id' AS check_name, COUNT(*) AS bad_rows FROM orders WHERE customer_id IS NULL",
        c_code=(
            "SELECT 'null_customer_id' AS dq_rule,\n"
            "       COUNT(*) AS failing_rows,\n"
            "       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS status\n"
            "FROM orders WHERE customer_id IS NULL\n"
            "UNION ALL\n"
            "SELECT 'non_positive_amount',\n"
            "       COUNT(*),\n"
            "       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END\n"
            "FROM orders WHERE amount <= 0 OR amount IS NULL\n"
            "UNION ALL\n"
            "SELECT 'duplicate_active_customer',\n"
            "       COUNT(*),\n"
            "       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END\n"
            "FROM (\n"
            "  SELECT customer_id FROM customers WHERE is_current = true GROUP BY customer_id HAVING COUNT(*) > 1\n"
            ")"
        ),
        c_line_by_line=[
            ("SELECT 'null_customer_id' AS dq_rule", "Labels each rule clearly so monitoring alerts point directly to the broken contract."),
            ("CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL'", "Turns raw metrics into deterministic CI/CD & orchestration gate decisions."),
            ("UNION ALL", "Stacks independent checks cleanly into a single scorecard without slow cross-joins."),
            ("GROUP BY customer_id HAVING COUNT(*) > 1", "Detects duplicate active SCD2 keys that would explode downstream JOIN counts."),
        ],
        c_expected_output="3 rows: `null_customer_id | 1 | FAIL`, `non_positive_amount | 0 | PASS`, `duplicate_active_customer | 0 | PASS`.",
        c_validation="Every critical rule with `failing_rows > 0` must trigger alert or quarantine before Gold promotion.",
        c_solution_explanation="Running explicit SQL DQ gates catches the exact NULL `customer_id` row (`order_id=104`) before an executive dashboard hides or misattributes ₹300.",
        d_scenarios=[
            "Healthcare HIPAA/DPDP compliance masking patient identifiers before analytics access.",
            "CAIF Quality Assurance gate (`qa_service.py`) blocking silent or truncated videos from ever becoming `final`.",
        ],
        d_prod_arch="Declarative DQ framework (Great Expectations / Soda / DLT Expectations) + Central Catalog (Unity Catalog / Purview).",
        d_scalability="Sample statistics on multi-billion row tables while always checking exact key uniqueness on incremental batches.",
        d_reliability="Quarantine pattern isolates bad inputs without halting valid customer records.",
        d_security="Enforce least-privilege RBAC + dynamic column masking (`***@domain.com`) by role.",
        d_governance="Classify data tiers (Public, Internal, Confidential, Restricted PII) with retention policies.",
        d_monitoring="Alert on error-rate trend changes, not just single hard failures (catches upstream drift early).",
        d_cost="Fixing bad data at Silver costs 10x less than repairing polluted dashboards, ML models, and executive trust.",
        e_failures=[
            {"error": "Ambiguous table grain", "symptom": "Two teams compute different 'active users' counts.", "root_cause": "Table mixed daily snapshots with event rows.", "investigation": "Inspect primary key uniqueness.", "recovery": "Split into distinct event fact vs daily snapshot tables.", "prevention": "Write grain sentence in table comment before merging PR."},
            {"error": "Hard-coded PII in dev/test tables", "symptom": "Developers copied production emails locally.", "root_cause": "No synthetic fixture or masking policy.", "investigation": "Audit non-prod schemas.", "recovery": "Purge & replace with hashed/synthetic data.", "prevention": "Automated PII scanner & read-only masked views."},
        ],
        f_alternatives=[
            {"option": "Fail-Whole-Batch DQ", "pros": "Zero bad data enters Silver.", "cons": "One malformed row delays 1M clean rows."},
            {"option": "Quarantine-and-Continue DQ", "pros": "High availability + full auditability of bad rows.", "cons": "Requires monitoring alert so quarantine doesn't quietly pile up."},
        ],
        f_tech_selection="Use fail-whole-batch for financial ledgers/primary keys; quarantine-and-continue for noisy third-party logs/events.",
        f_capacity="Keep DQ queries partition-pruned to today's batch so checks add < 5% pipeline runtime.",
        f_perf_tradeoffs="Running 100 heavy regex validations per row slows ingestion; push simple checks to schema/SQL and heavy ones asynchronously.",
        f_adr_note="CAIF applies this exact principle: `QualityAssuranceService` blocks invalid media while preserving scripts/assets safely.",
        g_mcqs=[
            {"question": "What are the 6 standard dimensions of Data Quality?", "options": ["Fast, Cheap, Small, Green, Local, Cloud", "Accuracy, Completeness, Consistency, Timeliness, Validity, Uniqueness", "SELECT, JOIN, WHERE, GROUP, ORDER, LIMIT", "Bronze, Silver, Gold, Raw, Clean, Mart"], "answer_index": 1, "explanation": "Those six dimensions give engineers measurable assertions beyond 'does the table look okay?'."},
            {"question": "Why should you quarantine failing rows instead of silently dropping them with `WHERE id IS NOT NULL`?", "options": ["To use more disk", "Silently dropping rows causes invisible data loss and makes root-cause debugging impossible", "SQL forbids WHERE filters", "To break downstream JOINs"], "answer_index": 1, "explanation": "Quarantine preserves audit evidence, allows replay after upstream fixes, and feeds alerting."},
        ],
        g_coding_task="Extend the DQ SQL scorecard with a 4th rule checking orphan `orders.customer_id` values missing from `customers`.",
        g_debugging_challenge="A pipeline passed every NOT NULL check yet yesterday's revenue dropped 95% (only 200 rows loaded instead of 200,000). Which DQ dimension caught/missed it and what rule prevents it?",
        g_scenario_question="Design the PII governance rule allowing Support Agents to see full phone numbers, Analysts to see last 4 digits, and ML jobs to see only hashed IDs.",
        g_interviews=[
            {"q": "What is 'grain' in data modelling and why is defining it step 1?", "a": "Grain defines exactly what one row represents (e.g., one order item per transaction). Mixing grains causes double-counting, invalid aggregations, and impossible joins."},
            {"q": "How does data lineage help during a production incident?", "a": "Backward lineage traces a wrong KPI to the exact broken upstream job/source; forward lineage shows which dashboards and ML models are impacted by a planned schema change."},
        ],
        g_design_challenge="Write a 1-page Data Contract for a `payments_events` dataset covering schema, grain, freshness SLA, volume tolerance, PII tags, and quarantine policy.",
        caif_source_refs=[
            {"path": "backend/app/services/qa_service.py", "why": "CAIF's real quality gate rejecting silent/short/corrupt media."},
            {"path": "backend/app/providers/secrets_and_policy.py", "why": "Secret redaction & governance enforcement in backend code."},
        ],
        references=[
            {"title": "Microsoft Well-Architected Data Quality & Governance", "url": "https://learn.microsoft.com/azure/well-architected/", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    # ------------------------------------------------------------------
    # MODULE 2: SQL — BEGINNER TO ADVANCED
    # ------------------------------------------------------------------
    build_lesson(
        module_number=2, lesson_number=1,
        slug="m02-l01-joins-subqueries-ctes",
        title="Core SQL, Joins, Subqueries & CTEs",
        difficulty="foundation", estimated_minutes=40,
        a_simple=(
            "SQL is the universal language of data engineering. Nearly every platform — PostgreSQL, SQL Server, Snowflake, BigQuery, "
            "Databricks Spark SQL, and DuckDB — speaks SQL. Mastering JOINs and readable CTEs lets you combine disconnected tables cleanly "
            "without losing rows or introducing sneaky multiplication bugs."
        ),
        a_definition=(
            "SQL executes declaratively in logical order: `FROM/JOIN → WHERE → GROUP BY → HAVING → SELECT → DISTINCT → ORDER BY → LIMIT`. "
            "CTEs (`WITH name AS (...)`) decompose complex queries into named, readable steps. JOIN types control unmatched rows: "
            "`INNER` (matches only), `LEFT` (keep all left), `FULL OUTER` (keep all both), and `ANTI/NOT EXISTS` (find missing rows)."
        ),
        a_why=(
            "Writing a 200-line nested subquery makes debugging impossible at 2 AM during an outage. CTEs turn logic into clean, "
            "testable building blocks, and understanding logical execution order prevents bugs like referencing a SELECT alias inside WHERE."
        ),
        a_analogy=(
            "Think of `WHERE` vs `HAVING`: `WHERE` checks individual apples before putting them in baskets (`GROUP BY`). "
            "`HAVING` throws out baskets whose total weight is too small after packing."
        ),
        a_where_used=[
            "Combining orders, customers, and payments across normalized schemas",
            "Finding orphan/missing records via `LEFT JOIN ... WHERE right.id IS NULL`",
            "Structuring dbt/Spark SQL Silver & Gold models cleanly",
        ],
        a_prerequisites=["Basic SQL `SELECT`, `FROM`, `WHERE`."],
        b_architecture=(
            "When you submit SQL, the parser checks syntax, the binder resolves table/column names, the optimizer rewrites your query "
            "(predicate pushdown, join reordering, choosing hash vs sort-merge join), and the execution engine streams operators to return rows."
        ),
        b_components=[
            "Logical Execution Order (`FROM` before `SELECT`!)",
            "Join Algorithms (Nested Loop, Hash Join, Sort-Merge Join)",
            "CTEs (readability + modular reasoning; some engines inline, some materialize)",
            "NULL Three-Valued Logic (`TRUE`, `FALSE`, `UNKNOWN` — `NULL = NULL` is UNKNOWN!)",
        ],
        b_internal_execution=(
            "Crucial trap: `WHERE col NOT IN (SELECT x FROM t2)` returns **ZERO ROWS** if `t2` contains even a single `NULL`! "
            "Because `val != NULL` evaluates to `UNKNOWN`. Always prefer `NOT EXISTS` or `LEFT JOIN ... IS NULL` in production DE pipelines."
        ),
        b_data_flow="SQL Text → Parser → Logical Plan → Cost-Based Optimizer → Physical Plan (Hash Join / Scan) → Result Rows.",
        b_lifecycle=[
            "1. Inspect cardinality (1:1, 1:N, N:M) before writing any JOIN.",
            "2. Filter early in CTEs before joining big tables.",
            "3. Handle NULL join keys explicitly with `COALESCE` or `IS NOT DISTINCT FROM`.",
            "4. Verify row count before and after JOIN.",
        ],
        b_diagram=(
            "Logical Order: FROM/JOIN -> WHERE -> GROUP BY -> HAVING -> SELECT -> ORDER BY -> LIMIT\n\n"
            "  orders (8 rows) --LEFT JOIN--> customers (active only)\n"
            "     [keeps NULL/GUEST orders cleanly!]"
        ),
        c_objective="Combine orders and active customers with CTEs, detect orphan orders (`LEFT JOIN ... IS NULL`), and avoid NULL join traps.",
        c_scenario="Find each customer's paid spend, total order count, AND flag orders whose `customer_id` has no matching active customer profile.",
        c_input_data="Preloaded DuckDB tables `customers` and `orders`.",
        c_steps=[
            "Filter `customers` to `is_current = true` inside its own CTE.",
            "Filter `orders` to `status = 'PAID'` inside `paid_orders`.",
            "LEFT JOIN `paid_orders` to `active_customers` and label missing matches `'ORPHAN_OR_NULL'`.",
            "Aggregate spend and order counts cleanly.",
        ],
        c_language="sql", c_lab_runner="sql",
        c_starter_code="SELECT o.order_id, o.customer_id, c.name FROM orders o LEFT JOIN customers c ON o.customer_id = c.customer_id AND c.is_current = true",
        c_code=(
            "WITH active_customers AS (\n"
            "  SELECT customer_id, name, segment\n"
            "  FROM customers\n"
            "  WHERE is_current = true\n"
            "),\n"
            "paid_orders AS (\n"
            "  SELECT order_id, customer_id, amount\n"
            "  FROM orders\n"
            "  WHERE status = 'PAID'\n"
            ")\n"
            "SELECT COALESCE(c.name, 'ORPHAN_OR_NULL') AS customer_name,\n"
            "       COALESCE(c.segment, 'UNMATCHED') AS segment,\n"
            "       COUNT(p.order_id) AS order_cnt,\n"
            "       ROUND(SUM(p.amount), 2) AS total_paid\n"
            "FROM paid_orders p\n"
            "LEFT JOIN active_customers c ON p.customer_id = c.customer_id\n"
            "GROUP BY 1, 2\n"
            "ORDER BY total_paid DESC"
        ),
        c_line_by_line=[
            ("WITH active_customers AS (...)", "Pre-filters dimension to 1 row per `customer_id`, guaranteeing 1:N join safety."),
            ("paid_orders AS (...)", "Pushes `status = 'PAID'` filter early before join work begins."),
            ("LEFT JOIN active_customers c", "Preserves unmatched `NULL` order (`order_id=104`) instead of hiding revenue."),
            ("COALESCE(c.name, 'ORPHAN_OR_NULL')", "Makes missing dimension matches explicit for analysts and DQ alerts."),
        ],
        c_expected_output="5 rows: Rohan (9800), Meera (7600), Aarav (1200), Guest Pool (370), ORPHAN_OR_NULL (300).",
        c_validation="Check `SUM(total_paid)` equals 19270.0 and `SUM(order_cnt)` equals 7 (all PAID orders).",
        c_solution_explanation="Using two focused CTEs prevents both SCD2 row multiplication and silent NULL drops.",
        d_scenarios=["Reconciling payment gateway settlements against internal order records via `FULL OUTER JOIN`."],
        d_prod_arch="dbt/SQL models organized as modular CTE layers (`source → staged → intermediate → mart`).",
        d_scalability="Filter partitions inside base CTEs so engines skip scanning unnecessary terabytes.",
        d_reliability="Explicit `NOT EXISTS` eliminates NULL anti-join bugs permanently.",
        d_security="Always use parameterized queries in application code — never concatenate strings into SQL (prevents SQL injection).",
        d_governance="Standardized CTE naming makes peer PR reviews fast and auditable.",
        d_monitoring="Track row-count amplification ratio (`output_rows / input_rows`) after joins.",
        d_cost="Predicate pushdown before JOIN cuts shuffle and scan bytes dramatically in Snowflake/BigQuery/Spark.",
        e_failures=[
            {"error": "`NOT IN` returns 0 rows unexpectedly", "symptom": "Orphan-detection query shows empty even with missing IDs.", "root_cause": "Subquery emitted at least one NULL value.", "investigation": "Check `SELECT COUNT(*) FROM sub WHERE id IS NULL`.", "recovery": "Rewrite using `NOT EXISTS` or `LEFT JOIN ... IS NULL`.", "prevention": "Ban `NOT IN (SELECT ...)` in code-review linter."},
            {"error": "Cartesian explosion / OOM on JOIN", "symptom": "10M rows balloon into 50B rows.", "root_cause": "Many-to-many join on duplicate or NULL keys.", "investigation": "Check `COUNT(*) - COUNT(DISTINCT key)` on both sides.", "recovery": "Deduplicate dimension or tighten join keys.", "prevention": "Assert PK uniqueness before joining."},
        ],
        f_alternatives=[
            {"option": "Nested Subqueries", "pros": "Works in very old SQL dialects.", "cons": "Unreadable inside-out nesting; hard to reuse."},
            {"option": "CTEs (`WITH`)", "pros": "Top-to-bottom story; modular and easy to debug step-by-step.", "cons": "Check engine behavior if reused 5x (materialized vs inlined)."},
        ],
        f_tech_selection="Prefer CTEs for readability; prefer `EXISTS`/`NOT EXISTS` for semi/anti-joins with nullable keys.",
        f_capacity="Broadcast small dimension tables (< 100 MB) to avoid shuffling large fact tables across network nodes.",
        f_perf_tradeoffs="Materializing huge intermediate CTEs uses extra memory/temp disk, while inlining recalculates them.",
        f_adr_note="DuckDB runs SQL directly inside CAIF's Academy lab at ₹0 with strict read-only regex blocking (`DROP`/`DELETE`/`READ_CSV`).",
        g_mcqs=[
            {"question": "What does `SELECT * FROM a WHERE a.id NOT IN (1, 2, NULL)` return?", "options": ["All rows except 1 and 2", "Zero rows (empty set)", "All rows including NULL", "Syntax error"], "answer_index": 1, "explanation": "Because `a.id != NULL` evaluates to UNKNOWN, the entire AND condition never becomes TRUE."},
            {"question": "Which SQL clause filters groups AFTER `GROUP BY` has run?", "options": ["WHERE", "HAVING", "ORDER BY", "DISTINCT"], "answer_index": 1, "explanation": "`WHERE` filters rows before grouping; `HAVING` filters aggregated groups afterward."},
        ],
        g_coding_task="Write a `LEFT JOIN ... WHERE c.customer_id IS NULL` query that returns ONLY orphan orders.",
        g_debugging_challenge="Why does `SELECT customer_id, SUM(amount) AS rev FROM orders WHERE rev > 1000 GROUP BY 1` throw a binder error?",
        g_scenario_question="Explain to a junior analyst why `ON` filter vs `WHERE` filter behaves completely differently on a `LEFT JOIN`.",
        g_interviews=[
            {"q": "Explain SQL's logical execution order and why it matters.", "a": "FROM/JOIN → WHERE → GROUP BY → HAVING → SELECT → DISTINCT → ORDER BY → LIMIT. This explains why SELECT aliases aren't available in WHERE and why HAVING filters aggregates."},
            {"q": "How do you prevent duplicate rows from a 1:N join?", "a": "Verify the join key is unique on the '1' side (`is_current=true` or aggregate/deduplicate first), and test `output_count == fact_count`."},
        ],
        g_design_challenge="Design a 3-way reconciliation SQL pattern comparing Stripe payments, internal orders, and bank settlements.",
        caif_source_refs=[
            {"path": "backend/app/services/academy_service.py", "why": "Read-only DuckDB SQL lab implementation with sample `customers` and `orders` tables."},
        ],
        references=[
            {"title": "DuckDB Query Syntax & CTEs", "url": "https://duckdb.org/docs/sql/query_syntax/with", "version": "2.0.1", "verified": "2026-12-28"},
        ],
    ),

    build_lesson(
        module_number=2, lesson_number=2,
        slug="m02-l02-window-functions-dedup",
        title="Window Functions, Ranking & Deduplication",
        difficulty="intermediate", estimated_minutes=40,
        a_simple=(
            "Normal `GROUP BY` collapses 10 rows into 1 summary row — you lose individual order details. "
            "Window functions (`OVER (...)`) let you compute running totals, rankings, and previous-row comparisons "
            "while **keeping every individual row intact**."
        ),
        a_definition=(
            "A window function evaluates across a set of rows (`PARTITION BY` + `ORDER BY` + frame) related to the current row. "
            "`ROW_NUMBER()` assigns unique sequential ints (1,2,3,4). `RANK()` leaves gaps after ties (1,1,3). "
            "`DENSE_RANK()` leaves no gaps (1,1,2). `LAG()`/`LEAD()` inspect prior or next rows without self-joins."
        ),
        a_why=(
            "Deduplicating CDC/event tables ('keep only the latest update per customer'), calculating 7-day rolling revenue, "
            "and detecting state transitions (sessionization, status changes) all rely on window functions instead of slow self-joins."
        ),
        a_analogy=(
            "Imagine students lined up by class (`PARTITION BY class`) and sorted by score (`ORDER BY score DESC`). "
            "Instead of combining each class into one average card (`GROUP BY`), every student keeps their own row AND gets stamped with their class rank and gap to the student ahead (`LAG`)."
        ),
        a_where_used=[
            "CDC deduplication: keep latest row (`ROW_NUMBER() = 1 ORDER BY updated_at DESC`)",
            "Top-N per category (top 3 products per region)",
            "Running totals, MoM growth (`LAG`), retention cohorts",
        ],
        a_prerequisites=["Module 2 Lesson 1 (CTEs, GROUP BY)."],
        b_architecture=(
            "Inside the query engine, a Window operator partitions rows by hash of `PARTITION BY` keys, sorts each partition by `ORDER BY`, "
            "and slides the frame pointer (`ROWS BETWEEN 6 PRECEDING AND CURRENT ROW`) linearly — O(N log N) instead of O(N²) self-joins."
        ),
        b_components=[
            "`PARTITION BY`: defines independent groups/buckets",
            "`ORDER BY`: establishes deterministic ordering inside each bucket",
            "Window Frame: `ROWS` (physical rows) vs `RANGE` (logical values/ties!)",
            "Ranking: `ROW_NUMBER`, `RANK`, `DENSE_RANK`, `NTILE`",
            "Offset: `LAG(col, 1)`, `LEAD(col, 1)`",
        ],
        b_internal_execution=(
            "Big production trap: `ORDER BY updated_at DESC` inside `ROW_NUMBER()` is **non-deterministic** when two events share the exact same timestamp! "
            "Always add a deterministic tie-breaker (`ORDER BY updated_at DESC, order_id DESC`) so retries return identical results."
        ),
        b_data_flow="Input Rows → Hash Partition → Sort per Partition → Slide Frame / Assign Rank → Filter via CTE or `QUALIFY`.",
        b_lifecycle=[
            "1. Choose ranking function carefully for ties (`ROW_NUMBER` for exact 1 winner vs `DENSE_RANK` for top-N salaries).",
            "2. Always supply deterministic tie-breaker column in `ORDER BY`.",
            "3. Wrap in CTE (or use `QUALIFY` in DuckDB/Snowflake/Databricks) because windows run AFTER `WHERE`!",
        ],
        b_diagram=(
            "PARTITION BY customer_id  |  ORDER BY amount DESC, order_id DESC\n"
            "  C002 | order 102 | 4500 -> rn=1, running_total=4500, prev=NULL\n"
            "  C002 | order 108 | 3100 -> rn=2, running_total=7600, prev=4500"
        ),
        c_objective="Rank each customer's highest paid orders, compute running revenue, and inspect prior-order amounts using DuckDB SQL.",
        c_scenario="Show each paid order alongside its per-customer rank, running total, and previous order amount, returning top records cleanly.",
        c_input_data="Preloaded DuckDB table `orders`.",
        c_steps=[
            "Write a CTE filtering `status = 'PAID'`.",
            "Compute `ROW_NUMBER()`, `SUM() OVER (...)`, and `LAG()` partitioned by `COALESCE(customer_id, 'NULL')`.",
            "Verify deterministic ordering via `order_id DESC` tie-breaker.",
        ],
        c_language="sql", c_lab_runner="sql",
        c_starter_code="SELECT order_id, customer_id, amount, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY amount DESC, order_id DESC) AS rn FROM orders WHERE status = 'PAID'",
        c_code=(
            "WITH enriched AS (\n"
            "  SELECT order_id,\n"
            "         COALESCE(customer_id, 'NULL') AS cust_key,\n"
            "         amount,\n"
            "         created_at,\n"
            "         ROW_NUMBER() OVER (\n"
            "           PARTITION BY COALESCE(customer_id, 'NULL')\n"
            "           ORDER BY amount DESC, order_id DESC\n"
            "         ) AS rn,\n"
            "         SUM(amount) OVER (\n"
            "           PARTITION BY COALESCE(customer_id, 'NULL')\n"
            "           ORDER BY created_at, order_id\n"
            "           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW\n"
            "         ) AS running_spend,\n"
            "         LAG(amount) OVER (\n"
            "           PARTITION BY COALESCE(customer_id, 'NULL')\n"
            "           ORDER BY created_at, order_id\n"
            "         ) AS prev_order_amt\n"
            "  FROM orders\n"
            "  WHERE status = 'PAID'\n"
            ")\n"
            "SELECT * FROM enriched ORDER BY cust_key, rn"
        ),
        c_line_by_line=[
            ("PARTITION BY COALESCE(customer_id, 'NULL')", "Resets ranks and totals per customer while grouping NULLs predictably."),
            ("ORDER BY amount DESC, order_id DESC", "Deterministic tie-breaker avoids flaky deduplication on equal amounts."),
            ("ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW", "Explicit physical frame prevents accidental `RANGE` tie grouping in running sums."),
            ("LAG(amount) OVER (...)", "Fetches the customer's previous order amount with zero self-join cost."),
        ],
        c_expected_output="7 rows showing `rn=1` top order per customer, running cumulative spend, and `prev_order_amt` (`NULL` for each customer's first order).",
        c_validation="Confirm `C002` order 102 (`4500`) has `rn=1` and `C002` order 108 (`3100`) has `running_spend=7600`.",
        c_solution_explanation="Window functions compute multi-row context cleanly in a single analytical pass — far cleaner and faster than self-joining `orders` to itself.",
        d_scenarios=["Deduplicating Kafka/CDC at-least-once retries in Databricks Silver tables.", "Financial ledger balance verification via running totals."],
        d_prod_arch="Spark/SQL window stage deduplicating Bronze → Silver; partition carefully to prevent single-key skew.",
        d_scalability="Window with NO `PARTITION BY` forces ALL data onto ONE single Spark executor — catastrophic OOM at scale!",
        d_reliability="Deterministic tie-breakers make pipeline reruns 100% reproducible.",
        d_security="Watch row-level permissions: `LEAD`/`LAG` must never peek across tenants if tenant_id isn't in `PARTITION BY`!",
        d_governance="Document exact deduplication rule ('latest `updated_at`, then highest `event_id`').",
        d_monitoring="Alert when `dedup_dropped_ratio > 20%` (signals upstream duplicate storm).",
        d_cost="Replacing O(N²) self-joins with window functions slashes compute runtime and DBUs by 10x–100x.",
        e_failures=[
            {"error": "Non-deterministic `ROW_NUMBER()` outputs across reruns", "symptom": "Different row survives on backfill.", "root_cause": "Missing unique tie-breaker in `ORDER BY`.", "investigation": "Check duplicate `(key, sort_col)` pairs.", "recovery": "Add unique event ID or ingestion seq.", "prevention": "Mandate tie-breaker columns in every dedup PR."},
            {"error": "Spark warning: `No Partition Defined for Window operation!`", "symptom": "Job hangs on 1 task and OOMs.", "root_cause": "Global `OVER (ORDER BY ...)` pulls entire dataset to 1 executor.", "investigation": "Inspect Spark SQL physical plan.", "recovery": "Add `PARTITION BY` or use `monotonically_increasing_id` / bounded sequence.", "prevention": "Catch global windows in code review."},
        ],
        f_alternatives=[
            {"option": "Self-Join", "pros": "Old SQL compatible.", "cons": "O(N²), verbose, breaks easily on ties."},
            {"option": "Window Function", "pros": "O(N log N), expressive, standard across modern engines.", "cons": "Must respect partition skew and memory."},
        ],
        f_tech_selection="Use `ROW_NUMBER()` for unique deduplication, `DENSE_RANK()` for classic '2nd highest salary' problems, `LAG`/`LEAD` for time-series deltas.",
        f_capacity="Large `PARTITION BY` skews on `NULL` keys send millions of rows to one task — filter/handle hot keys separately.",
        f_perf_tradeoffs="Adding `QUALIFY` (DuckDB/Databricks/Snowflake) trims boilerplate while executing identically to a wrapping CTE.",
        f_adr_note="DuckDB 2.0.1 in CAIF executes full ANSI window functions natively on Windows laptop with zero server cost.",
        g_mcqs=[
            {"question": "Two employees tie for 1st salary (100k), next earns 90k. What does `DENSE_RANK()` assign to the 90k employee?", "options": ["1", "2", "3", "NULL"], "answer_index": 1, "explanation": "`RANK()` assigns 1, 1, 3 (gap); `DENSE_RANK()` assigns 1, 1, 2 (no gap)."},
            {"question": "Why does `WHERE ROW_NUMBER() OVER (...) = 1` fail in standard SQL?", "options": ["Windows can only return strings", "`WHERE` executes logically BEFORE window functions in `SELECT`", "ROW_NUMBER starts at 0", "Must use HAVING instead"], "answer_index": 1, "explanation": "Wrap in a CTE/subquery (or use `QUALIFY` where supported)."},
        ],
        g_coding_task="Write a deduplication query that returns ONLY the single latest order (`rn = 1`) for every customer using `created_at DESC, order_id DESC`.",
        g_debugging_challenge="Explain the difference between `ROWS BETWEEN 1 PRECEDING AND CURRENT ROW` and default `RANGE` when two orders happen on the exact same date.",
        g_scenario_question="A multi-tenant SaaS table forgot `tenant_id` in `LAG(amount) OVER (ORDER BY created_at)`. What security breach just happened?",
        g_interviews=[
            {"q": "Compare `ROW_NUMBER`, `RANK`, and `DENSE_RANK`.", "a": "For values [100, 100, 90]: ROW_NUMBER→1,2,3; RANK→1,1,3; DENSE_RANK→1,1,2."},
            {"q": "How do you safely deduplicate 500M CDC records?", "a": "Partition by business PK, order by `(source_commit_ts DESC, op_seq DESC, event_id DESC)`, filter `rn=1`, and handle NULL/skewed keys separately."},
        ],
        g_design_challenge="Design a rolling 30-day customer churn alert query minimizing shuffle cost on a partitioned Delta table.",
        caif_source_refs=[
            {"path": "backend/app/services/academy_service.py", "why": "Preloaded DuckDB SQL Lab supporting CTEs, windows, and `EXPLAIN`."},
        ],
        references=[
            {"title": "DuckDB Window Functions", "url": "https://duckdb.org/docs/sql/window_functions", "version": "2.0.1", "verified": "2026-12-28"},
        ],
    ),

    build_lesson(
        module_number=2, lesson_number=3,
        slug="m02-l03-plans-indexes-merge-scd2",
        title="Execution Plans, Indexing, Transactions, MERGE & SCD2",
        difficulty="advanced", estimated_minutes=45,
        a_simple=(
            "Two SQL queries can return the exact same answer — one finishes in 12 milliseconds, the other burns CPU for 4 minutes. "
            "Execution plans (`EXPLAIN`) reveal *how* the engine actually reads disk. Meanwhile, `MERGE` and Transactions let you "
            "safely upsert changes and preserve historical snapshots (SCD Type 2) without leaving half-updated data."
        ),
        a_definition=(
            "An Execution Plan is the physical tree of operators chosen by the query optimizer. "
            "A SARGable predicate allows an index seek/partition pruning (no wrapping function on the indexed column). "
            "ACID transactions guarantee Atomicity, Consistency, Isolation, Durability. "
            "SCD Type 1 overwrites old values; SCD Type 2 expires the old row (`valid_to`, `is_current=false`) and inserts a new versioned row."
        ),
        a_why=(
            "Blindly guessing why a query is slow wastes days. Reading `EXPLAIN` shows immediately whether the engine did a full table scan, "
            "missed an index, or spilled a hash join to disk. And `MERGE` prevents duplicate inserts on pipeline retries."
        ),
        a_analogy=(
            "An index is the alphabetical index at the back of a 1,000-page textbook. Wrapping the column (`WHERE LOWER(last_name) = 'patel'`) "
            "forces you to read all 1,000 pages anyway because the textbook index isn't sorted that way. "
            "SCD2 is keeping old printed passports stamped `EXPIRED` next to your new valid passport instead of shredding the old one."
        ),
        a_where_used=[
            "Fixing slow production SQL queries (`EXPLAIN ANALYZE`)",
            "Idempotent incremental `MERGE` loads into dimensions & facts",
            "Regulatory audit trails in banking/insurance (SCD2 history)",
        ],
        a_prerequisites=["Module 2 Lessons 1–2."],
        b_architecture=(
            "OLTP B-Tree indexes locate single rows in O(log N) hops. OLAP columnar engines use Zone Maps / Min-Max stats + Partitioning/Clustering "
            "to skip entire row groups/files cleanly without B-Tree maintenance overhead. `MERGE` evaluates matched vs not-matched keys atomically "
            "inside one transaction."
        ),
        b_components=[
            "Execution Plan Operators (Seq Scan, Index Scan, Hash Join, Aggregate, Sort)",
            "SARGable Predicates (`>= '2026-01-01' AND < '2027-01-01'` instead of `YEAR(col) = 2026`)",
            "ACID Transactions (`BEGIN → DML → COMMIT / ROLLBACK`)",
            "SCD Type 1 (overwrite) vs SCD Type 2 (`valid_from`, `valid_to`, `is_current`)",
        ],
        b_internal_execution=(
            "In SCD2 `MERGE`, if you update a customer's `segment` directly in a single `WHEN MATCHED`, you overwrite the old row and lose history! "
            "Standard SQL/Delta pattern stages TWO rows per changed record (one `mergeKey = customer_id` to close old row, one `mergeKey = NULL` "
            "to force `WHEN NOT MATCHED` insert of the new active version) — all inside one atomic commit."
        ),
        b_data_flow="Incoming Delta Row → Check `MERGE` Key → [New → Insert Active] | [Changed → Close Old + Insert New Active] → Atomic Commit.",
        b_lifecycle=[
            "1. Run `EXPLAIN` to inspect scans, join order, and estimated rows.",
            "2. Rewrite non-SARGable filters on indexed/partitioned columns.",
            "3. Wrap multi-statement DML in explicit transactions (or atomic `MERGE`).",
            "4. Verify zero duplicate `is_current = true` rows post-MERGE.",
        ],
        b_diagram=(
            "NON-SARGable: WHERE YEAR(created_at) = 2026  --> [FULL SCAN 50M rows]\n"
            "SARGable:     WHERE created_at >= '2026-01-01' AND created_at < '2027-01-01' --> [PRUNED / INDEX SEEK]\n\n"
            "SCD2 C002: [Standard | is_current=false | 2025-01-01..2026-01-10]\n"
            "           [Premier  | is_current=true  | 2026-01-11..9999-12-31]"
        ),
        c_objective="Inspect DuckDB's real execution plan with `EXPLAIN` for a SARGable date filter and query SCD2 customer history.",
        c_scenario="Verify how DuckDB plans a SARGable range filter vs querying historical segment changes for customer `C002`.",
        c_input_data="Preloaded DuckDB tables `orders` and `customers` (contains SCD2 history for `C002`).",
        c_steps=[
            "Run `EXPLAIN` on a SARGable range query over `orders.created_at`.",
            "Inspect the `SEQ_SCAN` filter pushdown shown in the physical plan.",
            "Query `customers` for `C002` ordered by `valid_from DESC` to trace SCD2 history.",
        ],
        c_language="sql", c_lab_runner="sql",
        c_starter_code="SELECT customer_id, segment, is_current, valid_from FROM customers WHERE customer_id = 'C002' ORDER BY valid_from DESC",
        c_code=(
            "EXPLAIN\n"
            "SELECT order_id, customer_id, amount\n"
            "FROM orders\n"
            "WHERE created_at >= DATE '2026-01-06'\n"
            "  AND created_at < DATE '2026-01-12'\n"
            "  AND status = 'PAID'"
        ),
        c_line_by_line=[
            ("EXPLAIN", "Shows the optimizer's physical operator tree without modifying data."),
            ("created_at >= DATE '2026-01-06' AND created_at < DATE '2026-01-12'", "Half-open SARGable date range allows exact min/max zone-map pruning and index seeks."),
            ("AND status = 'PAID'", "Filter pushed straight into the scan operator so discarded rows never reach downstream joins."),
        ],
        c_expected_output="Physical plan tree showing `SEQ_SCAN` with pushed-down `Filters: created_at>=... AND created_at<... AND status='PAID'`.",
        c_validation="Confirm `Filters` appear inside the scan node rather than in a separate post-scan filter over full dataset.",
        c_solution_explanation="Always test predicates with `EXPLAIN` — pushing filters down to storage cuts I/O before joins or aggregations allocate memory.",
        d_scenarios=["Banking account-tier audits reconstructing exact customer segment on any past transaction date."],
        d_prod_arch="Composite OLTP B-Tree indexes + OLAP partition/liquid-clustering keys + idempotent SCD2 MERGE jobs.",
        d_scalability="Over-indexing slows OLTP INSERT/UPDATE heavily; index only hot query access paths.",
        d_reliability="ACID transactions ensure failed multi-step updates roll back cleanly instead of corrupting half a table.",
        d_security="Enforce least-privilege DML roles; keep analytical readers strictly read-only.",
        d_governance="Track SCD2 audit columns (`valid_from`, `valid_to`, `is_current`, `_commit_ts`).",
        d_monitoring="Alert on slow-query p95 latency regressions and lock-wait timeouts.",
        d_cost="Tuning one missing index or non-SARGable filter routinely saves thousands in vertical DB upgrades.",
        e_failures=[
            {"error": "Query regressed from 40ms to 28s", "symptom": "CPU 100%, full table scan.", "root_cause": "`WHERE YEAR(created_at) = 2026` defeated B-Tree index.", "investigation": "Run `EXPLAIN ANALYZE`.", "recovery": "Rewrite as `>= '2026-01-01' AND < '2027-01-01'`.", "prevention": "PR lint rule for functions on indexed columns."},
            {"error": "Deadlock detected (SQLSTATE 40P01)", "symptom": "Concurrent transactions abort.", "root_cause": "Tx A locks row 1→2 while Tx B locks row 2→1.", "investigation": "Inspect deadlock graph logs.", "recovery": "Retry with jitter + acquire locks in consistent key order.", "prevention": "Keep transactions tiny and ordered."},
        ],
        f_alternatives=[
            {"option": "SCD Type 1 (Overwrite)", "pros": "Simple, tiny table.", "cons": "Destroys history permanently."},
            {"option": "SCD Type 2 (Versioned Rows)", "pros": "Full point-in-time auditability.", "cons": "Larger table; downstream joins must filter `is_current` or date range."},
        ],
        f_tech_selection="Use SCD1 for fixing typos; use SCD2 for attributes that change business meaning over time (tier, region, plan price).",
        f_capacity="Estimate average attribute changes per entity per year to size SCD2 row growth.",
        f_perf_tradeoffs="Adding `is_current` speeds current-state queries; clustering by `(entity_id, is_current)` prunes history scans.",
        f_adr_note="CAIF runs `PRAGMA journal_mode=WAL` on SQLite so concurrent dashboard reads never block background job writes.",
        g_mcqs=[
            {"question": "Which predicate is SARGable (index/pruning friendly)?", "options": ["WHERE YEAR(order_date) = 2026", "WHERE CAST(order_date AS VARCHAR) LIKE '2026%'", "WHERE order_date >= '2026-01-01' AND order_date < '2027-01-01'", "WHERE order_date + 1 > '2026-01-02'"], "answer_index": 2, "explanation": "Keeping the column bare on the left side allows range seeks and zone-map pruning."},
            {"question": "Why does an SCD2 MERGE keep `valid_from`, `valid_to`, and `is_current`?", "options": ["To speed up DELETEs", "To track exact historical validity windows without overwriting prior values", "Because SQL forbids UPDATE", "To compress strings"], "answer_index": 1, "explanation": "Point-in-time joins (`tx_ts BETWEEN valid_from AND valid_to`) reconstruct exact historical state."},
        ],
        g_coding_task="Write a point-in-time join linking `orders.created_at` to `customers` valid range (`>= valid_from`).",
        g_debugging_challenge="Why can `SELECT id FROM t WHERE LOWER(email) = 'a@b.com'` bypass an index on `email`, and name two ways to fix it?",
        g_scenario_question="A developer added 18 indexes to a high-write payments table. Reads sped up slightly, writes slowed 6x. Explain why.",
        g_interviews=[
            {"q": "Walk through how you debug a slow SQL query in production.", "a": "1) Reproduce & run `EXPLAIN ANALYZE`; 2) Check row estimates vs actuals (stale stats?); 3) Spot Seq Scans, non-SARGable filters, spills, or missing covering indexes; 4) Fix query/index; 5) Re-measure p95 latency."},
            {"q": "Explain ACID Isolation levels briefly.", "a": "Read Uncommitted → Read Committed → Repeatable Read → Serializable. Higher isolation prevents dirty/phantom reads at the cost of lower concurrency/more lock conflicts."},
        ],
        g_design_challenge="Design an idempotent SCD2 MERGE specification including hash comparison (`sha256` of tracked columns) so unchanged rows don't generate useless versions.",
        caif_source_refs=[
            {"path": "backend/app/database/session.py", "why": "SQLite WAL transaction & concurrency configuration."},
            {"path": "backend/app/services/academy_service.py", "why": "DuckDB SCD2 simulator (`delta_scd2_merge`)."},
        ],
        references=[
            {"title": "DuckDB EXPLAIN & Profiling", "url": "https://duckdb.org/docs/guides/performance/overview", "version": "2.0.1", "verified": "2026-12-28"},
        ],
    ),

    # ------------------------------------------------------------------
    # MODULE 3: PYTHON FOR DATA ENGINEERING
    # ------------------------------------------------------------------
    build_lesson(
        module_number=3, lesson_number=1,
        slug="m03-l01-python-oop-collections-formats",
        title="Python Foundations, OOP, Exceptions & Data Formats (JSON/CSV/XML/Parquet)",
        difficulty="foundation", estimated_minutes=40,
        a_simple=(
            "SQL transforms data inside tables; Python handles everything outside SQL — calling APIs, parsing messy nested JSON/XML, "
            "validating schemas, writing custom connectors, and packaging reusable pipeline classes tested automatically."
        ),
        a_definition=(
            "Data Engineering Python emphasizes immutable/typed structures (`dataclass`, Pydantic), efficient collections (`dict`/`set` O(1) lookup), "
            "explicit exception handling (fail fast or route to DLQ), and format selection: CSV (text, no types), JSON (nested semi-structured), "
            "XML (legacy enterprise/SOAP), Parquet (binary columnar, strongly typed, compressed)."
        ),
        a_why=(
            "Using a Python `list` for duplicate checking (`if x in seen_list`) is O(N²) and hangs on 100k rows; switching to a `set` is O(1) "
            "and finishes in 10 milliseconds. Choosing CSV instead of Parquet loses types (`'00123'` becomes integer `123`) and wastes 5x disk/scan cost."
        ),
        a_analogy=(
            "CSV is a plain paper receipt (anyone can read it, zero structure/compression). JSON is nested labeled folders. "
            "Parquet is a vacuum-sealed, color-coded shipping crate sorted by item type — super tiny and instant to scan."
        ),
        a_where_used=[
            "CAIF backend services (`dataclass`, Pydantic validation, SQLAlchemy ORM)",
            "Custom ingestion scripts flattening nested API JSON into typed Parquet",
            "Data validation & normalization before warehouse loading",
        ],
        a_prerequisites=["Basic Python variables, loops, and functions."],
        b_architecture=(
            "Well-structured DE Python isolates layers: `Config` (env vars, never hardcoded secrets) → `Client` (I/O) → `Transform` "
            "(pure functions taking dicts/DataFrames, easy to unit-test!) → `Validator` (Pydantic/rules) → `Writer` (atomic temp-file → rename)."
        ),
        b_components=[
            "O(1) Lookup Structures (`dict`, `set`) vs O(N) `list`",
            "Context Managers (`with open(...)`) preventing leaked file handles",
            "Generators (`yield`) streaming huge files in constant RAM",
            "File Formats: CSV / JSON / XML / Parquet tradeoffs",
        ],
        b_internal_execution=(
            "Why does `yield` prevent OOM? Reading a 5 GB JSON-lines file with `.readlines()` loads all 5 GB into RAM immediately. "
            "Iterating line-by-line via a generator holds only ONE record in memory at a time (~1 KB RAM)."
        ),
        b_data_flow="Raw File/Stream → Generator Reader → Pure Transform + Null/Type Check → Valid List / Error DLQ → Typed Output.",
        b_lifecycle=[
            "1. Parse input safely with explicit encoding (`encoding='utf-8'`, critical for Hindi/Unicode on Windows!).",
            "2. Validate types & required keys explicitly.",
            "3. Deduplicate using `set`/`dict` O(1) keys.",
            "4. Capture malformed rows separately instead of crashing silently.",
        ],
        b_diagram=(
            "[Raw Events (JSON/CSV)] --> [Generator Stream (Low RAM)]\n"
            "                                    |\n"
            "                         [Pure Transform + Validate]\n"
            "                            /                \\\n"
            "                  [Clean Dicts / Parquet]  [Invalid -> DLQ]"
        ),
        c_objective="Deduplicate raw events with O(1) dict/set lookup, handle `None` customers safely, and quarantine malformed rows in Python 3.12.",
        c_scenario="Process the preloaded `events` list (contains duplicate `id=2` and `cust=None`) into clean validated records plus a separate quarantine count.",
        c_input_data="Preloaded Python variable `events`: 4 dicts (`id=1,2,2,3`, with `cust=None` on `id=3`).",
        c_steps=[
            "Iterate through `events` tracking seen IDs in a `set`.",
            "Reject rows with negative/missing `amt` into `quarantine`.",
            "Normalize `cust=None` to `'UNKNOWN'` explicitly.",
            "Compute clean count, duplicate count, and total revenue.",
        ],
        c_language="python", c_lab_runner="python",
        c_starter_code="seen = set()\nclean = []\nfor e in events:\n    pass\nresult = {'clean': len(clean)}",
        c_code=(
            "seen = set()\n"
            "clean = []\n"
            "dups = 0\n"
            "quarantine = []\n"
            "for e in events:\n"
            "    eid = e.get('id')\n"
            "    amt = e.get('amt')\n"
            "    if eid is None or amt is None or amt <= 0:\n"
            "        quarantine.append({'row': e, 'reason': 'invalid_key_or_amt'})\n"
            "        continue\n"
            "    if eid in seen:\n"
            "        dups += 1\n"
            "        continue\n"
            "    seen.add(eid)\n"
            "    clean.append({\n"
            "        'id': eid,\n"
            "        'cust': e.get('cust') or 'UNKNOWN',\n"
            "        'amt': round(float(amt), 2),\n"
            "        'ts': e.get('ts'),\n"
            "    })\n"
            "result = {'clean_cnt': len(clean), 'dups_skipped': dups, 'quarantined': len(quarantine), 'total_amt': sum(r['amt'] for r in clean)}\n"
            "print(result)\n"
            "print('Sample:', clean)"
        ),
        c_line_by_line=[
            ("seen = set()", "Hash-set gives O(1) duplicate membership test instead of O(N) list scan."),
            ("if eid is None or amt is None or amt <= 0:", "Explicit defensive validation sends bad records to `quarantine` with reason metadata."),
            ("if eid in seen: dups += 1; continue", "Counts duplicates visibly instead of dropping them silently."),
            ("e.get('cust') or 'UNKNOWN'", "Prevents downstream `AttributeError: 'NoneType'` crashes on missing customer IDs."),
            ("round(float(amt), 2)", "Enforces deterministic numeric typing before aggregation or serialization."),
        ],
        c_expected_output="`{'clean_cnt': 3, 'dups_skipped': 1, 'quarantined': 0, 'total_amt': 6000.0}` and 3 clean records.",
        c_validation="Verify `clean_cnt == 3`, `dups_skipped == 1`, and `id=3` has `cust == 'UNKNOWN'`.",
        c_solution_explanation="Separating clean output, duplicate metrics, and quarantined records gives production-grade observability right inside pure Python.",
        d_scenarios=["Parsing UTF-8 Hindi/multilingual JSON responses on Windows without `UnicodeEncodeError`.", "Streaming 50 GB gzipped logs without exceeding container RAM."],
        d_prod_arch="Pure transformation package + thin I/O adapter + Pydantic contracts + atomic write-then-rename.",
        d_scalability="Use generators/chunked Pandas/Polars on single node; move to PySpark/DuckDB once data outgrows RAM.",
        d_reliability="Explicit exception types (`ValueError`, `KeyError`) — never write bare `except: pass`!",
        d_security="Avoid `eval()`, `exec()`, `pickle.loads()` on untrusted inputs (remote code execution!).",
        d_governance="Use `encoding='utf-8'` everywhere; pin dependencies in `requirements.txt` / lockfile.",
        d_monitoring="Emit structured JSON logs (`rows_in`, `rows_clean`, `rows_quarantined`, `elapsed_ms`).",
        d_cost="Parquet shrinks storage 4x–10x vs CSV/JSON and speeds downstream scans proportionally.",
        e_failures=[
            {"error": "`UnicodeDecodeError: 'charmap' codec` on Windows", "symptom": "Hindi/emoji JSON crashes on `open(file)`.", "root_cause": "Windows defaults to cp1252 instead of UTF-8.", "investigation": "Check `open()` calls lacking `encoding`.", "recovery": "Pass `encoding='utf-8'` explicitly.", "prevention": "Set `PYTHONUTF8=1` and always pass `encoding='utf-8'`."},
            {"error": "Silent data corruption via `except Exception: pass`", "symptom": "Job finishes green with 0 rows.", "root_cause": "Swallowed exception hid KeyError/schema drift.", "investigation": "Search codebase for bare `except:`.", "recovery": "Log traceback + re-raise or route to DLQ.", "prevention": "Static lint check (`ruff` E722/S110)."},
        ],
        f_alternatives=[
            {"option": "CSV", "pros": "Human readable, universal.", "cons": "No types, huge files, delimiter/quoting bugs."},
            {"option": "JSON", "pros": "Great for APIs/nested configs.", "cons": "Verbose, slow to parse for analytics."},
            {"option": "Parquet", "pros": "Columnar, typed, compressed, fast predicate pushdown.", "cons": "Binary (needs DuckDB/Spark/PyArrow to read)."},
        ],
        f_tech_selection="Use JSON for API transit, Parquet for analytical lake storage, and CSV only for small human spreadsheet exports.",
        f_capacity="Pandas typically needs 3x–5x the raw CSV size in RAM; use Polars/DuckDB/PySpark when approaching >50% free RAM.",
        f_perf_tradeoffs="Pure Python loops are clean up to ~1M rows; beyond that, vectorize with DuckDB/Polars/Spark.",
        f_adr_note="CAIF's Python lab uses AST-checking to block `import`, `open()`, `eval()`, and dunder attributes — safe local execution at ₹0.",
        g_mcqs=[
            {"question": "Which data structure checks `if order_id in seen:` in O(1) average time?", "options": ["list", "tuple", "set", "string"], "answer_index": 2, "explanation": "`set` uses a hash table internally for O(1) lookup, whereas `list` scans linearly O(N)."},
            {"question": "Why is Parquet preferred over CSV for analytical lake storage?", "options": ["Parquet can be edited in Notepad", "Parquet is columnar, strongly typed, and tightly compressed for fast column-pruned scans", "CSV cannot hold numbers", "Parquet skips network transfer"], "answer_index": 1, "explanation": "Columnar binary layout lets analytical engines skip unread columns and compress values heavily."},
        ],
        g_coding_task="Modify the lab snippet to treat `cust is None` as a quarantined record instead of mapping to `'UNKNOWN'`.",
        g_debugging_challenge="Why is `except Exception: pass` dangerous in a financial ingestion script?",
        g_scenario_question="You must parse a 20 GB NDJSON log file on a 16 GB RAM laptop. Describe the Python pattern you use.",
        g_interviews=[
            {"q": "Difference between a Python list comprehension and a generator expression?", "a": "List comprehension materializes all items into RAM immediately. A generator computes one item lazily per iteration using constant O(1) memory."},
            {"q": "Why should you prefer `Decimal` or integer paise/cents over `float` for money?", "a": "Binary floats suffer rounding errors (`0.1 + 0.2 == 0.30000000000000004`); `Decimal` gives exact base-10 arithmetic."},
        ],
        g_design_challenge="Design a reusable Python ingestion class separating Config, HTTP Client, Schema Validator, and Atomic Parquet Writer.",
        caif_source_refs=[
            {"path": "backend/app/services/academy_service.py", "why": "AST-sandboxed `run_python_lab()` implementation in real Python 3.12."},
            {"path": "backend/app/database/models.py", "why": "Typed SQLAlchemy 2.0 ORM models representing CAIF's schema cleanly."},
        ],
        references=[
            {"title": "Python 3.12 Official Documentation", "url": "https://docs.python.org/3.12/", "version": "3.12", "verified": "2026-12-28"},
            {"title": "Apache Parquet Format Spec", "url": "https://parquet.apache.org/docs/", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    build_lesson(
        module_number=3, lesson_number=2,
        slug="m03-l02-rest-apis-pagination-retries-logging",
        title="REST API Ingestion, Pagination, Retries, Backoff & Structured Logging",
        difficulty="intermediate", estimated_minutes=40,
        a_simple=(
            "Most SaaS tools (Stripe, GitHub, Salesforce, YouTube) don't give you direct database access — they give you a REST API. "
            "To ingest reliably, your script must loop through pages (`pagination`), survive network blips and rate limits (`retries + backoff`), "
            "never duplicate data on restart (`idempotency`), and leave clear breadcrumb logs."
        ),
        a_definition=(
            "Pagination splits large API responses using page numbers, offsets, or opaque cursors (`next_cursor`). "
            "Retry policies distinguish transient errors (HTTP `429`, `500`, `502`, `503`, timeouts) from permanent errors (`400`, `401`, `403`, `404`), "
            "backing off exponentially with random jitter (`2**attempt + random`) and honoring `Retry-After`."
        ),
        a_why=(
            "Without timeouts, a hung HTTP call freezes your worker forever. Without jittered backoff, 20 failed workers retry simultaneously "
            "and trigger a self-inflicted DDoS ('thundering herd'). Retrying a `401 Unauthorized` 10 times wastes quota and never succeeds."
        ),
        a_analogy=(
            "Calling a busy restaurant phone line: if it's busy (`429`), wait 2s, then 4s, then 8s plus a random extra second (`jitter`) so everyone doesn't redial at the exact same tick. "
            "If they say 'wrong number' (`404`), hanging up and redialing 100 times won't fix the number!"
        ),
        a_where_used=[
            "GitHub API repo ingestion in CAIF (`github_academy.py`)",
            "YouTube Analytics & Data API syncs",
            "Dynamic free-provider discovery in CAIF (`providers/intelligence.py`)",
        ],
        a_prerequisites=["Module 3 Lesson 1 (Python exceptions & JSON)."],
        b_architecture=(
            "HTTP Session (connection pooling, timeouts, auth header from env var) → Retry Wrapper (classifies status codes + honors `Retry-After`) "
            "→ Cursor Loop (saves checkpoint after every page!) → JSONL/Parquet Writer."
        ),
        b_components=[
            "Explicit `(connect_timeout, read_timeout)` on EVERY request",
            "Error Classification: Retryable (`429`, `5xx`, timeout) vs Non-Retryable (`400`, `401`, `403`, `404`)",
            "Cursor Pagination (safer than offset pagination when rows insert mid-scan!)",
            "Structured Logging (never log Authorization headers or API keys!)",
        ],
        b_internal_execution=(
            "Offset pagination (`?page=2&limit=100`) silently skips or duplicates records whenever new rows are inserted between page 1 and page 2! "
            "Keyset/cursor pagination (`?after=evt_9821`) anchors to a stable server position and never drifts."
        ),
        b_data_flow="Load Checkpoint → GET Page + Timeout → [429/5xx → Backoff+Retry] → Save Batch → Save `next_cursor` → Repeat until `None`.",
        b_lifecycle=[
            "1. Read secret token from env/vault (never hardcode in Git).",
            "2. Check last saved cursor/watermark.",
            "3. Fetch page with bounded timeout + retry classifier.",
            "4. Write page atomically before advancing cursor.",
            "5. Emit summary log: pages, records, 429s, duration.",
        ],
        b_diagram=(
            "Request Page (cursor) --timeout=15s--> [External API]\n"
            "     |-- 200 OK --------> Write Batch -> Update Cursor -> Next!\n"
            "     |-- 429 / 503 -----> Honor Retry-After / 2^n+jitter -> Retry\n"
            "     |-- 401 / 403 / 404 -> FAIL FAST + Alert (Do NOT retry!)"
        ),
        c_objective="Implement retry-decision logic distinguishing retryable vs permanent HTTP status codes and computing exponential backoff with deterministic delay bounds.",
        c_scenario="Simulate handling a sequence of HTTP status codes (`[429, 503, 200, 404]`) inside Python 3.12.",
        c_input_data="Mock HTTP status sequence & attempt numbers.",
        c_steps=[
            "Write `classify_status(code)` returning `'retry'`, `'ok'`, or `'fail_fast'`.",
            "Write `backoff_seconds(attempt, retry_after=None)` honoring `Retry-After` capped at 60s.",
            "Verify `404` fails fast while `429` & `503` schedule exponential waits.",
        ],
        c_language="python", c_lab_runner="python",
        c_starter_code="def classify_status(code):\n    return 'ok' if code == 200 else 'retry'\nresult = classify_status(404)",
        c_code=(
            "def classify_status(code):\n"
            "    if 200 <= code < 300:\n"
            "        return 'ok'\n"
            "    if code in (429, 500, 502, 503, 504):\n"
            "        return 'retry'\n"
            "    return 'fail_fast'\n"
            "\n"
            "def backoff_seconds(attempt, retry_after=None, cap=60):\n"
            "    if retry_after is not None:\n"
            "        return min(cap, int(retry_after))\n"
            "    return min(cap, 2 ** attempt)\n"
            "\n"
            "statuses = [(200, None), (429, 12), (503, None), (401, None), (404, None)]\n"
            "out = []\n"
            "for idx, (code, ra) in enumerate(statuses):\n"
            "    action = classify_status(code)\n"
            "    wait = backoff_seconds(idx, ra) if action == 'retry' else 0\n"
            "    out.append({'code': code, 'action': action, 'wait_s': wait})\n"
            "result = out\n"
            "for row in out:\n"
            "    print(row)"
        ),
        c_line_by_line=[
            ("if code in (429, 500, 502, 503, 504): return 'retry'", "Only transient throttle/server errors should ever be retried automatically."),
            ("return 'fail_fast'", "Auth (`401/403`), bad payload (`400`), and missing resources (`404`) must abort immediately."),
            ("if retry_after is not None: return min(cap, int(retry_after))", "Always respect provider's explicit `Retry-After` header with an upper cap."),
            ("return min(cap, 2 ** attempt)", "Exponential backoff doubles delay per attempt so overloaded APIs can recover."),
        ],
        c_expected_output="5 dicts: 200→ok(0s), 429→retry(12s), 503→retry(4s), 401→fail_fast(0s), 404→fail_fast(0s).",
        c_validation="Confirm `401` and `404` return `'fail_fast'` and `429` honors `Retry-After=12`.",
        c_solution_explanation="Combining error classification with capped exponential backoff keeps API ingestion resilient without burning rate limits.",
        d_scenarios=["CAIF's `groq_free` returning `403` and cleanly falling back instead of retrying infinitely."],
        d_prod_arch="Token-bucket rate limiter + retry wrapper + secret store + cursor checkpoint table.",
        d_scalability="Bound concurrent workers to API RPM limit (e.g., 4 concurrent requests max).",
        d_reliability="Save cursor only AFTER sink write succeeds so crashes replay safely via MERGE.",
        d_security="Redact `Authorization`, `api_key`, `token` in every log message before writing to disk.",
        d_governance="Comply strictly with API Terms of Service — never bypass rate limits or scrape gated pages.",
        d_monitoring="Alert when 429 ratio > 20% or cursor hasn't advanced for 2 consecutive runs.",
        d_cost="Fail-fast + quota tracking prevents wasted runtime and accidental paid overages.",
        e_failures=[
            {"error": "Worker hangs indefinitely on API call", "symptom": "Job stuck `running` for 14 hours.", "root_cause": "Missing HTTP `timeout=` argument.", "investigation": "Check `httpx`/`requests` calls.", "recovery": "Restart worker; add `(5, 30)` timeout.", "prevention": "Lint check banning HTTP calls without timeout."},
            {"error": "Secret key leaked into log file", "symptom": "API token visible in exception URL.", "root_cause": "Logged raw URL containing `?api_key=...`.", "investigation": "Audit logging middleware.", "recovery": "Rotate compromised key immediately.", "prevention": "Pass keys via header + run regex secret redactor on logs."},
        ],
        f_alternatives=[
            {"option": "Offset Pagination (`page=N`)", "pros": "Simple.", "cons": "Skips/duplicates rows when live inserts happen mid-pull."},
            {"option": "Cursor Pagination (`after=ID`)", "pros": "Consistent snapshot-like paging at high volume.", "cons": "Sequential (harder to parallelize pages)."},
        ],
        f_tech_selection="Use `cursor` pagination when supported; fall back to `updated_at` watermark ranges + `MERGE` deduplication.",
        f_capacity="Throughput = `min(RPM_limit / 60, workers / avg_latency_s) * page_size`.",
        f_perf_tradeoffs="Larger page size cuts HTTP overhead but raises memory per response and timeout risk.",
        f_adr_note="CAIF enforces `redact_secrets_in_text()` across logs and Academy Experience Journal automatically.",
        g_mcqs=[
            {"question": "Which HTTP status code should FAIL FAST instead of retrying?", "options": ["429 Too Many Requests", "503 Service Unavailable", "401 Unauthorized", "502 Bad Gateway"], "answer_index": 2, "explanation": "401 means invalid/missing credentials — retrying sends the same broken key forever."},
            {"question": "Why do engineers add random 'jitter' to exponential backoff?", "options": ["To make logs colorful", "To stop many failing workers from retrying at the exact same instant (thundering herd)", "To bypass API rate limits", "To encrypt requests"], "answer_index": 1, "explanation": "Jitter spreads retry traffic smoothly across the recovery window."},
        ],
        g_coding_task="Extend `classify_status` to handle `408 Request Timeout` as retryable and track cumulative wait seconds.",
        g_debugging_challenge="A pipeline pulls `?page=1..100` from an active orders API while 10 orders/sec are inserted. Explain why some orders appear twice and others are skipped.",
        g_scenario_question="Your API key suddenly hits HTTP 429 from a shared office IP. Outline your investigation & safe recovery steps.",
        g_interviews=[
            {"q": "How do you make paginated REST ingestion idempotent?", "a": "Write batches tagged with cursor checkpoint, advance cursor only after commit, and upsert (`MERGE`) on unique source record ID downstream."},
            {"q": "What headers matter most for API ingestion resilience?", "a": "`Retry-After`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, `ETag`/`If-None-Match` (conditional GET saves bandwidth)."},
        ],
        g_design_challenge="Design an incremental REST extractor for a SaaS CRM with 50 req/min limit and 100-row max page size.",
        caif_source_refs=[
            {"path": "backend/app/providers/secrets_and_policy.py", "why": "Real secret redaction & ₹0 policy enforcement."},
            {"path": "backend/app/providers/intelligence.py", "why": "Real external HTTP discovery & safe error handling."},
        ],
        references=[
            {"title": "HTTP 429 & Retry-After (MDN)", "url": "https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/429", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    build_lesson(
        module_number=3, lesson_number=3,
        slug="m03-l03-validation-testing-pytest-pyspark-bridge",
        title="Data Validation, Automated Testing (`pytest`) & Bridge to PySpark",
        difficulty="intermediate", estimated_minutes=35,
        a_simple=(
            "Checking your pipeline by 'running it once and eyeballing the output' works until your first refactor breaks everything silently. "
            "Automated `pytest` tests prove your transforms handle NULLs, duplicates, Hindi Unicode, and bad dates BEFORE code ever ships."
        ),
        a_definition=(
            "Data Engineering testing combines unit tests (pure Python transforms on tiny in-memory fixtures), contract tests (schema/Pydantic checks), "
            "and integration tests (temp SQLite/DuckDB databases). Separating pure transformation logic from I/O makes tests fast and deterministic."
        ),
        a_why=(
            "If your transform mixes API calls, SQLite writes, and business logic in one function, you can't test it without hitting live servers. "
            "Cleanly tested pure functions scale effortlessly from Python dicts → Pandas/DuckDB → PySpark UDFs/DataFrames."
        ),
        a_analogy=(
            "Airline pilots test every wing flap on the ground with automated checklists before takeoff — never during a storm with 200 passengers."
        ),
        a_where_used=[
            "CAIF has 69+ automated pytest tests covering duration enforcement, Hindi voices, cleanup, router, and Academy!",
            "GitHub Actions CI blocking PR merges when transform tests fail",
        ],
        a_prerequisites=["Module 3 Lessons 1–2."],
        b_architecture=(
            "Follow the Test Pyramid: 70% fast unit tests (edge cases: empty input, NULLs, duplicates, ties) → 20% integration tests "
            "(in-memory DuckDB / SQLite) → 10% end-to-end smoke tests."
        ),
        b_components=[
            "`assert` invariants (output counts, schema keys, sum conservation)",
            "Edge-case fixtures (empty `[]`, `None`, negative amounts, duplicate keys, Unicode)",
            "Monkeypatching (`monkeypatch.setattr`) to simulate 429/outages without internet",
            "Pure transform functions (deterministic output for given input)",
        ],
        b_internal_execution=(
            "In CAIF's own tests (`test_enterprise_academy.py`), `_mem_db()` creates a fresh `sqlite:///:memory:` database per test, "
            "guarantees zero pollution of your live `storage/caif.db`, and runs in milliseconds."
        ),
        b_data_flow="Tiny Synthetic Fixture → Pure Transform / SQL → Assert Expected Output + Edge Cases → Green CI Gate.",
        b_lifecycle=[
            "1. Write test covering happy path.",
            "2. Add edge cases (NULL, empty list, duplicate, Unicode).",
            "3. Add regression test whenever a real bug is fixed (never lose that lesson!).",
            "4. Run suite before every commit or deployment.",
        ],
        b_diagram=(
            "  [  E2E Smoke (10%)   ]   <- Slow, full stack (e.g. Blender test)\n"
            " [ Integration (20%)    ]  <- Temp SQLite / DuckDB\n"
            "[ Unit Tests (70%)       ] <- Pure Python edge cases (<5 ms each!)"
        ),
        c_objective="Write a pure transformation function plus inline unit assertions validating empty inputs, NULL handling, and amount conservation.",
        c_scenario="Verify your `normalize_orders` function handles normal rows, duplicate IDs, NULL customers, and empty input cleanly.",
        c_input_data="Preloaded `events` + synthetic edge-case fixtures.",
        c_steps=[
            "Write `normalize_orders(rows)` with zero external I/O.",
            "Test happy path, duplicate removal, empty list `[]`, and negative amount rejection.",
            "Verify every `assert` passes cleanly.",
        ],
        c_language="python", c_lab_runner="python",
        c_starter_code="def normalize_orders(rows):\n    return []\nresult = normalize_orders([])",
        c_code=(
            "def normalize_orders(rows):\n"
            "    seen = set()\n"
            "    out = []\n"
            "    for r in rows:\n"
            "        if r.get('id') in seen or (r.get('amt') or 0) <= 0:\n"
            "            continue\n"
            "        seen.add(r['id'])\n"
            "        out.append({'id': r['id'], 'cust': r.get('cust') or 'UNKNOWN', 'amt': round(float(r['amt']), 2)})\n"
            "    return out\n"
            "\n"
            "# Unit test assertions:\n"
            "assert normalize_orders([]) == [], 'empty input failed'\n"
            "sample = normalize_orders(events)\n"
            "assert len(sample) == 3, 'dedup failed'\n"
            "assert sample[2]['cust'] == 'UNKNOWN', 'NULL cust failed'\n"
            "assert normalize_orders([{'id': 9, 'cust': 'C9', 'amt': -50}]) == [], 'negative amt leaked!'\n"
            "result = {'tests_passed': 4, 'sample_count': len(sample)}\n"
            "print('ALL 4 UNIT ASSERTIONS PASSED:', result)"
        ),
        c_line_by_line=[
            ("def normalize_orders(rows):", "Pure function: no DB, no network, no clock — 100% deterministic."),
            ("if r.get('id') in seen or (r.get('amt') or 0) <= 0:", "Guards both duplicates and invalid non-positive/missing amounts."),
            ("assert normalize_orders([]) == []", "Verifies zero-row batches don't raise IndexError or ZeroDivisionError."),
            ("assert normalize_orders([{'id': 9, ... -50}]) == []", "Regression test locking out corrupt negative values permanently."),
        ],
        c_expected_output="`ALL 4 UNIT ASSERTIONS PASSED: {'tests_passed': 4, 'sample_count': 3}`.",
        c_validation="Every `assert` executes silently with zero `AssertionError`.",
        c_solution_explanation="Small deterministic unit tests catch 80% of pipeline bugs in milliseconds before spinning up clusters or cloud compute.",
        d_scenarios=["CAIF regression tests (`test_duration_enforcement.py`, `test_enterprise_academy.py`) blocking regressions automatically."],
        d_prod_arch="Pre-commit / GitHub Actions running `pytest` + linter + schema diff before deploying ADF/Databricks jobs.",
        d_scalability="Fast unit tests let large teams ship daily without breaking shared tables.",
        d_reliability="Every resolved production incident gets a permanent regression test so it can never recur silently.",
        d_security="Use synthetic fake PII in fixtures — never check real customer dumps into Git.",
        d_governance="Automated contract tests prove schema compatibility before merging.",
        d_monitoring="Track test pass rate and coverage on critical transformation modules.",
        d_cost="Catching a bad transform in a 5ms local test avoids hours of broken cloud cluster reruns.",
        e_failures=[
            {"error": "Flaky test passing sometimes, failing sometimes", "symptom": "CI fails randomly.", "root_cause": "Test depends on live internet, current wall-clock time, or unordered set.", "investigation": "Run test 5x offline.", "recovery": "Inject fixed clocks/fixtures & mock network.", "prevention": "Strict unit-test isolation."},
            {"error": "Tests accidentally wrote into production DB", "symptom": "Fake rows appear in live UI.", "root_cause": "Test reused default DB path instead of `:memory:` or temp dir.", "investigation": "Inspect pytest fixtures.", "recovery": "Delete test rows & isolate fixture.", "prevention": "Override DB URL to temp file inside `conftest.py`."},
        ],
        f_alternatives=[
            {"option": "Manual QA only", "pros": "Zero setup.", "cons": "Slow, misses edge cases, regresses on every edit."},
            {"option": "Automated `pytest` + DQ gates", "pros": "Repeatable, fast, catches regressions immediately.", "cons": "Requires separating pure logic from I/O."},
        ],
        f_tech_selection="Use `pytest` for Python/PySpark transforms; use `dbt test` / Great Expectations / SQL assertions for table-level data checks.",
        f_capacity="Run unit suite on every PR (<30s); run heavy integration/render tests nightly or on release tags.",
        f_perf_tradeoffs="Over-mocking hides real SQL dialect bugs — pair unit tests with a few real DuckDB/SQLite integration tests.",
        f_adr_note="CAIF follows this exact strategy: fast isolated `:memory:` tests run in 5s while full Blender integration tests run separately.",
        g_mcqs=[
            {"question": "Why should transformation logic live in pure functions separate from API/DB calls?", "options": ["Python forbids mixing them", "Pure functions are deterministic, fast to unit-test with tiny fixtures, and reusable across engines", "To make files longer", "To bypass SQL"], "answer_index": 1, "explanation": "Purity removes flakiness and enables instant testing without external services or credentials."},
            {"question": "What should you ALWAYS add immediately after fixing a production data bug?", "options": ["A longer Slack message", "A permanent regression test reproducing the exact bug condition", "More comments only", "Disable logging"], "answer_index": 1, "explanation": "A regression test prevents the exact failure from silently returning during future edits."},
        ],
        g_coding_task="Add a 5th `assert` testing missing `'amt'` key (`{'id': 10, 'cust': 'C1'}`) without raising KeyError.",
        g_debugging_challenge="A unit test passes on Mac/Linux but fails on Windows with `PermissionError: [WinError 32]` on a temp SQLite file. Why?",
        g_scenario_question="How do you test a PySpark transformation in CI without paying for an Azure Databricks cluster?",
        g_interviews=[
            {"q": "How do you test data pipelines effectively?", "a": "Combine unit tests on pure transform logic (edge cases: NULLs, dupes, skew, empty), contract/schema checks, in-memory SQL/Spark integration tests, and production DQ reconciliation gates."},
            {"q": "What is monkeypatching/mocking and when should you avoid it?", "a": "Replacing external dependencies (HTTP, clock, cloud APIs) in tests for determinism. Avoid mocking the core SQL/transform logic itself or bugs slip through."},
        ],
        g_design_challenge="Design a CI test matrix for a banking ETL repo covering Python unit tests, DuckDB SQL checks, and secrets scanning.",
        caif_source_refs=[
            {"path": "backend/tests/test_enterprise_academy.py", "why": "Real isolated `:memory:` pytest suite demonstrating dedup, security, and validation tests."},
            {"path": "backend/tests/test_duration_enforcement.py", "why": "Real regression tests locking down a solved CAIF production bug."},
        ],
        references=[
            {"title": "pytest Official Documentation", "url": "https://docs.pytest.org/", "version": "9.2.0", "verified": "2026-12-28"},
        ],
    ),

    # ------------------------------------------------------------------
    # MODULE 4: ENTERPRISE DATA ARCHITECTURE
    # ------------------------------------------------------------------
    build_lesson(
        module_number=4, lesson_number=1,
        slug="m04-l01-medallion-schema-evolution",
        title="Medallion Architecture (Bronze / Silver / Gold) & Schema Evolution",
        difficulty="intermediate", estimated_minutes=35,
        a_simple=(
            "Medallion Architecture organizes a Lakehouse into three clean quality zones: **Bronze** (raw exact copy of what arrived), "
            "**Silver** (cleaned, deduplicated, typed, joined), and **Gold** (business-ready aggregates & star schemas for dashboards and AI)."
        ),
        a_definition=(
            "Medallion (Multi-hop) Architecture progressively refines data quality and structure while maintaining full lineage and replayability. "
            "Schema Evolution safely accommodates upstream changes (new optional column) without breaking downstream tables; "
            "Schema Enforcement blocks unexpected destructive changes (wrong type, missing PK)."
        ),
        a_why=(
            "Without layered zones, every analyst cleans the same dirty JSON differently — producing 5 conflicting versions of 'monthly revenue'. "
            "Bronze guarantees you never lose raw evidence; Silver provides one trusted company truth; Gold optimizes dashboard speed."
        ),
        a_analogy=(
            "Water purification plant: Bronze = river intake water (raw, muddy, keep it for testing). "
            "Silver = filtered clean drinking water (safe for everyone). Gold = bottled mineral water customized for specific shelves."
        ),
        a_where_used=["Azure Databricks Lakehouse standard", "dbt staging/intermediate/mart layers", "Enterprise banking/retail data platforms"],
        a_prerequisites=["Module 1 (ELT, Lakehouse) and Module 2 (SQL)."],
        b_architecture=(
            "Each layer owns a clear contract: Bronze stores append-only raw payloads + `_ingested_at`, `_source_file`. "
            "Silver enforces schema, deduplicates, joins reference data, masks PII. Gold models business KPIs (facts/dimensions, ML features)."
        ),
        b_components=["Bronze (raw immutable)", "Silver (conformed/validated/SCD2)", "Gold (aggregated/star schema)", "Quarantine Zone", "Schema Registry / Contract"],
        b_internal_execution=(
            "Additive evolution (new nullable column `discount_code`) can auto-merge safely (`mergeSchema=true`). "
            "Breaking changes (renaming `amt` → `total_amt`, changing `int` → `string`) must fail schema enforcement and trigger explicit versioned migration."
        ),
        b_data_flow="Sources → Bronze (append-only) → [Enforce + Dedup] → Silver (clean entities) → [Aggregate/Model] → Gold (BI/ML/AI).",
        b_lifecycle=["1. Land untouched raw + audit columns in Bronze.", "2. Deduplicate, cast, mask PII into Silver.", "3. Model business marts in Gold.", "4. Version breaking schema changes explicitly."],
        b_diagram=(
            "[Sources] --> [BRONZE: Raw Append-Only + _ingested_at]\n"
            "                     |\n"
            "         (Schema Enforce + Dedup + PII Mask)\n"
            "                     v\n"
            "            [SILVER: Trusted Clean Entities]\n"
            "                     |\n"
            "         (Business Logic + Aggregates / Star)\n"
            "                     v\n"
            "             [GOLD: BI / ML / GenAI Ready]"
        ),
        c_objective="Trace raw → Silver → Gold transformation inside DuckDB SQL keeping strict layer separation and audit metrics.",
        c_scenario="Build a 3-layer CTE pipeline representing Bronze, Silver, and Gold over `orders` + `customers`.",
        c_input_data="Preloaded DuckDB tables `orders` and `customers`.",
        c_steps=["Bronze CTE selects raw columns plus constant `'raw_orders'` source tag.", "Silver CTE filters `PAID`, normalizes NULLs, joins active customer.", "Gold CTE computes segment revenue and average order value."],
        c_language="sql", c_lab_runner="sql",
        c_starter_code="WITH bronze AS (SELECT * FROM orders) SELECT COUNT(*) FROM bronze",
        c_code=(
            "WITH bronze AS (\n"
            "  SELECT order_id, customer_id, amount, status, created_at, 'pos_raw' AS _source\n"
            "  FROM orders\n"
            "),\n"
            "silver AS (\n"
            "  SELECT b.order_id,\n"
            "         COALESCE(b.customer_id, 'UNKNOWN') AS customer_id,\n"
            "         COALESCE(c.segment, 'Unassigned') AS segment,\n"
            "         b.amount,\n"
            "         b.created_at\n"
            "  FROM bronze b\n"
            "  LEFT JOIN customers c ON b.customer_id = c.customer_id AND c.is_current = true\n"
            "  WHERE b.status = 'PAID'\n"
            "),\n"
            "gold AS (\n"
            "  SELECT segment,\n"
            "         COUNT(*) AS orders_cnt,\n"
            "         ROUND(SUM(amount), 2) AS revenue,\n"
            "         ROUND(AVG(amount), 2) AS avg_order_val\n"
            "  FROM silver\n"
            "  GROUP BY segment\n"
            ")\n"
            "SELECT * FROM gold ORDER BY revenue DESC"
        ),
        c_line_by_line=[
            ("'pos_raw' AS _source", "Bronze always attaches provenance metadata so bugs trace straight back to the source."),
            ("WHERE b.status = 'PAID' ... is_current = true", "Silver encapsulates business cleaning once so every downstream Gold mart agrees."),
            ("ROUND(AVG(amount), 2) AS avg_order_val", "Gold precomputes KPIs tailored to executive BI consumption."),
        ],
        c_expected_output="4 Gold segment rows with `orders_cnt`, `revenue`, and `avg_order_val`.",
        c_validation="Sum of `revenue` matches raw PAID total (`19270.0`).",
        c_solution_explanation="Layer separation stops every team from inventing conflicting definitions of `revenue`.",
        d_scenarios=["Multi-country retailer unifying Shopify, ERP, and POS into one governed Silver schema."],
        d_prod_arch="Separate ADLS containers/schemas per Medallion layer with distinct RBAC permissions.",
        d_scalability="Incremental processing from Bronze → Silver skips already-processed batches using watermarks or Delta CDF.",
        d_reliability="If Gold logic changes, rebuild Gold from Silver in minutes without touching sources.",
        d_security="Lock Bronze to ingestion service principals; mask PII inside Silver; expose Gold broadly to BI.",
        d_governance="One catalog namespace per layer (`prod.bronze`, `prod.silver`, `prod.gold`).",
        d_monitoring="Track row-drop ratio between Bronze → Silver and SLA freshness of Gold.",
        d_cost="Skip unnecessary full refreshes — keep Bronze retention tuned (e.g., 90d hot, 7y cool archive).",
        e_failures=[
            {"error": "Analysts querying Bronze directly", "symptom": "Wrong KPIs with duplicates & PII leaked.", "root_cause": "Gold missing needed columns, Bronze left readable.", "investigation": "Check query audit logs.", "recovery": "Expose missing fields properly in Silver/Gold; revoke BI access on Bronze.", "prevention": "RBAC separation by layer."},
            {"error": "Silent breaking schema change (`mergeSchema` abused)", "symptom": "Column type silently widened breaking BI.", "root_cause": "Enabled blind `mergeSchema` on every write.", "investigation": "Check `DESCRIBE HISTORY` schema diffs.", "recovery": "Revert via Time Travel & fix producer contract.", "prevention": "Restrict auto-evolution to additive nullable columns only."},
        ],
        f_alternatives=[
            {"option": "Single Flat Table", "pros": "Fast prototype.", "cons": "No replayability, duplicated cleanup, poor governance."},
            {"option": "Medallion (Bronze/Silver/Gold)", "pros": "Clear ownership, replayable, governed.", "cons": "3x metadata/storage footprint if not lifecycle-managed."},
        ],
        f_tech_selection="Use Medallion as default enterprise blueprint; collapse Silver/Gold only for tiny throwaway experiments.",
        f_capacity="Plan storage ≈ Raw × 1.0 (Bronze) + 0.8 (Silver dedup) + 0.3 (Gold aggregates) × retention.",
        f_perf_tradeoffs="More intermediate hops raise end-to-end latency slightly; combine with streaming/views when needed.",
        f_adr_note="Keep Bronze immutable so mistakes downstream never destroy source truth.",
        g_mcqs=[
            {"question": "Which Medallion layer should hold the unmodified raw payload plus `_ingested_at`?", "options": ["Gold", "Silver", "Bronze", "BI Cache"], "answer_index": 2, "explanation": "Bronze preserves raw source fidelity so downstream transforms can always be replayed."},
            {"question": "Which schema change is safe for automatic evolution?", "options": ["Renaming `user_id` to `uid`", "Changing `amount` from DECIMAL to STRING", "Adding a new nullable column `coupon_code`", "Dropping a primary key column"], "answer_index": 2, "explanation": "Additive nullable columns stay backward-compatible for existing readers."},
        ],
        g_coding_task="Add a `net_vs_gross_pct` KPI column into the Gold CTE by comparing paid vs total orders.",
        g_debugging_challenge="Explain why letting Power BI connect straight to Bronze breaks both governance and metric consistency.",
        g_scenario_question="Upstream API renames `customer_email` to `email`. How do you roll out the change with zero downtime?",
        g_interviews=[
            {"q": "Explain Bronze, Silver, and Gold responsibilities and who has access to each.", "a": "Bronze: raw append-only (engineers/ingestion SP only). Silver: cleaned, deduped, PII-masked (data engineers & scientists). Gold: aggregated/modeled business KPIs (BI analysts & apps)."},
            {"q": "How does schema enforcement differ from schema evolution?", "a": "Enforcement rejects incompatible writes; evolution safely admits compatible changes (e.g., new nullable columns) without breaking existing queries."},
        ],
        g_design_challenge="Design the Medallion schema naming, RBAC roles, and retention tiers for a 10 TB retail lakehouse.",
        caif_source_refs=[
            {"path": "backend/app/database/models.py", "why": "Normalized operational tables vs derived analytics/journal tables (`engineering_experiences`)."},
        ],
        references=[
            {"title": "Databricks Medallion Architecture", "url": "https://learn.microsoft.com/azure/databricks/lakehouse/medallion", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    build_lesson(
        module_number=4, lesson_number=2,
        slug="m04-l02-star-snowflake-datavault",
        title="Dimensional Modelling: Star Schema, Snowflake & Data Vault 2.0",
        difficulty="intermediate", estimated_minutes=35,
        a_simple=(
            "Dashboards love **Star Schemas**: one big numeric **Fact** table (`sales`) surrounded by descriptive **Dimension** tables "
            "(`customer`, `product`, `date`, `store`). Snowflake normalizes dimensions further; Data Vault 2.0 maximizes auditability "
            "when merging dozens of constantly changing enterprise source systems."
        ),
        a_definition=(
            "Star Schema uses surrogate keys linking a grain-defined Fact table directly to denormalized Dimensions (fewer joins, fastest BI). "
            "Snowflake Schema normalizes Dimensions into sub-tables (less redundancy, extra joins). "
            "Data Vault 2.0 decomposes Raw Enterprise data into Hubs (business keys), Links (relationships), and Satellites (versioned attributes)."
        ),
        a_why=(
            "BI tools like Power BI generate dozens of SQL joins per click — Star Schema cuts join depth to 1 hop and prevents fan-out traps. "
            "Conversely, regulated European/banking warehouses use Data Vault in Silver to ingest 40 sources in parallel without ever modifying existing tables."
        ),
        a_analogy=(
            "Star Schema = a ready-to-serve bento box (everything one click away). "
            "Snowflake = nested storage jars saving shelf space. "
            "Data Vault = numbered modular museum drawers keeping every source's original history untouched."
        ),
        a_where_used=["Gold BI marts (Star Schema)", "Complex banking/insurance integration layers (Data Vault → Star Gold)"],
        a_prerequisites=["Module 1 Lesson 3 (grain) and Module 2 (JOINs)."],
        b_architecture="Fact table stores foreign surrogate keys + additive numeric measures (`qty`, `revenue`). Dimensions store descriptive text (`segment`, `city`). Data Vault uses hash keys (`MD5/SHA256`) so Hubs/Links/Satellites load independently in parallel.",
        b_components=["Fact Table (Events/Snapshots)", "Dimension Table (Context/SCD)", "Surrogate Keys (`INT`/`HASH`)", "Conformed Dimensions (shared `dim_date`)", "Hubs / Links / Satellites (Data Vault)"],
        b_internal_execution="Star joins allow columnar engines to build compact broadcast hash tables of Dimensions in RAM, probing the large Fact table in one streaming pass.",
        b_data_flow="Silver → [Star Schema (Gold BI)] | OR | Sources → Data Vault (Integration) → Star Schema (Gold BI).",
        b_lifecycle=["1. Pick business process.", "2. Declare grain.", "3. Identify Dimensions.", "4. Identify numeric Facts.", "5. Generate surrogate keys & link."],
        b_diagram=(
            "       [dim_customer]     [dim_date]\n"
            "              \\            /\n"
            "  [dim_store] -- [fact_orders] -- [dim_product]\n"
            "                 (grain: 1 row/order line)"
        ),
        c_objective="Assemble a Star Schema revenue slice (`dim_customer` + `dim_date` logic + `fact_orders`) inside DuckDB SQL.",
        c_scenario="Compute daily paid revenue sliced by customer city and segment using surrogate-style dimension attributes.",
        c_input_data="Preloaded DuckDB tables `orders` (fact) and `customers` (dim).",
        c_steps=["Join `fact` orders to active `dim` customers.", "Extract calendar attributes (`year`, `month`) cleanly.", "Aggregate numeric measures (`order_cnt`, `gross_amt`)."],
        c_language="sql", c_lab_runner="sql",
        c_starter_code="SELECT created_at, COUNT(*) FROM orders GROUP BY 1",
        c_code=(
            "SELECT STRFTIME(o.created_at, '%Y-%m') AS order_month,\n"
            "       COALESCE(c.city, 'UNKNOWN') AS city,\n"
            "       COALESCE(c.segment, 'Unassigned') AS segment,\n"
            "       COUNT(o.order_id) AS order_cnt,\n"
            "       ROUND(SUM(o.amount), 2) AS gross_revenue\n"
            "FROM orders o\n"
            "LEFT JOIN customers c ON o.customer_id = c.customer_id AND c.is_current = true\n"
            "WHERE o.status = 'PAID'\n"
            "GROUP BY 1, 2, 3\n"
            "ORDER BY gross_revenue DESC"
        ),
        c_line_by_line=[
            ("STRFTIME(o.created_at, '%Y-%m')", "Simulates `dim_date.year_month` calendar rollup attribute."),
            ("COALESCE(c.city, 'UNKNOWN')", "Conformed 'Unknown Member' row prevents missing keys from disappearing on BI charts."),
            ("COUNT(o.order_id) / SUM(o.amount)", "Additive numeric measures stored at the fact grain."),
        ],
        c_expected_output="5 grouped rows across `order_month='2026-01'`, city, and segment totaling `19270.0`.",
        c_validation="Every fact row appears in exactly one `(order_month, city, segment)` bucket.",
        c_solution_explanation="Flat, 1-hop Star joins let BI dashboards slice across any combination of dimensions fast and accurately.",
        d_scenarios=["Enterprise Power BI semantic models serving 500+ executives."],
        d_prod_arch="Data Vault in Silver (only for huge multi-source regulated firms) feeding Star Schema marts in Gold.",
        d_scalability="Fact tables partition by date; dimensions stay tiny and broadcast-friendly.",
        d_reliability="Conformed 'Unknown' dimension key (`SK = -1`) handles late-arriving dimensions cleanly.",
        d_security="Apply Row-Level Security (RLS) directly on `dim_region` or `dim_store`.",
        d_governance="Shared `dim_date` and `dim_customer` ensure Sales and Finance match identically.",
        d_monitoring="Check % of fact rows mapped to `SK = -1` (late-arriving dimension rate).",
        d_cost="Star Schema reduces BI join compute drastically vs heavily normalized 3NF schemas.",
        e_failures=[
            {"error": "Non-additive metric summed wrong (`SUM(conversion_rate)`)", "symptom": "KPI shows 420% conversion rate.", "root_cause": "Averaged/summed percentages instead of storing raw numerator & denominator.", "investigation": "Inspect fact metric definitions.", "recovery": "Store `orders` & `sessions`; compute ratio in BI.", "prevention": "Flag non-additive/semi-additive facts in schema review."},
        ],
        f_alternatives=[
            {"option": "Star Schema", "pros": "Fastest BI, easiest for analysts.", "cons": "Some dimension text duplication."},
            {"option": "Snowflake Schema", "pros": "Saves dimension space.", "cons": "Extra joins slow BI."},
            {"option": "Data Vault 2.0", "pros": "Parallel ingestion, full auditability.", "cons": "High modeling complexity; usually still needs Star Gold layer for BI."},
        ],
        f_tech_selection="Default to Star Schema in Gold; add Data Vault ONLY when integrating 10+ volatile regulated source systems.",
        f_capacity="Dimensions stay < 1% of fact storage on disk; never over-normalize to save kilobytes.",
        f_perf_tradeoffs="Denormalizing one wide OBT (One Big Table) speeds single-table SQL engines (BigQuery/ClickHouse) but complicates SCD2 updates.",
        f_adr_note="Keep OLTP normalized (3NF) and OLAP analytical serving denormalized (Star).",
        g_mcqs=[
            {"question": "Why should a Fact table use surrogate keys + an 'Unknown' (-1) dimension row?", "options": ["To confuse analysts", "To stay decoupled from source key resets and preserve fact rows when dimensions arrive late", "Because SQL requires negative IDs", "To encrypt names"], "answer_index": 1, "explanation": "Surrogate keys survive source migrations and SK=-1 ensures late-arriving dimensions never drop revenue."},
            {"question": "When is Data Vault 2.0 most justified?", "options": ["A 2-table startup app", "Integrating dozens of volatile regulated sources requiring full audit history and parallel loading", "Static CSV plotting", "Local scripts"], "answer_index": 1, "explanation": "Data Vault shines for enterprise multi-source agility and auditability, not simple dashboards."},
        ],
        g_coding_task="Convert the query above to filter only `city IN ('Mumbai', 'Pune')` while preserving KPI accuracy.",
        g_debugging_challenge="Why can't you safely sum `account_balance` across days (semi-additive fact) the same way you sum `order_amount`?",
        g_scenario_question="Choose between Star Schema, Snowflake Schema, and One Big Table (OBT) for a Power BI finance dashboard.",
        g_interviews=[
            {"q": "Difference between Star Schema and Snowflake Schema?", "a": "Star keeps dimensions denormalized (1 join hop, faster BI). Snowflake normalizes dimensions into sub-tables (less redundancy, more joins)."},
            {"q": "Name the 3 core tables of Data Vault 2.0.", "a": "Hubs (unique business keys), Links (many-to-many relationships), Satellites (versioned descriptive attributes/history)."},
        ],
        g_design_challenge="Sketch a Star Schema for a YouTube creator analytics warehouse (channel, video, playlist, date, daily metrics).",
        caif_source_refs=[
            {"path": "backend/app/database/models.py", "why": "`AnalyticsRecord` & `ContentProject` show operational fact/entity separation."},
        ],
        references=[
            {"title": "Azure Dimensional Modelling Guide", "url": "https://learn.microsoft.com/azure/architecture/data-guide/relational-data/dimensional-modeling", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    build_lesson(
        module_number=4, lesson_number=3,
        slug="m04-l03-cdc-data-contracts-lineage",
        title="CDC, Data Contracts & End-to-End Lineage",
        difficulty="advanced", estimated_minutes=35,
        a_simple=(
            "Full daily table dumps waste bandwidth and miss deletes! **Change Data Capture (CDC)** reads only inserts, updates, and deletes "
            "directly from the database's transaction log. **Data Contracts** are formal agreements between app teams and data teams so "
            "nobody silently breaks a production pipeline with a Friday deploy."
        ),
        a_definition=(
            "Log-based CDC (Debezium, Azure SQL CDC) streams committed WAL/binlog mutations (`op: c/u/d`, before/after images, LSN) with near-zero impact on OLTP queries. "
            "A Data Contract specifies schema, types, grain, SLA freshness, ownership, and deprecation windows as machine-checked code."
        ),
        a_why=(
            "Query-based polling (`WHERE updated_at > last_ts`) completely misses **hard DELETEs** and adds load to OLTP! "
            "And 70% of data-platform outages come from unannounced upstream app schema changes — Data Contracts stop breaking deploys in CI."
        ),
        a_analogy=(
            "Polling is calling a warehouse every hour asking 'what's new?' (you never hear what got thrown away!). "
            "Log-based CDC is automatically receiving a carbon copy of every receipt added, edited, or voided. "
            "A Data Contract is a lease agreement stating neither side changes the locks without 30 days' notice."
        ),
        a_where_used=["Zero-downtime database replication to Lakehouse", "Capturing deletes for GDPR 'right to be forgotten'", "Enterprise platform governance"],
        a_prerequisites=["Module 1 (lifecycle) and Module 2 (SCD2)."],
        b_architecture="Source OLTP WAL/Binlog → Debezium / Cloud CDC → Kafka/Event Hubs → Bronze CDC Events (`op`, `ts`, `lsn`) → Silver `MERGE`/SCD2.",
        b_components=["Transaction Log (WAL/Binlog)", "CDC Connector", "Tombstone / Delete Marker (`op='d'`)", "LSN / Commit Offset", "Contract YAML + CI Validator"],
        b_internal_execution="Out-of-order CDC messages (`UPDATE` arrives before `INSERT`) must be resolved by sorting on source **LSN (Log Sequence Number)** or commit timestamp — NEVER ingestion arrival time!",
        b_data_flow="OLTP Commit → WAL Entry → CDC Envelope `{op:'u', after:{...}, lsn:402}` → Stream → Silver Atomic `MERGE`.",
        b_lifecycle=["1. Initial snapshot load (consistent LSN baseline).", "2. Stream ongoing `c/u/d` mutations from that exact LSN.", "3. Apply idempotently via `MERGE`.", "4. Propagate hard deletes / GDPR erasures."],
        b_diagram=(
            "[OLTP WAL] --> [CDC (Debezium)] --> {op:'c'|'u'|'d', lsn, after}\n"
            "                                            |\n"
            "                                  [Silver MERGE / SCD2]\n"
            "                              (respects LSN, catches DELETEs!)"
        ),
        c_objective="Simulate resolving out-of-order CDC mutations (`c`, `u`, `d`) per business key using source `lsn` in Python 3.12.",
        c_scenario="Three CDC events for key `C1` arrived out of order (update lsn=105, insert lsn=101, delete lsn=109). Reconstruct exact final truth.",
        c_input_data="Mock CDC envelope list inside the snippet.",
        c_steps=["Sort CDC events per key by `lsn` ascending.", "Apply `c`/`u` as upsert and `d` as tombstone/removal.", "Verify final live state matches highest `lsn` regardless of arrival order."],
        c_language="python", c_lab_runner="python",
        c_starter_code="cdc = [{'key':'C1','op':'u','lsn':105,'tier':'Gold'},{'key':'C1','op':'c','lsn':101,'tier':'Free'}]\nresult = cdc",
        c_code=(
            "cdc = [\n"
            "    {'key': 'C1', 'op': 'u', 'lsn': 105, 'tier': 'Gold'},\n"
            "    {'key': 'C1', 'op': 'c', 'lsn': 101, 'tier': 'Free'},\n"
            "    {'key': 'C1', 'op': 'd', 'lsn': 109, 'tier': None},\n"
            "    {'key': 'C2', 'op': 'c', 'lsn': 102, 'tier': 'Silver'},\n"
            "    {'key': 'C2', 'op': 'u', 'lsn': 108, 'tier': 'Platinum'},\n"
            "]\n"
            "latest = {}\n"
            "for ev in sorted(cdc, key=lambda x: x['lsn']):\n"
            "    if ev['op'] == 'd':\n"
            "        latest.pop(ev['key'], None)\n"
            "    else:\n"
            "        latest[ev['key']] = {'tier': ev['tier'], 'lsn': ev['lsn']}\n"
            "result = latest\n"
            "print('RECONSTRUCTED CURRENT STATE:', result)"
        ),
        c_line_by_line=[
            ("sorted(cdc, key=lambda x: x['lsn'])", "Reorders mutations by source commit position, curing network arrival reordering."),
            ("if ev['op'] == 'd': latest.pop(...)", "Processes hard DELETE accurately — impossible with basic `updated_at` polling!"),
            ("latest[ev['key']] = ...", "Idempotent upsert ensures replaying the exact same CDC envelope produces identical state."),
        ],
        c_expected_output="`RECONSTRUCTED CURRENT STATE: {'C2': {'tier': 'Platinum', 'lsn': 108}}` (`C1` cleanly deleted).",
        c_validation="Confirm `C1` is absent and `C2` has `tier == 'Platinum'`.",
        c_solution_explanation="Using source commit order (`lsn`) + explicit delete handling makes CDC replication accurate and replay-safe.",
        d_scenarios=["GDPR deletion propagation across Bronze/Silver/Gold/Vector stores within legal SLA."],
        d_prod_arch="Debezium/Azure CDC → Kafka/Event Hubs → Delta Lake CDF → OpenLineage/Unity Catalog lineage.",
        d_scalability="CDC captures millions of OLTP ops/sec with minimal CPU overhead vs heavy polling queries.",
        d_reliability="Watch WAL disk retention! If a CDC connector stays down too long, source DB can purge needed logs forcing full re-snapshot.",
        d_security="Encrypt CDC topics in transit; redact sensitive columns before exposing outside restricted Bronze.",
        d_governance="Versioned YAML Data Contracts enforce PR approval from downstream consumers before breaking changes.",
        d_monitoring="Alert immediately on CDC connector lag & WAL disk-usage spikes.",
        d_cost="Eliminates massive redundant nightly full-table extracts.",
        e_failures=[
            {"error": "WAL/binlog disk filled source OLTP DB to 100%", "symptom": "Primary app crashes.", "root_cause": "CDC replication slot paused/dead held logs indefinitely.", "investigation": "Check `pg_replication_slots`.", "recovery": "Restart consumer or drop dead slot (plan re-snapshot).", "prevention": "Monitor slot lag & max WAL cap."},
            {"error": "Deleted rows stay alive forever in warehouse", "symptom": "Customer deleted account yet stays in analytics.", "root_cause": "Used `WHERE updated_at > @wm` polling instead of CDC.", "investigation": "Compare source vs target PKs.", "recovery": "Switch to log-based CDC or soft-delete `is_deleted` flag.", "prevention": "Contract explicitly states delete semantics."},
        ],
        f_alternatives=[
            {"option": "Timestamp Polling", "pros": "Zero DB setup.", "cons": "Misses hard deletes, adds read load, clock-skew gaps."},
            {"option": "Log-based CDC", "pros": "Captures deletes, near-real-time, minimal OLTP load.", "cons": "Needs WAL slot monitoring & snapshot bootstrap."},
        ],
        f_tech_selection="Use log-based CDC for core transactional DBs; use timestamp/cursor polling only for SaaS APIs without CDC.",
        f_capacity="Estimate daily changed-row % (typically 1–5% of table) plus spike peak during bulk app backfills.",
        f_perf_tradeoffs="Micro-batching CDC merges reduces small-file churn while keeping lag under 1–2 min.",
        f_adr_note="Contracts treat breaking schema changes as software-API breaking changes requiring major-version migration.",
        g_mcqs=[
            {"question": "What major event does `WHERE updated_at > last_run` timestamp polling completely miss?", "options": ["Inserts", "Hard DELETEs", "Numeric updates", "String updates"], "answer_index": 1, "explanation": "Once a row is hard-deleted, it no longer exists for a SELECT polling query to see."},
            {"question": "Which field guarantees true ordering when CDC messages arrive out of order?", "options": ["Ingestion wall-clock time", "Consumer thread ID", "Source Log Sequence Number (LSN) / commit seq", "Alphabetical key"], "answer_index": 2, "explanation": "LSN reflects exact commit order at the source database regardless of network delays."},
        ],
        g_coding_task="Modify the snippet to keep tombstones (`{'deleted': True, 'lsn': ...}`) instead of popping keys — mimicking SCD2/soft-delete retention.",
        g_debugging_challenge="Explain what happens if a Postgres replication slot stays abandoned for 2 weeks on a busy DB.",
        g_scenario_question="Draft a YAML Data Contract block for an `orders` table (owner, SLA, PK, breaking-change policy).",
        g_interviews=[
            {"q": "Compare timestamp polling, trigger-based CDC, and log-based CDC.", "a": "Polling adds OLTP load & misses deletes. Trigger CDC hurts OLTP write latency. Log-based CDC reads WAL asynchronously — lowest overhead, catches deletes, preserves commit order."},
            {"q": "What is OpenLineage?", "a": "An open standard for emitting runtime lineage metadata (inputs, outputs, schemas, job run status) across Spark, Airflow, dbt, and catalogs."},
        ],
        g_design_challenge="Design an end-to-end CDC pipeline handling initial 200M-row snapshot + zero-gap switch to continuous WAL streaming.",
        caif_source_refs=[
            {"path": "backend/app/services/academy_service.py", "why": "Captures CAIF runtime lineage & experiences into `engineering_experiences`."},
        ],
        references=[
            {"title": "Debezium CDC Architecture", "url": "https://debezium.io/documentation/reference/stable/architecture.html", "version": "stable", "verified": "2026-12-28"},
        ],
    ),
]

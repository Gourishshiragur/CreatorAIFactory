"""Architect Academy Extensions — Levels 1–6 Path, Cross-Cloud Matrix, 8 Case Studies,
Live CAIF Read-Only Pipeline Explorer, 7-Role AI Architect Mentor & Interview Bank.

Preserves all existing 24 modules, 58 lessons, IDs, progress rows, DuckDB/Python labs,
and incidents. Zero paid APIs; clearly distinguishes real local execution vs conceptual
cloud learning & simulations.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.database.models import (
    AcademyIncident,
    AcademyLesson,
    AcademyLessonProgress,
    AcademyModule,
    AcademyProgress,
    AgentExecution,
    AnalyticsRecord,
    AuditLog,
    ContentIdea,
    ContentProject,
    EngineeringExperience,
    MediaAsset,
    ProductionJob,
    PublishingRecord,
    QualityReport,
    SimulationAttempt,
)

# ---------------------------------------------------------------------------
# PHASE 2: LEVELS 1–6 PROFESSIONAL LEARNING PATH (mapped over existing M01–M24)
# ---------------------------------------------------------------------------

LEARNING_PATH_LEVELS: list[dict[str, Any]] = [
    {
        "level_number": 1,
        "slug": "level-1-foundations",
        "title": "Level 1: Data Engineering Foundations",
        "target_role": "Junior Data Engineer",
        "module_numbers": [1, 2, 3],
        "core_topics": [
            "Data lifecycle, structured / semi-structured / unstructured data",
            "Databases vs file formats (CSV, JSON, Parquet, Avro) & APIs",
            "Batch vs streaming, ETL vs ELT, Warehouses vs Data Lakes vs Lakehouses",
            "SQL fundamentals, Python fundamentals, Git & development practices",
        ],
        "practical_milestone": "Query the DuckDB Orders/SCD2 dataset and complete a Python deduplication lab.",
        "cloud_execution_note": "100% locally executable via DuckDB + Python 3.12.",
    },
    {
        "level_number": 2,
        "slug": "level-2-programming-processing",
        "title": "Level 2: Programming & Distributed Data Processing",
        "target_role": "Data Engineer",
        "module_numbers": [2, 3, 8],
        "core_topics": [
            "Advanced SQL: Joins, Subqueries, CTEs, Window Functions, EXPLAIN execution plans",
            "Python file processing (JSON/CSV/Parquet/Avro concepts), schema validation",
            "PySpark: DataFrames, Spark SQL, RDD fundamentals, transformations vs actions",
            "Lazy evaluation, narrow vs wide transformations, shuffles, partitioning, memory tuning",
        ],
        "practical_milestone": "Run window-function + EXPLAIN SQL queries & analyze Spark skew math in the simulator.",
        "cloud_execution_note": "SQL/Python run locally; PySpark cluster execution is conceptual/simulated (no JVM installed locally).",
    },
    {
        "level_number": 3,
        "slug": "level-3-cloud-de",
        "title": "Level 3: Cloud Data Engineering (Azure + AWS/GCP Equivalents)",
        "target_role": "Cloud Data Engineer",
        "module_numbers": [5, 6, 7],
        "core_topics": [
            "Azure Data Factory, ADLS Gen2, Azure Databricks, Synapse concepts, Event Hubs, Functions",
            "Key Vault, Managed Identities, Microsoft Entra ID, Private Endpoints, RBAC, Azure Monitor",
            "Cross-cloud architecture mapping: AWS (S3, Glue, EMR/Databricks, Kinesis, IAM) & GCP (GCS, Dataflow, BigQuery, Pub/Sub)",
        ],
        "practical_milestone": "Explain end-to-end Zero-Trust Azure Lakehouse ingestion & map each service to AWS/GCP equivalents.",
        "cloud_execution_note": "CONCEPTUAL LEARNING ONLY — zero paid Azure/AWS/GCP accounts are attached.",
    },
    {
        "level_number": 4,
        "slug": "level-4-advanced-de",
        "title": "Level 4: Advanced Data Engineering",
        "target_role": "Senior Data Engineer",
        "module_numbers": [9, 10, 11],
        "core_topics": [
            "Delta Lake: ACID transactions, MERGE, Time Travel, Schema Enforcement/Evolution, CDF",
            "CDC, SCD Type 1 & Type 2, incremental loading, watermarking, late-arriving data",
            "Structured Streaming, checkpointing, exactly-once concepts, idempotency",
            "Data quality frameworks, reconciliation, error handling, retry/recovery, orchestration",
        ],
        "practical_milestone": "Run SCD2 as-of SQL reconciliation and complete the Delta MERGE + Kafka DLQ simulators.",
        "cloud_execution_note": "SCD2 SQL executes live in DuckDB; Delta transaction log & Kafka brokers are local simulations.",
    },
    {
        "level_number": 5,
        "slug": "level-5-production-de",
        "title": "Level 5: Production Data Engineering & SRE",
        "target_role": "Staff / Lead Data Engineer",
        "module_numbers": [12],
        "core_topics": [
            "CI/CD, Git branching, automated testing, blue/green & canary deployments",
            "Monitoring, alerting, structured logging, distributed tracing, SLA/SLO & data observability",
            "Incident diagnosis, RCA, safe backfills, DR, performance troubleshooting, cost & FinOps",
            "Security, governance, data privacy/PII masking, secrets management",
        ],
        "practical_milestone": "Solve at least 2 progressive Production Incidents & inspect live CAIF failures in the Explorer.",
        "cloud_execution_note": "CAIF SQLite execution/failure records are real; cloud CI/CD & Azure Monitor logs are external.",
    },
    {
        "level_number": 6,
        "slug": "level-6-solution-architecture",
        "title": "Level 6: Data Architecture & Solution Architecture",
        "target_role": "Data / Solution Architect",
        "module_numbers": [4, 13],
        "core_topics": [
            "HLD/LLD, functional & non-functional requirements (RPO, RTO, latency, throughput)",
            "Data flow, component & sequence diagrams; conceptual, logical & physical modeling",
            "Lakehouse, Medallion, batch/streaming Lambda/Kappa, event-driven & multi-tenant platforms",
            "Scalability, availability, fault tolerance, lineage, cost/capacity planning, ADRs & legacy migration",
        ],
        "practical_milestone": "Complete 2+ Architecture Workshop case studies with rubric >= 85% + pass a timed Architect interview.",
        "cloud_execution_note": "Assessed through rubric-scored design reviews & Socratic AI Architect Mentor critiques.",
    },
]

SPECIALIST_AI_TRACKS: list[dict[str, Any]] = [
    {"slug": "track-genai", "title": "GenAI & Enterprise RAG Specialist (M14–M17)", "module_numbers": [14, 15, 16, 17]},
    {"slug": "track-agentic", "title": "Agentic AI & Multi-Agent Architect (M18–M24)", "module_numbers": [18, 19, 20, 21, 22, 23, 24]},
]

CLOUD_EQUIVALENCE_MATRIX: list[dict[str, str]] = [
    {"capability": "Object Storage / Data Lake", "azure": "ADLS Gen2", "aws": "Amazon S3", "gcp": "Google Cloud Storage (GCS)", "open_source": "MinIO / Ceph", "execution_note": "Conceptual (local SQLite/files in CAIF)"},
    {"capability": "Batch Orchestration / ETL", "azure": "Azure Data Factory / Synapse Pipelines", "aws": "AWS Glue / Step Functions", "gcp": "Cloud Composer / Data Fusion", "open_source": "Apache Airflow / Dagster / Prefect", "execution_note": "Conceptual (CAIF Python scheduler locally)"},
    {"capability": "Distributed Lakehouse / Spark", "azure": "Azure Databricks", "aws": "Databricks on AWS / EMR", "gcp": "Dataproc / Databricks on GCP", "open_source": "Apache Spark + Delta Lake / Iceberg", "execution_note": "Simulated locally (no JVM/Spark cluster)"},
    {"capability": "Cloud Data Warehouse (SQL)", "azure": "Synapse SQL / Microsoft Fabric Warehouse", "aws": "Amazon Redshift", "gcp": "BigQuery", "open_source": "DuckDB (embedded) / Trino / ClickHouse", "execution_note": "DuckDB runs LIVE in-memory locally"},
    {"capability": "Event Streaming / Message Bus", "azure": "Azure Event Hubs", "aws": "Amazon Kinesis / MSK", "gcp": "Cloud Pub/Sub", "open_source": "Apache Kafka / Redpanda", "execution_note": "Conceptual / DLQ simulator"},
    {"capability": "Serverless Functions / Event Glue", "azure": "Azure Functions", "aws": "AWS Lambda", "gcp": "Cloud Run Functions", "open_source": "OpenFaaS / FastAPI workers", "execution_note": "FastAPI workers run LIVE locally"},
    {"capability": "Secrets Management", "azure": "Azure Key Vault", "aws": "AWS Secrets Manager / KMS", "gcp": "Secret Manager", "open_source": "HashiCorp Vault / Fernet", "execution_note": "Fernet encrypted store runs LIVE locally"},
    {"capability": "Identity & Access (IAM / RBAC)", "azure": "Microsoft Entra ID + Managed Identities", "aws": "AWS IAM + IAM Roles", "gcp": "Cloud IAM + Service Accounts", "open_source": "Keycloak / OIDC", "execution_note": "Conceptual"},
    {"capability": "Governance, Catalog & Lineage", "azure": "Unity Catalog / Microsoft Purview", "aws": "AWS Glue Catalog / Lake Formation", "gcp": "Dataplex / Data Catalog", "open_source": "OpenMetadata / DataHub / OpenLineage", "execution_note": "Conceptual"},
    {"capability": "Private Networking", "azure": "Private Endpoints / VNet Integration", "aws": "VPC PrivateLink", "gcp": "Private Service Connect", "open_source": "WireGuard / mTLS", "execution_note": "Conceptual"},
    {"capability": "Monitoring & Observability", "azure": "Azure Monitor / Log Analytics", "aws": "CloudWatch / X-Ray", "gcp": "Cloud Monitoring / Logging", "open_source": "Prometheus + Grafana + OpenTelemetry", "execution_note": "CAIF AuditLog & AgentExecution LIVE locally"},
]

INDUSTRY_DOCS_CATALOG: list[dict[str, str]] = [
    {"topic": "Apache Spark SQL & Performance Tuning", "vendor": "Apache Software Foundation", "version": "3.5.x / 4.0 preview", "verified_date": "2026-Q4", "url": "https://spark.apache.org/docs/latest/sql-performance-tuning.html", "status": "official_docs"},
    {"topic": "Delta Lake Protocol & MERGE", "vendor": "Linux Foundation / Delta.io", "version": "3.x", "verified_date": "2026-Q4", "url": "https://docs.delta.io/latest/delta-update.html", "status": "official_docs"},
    {"topic": "Azure Data Factory Documentation", "vendor": "Microsoft Learn", "version": "Current", "verified_date": "2026-Q4", "url": "https://learn.microsoft.com/en-us/azure/data-factory/", "status": "official_docs"},
    {"topic": "Azure Databricks & Unity Catalog", "vendor": "Microsoft Learn / Databricks", "version": "Current", "verified_date": "2026-Q4", "url": "https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/", "status": "official_docs"},
    {"topic": "Azure Architecture Center — Data Guide", "vendor": "Microsoft Learn", "version": "Current", "verified_date": "2026-Q4", "url": "https://learn.microsoft.com/en-us/azure/architecture/data-guide/", "status": "official_docs"},
    {"topic": "AWS Analytics Reference Architectures", "vendor": "AWS Docs", "version": "Current", "verified_date": "2026-Q4", "url": "https://docs.aws.amazon.com/prescriptive-guidance/", "status": "official_docs"},
    {"topic": "Google Cloud Data Architecture Center", "vendor": "Google Cloud", "version": "Current", "verified_date": "2026-Q4", "url": "https://cloud.google.com/architecture/data-analytics", "status": "official_docs"},
    {"topic": "DuckDB Embedded SQL Engine", "vendor": "DuckDB Foundation", "version": "Local Installed", "verified_date": "2026-Q4", "url": "https://duckdb.org/docs/", "status": "local_verified"},
    {"topic": "Apache Kafka Documentation", "vendor": "Apache Software Foundation", "version": "3.x", "verified_date": "2026-Q4", "url": "https://kafka.apache.org/documentation/", "status": "official_docs"},
    {"topic": "Python 3.12 Documentation", "vendor": "Python Software Foundation", "version": "3.12", "verified_date": "2026-Q4", "url": "https://docs.python.org/3.12/", "status": "local_verified"},
    {"topic": "PostgreSQL Documentation", "vendor": "PostgreSQL Global Development Group", "version": "16/17", "verified_date": "2026-Q4", "url": "https://www.postgresql.org/docs/current/", "status": "official_docs"},
    {"topic": "LangGraph Official Documentation", "vendor": "LangChain Inc.", "version": "Installed", "verified_date": "2026-Q4", "url": "https://langchain-ai.github.io/langgraph/", "status": "local_verified"},
]

# ---------------------------------------------------------------------------
# PHASE 3: MULTI-DATASET DUCKDB LAB SCHEMAS & PRESET EXERCISES
# ---------------------------------------------------------------------------

LAB_DATASETS: dict[str, dict[str, Any]] = {
    "orders": {
        "label": "Retail Orders & SCD2 Customers (Default)",
        "domain": "E-Commerce / Banking Basics",
        "setup_sql": """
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
        """,
        "presets": [
            {"title": "Detect Skew Keys (NULL / GUEST)", "level": "L2", "sql": "SELECT COALESCE(customer_id, 'NULL') AS key_id, COUNT(*) AS order_cnt, ROUND(SUM(amount), 2) AS total_amt\nFROM orders\nGROUP BY 1\nORDER BY order_cnt DESC"},
            {"title": "SCD2 Current-Only Join (No Fan-Out)", "level": "L4", "sql": "SELECT o.order_id, o.amount, c.name, c.segment\nFROM orders o\nLEFT JOIN customers c ON o.customer_id = c.customer_id AND c.is_current = true\nWHERE o.status = 'PAID'\nORDER BY o.order_id"},
            {"title": "Window Function Running Revenue", "level": "L2", "sql": "SELECT order_id, created_at, amount, SUM(amount) OVER (ORDER BY created_at, order_id) AS running_total\nFROM orders\nWHERE status = 'PAID'\nORDER BY created_at, order_id"},
            {"title": "Execution Plan (EXPLAIN)", "level": "L2", "sql": "EXPLAIN SELECT customer_id, SUM(amount) FROM orders WHERE status = 'PAID' GROUP BY 1"},
        ],
    },
    "banking": {
        "label": "Banking Transactions & Reconciliation",
        "domain": "Financial Services / Regulatory Audit",
        "setup_sql": """
            CREATE TABLE accounts (account_id VARCHAR, holder VARCHAR, tier VARCHAR, kyc_verified BOOLEAN, region VARCHAR);
            INSERT INTO accounts VALUES
              ('A101','Ananya','Retail',true,'IN-SOUTH'),
              ('A102','Vikram','HNI',true,'IN-WEST'),
              ('A103','Kabir','Corporate',true,'IN-NORTH'),
              ('A104','Neha','Retail',false,'IN-SOUTH');
            CREATE TABLE txn_ledger (txn_id VARCHAR, account_id VARCHAR, txn_type VARCHAR, amount DOUBLE, txn_ts TIMESTAMP, ingest_ts TIMESTAMP, is_reversal BOOLEAN);
            INSERT INTO txn_ledger VALUES
              ('T1','A101','CREDIT',25000,'2026-02-01 09:00:00','2026-02-01 09:00:02',false),
              ('T2','A101','DEBIT',4200,'2026-02-01 10:15:00','2026-02-01 10:15:03',false),
              ('T2','A101','DEBIT',4200,'2026-02-01 10:15:00','2026-02-01 10:15:40',false),
              ('T3','A102','DEBIT',185000,'2026-02-01 11:00:00','2026-02-01 11:00:05',false),
              ('T4','A103','CREDIT',950000,'2026-02-01 11:10:00','2026-02-01 11:45:00',false),
              ('T5','A102','CREDIT',185000,'2026-02-01 11:20:00','2026-02-01 11:20:02',true),
              ('T6','A104','DEBIT',6500,'2026-02-01 12:00:00','2026-02-01 12:00:04',false);
        """,
        "presets": [
            {"title": "Deduplicate Idempotent Ledger", "level": "L4", "sql": "WITH ranked AS (\n  SELECT *, ROW_NUMBER() OVER (PARTITION BY txn_id ORDER BY ingest_ts ASC) AS rn\n  FROM txn_ledger\n)\nSELECT txn_id, account_id, txn_type, amount, txn_ts FROM ranked WHERE rn = 1 ORDER BY txn_ts"},
            {"title": "Detect Late-Arriving Events (> 60s lag)", "level": "L4", "sql": "SELECT txn_id, account_id, date_diff('second', txn_ts, ingest_ts) AS ingest_lag_sec\nFROM txn_ledger\nWHERE date_diff('second', txn_ts, ingest_ts) > 60"},
            {"title": "Data Quality: Unverified KYC Debits", "level": "L5", "sql": "SELECT t.txn_id, a.account_id, a.kyc_verified, t.amount\nFROM txn_ledger t\nJOIN accounts a ON t.account_id = a.account_id\nWHERE t.txn_type = 'DEBIT' AND a.kyc_verified = false"},
        ],
    },
    "iot": {
        "label": "Real-Time IoT Sensor Telemetry",
        "domain": "Manufacturing / Event-Driven Streaming",
        "setup_sql": """
            CREATE TABLE telemetry (device_id VARCHAR, site VARCHAR, temp_c DOUBLE, pressure_bar DOUBLE, event_ts TIMESTAMP, ingest_ts TIMESTAMP);
            INSERT INTO telemetry VALUES
              ('DEV-01','Pune-Plant',68.2,4.1,'2026-03-01 08:00:00','2026-03-01 08:00:01'),
              ('DEV-01','Pune-Plant',79.5,4.9,'2026-03-01 08:05:00','2026-03-01 08:05:02'),
              ('DEV-01','Pune-Plant',94.8,6.3,'2026-03-01 08:10:00','2026-03-01 08:10:03'),
              ('DEV-02','Chennai-Plant',64.0,3.8,'2026-03-01 08:00:00','2026-03-01 08:00:01'),
              ('DEV-02','Chennai-Plant',65.2,3.9,'2026-03-01 08:02:00','2026-03-01 08:25:00'),
              ('DEV-03','Chennai-Plant',NULL,4.0,'2026-03-01 08:05:00','2026-03-01 08:05:01');
        """,
        "presets": [
            {"title": "Anomaly Detection (> 90C Alert)", "level": "L4", "sql": "SELECT device_id, site, temp_c, pressure_bar, event_ts\nFROM telemetry\nWHERE temp_c > 90.0 OR temp_c IS NULL\nORDER BY event_ts"},
            {"title": "Watermark Violation Check (Late > 10m)", "level": "L4", "sql": "SELECT device_id, event_ts, ingest_ts, date_diff('minute', event_ts, ingest_ts) AS lateness_min\nFROM telemetry\nWHERE date_diff('minute', event_ts, ingest_ts) > 10"},
        ],
    },
    "healthcare": {
        "label": "Healthcare Analytics (De-Identified)",
        "domain": "HIPAA / Privacy & Governance",
        "setup_sql": """
            CREATE TABLE encounters (encounter_id VARCHAR, patient_hash VARCHAR, dept VARCHAR, los_days INT, readmitted_30d BOOLEAN, admit_date DATE);
            INSERT INTO encounters VALUES
              ('E1001','sha256_9a1b','Cardiology',5,true,'2026-01-10'),
              ('E1002','sha256_4f2c','Cardiology',3,false,'2026-01-11'),
              ('E1003','sha256_7d8e','Oncology',12,true,'2026-01-14'),
              ('E1004','sha256_1c3a','Pediatrics',2,false,'2026-01-15'),
              ('E1005','sha256_8b5d','Oncology',9,false,'2026-01-18');
        """,
        "presets": [
            {"title": "30-Day Readmission Rate by Dept", "level": "L2", "sql": "SELECT dept, COUNT(*) AS encounters, ROUND(AVG(CASE WHEN readmitted_30d THEN 100.0 ELSE 0.0 END), 1) AS readmit_pct, ROUND(AVG(los_days), 1) AS avg_los\nFROM encounters\nGROUP BY 1\nORDER BY readmit_pct DESC"},
        ],
    },
}

# ---------------------------------------------------------------------------
# PHASE 5: 8 COMPLETE INDUSTRY ARCHITECTURE CASE STUDIES
# ---------------------------------------------------------------------------

ARCHITECT_CASE_STUDIES: list[dict[str, Any]] = [
    {
        "key": "arch_banking_cdc",
        "title": "1. Banking Data Platform (CDC, SCD2 & Regulatory Audit)",
        "domain": "data_engineering",
        "difficulty": "architect",
        "industry": "Banking & FinTech",
        "requirements": "Capture 50M daily core-banking updates with < 2 min lag, preserve immutable regulatory SCD2 history for 7 years, support point-in-time Time Travel audits, RPO < 5 min, RTO < 30 min, zero raw PII exposure.",
        "nfrs": {"volume": "50M updates/day (~120 GB/day raw)", "latency": "< 2 min E2E", "availability": "99.95%", "rpo_rto": "RPO < 5m / RTO < 30m", "compliance": "PCI-DSS / RBI / GDPR"},
        "hld": "Core Banking DB (Debezium CDC) → Event Hubs/Kafka → ADLS Gen2 Bronze (append-only Delta) → Databricks Structured Streaming Silver (dedup + SCD2 MERGE + PII tokenize) → Gold Regulatory Marts (Unity Catalog ACLs + row/column masks).",
        "lld": "Surrogate key `sk_account`, business key `account_id`, SHA-256 `row_hash`, `valid_from`, `valid_to`, `is_current`, Delta Z-ORDER `(account_id, valid_from)`, checkpointing on ADLS with `availableNow=True` fallback for backfills.",
        "azure_aws_gcp": "Azure: Event Hubs + ADLS Gen2 + Databricks + Unity Catalog + Key Vault | AWS: MSK + S3 + Databricks/EMR + Lake Formation | GCP: Pub/Sub + GCS + BigQuery/Dataproc + Dataplex",
        "security_governance": "Private Endpoints, Managed Identities, customer-managed encryption keys (CMK), column-level PII masking, immutable audit log of every query touching masked fields.",
        "failure_dr": "Idempotent MERGE keyed by `(txn_id, event_ts)`, Dead Letter Queue for schema-broken CDC frames, geo-redundant storage (GZRS) + automated daily replay verification.",
        "cost_tradeoffs": "Micro-batch trigger (`60s`) saves ~55% cluster cost vs continuous streaming while easily meeting `< 2 min` SLA. Liquid clustering reduces manual OPTIMIZE costs.",
        "interview_questions": [
            "Why does an audit-grade banking ledger need SCD2 AND immutable Bronze?",
            "How do you handle an out-of-order UPDATE arriving after a DELETE event in CDC?",
            "How do you prove zero data loss between Debezium and Gold marts?",
        ],
        "prompt": "Design the full pipeline covering: (1) CDC ingestion & ordering, (2) Bronze/Silver/Gold + SCD2 MERGE keys, (3) PII security & RBAC, (4) Failure/DLQ/DR, (5) Cost & SLA trade-offs.",
    },
    {
        "key": "arch_ecommerce_platform",
        "title": "2. E-Commerce Data Platform (Clickstream + Orders + Recommendations)",
        "domain": "data_engineering",
        "difficulty": "architect",
        "industry": "Retail & E-Commerce",
        "requirements": "Ingest 200M daily clickstream events alongside transactional orders, join anonymous pre-login sessions to logged-in users, deliver hourly merchandising dashboards + daily feature store feeds for personalization.",
        "nfrs": {"volume": "200M clicks/day + 2M orders/day", "latency": "5 min flash-sale KPIs, hourly BI", "availability": "99.9%", "rpo_rto": "RPO < 15m / RTO < 1h", "compliance": "GDPR Right-to-be-Forgotten"},
        "hld": "Web/App SDK → Event Hubs (clicks) + ADF CDC (orders) → Bronze Delta → Silver sessionization & identity stitching → Gold Star Schema (`fact_orders`, `fact_sessions`, `dim_product`) + Online/Offline Feature Store.",
        "lld": "Salted join keys on `GUEST`/null users to eliminate Spark skew; Delta DELETE + VACUUM workflow for GDPR erasure requests propagated to Silver/Gold.",
        "azure_aws_gcp": "Azure: Event Hubs + ADF + Databricks + Power BI | AWS: Kinesis + DMS + Databricks + QuickSight | GCP: Pub/Sub + Datastream + BigQuery + Looker",
        "security_governance": "Hash emails/phones at Bronze entry, separate PII vault table keyed by token ID so GDPR crypto-shredding avoids rewriting petabytes of historical Parquet.",
        "failure_dr": "Auto-scaling worker pools for flash-sale spikes (10× traffic), watermarked tumbling windows with DLQ for malformed client JSON payloads.",
        "cost_tradeoffs": "Separate interactive BI SQL Warehouse (auto-stop 5m) from scheduled batch ETL jobs; cache hot Gold dimensions instead of re-scanning Bronze.",
        "interview_questions": [
            "How do you stitch anonymous clickstream sessions after a user logs in?",
            "How do you execute a GDPR deletion across immutable historical Delta tables?",
            "How would you handle 10× Black Friday / Big Billion Day spike without over-provisioning all year?",
        ],
        "prompt": "Cover: (1) Hybrid batch+streaming ingestion, (2) Sessionization & skew handling, (3) Star schema vs OBT, (4) GDPR erasure strategy, (5) Cost control for spiky traffic.",
    },
    {
        "key": "arch_iot_telemetry",
        "title": "3. Real-Time IoT Telemetry Platform (Edge to Alerting)",
        "domain": "streaming",
        "difficulty": "architect",
        "industry": "Manufacturing & Connected Fleet",
        "requirements": "Receive telemetry from 500K sensors every 5s (~100K msg/s), trigger overheating alerts in < 10s, tolerate intermittent factory connectivity (events up to 2h late), retain 3 years for predictive maintenance.",
        "nfrs": {"volume": "100K msg/s (~8.6B events/day)", "latency": "< 10s alert, < 15m analytics", "availability": "99.95%", "rpo_rto": "Edge buffer + RPO < 5m", "compliance": "OT/IT network isolation"},
        "hld": "Edge Gateway (local ring buffer, MQTT→HTTPS) → IoT Hub / Event Hubs (partitioned by `device_id` hash) → Hot path: Structured Streaming/Flink (watermarks + stateful anomaly alerts) → Cold path: Bronze/Silver Delta partitioned by `(date, site)`.",
        "lld": "10-minute sliding watermark for hot alerts; late events (10m–2h) routed to a separate Silver reconciliation stream updating Gold aggregates via Delta MERGE; compact tiny Parquet files with Auto-Optimize.",
        "azure_aws_gcp": "Azure: IoT Hub + Event Hubs + Databricks/Stream Analytics + ADX | AWS: IoT Core + Kinesis + Flink/Spark + Timestream | GCP: Pub/Sub + Dataflow + BigQuery",
        "security_governance": "Per-device X.509 certificates, zero inbound ports on factory LAN, automatic credential rotation via Vault/IoT Hub.",
        "failure_dr": "Edge disk buffer absorbs cloud outages; consumer checkpoints enable replay; hot-alert service decoupled from heavy analytics so dashboards never stall safety alarms.",
        "cost_tradeoffs": "Hot path runs compact stateful engine only for anomaly fields (not full JSON payloads); cold raw telemetry moves to Archive/Cool tier after 90 days.",
        "interview_questions": [
            "Why separate the hot alerting path from the cold analytics/ML path?",
            "What happens to events arriving AFTER the watermark closes?",
            "How do you avoid the small-files problem at 100K msg/s?",
        ],
        "prompt": "Outline: (1) Edge & broker partitioning, (2) Hot alert vs cold lakehouse paths, (3) Watermarking & late-data policy, (4) Device security, (5) Storage tiering & cost.",
    },
    {
        "key": "arch_healthcare_analytics",
        "title": "4. Healthcare Analytics Platform (PHI Governance & Clinical Quality)",
        "domain": "data_engineering",
        "difficulty": "architect",
        "industry": "Healthcare & Life Sciences",
        "requirements": "Unify HL7/FHIR EHR feeds, lab results, and claims from 40 hospitals; compute 30-day readmission KPIs and cohorts while guaranteeing strict HIPAA/DPDP PHI de-identification and full clinical lineage.",
        "nfrs": {"volume": "5M clinical events/day + HL7 batches", "latency": "Hourly clinical ops, daily executive", "availability": "99.9%", "rpo_rto": "RPO < 15m / RTO < 2h", "compliance": "HIPAA / DPDP / SOC2"},
        "hld": "Hospital FHIR APIs & SFTP drops → Private Link Landing Zone (encrypted, quarantined) → Tokenization microservice (strips Direct Identifiers to separate PHI Vault) → De-identified Silver OMOP/FHIR Delta tables → Gold clinical marts.",
        "lld": "Strict schema validation rejecting un-tokenized PHI fields before Silver; automated data quality gates (`null_mrn == 0`, plausible vitals ranges) halting bad batches into quarantine.",
        "azure_aws_gcp": "Azure: Azure Health Data Services + ADLS + Databricks + Purview | AWS: HealthLake + S3 + Glue/EMR + Macie | GCP: Healthcare API + GCS + BigQuery + DLP",
        "security_governance": "Zero shared service keys, least-privilege RBAC by hospital/department, immutable access logs, k-anonymity suppression on small cohort counts (< 11 patients).",
        "failure_dr": "Quarantine bad hospital drops without halting other 39 hospitals; versioned Delta tables allow clinical audit reproducibility of historical risk scores.",
        "cost_tradeoffs": "Incremental daily merges + curated Gold readmission tables minimize repeated heavy joins across multi-year claims history.",
        "interview_questions": [
            "How do you structurally prevent raw PHI from ever reaching an analyst workspace?",
            "Why do clinical models need reproducible Time Travel snapshots?",
            "How do you isolate a schema error from 1 hospital so 39 others keep running?",
        ],
        "prompt": "Design: (1) Ingestion & PHI quarantine, (2) Tokenization vault vs analytics zone, (3) Clinical data model (OMOP/Star), (4) Access & k-anonymity governance, (5) Quality & auditability.",
    },
    {
        "key": "arch_large_scale_batch",
        "title": "5. Large-Scale Batch Processing Platform (Multi-TB Nightly ETL & Backfills)",
        "domain": "spark",
        "difficulty": "architect",
        "industry": "Telecom / Enterprise Analytics",
        "requirements": "Process 12 TB of nightly CDR/billing files within a strict 4-hour batch window, support zero-downtime 1-year historical backfills, control cluster spend, and guarantee atomic publish of morning reports.",
        "nfrs": {"volume": "12 TB/night (~8B rows)", "latency": "4-hour SLA window (02:00–06:00)", "availability": "99.9% SLA attainment", "rpo_rto": "Deterministic rerun from Bronze", "compliance": "Financial billing reconciliation"},
        "hld": "Source DB/SFTP snapshots → Parallel ADLS Landing → Spark/Databricks Photon Job Cluster (auto-scaled, Spot workers for non-critical stages) → Partitioned Silver/Gold Delta → Atomic table swap / version commit → BI refresh trigger.",
        "lld": "Target `128–256 MB` Parquet files, broadcast joins for small lookup dims (< 100 MB), AQE skew join splitting, dynamic partition overwrite for idempotent backfills keyed by `bill_date`.",
        "azure_aws_gcp": "Azure: ADF + Databricks Job Clusters (Spot fallback) | AWS: Step Functions + EMR/Glue | GCP: Composer + Dataproc Serverless",
        "security_governance": "Short-lived cluster identities, encrypted shuffle spill volumes, row-count & revenue hash totals reconciled against source control table before publish.",
        "failure_dr": "Stage-level checkpointing; failed 12 TB run restarts only from failed stage rather than re-reading raw drops; backfill clusters run isolated from nightly SLA clusters.",
        "cost_tradeoffs": "Spot/Preemptible workers cut compute cost 50–70%; Photon/vectorized readers shorten SLA duration so clusters shut down immediately upon finish.",
        "interview_questions": [
            "How do you calculate the right executor count, cores, memory, and partition count for 12 TB?",
            "How do you prevent a 1-year backfill from blowing the 4-hour nightly SLA?",
            "What reconciliation proves morning billing reports are exact?",
        ],
        "prompt": "Cover: (1) Capacity & partitioning math, (2) Skew & shuffle tuning, (3) Atomic publish & idempotent backfills, (4) Cost/Spot strategy, (5) SLA alerting & reconciliation.",
    },
    {
        "key": "arch_streaming_analytics",
        "title": "6. Streaming Analytics Platform (Fraud Scoring & Stateful Windows)",
        "domain": "streaming",
        "difficulty": "architect",
        "industry": "Payments / Ride-Sharing",
        "requirements": "Evaluate card/wallet transactions in < 500 ms P99 using rolling 15-min velocity windows, guarantee at-least-once/effectively-once semantics with zero double-charging, and expose real-time operations dashboards.",
        "nfrs": {"volume": "25K TPS peak", "latency": "P99 < 500 ms scoring", "availability": "99.99%", "rpo_rto": "Zero lost txn events", "compliance": "PCI + Fraud Audit"},
        "hld": "API Gateway → Kafka/Event Hubs (keyed by `card_hash`) → Stateful Stream Processor (Flink / Spark Structured Streaming with RocksDB state) → Feature Lookup (Redis) → Decision API + Async Delta Lake sink for offline model retraining.",
        "lld": "Sliding window `15m / 1m` per `card_hash`, deduplication by `idempotency_key`, schema registry (Avro/Protobuf) enforcing backward compatibility, consumer lag alerts.",
        "azure_aws_gcp": "Azure: Event Hubs + Databricks/Flink + Redis Cache | AWS: MSK + Flink + ElastiCache | GCP: Pub/Sub + Dataflow + Memorystore",
        "security_governance": "Tokenized PANs only, mTLS between brokers & processors, strict circuit-breaker fallback (rule-based check if ML scorer times out).",
        "failure_dr": "Multi-AZ broker replication (`min.insync.replicas=2`), deterministic state recovery from RocksDB incremental checkpoints, replayable DLQ.",
        "cost_tradeoffs": "Keep only compact hot velocity counters in Redis/RocksDB; avoid broadcasting full historic profiles over Kafka.",
        "interview_questions": [
            "Why is end-to-end exactly-once across Kafka → Stream → External API impossible without idempotency?",
            "How do you prevent RocksDB checkpoint lag under a 5× traffic burst?",
            "Compare Lambda vs Kappa architecture for fraud scoring.",
        ],
        "prompt": "Outline: (1) Kafka partitioning & Schema Registry, (2) Stateful windowing & RocksDB, (3) Idempotency & exactly-once realities, (4) Circuit breaker fallback, (5) Multi-AZ DR & latency.",
    },
    {
        "key": "arch_legacy_modernization",
        "title": "7. Modernize a Legacy Data Warehouse (Oracle/Teradata → Lakehouse)",
        "domain": "data_engineering",
        "difficulty": "architect",
        "industry": "Enterprise Modernization",
        "requirements": "Migrate 400 legacy ETL jobs, 1,200 stored procedures, and 80 TB from an expensive on-prem appliance to a cloud Lakehouse with zero downtime for executive finance reporting and provable parity.",
        "nfrs": {"volume": "80 TB history + 400 nightly jobs", "latency": "Daily parity, phased 12-month cutover", "availability": "Zero broken finance close", "rpo_rto": "Instant rollback to legacy during parallel run", "compliance": "SOX financial parity"},
        "hld": "Phased Strangler-Fig migration: (1) Replicate raw tables to Bronze Lakehouse first (offload extraction), (2) Convert high-cost transforms to modular SQL/dbt/PySpark Silver/Gold, (3) Dual-run & automated diff reconciliation, (4) Cut over BI domains one wave at a time.",
        "lld": "Automated column-level hash & aggregate diff harness comparing Legacy vs Lakehouse daily; metadata-driven ingestion framework replacing 400 copy-pasted scripts.",
        "azure_aws_gcp": "Azure: ADF SHIR + ADLS + Databricks + dbt | AWS: DMS/SCT + S3 + Redshift/Databricks | GCP: Storage Transfer + BigQuery Migration Service",
        "security_governance": "Match legacy row-level permissions in Unity Catalog BEFORE inviting business UAT; never copy plaintext service passwords into migrated notebooks.",
        "failure_dr": "Keep legacy read-only replica live for 60 days post-wave; instant DNS/BI connection string rollback if parity diff > 0.00% on finance metrics.",
        "cost_tradeoffs": "Wave 1 targets the top 20% procedures consuming 80% license/compute spend to unlock rapid ROI and fund later waves.",
        "interview_questions": [
            "Big-bang vs Strangler-Fig migration — when would each fail?",
            "How do you handle undocumented Oracle PL/SQL cursors & temp-table side effects?",
            "What sign-off criteria lets finance turn off the legacy appliance?",
        ],
        "prompt": "Cover: (1) Assessment & wave planning, (2) Extraction offload, (3) Stored-proc refactoring strategy, (4) Automated parity reconciliation, (5) Rollback & FinOps ROI.",
    },
    {
        "key": "arch_azure_lakehouse",
        "title": "8. Enterprise Azure Lakehouse (ADLS, ADF, Databricks, Unity Catalog, Zero-Trust)",
        "domain": "data_engineering",
        "difficulty": "architect",
        "industry": "Cross-Industry Blueprint",
        "requirements": "Design a multi-department enterprise Azure Lakehouse serving Finance, Marketing, and ML teams under strict Zero-Trust networking, centralized governance, self-service Gold marts, and automated FinOps tagging.",
        "nfrs": {"volume": "Multi-tenant, 200+ users, 100 TB", "latency": "Mix of batch (1h) & streaming (5m)", "availability": "99.9%", "rpo_rto": "Multi-region metadata + GZRS", "compliance": "ISO 27001 / Zero-Trust"},
        "hld": "Hub-Spoke VNet → Private Endpoints to ADLS Gen2 (Bronze/Silver/Gold containers), Key Vault, & Databricks (VNet-injected, no public IPs) → ADF metadata-driven orchestration → Unity Catalog (3-level namespace `catalog.schema.table` + cross-team lineage) → Serverless SQL Warehouse + Power BI.",
        "lld": "CI/CD via GitHub Actions / Azure DevOps with Databricks Asset Bundles (DABs) promoting `dev → test → prod`; cluster policies enforcing auto-termination, Photon rules, and mandatory `cost_center` tags.",
        "azure_aws_gcp": "Direct Azure blueprint — AWS equiv: VPC PrivateLink + S3 + Glue + Databricks Unity Catalog | GCP equiv: Private Service Connect + GCS + Composer + Dataplex/Unity Catalog",
        "security_governance": "Entra ID SCIM group sync, Managed Identities (zero stored storage keys), Private DNS zones resolving `dfs.core.windows.net` internally, Unity Catalog audit events exported to Log Analytics.",
        "failure_dr": "Control-table ADF restartability, Delta shallow/deep clones for disaster drill testing, Terraform/Bicep IaC enabling clean DR region rebuild.",
        "cost_tradeoffs": "Separate workspace compute policies per BU; chargeback dashboards using `system.billing.usage` prevent runaway all-purpose clusters.",
        "interview_questions": [
            "Why do 80% of Private Endpoint cutovers break on DNS rather than firewall rules?",
            "How do Databricks Asset Bundles + Managed Identities prevent secret sprawl?",
            "How would you design Unity Catalog catalogs for multi-BU isolation?",
        ],
        "prompt": "Cover: (1) Hub-Spoke Private Endpoint topology, (2) ADLS + Medallion + Unity Catalog layout, (3) ADF metadata-driven framework, (4) DABs CI/CD & Managed Identities, (5) FinOps chargeback.",
    },
]

# ---------------------------------------------------------------------------
# PHASE 6: 7-ROLE AI ARCHITECT MENTOR + TIMED INTERVIEW BANK
# ---------------------------------------------------------------------------

MENTOR_ROLES: list[dict[str, str]] = [
    {"id": "data_engineering_tutor", "label": "Data Engineering Tutor", "focus": "Clear fundamentals, analogies, step-by-step mental models from beginner to senior."},
    {"id": "sql_mentor", "label": "SQL Mentor", "focus": "Joins, CTEs, window functions, SCD2 point-in-time queries, EXPLAIN plans & query tuning."},
    {"id": "python_mentor", "label": "Python Mentor", "focus": "Clean Python 3.12 engineering, data structures, generators, typing, validation & error handling."},
    {"id": "pyspark_specialist", "label": "PySpark & Spark Specialist", "focus": "DataFrames, Spark SQL, narrow vs wide transforms, shuffle, skew, AQE & memory tuning."},
    {"id": "databricks_specialist", "label": "Databricks Specialist", "focus": "Delta Lake internals, Photon, AQE, Liquid Clustering, Unity Catalog, DABs."},
    {"id": "azure_data_architect", "label": "Azure Data Architect", "focus": "ADF, ADLS Gen2, Event Hubs, Private Endpoints, Managed Identities, Entra ID, FinOps."},
    {"id": "genai_engineer_mentor", "label": "GenAI Engineer Mentor", "focus": "LLM tokens, structured outputs, embeddings, hybrid RAG, evaluation, quantization & guardrails."},
    {"id": "agentic_ai_mentor", "label": "Agentic AI Mentor", "focus": "LangGraph nodes/edges, checkpoints, HITL, MCP tool permissions, observation & recovery."},
    {"id": "production_troubleshooting_mentor", "label": "Production Troubleshooting Mentor", "focus": "Hypothesis-driven RCA, actual CAIF logs/metrics evidence, backfills, blast radius & prevention."},
    {"id": "solution_architect", "label": "Solution Architect Mentor", "focus": "Socratic HLD/LLD critique: missing components, bottlenecks, security/cost/DR risks & trade-offs."},
    {"id": "technical_interviewer", "label": "Technical Interviewer", "focus": "Realistic DE, Senior DE, Data/Solution Architect & behavioral HR questions with rubric feedback."},
]

INTERVIEW_QUESTIONS: list[dict[str, Any]] = [
    {"id": "int_de_etl_elt", "level": "Junior / Mid DE", "domain": "data_engineering", "time_limit_min": 4, "question": "Explain ETL vs ELT, and name one scenario where classic ETL is still safer than ELT.", "rubric_keywords": ["raw", "transform", "warehouse", "lakehouse", "pii", "compliance", "compute", "storage", "cost"]},
    {"id": "int_sql_scd2", "level": "Mid / Senior DE", "domain": "data_engineering", "time_limit_min": 6, "question": "How do you prevent duplicate row fan-out when joining a fact table to an SCD Type 2 dimension, both for current reporting and historical point-in-time reporting?", "rubric_keywords": ["is_current", "valid_from", "valid_to", "between", "surrogate", "point-in-time", "skew", "dedup"]},
    {"id": "int_spark_skew", "level": "Senior DE", "domain": "spark", "time_limit_min": 6, "question": "Your PySpark job hangs at 99% (199/200 tasks finished) for 45 minutes. Diagnose the root cause and list three concrete fixes.", "rubric_keywords": ["skew", "shuffle", "aqe", "salt", "broadcast", "null", "partition", "spill", "executor"]},
    {"id": "int_streaming_exactly_once", "level": "Senior / Lead DE", "domain": "streaming", "time_limit_min": 6, "question": "Why does 'exactly-once' in Structured Streaming still require idempotent downstream writes when writing to an external database or API?", "rubric_keywords": ["checkpoint", "idempotent", "at-least-once", "retry", "dedup", "two-phase", "offset", "atomic", "merge"]},
    {"id": "int_azure_private", "level": "Cloud / Azure Architect", "domain": "data_engineering", "time_limit_min": 7, "question": "You enabled Private Endpoints on ADLS Gen2 and Databricks stopped reading data. Walk through your exact troubleshooting sequence.", "rubric_keywords": ["dns", "privatelink", "rbac", "managed identity", "nsg", "firewall", "vnet", "subnet", "storage blob"]},
    {"id": "int_genai_rag", "level": "GenAI Engineer", "domain": "genai", "time_limit_min": 6, "question": "Your enterprise RAG bot cites outdated policy documents and leaks restricted HR pages to interns. How do you fix retrieval, versioning, and security?", "rubric_keywords": ["acl", "rbac", "permission", "metadata", "filter", "version", "hybrid", "bm25", "rerank", "eval"]},
    {"id": "int_agentic_safety", "level": "Agentic AI Architect", "domain": "agentic_ai", "time_limit_min": 7, "question": "Compare ordinary sequential automation against a genuinely autonomous LangGraph agent. How do you prevent infinite loops, prompt injection, and unauthorized side effects?", "rubric_keywords": ["state", "conditional", "retry", "max", "checkpoint", "hitl", "approval", "scope", "least", "mcp"]},
    {"id": "int_debug_caif", "level": "Production Debugging", "domain": "ops", "time_limit_min": 6, "question": "A video-generation job succeeded through step 12 and then failed repeatedly on step 13 with a timeout. How do you diagnose without losing completed work or silently downgrading output?", "rubric_keywords": ["checkpoint", "resume", "retry", "backoff", "log", "timeout", "waiting", "quota", "preserve", "idempotent"]},
    {"id": "int_arch_tradeoffs", "level": "Data / Solution Architect", "domain": "agentic_ai", "time_limit_min": 10, "question": "A VP demands '<1 second real-time dashboards' across 10B historical rows with a minimal budget. How do you push back, clarify NFRs, and propose a tiered architecture?", "rubric_keywords": ["nfr", "sla", "cost", "trade-off", "hot", "cold", "pre-aggregate", "cache", "latency", "business"]},
    {"id": "int_hr_conflict", "level": "Mock HR / Leadership", "domain": "leadership", "time_limit_min": 5, "question": "Tell me about a time a production pipeline or design trade-off failed, how you communicated transparently with stakeholders, and what safeguard you built afterward.", "rubric_keywords": ["situation", "impact", "owned", "root cause", "communicat", "prevent", "test", "monitor", "learn"]},
]

# ---------------------------------------------------------------------------
# PHASE 4: READ-ONLY LIVE CAIF PRODUCTION PIPELINE EXPLORER
# ---------------------------------------------------------------------------

def build_live_caif_pipeline_explorer(db: Session) -> dict[str, Any]:
    """Read-only inspection across ACTUAL CAIF SQLite tables — zero fabrication, explicit gaps."""
    def _safe_count(model: Any) -> int:
        try:
            return db.query(model).count()
        except Exception:
            return 0

    counts = {
        "trend_ideas": _safe_count(ContentIdea),
        "projects": _safe_count(ContentProject),
        "production_jobs": _safe_count(ProductionJob),
        "media_assets": _safe_count(MediaAsset),
        "quality_reports": _safe_count(QualityReport),
        "publishing_records": _safe_count(PublishingRecord),
        "analytics_records": _safe_count(AnalyticsRecord),
        "agent_executions": _safe_count(AgentExecution),
        "audit_logs": _safe_count(AuditLog),
        "engineering_experiences": _safe_count(EngineeringExperience),
    }

    # Actual lineage pipeline stages (highlighting real data vs gaps honestly!)
    stages = [
        {"stage": "1. Ingestion / Research", "table": "content_ideas", "rows": counts["trend_ideas"], "de_concept": "External API / RSS Ingestion & Scoring", "status": "live_data" if counts["trend_ideas"] > 0 else "empty_gap"},
        {"stage": "2. Domain Modelling / Scripts", "table": "content_projects", "rows": counts["projects"], "de_concept": "Core Entity Storage & State Machine", "status": "live_data" if counts["projects"] > 0 else "empty_gap"},
        {"stage": "3. Orchestration / Retries", "table": "production_jobs", "rows": counts["production_jobs"], "de_concept": "Job Queue, Attempts, Backoff & DLQ", "status": "live_data" if counts["production_jobs"] > 0 else "empty_gap"},
        {"stage": "4. Compute / Agent Trace", "table": "agent_executions", "rows": counts["agent_executions"], "de_concept": "Distributed Execution & Provider Routing", "status": "live_data" if counts["agent_executions"] > 0 else "empty_gap"},
        {"stage": "5. Storage / Asset Metadata", "table": "media_assets", "rows": counts["media_assets"], "de_concept": "Blob Path + Checksum / Provenance", "status": "live_data" if counts["media_assets"] > 0 else "empty_gap"},
        {"stage": "6. Data Quality Gates", "table": "quality_reports", "rows": counts["quality_reports"], "de_concept": "Automated QA Assertions & Blocking", "status": "live_data" if counts["quality_reports"] > 0 else "empty_gap"},
        {"stage": "7. Delivery / Publishing", "table": "publishing_records", "rows": counts["publishing_records"], "de_concept": "Human-in-the-Loop Approval & Publish", "status": "live_data" if counts["publishing_records"] > 0 else "empty_gap"},
        {"stage": "8. Observability / Feedback", "table": "analytics_records", "rows": counts["analytics_records"], "de_concept": "Downstream Metrics Loop (Real Only)", "status": "live_data" if counts["analytics_records"] > 0 else "empty_gap"},
    ]

    gaps = [
        "No live Apache Kafka / Event Hubs broker inside CAIF (local SQLite job table acts as queue).",
        "No distributed Spark / Databricks / Delta Lake cluster connected (local DuckDB + SQLite WAL used instead).",
        "No OpenLineage / Unity Catalog column-level lineage server attached.",
    ]
    if counts["analytics_records"] == 0:
        gaps.append("analytics_records has 0 rows — real YouTube metrics require connecting & publishing a live video first.")

    # Compact read-only redacted samples (strictly safe metadata, zero credentials!)
    recent_jobs = [
        {"id": j.id[:8], "job_type": j.job_type, "status": j.status, "attempts": j.attempts, "error": (j.error_message or "")[:120], "created_at": str(j.created_at or "")[:19]}
        for j in db.query(ProductionJob).order_by(ProductionJob.created_at.desc()).limit(8).all()
    ]
    recent_qa = [
        {"id": q.id[:8], "project_id": (q.project_id or "")[:8], "score": q.overall_score, "passed": q.passed, "defects_count": len(q.defects or [])}
        for q in db.query(QualityReport).order_by(QualityReport.created_at.desc()).limit(6).all()
    ]
    recent_pub = [
        {"id": p.id[:8], "platform": p.platform, "approval": p.approval_status, "publish": p.publish_status, "privacy": p.privacy_status}
        for p in db.query(PublishingRecord).order_by(PublishingRecord.created_at.desc()).limit(6).all()
    ]
    recent_execs = [
        {"agent": e.agent_name, "provider": e.provider_used, "status": e.status, "ms": e.duration_ms}
        for e in db.query(AgentExecution).order_by(AgentExecution.started_at.desc()).limit(8).all()
    ]

    return {
        "ok": True,
        "read_only": True,
        "storage_engine": "SQLite WAL (local D:\\projects\\CreatorAIFactory\\storage\\caif.db)",
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "counts": counts,
        "pipeline_stages": stages,
        "honest_gaps": gaps,
        "samples": {
            "jobs": recent_jobs,
            "quality_reports": recent_qa,
            "publishing": recent_pub,
            "agent_executions": recent_execs,
        },
    }


def evaluate_interview_answer(db: Session, question_id: str, answer_text: str) -> dict[str, Any]:
    q = next((x for x in INTERVIEW_QUESTIONS if x["id"] == question_id), None)
    if not q:
        return {"ok": False, "error": "Interview question not found."}
    txt = (answer_text or "").strip()
    if len(txt) < 20:
        return {"ok": False, "error": "Write at least a brief engineering answer (20+ chars) before submitting."}
    low = txt.lower()
    hits = [k for k in q["rubric_keywords"] if k in low]
    misses = [k for k in q["rubric_keywords"] if k not in low]
    # Honest rubric weighting: 75% concept hits + 25% structured depth length
    concept_score = (len(hits) / max(1, len(q["rubric_keywords"]))) * 75.0
    depth_score = min(25.0, (len(txt.split()) / 60.0) * 25.0)
    score = round(min(100.0, concept_score + depth_score), 1)
    row = SimulationAttempt(
        attempt_type="interview_practice",
        target_key=q["id"],
        domain=q["domain"],
        hypothesis=txt[:4000],
        level3_architect="",
        evaluation_score=score,
        feedback={"concepts_covered": hits, "concepts_missing": misses[:5]},
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "ok": True,
        "attempt_id": row.id,
        "score": score,
        "concepts_covered": hits,
        "concepts_missing": misses[:5],
        "interviewer_note": (
            "Strong senior-level coverage! Now defend one alternative trade-off aloud." if score >= 80
            else ("Solid foundation — sharpen your answer by explicitly addressing the missing concepts listed above." if score >= 55
                  else "Keep practicing: start with requirements/SLA, then mechanism, failure mode, and trade-off.")
        ),
    }


def critique_architecture_socratic(design_text: str, tradeoffs_text: str, case_key: str = "") -> dict[str, Any]:
    """Solution Architect Socratic critique identifying missing pillars, risks, and guiding questions."""
    combined = f"{design_text} {tradeoffs_text}".lower()
    case = next((c for c in ARCHITECT_CASE_STUDIES if c["key"] == case_key), None)
    pillars = {
        "requirements_nfr": ("latency", "rpo", "rto", "sla", "throughput", "volume", "scale", "tps"),
        "ingestion_and_schema": ("cdc", "kafka", "event hub", "adf", "batch", "stream", "bronze", "silver", "gold", "scd2", "schema", "partition"),
        "reliability_recovery": ("retry", "dlq", "backoff", "idempotent", "checkpoint", "watermark", "backfill", "fail", "dr", "geo"),
        "security_governance": ("rbac", "pii", "phi", "acl", "vault", "identity", "private endpoint", "mask", "audit", "unity catalog", "hipaa", "gdpr"),
        "observability_ops": ("monitor", "alert", "log", "lineage", "quality", "reconcil", "slo", "drift", "metric"),
        "cost_tradeoffs": ("cost", "finops", "spot", "tier", "trade-off", "tradeoff", "budget", "auto-stop", "alternative", "compress"),
    }
    covered = {k: any(tok in combined for tok in toks) for k, toks in pillars.items()}
    missing = [k for k, ok in covered.items() if not ok]
    guiding_questions = []
    qmap = {
        "requirements_nfr": "What are your exact RPO, RTO, data volume, and P99 latency targets?",
        "ingestion_and_schema": "How are records partitioned and keyed so updates/joins stay skew-free and auditable?",
        "reliability_recovery": "If a poison-pill message arrives at 3 AM, where does it go and how do you backfill safely?",
        "security_governance": "Where are credentials stored, how is network traffic isolated, and who can unmask PII/PHI?",
        "observability_ops": "How will you detect silent row drops or schema drift before a stakeholder calls?",
        "cost_tradeoffs": "Which architectural choice saves the most compute/storage cost, and what alternative did you reject?",
    }
    for m in missing:
        guiding_questions.append(qmap[m])
    return {
        "pillars_covered": covered,
        "missing_pillars": missing,
        "score": round((sum(1 for v in covered.values() if v) / len(pillars)) * 100.0, 1),
        "guiding_questions": guiding_questions,
        "case_hint": (case["cost_tradeoffs"] if case and missing else ""),
    }


def ask_architect_mentor(
    db: Session,
    role: str,
    question: str,
    context_topic: str = "",
) -> dict[str, Any]:
    """Role-aware AI Architect Mentor (reuses existing ProviderRegistry, offline ₹0 fallback)."""
    rmeta = next((r for r in MENTOR_ROLES if r["id"] == role), MENTOR_ROLES[0])
    q = (question or "").strip()
    if not q:
        return {"ok": False, "error": "Enter a question for the AI Architect Mentor."}

    # Gather real learner gaps so advice is personalized (zero fake progress!)
    attempts = db.query(SimulationAttempt).order_by(SimulationAttempt.created_at.desc()).limit(5).all()
    weak_note = ""
    if attempts:
        low_ones = [f"{a.target_key} ({a.evaluation_score}%)" for a in attempts if float(a.evaluation_score) < 75]
        if low_ones:
            weak_note = f"Learner recent gaps: {', '.join(low_ones[:3])}."
    real_exp_count = db.query(EngineeringExperience).count()
    obs_fail_note = ""
    try:
        from app.database.models import AcademyProductionObservation
        failed_obs = (
            db.query(AcademyProductionObservation)
            .filter(AcademyProductionObservation.status.in_(["failed", "waiting_for_provider"]))
            .order_by(AcademyProductionObservation.updated_at.desc())
            .limit(2)
            .all()
        )
        if failed_obs:
            obs_fail_note = " Observed CAIF runs needing review: " + ", ".join(f"{o.job_id[:8]}({o.status})" for o in failed_obs) + "."
    except Exception:
        pass

    # Try free local/cloud LLM via existing ProviderRegistry
    try:
        from app.providers.registry import ProviderRegistry
        reg = ProviderRegistry()
        prompt = (
            f"Role: {rmeta['label']} — {rmeta['focus']}\n"
            f"Context topic: {context_topic or 'General Data Engineering & Solution Architecture'}\n"
            f"{weak_note}{obs_fail_note} Live CAIF experiences logged: {real_exp_count}.\n"
            "Rules: Encourage Socratic reasoning before handing over full solutions. Never claim live cloud execution occurred. Label simulations honestly.\n\n"
            f"Learner Question: {q}"
        )
        llm_res = reg.generate_text(prompt, system="Senior Data Engineer & Solution Architect mentor. Concise, accurate, ₹0.", max_tokens=550, temperature=0.35)
        if llm_res and llm_res.get("ok") and len(str(llm_res.get("text") or "").strip()) >= 40:
            return {
                "ok": True,
                "mode": f"live_free_llm ({llm_res.get('provider', 'ollama')})",
                "role": rmeta["id"],
                "role_label": rmeta["label"],
                "answer": str(llm_res["text"]).strip(),
            }
    except Exception:
        pass

    # Deterministic ₹0 offline Socratic response grounded in Academy knowledge
    ql = q.lower()
    bullets = [f"**[{rmeta['label']} — Offline ₹0 Mentor Mode]**"]
    if context_topic:
        bullets.append(f"**Topic focus:** {context_topic}")
    if rmeta["id"] == "solution_architect":
        crit = critique_architecture_socratic(q, "", "")
        bullets.append(f"**Socratic Architecture Checklist (covered `{crit['score']}%` in your prompt):**")
        for gq in crit["guiding_questions"][:4]:
            bullets.append(f"- {gq}")
        bullets.append("**Next step:** Write out your assumptions for those pillars and submit in the **Architecture Workshop** tab for rubric scoring.")
    elif rmeta["id"] == "technical_interviewer":
        sample_q = INTERVIEW_QUESTIONS[0]
        for iq in INTERVIEW_QUESTIONS:
            if any(tok in ql for tok in iq["domain"].split("_")):
                sample_q = iq
                break
        bullets.append(f"**Interview Prompt ({sample_q['level']} · {sample_q['time_limit_min']} min):**\n{sample_q['question']}")
        bullets.append("Structure your reply as: **1) Clarify NFRs → 2) Core Mechanism → 3) Failure Mode → 4) Trade-off & Alternative.**")
    elif rmeta["id"] == "production_troubleshooting_mentor":
        bullets.append("**Hypothesis-Driven Incident Method:**\n1. Freeze blast radius (disable retries / isolate bad partition).\n2. Compare last green vs first red run (schema, volume, code, IAM/DNS).\n3. Form 2 falsifiable hypotheses and check actual logs/metrics (`Live CAIF Data` or `Production Incidents`).\n4. Fix idempotently + backfill + add automated alert/test.")
    elif rmeta["id"] == "azure_data_architect":
        bullets.append("**Azure Architect Lens (Conceptual — zero live cloud attached):**\n- **Security first:** VNet-injected compute, Private Endpoints + Private DNS, Managed Identities (no storage keys), Entra ID RBAC.\n- **Cost & SLA:** Separate ADF metadata-driven orchestration from Databricks Job Clusters (auto-terminate + Spot where safe).\n- Compare against AWS/GCP equivalents inside the **Cloud & Databricks** tab.")
    elif rmeta["id"] == "databricks_specialist":
        bullets.append("**Databricks / Lakehouse Lens:**\n- Check Delta transaction log (`_delta_log`), file sizes (`128–256 MB` sweet spot), Z-ORDER / Liquid Clustering, AQE skew handling, and Unity Catalog 3-level namespace governance.\n- Test SQL logic locally in **Hands-on Labs (DuckDB)** and inspect Spark skew math in the simulator.")
    elif rmeta["id"] in ("sql_mentor", "python_mentor", "pyspark_specialist", "sql_python_pyspark_mentor"):
        bullets.append(
            "**3-Level Engineering Breakdown:**\n"
            "- **Developer:** Confirm input/output schema, NULL handling, and exact query/function result in **Hands-on Labs**.\n"
            "- **Senior Engineer:** Inspect `EXPLAIN` plans, SCD2 fan-out (`is_current=true` or `BETWEEN valid_from AND valid_to`), skew keys (`NULL`/`GUEST`), shuffle counts, and Python generator/typing clarity.\n"
            "- **Solution Architect:** Choose batch vs streaming, broadcast vs salted joins, partitioning, and FinOps compute policies based on SLA and growth."
        )
    elif rmeta["id"] == "genai_engineer_mentor":
        bullets.append(
            "**GenAI Engineering Lens (connected to CAIF & Enterprise RAG):**\n"
            "- Separate visual cues from spoken text (like CAIF's `ScriptwriterLyricsAgent`) and validate JSON schemas.\n"
            "- For enterprise RAG: chunking + metadata versioning + hybrid BM25/vector + per-user ACL filtering + faithfulness evals.\n"
            "- Compare local 3B quantized models (₹0, privacy, offline) vs free-tier cloud models (higher quality, quota limits)."
        )
    elif rmeta["id"] == "agentic_ai_mentor":
        bullets.append(
            "**Agentic AI Lens (grounded in CAIF's LangGraph Orchestrator):**\n"
            "- Check `Live Production Experience` → `orchestrator_run` to inspect real LangGraph nodes, conditional `waiting_for_provider` branches, and bounded QA self-repair.\n"
            "- Enforce least-privilege MCP tool scopes, max retry bounds, per-node checkpoints, and non-bypassable Human-in-the-Loop gates before side effects."
        )
    else:
        bullets.append("**First-Principles Breakdown:**\n1. Identify the data source, format, and contract.\n2. Decide batch vs streaming from business latency (not hype).\n3. Design idempotent storage + quality gates + monitoring.\n4. Run a real local exercise inside **Hands-on Labs** to prove understanding.")

    if weak_note or obs_fail_note:
        bullets.append(f"*{(weak_note + obs_fail_note).strip()}*")
    bullets.append("*Note: Offline deterministic guidance (₹0, zero paid APIs). Live LLM turns on automatically when Ollama or a free configured API is reachable.*")
    return {
        "ok": True,
        "mode": "offline_architect_mentor",
        "role": rmeta["id"],
        "role_label": rmeta["label"],
        "answer": "\n\n".join(bullets),
    }


def build_learner_portfolio(db: Session) -> dict[str, Any]:
    """Unified honest skill & portfolio summary — NEVER awards mastery for simply opening a lesson."""
    attempts = db.query(SimulationAttempt).order_by(SimulationAttempt.created_at.desc()).all()
    lesson_progs = db.query(AcademyLessonProgress).all()
    mod_progs = db.query(AcademyProgress).all()
    quizzes_passed = sum(1 for lp in lesson_progs if lp.status == "assessment_passed")
    labs_validated = sum(1 for lp in lesson_progs if lp.lab_validated)
    designs = [a for a in attempts if a.attempt_type == "design_challenge"]
    interviews = [a for a in attempts if a.attempt_type == "interview_practice"]
    incidents = [a for a in attempts if a.attempt_type == "incident_simulation"]
    lessons_opened = sum(1 for lp in lesson_progs if lp.status in ("in_progress", "completed", "assessment_passed", "revision_required"))

    def _avg(rows: list[Any]) -> float:
        return round(sum(float(r.evaluation_score) for r in rows) / len(rows), 1) if rows else 0.0

    # Honest multi-axis readiness (reads do NOT inflate scores!)
    axes = [
        {"skill": "Conceptual Understanding (Quizzes)", "evidence": f"{quizzes_passed} quiz(zes) passed", "score": min(100.0, quizzes_passed * 20.0)},
        {"skill": "SQL / Python Coding (Validated Labs)", "evidence": f"{labs_validated} lab(s) validated", "score": min(100.0, labs_validated * 25.0)},
        {"skill": "Production Troubleshooting (Simulations)", "evidence": f"{len(incidents)} incident(s) solved", "score": _avg(incidents)},
        {"skill": "Architecture Design (Workshop Reviews)", "evidence": f"{len(designs)} case study review(s)", "score": _avg(designs)},
        {"skill": "Technical Interview Readiness", "evidence": f"{len(interviews)} interview answer(s)", "score": _avg(interviews)},
    ]

    artifacts = [
        {
            "id": a.id,
            "type": a.attempt_type,
            "target": a.target_key,
            "domain": a.domain,
            "score": float(a.evaluation_score),
            "created_at": str(a.created_at or "")[:19],
        }
        for a in attempts[:20]
    ]
    return {
        "honest_policy": "Competency badges are NEVER awarded just for opening a lesson — only quizzes, validated labs, incident simulations, design reviews, and scored interviews count.",
        "summary": {
            "modules_total": db.query(AcademyModule).count(),
            "lessons_total": db.query(AcademyLesson).count(),
            "lessons_opened": lessons_opened,
            "modules_marked_read": sum(1 for p in mod_progs if p.item_type == "module" and p.completed),
            "quizzes_passed": quizzes_passed,
            "labs_validated": labs_validated,
            "incidents_solved": len(incidents),
            "designs_submitted": len(designs),
            "interviews_practiced": len(interviews),
        },
        "readiness_axes": axes,
        "portfolio_artifacts": artifacts,
    }


def get_learning_path_payload(db: Session) -> dict[str, Any]:
    mods = {m.module_number: m for m in db.query(AcademyModule).all()}
    levels = []
    for lv in LEARNING_PATH_LEVELS:
        lv_mods = []
        for mn in lv["module_numbers"]:
            m = mods.get(mn)
            if m:
                lc = db.query(AcademyLesson).filter(AcademyLesson.module_number == mn).count()
                lv_mods.append({"id": m.id, "module_number": m.module_number, "slug": m.slug, "title": m.title, "level": m.level, "track": m.track, "lessons_count": lc})
        levels.append({**lv, "modules": lv_mods})
    return {
        "levels": levels,
        "specialist_tracks": [
            {
                **tr,
                "modules": [
                    {"id": mods[mn].id, "module_number": mn, "slug": mods[mn].slug, "title": mods[mn].title, "level": mods[mn].level, "track": mods[mn].track}
                    for mn in tr["module_numbers"] if mn in mods
                ],
            }
            for tr in SPECIALIST_AI_TRACKS
        ],
        "cloud_equivalence": CLOUD_EQUIVALENCE_MATRIX,
        "industry_docs": INDUSTRY_DOCS_CATALOG,
    }


def list_lab_datasets_public() -> list[dict[str, Any]]:
    return [
        {"id": ds_id, "label": ds["label"], "domain": ds["domain"], "presets": ds["presets"]}
        for ds_id, ds in LAB_DATASETS.items()
    ]


def list_interview_questions_public() -> list[dict[str, Any]]:
    return [
        {k: v for k, v in q.items() if k != "rubric_keywords"}
        for q in INTERVIEW_QUESTIONS
    ]

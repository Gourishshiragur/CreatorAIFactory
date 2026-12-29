"""Deep Senior/Architect Data Engineering Lessons (Modules 11–13):
Data Contracts & Reconciliation, FinOps/Cost Tuning, DataOps CI/CD & Backfills,
Observability/OpenLineage/SLOs, Lakehouse vs Warehouse vs Mesh, Security/PII/DR.
"""

from __future__ import annotations

from .schema import build_lesson

LESSONS_DE_DEPTH_M11_M13: list[dict] = [
    # -------------------------------------------------------------------------
    # M11-L02: Data Contracts, Data Quality & Source-to-Target Reconciliation
    # -------------------------------------------------------------------------
    build_lesson(
        module_number=11, lesson_number=2,
        slug="m11-l02-data-contracts-quality-reconciliation",
        title="Data Contracts, Automated Data Quality Gates & Financial Reconciliation",
        difficulty="advanced", estimated_minutes=45,
        a_simple=(
            "A pipeline can finish 'Green' and still destroy trust if upstream drops a column, sends duplicate payments, "
            "or misses 4% of yesterday's orders. **Data Contracts** stop bad data at the producer border, and "
            "**Reconciliation** mathematically proves Bronze, Silver, and Gold match the source down to the last cent."
        ),
        a_definition=(
            "A **Data Contract** is a versioned schema + semantic + SLA agreement between a producer and downstream consumers. "
            "**Data Quality Gates** validate completeness, uniqueness, freshness, domain bounds, and referential integrity. "
            "**Reconciliation** compares row counts, monetary sums, and deterministic row hashes between source and target."
        ),
        a_why=(
            "Silent data corruption is far more expensive than a failed job: executives make wrong pricing or regulatory decisions "
            "for weeks before anyone notices. Automated gates + quarantine tables turn silent bugs into loud, recoverable events."
        ),
        a_analogy=(
            "Think of airport customs + bank end-of-day balancing: customs rejects invalid passports at the gate (contract/DQ), "
            "and the vault teller confirms opening cash + deposits - withdrawals == closing cash (reconciliation)."
        ),
        a_where_used=[
            "Banking ledger & payment settlement pipelines",
            "Retail revenue dashboards & regulatory SOX/IFRS reporting",
            "Multi-team API/Kafka event-driven ingestion platforms",
        ],
        a_prerequisites=["M02 SQL window functions & CTEs", "M09 Delta Lake MERGE & CDC"],
        b_architecture=(
            "Producer → Schema Registry / Contract YAML (CI-enforced) → Bronze Raw → DQ Gate (Expectations / DLT / Great Expectations) "
            "→ Split: Valid → Silver | Invalid → Quarantine DLQ Table + Alert → Gold → Reconciliation Job (Source vs Gold delta == 0)."
        ),
        b_components=[
            "Contract YAML (owner, columns, types, nullability, freshness SLA, deprecation window)",
            "DQ Dimensions: Completeness, Uniqueness, Validity, Timeliness, Referential Integrity, Consistency",
            "Quarantine / Dead-Letter table (`_quarantine` with `error_reason`, `ingested_at`, `raw_payload`)",
            "Control/Reconciliation audit table (`source_cnt`, `target_cnt`, `source_amt`, `target_amt`, `diff_pct`, `status`)",
            "Circuit Breaker: fail pipeline if bad-row ratio > threshold (e.g. > 0.5%)",
        ],
        b_internal_execution=(
            "1) Run contract schema diff before processing. 2) Tag every incoming row with boolean DQ rule flags (do NOT drop silently). "
            "3) Route failing rows to quarantine table preserving full raw JSON for replay. 4) Compute reconciliation aggregates on "
            "the same watermark window across source & target. 5) Promote Gold only when `abs(source_sum - target_sum) <= 0.01`."
        ),
        b_data_flow="Source Snapshot → Contract Check → Silver DQ Router → (Valid → Gold | Invalid → Quarantine) → Reconciliation Ledger → Alert/Approve.",
        b_lifecycle=[
            "Define contract version (`v1.0.0`) with producer owner & Slack channel.",
            "Automate contract checks in producer PR CI before breaking fields merge.",
            "Monitor daily DQ score & quarantine row trend over 30-day rolling baseline.",
            "Replay quarantined records cleanly after root-cause fix (idempotent MERGE).",
        ],
        b_diagram=(
            "[Producer] --> [Contract Check]\n"
            "                    |\n"
            "             [DQ Rule Evaluator]\n"
            "              /               \\\n"
            "        (PASS)                 (FAIL -> reason logged)\n"
            "          |                        |\n"
            "    [Silver / Gold]         [Quarantine Table]\n"
            "          \\                        /\n"
            "      [Reconciliation: src_amt == valid_amt + quar_amt]"
        ),
        c_objective="Run an executable DuckDB SQL financial reconciliation & DQ audit query matching source vs target + quarantine (ACTUAL EXECUTION).",
        c_scenario="Yesterday's payment batch had 1 duplicate transaction and 1 negative amount quarantined. Prove mathematically that no money vanished.",
        c_input_data="In-memory DuckDB CTEs modeling `src_txns`, `silver_txns`, and `quarantine_txns`.",
        c_steps=[
            "Run the SQL query to compute row counts and sum amounts per layer.",
            "Check `unexplained_diff` — it MUST equal `0.00` (`source == silver + quarantine`).",
            "Observe why comparing `source` vs `silver` alone creates a false alarm!",
        ],
        c_language="sql", c_lab_runner="sql",
        c_starter_code="-- Execute reconciliation proving source = silver + quarantine",
        c_code=(
            "WITH src_txns AS (\n"
            "  SELECT * FROM (VALUES\n"
            "    (101, 250.00), (102, 100.00), (103, -50.00), (104, 400.00)\n"
            "  ) AS t(txn_id, amount)\n"
            "), silver_txns AS (\n"
            "  SELECT * FROM (VALUES\n"
            "    (101, 250.00), (102, 100.00), (104, 400.00)\n"
            "  ) AS t(txn_id, amount)\n"
            "), quarantine_txns AS (\n"
            "  SELECT * FROM (VALUES\n"
            "    (103, -50.00, 'NEGATIVE_AMOUNT')\n"
            "  ) AS t(txn_id, amount, reason)\n"
            ")\n"
            "SELECT\n"
            "  (SELECT COUNT(*) FROM src_txns) AS src_rows,\n"
            "  (SELECT COUNT(*) FROM silver_txns) AS silver_rows,\n"
            "  (SELECT COUNT(*) FROM quarantine_txns) AS quar_rows,\n"
            "  (SELECT SUM(amount) FROM src_txns) AS src_amt,\n"
            "  (SELECT SUM(amount) FROM silver_txns) + (SELECT SUM(amount) FROM quarantine_txns) AS accounted_amt,\n"
            "  (SELECT SUM(amount) FROM src_txns) - ((SELECT SUM(amount) FROM silver_txns) + (SELECT SUM(amount) FROM quarantine_txns)) AS unexplained_diff;"
        ),
        c_line_by_line=[
            ("src_txns / silver_txns / quarantine_txns", "Models the three-way ledger required for auditable financial pipelines."),
            ("accounted_amt", "Proves every cent either landed cleanly in Silver OR is explicitly tracked in Quarantine."),
            ("unexplained_diff", "Your hard CI/CD & release gate — any non-zero value halts Gold publishing immediately!"),
        ],
        c_expected_output="`src_rows=4, silver_rows=3, quar_rows=1, src_amt=700.00, accounted_amt=700.00, unexplained_diff=0.00`",
        c_validation="Verify `unexplained_diff == 0.00` and `src_rows == silver_rows + quar_rows`.",
        c_solution_explanation="Three-way reconciliation separates expected DQ rejections (quarantined) from real silent data loss (unexplained diff).",
        d_scenarios=[
            "Daily T+0 bank settlement proving 50M rows balance to ₹0.00 difference before regulatory submission.",
            "E-commerce order pipeline enforcing contract checks on upstream checkout microservice JSON events.",
        ],
        d_prod_arch="Soda Core / Great Expectations / DLT Expectations + Delta quarantine table + reconciliation audit table + PagerDuty/Teams alert.",
        d_scalability="Use hash-bucketed reconciliation (`crc32`/`xxhash64` XOR or sum per partition) so comparing 10B rows takes seconds instead of full outer joins.",
        d_reliability="Never silently `DROP` invalid rows; persist raw payload + rule ID + run_id for deterministic replay.",
        d_security="Mask PII columns inside quarantine tables using the same Unity Catalog policies as Silver.",
        d_governance="Tie every contract to a named producer team, SLA metric, and automated version deprecation window.",
        d_monitoring="Track DQ pass %, quarantine growth rate, schema-change alerts, and reconciliation latency.",
        d_cost="Push counts/sums to pushed-down metadata stats & partition pruning; avoid full-table scans on unchanged historical partitions.",
        e_failures=[
            {"symptom": "Row counts match, yet revenue report is wrong by $420k", "root_cause": "Floating-point rounding or currency conversion bug (missing FX join fallback).", "fix": "Always store money as `DECIMAL(18,2)` and reconcile `SUM(amount)` by currency, never row counts alone."},
            {"symptom": "Pipeline fails every Monday morning with 0.01% nulls", "root_cause": "Hard-coded `FAIL` threshold too strict for noisy vendor feeds.", "fix": "Route rare bad rows to quarantine & alert; only hard-fail the DAG if bad-row ratio exceeds threshold (e.g. `> 1%`)."},
        ],
        f_alternatives=[
            {"option": "Great Expectations / Soda Core", "pros": "Rich expectation libraries & HTML docs", "cons": "Extra runtime overhead on huge Spark DataFrames"},
            {"option": "Databricks DLT Expectations / native SQL checks", "pros": "Zero extra engine; native `DROP`/`FAIL`/`WARN` actions", "cons": "Platform-coupled to Databricks"},
        ],
        f_tech_selection="Use native SQL/DLT expectations on hot-path streaming and Soda/contract YAML in CI for cross-platform portability.",
        f_capacity="Budget ~5–12% extra compute for single-pass DQ tagging + bucketed partition reconciliation.",
        f_perf_tradeoffs="Computing DQ metrics inside the same write pass (`withColumn` flags) is ~3× cheaper than re-reading Silver afterwards.",
        f_adr_note="ADR-DQ-01: Adopt three-way reconciliation (`src == valid + quarantine`) with `DECIMAL(18,2)` for all financial tables.",
        g_mcqs=[
            {"q": "Why is comparing row counts alone insufficient for banking reconciliation?", "options": ["Row counts are slow", "Amounts/currencies can corrupt while row counts still match", "SQL cannot count nulls", "Delta ignores counts"], "answer_index": 1, "explanation": "Corrupted totals, duplicated amounts, or dropped decimals leave row count identical."},
            {"q": "What should happen to a single invalid row in a 10M-row batch?", "options": ["Silently drop it", "Delete the whole table", "Route it to a quarantine table with reason & raw payload", "Replace null with 0 silently"], "answer_index": 2, "explanation": "Quarantine preserves auditability and enables replay without hiding defects or halting unrelated valid data."},
        ],
        g_coding_task="Extend the SQL lab to compute `bad_row_pct` and return `'CIRCUIT_OPEN'` if `bad_row_pct > 5.0`.",
        g_debugging_challenge="A pipeline passes reconciliation daily yet downstream BI doubles Friday revenue. What join/watermark bug causes this?",
        g_scenario_question="Upstream microservice wants to rename `user_id` to `customer_id` tomorrow. How does a Data Contract protect 12 downstream teams?",
        g_interviews=[
            {"q": "Explain the difference between schema validation and semantic data quality.", "a": "Schema validation checks structure/types (`amount` is DECIMAL). Semantic DQ checks business truth (`amount > 0`, valid currency, order date not in year 2099)."},
            {"q": "How do you reconcile two 5B-row tables cheaply?", "a": "Partition by date, compare `(cnt, sum(amount), sum(xxhash64(row)))` per partition first; only drill down row-by-row inside mismatched partitions."},
        ],
        g_design_challenge="Design an automated contract + quarantine + reconciliation platform across 40 microservices feeding a single Gold finance lakehouse.",
        caif_source_refs=[{"path": "backend/app/services/qa_service.py", "note": "CAIF applies strict automated gates before marking media ready."}],
        references=[{"title": "Data Contracts Specification", "url": "https://datacontract.com/"}],
    ),

    # -------------------------------------------------------------------------
    # M11-L03: FinOps, Compute Sizing & Cost-Per-TB Optimization
    # -------------------------------------------------------------------------
    build_lesson(
        module_number=11, lesson_number=3,
        slug="m11-l03-data-engineering-finops-cost-tuning",
        title="Data Engineering FinOps: Cluster Sizing, Liquid Clustering, Photon & Cost-Per-TB",
        difficulty="advanced", estimated_minutes=45,
        a_simple=(
            "A senior engineer makes a pipeline work; a staff/architect makes it run **4× cheaper** without slowing SLAs. "
            "Cloud data bills explode from idle clusters, tiny files, full-table scans, cross-region egress, and oversized always-on warehouses."
        ),
        a_definition=(
            "**Data FinOps** applies unit-economics measurement (`$/TB scanned`, `DBU/job`, `$/1M rows processed`) to optimize compute, storage, "
            "clustering, caching, and orchestration across lakehouse and warehouse platforms."
        ),
        a_why=(
            "Uncontrolled auto-scaling clusters and uncompacted Delta tables routinely burn $20k–$200k/month in wasted cloud spend "
            "with zero business value — making cost optimization one of the highest-ROI senior DE skills."
        ),
        a_analogy=(
            "Leaving a 32-node Databricks cluster running overnight for a 4-minute job is like renting a stadium 24/7 just to play a 10-minute warm-up."
        ),
        a_where_used=[
            "Monthly cloud bill audits & budget forecasting on Azure/AWS/GCP",
            "Right-sizing Databricks Jobs clusters vs SQL Warehouses vs Serverless",
            "Designing cost-aware Bronze/Silver/Gold retention & tiering policies",
        ],
        a_prerequisites=["M07 Databricks Clusters & Billing", "M08 Spark Shuffle & Partitioning"],
        b_architecture=(
            "System Billing Tables (`system.billing.usage`, Azure Cost Export) → Unit Cost Calculator (`DBU * rate + VM + Storage + Egress`) "
            "→ Top-10 Expensive Jobs Pareto Report → Automated Optimization Actions (Spot workers, Auto-termination, Liquid Clustering, `OPTIMIZE`/`VACUUM`, Photon A/B benchmark)."
        ),
        b_components=[
            "All-Purpose Cluster (expensive interactive) vs Job Cluster (ephemeral, ~60% cheaper DBU rate)",
            "Driver vs Worker Spot/On-Demand strategy (never put Spark driver on Spot!)",
            "Liquid Clustering (`CLUSTER BY (date, tenant_id)`) replacing brittle manual partitions + Z-ORDER",
            "Storage tiering: Hot (recent 30–90d) → Cool → Archive + `VACUUM` retention",
            "Photon vectorized engine (faster on SQL/joins, check break-even on DBU multiplier!)",
        ],
        b_internal_execution=(
            "1) Measure baseline runtime + DBU + VM cost over 7 runs. 2) Check Spark UI: is job CPU-bound, shuffle-bound, or small-file I/O-bound? "
            "3) Apply ONE change at a time (e.g., switch to Job cluster + auto-terminate 10m; or enable Liquid Clustering). "
            "4) Re-measure `total_cost = runtime_hr * (dbu_hr * dbu_price + vm_hr)`. Note: faster runtime on Photon only saves money if speedup > DBU multiplier!"
        ),
        b_data_flow="Billing Telemetry → Cost-per-Job Attribution → Bottleneck Classification → Controlled A/B Tuning → Budget Alert.",
        b_lifecycle=[
            "Tag every cluster/job with `team`, `env`, `pipeline`, `cost_center` (mandatory via Cluster Policy).",
            "Flag idle clusters, jobs > 2× 7-day median cost, and small files (< 32 MB avg).",
            "Benchmark Photon ON vs OFF before enabling globally.",
            "Review `$/TB` monthly alongside data-freshness SLA.",
        ],
        b_diagram=(
            "Total Job Cost = Runtime(hrs) × [(Driver_VM + N×Worker_VM) + (DBU/hr × $/DBU)]\n"
            "  All-Purpose Cluster: $0.55/DBU  vs  Job Cluster: $0.15–$0.30/DBU\n"
            "  Photon Break-Even: Speedup MUST exceed Photon DBU multiplier (e.g. >2x)!"
        ),
        c_objective="Run a real Python FinOps calculator to compare All-Purpose vs Job+Spot vs Photon cost-per-run and find the cheapest compliant option (ACTUAL EXECUTION).",
        c_scenario="A nightly 2 TB Silver-to-Gold ETL job runs on an All-Purpose cluster for 42 minutes. Evaluate three alternatives.",
        c_input_data="Illustrative cloud DBU/VM unit prices comparing baseline, Job+Spot, and Photon options.",
        c_steps=[
            "Execute the Python calculator.",
            "Compare total run cost and annualized spend (365 runs/year).",
            "Notice when Photon actually saves money vs costs more!",
        ],
        c_language="python", c_lab_runner="python",
        c_starter_code="# Compare nightly ETL cluster strategies & annual cost",
        c_code=(
            "# ACTUAL EXECUTION: Data Engineering FinOps Break-Even Calculator\n"
            "options = [\n"
            "    {'name': 'All-Purpose On-Demand (baseline)', 'min': 42, 'dbu_hr': 16, 'dbu_rate': 0.55, 'vm_hr': 4.80},\n"
            "    {'name': 'Job Cluster + Spot Workers',       'min': 44, 'dbu_hr': 16, 'dbu_rate': 0.22, 'vm_hr': 2.10},\n"
            "    {'name': 'Job Cluster + Photon (1.9x faster)','min': 22, 'dbu_hr': 38, 'dbu_rate': 0.22, 'vm_hr': 2.10},\n"
            "    {'name': 'Job Cluster + Liquid Clust (2.6x)','min': 16, 'dbu_hr': 16, 'dbu_rate': 0.22, 'vm_hr': 2.10},\n"
            "]\n"
            "for o in options:\n"
            "    hrs = o['min'] / 60.0\n"
            "    run_cost = hrs * (o['dbu_hr'] * o['dbu_rate'] + o['vm_hr'])\n"
            "    o['run_usd'] = round(run_cost, 2)\n"
            "    o['annual_usd'] = round(run_cost * 365, 2)\n"
            "cheapest = min(options, key=lambda x: x['annual_usd'])\n"
            "for o in options:\n"
            "    print(f\"{o['name']:36s} -> ${o['run_usd']:5.2f}/run  (${o['annual_usd']:8.2f}/yr)\")\n"
            "print('WINNER:', cheapest['name'])"
        ),
        c_line_by_line=[
            ("dbu_rate: 0.55 vs 0.22", "Running scheduled ETL on an interactive All-Purpose cluster pays ~2.5× more per DBU for zero benefit."),
            ("Photon (1.9x faster, 2.4x DBU)", "A classic trap! If Photon speeds up a job by 1.9× but multiplies DBUs by 2.4×, total cost actually rises vs plain Job cluster — always benchmark!"),
            ("Liquid Clustering (2.6x)", "Skipping unnecessary bytes via data layout cuts BOTH runtime AND DBU spend simultaneously."),
        ],
        c_expected_output="`WINNER: Job Cluster + Liquid Clust (2.6x)` saving ~85% vs the All-Purpose baseline.",
        c_validation="Verify Photon vs non-Photon break-even using actual runtime + VM + DBU telemetry.",
        c_solution_explanation="Data layout (pruning + compaction) beats throwing faster hardware at every query, and ephemeral Job clusters slash idle waste.",
        d_scenarios=[
            "Cutting a $90k/mo Databricks bill to $38k/mo with cluster policies, Spot workers, and Liquid Clustering.",
            "Forecasting multi-year lakehouse storage growth under 7-year compliance retention.",
        ],
        d_prod_arch="Mandatory cluster policy tags + nightly `system.billing.usage` Gold FinOps dashboard + anomaly Slack alerts.",
        d_scalability="Track normalized unit cost (`$/TB` processed) rather than raw bill — healthy growing companies keep `$/TB` flat or falling.",
        d_reliability="Keep Spark Driver on On-Demand VM (never Spot) so a Spot eviction only drops 1 executor instead of killing the whole job.",
        d_security="Restrict high-cost GPU/XL cluster sizes to approved IAM groups via Cluster Policies.",
        d_governance="Automated orphan-storage cleanup (`VACUUM`, unattached disks, forgotten dev clusters > 7d).",
        d_monitoring="Top-10 costliest queries, idle minutes %, Spot preemption rate, average Parquet file size.",
        d_cost="Optimize in order: (1) Stop idle/orphan spend → (2) Fix data layout/small files → (3) Move to Job/Spot → (4) Tune code/Photon.",
        e_failures=[
            {"symptom": "Monthly bill doubled overnight after enabling Photon everywhere", "root_cause": "Jobs were I/O or Python-UDF bound, so Photon didn't beat its DBU multiplier.", "fix": "Benchmark Photon strictly per workload; turn off on UDF-heavy or tiny jobs."},
            {"symptom": "Random job aborts 40 minutes into a nightly run", "root_cause": "Driver node placed on Spot instance got reclaimed.", "fix": "Set `first_on_demand = 1` (driver always on-demand) and enable retries."},
        ],
        f_alternatives=[
            {"option": "Serverless SQL / Jobs", "pros": "Zero idle spin-up waste, fast burst", "cons": "Higher per-DBU unit price on steady 24×7 jobs"},
            {"option": "Classic Ephemeral Job Clusters", "pros": "Lowest unit cost for predictable long batch ETL", "cons": "3–5 min cluster startup latency"},
        ],
        f_tech_selection="Serverless for bursty short (<10m) jobs & BI spikes; Spot-backed classic Job clusters for predictable heavy (>30m) ETL.",
        f_capacity="Target 128–512 MB Parquet files (ideal balance between parallelism and metadata overhead).",
        f_perf_tradeoffs="Over-partitioning creates millions of 200 KB files; under-partitioning causes full-table scans. Prefer Liquid Clustering (`<= 4` keys).",
        f_adr_note="ADR-FINOPS-01: Ban scheduled production ETL on All-Purpose clusters and enforce `cost_center` tags via Cluster Policy.",
        g_mcqs=[
            {"q": "Which node in a Spark cluster should NEVER run on a Spot instance?", "options": ["Worker 4", "Shuffle reader", "Spark Driver", "Cached executor"], "answer_index": 2, "explanation": "Losing the Driver kills the entire job and loses all progress, whereas losing a worker just recomputes its partitions."},
            {"q": "When does Photon actually INCREASE total job cost?", "options": ["When runtime speedup is smaller than the DBU price multiplier", "When Parquet files are 256 MB", "When using SQL joins", "Never"], "answer_index": 0, "explanation": "Always compare total `(runtime × total $/hr)` before and after."},
        ],
        g_coding_task="Add a `breakeven_speedup` formula to the Python calculator showing the minimum speedup Photon needs to beat `Job Cluster + Spot`.",
        g_debugging_challenge="A 100 GB table has 180,000 tiny 500 KB files. Explain how this spikes BOTH runtime and S3/ADLS API request charges.",
        g_scenario_question="Your CFO asks to cut Azure data costs by 35% in 60 days with zero SLA regressions. Give your ranked 4-step plan.",
        g_interviews=[
            {"q": "How do you diagnose whether a slow Spark job needs bigger nodes vs better partitioning?", "a": "Check Spark UI event timeline & task skew: straggler tasks or high GC/disk spill = skew/partitioning/code issue; uniformly maxed CPU with zero spill = genuinely compute-bound."},
            {"q": "Why prefer Liquid Clustering over classic Hive partitioning + Z-ORDER?", "a": "Avoids manual partition-skew traps, supports evolving clustering keys without rewriting old data, and compacts incrementally via predictive optimization."},
        ],
        g_design_challenge="Design an organization-wide FinOps guardrail framework for 120 data engineers sharing one Azure Databricks workspace.",
        caif_source_refs=[{"path": "backend/app/providers/secrets_and_policy.py", "note": "CAIF enforces strict ₹0 unit-cost policy in code, never silent paid fallback."}],
        references=[{"title": "Databricks Liquid Clustering & Cost Guide", "url": "https://docs.databricks.com/en/delta/clustering.html"}],
    ),

    # -------------------------------------------------------------------------
    # M12-L02: DataOps CI/CD, Testing PySpark & Zero-Downtime Backfills
    # -------------------------------------------------------------------------
    build_lesson(
        module_number=12, lesson_number=2,
        slug="m12-l02-dataops-cicd-testing-backfills",
        title="DataOps CI/CD: pytest for ETL, Databricks Asset Bundles & Atomic Blue-Green Backfills",
        difficulty="advanced", estimated_minutes=45,
        a_simple=(
            "Editing notebooks directly inside production is like fixing airplane engines mid-flight. **DataOps** applies software engineering discipline: "
            "Git PRs, automated unit tests on tiny sample tables, declarative deployment bundles, and **atomic blue-green swaps** for zero-downtime backfills."
        ),
        a_definition=(
            "**DataOps CI/CD** automates linting, SQL/PySpark unit testing, schema-migration validation, and multi-environment promotion "
            "(`dev → staging → prod`) via IaC/bundles (e.g., Databricks Asset Bundles, dbt CI, GitHub Actions)."
        ),
        a_why=(
            "Manual UI deployments cause configuration drift, untested edge-case nulls crashing 3 AM runs, and half-written corrupt tables during historical backfills."
        ),
        a_analogy=(
            "Blue-Green backfill = building a brand-new bridge right next to the old one, inspecting every bolt, and flipping traffic across in one instant — "
            "instead of ripping up the asphalt while cars are driving on it."
        ),
        a_where_used=[
            "Enterprise GitHub Actions / Azure DevOps pipelines for Databricks & ADF",
            "Reprocessing 2 years of historical Gold fact tables without breaking live dashboards",
            "Preventing broken SQL/PySpark merges before reaching production",
        ],
        a_prerequisites=["M03 Python & pytest", "M07 Databricks Jobs & Bundles", "M09 Delta Lake ACID"],
        b_architecture=(
            "PR Branch → GitHub Actions CI (`ruff` + `pytest` on tiny fixtures + SQL dry-run) → Merge to `main` → "
            "Staging Deploy (`databricks bundle deploy -t staging`) + Integration Smoke Test → Manual Prod Gate → Prod Deploy + Atomic Swap Backfill."
        ),
        b_components=[
            "Pure transformation functions (`def transform(df) -> df`) decoupled from I/O (`spark.read/write`)",
            "Databricks Asset Bundles (`databricks.yml`) defining jobs, clusters, permissions per target env",
            "Blue-Green / Shadow Table Backfill (`gold_orders_v2` → validate → `ALTER/RENAME` or Delta shallow clone swap)",
            "Rollback plan: Delta `RESTORE TABLE ... TO VERSION AS OF N`",
        ],
        b_internal_execution=(
            "1) Run unit tests on edge cases (empty input, nulls, duplicate keys, timezone boundary). 2) Build backfill into isolated shadow table `_v2`. "
            "3) Run parity diff (row count, null rates, revenue deltas explained). 4) Swap view pointer or rename atomically inside metadata transaction. "
            "5) Retain `_v1` for 7 days for instant 1-second rollback."
        ),
        b_data_flow="Git PR → Unit Tests → Staging Shadow Run → Parity Verification → Prod Atomic Promote → 7-Day Rollback Window.",
        b_lifecycle=[
            "Write pure transform + pytest edge-case tests first.",
            "Promote identical artifact/bundle across `dev → staging → prod` (zero UI hotfixes).",
            "Execute backfills idempotently in date-partition chunks (never overwrite whole table blindly!).",
        ],
        b_diagram=(
            "[PR] -> [CI: pytest + lint] -> [Staging Bundle] -> [Smoke + Parity]\n"
            "                                                          |\n"
            "[Gold_v2 Backfill] --(diff OK)--> [Atomic View/Swap] <---+\n"
            "     (Gold_v1 kept 7d for instant rollback!)"
        ),
        c_objective="Simulate an atomic blue-green backfill validator & idempotent partition runner in Python (ACTUAL EXECUTION).",
        c_scenario="You recalculated 3 historical partitions into `gold_v2`. Only flip the live pointer if ALL partitions pass row/sum checks!",
        c_input_data="Illustrative `v1` vs `v2` partition metrics simulating a schema/logic backfill where 1 partition is missing.",
        c_steps=[
            "Run the Python deployment gate.",
            "Notice how the gate blocks the swap when `2026-03` fails parity — leaving production `gold_v1` 100% untouched!",
        ],
        c_language="python", c_lab_runner="python",
        c_starter_code="# Verify blue-green shadow swap safety gate",
        c_code=(
            "# ACTUAL EXECUTION: Atomic Blue-Green Backfill Promotion Gate\n"
            "v1 = {'2026-01': (1000, 50000.0), '2026-02': (1120, 56000.0), '2026-03': (980, 49000.0)}\n"
            "v2 = {'2026-01': (1000, 50000.0), '2026-02': (1120, 56000.0), '2026-03': (0, 0.0)}  # broken chunk!\n"
            "active_pointer = 'gold_v1'\n"
            "errors = []\n"
            "for part, (old_cnt, old_amt) in v1.items():\n"
            "    new_cnt, new_amt = v2.get(part, (0, 0.0))\n"
            "    if new_cnt == 0 and old_cnt > 0:\n"
            "        errors.append(f'{part}: missing rows (old={old_cnt}, new=0)')\n"
            "    elif abs(new_amt - old_amt) / max(old_amt, 1.0) > 0.02:\n"
            "        errors.append(f'{part}: amount drift >2% (old={old_amt}, new={new_amt})')\n"
            "if not errors:\n"
            "    active_pointer = 'gold_v2'\n"
            "print({'promoted': not errors, 'active_pointer': active_pointer, 'errors': errors})"
        ),
        c_line_by_line=[
            ("active_pointer = 'gold_v1'", "Live BI dashboards stay pointed at intact v1 while v2 builds in isolation."),
            ("if new_cnt == 0 and old_cnt > 0", "Catches silently skipped backfill chunks before anyone sees zeroed dashboards."),
            ("if not errors: active_pointer = 'gold_v2'", "Only flip the pointer atomically once every check passes."),
        ],
        c_expected_output="`{'promoted': False, 'active_pointer': 'gold_v1', 'errors': ['2026-03: missing rows (old=980, new=0)']}`",
        c_validation="Production pointer must NEVER switch when any partition fails parity.",
        c_solution_explanation="Decoupling compute (shadow build) from cutover (atomic pointer swap) eliminates partial-overwrite outages.",
        d_scenarios=[
            "Fixing a tax-calculation bug across 36 months of invoice history with zero BI downtime.",
            "Promoting Databricks Asset Bundles cleanly across isolated `dev`/`staging`/`prod` Unity Catalogs.",
        ],
        d_prod_arch="GitHub Actions + `ruff`/`pytest` + `databricks.yml` bundles + shadow table swap + Delta Time Travel rollback.",
        d_scalability="Run backfills with bounded concurrency (e.g. 4–8 partitions at a time) so you don't starve live SLAs or hit DB throttling.",
        d_reliability="Design every backfill task to be safely re-runnable (`replaceWhere` or idempotent `MERGE`) on exact date partitions.",
        d_security="Run CI/CD with OIDC federated credentials (zero long-lived PAT tokens stored in GitHub Secrets).",
        d_governance="Require peer review + automated parity diff screenshot in every prod backfill PR.",
        d_monitoring="Track deployment frequency, change-failure rate (DORA), and mean time to restore (MTTR).",
        d_cost="Use tiny synthetic 10-row unit fixtures in CI (seconds, $0) rather than spinning up full prod clusters on every push.",
        e_failures=[
            {"symptom": "Backfill overwrote 6 months of prod data with duplicates", "root_cause": "Used `append` mode instead of `replaceWhere` / `MERGE` on a re-run.", "fix": "Always make partition writes idempotent and build into shadow table first."},
        ],
        f_alternatives=[
            {"option": "In-place `INSERT OVERWRITE`", "pros": "No extra storage", "cons": "Downtime/corrupt mid-run state if job fails halfway"},
            {"option": "Blue-Green Shadow Swap", "pros": "Zero downtime, instant rollback", "cons": "Temporary 2× storage for the backfilled period"},
        ],
        f_tech_selection="Use Blue-Green swap for critical Gold/finance tables; idempotent `replaceWhere` for routine daily incremental slices.",
        f_capacity="Plan temporary extra storage equal to the size of the backfilled window only (drop `_v1` after 7 days).",
        f_perf_tradeoffs="Running shadow builds at lower priority Spot queues cuts backfill cost ~60% without touching live jobs.",
        f_adr_note="ADR-DATAOPS-01: All production ETL transformations must be pure functions covered by pytest fixtures and promoted via CI bundles.",
        g_mcqs=[
            {"q": "Why separate `transform(df)` from `spark.read` / `spark.write`?", "options": ["Makes unit testing fast & local without touching prod storage", "Spark requires it", "Avoids Parquet", "Increases shuffle"], "answer_index": 0, "explanation": "Pure functions can be tested in milliseconds with tiny pytest DataFrames."},
            {"q": "How do you safely roll back a bad Gold backfill in Delta Lake?", "options": ["Re-type rows manually", "Drop the catalog", "Flip the view back / `RESTORE TABLE ... TO VERSION AS OF N`", "Wait for next month"], "answer_index": 2, "explanation": "Delta transaction logs + shadow pointers provide instant deterministic rollback."},
        ],
        g_coding_task="Modify the lab so `2026-03` passes `(980, 49500.0)` and verify `active_pointer` flips to `gold_v2`.",
        g_debugging_challenge="A staging deploy succeeds yet prod fails with `AnalysisException: table already exists`. What bundle/catalog config drift happened?",
        g_scenario_question="You must backfill 4 years (12 TB) of orders without slowing the hourly SLA job. Walk through your exact chunking & cutover plan.",
        g_interviews=[
            {"q": "What makes a data pipeline genuinely idempotent?", "a": "Running the same job 1 time or 5 times for the same logical date produces the exact same target table state with zero duplicates."},
            {"q": "What is the 'Slim CI' pattern in dbt / DataOps?", "a": "Building and testing only modified models and their direct downstream children inside a PR schema using production state manifests."},
        ],
        g_design_challenge="Design a complete GitOps DataOps pipeline (`dev → staging → prod`) with OIDC auth, contract gates, and automated rollback.",
        caif_source_refs=[{"path": "backend/tests/test_director_pack_and_import.py", "note": "CAIF verifies API & media pipelines with isolated automated pytest suites."}],
        references=[{"title": "Databricks Asset Bundles Docs", "url": "https://docs.databricks.com/en/dev-tools/bundles/index.html"}],
    ),

    # -------------------------------------------------------------------------
    # M12-L03: Observability, SLAs, OpenLineage & On-Call Runbooks
    # -------------------------------------------------------------------------
    build_lesson(
        module_number=12, lesson_number=3,
        slug="m12-l03-observability-openlineage-slos",
        title="Data Observability: Freshness SLIs/SLOs, OpenLineage Impact Analysis & Runbooks",
        difficulty="advanced", estimated_minutes=40,
        a_simple=(
            "If the CEO tells *you* that the dashboard is stale, you have no observability. "
            "**Data Observability** catches freshness, volume, schema, and distribution anomalies automatically and uses "
            "**Lineage** to instantly show which downstream dashboards break when one upstream table fails."
        ),
        a_definition=(
            "The 5 pillars of Data Observability are **Freshness**, **Volume**, **Schema**, **Distribution**, and **Lineage**. "
            "**SLI** is the measured indicator (e.g., data age in minutes), **SLO** is the internal target (e.g., 99.5% < 60m), "
            "and **SLA** is the external business commitment."
        ),
        a_why=(
            "Without lineage and SLO error budgets, teams either get flooded by 200 useless Slack alerts/day (alert fatigue) "
            "or stay completely blind until an executive escalates."
        ),
        a_analogy=(
            "Lineage is the building's electrical breaker map — when Fuse #4 trips, you know instantly which 3 rooms lose power without checking every light switch."
        ),
        a_where_used=[
            "On-call data platform operations & SEV-1 incident triage",
            "Column-level impact analysis before dropping or modifying Gold columns",
            "OpenLineage / Unity Catalog / Marquez metadata platforms",
        ],
        a_prerequisites=["M06 ADF Monitoring", "M07 Unity Catalog Lineage"],
        b_architecture=(
            "Pipelines emit OpenLineage (`START`/`COMPLETE`/`FAIL` + input/output datasets) → Lineage Graph DB → "
            "SLI Collector (freshness age, row-count z-score, null%) → SLO Burn-Rate Alert Router (SEV-1 page vs SEV-3 ticket)."
        ),
        b_components=[
            "OpenLineage standard JSON events (producer, job, run_id, inputs, outputs, facets)",
            "Blast-radius BFS/DFS graph traversal for upstream failure → downstream assets",
            "Freshness & volume anomaly detectors (compare against same day-of-week baseline!)",
            "Runbook URL embedded directly in every actionable alert",
        ],
        b_internal_execution=(
            "1) Record dataset `max(updated_at)` and `row_count` on each write. 2) Compute `age_min = now - max(updated_at)`. "
            "3) Compare against SLA threshold and historical day-of-week curve. 4) On breach, traverse lineage graph to attach exact "
            "impacted dashboards & owner tags directly into the single grouped alert."
        ),
        b_data_flow="Pipeline Run → Telemetry + OpenLineage Event → Graph & Anomaly Check → Actionable Grouped Alert + Runbook.",
        b_lifecycle=["Define SLO per Tier-1 Gold dataset", "Instrument lineage", "Test alert routing & silence noise", "Post-incident blameless review"],
        b_diagram=(
            "[raw_orders] ---> [stg_orders] ---> [fct_sales] ---> [CEO_Revenue_BI]\n"
            "     (FAIL)             |                 |                 |\n"
            "       +---- Lineage BFS Blast-Radius: 3 downstream impacted ----+"
        ),
        c_objective="Compute downstream blast radius & freshness SLO status from a lineage graph in Python (ACTUAL EXECUTION).",
        c_scenario="`raw_payments` just failed! Immediately identify every impacted downstream table and executive dashboard.",
        c_input_data="Directed adjacency graph of a Bronze → Silver → Gold → BI dependency tree.",
        c_steps=["Run BFS from `raw_payments`.", "Print the exact ordered blast radius and alert severity."],
        c_language="python", c_lab_runner="python",
        c_starter_code="# Traverse lineage graph to calculate exact incident blast radius",
        c_code=(
            "# ACTUAL EXECUTION: OpenLineage Blast-Radius & SLO Router\n"
            "lineage = {\n"
            "    'raw_payments': ['stg_payments'],\n"
            "    'stg_payments': ['fct_settlement', 'dim_fraud_risk'],\n"
            "    'fct_settlement': ['bi_cfo_cashflow', 'reg_sox_report'],\n"
            "    'dim_fraud_risk': ['ml_fraud_alerts'],\n"
            "}\n"
            "tier1 = {'bi_cfo_cashflow', 'reg_sox_report'}\n"
            "def blast_radius(failed_node):\n"
            "    seen, q = set(), [failed_node]\n"
            "    while q:\n"
            "        n = q.pop(0)\n"
            "        for nxt in lineage.get(n, []):\n"
            "            if nxt not in seen:\n"
            "                seen.add(nxt)\n"
            "                q.append(nxt)\n"
            "    return sorted(seen)\n"
            "impacted = blast_radius('raw_payments')\n"
            "sev = 'SEV-1' if any(x in tier1 for x in impacted) else 'SEV-3'\n"
            "print({'failed': 'raw_payments', 'severity': sev, 'impacted_count': len(impacted), 'impacted': impacted})"
        ),
        c_line_by_line=[
            ("lineage dict", "Models exact OpenLineage / Unity Catalog directed edges from upstream table to downstream consumers."),
            ("blast_radius()", "Breadth-first traversal gathers every affected asset without looping forever on cycles."),
            ("sev = 'SEV-1' if tier1", "Routes noise away from pages: only Tier-1 regulatory/CEO breaches wake up the on-call engineer!"),
        ],
        c_expected_output="`severity: 'SEV-1', impacted_count: 6` listing `bi_cfo_cashflow`, `dim_fraud_risk`, `fct_settlement`, `ml_fraud_alerts`, `reg_sox_report`, `stg_payments`.",
        c_validation="Every alert must include exact downstream impact and severity tier.",
        c_solution_explanation="Lineage turns raw technical failures into clear business-impact incidents within seconds.",
        d_scenarios=["Grouping 15 downstream failures into 1 single root-cause incident alert.", "Validating column deprecations before dropping legacy IDs."],
        d_prod_arch="OpenLineage + Marquez/Unity Catalog + Prometheus/Azure Monitor + PagerDuty.",
        d_scalability="Store lightweight lineage metadata graphs (MBs), never scan raw warehouse data just to detect dependencies.",
        d_reliability="Monitor the monitor! Use a dead-man's-switch heartbeat if the observability job itself stalls.",
        d_security="Audit read-access lineage for compliance (`who queried PII column X and exported it?`).",
        d_governance="Classify Tier-1 / Tier-2 / Tier-3 datasets so engineers know which assets justify 24×7 paging.",
        d_monitoring="MTTD (time to detect), MTTR (time to recover), alert noise ratio (false positives / total pages).",
        d_cost="Use metadata-only `DESCRIBE HISTORY` / catalog stats for freshness checks instead of expensive `SELECT COUNT(*)`.",
        e_failures=[
            {"symptom": "Alert fires every Sunday because order volume dropped 60%", "root_cause": "Static threshold ignores weekend seasonality.", "fix": "Use day-of-week rolling baseline (compare Sunday vs last 4 Sundays)."},
        ],
        f_alternatives=[
            {"option": "OpenLineage (open standard)", "pros": "Vendor-neutral across Spark, Airflow, dbt, Trino", "cons": "Requires emitter plugins"},
            {"option": "Platform-native (Unity Catalog / Purview)", "pros": "Automatic column lineage inside platform", "cons": "Blind outside vendor boundary"},
        ],
        f_tech_selection="Combine platform-native column lineage with OpenLineage for cross-tool visibility.",
        f_capacity="Retain run-level telemetry 90 days hot, 1–2 years archive for audit.",
        f_perf_tradeoffs="Metadata-only checks cost pennies and run in <1s vs row-level profiling jobs.",
        f_adr_note="ADR-OBS-01: Every Tier-1 Gold dataset requires an explicit freshness SLO, owner tag, and linked runbook before launch.",
        g_mcqs=[
            {"q": "Which compares freshness accurately across weekdays and weekends?", "options": ["Fixed 1000-row minimum", "Day-of-week rolling baseline", "Manual Friday checks", "Disabling weekend alerts"], "answer_index": 1, "explanation": "Comparing Sunday to previous Sundays eliminates false-positive weekend alerts."},
            {"q": "What is the key difference between SLI, SLO, and SLA?", "options": ["They are identical", "SLI is measured metric, SLO is internal target, SLA is external contract", "SLA is code only", "SLI is billing"], "answer_index": 1, "explanation": "SLI = reality; SLO = internal goal; SLA = business/legal promise."},
        ],
        g_coding_task="Add a `check_freshness(age_min, sla_min)` helper and combine it with `blast_radius`.",
        g_debugging_challenge="20 Slack alerts fire at 03:05 AM when 1 Bronze job fails. How do you suppress the 19 symptom alerts cleanly?",
        g_scenario_question="Design a blameless post-mortem template after a 4-hour Gold revenue dashboard outage.",
        g_interviews=[
            {"q": "What are the 5 pillars of Data Observability?", "a": "Freshness, Volume, Schema, Distribution, and Lineage."},
            {"q": "Why does column-level lineage matter more than table-level lineage for refactors?", "a": "Renaming 1 unused column shouldn't block 10 teams; column lineage proves exactly which BI formulas depend on that specific field."},
        ],
        g_design_challenge="Architect end-to-end observability across ADF → Databricks → Delta Gold → Power BI with <10 min MTTD.",
        caif_source_refs=[{"path": "backend/app/services/academy_service.py", "note": "CAIF captures real failures/retries as EngineeringExperience case studies."}],
        references=[{"title": "OpenLineage Specification", "url": "https://openlineage.io/docs/"}],
    ),

    # -------------------------------------------------------------------------
    # M13-L02: Lakehouse vs Warehouse vs Data Mesh — Architect Trade-Off Matrix
    # -------------------------------------------------------------------------
    build_lesson(
        module_number=13, lesson_number=2,
        slug="m13-l02-lakehouse-warehouse-mesh-tradeoffs",
        title="Enterprise Architecture: Lakehouse vs Cloud Warehouse vs Data Mesh Trade-Offs",
        difficulty="architect", estimated_minutes=45,
        a_simple=(
            "There is no single 'best' data architecture — only the best fit for your **team size, latency, data types, and budget**. "
            "Architects know when to choose a **Lakehouse**, a **Cloud Warehouse**, a **Lambda/Kappa stream**, or a **Data Mesh** — and when Mesh becomes chaos."
        ),
        a_definition=(
            "A **Lakehouse** stores open table formats (Delta/Iceberg) on object storage unifying BI + ML/AI. "
            "A **Cloud Warehouse** (Snowflake/BigQuery/Synapse) optimizes governed SQL BI concurrency. "
            "**Data Mesh** is an *organizational* pattern giving business domains ownership of interoperable Data Products on a self-serve platform."
        ),
        a_why=(
            "Picking the wrong architecture causes massive rewrites 18 months later — e.g., building a 20-domain Data Mesh for a 6-person team "
            "or paying 5× more storing unstructured video/ML features inside a SQL-only warehouse."
        ),
        a_analogy=(
            "Warehouse = polished supermarket (fast checkout, limited bulk storage). Lakehouse = giant automated depot + storefront using standard pallets (Delta/Iceberg). "
            "Data Mesh = independent franchise stores sharing unified barcode & hygiene rules."
        ),
        a_where_used=["CTO/Principal Architect platform selection ADRs", "Cloud migration roadmaps (on-prem Hadoop/Oracle → Azure/Snowflake/Databricks)"],
        a_prerequisites=["M04 Enterprise Data Architecture", "M07 Databricks", "M09 Delta Lake"],
        b_architecture=(
            "Medallion Core (Bronze immutable raw → Silver conformed & DQ-checked → Gold business-ready aggregates) "
            "+ Open Table Format (Delta/Iceberg) + Federated Governance (Unity Catalog / Horizon) serving BI, ML Feature Store, and GenAI RAG."
        ),
        b_components=[
            "Data Lakehouse (Delta Lake / Apache Iceberg on ADLS/S3)",
            "Cloud Data Warehouse (low-latency BI, high concurrency, simple SQL ops)",
            "Data Mesh 4 principles: Domain Ownership, Data as a Product, Self-Serve Platform, Federated Governance",
            "Zero-copy open-format interoperability (UniForm / Iceberg REST Catalog)",
        ],
        b_internal_execution=(
            "Evaluate workloads across 5 axes: (1) Structured vs Unstructured/AI, (2) Team count & maturity, (3) Latency (batch vs sub-second), "
            "(4) Query concurrency (5 analysts vs 5,000 BI users), (5) Lock-in tolerance / open format requirement."
        ),
        b_data_flow="Source Domains → Self-Serve Platform Contracts → Medallion Lakehouse (Open Tables) → Serving Layer (SQL BI / ML / RAG).",
        b_lifecycle=["Start simple (centralized Lakehouse/Warehouse)", "Standardize governance & CI/CD", "Federate into Mesh ONLY when central bottleneck slows >5–8 autonomous domains"],
        b_diagram=(
            "Small Team (1-15 DE):  Centralized Warehouse or Lakehouse (FASTEST)\n"
            "Mid Enterprise (15-60): Lakehouse + Domain Schemas / Contracts\n"
            "Large Org (60+ DE, 8+ domains): Federated Data Mesh on Self-Serve Lakehouse"
        ),
        c_objective="Score a company's requirements in Python to produce an evidence-based Architecture Decision Recommendation (ACTUAL EXECUTION).",
        c_scenario="Compare three real enterprise profiles (Startup BI, AI/ML + Video Analytics Org, Global Bank with 15 domains).",
        c_input_data="Structured profile dictionaries scoring workloads, concurrency, ML needs, and domain count.",
        c_steps=["Execute the Python decision matrix.", "Review the exact reasoning and trade-offs emitted for each organization."],
        c_language="python", c_lab_runner="python",
        c_starter_code="# Run weighted architecture selection matrix",
        c_code=(
            "# ACTUAL EXECUTION: Architect Platform Selection Matrix\n"
            "profiles = [\n"
            "    {'org': 'Startup BI (4 eng)', 'domains': 2, 'ml_unstructured': False, 'bi_only': True},\n"
            "    {'org': 'Media+AI Firm (18 eng)', 'domains': 3, 'ml_unstructured': True, 'bi_only': False},\n"
            "    {'org': 'Global Bank (140 eng)', 'domains': 14, 'ml_unstructured': True, 'bi_only': False},\n"
            "]\n"
            "def recommend(p):\n"
            "    if p['domains'] >= 8:\n"
            "        return 'Federated Data Mesh on Open Lakehouse (Delta/Iceberg + Self-Serve Platform)'\n"
            "    if p['ml_unstructured']:\n"
            "        return 'Centralized Medallion Lakehouse (single open storage for SQL + ML + AI)'\n"
            "    return 'Managed Cloud Data Warehouse (lowest ops overhead for pure SQL BI)'\n"
            "for p in profiles:\n"
            "    print(f\"{p['org']:24s} -> {recommend(p)}\")"
        ),
        c_line_by_line=[
            ("domains >= 8", "Data Mesh is an organizational scaling solution — below ~8 domains, centralization is far faster and cheaper."),
            ("ml_unstructured", "Open object-storage Lakehouse avoids copying petabytes between a lake and a proprietary SQL warehouse."),
            ("bi_only", "Small pure-SQL teams win on managed simplicity over building custom Spark/platform infra."),
        ],
        c_expected_output="Distinct, justified recommendations per company profile — no 'one-size-fits-all' dogma!",
        c_validation="Every architectural choice must explicitly tie back to team size, workload mix, and operational cost.",
        c_solution_explanation="Good architects match complexity to organizational reality, avoiding resume-driven over-engineering.",
        d_scenarios=["Multi-region bank choosing federated Data Mesh with central governance.", "Reducing lock-in using Iceberg/Delta UniForm."],
        d_prod_arch="Medallion open-table storage + domain-owned Gold products + unified catalog + FinOps chargeback.",
        d_scalability="Decouple storage (object store, infinite) from elastic compute (per-domain SQL/Spark pools).",
        d_reliability="Domain isolation prevents 1 messy marketing feed from blocking payroll settlement.",
        d_security="Federated policy-as-code ensures every domain product inherits baseline PII tagging & encryption automatically.",
        d_governance="Central standards (naming, metadata, SLA, security) + decentralized domain content ownership.",
        d_monitoring="Track cross-domain SLA adherence, product reuse count, and platform self-serve onboarding time.",
        d_cost="Charge compute back to consuming domains while keeping shared platform infra lean.",
        e_failures=[
            {"symptom": "Data Mesh turned into 12 disconnected data silos with incompatible IDs", "root_cause": "Adopted decentralization without federated governance or shared platform standards.", "fix": "Enforce global golden IDs, shared catalog, and contract CI centrally before splitting teams."},
        ],
        f_alternatives=[
            {"option": "Pure Cloud Warehouse", "pros": "Fastest SQL setup, great concurrency", "cons": "Weak unstructured/ML support, higher storage/egress lock-in"},
            {"option": "Open Lakehouse (Delta/Iceberg)", "pros": "Open format, unifies SQL/ML/AI, low object-storage cost", "cons": "Requires layout/compaction governance"},
        ],
        f_tech_selection="Default to Medallion Lakehouse when both analytics and AI/ML exist; keep pure BI startups simple on managed SQL.",
        f_capacity="Model both concurrent BI user queries (QPS) and peak batch ETL TB/day separately.",
        f_perf_tradeoffs="More domains = stronger autonomy but higher cross-domain join/governance friction.",
        f_adr_note="ADR-ARCH-02: Prefer open table formats (Delta/Iceberg) to preserve multi-engine optionality and avoid proprietary lock-in.",
        g_mcqs=[
            {"q": "When is Data Mesh usually a mistake?", "options": ["When a company has 15+ autonomous domains", "When a small 5-person team lacks a central platform team", "When using SLAs", "When using contracts"], "answer_index": 1, "explanation": "Data Mesh solves organizational bottlenecks at scale; tiny teams just duplicate infrastructure and drift apart."},
            {"q": "What key advantage do Delta/Iceberg open table formats give architects?", "options": ["Avoids lock-in by letting multiple engines read the same storage copy", "Eliminates SQL", "Removes security needs", "Forces single vendor"], "answer_index": 0, "explanation": "Open formats decouple data assets from any single query engine."},
        ],
        g_coding_task="Extend `recommend()` to handle `sub_second_latency=True` by suggesting a real-time OLAP store (ClickHouse/Pinot/Druid).",
        g_debugging_challenge="Your VP mandates 'Data Mesh in 30 days' with 6 engineers. Write a crisp 4-bullet executive pushback + phased alternative.",
        g_scenario_question="Contrast Delta Lake vs Apache Iceberg interoperability for a mixed Databricks + Snowflake enterprise.",
        g_interviews=[
            {"q": "What are the 4 core principles of Data Mesh?", "a": "Domain Ownership, Data as a Product, Self-Serve Data Platform, and Federated Computational Governance."},
            {"q": "Why does Bronze→Silver→Gold matter even inside a Data Mesh?", "a": "Each domain still needs immutable replayable raw logs (Bronze), clean conformed entities (Silver), and consumer-facing SLA products (Gold)."},
        ],
        g_design_challenge="Write a 1-page ADR choosing between Databricks Lakehouse, Snowflake, and a Hybrid architecture for a 50 TB retail + GenAI enterprise.",
        caif_source_refs=[{"path": "docs/ROADMAP.md", "note": "CAIF follows modular layered architecture with provider-neutral adapters."}],
        references=[{"title": "Data Mesh Principles (Zhamak Dehghani)", "url": "https://martinfowler.com/articles/data-mesh-principles.html"}],
    ),

    # -------------------------------------------------------------------------
    # M13-L03: Security, PII Masking, Row-Level Security & Disaster Recovery
    # -------------------------------------------------------------------------
    build_lesson(
        module_number=13, lesson_number=3,
        slug="m13-l03-security-pii-rls-disaster-recovery",
        title="Enterprise Security, PII Masking, Row-Level Security & DR (RPO/RTO) Design",
        difficulty="architect", estimated_minutes=45,
        a_simple=(
            "A single leaked customer CSV or ransomware hit can end a company. Senior architects build **defense-in-depth**: "
            "encrypt everywhere, hide PII dynamically per role (**RLS/CLS**), rotate secrets automatically, and **actually drill Disaster Recovery** "
            "so `RPO` and `RTO` are proven facts — not wishful slide numbers."
        ),
        a_definition=(
            "**Dynamic Data Masking / CLS** redacts sensitive columns at query time by role. **Row-Level Security (RLS)** filters rows per user/tenant/region. "
            "**RPO** (Recovery Point Objective) = max acceptable data loss (time). **RTO** (Recovery Time Objective) = max acceptable downtime."
        ),
        a_why=(
            "GDPR/DPDP/HIPAA/PCI compliance mandates provable least-privilege access, audit logging, and right-to-erasure (`DELETE` + `VACUUM`) — "
            "while untested backups routinely fail when disaster actually strikes."
        ),
        a_analogy=(
            "RPO is how often you save your game; RTO is how fast the console reloads your save after a power cut. "
            "CLS/RLS is giving a bank teller only their branch's drawer view while hiding full account SSNs."
        ),
        a_where_used=["Multi-tenant SaaS analytics", "GDPR/DPDP 'Right to Erasure' pipelines", "Active-Passive multi-region banking DR"],
        a_prerequisites=["M05 Azure Private Endpoints & RBAC", "M07 Unity Catalog"],
        b_architecture=(
            "Entra ID / SSO → Unity Catalog Policy Engine (Column Tags `pii=email` → Masking UDF; Tenant Mapping → RLS Filter) "
            "→ CMK (Customer-Managed Keys) Encryption at Rest + TLS 1.3 in Transit → Geo-Redundant Storage (`GZRS`) + Tested DR Failover Playbook."
        ),
        b_components=[
            "Data classification tags (`PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `PII_RESTRICTED`)",
            "Pseudonymization (reversible vault token) vs Anonymization (irreversible aggregate/salt hash)",
            "RLS + CLS enforced centrally at catalog layer (never duplicated per BI dashboard!)",
            "DR Tiers: Backup/Restore (hrs), Pilot Light (~1h), Warm Standby (mins), Active-Active (secs, $$$)",
        ],
        b_internal_execution=(
            "1) User runs `SELECT email, amount FROM gold_customers`. 2) Catalog checks role memberships + `pii` tag. "
            "3) If user lacks `pii_reader`, masking UDF runs inline returning `a***@domain.com`. "
            "4) RLS filter appends `WHERE region = current_user_region()`. 5) Immutable audit log records user, query, timestamp, rows."
        ),
        b_data_flow="Identity JWT → Catalog Policy Rewrite (CLS + RLS) → Encrypted Storage Read → Audit Log Sink.",
        b_lifecycle=["Classify columns on ingestion", "Enforce RLS/CLS in catalog", "Test GDPR deletion + `VACUUM`", "Run quarterly DR failover game-day"],
        b_diagram=(
            "Analyst (EU):  SELECT email, amt FROM customers\n"
            "Catalog injects: WHERE region='EU' AND email = '***MASKED***'\n"
            "DR Tier Cost vs Downtime:  Backup($$) -> Warm Standby($$$) -> Active-Active($$$$)"
        ),
        c_objective="Implement & test real SQL Dynamic Column Masking + Row-Level Security views in DuckDB (ACTUAL EXECUTION).",
        c_scenario="Simulate a single `customers` table accessed by two roles: `eu_analyst` (masked email, EU only) and `compliance_admin` (unmasked, global).",
        c_input_data="In-memory multi-region customer rows containing emails and transaction amounts.",
        c_steps=["Run the SQL query simulating `eu_analyst` policy enforcement.", "Verify US rows are excluded and EU emails are dynamically masked!"],
        c_language="sql", c_lab_runner="sql",
        c_starter_code="-- Simulate dynamic PII masking & tenant/region RLS",
        c_code=(
            "WITH customers AS (\n"
            "  SELECT * FROM (VALUES\n"
            "    (1, 'EU', 'ananya@example.com', 1200.00),\n"
            "    (2, 'US', 'mike@example.com', 3400.00),\n"
            "    (3, 'EU', 'rohan@example.com', 850.00)\n"
            "  ) AS t(id, region, email, balance)\n"
            "), session_ctx AS (\n"
            "  SELECT 'eu_analyst' AS role, 'EU' AS allowed_region\n"
            ")\n"
            "SELECT\n"
            "  c.id,\n"
            "  c.region,\n"
            "  CASE\n"
            "    WHEN s.role = 'compliance_admin' THEN c.email\n"
            "    ELSE CONCAT(SUBSTR(c.email, 1, 1), '***@', SPLIT_PART(c.email, '@', 2))\n"
            "  END AS email_visible,\n"
            "  c.balance\n"
            "FROM customers c\n"
            "CROSS JOIN session_ctx s\n"
            "WHERE s.role = 'compliance_admin' OR c.region = s.allowed_region\n"
            "ORDER BY c.id;"
        ),
        c_line_by_line=[
            ("session_ctx", "Simulates Unity Catalog's `current_user()` / `is_account_group_member()` runtime context."),
            ("CASE WHEN s.role ...", "Dynamic Column-Level Masking — raw email never leaves storage unprotected to unauthorized roles."),
            ("WHERE ... OR c.region = s.allowed_region", "Row-Level Security — US customer row (`id=2`) is completely invisible to `eu_analyst`."),
        ],
        c_expected_output="Returns ONLY rows 1 and 3 (`EU`) with masked emails (`a***@example.com`, `r***@example.com`).",
        c_validation="Switch `session_ctx` role to `'compliance_admin'` mentally — all 3 rows + full emails appear.",
        c_solution_explanation="Centralizing RLS/CLS in the catalog protects BI, notebooks, SQL APIs, and AI RAG agents uniformly.",
        d_scenarios=["Enforcing GDPR right-to-erasure across Delta Bronze/Silver/Gold + Time Travel.", "Multi-region DR game-day proving RPO < 15 min & RTO < 60 min."],
        d_prod_arch="Unity Catalog Tags + CLS/RLS UDFs + CMK Key Vault + Immutable Storage + GZRS + Quarterly DR Drill.",
        d_scalability="Cache RLS mapping tables via broadcast joins so security filters add <3% query latency.",
        d_reliability="Never claim DR works until you execute an actual failover drill to the secondary region and read live data.",
        d_security="Watch out for AI/RAG PII leaks: enforce the exact same RLS/CLS BEFORE documents enter LLM context windows!",
        d_governance="Maintain immutable audit logs for minimum 1–7 years depending on industry regulation.",
        d_monitoring="Alert on anomalous mass PII exports (> 10× baseline rows), failed auth spikes, and backup lag exceeding RPO.",
        d_cost="Match DR tier strictly to business criticality — Tier-3 analytics does NOT need expensive Active-Active replication.",
        e_failures=[
            {"symptom": "Deleted GDPR customer still recoverable 20 days later via Time Travel", "root_cause": "`DELETE` only creates a new Delta version; old Parquet files stay until `VACUUM`.", "fix": "Run scheduled `DELETE` + `VACUUM` (and crypto-shred tokenized vaults if immediate erasure is required)."},
        ],
        f_alternatives=[
            {"option": "Dashboard-level filters (Power BI only)", "pros": "Easy setup", "cons": "DANGEROUS — anyone querying SQL/Python directly bypasses security!"},
            {"option": "Catalog-level RLS/CLS (Unity Catalog)", "pros": "Enforced across ALL tools & AI agents", "cons": "Requires centralized governance setup"},
        ],
        f_tech_selection="Always enforce security at the lowest shared data layer (catalog/view), never only in the UI/BI layer.",
        f_capacity="Active-passive GZRS adds ~2× storage cost; active-active multi-region adds 2–3× total platform spend.",
        f_perf_tradeoffs="Static hashing/tokenization is faster than dynamic UDFs but less flexible for compliance role revocation.",
        f_adr_note="ADR-SEC-01: All PII columns must carry catalog tags and dynamic masking UDFs; DR playbooks must be drilled quarterly.",
        g_mcqs=[
            {"q": "Why does a Delta `DELETE` alone NOT immediately satisfy strict GDPR physical erasure?", "options": ["Parquet is read-only forever", "Old data files remain in Time Travel until `VACUUM` removes them", "SQL ignores DELETE", "Delta encrypts deletes"], "answer_index": 1, "explanation": "Delta retains historical Parquet files until `VACUUM` expires them past the retention period."},
            {"q": "If a bank tolerates max 15 min of data loss and max 2 hours downtime, which metric is 15 min?", "options": ["RTO", "RPO", "SLA", "MTBF"], "answer_index": 1, "explanation": "RPO = max acceptable data loss; RTO = max acceptable downtime."},
        ],
        g_coding_task="Add a `min_balance` check so `eu_analyst` cannot see rows where `balance > 1000` (hint: combine with `AND`).",
        g_debugging_challenge="A junior engineer hashes raw 10-digit phone numbers with unsalted SHA-256 and calls it 'anonymized'. Why is that broken?",
        g_scenario_question="Design GDPR deletion + DR failover for a 40 TB lakehouse holding 10M EU & US customer profiles.",
        g_interviews=[
            {"q": "Explain Pseudonymization vs Anonymization.", "a": "Pseudonymization replaces PII with a token/key (reversible with vault key — still regulated as personal data under GDPR). Anonymization irreversibly destroys re-identification possibility."},
            {"q": "Why is unsalted SHA-256 insecure for phone numbers/SSNs?", "a": "Low-entropy domains can be brute-forced or matched via rainbow tables in seconds. Use keyed HMAC / salted vault tokenization instead."},
        ],
        g_design_challenge="Architect a multi-tenant AI + Data platform guaranteeing zero cross-tenant leakage in both SQL BI and RAG vector search.",
        caif_source_refs=[{"path": "backend/app/providers/secrets_and_policy.py", "note": "CAIF encrypts all API keys locally via Fernet (`storage/secrets/provider_keys.enc`) and never leaks plaintext keys to browsers or logs."}],
        references=[{"title": "Unity Catalog Row Filters & Column Masks", "url": "https://docs.databricks.com/en/tables/row-and-column-filters.html"}],
    ),
]

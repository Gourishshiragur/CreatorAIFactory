"""Deep Lessons A–G for Data Engineering Modules 10–13."""

from __future__ import annotations

from .schema import build_lesson

LESSONS_DE_10_13: list[dict] = [
    # MODULE 10: STREAMING DATA ENGINEERING
    build_lesson(
        module_number=10, lesson_number=1,
        slug="m10-l01-kafka-structured-streaming-watermarks",
        title="Kafka, Event Hubs, Structured Streaming, Watermarks, Late Data & DLQ",
        difficulty="advanced", estimated_minutes=45,
        a_simple=(
            "In streaming, data never stops arriving. **Kafka / Azure Event Hubs** act as a durable conveyor belt holding events briefly "
            "even if consumers crash. **Structured Streaming** reads continuously, tracks its exact spot (**Checkpoints**), handles "
            "events arriving late over flaky mobile networks (**Watermarks**), and parks broken messages safely in a **Dead-Letter Queue (DLQ)**."
        ),
        a_definition=(
            "Event-time is when an event *occurred* on the device; processing-time is when the server *received* it. "
            "A **Watermark** (`max_event_time - delay_threshold`) tells Spark when it can safely finalize a windowed aggregation and evict old state from RAM. "
            "**Checkpoints** persist offsets and state store snapshots so crashes resume cleanly without losing events."
        ),
        a_why=(
            "Without a watermark, stateful streaming (`groupBy(window('ts', '5 min'))`) holds EVERY window in RAM forever until executors OOM! "
            "Without a DLQ, ONE malformed JSON message stalls an entire partition indefinitely."
        ),
        a_analogy=(
            "Think of collecting exam papers: event-time is when the student finished writing; processing-time is when it reaches the desk. "
            "A 10-minute watermark means the teacher waits 10 extra minutes for late hallway runners, then grades and locks the folder so her desk doesn't overflow!"
        ),
        a_where_used=["Fraud detection, IoT telemetry, live clickstreams, ride-hailing ETAs"],
        a_prerequisites=["Module 1 Lesson 2 (Batch vs Streaming) and Module 8 (PySpark)."],
        b_architecture="Producers → Kafka/Event Hubs (Topics partitioned by key, ordered inside 1 partition!) → Structured Streaming (Checkpoint + RocksDB State Store + Watermark) → Delta Sink + DLQ Topic.",
        b_components=["Topic / Partition / Consumer Group / Offset", "Event-Time vs Processing-Time", "Watermark (`withWatermark('ts', '10 minutes')`)", "Checkpoint Location (ADLS durable path)", "Dead-Letter Queue (DLQ) & Backpressure"],
        b_internal_execution="Kafka guarantees message order **ONLY within a single partition** (keyed by e.g. `user_id`), never globally across partitions! Structured Streaming runs micro-batches committing offsets atomically only after sink writes finish.",
        b_data_flow="Producer → Partitioned Topic → Stream Reader → Schema Parse [Bad → DLQ] → Watermark+Dedup → Delta Sink + Commit Offset.",
        b_lifecycle=["1. Key messages by entity ID for per-entity order.", "2. Define explicit watermark & state TTL.", "3. Store checkpoint on durable ADLS (never `/tmp`!).", "4. Route deserialization errors to DLQ."],
        b_diagram=(
            "[Producers] --> [Kafka / Event Hubs: P0, P1, P2]\n"
            "                      |\n"
            "           [Structured Streaming]\n"
            "            |-- bad JSON --------> [DLQ + Alert]\n"
            "            |-- valid + Watermark -> [Delta Sink] + [Checkpoint]"
        ),
        c_objective="Simulate event-time Watermark handling, late-event dropping/routing, and poison-message DLQ isolation in Python 3.12.",
        c_scenario="Process a stream of timed events with a 10-minute watermark plus 1 corrupt record — see which stay valid, arrive late (accepted), expire (dropped/routed), or hit DLQ.",
        c_input_data="Mock event stream inside the Python snippet.",
        c_steps=["Track running `max_event_min`.", "Compute `watermark = max_event_min - 10`.", "Route corrupt payload to `dlq`, late-past-watermark to `too_late`, and valid events to `accepted`."],
        c_language="python", c_lab_runner="python",
        c_starter_code="watermark_delay = 10\nresult = {'delay': watermark_delay}",
        c_code=(
            "stream = [\n"
            "    {'id': 'e1', 'event_min': 10, 'amt': 50},\n"
            "    {'id': 'e2', 'event_min': 25, 'amt': 100},\n"
            "    {'id': 'e3', 'event_min': 18, 'amt': 30},   # late, BUT >= watermark(15) -> ACCEPTED!\n"
            "    {'id': 'e4', 'event_min': 8,  'amt': 20},   # too late (< watermark 15) -> TOO_LATE!\n"
            "    {'id': 'e5', 'corrupt': True},              # malformed -> DLQ!\n"
            "]\n"
            "delay, max_ts = 10, 0\n"
            "accepted, too_late, dlq = [], [], []\n"
            "for ev in stream:\n"
            "    if ev.get('corrupt') or 'event_min' not in ev:\n"
            "        dlq.append(ev)\n"
            "        continue\n"
            "    wm = max_ts - delay\n"
            "    if ev['event_min'] < wm:\n"
            "        too_late.append((ev['id'], ev['event_min'], f'wm={wm}'))\n"
            "    else:\n"
            "        accepted.append(ev['id'])\n"
            "        max_ts = max(max_ts, ev['event_min'])\n"
            "result = {'accepted': accepted, 'too_late': too_late, 'dlq_count': len(dlq), 'final_wm': max_ts - delay}\n"
            "print(result)"
        ),
        c_line_by_line=[
            ("if ev.get('corrupt'): dlq.append(ev)", "Isolates poison messages immediately so consumer lag never freezes!"),
            ("wm = max_ts - delay", "Watermark advances strictly monotonically behind the newest seen event-time."),
            ("if ev['event_min'] < wm: too_late.append(...)", "Events older than the closed window are separated cleanly (preventing unbounded RAM state!)."),
            ("accepted.append(ev['id'])", "`e3` (event_min=18 >= wm=15) arrives late over mobile network yet still gets counted accurately!"),
        ],
        c_expected_output="`{'accepted': ['e1', 'e2', 'e3'], 'too_late': [('e4', 8, 'wm=15')], 'dlq_count': 1, 'final_wm': 15}`.",
        c_validation="Confirm `e3` accepted, `e4` flagged too_late, and `e5` isolated in DLQ.",
        c_solution_explanation="Watermarks bound memory cleanly while tolerating real-world network jitter; DLQs prevent single bad payloads from blocking millions.",
        d_scenarios=["Real-time UPI fraud velocity checks (`> 5 txns / 2 min per card`)."],
        d_prod_arch="Event Hubs / Kafka → Databricks Structured Streaming (RocksDB state store) → Delta Silver + DLQ + Consumer Lag Alert.",
        d_scalability="Increase topic partitions when consumer CPU hits 70%; partition count caps max parallel consumers.",
        d_reliability="Remember: Kafka/Streaming is usually **at-least-once** — combine with `dropDuplicates(['event_id'])` + idempotent `MERGE` for effective exactly-once outcomes!",
        d_security="TLS encryption + Entra/SASL auth + Schema Registry validation.",
        d_governance="Version Avro/JSON schemas (`BACKWARD` compatible evolution).",
        d_monitoring="Alert immediately on **Consumer Lag** growth, DLQ count > 0, and dropped late-event ratio.",
        d_cost="Use `Trigger(availableNow=True)` for near-real-time batch savings when 1–5 min latency suffices!",
        e_failures=[
            {"error": "Consumer lag skyrockets on 1 partition only", "symptom": "All other partitions lag=0, P3 lag=500,000.", "root_cause": "Poison message retry loop OR skewed partition key.", "investigation": "Sample current offset on P3.", "recovery": "Route poison msg to DLQ & commit offset.", "prevention": "Schema validation + DLQ from day one."},
            {"error": "Streaming job OOM after running fine for 10 days", "symptom": "State store grows steadily to 100% RAM.", "root_cause": "Missing `withWatermark` before `groupBy`/`dropDuplicates`!", "investigation": "Check Spark UI `State Store Memory` metric.", "recovery": "Add watermark + switch to RocksDB state store.", "prevention": "Never deploy unbounded stateful streaming."},
        ],
        f_alternatives=[
            {"option": "Continuous Streaming (24/7)", "pros": "Sub-second latency.", "cons": "Always-on cluster cost, complex ops."},
            {"option": "`Trigger.AvailableNow`", "pros": "Uses streaming offsets/checkpoints in scheduled bursts (massive cost savings!).", "cons": "Minute-level latency."},
        ],
        f_tech_selection="Default to `Trigger.AvailableNow` micro-batching unless concrete business action requires sub-10-second response.",
        f_capacity="Size Kafka partitions = `ceil(peak_MBps / per_partition_MBps)` with 2x headroom.",
        f_perf_tradeoffs="Wider watermark accepts more late data at higher RAM/state cost.",
        f_adr_note="See Academy's animated Kafka DLQ diagram under **Animated Diagrams** for visual step-by-step replay!",
        g_mcqs=[
            {"question": "Why does Kafka guarantee ordering only within a single partition?", "options": ["Cost savings", "Different partitions are independent append logs distributed across brokers — ordering globally would destroy horizontal scalability", "JSON lacks timestamps", "Consumers hate sorting"], "answer_index": 1, "explanation": "Keying messages by e.g. `user_id` guarantees that user's events stay ordered inside one partition."},
            {"question": "What happens if you run `dropDuplicates(['event_id'])` in Structured Streaming WITHOUT a watermark?", "options": ["Duplicates stay", "Spark remembers EVERY event ID forever until executor memory explodes (OOM)!", "Spark deletes old rows automatically", "Faster performance"], "answer_index": 1, "explanation": "State must be bounded by a watermark so old IDs can expire safely from the state store."},
        ],
        g_coding_task="Lower `delay` to `3` in the Python lab and note how `e3` shifts from `accepted` to `too_late`.",
        g_debugging_challenge="Explain the difference between at-most-once, at-least-once, and end-to-end exactly-once semantics.",
        g_scenario_question="A mobile app goes offline in a tunnel for 40 minutes, then uploads buffered events. How do you avoid silently dropping them?",
        g_interviews=[
            {"q": "What is backpressure in streaming?", "a": "When producers emit faster than consumers process — mitigated by rate limits (`maxOffsetsPerTrigger`), consumer scaling, and durable Kafka buffering."},
            {"q": "Never delete or alter a streaming checkpoint directory blindly — why?", "a": "Checkpoints hold exact committed Kafka offsets and state store snapshots; deleting causes full replay or lost windows."},
        ],
        g_design_challenge="Architect a live IoT fleet monitoring stream handling 50K events/sec, 5% late arrivals, and malformed sensors.",
        caif_source_refs=[
            {"path": "frontend/src/components/AnimatedDiagrams.tsx", "why": "Interactive Kafka consumer lag & DLQ failure-injection diagram."},
        ],
        references=[
            {"title": "Spark Structured Streaming Guide", "url": "https://spark.apache.org/docs/latest/structured-streaming-programming-guide.html", "version": "latest", "verified": "2026-12-28"},
        ],
    ),

    # MODULE 11: ADVANCED DATA ENGINEERING
    build_lesson(
        module_number=11, lesson_number=1,
        slug="m11-l01-parquet-observability-mesh-fabric",
        title="Parquet Internals, Data Observability, Data Mesh vs Fabric & Multi-Cloud",
        difficulty="architect", estimated_minutes=35,
        a_simple=(
            "At staff/architect level, you stop just writing pipelines and start engineering **platforms**: understanding how bytes pack "
            "inside Parquet files, catching silent data bugs via **5 pillars of Observability**, and deciding when teams should own their "
            "own data (**Data Mesh**) vs centralizing inside one unified platform (**Data Fabric**)."
        ),
        a_definition=(
            "Parquet organizes files into **Row Groups** (horizontal chunks) → **Column Chunks** → **Pages** + **Footer metadata** (min/max stats, schemas, offsets). "
            "Data Observability monitors 5 pillars: Freshness, Distribution, Volume, Schema, and Lineage. "
            "Data Mesh = organizational decentralization (domain-owned data products); Data Fabric = automated metadata/tech integration layer."
        ),
        a_why=(
            "Knowing Parquet footer internals explains why `SELECT col1` scans 1 MB out of a 100 MB file and why sorting by filter column slashes I/O! "
            "And knowing Mesh vs Fabric prevents blindly copying Netflix's org model onto a 5-person team."
        ),
        a_analogy=(
            "Parquet Footer = a smart table of contents telling the reader 'Page 42 has only prices $5–$10; skip pages 1–41!'. "
            "Data Mesh = letting each restaurant stall run its own kitchen under shared hygiene rules. Data Fabric = one central smart inventory linking every kitchen automatically."
        ),
        a_where_used=["High-scale platform architecture, storage tuning, multi-domain enterprise governance"],
        a_prerequisites=["Modules 1, 4, 8, 9."],
        b_architecture="Parquet File = `[Row Group 1: Col A, Col B, Col C] [Row Group 2: ...] [Footer: Schema + Min/Max Stats + Offsets]`. Engines read the Footer FIRST to skip irrelevant row groups & columns.",
        b_components=["Row Groups (128 MB default)", "Compression Codecs (Snappy fast / ZSTD smaller!)", "Dictionary & RLE Encoding", "5 Observability Pillars", "Domain Data Products (Mesh)"],
        b_internal_execution="Reader fetches last 8 bytes → reads Footer length → reads Footer metadata → compares query predicate against Row Group `min`/`max` → issues byte-range HTTP GET strictly for matching Column Chunks!",
        b_data_flow="Query → Footer Read → Row-Group Pruning → Column Pruning → Decompress Snappy/ZSTD → Vectorized Batch.",
        b_lifecycle=["1. Pick ZSTD for cold/balanced lakes or Snappy for ultra-fast writes.", "2. Sort/cluster data for tight min/max ranges.", "3. Instrument the 5 observability pillars automatically."],
        b_diagram=(
            "[Parquet File]\n"
            "  Row Group 1 (date: Jan 1..Jan 7) [ColA][ColB][ColC]\n"
            "  Row Group 2 (date: Jan 8..Jan 14)[ColA][ColB][ColC]  <-- SKIPPED if querying Jan 2!\n"
            "  FOOTER (min/max stats, encoding, byte offsets)       <-- Read FIRST!"
        ),
        c_objective="Measure simulated column/row-group pruning savings in Python 3.12 showing why Parquet crushes CSV scan I/O.",
        c_scenario="A query needs 2 out of 50 columns and 1 out of 12 monthly row groups from a 100 GB dataset.",
        c_input_data="Simple transparent byte-scan math inside snippet.",
        c_steps=["Compare full CSV scan vs Parquet column pruning + row-group skipping + ZSTD compression."],
        c_language="python", c_lab_runner="python",
        c_starter_code="csv_gb = 100.0\nresult = csv_gb",
        c_code=(
            "csv_gb = 100.0\n"
            "parquet_compressed_gb = csv_gb / 4.0  # typical 4x compression\n"
            "cols_needed, total_cols = 2, 50\n"
            "rg_needed, total_rg = 1, 12\n"
            "parquet_scanned_mb = round(parquet_compressed_gb * 1024 * (cols_needed / total_cols) * (rg_needed / total_rg), 2)\n"
            "speedup_x = round((csv_gb * 1024) / parquet_scanned_mb, 1)\n"
            "result = {'csv_scan_mb': csv_gb * 1024, 'parquet_scan_mb': parquet_scanned_mb, 'io_reduction_x': speedup_x}\n"
            "print(result)"
        ),
        c_line_by_line=[
            ("parquet_compressed_gb = csv_gb / 4.0", "Columnar similarity compresses tightly with RLE + dictionary + ZSTD."),
            ("(cols_needed / total_cols)", "Column pruning skips 48 unread columns completely."),
            ("(rg_needed / total_rg)", "Footer min/max stats prune 11 irrelevant row groups before fetching bytes!"),
        ],
        c_expected_output="`{'csv_scan_mb': 102400.0, 'parquet_scan_mb': 85.33, 'io_reduction_x': 1200.0}` (1,200x less I/O!).",
        c_validation="Confirm byte reduction clearly demonstrates compound effect of compression + column + row-group pruning.",
        c_solution_explanation="This is why columnar formats dominate cloud OLAP — skipping 99.9% of bytes beats buying bigger CPUs every time.",
        d_scenarios=["Multi-region AWS/Azure analytical platforms minimizing cross-cloud egress fees."],
        d_prod_arch="Parquet/Delta ZSTD + automated observability monitors + federated catalog governance.",
        d_scalability="Avoid wide un-compressed JSON blobs inside hot Parquet columns.",
        d_reliability="Detect silent zero-error upstream shifts via Distribution & Volume anomaly checks.",
        d_security="Encrypt data at rest & enforce catalog-level column policies consistently across clouds.",
        d_governance="Data Mesh works ONLY when backed by a strong self-serve platform & federated governance.",
        d_monitoring="Freshness, Volume, Schema, Distribution, Lineage — automate all 5.",
        d_cost="Beware cross-cloud egress ($0.05–$0.09/GB); co-locate compute in the exact cloud region as storage!",
        e_failures=[
            {"error": "Data Mesh degenerated into 10 siloed data swamps", "symptom": "Domains stopped sharing compatible IDs/SLAs.", "root_cause": "Decentralized ownership without federated governance or self-serve platform.", "investigation": "Check contract coverage across domains.", "recovery": "Introduce central catalog & minimum product standards.", "prevention": "Adopt Mesh gradually only at true org scale (50+ engineers)."},
        ],
        f_alternatives=[
            {"option": "Data Fabric (Tech-Centric)", "pros": "Fast centralized metadata & automation.", "cons": "Central data team can become bottleneck."},
            {"option": "Data Mesh (Org-Centric)", "pros": "Scales ownership across domain teams.", "cons": "High maturity required; fails in small teams."},
        ],
        f_tech_selection="Small/medium org (<50 data staff) → centralized Lakehouse/Fabric. Large multi-BU org → selective Data Mesh domains.",
        f_capacity="ZSTD cuts storage 25–40% further than Snappy with slightly higher CPU write cost.",
        f_perf_tradeoffs="Tiny Row Groups defeat compression; huge Row Groups reduce pruning precision — 128 MB is the classic sweet spot.",
        f_adr_note="Keep compute and storage in the exact same region unless legal sovereignty forces multi-region.",
        g_mcqs=[
            {"question": "Where does Parquet store column min/max statistics for row-group skipping?", "options": ["Inside row 1", "In the File Footer read first by engines", "In a separate CSV file", "Parquet has no stats"], "answer_index": 1, "explanation": "Reading the Footer once lets engines skip irrelevant row groups via byte-range reads."},
            {"question": "What are the 5 pillars of Data Observability?", "options": ["Fast, Cheap, Small, Green, Local", "Freshness, Volume, Schema, Distribution, Lineage", "Dev, QA, Prod, DR, Local", "CPU, RAM, Disk, Net, GPU"], "answer_index": 1, "explanation": "Those five pillars catch silent data defects that green pipeline logs miss."},
        ],
        g_coding_task="Re-run the Python pruning calculator for a `SELECT *` query (all 50 cols) and compare how much speedup disappears!",
        g_debugging_challenge="Why is `SELECT *` on a 100-column Parquet table an anti-pattern in both Spark and BigQuery/Snowflake?",
        g_scenario_question="A 12-person startup wants to implement full Data Mesh next month. Push back honestly with concrete reasoning.",
        g_interviews=[
            {"q": "Explain Parquet's internal structure and why it compresses better than CSV.", "a": "Row Groups contain Column Chunks encoded per type (Dictionary/RLE/Bit-packing) + Snappy/ZSTD compression + Footer min/max stats. Similar values sit together so compression ratios hit 4x–10x."},
            {"q": "Data Mesh vs Data Fabric in two sentences?", "a": "Mesh is an organizational paradigm giving business domains end-to-end data-product ownership with federated governance. Fabric is a technical integration layer automating metadata, lineage, and access across heterogeneous sources."},
        ],
        g_design_challenge="Design the 5-pillar observability spec for a company's critical `daily_revenue` Gold table.",
        caif_source_refs=[
            {"path": "backend/app/services/academy_service.py", "why": "`get_coverage_matrix()` transparently reports live vs missing observability sources."},
        ],
        references=[
            {"title": "Apache Parquet Internals", "url": "https://parquet.apache.org/docs/file-format/", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    # MODULE 12: DEVOPS AND DATAOPS
    build_lesson(
        module_number=12, lesson_number=1,
        slug="m12-l01-git-cicd-iac-secrets-rollback",
        title="Git Workflows, CI/CD (GitHub Actions / Azure DevOps), IaC, Secrets & Rollback",
        difficulty="intermediate", estimated_minutes=35,
        a_simple=(
            "Clicking buttons inside the Azure Portal to create resources works once — then nobody remembers what changed when Prod breaks! "
            "**DataOps** treats pipelines like real software: every change lives in **Git**, passes automated **CI tests** in Pull Requests, "
            "deploys via **CD + IaC (Terraform/Bicep)** with zero hardcoded secrets, and supports clean **rollbacks**."
        ),
        a_definition=(
            "CI (Continuous Integration) automatically runs lint, unit tests, schema checks, and secret scans on every PR. "
            "CD (Continuous Delivery/Deployment) promotes verified artifacts Dev → QA → Prod using IaC and environment overrides. "
            "Git hygiene enforces short-lived feature branches, protected `main`, code review, and atomic commits."
        ),
        a_why=(
            "One accidental commit of `.env` or an API key into a public GitHub repo gets scraped by bots in under 60 seconds! "
            "And manual portal edits cause 'configuration drift' where Dev passes and Prod crashes."
        ),
        a_analogy=(
            "Git + CI/CD = an aircraft assembly line with automated torque wrenches, checklists, and flight-recorder diffs before any plane enters service."
        ),
        a_where_used=["GitHub Actions / Azure DevOps pipelines deploying ADF, Databricks DABs, and FastAPI apps"],
        a_prerequisites=["Basic Git (`add`, `commit`, `push`, `branch`, `PR`)."],
        b_architecture="Feature Branch → Pull Request → [CI: Ruff/Lint + Pytest + Secret Scan + Build] → Peer Approval → Merge to `main` → [CD: Deploy Dev → Smoke Test → Prod Gate].",
        b_components=["Protected `main` Branch + PR Review", "`.gitignore` (`.env`, `*.enc`, `*.db`, `node_modules`)", "GitHub Actions YAML / Azure DevOps YAML", "Terraform / Bicep / Databricks Asset Bundles", "Rollback Strategy (Git revert / Delta RESTORE)"],
        b_internal_execution="CI runs in a clean ephemeral Linux/Windows runner container starting strictly from committed files — immediately catching 'works on my laptop because of a local file' bugs!",
        b_data_flow="Code Push → CI Runner [Lint + Unit + Build + Secret Scan] → Artifact → CD Deploy → Smoke Test → Prod.",
        b_lifecycle=["1. Branch from `main`.", "2. Write code + tests locally.", "3. Open PR → green CI.", "4. Deploy via CD.", "5. Revert fast if smoke check fails."],
        b_diagram=(
            "[feature/xyz] -> [PR] -> [CI: pytest + lint + build + secret-scan]\n"
            "                                |\n"
            "                            (Approved)\n"
            "                                v\n"
            "  [main] -> [CD: Deploy Staging -> Smoke Test -> Deploy Prod]"
        ),
        c_objective="Review a real minimal GitHub Actions CI workflow YAML (free tier!) validating Python `pytest` + React Vite build + secret exclusion.",
        c_scenario="Protect CAIF-style monorepo (`backend/` + `frontend/`) so broken code or failing regression tests can never merge to `main`.",
        c_input_data="Example GitHub Actions YAML workflow definition.",
        c_steps=["Study each step (`checkout`, `setup-python`, `pytest`, `setup-node`, `npm run build`).", "Note zero secrets hardcoded anywhere.", "Verify local `.gitignore` rules match CAIF's actual `.gitignore`."],
        c_language="yaml", c_lab_runner="manual",
        c_starter_code="name: CI\non: [pull_request]",
        c_code=(
            "name: CAIF CI\n"
            "on:\n"
            "  pull_request:\n"
            "    branches: [main]\n"
            "jobs:\n"
            "  backend-tests:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - uses: actions/checkout@v4\n"
            "      - uses: actions/setup-python@v5\n"
            "        with: { python-version: '3.12' }\n"
            "      - run: pip install -r backend/requirements.txt\n"
            "      - run: PYTHONPATH=backend pytest backend/tests/test_enterprise_academy.py backend/tests/test_duration_enforcement.py\n"
            "  frontend-build:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - uses: actions/checkout@v4\n"
            "      - uses: actions/setup-node@v4\n"
            "        with: { node-version: '20' }\n"
            "      - run: npm --prefix frontend ci && npm --prefix frontend run build"
        ),
        c_line_by_line=[
            ("on: pull_request: branches: [main]", "Runs automatically before merge — blocks broken PRs early."),
            ("uses: actions/setup-python@v5 (3.12)", "Pins exact runtime matching production (`Python 3.12`)."),
            ("pytest ...", "Executes automated regression tests in a clean container."),
            ("npm --prefix frontend ci && run build", "Guarantees zero TypeScript compile errors reach production."),
        ],
        c_expected_output="Both `backend-tests` and `frontend-build` report green checks on GitHub PR.",
        c_validation="Confirm zero API keys, `.env`, or credentials appear inside YAML or repo files.",
        c_solution_explanation="Automated ephemeral CI catches missing imports, broken schemas, and TypeScript errors every single time without manual checklists.",
        d_scenarios=["Enterprise ADF/Databricks/FastAPI multi-stage promotion (`dev → qa → prod`)."],
        d_prod_arch="GitHub/Azure Repos + Branch Policies + Key Vault OIDC federated auth (zero long-lived CI secrets!) + IaC.",
        d_scalability="Parallel CI jobs finish full checks under 3 minutes.",
        d_reliability="Pin package & action versions; test rollback procedure before you need it at 2 AM.",
        d_security="Run `gitleaks`/secret scanning; use OIDC federation instead of static cloud keys in CI.",
        d_governance="Require 1+ peer review & signed approval gate before Prod deploy.",
        d_monitoring="Track deployment frequency, change-failure rate, and MTTR (DORA metrics).",
        d_cost="Cache pip/npm dependencies; run heavy GPU/render jobs only on demand.",
        e_failures=[
            {"error": "Committed `.env` API key to Git", "symptom": "Secret scanner alert / hijacked quota.", "root_cause": "Missing `.gitignore` entry before `git add .`.", "investigation": "Check `git log -p` & `git check-ignore`.", "recovery": "ROTATE key immediately first! Then scrub history (`git filter-repo`).", "prevention": "`.gitignore` + pre-commit secret scanner."},
        ],
        f_alternatives=[
            {"option": "Manual Click-Ops Deploy", "pros": "Fast first hour.", "cons": "Drift, un-repeatable, impossible rollbacks."},
            {"option": "GitOps + IaC + CI/CD", "pros": "Auditable, repeatable, safe fast rollbacks.", "cons": "Initial pipeline setup investment."},
        ],
        f_tech_selection="GitHub Actions for GitHub repos; Azure DevOps for tightly integrated Azure enterprise orgs.",
        f_capacity="Public/free GitHub Actions tiers cover small/personal repos at ₹0 within free monthly minutes.",
        f_perf_tradeoffs="Split fast PR unit checks from slower nightly integration tests.",
        f_adr_note="CAIF keeps `.env`, `storage/secrets/provider_keys.enc`, `storage/archive/`, and `storage/caif.db` strictly in `.gitignore`.",
        g_mcqs=[
            {"question": "You accidentally pushed a live API key to GitHub. What is Step 1?", "options": ["Delete the line in a new commit only", "Immediately REVOKE & ROTATE the key at the provider, then clean Git history", "Make a comment saying ignore it", "Wait until tomorrow"], "answer_index": 1, "explanation": "Bots scrape public commits within seconds and Git history preserves deleted lines forever — rotation stops the bleeding immediately!"},
            {"question": "Why does running tests inside a clean CI container catch bugs missed on a developer's laptop?", "options": ["Faster internet", "It exposes missing dependencies, un-committed files, and hardcoded local paths", "More RAM", "Skips assertions"], "answer_index": 1, "explanation": "CI proves the repository itself is reproducible from scratch."},
        ],
        g_coding_task="Add a `secret-scan` check step using `git status`/regex before committing in your local workflow.",
        g_debugging_challenge="A teammate fixed a bug on Prod portal directly without updating Git. Explain what happens on next week's CD deploy.",
        g_scenario_question="Design safe zero-downtime rollback for a database schema migration + API deployment.",
        g_interviews=[
            {"q": "Difference between CI, CD (Delivery), and CD (Deployment)?", "a": "CI: automated build/test on every PR. Continuous Delivery: always release-ready with manual Prod gate. Continuous Deployment: automatically ships every green commit to Prod."},
            {"q": "What is Infrastructure as Code (IaC)?", "a": "Defining networks, storage, RBAC, and pipelines in versioned declarative files (Terraform/Bicep/DABs) so environments stay identical and reproducible."},
        ],
        g_design_challenge="Design the full Dev→QA→Prod DataOps promotion pipeline for Azure Data Factory + Databricks Asset Bundles.",
        caif_source_refs=[
            {"path": ".gitignore", "why": "Real secret/DB/archive isolation rules inside CAIF."},
            {"path": "backend/tests/test_enterprise_academy.py", "why": "Fast CI-friendly isolated unit suite."},
        ],
        references=[
            {"title": "GitHub Actions Documentation", "url": "https://docs.github.com/actions", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    # MODULE 13: ENTERPRISE DATA ENGINEERING ARCHITECTURE
    build_lesson(
        module_number=13, lesson_number=1,
        slug="m13-l01-enterprise-sizing-rpo-rto-ha-dr",
        title="Enterprise DE Architecture: Capacity Sizing, RPO/RTO, HA/DR & Cost Trade-offs",
        difficulty="architect", estimated_minutes=45,
        a_simple=(
            "A **Solution Architect** doesn't pick cool buzzwords — they translate messy business requirements "
            "('must survive a regional outage', 'under 5-minute data lag', 'under ₹3L/month') into a clean, defensible architecture "
            "with real math for storage, throughput, **RPO/RTO**, security, and cost."
        ),
        a_definition=(
            "**RPO (Recovery Point Objective)**: maximum tolerable *data loss* measured in time (e.g., 5 min). "
            "**RTO (Recovery Time Objective)**: maximum tolerable *downtime* to restore service (e.g., 30 min). "
            "**HA (High Availability)**: surviving node/zone failure automatically. **DR (Disaster Recovery)**: recovering from full regional failure."
        ),
        a_why=(
            "Promising 'zero downtime and zero data loss' without pricing it bankrupts budgets (Active-Active multi-region costs 2.5x–4x!). "
            "Quantifying RPO/RTO lets leadership consciously pick the right resilience tier per workload."
        ),
        a_analogy=(
            "Backup vs HA vs DR: Spare tire in trunk (Backup, 30m RTO), dual tires on a truck (HA, survives one blowout live), "
            "second truck waiting in a neighboring city (DR, survives an earthquake hitting the depot!)."
        ),
        a_where_used=["Banking/fintech RFPs, architecture review boards, enterprise cloud migrations"],
        a_prerequisites=["Modules 1–12."],
        b_architecture="Requirements (FR + NFR) → Ingestion (Batch + Stream) → Storage (Medallion + Geo-Redundancy) → Compute (SLA-tiered clusters) → Security/Governance (RBAC/PII/Lineage) → Observability + DR Drill.",
        b_components=["Functional & Non-Functional Requirements (NFRs)", "Throughput/Storage Sizing Math", "RPO/RTO Tiering", "HA (ZRS) vs DR (GZRS / Warm Standby / Active-Active)", "FinOps Chargeback"],
        b_internal_execution="Architect reviews explicitly trace failure modes: 'What happens if Source API goes down 6h?', 'What happens if Region East goes dark?', 'What if a bad deploy corrupts Gold?' — proving recovery for each.",
        b_data_flow="Business Goal → Quantified NFRs → Architecture Options → Trade-off Matrix → Selected ADR → Capacity Plan → Runbooks.",
        b_lifecycle=["1. Gather FR + NFRs (volume, latency, users, PII, RPO, RTO, budget).", "2. Size storage & peak burst throughput.", "3. Compare 2–3 architectures honestly.", "4. Record ADRs.", "5. Run annual DR restore drills!"],
        b_diagram=(
            "[Primary Region: East]\n"
            "  Sources -> Ingestion -> ADLS (GZRS) -> Databricks/Gold -> BI\n"
            "                              | (Async Geo-Replication, RPO ~15m)\n"
            "                              v\n"
            "[DR Region: West]      ADLS Standby -> Warm DR Scripts -> Restore (RTO < 1h)"
        ),
        c_objective="Build a transparent capacity-sizing calculator in Python 3.12 sizing 3-year Lakehouse storage + peak ingestion MB/s.",
        c_scenario="Bank processes 50M daily txns (1.2 KB raw JSON each), keeps 3 years Bronze + Silver + Gold, and spikes 4x during salary-day peak.",
        c_input_data="Volume & compression assumptions inside Python snippet.",
        c_steps=["Calculate daily raw GB.", "Apply Parquet compression (0.25x) + Medallion factor (Bronze+Silver+Gold = 2.1x).", "Compute 3-year total TB and peak burst MB/s."],
        c_language="python", c_lab_runner="python",
        c_starter_code="daily_rows = 50_000_000\nresult = daily_rows",
        c_code=(
            "daily_rows = 50_000_000\n"
            "avg_raw_kb = 1.2\n"
            "parquet_ratio = 0.25\n"
            "medallion_mult = 2.1  # Bronze(1.0) + Silver(0.8) + Gold(0.3)\n"
            "years = 3\n"
            "\n"
            "daily_raw_gb = (daily_rows * avg_raw_kb) / (1024 * 1024)\n"
            "daily_lake_gb = daily_raw_gb * parquet_ratio * medallion_mult\n"
            "total_3y_tb = round((daily_lake_gb * 365 * years) / 1024, 2)\n"
            "avg_mbps = (daily_raw_gb * 1024) / 86400\n"
            "peak_4x_mbps = round(avg_mbps * 4, 2)\n"
            "result = {'daily_raw_gb': round(daily_raw_gb, 1), 'daily_lake_gb': round(daily_lake_gb, 1), 'total_3y_tb': total_3y_tb, 'peak_4x_mb_per_s': peak_4x_mbps}\n"
            "print(result)"
        ),
        c_line_by_line=[
            ("daily_raw_gb", "Converts row count × avg JSON bytes into real GB/day."),
            ("parquet_ratio * medallion_mult", "Accounts for columnar compression AND multi-hop storage realistically."),
            ("peak_4x_mb_per_s", "Always size streaming/ingestion pipelines for **peak burst**, never sleepy 24h average!"),
        ],
        c_expected_output="`{'daily_raw_gb': 57.2, 'daily_lake_gb': 30.0, 'total_3y_tb': 32.12, 'peak_4x_mb_per_s': 2.71}`.",
        c_validation="Double-check units (bytes vs bits, KB vs KiB) and add 30% safety growth headroom before quoting infra!",
        c_solution_explanation="Back-of-the-envelope sizing prevents both embarrassing under-provisioning crashes and bloated 10x oversizing.",
        d_scenarios=["Banking Core CDC Lakehouse, National Healthcare Data Platform, Multi-brand Retail Analytics."],
        d_prod_arch="Well-Architected 5 pillars: Reliability, Security, Cost Optimization, Operational Excellence, Performance Efficiency.",
        d_scalability="Design stateless compute over elastic object storage so 10x growth = horizontal nodes, not re-architecture.",
        d_reliability="Test DR backups/restores — an untested backup is just a hope!",
        d_security="Zero-trust networking, Private Link, customer-managed keys (CMK) if regulated, RBAC/ABAC.",
        d_governance="Federated catalog, lineage, retention automation, DPDP/GDPR erasure playbooks.",
        d_monitoring="SLIs/SLOs mapped directly to business outcomes (e.g., '99.5% of days Gold ready before 07:00 IST').",
        d_cost="Match resilience tier to workload criticality: Tier-1 Payments (GZRS + Warm Standby) vs Tier-3 Dev (LRS + auto-off).",
        e_failures=[
            {"error": "DR plan existed only in a PDF — failed when tested", "symptom": "Restoring region took 18 hours vs 1-hour RTO.", "root_cause": "Missing IaC automation & expired Key Vault permissions in DR region.", "investigation": "Run tabletop + live DR drill.", "recovery": "Automate IaC + failover runbook.", "prevention": "Mandatory annual timed DR game-day."},
        ],
        f_alternatives=[
            {"option": "Backup & Restore (RPO hours, RTO hours)", "pros": "1x cost.", "cons": "Slow recovery."},
            {"option": "Warm Standby (RPO ~15m, RTO <1h)", "pros": "Balanced enterprise default.", "cons": "~1.4x–1.7x cost."},
            {"option": "Active-Active Multi-Region (RPO ~0, RTO ~0)", "pros": "Near-zero downtime.", "cons": "2.5x–4x cost + distributed conflict complexity."},
        ],
        f_tech_selection="Always justify every dollar spent on resilience using Cost-of-Downtime vs Cost-of-Redundancy math.",
        f_capacity="Include growth factor (e.g., 40% YoY) + peak burst + retry backfill headroom in every architecture deck.",
        f_perf_tradeoffs="Never combine strict real-time streaming AND heavy cross-region sync writes unless business truly demands it.",
        f_adr_note="Head over to **Design Challenges** in the Academy to submit your Banking CDC Lakehouse architecture against the 5-pillar rubric!",
        g_mcqs=[
            {"question": "A bank says 'We can afford to lose at most 5 minutes of transactions, and must be back online within 30 minutes.' Which is which?", "options": ["RTO=5m, RPO=30m", "RPO=5m (max data loss), RTO=30m (max downtime)", "Both are SLA", "Neither matters"], "answer_index": 1, "explanation": "RPO measures tolerable data loss backward in time; RTO measures recovery duration forward."},
            {"question": "Why must ingestion throughput be sized for peak burst rather than 24-hour average?", "options": ["Math looks cooler", "Salary-day/flash-sale spikes saturate average-sized queues, causing lag storms and dropped timeouts", "Storage charges peak", "SQL requires 4x"], "answer_index": 1, "explanation": "Average sizing fails predictably on the busiest business hours of the year."},
        ],
        g_coding_task="Extend the Python sizing calculator to add 40% annual data growth compounded across years 1, 2, and 3.",
        g_debugging_challenge="A team buys Active-Active multi-region Databricks for an internal HR monthly attrition dashboard. Critique the decision politely.",
        g_scenario_question="Prepare a 60-second executive summary comparing Backup/Restore vs Warm Standby vs Active-Active.",
        g_interviews=[
            {"q": "Walk through how you design an enterprise data platform from scratch in an interview.", "a": "1) Clarify FRs & NFRs (volume, velocity, PII, RPO/RTO, budget); 2) Sketch Ingestion→Medallion→Serving; 3) Pick storage/compute/orchestration; 4) Add DQ, security, RBAC, lineage; 5) Address failure recovery & cost trade-offs."},
            {"q": "Define SLI, SLO, and SLA.", "a": "SLI = actual measured metric (e.g., freshness lag). SLO = internal target (99.5% < 15m). SLA = external contractual promise with penalties."},
        ],
        g_design_challenge="Complete the **Banking CDC & SCD2 Lakehouse** challenge inside the Academy's **Design Challenges** tab.",
        caif_source_refs=[
            {"path": "backend/app/services/academy_service.py", "why": "Hosts the 5-pillar Enterprise Design Challenge evaluator & ADRs."},
        ],
        references=[
            {"title": "Microsoft Azure Well-Architected Framework", "url": "https://learn.microsoft.com/azure/well-architected/", "version": "current", "verified": "2026-12-28"},
        ],
    ),
]

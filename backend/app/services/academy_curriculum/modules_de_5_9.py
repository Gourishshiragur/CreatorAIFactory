"""Deep Lessons A–G for Data Engineering Modules 5–9 (Azure, ADF, Databricks, PySpark, Delta)."""

from __future__ import annotations

from .schema import build_lesson

LESSONS_DE_5_9: list[dict] = [
    # MODULE 5: AZURE FUNDAMENTALS FOR DATA ENGINEERS
    build_lesson(
        module_number=5, lesson_number=1,
        slug="m05-l01-azure-storage-identity-rbac",
        title="Azure Cloud Foundations, ADLS Gen2, Key Vault, Managed Identities & RBAC",
        difficulty="foundation", estimated_minutes=35,
        a_simple=(
            "Before building Azure Data Factory or Databricks pipelines, you need to understand where files live (**ADLS Gen2**), "
            "where passwords/secrets live (**Key Vault**), and how services talk to each other safely **without hardcoded passwords** (**Managed Identity + RBAC**)."
        ),
        a_definition=(
            "Azure organizes resources as `Tenant → Subscription → Resource Group → Resource`. "
            "ADLS Gen2 enables Hierarchical Namespace (HNS) on Blob Storage so folders rename atomically and support POSIX ACLs. "
            "RBAC grants least-privilege roles at scoped boundaries; Managed Identities issue short-lived Entra ID tokens automatically."
        ),
        a_why=(
            "Plain Blob Storage simulates folders using string prefixes, so renaming a 10,000-file Spark directory takes minutes and fails partially. "
            "ADLS Gen2 HNS makes renames O(1) atomic! And Managed Identities kill leaked storage keys in Git forever."
        ),
        a_analogy=(
            "Resource Group = one project locker. ADLS Gen2 = organized filing cabinets with real drawers (atomic rename). "
            "Managed Identity = an automatic employee badge that opens only the specific drawer needed — no sticky-note passwords!"
        ),
        a_where_used=["Every Azure Lakehouse (`abfss://bronze@acct.dfs.core.windows.net/`)", "ADF & Databricks accessing Key Vault / ADLS passwordlessly"],
        a_prerequisites=["Basic cloud concepts (storage vs compute)."],
        b_architecture="Entra ID Tenant → Subscription → Resource Group (`rg-data-prod`) → [ADLS Gen2 (HNS=on), Key Vault, Azure SQL, Private Endpoints] protected by RBAC + NSG/VNet.",
        b_components=["ADLS Gen2 (`dfs.core.windows.net`)", "Hierarchical Namespace (HNS)", "Azure Key Vault (Secrets/Keys/Certs)", "System/User Managed Identity", "Private Endpoints & RBAC (`Storage Blob Data Contributor`)"],
        b_internal_execution="When Databricks reads `abfss://...`, its Managed Identity requests a short-lived OAuth token from Entra ID, presents it to ADLS over Private Link, and Azure checks both RBAC role and container ACL before streaming bytes.",
        b_data_flow="Resource Identity → Entra ID Token → RBAC + ACL Check → Private Endpoint → ADLS Gen2 Read/Write.",
        b_lifecycle=["1. Separate `dev`/`test`/`prod` Resource Groups.", "2. Enable HNS on ADLS Gen2 at creation (irreversible!).", "3. Store external secrets in Key Vault only.", "4. Assign least-privilege RBAC (never broad Owner!)."],
        b_diagram=(
            "[ADF / Databricks Managed Identity]\n"
            "     |  (1) Request Token\n"
            "     v\n"
            "[Entra ID] --Token--> [Private Endpoint] --> [ADLS Gen2 (HNS=ON)]\n"
            "                                              (RBAC + POSIX ACLs)"
        ),
        c_objective="Simulate Azure RBAC least-privilege path evaluation and Key Vault secret-reference resolution safely in Python (SIMULATION — no Azure account required).",
        c_scenario="Verify whether `adf_ingest_sp` and `bi_analyst_grp` should be allowed to write to `bronze`, read `gold`, or read `raw_pii`.",
        c_input_data="Role assignment matrix inside snippet (local simulation of Azure RBAC + POSIX ACLs).",
        c_steps=["Define role bindings for `bronze`, `silver`, `gold`.", "Evaluate access checks for `write` and `read`.", "Verify `bi_analyst_grp` is denied `bronze` and `raw_pii`."],
        c_language="python", c_lab_runner="python",
        c_starter_code="roles = {'adf_mi': {'bronze': {'read','write'}}}\nresult = roles",
        c_code=(
            "# SIMULATION: Local Azure ADLS Gen2 RBAC + Container ACL check\n"
            "acls = {\n"
            "    'adf_mi': {'bronze': {'read', 'write'}, 'silver': {'read'}},\n"
            "    'databricks_mi': {'bronze': {'read'}, 'silver': {'read', 'write'}, 'gold': {'read', 'write'}},\n"
            "    'bi_analyst': {'gold': {'read'}},\n"
            "}\n"
            "def check_access(principal, container, action):\n"
            "    allowed = action in acls.get(principal, {}).get(container, set())\n"
            "    return f'{principal} -> {action} {container}: ' + ('ALLOW' if allowed else 'DENY')\n"
            "\n"
            "checks = [\n"
            "    check_access('adf_mi', 'bronze', 'write'),\n"
            "    check_access('databricks_mi', 'gold', 'write'),\n"
            "    check_access('bi_analyst', 'gold', 'read'),\n"
            "    check_access('bi_analyst', 'bronze', 'read'),\n"
            "    check_access('adf_mi', 'gold', 'write'),\n"
            "]\n"
            "result = checks\n"
            "for line in checks:\n"
            "    print(line)"
        ),
        c_line_by_line=[
            ("acls = {...}", "Models least-privilege separation: ADF writes only Bronze, Databricks curates Silver/Gold, BI reads only Gold."),
            ("check_access(principal, container, action)", "Evaluates RBAC scope strictly at `(principal, container, action)` granularity — default DENY."),
            ("bi_analyst -> read bronze: DENY", "Prevents unmasked raw PII & duplicate records from leaking to BI dashboards."),
        ],
        c_expected_output="First 3 checks `ALLOW`, last 2 checks `DENY`.",
        c_validation="Ensure zero principals hold unnecessary broad `write` on unrelated layers.",
        c_solution_explanation="Default-deny scoped RBAC with Managed Identities stops leaked credentials and enforces Medallion boundaries automatically.",
        d_scenarios=["Multi-environment Azure Landing Zone (`sub-data-dev`, `sub-data-prod`) isolated by Entra groups & Private Links."],
        d_prod_arch="ADLS Gen2 (`LRS` dev / `ZRS` or `GZRS` prod) + Key Vault + VNet Private Endpoints + Budget Alerts.",
        d_scalability="ADLS Gen2 scales to exabytes with high concurrent throughput (`abfss://`).",
        d_reliability="Use `ZRS`/`GZRS` redundancy for mission-critical Bronze/Gold data.",
        d_security="Disable public network access on prod ADLS/Key Vault; disable Shared Key auth where possible!",
        d_governance="Tag every Resource Group (`env`, `owner`, `cost_center`) via Azure Policy.",
        d_monitoring="Route Entra/Storage diagnostic logs to Log Analytics & alert on `403 AuthorizationFailure` spikes.",
        d_cost="Set Lifecycle Management rules moving 90d+ Bronze to Cool/Archive tier (~5x–10x cheaper) + Azure Budgets!",
        e_failures=[
            {"error": "`403 AuthorizationPermissionMismatch` on ADLS", "symptom": "ADF/Databricks fails accessing `abfss://`.", "root_cause": "Assigned Management-plane `Contributor` instead of Data-plane `Storage Blob Data Contributor`!", "investigation": "Check IAM → Data-plane role assignments.", "recovery": "Assign `Storage Blob Data Contributor` / `Reader`.", "prevention": "IaC templates encoding exact data-plane roles."},
            {"error": "Forgot to enable Hierarchical Namespace at creation", "symptom": "Slow renames & no POSIX ACLs.", "root_cause": "Created plain Blob instead of ADLS Gen2.", "investigation": "Check Storage account properties.", "recovery": "Enable HNS migration or create new ADLS Gen2 account.", "prevention": "Enforce HNS via Azure Policy / Terraform."},
        ],
        f_alternatives=[
            {"option": "Storage Account Keys", "pros": "Quick demo.", "cons": "Full god-mode access, never expires automatically, hard to rotate safely."},
            {"option": "Managed Identity + RBAC", "pros": "Zero secrets, scoped, auto-rotated Entra tokens.", "cons": "Takes 5 extra minutes of IAM setup."},
        ],
        f_tech_selection="Always use Managed Identity + RBAC + Key Vault for non-Azure APIs; reserve Account Keys strictly for emergencies.",
        f_capacity="Account storage throughput caps exist — shard massive multi-PB hot workloads across multiple accounts.",
        f_perf_tradeoffs="Use `abfss://` (TLS + dfs endpoint), never legacy `wasbs://` (slower, non-HNS).",
        f_adr_note="CAIF applies this exact principle locally: `storage/secrets/provider_keys.enc` + `.env` stay gitignored and never leak into frontend JS.",
        g_mcqs=[
            {"question": "Why does assigning Azure `Contributor` NOT allow reading files inside ADLS Gen2?", "options": ["ADLS is read-only", "`Contributor` is a control-plane role; reading/writing blobs requires a data-plane role like `Storage Blob Data Contributor`", "Key Vault blocks it", "Only Owner works"], "answer_index": 1, "explanation": "Azure splits control-plane (managing resources) from data-plane (reading/writing data)."},
            {"question": "What feature turns Azure Blob Storage into ADLS Gen2?", "options": ["Public Access", "Hierarchical Namespace (HNS)", "Static Website", "CORS"], "answer_index": 1, "explanation": "HNS enables real directories, O(1) atomic renames, and POSIX ACLs essential for Spark/Delta."},
        ],
        g_coding_task="Add a `retention_days` lifecycle check flagging `bronze` folders older than 90 days for `Cool` tier transition.",
        g_debugging_challenge="A pipeline URL uses `wasbs://` instead of `abfss://` and Key Vault holds hardcoded storage keys. List 3 concrete risks.",
        g_scenario_question="Design the Subscription/RG/RBAC layout for a company with Dev, QA, and Prod teams and strict cost chargebacks.",
        g_interviews=[
            {"q": "Difference between RBAC and POSIX ACLs on ADLS Gen2?", "a": "RBAC sets coarse container/account roles (`Storage Blob Data Reader`); ACLs set fine-grained folder/file POSIX permissions (`rwx`) evaluated after RBAC check."},
            {"q": "Difference between System-Assigned and User-Assigned Managed Identity?", "a": "System-Assigned shares the exact lifecycle of one resource (deleted with it). User-Assigned is standalone and reusable across multiple resources/deployments."},
        ],
        g_design_challenge="Architect a zero-secret, private-network Azure foundation for ADLS Gen2 + Key Vault + Azure SQL + Databricks.",
        caif_source_refs=[
            {"path": "backend/app/providers/secrets_and_policy.py", "why": "CAIF's local equivalent of Key Vault secret isolation & redaction."},
        ],
        references=[
            {"title": "ADLS Gen2 Introduction", "url": "https://learn.microsoft.com/azure/storage/blobs/data-lake-storage-introduction", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    build_lesson(
        module_number=5, lesson_number=2,
        slug="m05-l02-azure-sql-networking-cost",
        title="Azure SQL, Private Networking & Cloud Cost Governance",
        difficulty="intermediate", estimated_minutes=30,
        a_simple=(
            "Every Azure data engineer interacts with **Azure SQL** (control tables, watermarks, serving marts), **Virtual Networks** "
            "(keeping databases off the public internet), and **Cost Management** (avoiding surprise ₹5,00,000 cloud bills from idle clusters!)."
        ),
        a_definition=(
            "Azure SQL Database is managed PaaS SQL Server with automatic patching/backups. Private Endpoints map PaaS services onto "
            "private VNet IP addresses via Azure Private Link. Cost Governance combines tagging, budgets, auto-pause/auto-terminate, and lifecycle tiering."
        ),
        a_why=(
            "Leaving databases exposed on `0.0.0.0` invites brute-force attacks. Leaving an oversized Synapse/Databricks/SQL instance running "
            "all weekend wastes 60% of a company's annual cloud budget with zero analytical value."
        ),
        a_analogy=(
            "Private Endpoint = building a private underground tunnel between your office and the bank vault instead of carrying cash down a public highway."
        ),
        a_where_used=["ADF watermark control database", "Power BI DirectQuery serving", "Enterprise zero-trust Azure networking"],
        a_prerequisites=["Module 5 Lesson 1."],
        b_architecture="VNet (`10.10.0.0/16`) → Subnets (`snet-pe`, `snet-databricks-pub/priv`) → Private DNS Zones (`privatelink.dfs.core.windows.net`, `privatelink.database.windows.net`).",
        b_components=["Azure SQL Serverless vs Provisioned", "NSG & Route Tables", "Private Endpoint + Private DNS", "Azure Cost Management Budgets & Tags"],
        b_internal_execution="Private DNS overrides `acct.dfs.core.windows.net` inside the VNet to resolve to `10.10.2.5`, routing traffic strictly over Microsoft's private backbone.",
        b_data_flow="Client in VNet → Private DNS lookup → Private IP (`10.10.x.x`) → Azure SQL/ADLS (public endpoint disabled!).",
        b_lifecycle=["1. Choose Serverless for sporadic dev/control DBs.", "2. Disable public access in prod.", "3. Tag all resources.", "4. Set 80%/100% budget alerts."],
        b_diagram="[App/Databricks Subnet] -> [Private DNS] -> [Private Endpoint 10.10.2.5] -> [Azure SQL]",
        c_objective="Estimate monthly cloud storage + compute cost tradeoffs comparing Hot vs Cool vs Archive tiers and always-on vs auto-paused compute.",
        c_scenario="Calculate monthly savings when moving 80% of a 10 TB lake to Cool tier and shutting down dev clusters 70% of the week.",
        c_input_data="Illustrative unit-cost model (local Python simulation — clearly illustrative, check live Azure pricing calculator!).",
        c_steps=["Compute baseline always-on + Hot storage cost.", "Apply tiering (20% Hot / 80% Cool) and auto-shutdown (30% uptime).", "Inspect savings percentage."],
        c_language="python", c_lab_runner="python",
        c_starter_code="storage_gb = 10000\nresult = storage_gb * 0.02",
        c_code=(
            "# ILLUSTRATIVE cost-model math (verify live pricing in Azure Pricing Calculator!)\n"
            "storage_gb = 10_000\n"
            "hot_price, cool_price = 0.020, 0.010\n"
            "cluster_hr_cost, month_hrs = 2.50, 720\n"
            "\n"
            "baseline = (storage_gb * hot_price) + (cluster_hr_cost * month_hrs)\n"
            "optimized = (storage_gb * 0.2 * hot_price) + (storage_gb * 0.8 * cool_price) + (cluster_hr_cost * month_hrs * 0.30)\n"
            "savings_pct = round(((baseline - optimized) / baseline) * 100, 1)\n"
            "result = {'baseline_usd': round(baseline, 2), 'optimized_usd': round(optimized, 2), 'savings_pct': savings_pct}\n"
            "print(result)"
        ),
        c_line_by_line=[
            ("baseline = ...", "Always-on cluster (720 hrs/mo) + 100% Hot storage."),
            ("optimized = ...", "80% aged Bronze moved to Cool + dev/batch cluster running only 30% of hours."),
            ("savings_pct", "Quantifies business impact of simple FinOps hygiene."),
        ],
        c_expected_output="`{'baseline_usd': 2000.0, 'optimized_usd': 660.0, 'savings_pct': 67.0}`.",
        c_validation="Confirm compute dominates bill (90% of baseline) — optimizing idle compute saves far more than tweaking storage tiers alone.",
        c_solution_explanation="Data Engineering FinOps focuses first on idle compute auto-termination, then storage tiering & file compaction.",
        d_scenarios=["Dev/QA auto-shutdown schedules cutting enterprise cloud spend > 60%."],
        d_prod_arch="Hub-spoke VNet with Private Endpoints, Serverless SQL for control tables, and automated Cost Anomaly Alerts.",
        d_scalability="Azure SQL Hyperscale scales multi-TB operational DBs cleanly without sharding app code.",
        d_reliability="Enable geo-redundant backups (`RA-GRS`) and test restore drills annually.",
        d_security="Enforce Entra-only authentication + TLS 1.2+ + firewall rules denying public access.",
        d_governance="Mandatory `cost_center`, `env`, and `owner` tags enforced via Azure Policy.",
        d_monitoring="Track DTU/vCore utilization, connection pool exhaustion, and daily cost burn rate.",
        d_cost="Always terminate idle clusters after 15–30 min inactivity; use Spot VMs for fault-tolerant workers.",
        e_failures=[
            {"error": "Databricks/ADF cannot reach Azure SQL (`Connection timeout`)", "symptom": "Works locally? Fails inside VNet.", "root_cause": "Missing Private DNS link or NSG blocking port 1433.", "investigation": "Check DNS resolution & NSG flow logs.", "recovery": "Link Private DNS Zone & allow TCP 1433 outbound.", "prevention": "Automated connectivity smoke test post-IaC deploy."},
        ],
        f_alternatives=[
            {"option": "Serverless SQL", "pros": "Auto-pauses to near-zero compute cost.", "cons": "~30–60s cold-start wake delay."},
            {"option": "Provisioned vCore", "pros": "Zero cold start, predictable SLA.", "cons": "Bills 24/7 even when idle."},
        ],
        f_tech_selection="Use Serverless for dev/metadata/control DBs; use Provisioned for constant low-latency production APIs.",
        f_capacity="Size vCores around peak concurrent connections + buffer pool RAM, not average CPU.",
        f_perf_tradeoffs="Cold-start wake adds latency to the first morning ADF Lookup — set timeout ≥ 120s or retry.",
        f_adr_note="CAIF itself practices ₹0 FinOps strictly inside `ZeroCostPolicy`.",
        g_mcqs=[
            {"question": "What usually dominates an unoptimized analytics cloud bill?", "options": ["Text logs", "Idle always-on compute clusters", "DNS queries", "Resource Group tags"], "answer_index": 1, "explanation": "Compute billed 720 hrs/mo dwarfs object storage pennies — auto-termination yields the biggest savings."},
            {"question": "What does an Azure Private Endpoint achieve?", "options": ["Free bandwidth forever", "Maps a PaaS resource to a private VNet IP so traffic stays off the public internet", "Replaces SQL indexes", "Compresses Parquet"], "answer_index": 1, "explanation": "Private Link keeps database/storage traffic private inside Microsoft's backbone."},
        ],
        g_coding_task="Re-run the Python FinOps script assuming 15% uptime (`0.15`) and Archive tier (`0.002`) for 60% of data.",
        g_debugging_challenge="An ADF Lookup fails every Monday at 6 AM with `Database paused/timeout` on Serverless Azure SQL, then succeeds on retry. Explain why.",
        g_scenario_question="Your CFO demands a 40% reduction in Azure DE spend within 30 days without breaking SLAs. Rank your top 4 actions.",
        g_interviews=[
            {"q": "How does Private Link differ from Service Endpoints?", "a": "Private Link assigns a private IP inside your VNet, enables on-prem access over ExpressRoute/VPN, and stops data exfiltration. Service Endpoints keep the PaaS public IP and only restrict subnet ACLs."},
            {"q": "How do you handle cold starts on Azure SQL Serverless?", "a": "Configure ADF retry count (e.g., 2 retries, 30s interval) or use a tiny warmup query before parallel ForEach lookups."},
        ],
        g_design_challenge="Sketch a hub-spoke Azure network connecting on-prem SQL Server → SHIR → ADLS Gen2 → Databricks with zero public endpoints.",
        caif_source_refs=[
            {"path": "backend/app/providers/secrets_and_policy.py", "why": "CAIF enforces strict budget guardrails inside backend code."},
        ],
        references=[
            {"title": "Azure Private Link Overview", "url": "https://learn.microsoft.com/azure/private-link/private-link-overview", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    # MODULE 6: AZURE DATA FACTORY
    build_lesson(
        module_number=6, lesson_number=1,
        slug="m06-l01-adf-architecture-metadata-driven",
        title="ADF Core Architecture, Integration Runtimes & Metadata-Driven Pipelines",
        difficulty="intermediate", estimated_minutes=40,
        a_simple=(
            "Think of **Azure Data Factory (ADF)** as the traffic controller of Azure data engineering. It connects to SQL databases, "
            "REST APIs, SFTP servers, and on-premise machines (**Linked Services**), moves data (**Copy Activity**), and runs "
            "Databricks notebooks on schedule — using ONE reusable **metadata-driven pipeline** instead of 200 copy-pasted ones!"
        ),
        a_definition=(
            "ADF components: **Linked Service** (connection string/Key Vault/MI), **Dataset** (schema/path pointer), **Activity** (unit of work: Copy/Lookup/ForEach/Notebook), "
            "**Pipeline** (DAG of activities), **Trigger** (Schedule/Tumbling Window/Event), and **Integration Runtime (IR)** "
            "(Azure IR for cloud, Self-Hosted IR [SHIR] for on-prem/private networks)."
        ),
        a_why=(
            "Building 150 hardcoded pipelines for 150 SQL tables becomes an unmaintainable nightmare. A metadata-driven design uses 1 control table "
            "(`source_schema, source_table, watermark_col, target_path, is_active`) + 1 Lookup + 1 ForEach + 1 parameterized Copy Activity!"
        ),
        a_analogy=(
            "Hardcoding 150 pipelines = hiring 150 drivers who each only know one street. "
            "Metadata-driven ADF = 1 smart dispatch sheet (`control_table`) telling reusable drivers every route dynamically."
        ),
        a_where_used=["Enterprise on-prem SQL Server → ADLS Gen2 ingestion via SHIR", "Orchestrating Databricks Bronze→Silver→Gold workflows"],
        a_prerequisites=["Module 5 (ADLS Gen2, Key Vault, Managed Identity)."],
        b_architecture="Control Table (Azure SQL) → `Lookup` (active tables) → `ForEach` (batchCount=4..10) → [`Lookup old watermark` → `Copy Activity` → `Validate/Update watermark ON SUCCESS`].",
        b_components=["Linked Service", "Parameterized Dataset", "Azure IR vs Self-Hosted IR (SHIR)", "Lookup / ForEach / Get Metadata / Switch / Web", "Tumbling Window Trigger"],
        b_internal_execution="Inside `ForEach`, reference dynamic expressions like `@item().source_table` and `@concat('bronze/', item().domain, '/', item().source_table)`. Set `isSequential: false` with bounded `batchCount` so you don't overwhelm source OLTP!",
        b_data_flow="Trigger → Lookup Control Rows → Parallel ForEach → Copy via IR/SHIR → ADLS Bronze Parquet → Update Control Table.",
        b_lifecycle=["1. Read active rows from control table.", "2. Query `MAX(watermark)` from source.", "3. Copy delta window `(last_wm, new_wm]`.", "4. Update `last_wm` ONLY `On Success` of Copy + Check."],
        b_diagram=(
            "[Control Table (150 tables)]\n"
            "      | Lookup(is_active=1)\n"
            "      v\n"
            "[ForEach batchCount=6]\n"
            "   +--> [Get new_wm] -> [Copy (last_wm..new_wm] -> ADLS] --OnSuccess--> [Update Watermark]"
        ),
        c_objective="Run the local **ADF Watermark Partial-Load Simulation** comparing broken parallel watermark update vs safe On-Success gating.",
        c_scenario="Copy Activity fails after transferring 420 of 1,000 rows. Compare what happens to the remaining 580 rows in broken vs fixed designs.",
        c_input_data="Local simulator `adf_watermark_partial_load` (`SIMULATION` — no Azure subscription needed).",
        c_steps=["Run `adf_watermark_partial_load` via the Simulator button.", "Compare `broken_flow.data_loss_rows` vs `fixed_flow.data_loss_rows`.", "Review the 4-step reconciliation guard."],
        c_language="python", c_lab_runner="simulation", c_sim_type="adf_watermark_partial_load",
        c_starter_code="# Click 'Run Simulation' to execute `adf_watermark_partial_load`!",
        c_code=(
            "# ADF Dynamic Expression Pattern (pseudo-JSON expression):\n"
            "source_query = (\n"
            "    \"SELECT * FROM {schema}.{tbl} \"\n"
            "    \"WHERE {wm_col} > '{last_wm}' AND {wm_col} <= '{new_wm}'\"\n"
            ")\n"
            "# Critical dependency rule:\n"
            "#   CopyActivity --(Success)--> ReconcileCounts --(Success)--> UpdateWatermark\n"
            "#   NEVER attach UpdateWatermark via 'Completion' or parallel branch!"
        ),
        c_line_by_line=[
            ("WHERE {wm_col} > last_wm AND {wm_col} <= new_wm", "Bounded half-open window ensures rows arriving mid-copy aren't skipped or lost!"),
            ("--(Success)--> ReconcileCounts", "Verifies rows copied == source delta count before moving watermark."),
            ("NEVER attach via 'Completion'", "`Completion` runs even when Copy FAILED, permanently skipping missing rows!"),
        ],
        c_expected_output="JSON showing `broken_flow.data_loss_rows = 580` vs `fixed_flow.data_loss_rows = 0`.",
        c_validation="Verify `mode == 'SIMULATION'` and `fixed_flow` checks `1000 == 1000` before updating watermark.",
        c_solution_explanation="Tying watermark advancement strictly to verified success prevents silent permanent data gaps.",
        d_scenarios=["Nightly SAP/Oracle/SQL Server multi-table ingestion into ADLS Gen2."],
        d_prod_arch="High-availability 2-node SHIR cluster + Key Vault-backed Linked Services + Azure DevOps Git CI/CD.",
        d_scalability="Note ADF `ForEach` cap is 100,000 items (batchCount up to 50); `Lookup` returns max 5,000 rows / 4 MB!",
        d_reliability="Configure retries (`retry=3`, `retryIntervalInSeconds=30`) on transient activities + failure alerting via Logic App/Webhook.",
        d_security="Enable Managed Identity + Managed VNet IR or SHIR with outbound-only HTTPS 443.",
        d_governance="Log every run (`run_id`, `rows_read`, `rows_written`, `status`, `new_wm`) to an audit table.",
        d_monitoring="Watch ADF Monitor for `InProgress` stuck SHIR queues & failed triggers.",
        d_cost="Minimize `DIU` over-provisioning; run heavy Python transforms in Databricks instead of expensive Data Flows when possible.",
        e_failures=[
            {"error": "`Lookup` activity silently truncates / fails > 5,000 rows", "symptom": "Missing tables in metadata run.", "root_cause": "Hit ADF `Lookup` 5,000-row / 4 MB limit.", "investigation": "Check Lookup output row count.", "recovery": "Paginate control metadata or chunk by domain.", "prevention": "Alert when control table approaches 4,000 rows."},
            {"error": "On-prem SHIR single node reboot breaks nightly load", "symptom": "All on-prem Copy tasks fail.", "root_cause": "Single point of failure SHIR VM.", "investigation": "Check SHIR node status.", "recovery": "Bring node online & rerun failed slice.", "prevention": "Deploy minimum 2 SHIR nodes in HA pair."},
        ],
        f_alternatives=[
            {"option": "ADF Copy + Databricks", "pros": "Easy connectors, strong orchestration, code-first transforms.", "cons": "Extra moving part vs Databricks-only."},
            {"option": "ADF Mapping Data Flows", "pros": "No-code visual transforms.", "cons": "Expensive Spark cold-starts; harder Git code reviews than PySpark/SQL."},
        ],
        f_tech_selection="Use ADF for ingestion connectors & scheduling; use Databricks/SQL for complex transformations.",
        f_capacity="Scale SHIR CPU/RAM + concurrent jobs setting carefully so on-prem SQL Server isn't saturated.",
        f_perf_tradeoffs="Use binary/Parquet staging + parallel copy partitions (`partitionOption: DynamicRange`) for large tables.",
        f_adr_note="Keep ADF pipelines tiny, parameterized, and Git-versioned (`adf_publish` / ARM/Bicep CI/CD).",
        g_mcqs=[
            {"question": "Which Integration Runtime is required to ingest from an on-premises SQL Server inside a private corporate network?", "options": ["Azure IR", "Self-Hosted IR (SHIR)", "Public IR", "Edge IR"], "answer_index": 1, "explanation": "SHIR installs inside the corporate network and opens outbound-only TLS connections to Azure."},
            {"question": "What happens if `Update Watermark` uses a `Completion` dependency instead of `Success`?", "options": ["It runs faster", "If Copy fails, the watermark still advances — causing silent permanent data loss!", "It retries Copy automatically", "Nothing changes"], "answer_index": 1, "explanation": "`Completion` fires on both success and failure, skipping failed rows on the next run."},
        ],
        g_coding_task="Design the SQL DDL for `etl_control_tables` and `etl_audit_log` supporting watermark, soft-disable, and reconciliation.",
        g_debugging_challenge="A `ForEach` runs 50 concurrent SQL queries against a small on-prem ERP database and triggers blocking timeouts. How do you fix it?",
        g_scenario_question="Explain why Tumbling Window Triggers beat Schedule Triggers for historical hourly backfills.",
        g_interviews=[
            {"q": "Compare Schedule, Tumbling Window, and Storage Event triggers in ADF.", "a": "Schedule runs on wall-clock cron (no built-in slice dependency). Tumbling Window creates contiguous non-overlapping slices with self-dependency & easy backfill. Event fires when blobs land/delete in ADLS."},
            {"q": "How do you deploy ADF across Dev → QA → Prod?", "a": "Connect Dev ADF to Git; export ARM/Bicep templates (or `@microsoft/azure-data-factory-utilities`) via GitHub Actions/Azure DevOps, overriding Linked Service parameters per environment."},
        ],
        g_design_challenge="Architect a metadata-driven ADF pipeline ingesting 200 tables from SQL Server + 15 paginated REST endpoints safely.",
        caif_source_refs=[
            {"path": "backend/app/services/scheduler.py", "why": "CAIF's own persistent job queue implementing retries, locks, and restart recovery."},
        ],
        references=[
            {"title": "Azure Data Factory Documentation", "url": "https://learn.microsoft.com/azure/data-factory/", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    # MODULE 7: AZURE DATABRICKS
    build_lesson(
        module_number=7, lesson_number=1,
        slug="m07-l01-databricks-compute-unity-catalog",
        title="Azure Databricks Workspaces, Compute, Unity Catalog & Workflows",
        difficulty="intermediate", estimated_minutes=35,
        a_simple=(
            "**Azure Databricks** combines Apache Spark, Delta Lake, SQL warehouses, notebooks, and ML inside one managed platform. "
            "**Unity Catalog** sits on top as the single permission brain across every table, volume, and AI model — using a clean 3-level name: "
            "`catalog.schema.table` (e.g., `prod_finance.silver.orders`)."
        ),
        a_definition=(
            "Databricks separates the **Control Plane** (UI, jobs scheduler, notebooks — managed by Databricks) from the **Compute Plane** "
            "(Spark clusters/VMs running inside your Azure VNet + ADLS). **Job Compute** spins up for one pipeline run and terminates immediately "
            "(far cheaper than All-Purpose interactive clusters!)."
        ),
        a_why=(
            "Running production jobs on shared All-Purpose clusters causes dependency conflicts, noisy-neighbor crashes, and ~2x higher DBU cost. "
            "Unity Catalog replaces messy per-cluster mount points with audited, centralized governance."
        ),
        a_analogy=(
            "All-Purpose cluster = leaving a taxi meter running parked outside all day. "
            "Job Compute = calling a taxi only for your ride and dismissing it upon arrival."
        ),
        a_where_used=["Enterprise Bronze→Silver→Gold Lakehouse pipelines", "Databricks Asset Bundles (DABs) CI/CD", "Unity Catalog row/column security"],
        a_prerequisites=["Module 5 (ADLS Gen2, RBAC) and Module 6 (ADF)."],
        b_architecture="Control Plane ↔ Serverless/Classic VNet Compute Plane ↔ Unity Catalog (Metastore → Catalog → Schema → Table/Volume) ↔ ADLS Gen2.",
        b_components=["3-Level Namespace (`catalog.schema.table`)", "All-Purpose vs Job Compute vs SQL Warehouse", "Unity Catalog Volumes & External Locations", "Databricks Workflows (multi-task DAG + retries)", "Asset Bundles (DABs)"],
        b_internal_execution="When a job runs, the Databricks Jobs API provisions ephemeral VM nodes, attaches the Unity Catalog Access Connector (Managed Identity), executes tasks in DAG order, writes lineage automatically, and destroys VMs cleanly upon exit.",
        b_data_flow="Workflow Trigger → Ephemeral Job Cluster → Read `prod.bronze.*` via UC → Write `prod.silver.*` + Auto Lineage → Terminate.",
        b_lifecycle=["1. Dev interactively on tiny cluster (auto-terminate 15 min).", "2. Commit notebooks/wheels to Git.", "3. Deploy via DABs to QA/Prod using Job Compute.", "4. Monitor task failures, DBU cost & lineage."],
        b_diagram=(
            "[Unity Catalog: catalog.schema.table + Volumes + Lineage]\n"
            "                          |\n"
            "[Job Cluster (Ephemeral)] --> [Bronze -> Silver -> Gold]\n"
            "   (Terminates on finish!)"
        ),
        c_objective="Trace Unity Catalog 3-level namespace permissions & DBU compute-mode savings inside Python (`SIMULATION`).",
        c_scenario="Compare monthly DBU cost of running 10 nightly jobs on All-Purpose vs Ephemeral Job Compute.",
        c_input_data="Illustrative DBU pricing model (`all_purpose=0.55`, `job=0.15` USD/DBU illustrative).",
        c_steps=["Compare runtime × DBU rate for All-Purpose (idle 10h/day) vs Job Compute (active 1h/day).", "Inspect Unity Catalog `GRANT` SQL pattern."],
        c_language="python", c_lab_runner="python",
        c_starter_code="result = {'job_dbu_rate': 0.15, 'all_purpose_rate': 0.55}",
        c_code=(
            "# SIMULATION: Databricks All-Purpose vs Ephemeral Job Compute cost check\n"
            "days = 30\n"
            "dbu_per_hr = 8  # e.g. 1 driver + 3 workers\n"
            "all_purpose_cost = days * 10 * dbu_per_hr * 0.55  # left running 10h/day\n"
            "job_compute_cost = days * 1.5 * dbu_per_hr * 0.15 # terminates right after 1.5h run\n"
            "uc_grants = [\n"
            "    'GRANT USE CATALOG ON CATALOG prod TO `data_engineers`;',\n"
            "    'GRANT USE SCHEMA ON SCHEMA prod.silver TO `data_engineers`;',\n"
            "    'GRANT SELECT ON TABLE prod.gold.revenue TO `bi_analysts`;',\n"
            "]\n"
            "result = {'all_purpose_usd': round(all_purpose_cost, 2), 'job_compute_usd': round(job_compute_cost, 2), 'savings_pct': round((1 - job_compute_cost/all_purpose_cost)*100, 1)}\n"
            "print(result)\n"
            "for g in uc_grants: print(g)"
        ),
        c_line_by_line=[
            ("all_purpose_cost vs job_compute_cost", "Combines both lower DBU rate AND zero idle uptime on Job Compute."),
            ("GRANT USE CATALOG / USE SCHEMA / SELECT", "Unity Catalog requires explicit hierarchical privilege traversal (`USE CATALOG` + `USE SCHEMA` + `SELECT`)."),
        ],
        c_expected_output="`{'all_purpose_usd': 1320.0, 'job_compute_usd': 54.0, 'savings_pct': 95.9}` + 3 UC GRANT statements.",
        c_validation="Verify savings exceed 90% when eliminating idle All-Purpose uptime.",
        c_solution_explanation="Running production DAGs on ephemeral Job Compute with Cluster Policies + Unity Catalog slashes cost while tightening governance.",
        d_scenarios=["Multi-team enterprise Lakehouse isolating `hr`, `finance`, and `sales` catalogs with cross-catalog lineage."],
        d_prod_arch="DABs CI/CD + Cluster Policies (max workers, auto-terminate) + Service Principal job ownership + Unity Catalog.",
        d_scalability="Use Photon vectorized C++ engine selectively where benchmarked speedup beats its DBU uplift.",
        d_reliability="Databricks Workflows supports task-level retries, `Repair and Rerun` (only re-runs failed task!), and alert notifications.",
        d_security="Ban legacy DBFS root mounts (`dbfs:/mnt/`); use UC External Locations + Volumes + Secret Scopes backed by Key Vault.",
        d_governance="Enable UC Row Filters & Column Masks for region/PII enforcement.",
        d_monitoring="Query `system.billing.usage` & `system.lakeflow` audit tables for cost & job tracking.",
        d_cost="Enforce Cluster Policies capping DBU/hr, auto-termination (15 min), and Spot worker pools.",
        e_failures=[
            {"error": "`Insufficient privileges: USE CATALOG`", "symptom": "User has `SELECT` on table yet query fails.", "root_cause": "Missing `USE CATALOG` or `USE SCHEMA` parent grant.", "investigation": "Run `SHOW GRANTS ON CATALOG/SCHEMA/TABLE`.", "recovery": "Grant hierarchical `USE CATALOG` + `USE SCHEMA`.", "prevention": "Manage grants via IaC/Terraform modules."},
            {"error": "Job fails because engineer left company", "symptom": "Run crashes with deactivated user token.", "root_cause": "Job configured as `run_as` personal user account.", "investigation": "Check Workflow `run_as` field.", "recovery": "Change `run_as` to Service Principal.", "prevention": "Enforce SP ownership in prod CI/CD."},
        ],
        f_alternatives=[
            {"option": "All-Purpose Cluster", "pros": "Interactive fast notebook iteration.", "cons": "Expensive, shared-state chaos for prod jobs."},
            {"option": "Ephemeral Job Compute", "pros": "Isolated, reproducible, ~3x cheaper DBUs, auto-terminates.", "cons": "2–4 min startup time (faster with Serverless/Pools)."},
        ],
        f_tech_selection="Interactive dev → All-Purpose (small, 15m auto-off). Prod jobs → Job Compute or Serverless. BI SQL → Serverless SQL Warehouse.",
        f_capacity="Start with 2–4 medium memory-optimized workers + autoscaling max 8; tune from Spark UI!",
        f_perf_tradeoffs="Instance Pools shrink startup time from 4 min to 30s at minimal standby VM cost.",
        f_adr_note="Never tie production pipelines to personal developer identities.",
        g_mcqs=[
            {"question": "What is Unity Catalog's 3-level namespace?", "options": ["region.bucket.file", "catalog.schema.table", "tenant.group.row", "db.table.column"], "answer_index": 1, "explanation": "Unity Catalog organizes assets as `catalog.schema.table` (plus volumes/functions/models)."},
            {"question": "Why should production jobs NEVER run as an individual developer's account?", "options": ["Slower Spark UI", "When the developer leaves or rotates passwords, production jobs break and audit trails blur", "DBU cost doubles", "SQL breaks"], "answer_index": 1, "explanation": "Always execute production workflows under a least-privilege Service Principal."},
        ],
        g_coding_task="Write the 3 SQL statements granting `data_analysts` read-only access to `prod.gold.daily_sales`.",
        g_debugging_challenge="A team complains Databricks bills spiked 4x this month. Name the 3 first places you inspect in `system.billing.usage` and Cluster Policies.",
        g_scenario_question="How would you structure Unity Catalog catalogs for Dev, Staging, and Prod across Finance and Marketing teams?",
        g_interviews=[
            {"q": "Difference between `All-Purpose` vs `Job Compute` vs `SQL Warehouse`?", "a": "All-Purpose: interactive notebook dev. Job Compute: ephemeral automated pipelines (much cheaper DBUs). SQL Warehouse: Photon-accelerated concurrent BI/SQL serving."},
            {"q": "What are Databricks Asset Bundles (DABs)?", "a": "YAML-based IaC packaging code, jobs, pipelines, clusters, and permissions into reproducible Git CI/CD deployments across Dev/QA/Prod."},
        ],
        g_design_challenge="Design a Databricks production deployment architecture using GitHub Actions, DABs, Service Principals, and Unity Catalog.",
        caif_source_refs=[
            {"path": "backend/app/services/academy_service.py", "why": "Explores CAIF's own simulated Delta/Databricks concepts honestly."},
        ],
        references=[
            {"title": "Azure Databricks Documentation", "url": "https://learn.microsoft.com/azure/databricks/", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    # MODULE 8: PYSPARK — DEEP TECHNICAL TRAINING (2 rich lessons!)
    build_lesson(
        module_number=8, lesson_number=1,
        slug="m08-l01-pyspark-dag-driver-executors-joins",
        title="PySpark Internals: Driver/Executors, Lazy Evaluation, DAGs, Shuffles & Joins",
        difficulty="advanced", estimated_minutes=45,
        a_simple=(
            "PySpark lets you write Python code that automatically splits work across dozens of machines. "
            "The secret is **Lazy Evaluation**: Spark doesn't run `df.filter(...)` or `df.select(...)` right away — "
            "it builds a smart recipe (**DAG**) and executes the fastest possible plan only when you call an **Action** (like `.write` or `.count()`)."
        ),
        a_definition=(
            "Spark architecture: **Driver** (builds DAG, schedules tasks — holds `collect()` results!) + **Executors** (JVM workers processing partitions in parallel). "
            "**Narrow transformations** (`filter`, `map`, `withColumn`) need NO data movement. "
            "**Wide transformations** (`groupBy`, `join`, `distinct`, `repartition`) trigger a **Shuffle** across the network, creating new **Stage** boundaries."
        ),
        a_why=(
            "Two classic mistakes crash Spark clusters instantly: (1) calling `.collect()` on a 50 GB DataFrame (crashes the Driver with OOM!), "
            "and (2) forgetting to `broadcast()` a tiny lookup table (forces an expensive Sort-Merge Shuffle on a 500 GB fact table)."
        ),
        a_analogy=(
            "Driver = restaurant head chef reading the full menu before sending orders (**DAG optimization**). "
            "Executors = line cooks working separate cutting boards (**partitions**). "
            "Shuffle = cooks running across the kitchen swapping ingredients (slow!). Broadcast = giving every cook a photocopy of the spice chart (instant!)."
        ),
        a_where_used=["Large-scale (> 50 GB) ETL/ML feature engineering on Databricks/EMR/Fabric", "High-throughput joins & aggregations"],
        a_prerequisites=["Module 2 (SQL joins/windows) and Module 3 (Python)."],
        b_architecture="PySpark Python code → Py4J/Spark Connect → Catalyst Optimizer (Logical → Optimized Logical → Physical Plan) → DAGScheduler (splits Stages at Shuffles) → TaskScheduler (1 Task per Partition!).",
        b_components=["Driver (JVM + SparkSession)", "Executors (CPU cores + RAM + Disk Spill)", "Jobs → Stages (split at Shuffle!) → Tasks (1 per partition)", "BroadcastHashJoin vs SortMergeJoin vs ShuffleHashJoin", "Catalyst & Tungsten"],
        b_internal_execution=(
            "Inside `df.filter(...).join(...).groupBy(...)`: Catalyst pushes `filter` *below* `join` (predicate pushdown), "
            "drops unused columns (column pruning), chooses `BroadcastHashJoin` if the small side < `autoBroadcastJoinThreshold` (10 MB default), "
            "else runs `SortMergeJoin` (Shuffle both sides by join key → Sort → Merge)."
        ),
        b_data_flow="Code → Unresolved Plan → Catalyst Optimized Plan → Stage DAG → Parallel Tasks → Output Files.",
        b_lifecycle=["1. Compose transformations lazily.", "2. Inspect physical plan via `df.explain(True)`.", "3. Trigger 1 single action (`.write`) — avoid repeated `.count()` debug calls!", "4. Watch Spark UI Stages for Shuffle Read/Write."],
        b_diagram=(
            "[Driver: SparkSession + Catalyst DAG]\n"
            "  Stage 1 (Narrow: scan+filter) ==SHUFFLE (Wide!)==> Stage 2 (Join/GroupBy)\n"
            "      |                                                      |\n"
            "  [Exec 1: Part 0,1]  [Exec 2: Part 2,3]  ...  [1 Task = 1 Partition]"
        ),
        c_objective="Walk through a production-grade PySpark DataFrame transformation (with `broadcast` join + AQE) and read its line-by-line physical behavior.",
        c_scenario="Join 500M `orders` rows with a 5 MB `countries` lookup without shuffling `orders` across the cluster. *(Note: PySpark is NOT installed in CAIF's local `backend/.venv`; study & verify the exact execution math using `spark_skew_aqe` simulator!)*",
        c_input_data="Local simulator `spark_skew_aqe` + annotated PySpark 3.5+ snippet.",
        c_steps=["Run the `spark_skew_aqe` simulator to see task skew impact.", "Read every line of the PySpark code explaining Narrow vs Wide boundaries.", "Identify which lines create Stage boundaries."],
        c_language="python", c_lab_runner="simulation", c_sim_type="spark_skew_aqe",
        c_starter_code="# Click 'Run Simulation' to run `spark_skew_aqe` (PySpark itself is not installed in CAIF venv).",
        c_code=(
            "from pyspark.sql import functions as F\n"
            "\n"
            "# Enable Adaptive Query Execution (AQE)\n"
            "spark.conf.set('spark.sql.adaptive.enabled', 'true')\n"
            "spark.conf.set('spark.sql.adaptive.skewJoin.enabled', 'true')\n"
            "\n"
            "orders = spark.read.table('prod.bronze.orders').filter(F.col('status') == 'PAID')  # Narrow (lazy)\n"
            "countries = spark.read.table('prod.silver.countries')                               # ~5 MB lookup\n"
            "\n"
            "joined = orders.join(F.broadcast(countries), 'country_code', 'left')                # No shuffle on orders!\n"
            "summary = joined.groupBy('region').agg(F.sum('amount').alias('rev'))                # Wide -> Shuffle Stage!\n"
            "summary.explain(mode='formatted')\n"
            "summary.write.mode('overwrite').saveAsTable('prod.gold.region_revenue')             # Action executes DAG!"
        ),
        c_line_by_line=[
            ("spark.conf.set('spark.sql.adaptive.enabled', 'true')", "Lets Spark dynamically coalesce tiny shuffle partitions & split skewed ones at runtime!"),
            (".filter(F.col('status') == 'PAID')", "Narrow transformation — pushed straight into Parquet reader (zero shuffle, lazy)."),
            ("F.broadcast(countries)", "Copies tiny 5 MB table to every executor RAM so 500M `orders` rows never move across the network!"),
            (".groupBy('region').agg(...)", "Wide transformation — triggers Shuffle Exchange & creates a new Stage boundary."),
            (".write.mode('overwrite').saveAsTable(...)", "Action — only NOW does Spark launch the entire optimized DAG."),
        ],
        c_expected_output="`spark_skew_aqe` simulator shows `before.skew_ratio = 1534.3 (OOM risk: true)` → `after_aqe_split.skew_ratio = 11.0 (OOM risk: false)`.",
        c_validation="Confirm zero Python UDFs used (`F.*` native JVM Catalyst expressions stay 10x faster!).",
        c_solution_explanation="Avoiding shuffles via `broadcast`, avoiding Python UDF serialization overhead, and trusting AQE keeps Spark jobs fast and cheap.",
        d_scenarios=["Nightly TB-scale banking reconciliation & feature generation."],
        d_prod_arch="Databricks Jobs with AQE enabled, Photon where ROI-positive, Delta targets, Spark UI history server retained.",
        d_scalability="Avoid `repartition(1)` / `.coalesce(1)` on huge tables (forces everything onto 1 core!).",
        d_reliability="Watch speculative execution & executor heartbeats on Spot VMs.",
        d_security="Never print secrets or collect sensitive PII rows into notebook outputs/logs.",
        d_governance="Use Unity Catalog tables (never raw un-governed paths).",
        d_monitoring="Watch Spark UI: Shuffle Spill (Disk), GC time (>10% bad!), Stage skew (max/median > 5x).",
        d_cost="Replacing `SortMergeJoin` with `BroadcastHashJoin` often cuts cluster runtime 50–80%.",
        e_failures=[
            {"error": "`java.lang.OutOfMemoryError` on Driver", "symptom": "Job crashes instantly with driver exit.", "root_cause": "Called `.collect()` / `.toPandas()` on huge DataFrame, or broadcast table too big.", "investigation": "Check driver heap & code for `.collect()`.", "recovery": "Write to table or `.limit()` / increase driver cautiously.", "prevention": "Ban `.collect()` on unbounded tables in PR review."},
            {"error": "Python UDF slows job 20x", "symptom": "Executors spend 90% CPU in Python serialization.", "root_cause": "Row-by-row pickle serialization between JVM and Python.", "investigation": "Spark UI shows `BatchEvalPython`.", "recovery": "Rewrite using built-in `pyspark.sql.functions` (or `pandas_udf`).", "prevention": "Always reach for native `F.*` functions first."},
        ],
        f_alternatives=[
            {"option": "DuckDB / Polars (Single Node)", "pros": "10x simpler & faster than Spark for < 50 GB data!", "cons": "Bound to one machine's RAM/disk."},
            {"option": "PySpark (Distributed)", "pros": "Scales across hundreds of nodes for multi-TB data.", "cons": "JVM/shuffle overhead hurts tiny datasets."},
        ],
        f_tech_selection="Don't use Spark for 500 MB CSVs! Use DuckDB/Polars up to single-node limits; scale to PySpark for multi-hundred-GB / multi-TB workloads.",
        f_capacity="Aim for 128 MB–256 MB per partition (`shuffle.partitions` auto-tuned by AQE).",
        f_perf_tradeoffs="`repartition(n)` does a full shuffle (balances evenly); `coalesce(n)` shrinks partitions without shuffle (can cause skew if overused).",
        f_adr_note="CAIF honestly labels Spark labs `SIMULATION` because PySpark is not installed in local `backend/.venv` (JDK 17 is present).",
        g_mcqs=[
            {"question": "Which operation triggers a Spark Shuffle (Stage boundary)?", "options": ["df.filter()", "df.withColumn()", "df.groupBy().agg()", "df.select()"], "answer_index": 2, "explanation": "`groupBy` must co-locate identical keys across the network onto the same reducer partition."},
            {"question": "Why does calling `.collect()` on a 50 GB DataFrame crash Spark?", "options": ["Executors delete the data", "It pulls ALL 50 GB into the single Driver JVM's memory, causing Driver OOM", "Shuffle fails", "Parquet rejects it"], "answer_index": 1, "explanation": "Never pull unbounded distributed data back to the Driver."},
        ],
        g_coding_task="Identify which lines in the snippet are Narrow transformations, Wide transformations, and Actions.",
        g_debugging_challenge="Explain the difference between `repartition(10)` and `coalesce(10)` when shrinking 1,000 partitions down to 10.",
        g_scenario_question="Your job runs `.cache()` on a DataFrame used only ONCE. Explain why that actually makes the job *slower*.",
        g_interviews=[
            {"q": "How do BroadcastHashJoin and SortMergeJoin differ internally?", "a": "Broadcast copies the small table to every executor and probes locally (no shuffle of large table). SortMerge shuffles both sides by join key, sorts them, and merges — scales to huge tables on both sides."},
            {"q": "What are Jobs, Stages, and Tasks in Spark?", "a": "One Action = one Job. Wide shuffle boundaries split a Job into Stages. One partition inside a Stage = one Task executed on one executor core."},
        ],
        g_design_challenge="Walk through how you diagnose a Spark job stuck at 199/200 tasks ending with Exit Code 137.",
        caif_source_refs=[
            {"path": "backend/app/services/academy_service.py", "why": "`spark_skew_aqe` simulator + `sim_spark_skew_99` interactive incident simulator."},
        ],
        references=[
            {"title": "Apache Spark Performance Tuning", "url": "https://spark.apache.org/docs/latest/sql-performance-tuning.html", "version": "latest", "verified": "2026-12-28"},
        ],
    ),

    build_lesson(
        module_number=8, lesson_number=2,
        slug="m08-l02-pyspark-skew-aqe-oom-spark-ui",
        title="Troubleshooting Skew, Executor OOM, GC Spikes & Spark UI Mastery",
        difficulty="architect", estimated_minutes=40,
        a_simple=(
            "Every senior Spark engineer knows the dread of `199/200 tasks completed` hanging for 45 minutes. "
            "That's almost always **Data Skew** — one partition got stuffed with millions of `NULL` or `'GUEST'` rows while the other 199 sat idle!"
        ),
        a_definition=(
            "Data Skew occurs when hash partitioning sends disproportionately massive data to a few tasks (`max_task / median_task >> 5x`). "
            "**AQE Skew Join** automatically splits oversized shuffle partitions. **Key Salting** appends a random bucket `0..N-1` to hot keys "
            "and explodes the smaller side to parallelize the hotspot."
        ),
        a_why=(
            "Adding bigger executors masks skew poorly and triples DBU spend. Fixing skew balances CPU across all cores so a 45-minute crashing job drops to 2 minutes."
        ),
        a_analogy=(
            "200 supermarket checkout lanes, except everyone whose loyalty ID is blank (`NULL`) gets sent to Lane #42! "
            "Splitting blank IDs across 20 open lanes instantly clears the line."
        ),
        a_where_used=["High-cardinality skewed joins (`NULL`, `'UNKNOWN'`, bot traffic, mega-merchants)"],
        a_prerequisites=["Module 8 Lesson 1 (DAGs, Shuffles, Joins)."],
        b_architecture="Spark UI → Stages → Summary Metrics (Min / 25th / Median / 75th / Max!) → Identify Shuffle Spill (Memory & Disk) + GC Time → Fix via Filter/Split NULLs, Broadcast, AQE, or Salting.",
        b_components=["Summary Metrics Distribution", "Shuffle Spill (Memory vs Disk)", "Exit Code 137 (Container OOMKiller)", "GC Overhead Limit", "Key Salting / Isolated NULL Path"],
        b_internal_execution="When a task exceeds executor RAM, Spark spills sorted maps to local NVMe disk (`Shuffle Spill (Disk)`) — slowing 10x — until OS OOMKiller terminates the container with **Exit Code 137** (`128 + SIGKILL 9`).",
        b_data_flow="Skewed Key → Single Reducer Task → Memory Exhaustion → Disk Spill → GC Pause → Exit Code 137 (OOM).",
        b_lifecycle=["1. Inspect Spark UI Summary Metrics.", "2. Profile top-10 keys (`groupBy(key).count()`).", "3. Separate NULL/default keys OR enable AQE/broadcast.", "4. Salt only if AQE + Broadcast cannot fix.", "5. Re-verify balanced max/median ratio."],
        b_diagram=(
            "BEFORE: Task 142 [######################## 18.4M NULLs -> OOM 137!]\n"
            "        Tasks 0..141, 143..199 [.] (12K rows, idle!)\n"
            "AFTER:  Split NULLs + AQE -> All 200 tasks [==] balanced (~132K max)"
        ),
        c_objective="Run a Skew-Detection SQL query in DuckDB against `orders` to expose exact hot keys (`NULL` and `GUEST`) before a join!",
        c_scenario="Profile `orders.customer_id` distribution to quantify skew before deciding whether to broadcast, split NULLs, or salt.",
        c_input_data="Preloaded DuckDB table `orders` (contains `NULL` and `GUEST` hot keys).",
        c_steps=["Coalesce NULL into explicit string `'NULL'`.", "Group by key and count rows + percentage share.", "Order descending to spot top hotspots immediately."],
        c_language="sql", c_lab_runner="sql",
        c_starter_code="SELECT customer_id, COUNT(*) FROM orders GROUP BY 1 ORDER BY 2 DESC",
        c_code=(
            "SELECT COALESCE(customer_id, 'NULL_KEY') AS join_key,\n"
            "       COUNT(*) AS row_cnt,\n"
            "       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_table\n"
            "FROM orders\n"
            "GROUP BY 1\n"
            "ORDER BY row_cnt DESC"
        ),
        c_line_by_line=[
            ("COALESCE(customer_id, 'NULL_KEY')", "Prevents blind spot when reporting NULL skew."),
            ("100.0 * COUNT(*) / SUM(COUNT(*)) OVER ()", "Computes exact share of total dataset hitting a single reducer task!"),
            ("ORDER BY row_cnt DESC", "Immediately bubbles hot keys (`GUEST`, `C001`, `C002`, `NULL_KEY`) to row 1."),
        ],
        c_expected_output="5 rows led by `GUEST` (2 rows / 25%), `C001` (25%), `C002` (25%), `C003` (12.5%), `NULL_KEY` (12.5%).",
        c_validation="At enterprise scale, ANY single key holding `> 5%` of a billion-row join warrants skew protection!",
        c_solution_explanation="Five seconds of key-cardinality profiling saves hours of blind cluster resizing.",
        d_scenarios=["E-commerce bot clickstream & guest-checkout skew remediation."],
        d_prod_arch="Automated key-skew profiler between Bronze → Silver alerting when top key > 5%.",
        d_scalability="Splitting NULL keys out (`non_null.join(...) UNION ALL null_rows`) eliminates 80% of real-world skew cleanly.",
        d_reliability="Gracefully handles unexpected viral-event spikes without crashing nightly SLAs.",
        d_security="Keep executor temp disks encrypted when spills occur.",
        d_governance="Document hot-key business causes (e.g., anonymous checkout pool `'GUEST'`).",
        d_monitoring="Alert when `max_task_duration / median_task_duration > 10` or `Shuffle Spill (Disk) > 0`.",
        d_cost="Fixes OOM without jumping from 4 executors to 32.",
        e_failures=[
            {"error": "Exit code 137 (OOMKiller)", "symptom": "Executor silently killed mid-stage.", "root_cause": "Container exceeded YARN/K8s memory limit (JVM heap + off-heap + Python overhead).", "investigation": "Check Executor Logs + Shuffle Spill.", "recovery": "Cure skew first, then tune `memoryOverhead` if Python/Arrow heavy.", "prevention": "AQE + skew alerts."},
        ],
        f_alternatives=[
            {"option": "Resize Cluster (Bigger RAM)", "pros": "Fast band-aid.", "cons": "Wastes 4x DBUs; breaks again next month as data grows."},
            {"option": "Split NULL / AQE SkewJoin / Salting", "pros": "Solves root cause permanently at lowest cost.", "cons": "Salting adds slight join-code complexity."},
        ],
        f_tech_selection="Try in order: 1) Filter/split NULLs → 2) `broadcast()` → 3) AQE `skewJoin` → 4) Manual Key Salting.",
        f_capacity="Target `< 10%` GC time and `0 GB` Shuffle Spill (Disk) on steady-state jobs.",
        f_perf_tradeoffs="Over-salting (e.g., 1,000 salt buckets) explodes the small lookup table unnecessarily — pick 8–32 buckets.",
        f_adr_note="See Academy's interactive `sim_spark_skew_99` simulation to practice this full incident investigation!",
        g_mcqs=[
            {"question": "What does container Exit Code 137 almost always mean in Spark?", "options": ["SQL syntax error", "OS OOMKiller terminated the executor container for exceeding memory limits (SIGKILL)", "Network firewall", "Missing catalog grant"], "answer_index": 1, "explanation": "Exit code 137 = 128 + 9 (SIGKILL), classically issued by Linux OOMKiller."},
            {"question": "What is the FIRST cheapest fix when 40% of a join key is `NULL`?", "options": ["Buy 10x bigger GPUs", "Split `NULL` rows out, join only non-NULL rows, then `UNION ALL` back", "Convert Parquet to CSV", "Disable AQE"], "answer_index": 1, "explanation": "NULLs never match in an inner/left join equality condition anyway, so separating them eliminates skew for free!"},
        ],
        g_coding_task="Write the PySpark pseudocode separating `df.filter(col('id').isNotNull())` from `df.filter(col('id').isNull())` before joining.",
        g_debugging_challenge="Spark UI shows `GC Time = 45%` and `Shuffle Spill (Disk) = 41 GB`. Explain the exact chain reaction causing slowness.",
        g_scenario_question="When does Key Salting make a job WORSE instead of better?",
        g_interviews=[
            {"q": "Explain Key Salting step by step.", "a": "Add random int `0..K-1` to hot keys in the big table, replicate/explode the small lookup table `K` times with `0..K-1`, join on `(key, salt)`, then drop `salt`. Spreads 1 hot key across `K` partitions."},
            {"q": "What is Adaptive Query Execution (AQE)?", "a": "Spark 3+ runtime optimizer that re-plans stages using actual shuffle stats: coalescing tiny partitions, switching SMJ→Broadcast dynamically, and splitting skewed partitions."},
        ],
        g_design_challenge="Design an automated Spark performance checklist embedded into PR reviews for a 20-engineer data team.",
        caif_source_refs=[
            {"path": "backend/app/services/academy_service.py", "why": "Contains `sim_spark_skew_99` interactive incident simulator & `spark_skew_aqe`."},
        ],
        references=[
            {"title": "Spark AQE Documentation", "url": "https://spark.apache.org/docs/latest/sql-performance-tuning.html#adaptive-query-execution", "version": "latest", "verified": "2026-12-28"},
        ],
    ),

    # MODULE 9: DELTA LAKE AND CDC
    build_lesson(
        module_number=9, lesson_number=1,
        slug="m09-l01-delta-log-acid-optimize-vacuum",
        title="Delta Lake `_delta_log`, ACID, Time Travel, OPTIMIZE, Z-ORDER/Liquid Clustering & VACUUM",
        difficulty="advanced", estimated_minutes=40,
        a_simple=(
            "Delta Lake turns a folder of plain Parquet files into a rock-solid database using one tiny hidden folder: **`_delta_log/`**. "
            "Every write appends a numbered JSON commit (`000001.json`, `000002.json`). That powers ACID safety, instant rollbacks (**Time Travel**), "
            "and high-speed table maintenance (`OPTIMIZE`, `Liquid Clustering`, `VACUUM`)."
        ),
        a_definition=(
            "Delta uses optimistic concurrency control over immutable Parquet files + `_delta_log` JSON commits (checkpointed to Parquet every 10 commits). "
            "`OPTIMIZE` compacts tiny files into large files. `Z-ORDER` / `Liquid Clustering` co-locates frequently filtered columns inside the same files "
            "for massive data skipping. `VACUUM` physically deletes unreferenced old files past retention (default 7 days!)."
        ),
        a_why=(
            "Deleting/updating old files directly breaks Time Travel and active readers! Conversely, NEVER running `VACUUM` lets cloud storage bills "
            "balloon 10x with dead files from nightly `MERGE`s."
        ),
        a_analogy=(
            "Think of Git commits for data tables: every change records which files were added/removed in a numbered log. `OPTIMIZE` defragments scattered notes into neat binders. `VACUUM` shreds obsolete drafts older than 7 days."
        ),
        a_where_used=["Azure Databricks / Fabric / OSS Delta Lakehouse tables", "Change Data Feed (CDF) incremental propagation"],
        a_prerequisites=["Module 1 Lesson 2 (Lakehouse) and Module 2 Lesson 3 (SCD2/MERGE)."],
        b_architecture="Table Dir: `part-*.parquet` + `_delta_log/000000.json, 000001.json, ..., 000010.checkpoint.parquet`.",
        b_components=["`_delta_log` Atomic JSON Commits", "Min/Max File Statistics (Data Skipping)", "Time Travel (`VERSION AS OF` / `TIMESTAMP AS OF`)", "`OPTIMIZE` + `CLUSTER BY` (Liquid Clustering)", "`VACUUM RETAIN 168 HOURS`", "Change Data Feed (`table_changes`)"],
        b_internal_execution="Data Skipping inspects each file's `min`/`max` stats stored inside `_delta_log` JSON — skipping 98% of Parquet files before even issuing an HTTP GET to ADLS!",
        b_data_flow="Write New Parquet → Atomic Commit `N.json` (add + remove tombstones) → Readers see Snapshot N instantaneously.",
        b_lifecycle=["1. Write incrementally (MERGE / append).", "2. Enable Liquid Clustering (`CLUSTER BY`) on hot filter keys.", "3. Schedule `OPTIMIZE` weekly/daily.", "4. Schedule `VACUUM` (keep ≥ 7d retention!)."],
        b_diagram=(
            "table_dir/\n"
            "  _delta_log/000000.json -> adds part-A.parquet\n"
            "  _delta_log/000001.json -> removes part-A, adds part-B (ACID swap!)\n"
            "  (part-A stays on disk for Time Travel until VACUUM > 7 days)"
        ),
        c_objective="Run the Delta SCD2 + Time Travel simulator and trace exact Version 0 vs Version 1 snapshot rows.",
        c_scenario="Inspect `_delta_log` versions before and after SCD2 `MERGE` updating `C002` and inserting `C003`.",
        c_input_data="Local simulator `delta_scd2_merge` (backed by real DuckDB SQL).",
        c_steps=["Run `delta_scd2_merge` simulator.", "Compare Version 0 (2 rows) vs Version 1 (4 rows).", "Read the Delta maintenance SQL commands below."],
        c_language="sql", c_lab_runner="simulation", c_sim_type="delta_scd2_merge",
        c_starter_code="# Click 'Run Simulation' for `delta_scd2_merge`!",
        c_code=(
            "-- Reference Delta Lake SQL maintenance & Time Travel commands (Databricks/Delta):\n"
            "SELECT * FROM prod.silver.customers VERSION AS OF 0;\n"
            "DESCRIBE HISTORY prod.silver.customers;\n"
            "RESTORE TABLE prod.silver.customers TO VERSION AS OF 0;\n"
            "OPTIMIZE prod.silver.customers;                 -- compacts small files\n"
            "VACUUM prod.silver.customers RETAIN 168 HOURS;  -- deletes obsolete files > 7 days"
        ),
        c_line_by_line=[
            ("VERSION AS OF 0", "Reads historical snapshot purely from surviving Parquet files listed in `000000.json`."),
            ("RESTORE TABLE ... TO VERSION AS OF 0", "Instant metadata rollback after a bad pipeline deploy (no file copying!)."),
            ("OPTIMIZE", "Rewrites thousands of tiny files into optimal 128 MB–1 GB files."),
            ("VACUUM ... RETAIN 168 HOURS", "Safely purges unreferenced files older than 7 days without breaking active readers."),
        ],
        c_expected_output="`delta_log_versions` containing Version 0 (`CREATE TABLE`) and Version 1 (`MERGE` preserving `C002` history + active `C003`).",
        c_validation="Never set `VACUUM RETAIN 0 HOURS` in production — it corrupts running concurrent readers and kills Time Travel!",
        c_solution_explanation="Immutable files + atomic log commits turn object storage into a fast, recoverable ACID database.",
        d_scenarios=["Instant rollback after bad Friday ETL deploy.", "CDF streaming only changed Silver rows into Gold tables."],
        d_prod_arch="Delta Liquid Clustering + Predictive Optimization + 7–30 day Time Travel retention.",
        d_scalability="Liquid Clustering replaces rigid physical Hive partitioning (`PARTITIONED BY`) preventing tiny-partition explosions.",
        d_reliability="Optimistic concurrency catches conflicting simultaneous writers cleanly.",
        d_security="Watch GDPR deletes: `DELETE FROM table` only removes from latest log — you MUST `VACUUM` past retention to physically erase PII bytes!",
        d_governance="Use `DESCRIBE HISTORY` as an immutable table mutation audit trail.",
        d_monitoring="Track average file size, file count, and un-vacuumed dead-bytes storage.",
        d_cost="Skipping `VACUUM` silently multiplies storage bill; skipping `OPTIMIZE` silently multiplies read compute bill.",
        e_failures=[
            {"error": "`VACUUM RETAIN 0 HOURS` corrupted live BI query", "symptom": "`FileNotFoundException` mid-SELECT.", "root_cause": "Deleted files still referenced by a query reading the previous snapshot.", "investigation": "Check `DESCRIBE HISTORY` for `VACUUM`.", "recovery": "Retry query on latest snapshot; restore from backup if needed.", "prevention": "Keep default 168-hour retention guard enabled!"},
            {"error": "`ConcurrentAppendException`", "symptom": "Two overlapping jobs failed MERGE.", "root_cause": "Both touched identical partition simultaneously.", "investigation": "Check overlapping trigger schedules.", "recovery": "Serialize writer jobs or isolate disjoint partitions.", "prevention": "Single-writer-per-table scheduling."},
        ],
        f_alternatives=[
            {"option": "Fixed `PARTITIONED BY (city, date)`", "pros": "Simple old pattern.", "cons": "Over-partitioning creates millions of tiny files."},
            {"option": "Liquid Clustering (`CLUSTER BY`)", "pros": "Self-adjusting, incremental, zero rigid folders.", "cons": "Requires newer Delta/Databricks runtime."},
        ],
        f_tech_selection="Default to Delta Lake Liquid Clustering over manual Z-ORDER/partitioning on modern runtimes.",
        f_capacity="Estimate total dead-file churn = `daily_updated_GB * retention_days` when sizing storage.",
        f_perf_tradeoffs="Running `OPTIMIZE` too frequently wastes write compute; schedule right after heavy batch bursts.",
        f_adr_note="ACID guarantees table consistency, NOT correct scheduling or business logic.",
        g_mcqs=[
            {"question": "Why does GDPR 'Right to be Forgotten' require `VACUUM` after `DELETE FROM` on a Delta table?", "options": ["DELETE only hides rows from new snapshots; old Parquet files retain the PII until VACUUM removes them", "DELETE is disabled in Delta", "VACUUM encrypts the disk", "No reason"], "answer_index": 0, "explanation": "Because Delta keeps old files for Time Travel, physical erasure occurs only during `VACUUM`."},
            {"question": "What is the purpose of `OPTIMIZE` in Delta Lake?", "options": ["Delete old history", "Compact many small Parquet files into optimal larger files for faster reads", "Reset primary keys", "Mask PII"], "answer_index": 1, "explanation": "Compaction cuts cloud LIST/GET metadata overhead drastically."},
        ],
        g_coding_task="Write the Delta SQL commands to roll back a corrupted `gold.revenue` table to yesterday's good version.",
        g_debugging_challenge="Explain what happens if two ADF jobs run `MERGE INTO gold.dim_cust` simultaneously without disjoint partition predicates.",
        g_scenario_question="Your table has 100,000 tiny 50 KB Parquet files and slow BI queries. Walk through your exact remediation plan.",
        g_interviews=[
            {"q": "How does Delta Lake achieve ACID on object storage like ADLS?", "a": "Immutable Parquet files paired with an ordered JSON transaction log (`_delta_log`) using atomic put-if-absent/commit protocol and optimistic concurrency control."},
            {"q": "What is Change Data Feed (CDF)?", "a": "A Delta feature emitting row-level `insert/update_preimage/update_postimage/delete` changes between versions so downstream Silver→Gold jobs only process deltas."},
        ],
        g_design_challenge="Design an incremental CDC pipeline from SQL Server → Bronze → Silver (SCD2) → Gold using Delta CDF.",
        caif_source_refs=[
            {"path": "backend/app/services/academy_service.py", "why": "Houses `delta_scd2_merge` simulator + `delta_concurrent_merge_conflict` incident."},
        ],
        references=[
            {"title": "Delta Lake Best Practices", "url": "https://docs.delta.io/latest/best-practices.html", "version": "latest", "verified": "2026-12-28"},
        ],
    ),
]

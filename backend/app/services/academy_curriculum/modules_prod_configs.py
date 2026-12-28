"""Deep Production Configuration, Runbook & Troubleshooting Lessons (Azure, ADF, Databricks, Delta, Streaming)."""

from __future__ import annotations

from .schema import build_lesson

LESSONS_PROD_CONFIGS: list[dict] = [
    # -------------------------------------------------------------------------
    # MODULE 5, LESSON 3 — AZURE NETWORKING, PRIVATE ENDPOINTS, KEY VAULT & IAC
    # -------------------------------------------------------------------------
    build_lesson(
        module_number=5, lesson_number=3,
        slug="m05-l03-azure-networking-keyvault-iac-runbook",
        title="Azure Private Endpoints, DNS Zones, Key Vault RBAC, Bicep/Terraform & 403 Runbook",
        difficulty="advanced", estimated_minutes=45,
        a_simple=(
            "In real companies, security teams disable public internet access on ADLS Gen2, Key Vault, and Azure SQL. "
            "To make ADF and Databricks keep working without opening the firewall to the whole world, you connect them over "
            "**Private Endpoints** with exact **Private DNS Zones** and passwordless **RBAC**."
        ),
        a_definition=(
            "A **Private Endpoint** assigns a private IP inside your VNet to a PaaS resource (ADLS, Key Vault, SQL). "
            "Paired **Private DNS Zones** resolve public FQDNs (e.g., `acct.dfs.core.windows.net`) to that private IP. "
            "Key Vault RBAC mode (`enableRbacAuthorization: true`) replaces legacy Access Policies with scoped IAM roles."
        ),
        a_why=(
            "80% of real 'first deployment' outages in Azure data platforms are NOT Spark bugs — they are `403 AuthorizationPermissionMismatch`, "
            "`Public network access is disabled`, or missing Private DNS resolution inside a Databricks VNet-injected subnet."
        ),
        a_analogy=(
            "Public Endpoint = delivering bank files through a public street courier. "
            "Private Endpoint + Private DNS = an internal underground hallway connecting your office directly to the vault, with badge readers (RBAC) at every door."
        ),
        a_where_used=[
            "Every bank, healthcare, and enterprise Azure landing zone",
            "VNet-injected Databricks + Managed VNet ADF deployments",
            "Automated Terraform / Bicep infra rollouts via CI/CD",
        ],
        a_prerequisites=["Module 5 Lessons 1–2 (ADLS Gen2, Key Vault, Managed Identity)."],
        b_architecture=(
            "Hub/Spoke VNet (`10.20.0.0/16`) → Subnets (`snet-dbx-public`, `snet-dbx-private`, `snet-pe`) → "
            "Private Endpoints for `dfs`, `blob`, `vault`, `sqlServer` → Linked Private DNS Zones (`privatelink.*.windows.net`) → "
            "Entra ID RBAC roles bound to Managed Identities / Service Principals."
        ),
        b_components=[
            "`privatelink.dfs.core.windows.net` (ADLS Gen2) & `privatelink.blob.core.windows.net` (Blob)",
            "`privatelink.vaultcore.azure.net` (Key Vault)",
            "`privatelink.database.windows.net` (Azure SQL)",
            "`Storage Blob Data Contributor` vs `Key Vault Secrets User`",
            "Terraform / Bicep declarative IaC state & drift control",
        ],
        b_internal_execution=(
            "1) Client calls `https://prod.dfs.core.windows.net`. 2) VNet DNS forwards to Private DNS Zone returning `10.20.5.12`. "
            "3) Traffic routes inside Azure backbone (no internet hop). 4) Azure checks Network Firewall (Private Endpoint approved) → "
            "Entra ID JWT token → RBAC role → ADLS POSIX ACL (if applicable)."
        ),
        b_data_flow="Client → Private DNS → Private Endpoint NIC (10.20.5.x) → Firewall Check → RBAC Check → ACL Check → Data Bytes.",
        b_lifecycle=[
            "1. Create spoke VNet + dedicated `snet-pe` (disable endpoint network policies if needed).",
            "2. Provision PaaS with `publicNetworkAccess: 'Disabled'`.",
            "3. Attach Private Endpoint + DNS Zone Group (auto-creates A-record).",
            "4. Assign least-privilege RBAC (`Storage Blob Data Contributor`, `Key Vault Secrets User`).",
            "5. Verify with `nslookup` (must return `10.x.x.x`) and identity smoke test.",
        ],
        b_diagram=(
            "[Databricks / ADF MI] --(1) nslookup--> [Private DNS: privatelink.dfs...]\n"
            "                                              | returns 10.20.5.12\n"
            "[Databricks / ADF MI] --(2) TLS 443--> [Private Endpoint 10.20.5.12] --> [ADLS Gen2]\n"
            "                                            (FW Approved + RBAC + ACL)"
        ),
        c_objective="Validate an enterprise Azure Private DNS + RBAC deployment configuration and catch misconfigurations before rollout (LOCAL SIMULATION).",
        c_scenario="Audit a sample Terraform/JSON deployment config for a production ADLS Gen2 + Key Vault + Azure SQL setup.",
        c_input_data="Illustrative config dictionary inside Python checking public access flags, Private DNS Zones, and exact least-privilege RBAC role names.",
        c_steps=[
            "Run the validator script to inspect each Azure resource.",
            "Spot which service is missing its required Private DNS Zone or uses an overly broad `Owner` role.",
            "Fix the config dict mentally and verify what passes.",
        ],
        c_language="python", c_lab_runner="python",
        c_starter_code="# Run validator to audit Private Endpoints, DNS zones, and RBAC",
        c_code=(
            "# LOCAL SIMULATION: Enterprise Azure Security & Networking Pre-Flight Checker\n"
            "REQUIRED_DNS = {\n"
            "    'adls_gen2': 'privatelink.dfs.core.windows.net',\n"
            "    'key_vault': 'privatelink.vaultcore.azure.net',\n"
            "    'azure_sql': 'privatelink.database.windows.net',\n"
            "}\n"
            "ALLOWED_ROLES = {\n"
            "    'adls_gen2': {'Storage Blob Data Reader', 'Storage Blob Data Contributor'},\n"
            "    'key_vault': {'Key Vault Secrets User'},\n"
            "}\n"
            "deployment = {\n"
            "    'adls_gen2': {'public_access': False, 'hns': True, 'dns_zone': 'privatelink.dfs.core.windows.net', 'rbac_role': 'Storage Blob Data Contributor'},\n"
            "    'key_vault': {'public_access': False, 'enable_rbac': True, 'dns_zone': 'privatelink.vaultcore.azure.net', 'rbac_role': 'Key Vault Secrets User'},\n"
            "    'azure_sql': {'public_access': True, 'dns_zone': '', 'rbac_role': 'Owner'},\n"
            "}\n"
            "issues = []\n"
            "for svc, cfg in deployment.items():\n"
            "    if cfg['public_access']:\n"
            "        issues.append(f'{svc}: public_access MUST be False in prod')\n"
            "    if cfg['dns_zone'] != REQUIRED_DNS[svc]:\n"
            "        issues.append(f'{svc}: missing DNS zone {REQUIRED_DNS[svc]}')\n"
            "    if svc in ALLOWED_ROLES and cfg['rbac_role'] not in ALLOWED_ROLES[svc]:\n"
            "        issues.append(f'{svc}: overly broad role {cfg[\"rbac_role\"]}')\n"
            "    if cfg['rbac_role'] == 'Owner':\n"
            "        issues.append(f'{svc}: NEVER assign Owner to a data pipeline identity')\n"
            "result = {'passed': len(issues) == 0, 'issues': issues}\n"
            "print(result)"
        ),
        c_line_by_line=[
            ("REQUIRED_DNS", "Exact official Azure Private DNS Zone FQDNs required for private IP resolution."),
            ("ALLOWED_ROLES", "Note the data-plane distinction: `Contributor` CANNOT read ADLS blobs or Key Vault secrets — you need `Storage Blob Data Contributor` and `Key Vault Secrets User`!"),
            ("public_access: False", "Prevents accidental exposure if an attacker discovers the account URL."),
        ],
        c_expected_output="`{'passed': False, 'issues': ['azure_sql: public_access MUST be False in prod', 'azure_sql: missing DNS zone privatelink.database.windows.net', 'azure_sql: NEVER assign Owner to a data pipeline identity']}`",
        c_validation="Every prod PaaS resource should use Private Endpoint, exact Private DNS Zone, and data-plane RBAC.",
        c_solution_explanation="Pre-flight IaC policy checks (like Azure Policy / Checkov / tfsec) catch security holes before `terraform apply` ever runs.",
        d_scenarios=[
            "Deploying zero-trust ADLS + Key Vault + Databricks inside a banking Azure Landing Zone.",
            "Configuring Terraform/Bicep pipelines with remote encrypted state in separate governance subscription.",
        ],
        d_prod_arch=(
            "```bicep\n"
            "resource kv 'Microsoft.KeyVault/vaults@2023-07-01' = {\n"
            "  name: 'kv-caif-prod'\n"
            "  location: location\n"
            "  properties: {\n"
            "    tenantId: tenant().tenantId\n"
            "    sku: { family: 'A', name: 'standard' }\n"
            "    enableRbacAuthorization: true\n"
            "    publicNetworkAccess: 'Disabled'\n"
            "    enableSoftDelete: true\n"
            "    enablePurgeProtection: true\n"
            "  }\n"
            "}\n"
            "```"
        ),
        d_scalability="Use Hub-and-Spoke centralized Private DNS Zones linked to every spoke VNet instead of creating duplicate DNS zones per project.",
        d_reliability="Enable Key Vault soft-delete + purge protection (`90 days`) and ADLS soft-delete (`7–14 days`) + versioning on control buckets.",
        d_security="Prefer Entra ID auth & Managed Identity everywhere; rotate any unavoidable SQL/API secrets automatically via Key Vault.",
        d_governance="Apply Azure Policy to deny creating any Storage Account without HNS or with `allowBlobPublicAccess: true`.",
        d_monitoring="Stream `StorageRead`/`StorageWrite`, `AuditEvent` (Key Vault), and NSG Flow Logs into Log Analytics.",
        d_cost="Private Endpoints cost ~$7.30/mo each + data processed (~$0.01/GB); avoid creating redundant endpoints per table/container.",
        e_failures=[
            {
                "error": "`403 AuthorizationPermissionMismatch` on ADLS Gen2",
                "symptom": "ADF/Databricks fails immediately reading `abfss://` even though the identity has `Contributor` role.",
                "root_cause": "`Contributor` is control-plane only! It does NOT grant data-plane blob read/write.",
                "investigation": "Check IAM → Role Assignments at storage account & container scope. Check POSIX ACLs if HNS is enabled.",
                "recovery": "Grant `Storage Blob Data Contributor` (or `Reader` for read-only) and wait 2–5 minutes for RBAC propagation.",
                "prevention": "Codify exact data-plane RBAC roles in Terraform/Bicep modules.",
            },
            {
                "error": "`RequestDisallowedByAzure` / `Firewall blocked` / `Client address not authorized`",
                "symptom": "Pipeline worked in Dev, broke right after enabling Private Endpoint in Prod.",
                "root_cause": "Missing Private DNS Zone link (resolves to public IP instead of `10.x.x.x`) OR Pending Private Endpoint approval.",
                "investigation": "Run `nslookup <acct>.dfs.core.windows.net` from inside the compute VNet/SHIR; check Private Endpoint `Connection state == Approved`.",
                "recovery": "Link the VNet to `privatelink.dfs.core.windows.net`, verify A-record exists, approve the PE connection.",
                "prevention": "Always include Private DNS Zone Group + post-deploy connectivity smoke test in CI/CD.",
            },
            {
                "error": "Key Vault `Forbidden (Access Policy / RBAC)`",
                "symptom": "ADF Linked Service or Databricks Secret Scope fails to fetch secret.",
                "root_cause": "Key Vault uses RBAC mode, yet team added an Access Policy (or vice versa), or missing `Key Vault Secrets User`.",
                "investigation": "Check Key Vault → Access configuration mode and identity Object ID.",
                "recovery": "Use RBAC mode consistently; assign `Key Vault Secrets User` to ADF Managed Identity / Databricks secret reader.",
                "prevention": "Standardize `enableRbacAuthorization: true` across all vaults.",
            },
        ],
        f_alternatives=[
            {"option": "Service Endpoints", "pros": "Free, no private IP needed.", "cons": "Traffic still targets public IP; cannot be reached from on-prem VPN/ExpressRoute."},
            {"option": "Private Endpoints", "pros": "True private IP inside VNet, works from on-prem over ExpressRoute/VPN, blocks exfiltration.", "cons": "Small hourly + per-GB fee; requires Private DNS discipline."},
        ],
        f_tech_selection="Use Private Endpoints for production data lakes, Key Vault, and SQL; use Service Endpoints only in low-risk sandboxes.",
        f_capacity="Size `snet-pe` at `/26` (59 usable IPs) or larger so you don't run out of private IPs as services grow.",
        f_perf_tradeoffs="Private Link adds negligible latency (<1 ms) when DNS resolves inside the same region.",
        f_adr_note="Keep control-plane and data-plane IAM cleanly separated — never grant `Owner` or `Contributor` when a data-plane role suffices.",
        g_mcqs=[
            {"question": "Why does an ADF Managed Identity with Azure `Contributor` role STILL get `403 AuthorizationPermissionMismatch` reading ADLS Gen2?", "options": ["HNS is disabled", "`Contributor` only grants control-plane management; reading/writing files requires `Storage Blob Data Reader/Contributor`", "Key Vault is offline", "Private DNS is wrong"], "answer_index": 1, "explanation": "Azure separates control-plane (`Contributor`) from data-plane (`Storage Blob Data Contributor`)."},
            {"question": "Which Private DNS Zone is required for ADLS Gen2 (`abfss://` / `dfs.core.windows.net`)?", "options": ["privatelink.blob.core.windows.net only", "privatelink.dfs.core.windows.net", "privatelink.vaultcore.azure.net", "privatelink.database.windows.net"], "answer_index": 1, "explanation": "ADLS Gen2 Hierarchical Namespace uses the `dfs` endpoint, requiring `privatelink.dfs.core.windows.net` (and `blob` if Blob API tools are used)."},
        ],
        g_coding_task="Write a Bicep or Terraform block defining an ADLS Gen2 account (`isHnsEnabled: true`, `publicNetworkAccess: 'Disabled'`) + Private Endpoint + DNS Zone Group.",
        g_debugging_challenge="From a VNet-injected Databricks driver, `nslookup acct.dfs.core.windows.net` returns a public IP (`20.x.x.x`) instead of `10.x.x.x`. Walk through the exact 3 things to inspect.",
        g_scenario_question="Your security team asks why `allowSharedKeyAccess: false` is recommended on prod ADLS Gen2. Explain what breaks if legacy apps still use access keys.",
        g_interviews=[
            {"q": "Service Endpoint vs Private Endpoint — when do you choose each?", "a": "Private Endpoint gives a private IP inside your VNet and works over ExpressRoute/VPN from on-prem; Service Endpoint only restricts firewall routes to a public IP and fails for on-prem connectivity."},
            {"q": "Exact step-by-step fix for ADLS Gen2 `403 AuthorizationPermissionMismatch`?", "a": "1) Identify caller's exact Entra Object ID/MI. 2) Verify data-plane role (`Storage Blob Data Contributor/Reader`). 3) Check container/folder POSIX ACLs including `Execute` bit on parent folders. 4) Check firewall/Private Endpoint state. 5) Wait 2–5 min for IAM cache refresh."},
        ],
        g_design_challenge="Design a multi-environment (Dev/QA/Prod) Azure network + Key Vault + ADLS RBAC architecture using Terraform modules.",
        caif_source_refs=[
            {"path": "backend/app/config.py", "why": "Shows CAIF's own secret separation & local-only encryption principles."},
        ],
        references=[
            {"title": "Azure Private Endpoint DNS Configuration", "url": "https://learn.microsoft.com/azure/private-link/private-endpoint-dns", "version": "current", "verified": "2026-12-28"},
            {"title": "ADLS Gen2 Access Control Model", "url": "https://learn.microsoft.com/azure/storage/blobs/data-lake-storage-access-control-model", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    # -------------------------------------------------------------------------
    # MODULE 6, LESSON 2 — ADF EXACT JSON CONFIGS, SHIR HA, MANAGED VNET & CI/CD
    # -------------------------------------------------------------------------
    build_lesson(
        module_number=6, lesson_number=2,
        slug="m06-l02-adf-config-json-ir-security",
        title="ADF Exact Configurations: Linked Services JSON, Copy Tuning, SHIR HA, Managed VNet & CI/CD",
        difficulty="advanced", estimated_minutes=50,
        a_simple=(
            "Knowing *what* a Linked Service or Self-Hosted Integration Runtime is isn't enough for a real interview or production job. "
            "Here you learn the **exact JSON configurations**, **Copy Activity tuning knobs (`DIU`, `parallelCopies`, `DynamicRange`)**, "
            "**2-node SHIR firewall setup**, and **Git → ARM/Bicep CI/CD parameter overrides** used by real Azure Data Engineers."
        ),
        a_definition=(
            "Production ADF relies on: (1) **Key Vault-backed Linked Services** with `AzureKeyVaultSecret` references & Managed Identity auth, "
            "(2) **Parameterized Datasets** (`@dataset().schemaName`), (3) **Copy Activity partitioning & fault tolerance**, "
            "(4) **Multi-node Self-Hosted IR (SHIR)** over outbound HTTPS 443, and (5) **`arm-template-parameters-definition.json`** for Dev→QA→Prod promotion."
        ),
        a_why=(
            "A single misconfigured Linked Service JSON leaks passwords in Git or breaks deployment across environments. "
            "A default Copy Activity without `DynamicRange` partitioning turns a 200M-row table load from 8 minutes into 6 hours!"
        ),
        a_analogy=(
            "Think of ADF JSON as the flight checklist of an airline: every fuel valve (`DIU`), backup engine (2-node SHIR), "
            "and airport code override (`arm-template-parameters-definition.json`) must be configured explicitly before takeoff."
        ),
        a_where_used=[
            "Parameterizing SQL Server, ADLS Gen2, and REST Linked Services across Dev/UAT/Prod",
            "Loading 500M-row OLTP tables via `DynamicRange` parallel partitions",
            "Deploying ADF safely using Azure DevOps or GitHub Actions",
        ],
        a_prerequisites=["Module 6 Lesson 1 (ADF core architecture).", "Module 5 Lesson 3 (Key Vault & Private Endpoints)."],
        b_architecture=(
            "Git (`main` branch, feature branches) → `adf_publish` / `@microsoft/azure-data-factory-utilities` build → "
            "Override `baseUrl`, `kvBaseUrl`, `irName`, `triggerState` via `parameter-template.json` → "
            "Deploy to QA/Prod ADF (Managed VNet IR or 2-node SHIR HA cluster)."
        ),
        b_components=[
            "Linked Service JSON (`AzureKeyVaultSecret` + `type: 'ManagedIdentity'`)",
            "Parameterized Dataset JSON (`parameters.container`, `parameters.folderPath`, `parameters.tableName`)",
            "Copy Activity: `dataIntegrationUnits`, `parallelCopies`, `partitionOption: 'DynamicRange'`, `faultTolerance`",
            "SHIR HA: 2–4 Windows VMs, outbound TCP `443`, disabled IE ESC, Java 11/17 for Parquet staging",
            "Global Parameters + `arm-template-parameters-definition.json`",
        ],
        b_internal_execution=(
            "For `DynamicRange` Copy from SQL Server, ADF queries `MIN(partitionCol)` and `MAX(partitionCol)`, splits the integer/date range "
            "into `N` slices (matching `parallelCopies`), opens `N` parallel JDBC/TDS readers inside SHIR/Azure IR, stages Parquet blocks, "
            "and writes multiple part files directly into ADLS Gen2 Bronze."
        ),
        b_data_flow="Control Params → Parameterized Linked Service/Dataset → Parallel Partitioned Copy (DIU/SHIR) → ADLS Parquet → Audit Log.",
        b_lifecycle=[
            "1. Create Linked Services using Managed Identity or Key Vault secret refs (zero plaintext secrets!).",
            "2. Parameterize every Dataset & server FQDN so ARM export exposes them automatically.",
            "3. Tune Copy Activity: start `DIU=4–8`, `parallelCopies=4–8`, benchmark MB/s!",
            "4. Install 2 SHIR nodes in different availability zones + enable auto-update.",
            "5. Configure CI/CD: validate → export ARM → stop triggers → deploy ARM → restart triggers.",
        ],
        b_diagram=(
            "[Git main] --> [NPM adf-utilities validate/export]\n"
            "                      |\n"
            "          [Override Dev -> Prod params]\n"
            "                      |\n"
            "[Stop Prod Triggers] -> [ARM/Bicep Deploy] -> [Start Triggers]\n"
            "                                                  |\n"
            "                     [2-Node SHIR HA (TCP 443)] <-+"
        ),
        c_objective="Generate and validate production-grade ADF Linked Service & Copy Activity JSON configurations (zero hardcoded secrets, bounded parallelism).",
        c_scenario="Build a safe SQL Server → ADLS Gen2 Copy pipeline config using Key Vault secret reference + `DynamicRange` partitioning.",
        c_input_data="Production config dict modeled directly on Microsoft ADF ARM schema.",
        c_steps=[
            "Run the validator script to inspect the Linked Service, Dataset, and Copy Activity JSON.",
            "Verify secret references use `AzureKeyVaultSecret` (never `SecureString` plaintext!).",
            "Verify `retry >= 3`, `enableSkipIncompatibleRow`, and `DynamicRange` partition settings.",
        ],
        c_language="python", c_lab_runner="python",
        c_starter_code="import json\n# Run validator on ADF production JSON config",
        c_code=(
            "import json\n"
            "linked_service_sql = {\n"
            "    'name': 'ls_sql_erp_prod',\n"
            "    'properties': {\n"
            "        'type': 'SqlServer',\n"
            "        'connectVia': {'referenceName': 'shir-corp-ha', 'type': 'IntegrationRuntimeReference'},\n"
            "        'typeProperties': {\n"
            "            'connectionString': 'Integrated Security=False;Data Source=@{linkedService().server};Initial Catalog=@{linkedService().db};User ID=adf_reader',\n"
            "            'password': {\n"
            "                'type': 'AzureKeyVaultSecret',\n"
            "                'store': {'referenceName': 'ls_kv_prod', 'type': 'LinkedServiceReference'},\n"
            "                'secretName': 'erp-sql-readonly-pwd',\n"
            "            },\n"
            "        },\n"
            "    },\n"
            "}\n"
            "copy_policy = {'timeout': '0.02:00:00', 'retry': 3, 'retryIntervalInSeconds': 30}\n"
            "copy_props = {\n"
            "    'dataIntegrationUnits': 8,\n"
            "    'parallelCopies': 4,\n"
            "    'source': {'partitionOption': 'DynamicRange', 'partitionSettings': {'partitionColumnName': 'order_id'}},\n"
            "    'enableSkipIncompatibleRow': False,\n"
            "}\n"
            "assert linked_service_sql['properties']['typeProperties']['password']['type'] == 'AzureKeyVaultSecret'\n"
            "assert copy_policy['retry'] >= 3 and copy_props['parallelCopies'] <= 8\n"
            "result = {'ok': True, 'linked_service': linked_service_sql['name'], 'ir': linked_service_sql['properties']['connectVia']['referenceName'], 'policy': copy_policy, 'copy_props': copy_props}\n"
            "print(json.dumps(result, indent=2))"
        ),
        c_line_by_line=[
            ("connectVia: shir-corp-ha", "Routes traffic explicitly through the 2-node Self-Hosted Integration Runtime HA pair."),
            ("type: AzureKeyVaultSecret", "Resolves password dynamically from Key Vault at runtime — never stored in Git or ARM templates!"),
            ("partitionOption: DynamicRange", "Splits large table reads into parallel slices across `order_id` instead of 1 slow single-threaded query."),
            ("timeout: 0.02:00:00 / retry: 3", "Replaces ADF's dangerous default 12-hour timeout (`0.12:00:00`) with a realistic 2-hour cap + 3 retries."),
        ],
        c_expected_output="Valid JSON confirming `ok: true`, `ir: shir-corp-ha`, `retry: 3`, `parallelCopies: 4`.",
        c_validation="Confirm zero plaintext credentials and `timeout <= 2h`.",
        c_solution_explanation="Using Key Vault references, HA SHIR, bounded `parallelCopies`, and explicit `timeout`/`retry` prevents 90% of enterprise ADF incidents.",
        d_scenarios=[
            "CI/CD promotion of 40 metadata-driven pipelines from `adf-dev` → `adf-qa` → `adf-prod` via Azure DevOps.",
            "On-prem Oracle / SQL Server HA ingestion through corporate firewall over TCP `443` only.",
        ],
        d_prod_arch=(
            "```json\n"
            "// arm-template-parameters-definition.json (expose Global Params & Trigger state)\n"
            "{\n"
            "  \"Microsoft.DataFactory/factories/globalParameters\": { \"*\": { \"properties\": { \"*\": { \"value\": \"=\" } } } },\n"
            "  \"Microsoft.DataFactory/factories/pipelines\": { \"properties\": { \"activities\": [{ \"typeProperties\": { \"url\": \"-\" } }] } }\n"
            "}\n"
            "```"
        ),
        d_scalability="For SHIR sizing, monitor `Queue Length` and `Memory Utilization`. Scale UP (CPU/RAM) or OUT (up to 4 nodes max per SHIR).",
        d_reliability="NEVER deploy directly into Prod UI — disable manual Prod edits via Azure Policy/RBAC (`Data Factory Contributor` only on Dev + CI/CD SP on Prod).",
        d_security="Disable public network on ADF (`publicNetworkAccess: Disabled`), use Managed VNet IR for cloud sources + Private Endpoints.",
        d_governance="Require Git PR reviews on `main` branch + automated JSON validation using `@microsoft/azure-data-factory-utilities`.",
        d_monitoring="Configure Diagnostic Settings sending `PipelineRuns`, `ActivityRuns`, and `TriggerRuns` to Log Analytics (ADF portal retains only 45 days!).",
        d_cost="Set `dataIntegrationUnits` explicitly (auto can pick 16–32 DIUs unnecessarily on tiny tables!). Turn off unused Managed VNet IR TTLs.",
        e_failures=[
            {
                "error": "`UserErrorFailedToConnectToSource` / SHIR timeout on TCP 1433",
                "symptom": "Copy Activity fails connecting to on-prem SQL Server after 30s.",
                "root_cause": "Firewall blocks outbound port `1433` from SHIR VM to DB, or TLS 1.2 disabled, or expired cert.",
                "investigation": "Run `Test-NetConnection -ComputerName <sql> -Port 1433` directly on EACH SHIR node (not just node 1!).",
                "recovery": "Open firewall port `1433` (and verify DNS suffix) on all SHIR nodes; verify TLS 1.2 registry settings.",
                "prevention": "Maintain a connectivity smoke-test pipeline running hourly across all Linked Services.",
            },
            {
                "error": "SHIR Parquet staging fails with `JavaNotFoundException`",
                "symptom": "CSV Copy works on SHIR, Parquet Copy crashes immediately.",
                "root_cause": "SHIR requires 64-bit Java JRE (`jre8`/`jre17` + VC++ redistributable) installed on the Windows VM for Parquet encoding!",
                "investigation": "Check Java path (`where java`) and SHIR node logs in Windows Event Viewer.",
                "recovery": "Install 64-bit Temurin/OpenJDK + VC++ runtime on ALL SHIR nodes and restart Integration Runtime service.",
                "prevention": "Build SHIR VMs using a golden Packer/Ansible script rather than manual clicks.",
            },
            {
                "error": "CI/CD deployment fails: `Cannot update active trigger`",
                "symptom": "Prod ARM deployment throws trigger conflict error mid-release.",
                "root_cause": "Triggers must be stopped before modifying pipeline/trigger definitions and restarted afterward.",
                "investigation": "Check CI/CD pipeline logs for `PrePostDeploymentScript.ps1` step.",
                "recovery": "Run official Microsoft `PrePostDeploymentScript.ps1 -predeployment $true`, deploy ARM, then `-predeployment $false`.",
                "prevention": "Always wrap ADF ARM releases with pre/post trigger scripts.",
            },
        ],
        f_alternatives=[
            {"option": "Linked SHIR (shared across Dev/QA/Prod)", "pros": "Fewer VMs to maintain.", "cons": "Dev heavy loads can starve Prod SHIR queues!"},
            {"option": "Dedicated Prod SHIR HA (2+ nodes)", "pros": "Full blast-radius isolation for critical SLAs.", "cons": "Slightly higher VM cost."},
        ],
        f_tech_selection="Always isolate Prod SHIR from Dev/QA test loads; cap `concurrent jobs` per SHIR node based on CPU cores.",
        f_capacity="Rule of thumb: 1 SHIR node with 8 vCPU / 32 GB RAM safely runs ~10–16 medium concurrent Copy jobs.",
        f_perf_tradeoffs="Raising `parallelCopies` above 8 on a small OLTP SQL DB causes lock escalation and hurts the live app — tune with DBAs!",
        f_adr_note="Log Analytics export is mandatory because ADF's built-in monitoring history vanishes after 45 days.",
        g_mcqs=[
            {"question": "Why does Parquet Copy fail on a fresh Windows Self-Hosted IR VM even when CSV Copy succeeds?", "options": ["SHIR doesn't support Parquet", "Parquet serialization on SHIR requires 64-bit Java (JRE) installed on the node", "Parquet needs Spark", "Key Vault blocks Parquet"], "answer_index": 1, "explanation": "ADF SHIR invokes a local JVM to read/write Parquet/ORC files; without 64-bit JRE, Parquet jobs fail."},
            {"question": "What happens in CI/CD if you deploy an updated ADF ARM template while triggers are still running?", "options": ["Nothing, triggers hot-reload", "ARM deployment fails with an active trigger modification error", "Triggers auto-delete", "Old pipelines stay forever"], "answer_index": 1, "explanation": "Triggers must be stopped before ARM deployment (`PrePostDeploymentScript.ps1 -predeployment $true`) and restarted afterward."},
        ],
        g_coding_task="Write the complete `PrePostDeploymentScript.ps1` release sequence for an Azure DevOps / GitHub Actions ADF deployment job.",
        g_debugging_challenge="A Copy Activity runs fine for 40 minutes, then fails on Node 2 of a 2-node SHIR with `Connection refused`. Explain why intermittent node-only failure happens.",
        g_scenario_question="Your DBA complains ADF `DynamicRange` with `parallelCopies=32` spiked OLTP CPU to 100%. Walk through your exact mitigation steps.",
        g_interviews=[
            {"q": "How do you avoid committing passwords inside ADF Linked Services?", "a": "Use Managed Identity where supported; otherwise store secrets in Azure Key Vault and reference `type: AzureKeyVaultSecret` in the Linked Service JSON."},
            {"q": "How long does ADF keep native Monitor logs, and how do you keep 1 year of history?", "a": "45 days natively. Configure Diagnostic Settings to stream `PipelineRuns`/`ActivityRuns`/`TriggerRuns` to Log Analytics or ADLS Gen2."},
        ],
        g_design_challenge="Design an end-to-end GitHub Actions CI/CD pipeline promoting ADF from Dev → QA → Prod with zero manual Prod edits.",
        caif_source_refs=[
            {"path": "backend/app/config.py", "why": "Illustrates environment-driven configuration overrides without hardcoded secrets."},
        ],
        references=[
            {"title": "ADF CI/CD Best Practices", "url": "https://learn.microsoft.com/azure/data-factory/continuous-integration-delivery", "version": "current", "verified": "2026-12-28"},
            {"title": "Copy Activity Performance Tuning", "url": "https://learn.microsoft.com/azure/data-factory/copy-activity-performance", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    # -------------------------------------------------------------------------
    # MODULE 6, LESSON 3 — ADF PRODUCTION RUNBOOKS, BACKFILLS & ERROR BRANCHING
    # -------------------------------------------------------------------------
    build_lesson(
        module_number=6, lesson_number=3,
        slug="m06-l03-adf-production-runbook-backfills",
        title="ADF Production Runbooks: Tumbling Window Backfills, Error Branching, Limits & 2 AM Recovery",
        difficulty="advanced", estimated_minutes=45,
        a_simple=(
            "When an ADF pipeline fails at 2 AM, senior engineers don't click 'Rerun' blindly! They follow a **runbook**: "
            "stop overlapping retries, inspect the exact failed activity error code, confirm whether partial data landed, "
            "fix the root cause, **backfill exact missed slices idempotently**, and write a blameless **postmortem**."
        ),
        a_definition=(
            "Key ADF production mechanics: **Tumbling Window Trigger** (`maxConcurrency`, self-dependency `offset: '-01:00:00'`), "
            "**Error Branching** (`Upon Failure` → Log error JSON + Logic App/Teams alert), **Hard Service Limits** "
            "(`Lookup`: 5,000 rows / 4 MB; `ForEach`: 100,000 items / `batchCount` max 50; `If Condition`: no nesting!), "
            "and **idempotent slice backfills**."
        ),
        a_why=(
            "Blindly re-running a non-idempotent pipeline creates duplicate rows in Silver/Gold. "
            "Hitting `If Condition` / `Lookup` / `ForEach` limits silently breaks month-end close when table counts cross 5,000!"
        ),
        a_analogy=(
            "A Tumbling Window trigger is like numbered hourly train tickets (`00:00`, `01:00`, `02:00`). "
            "If the `01:00` train breaks down, the `02:00` train waits safely behind it — once fixed, each ticket runs ONCE in exact order."
        ),
        a_where_used=[
            "Multi-day historical backfills using Tumbling Window triggers",
            "Standard enterprise error-handling wrapper pipeline (`ExecutePipeline` + `Upon Failure`)",
            "On-call incident response & SLA recovery runbooks",
        ],
        a_prerequisites=["Module 6 Lessons 1–2."],
        b_architecture=(
            "Tumbling Window Trigger (`@trigger().outputs.windowStartTime` / `windowEndTime`) → "
            "Main Pipeline (`Copy`/`Notebook`) → `Upon Success` (Audit `SUCCEEDED` + Advance Watermark) / "
            "`Upon Failure` (Audit `FAILED` + `@activity('Copy').error.message` + Web Activity → Logic App/Teams/PagerDuty)."
        ),
        b_components=[
            "Tumbling Window Trigger (`frequency`, `interval`, `maxConcurrency: 1`, `dependsOn` self-ref)",
            "`@trigger().outputs.windowStartTime` & `windowEndTime` system variables",
            "Error branch: `Upon Failure` + `Upon Skip` gotcha (`AND` vs `OR` semantics!)",
            "Azure SQL `etl_audit_log` + Logic App HTTP alert payload",
            "Blameless postmortem checklist (Timeline, Root Cause, Impact, Action Items)",
        ],
        b_internal_execution=(
            "CRITICAL ADF GOTCHA: When Activity C has **both** `Upon Success` from A and `Upon Failure` from B, ADF evaluates **AND** logic — "
            "so if A succeeds and B doesn't run, C gets skipped forever! The real pattern is placing error logging on **individual failure paths** "
            "or using an outer wrapper pipeline calling `Execute Pipeline` → `Upon Failure` → Alert."
        ),
        b_data_flow="Trigger Slice [t0, t1) → Execute Pipeline → (Success → Log OK | Failure → Capture Error JSON → Alert → Pause Dependent Slices).",
        b_lifecycle=[
            "1. Detect: Alert fires within 2 min via `Upon Failure` webhook or Azure Monitor.",
            "2. Triage: Check Activity Error Code (`UserError*` vs `SystemError*`), partial sink write, SHIR queue.",
            "3. Contain: Pause downstream consumers if bad/partial data landed.",
            "4. Remediate & Backfill: Fix root cause; rerun exact failed window `[windowStart, windowEnd)` idempotently.",
            "5. Reconcile & Postmortem: Verify `source_count == sink_count` + document prevention task.",
        ],
        b_diagram=(
            "[Tumbling Window 01:00..02:00] (self-dep: wait for 00:00..01:00)\n"
            "          |\n"
            "   [Master Pipeline]\n"
            "     |-- Upon Success --> [Reconcile] --> [Log OK + Update Watermark]\n"
            "     |-- Upon Failure --> [Log Error JSON] --> [Logic App Alert]\n"
            "                               (2 AM Runbook -> Safe Slice Backfill)"
        ),
        c_objective="Simulate ADF Tumbling Window slice backfilling and catch failed slice ordering & duplicate prevention (LOCAL SIMULATION).",
        c_scenario="Hourly window `02:00–03:00` failed due to a transient SQL deadlock. Verify which windows must pause/rerun so zero gaps or duplicates occur.",
        c_input_data="6 hourly slices `[00:00..06:00]` with slice `02:00` marked `FAILED`.",
        c_steps=["Run the backfill planner script.", "Observe how `maxConcurrency=1` + self-dependency blocks `03:00..05:00` until `02:00` succeeds.", "Confirm idempotent `DELETE/MERGE` window keys."],
        c_language="python", c_lab_runner="python",
        c_starter_code="# Simulate ADF Tumbling Window self-dependency & safe backfill",
        c_code=(
            "# LOCAL SIMULATION: ADF Tumbling Window Slice Backfill Planner\n"
            "slices = [\n"
            "    {'window': '00:00-01:00', 'status': 'SUCCEEDED'},\n"
            "    {'window': '01:00-02:00', 'status': 'SUCCEEDED'},\n"
            "    {'window': '02:00-03:00', 'status': 'FAILED', 'error': 'UserErrorCopyActivityFailure: SQL deadlock 1205'},\n"
            "    {'window': '03:00-04:00', 'status': 'WAITING_ON_DEP'},\n"
            "    {'window': '04:00-05:00', 'status': 'WAITING_ON_DEP'},\n"
            "]\n"
            "# Backfill plan: rerun strictly from first FAILED slice forward, idempotent partition overwrite/MERGE\n"
            "rerun_order = []\n"
            "hit_failed = False\n"
            "for s in slices:\n"
            "    if s['status'] != 'SUCCEEDED':\n"
            "        hit_failed = True\n"
            "    if hit_failed:\n"
            "        rerun_order.append({'window': s['window'], 'mode': 'idempotent_window_merge'})\n"
            "result = {'blocked_downstream': len(rerun_order) - 1, 'rerun_order': rerun_order}\n"
            "print(result)"
        ),
        c_line_by_line=[
            ("WAITING_ON_DEP", "Self-dependency (`offset: '-01:00:00'`) stops `03:00` and `04:00` from leapfrogging failed `02:00`."),
            ("rerun_order", "Replays `02:00` → `03:00` → `04:00` strictly in chronological order."),
            ("idempotent_window_merge", "Uses Delta `replaceWhere` or `MERGE` on window key so retries never duplicate rows."),
        ],
        c_expected_output="`{'blocked_downstream': 2, 'rerun_order': [{'window': '02:00-03:00', ...}, {'window': '03:00-04:00', ...}, {'window': '04:00-05:00', ...}]}`",
        c_validation="Ensure `00:00` and `01:00` are NOT unnecessarily re-executed!",
        c_solution_explanation="Slice-based idempotent recovery saves hours during outages and eliminates duplicate data incidents.",
        d_scenarios=[
            "2 AM on-call runbook for missed SLA on executive finance dashboard.",
            "30-day historical backfill of 720 hourly slices with controlled `maxConcurrency: 4`.",
        ],
        d_prod_arch="Master wrapper pipeline calling child pipelines; central SQL `etl_audit_log` + Azure Monitor Action Group (Email/Teams/PagerDuty).",
        d_scalability="Remember ADF limits: `Lookup` 5,000 rows/4 MB, `ForEach` 100,000 items (batchCount ≤ 50), max 40–120 concurrent activities per pipeline depending on IR.",
        d_reliability="Never rely on `Pipeline status == Failed` alone — add a **freshness SLO monitor** catching silent 'never triggered' outages!",
        d_security="Sanitize webhook alert payloads — never send raw customer PII or DB connection strings into Teams/Slack channels!",
        d_governance="Maintain a **runbook link** (`runbook_url`) and **owner team** column inside `etl_control_tables` for every feed.",
        d_monitoring="Track `trigger_lag_sec`, `activity_duration_p95`, `rows_read`, `rows_written`, and `dead_letter_rows`.",
        d_cost="Set pipeline `retry` thoughtfully (max 3 with 30–60s backoff) so broken SQL queries don't burn DIUs retrying syntax errors.",
        e_failures=[
            {
                "error": "Pipeline reported `Succeeded` even though Activity B failed!",
                "symptom": "No alert fired, yet Silver table is stale.",
                "root_cause": "Attached a downstream logging/cleanup activity via `Upon Failure` — ADF marks the whole pipeline `Succeeded` if the failure branch succeeds!",
                "investigation": "Inspect ActivityRun statuses inside Monitor (not just top-level PipelineRun status!).",
                "recovery": "End the failure branch with an explicit `Fail` activity (`errorCode: 'PIPELINE_FAILED'`) after sending the alert!",
                "prevention": "Unit-test failure paths with a forced invalid query in Dev before Go-Live.",
            },
            {
                "error": "`ActivityTimedOut` after 12 hours",
                "symptom": "One hung pipeline consumed SHIR slot all night and blocked morning jobs.",
                "root_cause": "Left default `0.12:00:00` (12h) timeout on Copy/StoredProc/Notebook activity.",
                "investigation": "Check Activity `policy.timeout` and source DB blocking locks (`sp_who2` / DMVs).",
                "recovery": "Cancel hung run, kill orphan DB session, tighten timeout to `p99 * 3` (e.g. `0.01:30:00`).",
                "prevention": "Enforce CI linter rejecting any ADF activity timeout > 2 hours without ADR justification.",
            },
        ],
        f_alternatives=[
            {"option": "Schedule Trigger + Watermark Table", "pros": "Simple for ad-hoc daily feeds.", "cons": "Harder deterministic slice backfills."},
            {"option": "Tumbling Window Trigger", "pros": "Built-in contiguous slices, self-dependency, retry per slice, clean backfill.", "cons": "Slightly stricter config; max 50 concurrent runs."},
        ],
        f_tech_selection="Use Tumbling Window for time-sliced idempotent incremental feeds; use Storage Event for event-driven file arrivals.",
        f_capacity="During backfills, throttle `maxConcurrency` so historical replay doesn't starve today's live SLA run.",
        f_perf_tradeoffs="Running a 30-day backfill sequentially takes 30x longer; batching with `maxConcurrency=4` finishes 4x faster if sink supports disjoint partitions.",
        f_adr_note="Every Tier-1 pipeline needs a 1-page **Runbook** + **Blameless Postmortem** template linked directly in its alert message.",
        g_mcqs=[
            {"question": "You add an `Upon Failure` Web Activity (Teams alert) to a failing Copy Activity. What status does ADF report for the overall pipeline if the alert succeeds?", "options": ["Failed", "Succeeded (FALSE GREEN! — unless you terminate with a `Fail` activity)", "Cancelled", "TimedOut"], "answer_index": 1, "explanation": "A handled failure branch that completes cleanly causes ADF to report the pipeline as `Succeeded` unless followed by an explicit `Fail` activity!"},
            {"question": "Which ADF trigger supports built-in self-dependency (`offset: '-01:00:00'`) and deterministic slice backfills?", "options": ["Schedule Trigger", "Tumbling Window Trigger", "Manual Trigger", "Cron Trigger"], "answer_index": 1, "explanation": "Tumbling Window triggers create contiguous time windows with self-dependency and independent slice retries."},
        ],
        g_coding_task="Write the JSON snippet adding an explicit `Fail` activity right after your `Upon Failure` Teams webhook alert.",
        g_debugging_challenge="A pipeline didn't run all morning, yet ZERO failure alerts fired. Explain why and how to catch silent non-runs.",
        g_scenario_question="Walk through a 2 AM blameless postmortem for a 3-hour outage caused by an ADF `Lookup` hitting 5,000 rows.",
        g_interviews=[
            {"q": "What is the famous ADF 'False Green' bug with `Upon Failure` error handling?", "a": "If the `Upon Failure` branch (alert/log) succeeds without ending in a `Fail` activity, ADF marks the entire pipeline `Succeeded` — hiding failures from SLA monitors!"},
            {"q": "How do you safely backfill 30 days of data in ADF?", "a": "Use Tumbling Window slices (or parameterized start/end range), confirm target writes are idempotent (`replaceWhere` / `MERGE`), pause live conflicting runs, throttle `maxConcurrency`, then run row-count reconciliation."},
        ],
        g_design_challenge="Author a reusable 1-page ADF Runbook template covering detection, triage, containment, backfill, reconciliation, and postmortem.",
        caif_source_refs=[
            {"path": "backend/app/services/scheduler.py", "why": "Implements persistent retries, error capture, and restart recovery inside CAIF."},
        ],
        references=[
            {"title": "Tumbling Window Trigger Dependencies", "url": "https://learn.microsoft.com/azure/data-factory/tumbling-window-trigger-dependency", "version": "current", "verified": "2026-12-28"},
            {"title": "ADF Service Limits", "url": "https://learn.microsoft.com/azure/azure-resource-manager/management/azure-subscription-service-limits#azure-data-factory-limits", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    # -------------------------------------------------------------------------
    # MODULE 7, LESSON 2 — DATABRICKS CLUSTER POLICIES, AUTO LOADER, SECRETS & DABS
    # -------------------------------------------------------------------------
    build_lesson(
        module_number=7, lesson_number=2,
        slug="m07-l02-databricks-clusters-policies-autoloader",
        title="Databricks Cluster Policies, Photon, Auto Loader (`cloudFiles`), Secret Scopes & DABs YAML",
        difficulty="advanced", estimated_minutes=50,
        a_simple=(
            "In production Databricks, you don't let developers pick any giant VM cluster they want or write fragile `spark.read.json()` loops! "
            "You lock guardrails with **Cluster Policies**, ingest landing files incrementally with **Auto Loader (`cloudFiles`)**, "
            "read secrets safely from **Key Vault Secret Scopes**, and deploy everything repeatably using **Databricks Asset Bundles (`databricks.yml`)**."
        ),
        a_definition=(
            "**Cluster Policies** enforce JSON rules (max workers, auto-terminate, allowed node types, `data_security_mode: USER_ISOLATION`). "
            "**Auto Loader (`spark.readStream.format('cloudFiles')`)** tracks ingested files in RocksDB checkpoint state, handles schema inference/evolution, "
            "and captures bad columns in `_rescued_data`. **DABs (`databricks.yml`)** deploy jobs/clusters/pipelines as versioned YAML."
        ),
        a_why=(
            "Without Cluster Policies, one forgotten 16-node GPU cluster burns $5,000 over a weekend. "
            "Without Auto Loader, listing 10 million files in ADLS Bronze on every run takes hours and silently drops unexpected new columns!"
        ),
        a_analogy=(
            "Cluster Policy = speed limiter & budget card on a company car. "
            "Auto Loader = a smart conveyor belt remembering every box it already scanned, setting weird-shaped boxes neatly into `_rescued_data` instead of crashing the factory."
        ),
        a_where_used=[
            "Incremental JSON/CSV/Parquet ingestion from ADLS landing zones into Bronze Delta",
            "Platform team governance controlling DBU spend across 50 engineers",
            "CI/CD promotion via `databricks bundle validate` & `databricks bundle deploy -t prod`",
        ],
        a_prerequisites=["Module 7 Lesson 1 (Databricks Workspace & Unity Catalog).", "Module 8 (PySpark Internals)."],
        b_architecture=(
            "ADLS Landing (`abfss://raw@acct...`) → Auto Loader (`cloudFiles` + RocksDB checkpoint + `_schema` + `_rescued_data`) → "
            "`trigger(availableNow=True)` batch-cost streaming → Unity Catalog `prod.bronze.events` on policy-locked **Job Compute** (deployed by DABs)."
        ),
        b_components=[
            "Cluster Policy JSON (`autotermination_minutes`, `autoscale.max_workers`, `spark_conf`, `azure_attributes.availability`)",
            "`spark.sql.shuffle.partitions` (`auto` with AQE) & `spark.sql.adaptive.enabled = true`",
            "Instance Pools (cut startup 4 min → 30s) & Photon runtime (`runtime_engine: PHOTON`)",
            "Auto Loader: `cloudFiles.format`, `cloudFiles.schemaLocation`, `cloudFiles.schemaEvolutionMode`, `cloudFiles.rescuedDataColumn`",
            "Key Vault Secret Scope (`dbutils.secrets.get(scope='kv-prod', key='api-key')`) + `databricks.yml` DABs",
        ],
        b_internal_execution=(
            "With `trigger(availableNow=True)`, Auto Loader runs like a cost-efficient scheduled batch job YET keeps all streaming benefits: "
            "exactly-once file tracking via checkpoint RocksDB, incremental discovery (File Notification / Directory Listing), "
            "`maxFilesPerTrigger` backpressure, and zero idle cluster cost once caught up!"
        ),
        b_data_flow="Landing Files → Auto Loader State Check → Infer/Evolve Schema + Rescue Bad Fields → Atomic Delta Write → Checkpoint Update → Terminate.",
        b_lifecycle=[
            "1. Define Cluster Policy JSON for `dev-small`, `job-standard`, and `job-heavy`.",
            "2. Create Key Vault-backed Secret Scope.",
            "3. Write Auto Loader ingestion with explicit `schemaLocation`, `checkpointLocation`, and `_rescued_data`.",
            "4. Package job + cluster spec inside `databricks.yml` (DABs).",
            "5. Deploy via GitHub Actions: `validate` → `deploy -t staging` → `deploy -t prod`.",
        ],
        b_diagram=(
            "[ADLS Landing] --> [Auto Loader (cloudFiles)]\n"
            "                      |-- schemaLocation (evolves safely)\n"
            "                      |-- rescuedDataColumn (_rescued_data)\n"
            "                      |-- checkpoint (RocksDB state)\n"
            "                      v  trigger(availableNow=True)\n"
            "            [UC Table: prod.bronze.events]\n"
            "            (Job Compute + Cluster Policy + Photon)"
        ),
        c_objective="Validate a real Databricks Cluster Policy JSON + Auto Loader (`cloudFiles`) options dict catching cost and schema-drift risks (LOCAL SIMULATION).",
        c_scenario="Review a team's proposed Cluster Policy and Auto Loader pipeline before approving Prod rollout.",
        c_input_data="Illustrative Databricks Cluster Policy & `cloudFiles` options in Python.",
        c_steps=["Run the validator.", "Check `autotermination_minutes`, `max_workers`, `spark.sql.shuffle.partitions`, and `rescuedDataColumn`.", "Verify `databricks.yml` structure shown in Enterprise section."],
        c_language="python", c_lab_runner="python",
        c_starter_code="# Validate Databricks Cluster Policy & Auto Loader cloudFiles config",
        c_code=(
            "import json\n"
            "cluster_policy = {\n"
            "    'autotermination_minutes': {'type': 'range', 'minValue': 10, 'maxValue': 30, 'defaultValue': 15},\n"
            "    'autoscale.max_workers': {'type': 'range', 'maxValue': 8},\n"
            "    'data_security_mode': {'type': 'fixed', 'value': 'USER_ISOLATION'},\n"
            "    'spark_conf.spark.sql.adaptive.enabled': {'type': 'fixed', 'value': 'true'},\n"
            "    'spark_conf.spark.sql.shuffle.partitions': {'type': 'fixed', 'value': 'auto'},\n"
            "    'azure_attributes.availability': {'type': 'fixed', 'value': 'SPOT_WITH_FALLBACK_AZURE'},\n"
            "}\n"
            "autoloader_opts = {\n"
            "    'cloudFiles.format': 'json',\n"
            "    'cloudFiles.schemaLocation': 'abfss://meta@acct.dfs.core.windows.net/schemas/orders',\n"
            "    'cloudFiles.schemaEvolutionMode': 'addNewColumns',\n"
            "    'cloudFiles.rescuedDataColumn': '_rescued_data',\n"
            "    'cloudFiles.maxFilesPerTrigger': '1000',\n"
            "}\n"
            "assert cluster_policy['autotermination_minutes']['maxValue'] <= 30\n"
            "assert cluster_policy['spark_conf.spark.sql.shuffle.partitions']['value'] == 'auto'\n"
            "assert '_rescued_data' == autoloader_opts['cloudFiles.rescuedDataColumn']\n"
            "result = {'policy_ok': True, 'autoloader_ok': True, 'mode': 'trigger(availableNow=True)'}\n"
            "print(json.dumps({'result': result, 'autoloader_opts': autoloader_opts}, indent=2))"
        ),
        c_line_by_line=[
            ("autotermination_minutes <= 30", "Stops idle interactive clusters from burning DBUs overnight/weekends."),
            ("data_security_mode: USER_ISOLATION", "Required for Unity Catalog fine-grained row/column access enforcement."),
            ("spark.sql.shuffle.partitions = auto", "Letting Databricks/AQE auto-size shuffle partitions replaces hardcoded `200` guesswork."),
            ("cloudFiles.schemaEvolutionMode = addNewColumns", "Handles safe additive columns automatically while alerting on breaking type changes via `_rescued_data`."),
            ("SPOT_WITH_FALLBACK_AZURE", "Saves 40–70% on worker VM costs while falling back safely to on-demand if Azure evicts Spot VMs."),
        ],
        c_expected_output="JSON with `policy_ok: true`, `autoloader_ok: true`, and full `cloudFiles` options.",
        c_validation="Ensure `schemaLocation` and `checkpointLocation` point to durable ADLS paths (never `/tmp`!).",
        c_solution_explanation="Cluster Policies guard money & security; Auto Loader guards completeness & schema drift.",
        d_scenarios=[
            "Standardizing Databricks environments across 10 squads via Terraform + DABs.",
            "Replacing nightly brittle full-directory scans with incremental `cloudFiles` + `availableNow=True`.",
        ],
        d_prod_arch=(
            "```yaml\n"
            "# databricks.yml (Databricks Asset Bundle)\n"
            "bundle:\n"
            "  name: caif_lakehouse\n"
            "targets:\n"
            "  prod:\n"
            "    mode: production\n"
            "    run_as:\n"
            "      service_principal_name: ${var.prod_sp_id}\n"
            "resources:\n"
            "  jobs:\n"
            "    bronze_ingest:\n"
            "      tasks:\n"
            "        - task_key: load_orders\n"
            "          spark_python_task:\n"
            "            python_file: ./src/autoloader_orders.py\n"
            "          new_cluster:\n"
            "            policy_id: ${var.job_policy_id}\n"
            "            spark_version: 15.4.x-scala2.12\n"
            "            num_workers: 2\n"
            "```"
        ),
        d_scalability="Switch Auto Loader from `directoryListing` to `fileNotification` (Event Grid + Queue) when folders exceed ~100,000+ files.",
        d_reliability="Store `schemaLocation` and `checkpointLocation` separately from raw data; deleting a checkpoint causes FULL replay!",
        d_security="Always fetch secrets via `dbutils.secrets.get(scope='kv-prod', key='...')` — Databricks auto-redacts them (`[REDACTED]`) in logs/outputs.",
        d_governance="Restrict `Can Attach To` on Prod clusters; developers commit PRs, Service Principal executes.",
        d_monitoring="Alert when `_rescued_data IS NOT NULL` row rate exceeds 0.1% — immediate signal of upstream schema drift!",
        d_cost="Use Spot workers (`SPOT_WITH_FALLBACK_AZURE`) for stateless executors, NEVER for the Spark Driver (`on-demand` driver prevents mid-job crashes!).",
        e_failures=[
            {
                "error": "`UnknownFieldException` / Auto Loader halts after upstream schema drift",
                "symptom": "Nightly `bronze_ingest` exits with `Schema evolution happened`.",
                "root_cause": "Default `schemaEvolutionMode` is `addNewColumns` which fails the first micro-batch after updating `_schema` so the next retry picks it up cleanly — OR `failOnNewColumns` halted explicitly.",
                "investigation": "Inspect `_rescued_data` and latest version in `schemaLocation`.",
                "recovery": "Set task `retries: 1` for expected `addNewColumns` updates; quarantine incompatible type changes via `_rescued_data`.",
                "prevention": "Monitor `_rescued_data` daily and negotiate schema contracts with upstream API teams.",
            },
            {
                "error": "Driver VM evicted repeatedly on Spot instances",
                "symptom": "Job fails randomly at 70% with `Cluster terminated: CloudProviderLaunchFailure / Spot eviction`.",
                "root_cause": "Applied Spot pricing to the **Driver** node as well as workers!",
                "investigation": "Check Cluster Event Log for `SPOT_INSTANCE_TERMINATION`.",
                "recovery": "Set `first_on_demand: 1` so Driver is always On-Demand while workers use `SPOT_WITH_FALLBACK_AZURE`.",
                "prevention": "Enforce `first_on_demand: 1` inside the Cluster Policy JSON.",
            },
        ],
        f_alternatives=[
            {"option": "Auto Loader `trigger(processingTime='5 seconds')`", "pros": "Sub-minute latency.", "cons": "Cluster runs 24×7 (expensive!)."},
            {"option": "Auto Loader `trigger(availableNow=True)`", "pros": "Incremental exactly-once file tracking at scheduled batch cost.", "cons": "Latency = schedule interval."},
        ],
        f_tech_selection="Use `availableNow=True` for 90% of enterprise feeds; pay for 24×7 streaming only when business genuinely needs <5 min SLA.",
        f_capacity="Benchmark Photon on your actual workload: strong ROI on wide SQL joins/aggs; little benefit on pure Python UDFs!",
        f_perf_tradeoffs="Setting `maxFilesPerTrigger` prevents one giant backfill day from OOM-ing a small cluster.",
        f_adr_note="Keep drivers On-Demand, policies enforced centrally, and secrets strictly inside Key Vault-backed scopes.",
        g_mcqs=[
            {"question": "Why should you set `first_on_demand: 1` when using Spot VMs on a Databricks Job Cluster?", "options": ["Speeds up SQL", "Keeps the single Driver node on On-Demand so a Spot eviction doesn't crash the entire Spark job", "Required for Photon", "Reduces ADLS fees"], "answer_index": 1, "explanation": "Losing a worker only retries a few tasks; losing the Driver kills the entire job immediately!"},
            {"question": "What does `cloudFiles.rescuedDataColumn = '_rescued_data'` do in Auto Loader?", "options": ["Deletes corrupted files", "Captures unexpected columns or type-mismatched values safely as JSON instead of silently dropping or crashing", "Compresses Parquet", "Replaces Unity Catalog"], "answer_index": 1, "explanation": "`_rescued_data` prevents silent data loss during upstream schema drift while keeping pipelines running."},
        ],
        g_coding_task="Write the PySpark `spark.readStream.format('cloudFiles')` + `.writeStream.trigger(availableNow=True).toTable('prod.bronze.orders')` snippet.",
        g_debugging_challenge="An engineer accidentally deleted the Auto Loader `checkpointLocation` folder in ADLS. What happens on the next run, and how do you prevent duplicates?",
        g_scenario_question="Compare Photon ON vs OFF for a job spending 70% of its runtime inside Python `@udf` functions.",
        g_interviews=[
            {"q": "How does Databricks Auto Loader beat plain `spark.read.json()`?", "a": "Incremental file tracking via RocksDB checkpoint (no full `LIST` scan), scalable Event Grid File Notification mode, automatic schema inference/evolution, and `_rescued_data` capture."},
            {"q": "How do you prevent runaway Databricks DBU spend across a 50-engineer team?", "a": "Enforce Cluster Policies (auto-terminate, max workers, allowed SKUs, `first_on_demand: 1`, `USER_ISOLATION`), default prod to ephemeral Job Compute, and alert on `system.billing.usage` daily."},
        ],
        g_design_challenge="Author a production `databricks.yml` bundle deploying Bronze Auto Loader + Silver SCD2 + Gold Aggs with Service Principal ownership.",
        caif_source_refs=[
            {"path": "backend/app/services/academy_service.py", "why": "Houses CAIF's resource-aware execution policy analogies."},
        ],
        references=[
            {"title": "Databricks Auto Loader Documentation", "url": "https://learn.microsoft.com/azure/databricks/ingestion/cloud-object-storage/auto-loader/", "version": "current", "verified": "2026-12-28"},
            {"title": "Databricks Cluster Policies", "url": "https://learn.microsoft.com/azure/databricks/admin/clusters/policies", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    # -------------------------------------------------------------------------
    # MODULE 7, LESSON 3 — UNITY CATALOG, DLT EXPECTATIONS, BILLING & RUNBOOKS
    # -------------------------------------------------------------------------
    build_lesson(
        module_number=7, lesson_number=3,
        slug="m07-l03-databricks-unity-catalog-dlt-runbook",
        title="Unity Catalog Deep Config, Delta Live Tables (DLT), FinOps Billing SQL & Prod Runbooks",
        difficulty="advanced", estimated_minutes=45,
        a_simple=(
            "Once jobs are running in Databricks, an architect must govern **who sees which rows/columns** (Unity Catalog), "
            "enforce **declarative data quality** (Delta Live Tables / Lakeflow expectations), track **every rupee/dollar spent** "
            "(`system.billing.usage`), and fix live job failures fast with **Repair & Rerun**!"
        ),
        a_definition=(
            "**Unity Catalog** binds ADLS paths using a **Storage Credential** (Access Connector Managed Identity) + **External Location** "
            "(never DBFS mount keys!). **DLT Expectations** validate rows inline (`expect`, `expect_or_drop`, `expect_or_fail`). "
            "`system.billing.usage` logs DBU consumption per SKU, cluster, and job."
        ),
        a_why=(
            "Legacy `dbfs:/mnt/` mounts leak storage keys across all users in a workspace and have no column-level audit trail. "
            "Without FinOps SQL monitoring, teams only discover a 4x DBU spike when the monthly invoice arrives!"
        ),
        a_analogy=(
            "Unity Catalog Storage Credential + External Location = a bank vault key held strictly by the security desk. "
            "DLT expectations = quality inspectors on the assembly line who either flag (`expect`), bin (`expect_or_drop`), or stop the belt (`expect_or_fail`)."
        ),
        a_where_used=[
            "Multi-region PII masking with Unity Catalog Row Filters & Column Masks",
            "Declarative Bronze → Silver → Gold streaming/batch pipelines via DLT",
            "Executive DBU chargeback dashboards using `system.billing.usage`",
        ],
        a_prerequisites=["Module 7 Lessons 1–2."],
        b_architecture=(
            "Access Connector (MI) → UC Storage Credential → External Location (`abfss://bronze@...`) → "
            "Catalog/Schema/Table (Row Filters + Column Masks) → DLT Expectations (`event_log`) → `system.billing.usage` FinOps alerts."
        ),
        b_components=[
            "Access Connector for Azure Databricks + Storage Credential + External Location",
            "Row Filter & Column Mask SQL functions (`is_account_group_member()`)",
            "DLT Expectations: `@dlt.expect` (warn), `@dlt.expect_or_drop` (quarantine), `@dlt.expect_or_fail` (halt)",
            "Databricks Workflows `Repair and Rerun` (skips already-succeeded upstream tasks!)",
            "`system.billing.usage` + `system.access.audit` system tables",
        ],
        b_internal_execution=(
            "When a user runs `SELECT email, region FROM prod.silver.customers`, Unity Catalog resolves their Entra group membership, "
            "applies the attached **Column Mask** (`CASE WHEN is_account_group_member('pii_readers') THEN email ELSE '***' END`), "
            "appends the **Row Filter**, logs the read to `system.access.audit`, and returns only authorized cells."
        ),
        b_data_flow="Query → UC Auth & Audit → Row Filter + Column Mask Injection → Delta Storage Read (via Access Connector MI) → Filtered Output.",
        b_lifecycle=[
            "1. Create Access Connector MI & grant `Storage Blob Data Contributor` on ADLS.",
            "2. Register Storage Credential + External Location (dev/prod separated).",
            "3. Attach Row Filters & Column Masks for PII/region columns.",
            "4. Add DLT expectations on Silver tables + quarantine bad records.",
            "5. Schedule daily `system.billing.usage` anomaly alert (>30% day-over-day jump).",
        ],
        b_diagram=(
            "[User/BI Query] --> [Unity Catalog Policy Engine]\n"
            "                       |-- Row Filter (region == user_region)\n"
            "                       |-- Column Mask (hash email if non-PII group)\n"
            "                       |-- Audit Log (system.access.audit)\n"
            "                       v\n"
            "          [External Location -> ADLS Gen2 (MI)]"
        ),
        c_objective="Run a local SQL/DuckDB-style simulation of DLT Expectations + FinOps anomaly detection on `billing_usage` (ACTUAL DUCKDB SQL!).",
        c_scenario="Detect which Databricks job caused today's DBU cost spike compared to its 7-day baseline using real SQL window functions.",
        c_input_data="Inline CTE representing `system.billing.usage` rows across 3 jobs.",
        c_steps=["Execute the SQL query inside DuckDB lab.", "Identify the job exceeding `1.5x` its baseline DBU.", "Review the UC Column Mask & DLT syntax in Enterprise section."],
        c_language="sql", c_lab_runner="sql",
        c_starter_code="SELECT 'Run full FinOps spike query' AS status;",
        c_code=(
            "WITH billing AS (\n"
            "  SELECT 'job_bronze_ingest' AS job_name, 12.0 AS dbu_today, 11.5 AS avg_7d_dbu UNION ALL\n"
            "  SELECT 'job_silver_merge', 64.0, 18.0 UNION ALL\n"
            "  SELECT 'job_gold_bi', 8.5, 8.0\n"
            ")\n"
            "SELECT job_name, dbu_today, avg_7d_dbu,\n"
            "       ROUND(dbu_today / NULLIF(avg_7d_dbu, 0), 2) AS spike_ratio,\n"
            "       CASE WHEN dbu_today > avg_7d_dbu * 1.5 THEN 'ALERT_COST_SPIKE' ELSE 'OK' END AS alert_status\n"
            "FROM billing\n"
            "ORDER BY spike_ratio DESC;"
        ),
        c_line_by_line=[
            ("NULLIF(avg_7d_dbu, 0)", "Prevents division-by-zero crashes for brand-new jobs with no history."),
            ("spike_ratio", "Surfaces relative anomalies (`3.56x`) immediately instead of letting noisy big jobs hide sudden regressions."),
            ("ALERT_COST_SPIKE", "Drives automated Teams/Slack alerts before monthly bills shock leadership."),
        ],
        c_expected_output="`job_silver_merge` flagged `ALERT_COST_SPIKE` with `spike_ratio = 3.56`.",
        c_validation="Verify `job_bronze_ingest` and `job_gold_bi` stay `OK`.",
        c_solution_explanation="Automated daily DBU spike detection catches bad joins, disabled auto-terminate, or accidental full-table reloads within 24 hours.",
        d_scenarios=[
            "GDPR/DPDP PII masking across India, EU, and US analysts sharing a single `prod.silver.customers` table.",
            "Quarantining malformed orders using DLT `@dlt.expect_or_drop` without halting executive dashboards.",
        ],
        d_prod_arch=(
            "```sql\n"
            "-- Unity Catalog Column Mask (Real Databricks SQL)\n"
            "CREATE FUNCTION prod.security.mask_email(email STRING)\n"
            "RETURN CASE WHEN is_account_group_member('pii_readers') THEN email ELSE CONCAT('***@', SPLIT(email, '@')[1]) END;\n"
            "ALTER TABLE prod.silver.customers ALTER COLUMN email SET MASK prod.security.mask_email;\n"
            "\n"
            "-- DLT Expectation (Python)\n"
            "# @dlt.expect_or_drop('valid_amount', 'amount > 0')\n"
            "```"
        ),
        d_scalability="Use Serverless SQL Warehouses (`enable_auto_stop: 10 min`) for BI tools — instant concurrency scaling without manual tuning.",
        d_reliability="Use Databricks Workflows **`Repair and Rerun`** on multi-task DAGs so you only re-run failed downstream tasks (never waste DBUs re-running healthy Bronze!).",
        d_security="Ban `dbfs:/mnt/` legacy mounts; migrate all paths to UC External Locations + Volumes.",
        d_governance="Track table owners, column comments, and automated lineage tags inside Unity Catalog.",
        d_monitoring="Query `system.lakeflow.job_run_timeline` + `system.billing.usage` + `system.access.audit`.",
        d_cost="Review `all_purpose` SKU share weekly — aim for `> 75%` of total spend on `JOBS` / `SQL Serverless` rather than interactive All-Purpose!",
        e_failures=[
            {
                "error": "`Library installation failed` / Python dependency conflict (`numpy` / `pydantic`)",
                "symptom": "Job fails during cluster startup or raises `ImportError` inside notebook.",
                "root_cause": "Unpinned PyPI packages or mixing conflicting `%pip install` inside shared All-Purpose clusters.",
                "investigation": "Check Cluster → Libraries tab & Driver `stderr` log.",
                "recovery": "Pin exact versions in a `.whl` or `requirements.txt` inside DABs Job Compute (isolated per run).",
                "prevention": "Zero unpinned `pip install` in prod; lockfiles tested in staging first.",
            },
            {
                "error": "Driver OOM during `df.toPandas()` or `df.collect()`",
                "symptom": "Workers stay idle while Driver dies with `java.lang.OutOfMemoryError: Java heap space`.",
                "root_cause": "Collecting 50M distributed rows into a single Driver VM's RAM!",
                "investigation": "Search code for `.collect()`, `.toPandas()`, `.take(large_n)`, or giant `broadcast()`.",
                "recovery": "Aggregate/filter in Spark first, write directly to Delta/Parquet, or use `mapInPandas()` / Pandas API on Spark.",
                "prevention": "Code-review rule blocking unguarded `.collect()` / `.toPandas()` on prod tables.",
            },
        ],
        f_alternatives=[
            {"option": "Delta Live Tables (DLT / Lakeflow Declarative)", "pros": "Managed retries, built-in expectations, auto lineage, easy SCD1/2 (`APPLY CHANGES`).", "cons": "Extra DLT DBU fee; slightly less custom Python flexibility."},
            {"option": "Plain Databricks Jobs (PySpark/SQL)", "pros": "Full control, lower DBU rate, zero vendor lock-in.", "cons": "You write expectation/quarantine/retry boilerplate yourself."},
        ],
        f_tech_selection="Use DLT for standardized declarative Bronze→Silver streaming + expectations; use plain Job Compute for custom ML, complex multi-API ingestion, or cost-sensitive batch.",
        f_capacity="Size SQL Warehouses using `Cluster Size` + `Max Clusters` autoscaling based on BI concurrency queues.",
        f_perf_tradeoffs="Strict `@dlt.expect_or_fail` protects finance Gold tables from bad rows, while `@dlt.expect_or_drop` keeps operational feeds flowing while alerting.",
        f_adr_note="System tables (`system.billing.usage`, `system.access.audit`) turn governance & FinOps from guesswork into SQL facts.",
        g_mcqs=[
            {"question": "What is the difference between `@dlt.expect_or_drop` and `@dlt.expect_or_fail`?", "options": ["No difference", "`expect_or_drop` discards failing rows (logging metrics) and continues; `expect_or_fail` halts the entire pipeline immediately", "`expect_or_drop` deletes the table", "`expect_or_fail` emails users only"], "answer_index": 1, "explanation": "Choose `expect_or_drop` (plus quarantine table) for non-critical noisy feeds, and `expect_or_fail` for strict financial/compliance outputs."},
            {"question": "Which Databricks Workflow feature lets you retry ONLY the failed tasks in a 10-task DAG without re-running healthy upstream Bronze tasks?", "options": ["Clone Job", "Repair and Rerun", "Reset Metastore", "Force Kill"], "answer_index": 1, "explanation": "`Repair and Rerun` skips succeeded upstream tasks and re-executes failed tasks + dependents, saving time and DBUs."},
        ],
        g_coding_task="Write the real SQL for a `system.billing.usage` query listing the top 5 most expensive `JOBS` runs over the last 7 days.",
        g_debugging_challenge="A Spark job shows 100% healthy workers (2% CPU) while the Driver node crashes with `OutOfMemoryError`. List the top 3 code causes.",
        g_scenario_question="Design a Unity Catalog layout for 3 environments (Dev/QA/Prod) and 3 business domains (Finance/HR/Sales) with PII masking.",
        g_interviews=[
            {"q": "Why replace legacy `dbfs:/mnt/` mounts with Unity Catalog External Locations?", "a": "Mounts embed broad storage keys/tokens shared across the cluster with no fine-grained audit. External Locations bind a managed Access Connector MI directly to UC with full lineage and row/column governance."},
            {"q": "What causes Driver OOM vs Executor OOM?", "a": "Driver OOM: `.collect()`, `.toPandas()`, huge broadcast table, massive task metadata. Executor OOM: data skew, oversized partitions, heavy Python UDF memory overhead, or wide joins spilling."},
        ],
        g_design_challenge="Design an automated DLT/UC governance framework covering PII masking, row-level access, data-quality quarantine, and daily FinOps alerts.",
        caif_source_refs=[
            {"path": "backend/app/services/engine_capability_registry.py", "why": "Honestly labels Databricks execution vs local simulation in CAIF."},
        ],
        references=[
            {"title": "Unity Catalog Row Filters & Column Masks", "url": "https://learn.microsoft.com/azure/databricks/data-governance/unity-catalog/filters-and-masks/", "version": "current", "verified": "2026-12-28"},
            {"title": "Databricks System Tables (`billing.usage`)", "url": "https://learn.microsoft.com/azure/databricks/admin/system-tables/", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    # -------------------------------------------------------------------------
    # MODULE 9, LESSON 2 — DELTA CDF, LIQUID CLUSTERING, PROPERTIES & RUNBOOK
    # -------------------------------------------------------------------------
    build_lesson(
        module_number=9, lesson_number=2,
        slug="m09-l02-delta-cdf-liquid-clustering-runbook",
        title="Delta Lake Table Properties, CDF, Liquid Clustering, Deletion Vectors & Recovery Runbook",
        difficulty="advanced", estimated_minutes=45,
        a_simple=(
            "Beyond basic `MERGE` and `OPTIMIZE`, real Delta Lake production engineering depends on setting the **right table properties** "
            "(`enableChangeDataFeed`, `autoOptimize`, `retentionDuration`), picking **Liquid Clustering (`CLUSTER BY`)** over rigid folders, "
            "and knowing the exact commands to recover from **broken Time Travel, small-file explosions, and `ProtocolChangedException`**!"
        ),
        a_definition=(
            "Key Delta configs: `delta.enableChangeDataFeed = true` (emits row-level change events via `table_changes()`), "
            "`delta.enableDeletionVectors = true` (marks deleted rows in a tiny bitmap instead of rewriting whole 128 MB Parquet files!), "
            "`delta.deletedFileRetentionDuration = 'interval 7 days'`, `delta.logRetentionDuration = 'interval 30 days'`, "
            "and `CLUSTER BY (col1, col2)` (incremental Liquid Clustering)."
        ),
        a_why=(
            "Without Deletion Vectors, updating 1 row in a 1 GB Parquet file forces Spark to rewrite all 1 GB! "
            "Without CDF, downstream Gold tables must re-scan the entire Silver table every hour just to find yesterday's 50 changed rows!"
        ),
        a_analogy=(
            "Deletion Vectors = crossing out 1 line in pencil on a printed page instead of reprinting the entire 500-page book. "
            "CDF = a daily changelog sticky note showing strictly which rows were inserted, updated, or deleted."
        ),
        a_where_used=[
            "Silver → Gold incremental CDC propagation via `table_changes()`",
            "Fast GDPR row deletes using Deletion Vectors",
            "Replacing painful `PARTITIONED BY` + `Z-ORDER` maintenance with Liquid Clustering",
        ],
        a_prerequisites=["Module 9 Lesson 1 (`_delta_log`, ACID, `OPTIMIZE`, `VACUUM`)."],
        b_architecture=(
            "Bronze → Silver (`CLUSTER BY`, `CDF=true`, `DeletionVectors=true`) → `table_changes('silver.orders', last_ver)` → "
            "Gold (`MERGE` deltas only) → Weekly `OPTIMIZE` + `VACUUM RETAIN 168 HOURS`."
        ),
        b_components=[
            "`delta.enableChangeDataFeed = true` + `table_changes(tbl, start_ver, end_ver)`",
            "`delta.enableDeletionVectors = true` (RoaringBitmap soft-delete sidecar)",
            "`CLUSTER BY (event_date, customer_id)` (Liquid Clustering — no rigid folder rewrite!)",
            "`delta.autoOptimize.optimizeWrite = true` & `autoCompact = true`",
            "`RESTORE TABLE tbl TO VERSION AS OF N` + `VACUUM` retention guards",
        ],
        b_internal_execution=(
            "With Deletion Vectors enabled, `DELETE`/`UPDATE`/`MERGE` writes a tiny `.bin` bitmap referencing skipped row indices rather than rewriting "
            "huge Parquet files. Readers filter out bitmap positions at scan time; subsequent `OPTIMIZE`/`REORG TABLE ... APPLY (PURGE)` physically compacts dead rows."
        ),
        b_data_flow="Source CDC → Silver MERGE (Deletion Vector + CDF log) → `table_changes()` Delta → Gold MERGE → Scheduled `OPTIMIZE` + `VACUUM`.",
        b_lifecycle=[
            "1. Create table with Liquid Clustering (`CLUSTER BY`), CDF, and Deletion Vectors.",
            "2. Enable `optimizeWrite` + `autoCompact` on heavy streaming/batch sinks.",
            "3. Track `last_processed_delta_version` per downstream consumer.",
            "4. Run weekly `OPTIMIZE` (compacts + clusters) and `VACUUM` (keeps 7–30 days history).",
            "5. Test `RESTORE TABLE` in staging before an incident ever hits!",
        ],
        b_diagram=(
            "[Silver Delta Table (CDF=true, DV=true, CLUSTER BY)]\n"
            "     |  _change_type: insert / update_postimage / delete\n"
            "     v  table_changes('silver.orders', v42, v45)\n"
            "[Gold Incremental MERGE]  (reads only 0.5% changed rows!)"
        ),
        c_objective="Simulate Delta Lake `table_changes()` CDF propagation and compute exact compaction/retention trade-offs (ACTUAL PYTHON!).",
        c_scenario="Process only changed rows between Delta version 42 and 45 into a Gold summary table without rescanning all 10M historical rows.",
        c_input_data="Sample CDF event batch (`insert`, `update_preimage`, `update_postimage`, `delete`) inside Python.",
        c_steps=["Run the script.", "Observe why `update_preimage` is ignored when merging the latest state (while kept for delta sum math!).", "Check `final_gold_state`."],
        c_language="python", c_lab_runner="python",
        c_starter_code="# Simulate Delta CDF table_changes() incremental Gold upsert",
        c_code=(
            "# LOCAL SIMULATION: Delta Lake Change Data Feed (CDF) Consumer\n"
            "gold = {'O1': 100.0, 'O2': 250.0, 'O3': 75.0}\n"
            "cdf_changes = [\n"
            "    {'order_id': 'O2', 'amount': 250.0, '_change_type': 'update_preimage', '_commit_version': 43},\n"
            "    {'order_id': 'O2', 'amount': 300.0, '_change_type': 'update_postimage', '_commit_version': 43},\n"
            "    {'order_id': 'O3', 'amount': 75.0,  '_change_type': 'delete', '_commit_version': 44},\n"
            "    {'order_id': 'O4', 'amount': 500.0, '_change_type': 'insert', '_commit_version': 45},\n"
            "]\n"
            "processed = 0\n"
            "for row in sorted(cdf_changes, key=lambda x: x['_commit_version']):\n"
            "    ct = row['_change_type']\n"
            "    if ct in ('insert', 'update_postimage'):\n"
            "        gold[row['order_id']] = row['amount']\n"
            "        processed += 1\n"
            "    elif ct == 'delete':\n"
            "        gold.pop(row['order_id'], None)\n"
            "        processed += 1\n"
            "result = {'processed_events': processed, 'final_gold': gold}\n"
            "print(result)"
        ),
        c_line_by_line=[
            ("_commit_version", "Always order/deduplicate CDF rows by commit version before applying `MERGE` so newer writes win."),
            ("update_preimage skipped", "Contains the OLD value before the update; ignore for state snapshots, OR subtract it for incremental metric sums!"),
            ("delete -> pop()", "Propagates hard/GDPR deletes downstream automatically instead of leaving zombie rows in Gold!"),
        ],
        c_expected_output="`{'processed_events': 3, 'final_gold': {'O1': 100.0, 'O2': 300.0, 'O4': 500.0}}`",
        c_validation="Verify `O3` is deleted, `O2` updated to `300.0`, and `O4` inserted.",
        c_solution_explanation="CDF makes Silver→Gold synchronization 10–100× faster and propagates deletes faithfully.",
        d_scenarios=[
            "Incremental downstream refresh feeding Power BI Direct Lake / Gold tables every 15 minutes.",
            "Instant rollback of a bad nightly deploy via `RESTORE TABLE ... TO VERSION AS OF`.",
        ],
        d_prod_arch=(
            "```sql\n"
            "CREATE TABLE prod.silver.orders (\n"
            "  order_id STRING, order_date DATE, customer_id STRING, amount DECIMAL(18,2)\n"
            ") USING DELTA\n"
            "CLUSTER BY (order_date, customer_id)\n"
            "TBLPROPERTIES (\n"
            "  'delta.enableChangeDataFeed' = 'true',\n"
            "  'delta.enableDeletionVectors' = 'true',\n"
            "  'delta.autoOptimize.optimizeWrite' = 'true',\n"
            "  'delta.autoOptimize.autoCompact' = 'true',\n"
            "  'delta.deletedFileRetentionDuration' = 'interval 7 days',\n"
            "  'delta.logRetentionDuration' = 'interval 30 days'\n"
            ");\n"
            "```"
        ),
        d_scalability="Liquid Clustering replaces manual `PARTITIONED BY` + `Z-ORDER` and lets you change clustering keys later (`ALTER TABLE ... CLUSTER BY`) WITHOUT rewriting existing data!",
        d_reliability="Set `delta.logRetentionDuration` ≥ your max CDF consumer lag (e.g., 30 days) so slow consumers don't lose `_delta_log` versions.",
        d_security="After GDPR `DELETE` with Deletion Vectors, run `REORG TABLE ... APPLY (PURGE)` followed by `VACUUM` past retention to physically purge PII bytes.",
        d_governance="Check `DESCRIBE DETAIL tbl` and `DESCRIBE HISTORY tbl` during every audit & incident review.",
        d_monitoring="Alert when `avg_file_size_mb < 32 MB` with `numFiles > 10,000` (small-file explosion) or when `VACUUM` hasn't run in 14+ days.",
        d_cost="Enabling `optimizeWrite` reduces tiny writes during streaming; skipping `VACUUM` silently multiplies storage cost by dead churn!",
        e_failures=[
            {
                "error": "`ProtocolChangedException` / Reader cannot read table after enabling Deletion Vectors or Liquid Clustering",
                "symptom": "Downstream older Spark/Trino/DuckDB/Power BI fails reading a Delta table right after an upgrade.",
                "root_cause": "Enabling Deletion Vectors or Liquid Clustering bumps `minReaderVersion` / table features that older readers don't support yet.",
                "investigation": "Run `DESCRIBE DETAIL tbl` and check `minReaderVersion`, `minWriterVersion`, and `tableFeatures`.",
                "recovery": "Upgrade downstream reader engine OR create a compatible serving view/Iceberg UniForm copy.",
                "prevention": "Verify EVERY downstream consumer's Delta protocol compatibility before enabling new table features in Prod!",
            },
            {
                "error": "`VACUUM` ran with `RETAIN 0 HOURS` and broke Time Travel / live readers",
                "symptom": "Long-running query or `RESTORE TABLE` throws `FileNotFoundException` on an old Parquet file.",
                "root_cause": "Disabled `spark.databricks.delta.retentionDurationCheck.enabled` and deleted unreferenced files still needed by older snapshots.",
                "investigation": "Check `DESCRIBE HISTORY tbl` for the `VACUUM` command + actor.",
                "recovery": "Restore from ADLS soft-delete/snapshot backup if within soft-delete window; otherwise reload from immutable Bronze.",
                "prevention": "NEVER disable `retentionDurationCheck.enabled` in production; keep default 168h + enable ADLS blob soft delete.",
            },
        ],
        f_alternatives=[
            {"option": "Fixed `PARTITIONED BY` + `Z-ORDER`", "pros": "Universal compatibility with older Spark/Delta readers.", "cons": "Over-partitioning causes tiny files; changing keys requires full table rewrite."},
            {"option": "Liquid Clustering (`CLUSTER BY`)", "pros": "Incremental, adapts to skewed distributions, changeable clustering keys without full rewrite.", "cons": "Requires modern Delta/Databricks reader protocol."},
        ],
        f_tech_selection="Use Liquid Clustering on modern Databricks/Delta 3+; verify reader versions for external engines (Trino/Fabric/Power BI).",
        f_capacity="Storage footprint ≈ `active_data_GB + (daily_churn_GB * retention_days)`.",
        f_perf_tradeoffs="Small-file compaction (`OPTIMIZE`) boosts read speed 5–10× on BI queries; Deletion Vectors speed up `DELETE/MERGE` 3–10×.",
        f_adr_note="Protocol upgrades are one-way doors for older readers — audit consumers before flipping `TBLPROPERTIES`.",
        g_mcqs=[
            {"question": "Why should you check downstream readers before enabling Deletion Vectors or Liquid Clustering on a shared Delta table?", "options": ["They cost extra", "They upgrade Delta `minReaderVersion`/table features, which older engines may fail to read (`ProtocolChangedException`)", "They delete old history", "They break SQL syntax"], "answer_index": 1, "explanation": "Older readers that don't understand newer Delta table features will immediately fail to query the table."},
            {"question": "With Deletion Vectors enabled, what extra step is needed after `DELETE FROM` to physically remove PII bytes before `VACUUM`?", "options": ["Nothing", "`REORG TABLE ... APPLY (PURGE)` to rewrite files without soft-deleted rows, then `VACUUM` past retention", "`ALTER TABLE DROP COLUMN`", "`REFRESH TABLE`"], "answer_index": 1, "explanation": "Deletion Vectors only mark rows in a sidecar bitmap; `REORG ... APPLY (PURGE)` rewrites clean Parquet files, and `VACUUM` removes old files."},
        ],
        g_coding_task="Write the Delta SQL creating a CDF-enabled table and querying changes strictly between versions 10 and 15.",
        g_debugging_challenge="A downstream Gold job crashes every Monday with `Cannot read change data feed: log file pruned`. Explain which property is misconfigured.",
        g_scenario_question="Compare `Z-ORDER` vs `CLUSTER BY` (Liquid Clustering) when a 5 TB table's main filter changes from `country` to `event_date + tenant_id`.",
        g_interviews=[
            {"q": "What are the 4 `_change_type` values emitted by Delta CDF?", "a": "`insert`, `update_preimage`, `update_postimage`, and `delete`."},
            {"q": "How do you safely roll back a corrupted `prod.gold.sales` table?", "a": "1) Run `DESCRIBE HISTORY prod.gold.sales` to find the last known good version. 2) Query `SELECT * FROM ... VERSION AS OF <good>` to verify. 3) Run `RESTORE TABLE prod.gold.sales TO VERSION AS OF <good>`. 4) Reconcile row counts."},
        ],
        g_design_challenge="Design a zero-downtime migration from a heavily over-partitioned 8 TB Delta table to Liquid Clustering while keeping BI SLAs green.",
        caif_source_refs=[
            {"path": "backend/app/services/academy_service.py", "why": "Houses `delta_scd2_merge` simulator and Delta incident lifecycle case studies."},
        ],
        references=[
            {"title": "Delta Lake Change Data Feed", "url": "https://docs.delta.io/latest/delta-change-data-feed.html", "version": "latest", "verified": "2026-12-28"},
            {"title": "Delta Liquid Clustering", "url": "https://docs.delta.io/latest/delta-clustering.html", "version": "latest", "verified": "2026-12-28"},
        ],
    ),

    # -------------------------------------------------------------------------
    # MODULE 10, LESSON 2 — KAFKA / EVENT HUBS CONFIGS, DLQ & LAG RUNBOOK
    # -------------------------------------------------------------------------
    build_lesson(
        module_number=10, lesson_number=2,
        slug="m10-l02-kafka-eventhubs-configs-dlq-runbook",
        title="Kafka, Azure Event Hubs & Structured Streaming Configs, Dead-Letter Queue & Lag Runbook",
        difficulty="advanced", estimated_minutes=45,
        a_simple=(
            "Streaming jobs rarely fail because someone forgot `SELECT`. They fail at 3 AM because **one malformed poison message** "
            "freezes an entire partition, a consumer takes too long processing a batch and triggers a **rebalance storm**, "
            "or a producer drops messages because `acks=1` instead of `acks=all`!"
        ),
        a_definition=(
            "Enterprise streaming config essentials: Producer durability (`acks=all`, `enable.idempotence=true`, `min.insync.replicas=2`), "
            "Consumer stability (`max.poll.records`, `max.poll.interval.ms`, `session.timeout.ms`, `auto.offset.reset`), "
            "Structured Streaming safety (`checkpointLocation`, `maxOffsetsPerTrigger`, `trigger(availableNow=True)`), "
            "and **Dead-Letter Queue (DLQ)** routing for poison pills."
        ),
        a_why=(
            "Without a DLQ + Schema Registry, a single typo from an upstream mobile app stalls real-time fraud detection for hours! "
            "Without `acks=all`, a broker failover silently drops committed payment events."
        ),
        a_analogy=(
            "Kafka partition = a single-lane checkout belt. One broken barcode scanner without a side-tray (DLQ) stops 10,000 shoppers behind it. "
            "`acks=all` = requiring the backup cashier to stamp the receipt too before telling the customer 'Paid!'"
        ),
        a_where_used=[
            "Azure Event Hubs (Kafka-compatible port `9093`, SASL/OAuth Entra ID auth) → Databricks Structured Streaming",
            "Payment/clickstream pipelines enforcing `BACKWARD` Schema Registry compatibility",
            "24×7 consumer-lag SRE runbooks & DLQ replay workflows",
        ],
        a_prerequisites=["Module 10 Lesson 1 (Streaming concepts, watermarks, late data)."],
        b_architecture=(
            "Producers (`acks=all`, `idempotence=true`, Schema Registry `BACKWARD`) → Kafka / Azure Event Hubs (`partition_key = user_id`) → "
            "Structured Streaming (`from_json` with explicit schema, `maxOffsetsPerTrigger`, `checkpointLocation`) → "
            "[Valid → Delta Silver | Corrupt/Null → **Dead-Letter Queue (DLQ)** + Alert]."
        ),
        b_components=[
            "Producer: `acks=all`, `enable.idempotence=true`, `retries=MAX`, `linger.ms=10..50`",
            "Consumer: `max.poll.records`, `max.poll.interval.ms`, `session.timeout.ms`, `auto.offset.reset='earliest'`",
            "Event Hubs Kafka Endpoint: `<ns>.servicebus.windows.net:9093`, `security.protocol=SASL_SSL`, Entra OAuth / Key Vault",
            "Structured Streaming: `checkpointLocation`, `failOnDataLoss=true`, `maxOffsetsPerTrigger`, watermark",
            "Dead-Letter Queue (DLQ) topic/table storing `(raw_payload, topic, partition, offset, error_reason, ingested_at)`",
        ],
        b_internal_execution=(
            "If parsing fails inside `from_json(value, schema)`, Spark returns `NULL` instead of crashing the micro-batch. "
            "Route rows where `parsed IS NULL` into `silver.orders_dlq` (preserving the raw bytes + offset!) and commit the offset cleanly so valid events never stall."
        ),
        b_data_flow="Kafka/Event Hubs → `readStream` (`maxOffsetsPerTrigger`) → Schema Parse → Split (Valid → Silver | Corrupt → DLQ) → Commit Checkpoint.",
        b_lifecycle=[
            "1. Enforce producer schema compatibility (`BACKWARD`) & `acks=all`.",
            "2. Configure explicit `maxOffsetsPerTrigger` so huge spikes don't OOM consumers.",
            "3. Split corrupt records into DLQ (never silently drop, never infinite-retry!).",
            "4. Monitor lag per partition (`latest_offset - committed_offset`) & DLQ rate.",
            "5. Replay fixed DLQ records idempotently using event `id` deduplication.",
        ],
        b_diagram=(
            "[Event Hubs / Kafka (9093, SASL_SSL)] --> [Structured Streaming]\n"
            "                                              | from_json(schema)\n"
            "                          +-------------------+-------------------+\n"
            "                          v (valid)                               v (corrupt / null)\n"
            "                 [Delta Silver Table]                  [Dead-Letter Queue (DLQ)]\n"
            "                 (idempotent MERGE)                    (alert + inspect + replay)"
        ),
        c_objective="Simulate poison-message Dead-Letter Queue (DLQ) routing & offset advancement so one corrupt event NEVER stalls a Kafka partition (ACTUAL PYTHON!).",
        c_scenario="A stream of 5 JSON payment events includes 1 corrupt payload at offset 102. Process all valid events and quarantine offset 102 into the DLQ.",
        c_input_data="5 Kafka message records with offsets 100–104.",
        c_steps=["Run the script.", "Confirm offsets 100, 101, 103, 104 land in `silver`.", "Confirm offset 102 lands in `dlq` with `error_reason` and lag drops to `0`."],
        c_language="python", c_lab_runner="python",
        c_starter_code="# Simulate Kafka poison-pill routing into Dead-Letter Queue (DLQ)",
        c_code=(
            "import json\n"
            "messages = [\n"
            "    (100, '{\"id\":\"E1\",\"amt\":45}'),\n"
            "    (101, '{\"id\":\"E2\",\"amt\":120}'),\n"
            "    (102, '{BAD_JSON_POISON_PILL'),\n"
            "    (103, '{\"id\":\"E3\",\"amt\":-5}'),\n"
            "    (104, '{\"id\":\"E4\",\"amt\":80}'),\n"
            "]\n"
            "silver, dlq = [], []\n"
            "committed_offset = -1\n"
            "for offset, raw in messages:\n"
            "    try:\n"
            "        ev = json.loads(raw)\n"
            "        if not ev.get('id') or float(ev.get('amt', -1)) <= 0:\n"
            "            raise ValueError('Business rule failed: amt must be > 0')\n"
            "        silver.append({'offset': offset, **ev})\n"
            "    except Exception as exc:\n"
            "        dlq.append({'offset': offset, 'raw_payload': raw, 'error_reason': str(exc)})\n"
            "    committed_offset = offset\n"
            "result = {'silver_count': len(silver), 'dlq_count': len(dlq), 'lag': messages[-1][0] - committed_offset, 'dlq': dlq}\n"
            "print(json.dumps(result, indent=2))"
        ),
        c_line_by_line=[
            ("try: json.loads(raw) + business check", "Catches both syntax poison pills (offset 102) AND semantic bad payloads (`amt <= 0`, offset 103)."),
            ("dlq.append({offset, raw_payload, error_reason})", "Preserves raw bytes & diagnostic reason for engineering triage + future replay."),
            ("committed_offset = offset", "Advances cleanly past quarantined offsets so `lag == 0` instead of looping forever!"),
        ],
        c_expected_output="`silver_count: 3`, `dlq_count: 2`, `lag: 0`, with offsets 102 and 103 captured in `dlq`.",
        c_validation="Ensure ZERO valid messages are lost and ZERO poison messages crash the loop.",
        c_solution_explanation="A DLQ turns an availability outage (frozen stream) into a manageable, auditable data-quality queue.",
        d_scenarios=[
            "Azure Event Hubs Kafka-protocol integration feeding Databricks Structured Streaming with zero broker VM management.",
            "Post-incident DLQ replay workflow deduplicated via `MERGE` on `event_id`.",
        ],
        d_prod_arch=(
            "```properties\n"
            "# Production Producer / Event Hubs Config\n"
            "bootstrap.servers=<ns>.servicebus.windows.net:9093\n"
            "security.protocol=SASL_SSL\n"
            "acks=all\n"
            "enable.idempotence=true\n"
            "# Consumer / Structured Streaming Guards\n"
            "auto.offset.reset=earliest\n"
            "max.poll.records=500\n"
            "max.poll.interval.ms=300000\n"
            "# Spark readStream option: maxOffsetsPerTrigger=50000, failOnDataLoss=true\n"
            "```"
        ),
        d_scalability="Consumer parallelism ≤ **partition count**! Adding 16 executors to a 4-partition topic leaves 12 executors completely idle.",
        d_reliability="NEVER edit or wipe a Structured Streaming `checkpointLocation` casually — it stores exact committed offsets + state store rocksDB snapshots!",
        d_security="Authenticate Event Hubs via Entra ID OAuth / Managed Identity or Key Vault secrets; never put SAS connection strings in notebooks.",
        d_governance="Version all event schemas in a Schema Registry enforcing `BACKWARD` compatibility (consumers can read old + new events safely).",
        d_monitoring="Alert on: (1) Partition consumer lag rising > 10 min, (2) DLQ count > 0 / threshold, (3) Consumer rebalance rate spikes.",
        d_cost="Set Event Hubs retention (`1–7 days`) carefully and use `trigger(availableNow=True)` when sub-minute latency isn't required.",
        e_failures=[
            {
                "error": "Consumer Group Rebalance Storm (`CommitFailedException`)",
                "symptom": "Lag explodes, throughput drops near zero, logs flood with `Revoking previously assigned partitions`.",
                "root_cause": "Processing one `max.poll.records` batch took longer than `max.poll.interval.ms`, so broker assumed consumer died and kicked it out!",
                "investigation": "Compare actual per-batch duration vs `max.poll.interval.ms` and check GC pauses.",
                "recovery": "Lower `max.poll.records` (e.g. `500 → 100`), raise `max.poll.interval.ms` safely, and optimize slow per-record external API calls (batch them!).",
                "prevention": "Benchmark p99 batch processing time under peak load before setting poll configs.",
            },
            {
                "error": "Spark `Checkpoint corruption` / `OffsetOutOfRange` (`failOnDataLoss`)",
                "symptom": "Streaming query refuses to restart after weekend downtime.",
                "root_cause": "Kafka/Event Hubs retention expired older offsets before the stopped consumer resumed!",
                "investigation": "Compare earliest available broker offset vs latest offset stored in `checkpointLocation/offsets/`.",
                "recovery": "Backfill expired gap from immutable archive/cold Capture, then start fresh checkpoint at exact recovery timestamp (`startingOffsetsByTimestamp`).",
                "prevention": "Set broker retention ≥ 7 days + page on-call if streaming job stays down > 2 hours!",
            },
        ],
        f_alternatives=[
            {"option": "Self-Managed Apache Kafka", "pros": "Maximum control, huge ecosystem.", "cons": "Heavy ZooKeeper/KRaft ops, patching, disk balancing."},
            {"option": "Azure Event Hubs (Kafka endpoint)", "pros": "Fully managed PaaS, speaks Kafka protocol, auto Capture to ADLS.", "cons": "Fixed throughput/partition tiers, max retention limits by tier."},
        ],
        f_tech_selection="On Azure, default to Event Hubs (Kafka API) unless you need infinite log compaction or custom Kafka plugins.",
        f_capacity="Over-partition moderately (e.g. 8–32 partitions) up front because shrinking partitions later requires a new topic.",
        f_perf_tradeoffs="Tiny `maxOffsetsPerTrigger` keeps latency smooth; huge `maxOffsetsPerTrigger` maximizes batch throughput at higher RAM cost.",
        f_adr_note="Pair every streaming job with (1) DLQ, (2) idempotent downstream sink (`MERGE`), and (3) a written broker-retention recovery runbook.",
        g_mcqs=[
            {"question": "A Kafka topic has 4 partitions. You scale your consumer group from 4 to 12 executors. How much faster will it consume?", "options": ["3× faster", "No faster — maximum active consumers per group equals partition count (4), leaving 8 executors idle!", "12× faster", "4× faster"], "answer_index": 1, "explanation": "One partition can only be read by one consumer within a single consumer group at a time."},
            {"question": "What happens when a single consumer takes longer than `max.poll.interval.ms` to process a batch?", "options": ["Kafka speeds up", "The broker considers the consumer dead and triggers a rebalance (`CommitFailedException`), stalling throughput!", "Messages auto-delete", "Nothing"], "answer_index": 1, "explanation": "Fix by lowering `max.poll.records`, optimizing slow calls, or raising `max.poll.interval.ms`."},
        ],
        g_coding_task="Write the PySpark Structured Streaming `from_json` logic splitting valid records into `silver.events` and null/corrupt payloads into `silver.events_dlq`.",
        g_debugging_challenge="At 3 AM, partition 3 lag is 4,000,000 and rising while partitions 0, 1, 2 have lag 0. Name the exact 2 root causes to check first.",
        g_scenario_question="Your streaming job stayed down for 4 days while Kafka retention was 3 days. Walk through your exact gap-recovery runbook.",
        g_interviews=[
            {"q": "What does `acks=all` + `enable.idempotence=true` + `min.insync.replicas=2` guarantee?", "a": "Broker only acknowledges a write after leader + in-sync replicas persist it, and producer sequence IDs prevent duplicates on network retries."},
            {"q": "Explain the Dead-Letter Queue (DLQ) pattern and how you replay it safely.", "a": "Quarantine unparseable/invalid records with raw payload, offset, and error metadata while advancing the main offset. Fix the bug/parser, replay DLQ into the pipeline, and rely on idempotent `event_id` deduplication/MERGE so replays never duplicate data."},
        ],
        g_design_challenge="Design an end-to-end Azure Event Hubs → Databricks Structured Streaming → Delta Silver/Gold architecture with DLQ, watermarks, monitoring, and cold Capture backfill.",
        caif_source_refs=[
            {"path": "backend/app/services/scheduler.py", "why": "Implements persistent checkpointed job execution, dead/failed states, and restart safety inside CAIF."},
        ],
        references=[
            {"title": "Structured Streaming + Kafka Integration Guide", "url": "https://spark.apache.org/docs/latest/structured-streaming-kafka-integration.html", "version": "latest", "verified": "2026-12-28"},
            {"title": "Azure Event Hubs for Apache Kafka", "url": "https://learn.microsoft.com/azure/event-hubs/event-hubs-for-kafka-ecosystem-overview", "version": "current", "verified": "2026-12-28"},
        ],
    ),
]

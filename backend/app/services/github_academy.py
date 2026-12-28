from __future__ import annotations

import base64
import logging
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import Course, CourseLesson, GitHubRepo

logger = logging.getLogger(__name__)

STACK_KEYWORDS = {
    "pyspark": "PySpark",
    "spark": "Apache Spark",
    "databricks": "Databricks",
    "delta": "Delta Lake",
    "merge into": "Delta MERGE",
    "scd": "SCD Type 2",
    "streaming": "Structured Streaming",
    "readstream": "Structured Streaming",
    "writestream": "Structured Streaming",
    "kafka": "Apache Kafka",
    "azure": "Azure",
    "data factory": "Azure Data Factory",
    "adls": "ADLS Gen2",
    "fastapi": "FastAPI",
    "react": "React",
    "sqlalchemy": "SQLAlchemy",
    "pytest": "pytest",
    "pandas": "Pandas",
    "sqlite": "SQLite",
    "postgres": "PostgreSQL",
    "docker": "Docker",
    "airflow": "Apache Airflow",
    "dbt": "dbt",
    "sql": "SQL",
    "incremental": "Incremental Loading",
    "watermark": "Watermarking",
}


class GitHubAcademyService:
    """Inspects real public GitHub repositories via official GitHub REST API
    and builds source-grounded Data Engineering courses, lessons & code demos.
    """

    def __init__(self) -> None:
        self.cfg = get_settings()

    def _headers(self) -> dict[str, str]:
        h = {"Accept": "application/vnd.github+json", "User-Agent": "CreatorAIFactory/1.0"}
        if self.cfg.github_token:
            h["Authorization"] = f"Bearer {self.cfg.github_token}"
        return h

    def sync_repo(self, db: Session, repo: GitHubRepo) -> dict[str, Any]:
        base = f"https://api.github.com/repos/{repo.full_name}"
        try:
            with httpx.Client(timeout=20.0, headers=self._headers()) as client:
                meta_r = client.get(base)
                if meta_r.status_code == 404:
                    raise RuntimeError(f"Repository not found or private: {repo.full_name}")
                if meta_r.status_code == 403:
                    raise RuntimeError("GitHub API rate limit reached (60 req/hr unauthenticated). Add optional GITHUB_TOKEN in .env.")
                meta_r.raise_for_status()
                meta = meta_r.json()
                branch = meta.get("default_branch", "main")

                # README
                readme_text = ""
                rm_r = client.get(f"{base}/readme")
                if rm_r.status_code == 200:
                    encoded = rm_r.json().get("content", "")
                    if encoded:
                        readme_text = base64.b64decode(encoded).decode("utf-8", errors="ignore")

                # File tree (recursive)
                tree_r = client.get(f"{base}/git/trees/{branch}", params={"recursive": "1"})
                paths: list[str] = []
                if tree_r.status_code == 200:
                    for item in tree_r.json().get("tree", []):
                        if item.get("type") == "blob":
                            paths.append(str(item.get("path", "")))

                # Select up to 6 key source files (.py, .sql, .md, .yml) to inspect real code
                interesting = [
                    p for p in paths
                    if any(p.lower().endswith(ext) for ext in (".py", ".sql", ".yaml", ".yml", ".ipynb"))
                    and "node_modules/" not in p
                    and "__pycache__/" not in p
                    and not p.endswith("__init__.py")
                ][:6]

                analyzed_files: list[dict[str, Any]] = []
                combined_corpus = (readme_text + " " + " ".join(paths) + " " + str(meta.get("description") or "")).lower()
                for rel_path in interesting:
                    fr = client.get(f"{base}/contents/{rel_path}", params={"ref": branch})
                    if fr.status_code != 200:
                        continue
                    content_b64 = fr.json().get("content", "")
                    if not content_b64:
                        continue
                    text = base64.b64decode(content_b64).decode("utf-8", errors="ignore")
                    combined_corpus += "\n" + text[:4000].lower()
                    lines = text.splitlines()
                    funcs = [ln.strip() for ln in lines if ln.strip().startswith(("def ", "async def ", "class ", "CREATE TABLE", "MERGE INTO"))][:10]
                    analyzed_files.append({
                        "path": rel_path,
                        "lines": len(lines),
                        "symbols": funcs,
                        "snippet": "\n".join(lines[:28]),
                    })

            detected_stack = sorted({label for kw, label in STACK_KEYWORDS.items() if kw in combined_corpus})

            repo.default_branch = branch
            repo.description = str(meta.get("description") or "")
            repo.primary_language = str(meta.get("language") or "")
            repo.topics = meta.get("topics") or []
            repo.readme_excerpt = readme_text[:3000]
            repo.tree_summary = paths[:120]
            repo.analyzed_files = analyzed_files
            repo.detected_stack = detected_stack
            repo.sync_status = "synced"
            repo.error_message = ""
            repo.last_synced_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(repo)
            return {"ok": True, "repo": repo.full_name, "files_found": len(paths), "files_analyzed": len(analyzed_files), "stack": detected_stack}
        except Exception as exc:
            repo.sync_status = "error"
            repo.error_message = str(exc)[:400]
            db.commit()
            return {"ok": False, "repo": repo.full_name, "error": str(exc)[:400]}

    def build_course_from_repo(self, db: Session, repo: GitHubRepo, language: str = "en") -> Course:
        """Build a structured, source-grounded Data Engineering course from an inspected repo."""
        short_name = repo.full_name.split("/")[-1]
        stack_str = ", ".join(repo.detected_stack[:6]) if repo.detected_stack else (repo.primary_language or "Python")
        course = Course(
            workspace_id=repo.workspace_id,
            repo_id=repo.id,
            title=f"Mastering {short_name.replace('_', ' ').replace('-', ' ').title()}",
            level="beginner_to_advanced",
            language=language,
            description=(
                f"Source-grounded course built directly from {repo.url}. "
                f"Detected stack: {stack_str}. "
                + (repo.description or "Covers real repository architecture, implementation walkthroughs, tests, and interview Q&A.")
            ),
            source_grounded=repo.sync_status == "synced",
            modules_count=0,
        )
        db.add(course)
        db.commit()
        db.refresh(course)

        lessons: list[CourseLesson] = []
        # Module 1: Architecture Overview grounded in README + file tree
        top_files = ", ".join(repo.tree_summary[:10]) if repo.tree_summary else "Sync repository to load real file tree"
        lessons.append(CourseLesson(
            course_id=course.id,
            order_index=1,
            module_name="Module 1: Architecture & Design",
            title=f"End-to-End Architecture of {short_name}",
            learning_objectives=[
                "Explain the business problem solved by the repository",
                "Trace data flow across inspected files and modules",
                "Identify production design choices and technologies used",
            ],
            explanation=(
                (repo.readme_excerpt[:900] if repo.readme_excerpt else f"Repository {repo.full_name} has not been synced yet. Click 'Sync Repo' to fetch live README and source files from GitHub.")
                + f"\n\nKey repository files inspected: {top_files}"
            ),
            source_files=["README.md"] + repo.tree_summary[:5],
            code_snippet=(repo.analyzed_files[0]["snippet"] if repo.analyzed_files else "# Sync repo to pull real source snippet from GitHub"),
            diagram_spec={"nodes": self._infer_diagram_nodes(repo)},
            quiz_questions=[
                {
                    "q": f"Which primary technologies were detected in {short_name}?",
                    "options": [stack_str, "COBOL / Mainframe only", "Pure Static HTML", "Excel Macros only"],
                    "answer_index": 0,
                }
            ],
            exercise_prompt=f"Draw the complete data flow diagram for {short_name} using only files present in the repo tree, noting ingestion, transformation, and output layers.",
            interview_qa=[
                {
                    "q": f"Walk me through the architecture of {short_name} and why you structured it this way.",
                    "a": f"Ground your answer in the actual repository structure ({top_files}) and stack ({stack_str}). Discuss separation of concerns, idempotency, and testing.",
                }
            ],
        ))

        # Module 2+: Real file-by-file code walkthrough lessons
        for idx, af in enumerate(repo.analyzed_files[:4], start=2):
            symbols_txt = ", ".join(af.get("symbols", [])[:5]) or "module-level logic"
            lessons.append(CourseLesson(
                course_id=course.id,
                order_index=idx,
                module_name="Module 2: Source Code Walkthrough",
                title=f"Deep Dive: {af['path']}",
                learning_objectives=[
                    f"Understand line-by-line behavior of {af['path']} ({af['lines']} lines)",
                    f"Analyze key symbols: {symbols_txt}",
                    "Identify edge cases, error handling, and performance optimizations",
                ],
                explanation=f"Real source file from `{repo.full_name}` (`{af['path']}`, {af['lines']} lines). Key definitions found: {symbols_txt}.",
                source_files=[af["path"]],
                code_snippet=af.get("snippet", ""),
                diagram_spec={"nodes": self._infer_diagram_nodes(repo)},
                quiz_questions=[
                    {
                        "q": f"Which file is analyzed in this lesson?",
                        "options": [af["path"], "nonexistent_mock.py"],
                        "answer_index": 0,
                    }
                ],
                exercise_prompt=f"Write a unit test covering an edge case (empty input, null keys, or duplicate records) for `{af['path']}`.",
                interview_qa=[
                    {
                        "q": f"How would you handle retries or late-arriving data in `{af['path']}`?",
                        "a": "Explain idempotent writes, watermark/checkpoint tracking, and schema validation grounded in the actual file logic.",
                    }
                ],
            ))

        # Final Module: Interview Prep & Capstone
        lessons.append(CourseLesson(
            course_id=course.id,
            order_index=len(lessons) + 1,
            module_name="Module 3: Interview Preparation",
            title=f"System Design & Interview Q&A: {short_name}",
            learning_objectives=[
                "Defend architectural trade-offs confidently in interviews",
                "Explain testing, data quality, and failure recovery",
            ],
            explanation=f"Consolidates lessons learned from {repo.full_name} ({stack_str}) into realistic interview scenarios and whiteboard exercises.",
            source_files=[af["path"] for af in repo.analyzed_files[:3]],
            code_snippet="",
            diagram_spec={"nodes": self._infer_diagram_nodes(repo)},
            quiz_questions=[
                {
                    "q": "Why is idempotency essential in batch and streaming data pipelines?",
                    "options": ["So retries do not create duplicate records", "To skip unit tests", "To avoid logging"],
                    "answer_index": 0,
                }
            ],
            exercise_prompt=f"Design a monitoring & alerting checklist for {short_name} covering freshness, row-count drift, schema changes, and cost control.",
            interview_qa=[
                {"q": "How do you prevent duplicate rows when re-running a pipeline?", "a": "Use deterministic natural keys, MERGE/upsert semantics, checkpoint offsets, and run-level audit tables."},
                {"q": "How do you test data pipelines without production side effects?", "a": "Isolate transforms as pure functions, test against small synthetic DataFrames in pytest, and run dry-run validations."},
            ],
        ))

        for lesson in lessons:
            db.add(lesson)
        course.modules_count = len(lessons)
        db.commit()
        db.refresh(course)
        return course

    def _infer_diagram_nodes(self, repo: GitHubRepo) -> list[str]:
        stack = set(s.lower() for s in (repo.detected_stack or []))
        name = repo.full_name.lower()
        if "scd" in name or "scd type 2" in stack:
            return ["Stream Input", "Bronze Raw", "SCD2 MERGE", "Gold Audit"]
        if "micro-batch" in name:
            return ["Data Source", "Micro-Batch", "Transform", "Target Store"]
        if "increment" in name:
            return ["Source Extract", "Watermark", "Upsert Delta", "Analytics"]
        if "datadoctor" in name:
            return ["Dataset Input", "Quality Scan", "AI Diagnosis", "Repair Plan"]
        return ["Source", "Ingest", "Transform", "Serve"]

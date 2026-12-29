from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import AcademyLessonProgress, Base, SimulationAttempt
from app.services.academy_architect_extension import (
    ARCHITECT_CASE_STUDIES,
    CLOUD_EQUIVALENCE_MATRIX,
    MENTOR_ROLES,
    ask_architect_mentor,
    build_learner_portfolio,
    build_live_caif_pipeline_explorer,
    critique_architecture_socratic,
    evaluate_interview_answer,
    get_learning_path_payload,
    list_interview_questions_public,
    list_lab_datasets_public,
)
from app.services.academy_service import AcademyService


def _mem_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_learning_path_cloud_matrix_and_8_case_studies():
    db = _mem_db()
    svc = AcademyService()
    try:
        svc.seed_academy_if_empty(db)
        lp = get_learning_path_payload(db)
        assert len(lp["levels"]) == 6
        assert len(lp["specialist_tracks"]) == 2
        assert len(lp["cloud_equivalence"]) >= 10
        assert len(lp["industry_docs"]) >= 8
        assert len(ARCHITECT_CASE_STUDIES) == 8
        for cs in ARCHITECT_CASE_STUDIES:
            for field in ("nfrs", "hld", "lld", "azure_aws_gcp", "security_governance", "failure_dr", "cost_tradeoffs", "interview_questions"):
                assert cs.get(field), f"Missing {field} on {cs['key']}"
        assert any(r["azure"] == "ADLS Gen2" and r["aws"] == "Amazon S3" for r in CLOUD_EQUIVALENCE_MATRIX)
    finally:
        db.close()


def test_multi_dataset_duckdb_sql_lab_and_readonly_guards():
    svc = AcademyService()
    ds_list = list_lab_datasets_public()
    ds_ids = {d["id"] for d in ds_list}
    assert {"orders", "banking", "iot", "healthcare"}.issubset(ds_ids)

    # All 4 domain datasets execute LIVE with schema metadata
    r_orders = svc.run_sql_lab("EXPLAIN SELECT customer_id, SUM(amount) FROM orders GROUP BY 1", dataset="orders")
    assert r_orders["ok"] is True and r_orders["execution_mode_label"] == "ACTUAL EXECUTION"
    assert any(t["name"] == "orders" for t in r_orders["tables"])

    r_bank = svc.run_sql_lab(
        "SELECT txn_id, date_diff('second', txn_ts, ingest_ts) AS lag_s FROM txn_ledger WHERE date_diff('second', txn_ts, ingest_ts) > 60",
        dataset="banking",
    )
    assert r_bank["ok"] is True and r_bank["row_count"] >= 1

    r_iot = svc.run_sql_lab("SELECT device_id FROM telemetry WHERE temp_c > 90", dataset="iot")
    assert r_iot["ok"] is True and r_iot["rows"] == [["DEV-01"]]

    r_hc = svc.run_sql_lab("SELECT dept, COUNT(*) AS c FROM encounters GROUP BY 1", dataset="healthcare")
    assert r_hc["ok"] is True and r_hc["row_count"] == 3

    # Invalid dataset & destructive queries blocked
    assert svc.run_sql_lab("SELECT 1", dataset="nonexistent")["ok"] is False
    assert svc.run_sql_lab("DROP TABLE orders", dataset="orders")["ok"] is False
    assert svc.run_sql_lab("SELECT * FROM read_csv('x.csv')", dataset="orders")["ok"] is False


def test_caif_live_explorer_read_only_and_honest_gaps():
    db = _mem_db()
    try:
        res = build_live_caif_pipeline_explorer(db)
        assert res["ok"] is True and res["read_only"] is True
        assert len(res["pipeline_stages"]) == 8
        assert res["counts"]["analytics_records"] == 0
        assert any("analytics_records has 0 rows" in g for g in res["honest_gaps"])
        assert any("Kafka" in g for g in res["honest_gaps"])
    finally:
        db.close()


def test_socratic_critique_7_mentor_roles_interviews_and_honest_portfolio():
    db = _mem_db()
    svc = AcademyService()
    try:
        svc.seed_academy_if_empty(db)
        # Socratic critique identifies missing pillars without spoiling full solution
        crit = critique_architecture_socratic("Use Kafka and Bronze/Silver Delta tables", "We pick batch for lower cost", "arch_banking_cdc")
        assert 0 < crit["score"] < 100
        assert "security_governance" in crit["missing_pillars"]
        assert len(crit["guiding_questions"]) == len(crit["missing_pillars"])

        # 11 mentor roles respond offline at ₹0 without exceptions
        assert len(MENTOR_ROLES) == 11
        for r in MENTOR_ROLES:
            ans = ask_architect_mentor(db, r["id"], "How do I design an idempotent SCD2 pipeline?", context_topic="SCD2")
            assert ans["ok"] is True and len(ans["answer"]) > 40

        # Public interview list MUST NOT leak rubric_keywords
        qs = list_interview_questions_public()
        assert len(qs) >= 6
        assert all("rubric_keywords" not in q for q in qs)

        # Merely opening a lesson must NOT inflate any readiness axis
        db.add(AcademyLessonProgress(lesson_slug="m01-l01", module_number=1, status="in_progress"))
        db.commit()
        p_before = build_learner_portfolio(db)
        assert p_before["summary"]["lessons_opened"] == 1
        assert all(ax["score"] == 0.0 for ax in p_before["readiness_axes"])

        # Graded interview submission persists and updates ONLY the interview readiness axis
        ev = evaluate_interview_answer(
            db,
            "int_sql_scd2",
            "Use is_current = true for current state reporting and event_ts BETWEEN valid_from AND valid_to with surrogate keys for point-in-time joins after dedup.",
        )
        assert ev["ok"] is True and ev["score"] >= 60.0
        assert db.query(SimulationAttempt).filter(SimulationAttempt.attempt_type == "interview_practice").count() == 1

        p_after = build_learner_portfolio(db)
        iv_axis = next(ax for ax in p_after["readiness_axes"] if "Interview" in ax["skill"])
        assert iv_axis["score"] == ev["score"]
        quiz_axis = next(ax for ax in p_after["readiness_axes"] if "Quizzes" in ax["skill"])
        assert quiz_axis["score"] == 0.0
    finally:
        db.close()

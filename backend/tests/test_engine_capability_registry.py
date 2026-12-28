from __future__ import annotations

from app.services.engine_capability_registry import (
    EXEC_ACTUAL,
    EXEC_EXTERNAL,
    EXEC_SIM,
    VALID_EXEC_LABELS,
    classify_lab_execution,
    get_engine_capability_registry,
)


def test_registry_covers_all_10_engines_with_honest_labels():
    reg = get_engine_capability_registry(probe_live=False)
    assert reg["duckdb_universal_replacement_allowed"] is False
    assert reg["zero_budget_enforced"] is True

    ids = {e["engine_id"] for e in reg["engines"]}
    expected = {
        "duckdb", "sqlite", "pyspark", "delta_lake",
        "azure_data_factory", "azure_databricks", "kafka_streaming",
        "ollama", "blender_ffmpeg", "free_cloud_resources",
    }
    assert ids == expected

    for e in reg["engines"]:
        assert e["execution_mode_label"] in VALID_EXEC_LABELS
        assert e["required_engine"]
        assert isinstance(e["installed"], bool)
        assert e["hardware_requirements"]
        assert isinstance(e["free_execution_alternatives"], list)
        assert isinstance(e["simulation_available"], bool)
        assert isinstance(e["missing_capabilities"], list)
        assert e["never_substitute_note"]

    duck = next(e for e in reg["engines"] if e["engine_id"] == "duckdb")
    assert duck["execution_mode_label"] == EXEC_ACTUAL
    assert "NEVER" in duck["never_substitute_note"]

    adf = next(e for e in reg["engines"] if e["engine_id"] == "azure_data_factory")
    assert adf["execution_mode_label"] in (EXEC_SIM, EXEC_ACTUAL)


def test_classify_lab_execution_never_mislabels_simulations():
    sql_lbl = classify_lab_execution("sql", module_number=2)
    assert sql_lbl["execution_mode_label"] == EXEC_ACTUAL

    py_lbl = classify_lab_execution("python", module_number=3)
    assert py_lbl["execution_mode_label"] == EXEC_ACTUAL

    spark_lbl = classify_lab_execution("simulation", "spark_skew_aqe", module_number=8)
    assert spark_lbl["execution_mode_label"] == EXEC_SIM
    assert "PySpark" in spark_lbl["honesty_note"]

    adf_lbl = classify_lab_execution("simulation", "adf_watermark_partial_load", module_number=6)
    assert adf_lbl["execution_mode_label"] == EXEC_SIM
    assert "Azure" in adf_lbl["honesty_note"]

    delta_lbl = classify_lab_execution("simulation", "delta_scd2_merge", module_number=9)
    assert delta_lbl["execution_mode_label"] == EXEC_SIM
    assert "NOT real Delta" in delta_lbl["honesty_note"]

    ext_lbl = classify_lab_execution("manual", "", module_number=6)
    assert ext_lbl["execution_mode_label"] == EXEC_EXTERNAL

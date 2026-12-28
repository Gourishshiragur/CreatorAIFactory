from __future__ import annotations

import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.services.tool_registry import ToolRegistryService


def test_tool_registry_api_and_no_pytorch_bloat():
    assert importlib.util.find_spec("torch") is None, "PyTorch should not be installed in lightweight CPU venv."
    client = TestClient(app)
    r = client.get("/api/tools")
    assert r.status_code == 200
    data = r.json()
    assert data["installed_count"] >= 15
    assert data["operational_count"] >= 15
    assert data["deferred_count"] >= 10


def test_tool_registry_real_invocations():
    svc = ToolRegistryService()
    sql_out = svc.validate_sql("SELECT id, COUNT(*) FROM banking_txns GROUP BY 1", dialect="spark")
    assert sql_out["ok"] is True and "banking_txns" in sql_out["tables"]

    py_out = svc.inspect_python_code("class ETL:\n    def extract(self): pass\n    def load(self): pass\n")
    assert py_out["ok"] is True and py_out["classes"] == ["ETL"] and py_out["functions"] == ["extract", "load"]

    mp4 = Path("media/video/ltx_zerogpu_part2_test.mp4")
    if mp4.is_file():
        vqa = svc.analyze_video_visual_qa(mp4)
        assert vqa["ok"] is True and vqa["frames_sampled"] >= 2 and vqa["avg_sharpness"] > 0

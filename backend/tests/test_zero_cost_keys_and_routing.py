from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.providers.registry import TASK_ROUTES
from app.providers.secrets_and_policy import (
    PAID_PROVIDER_IDS,
    ZeroCostPolicy,
    delete_provider_credentials,
    get_secret,
    mask_secret,
    redact_secrets_in_text,
    set_provider_credentials,
)


def test_zero_cost_policy_blocks_paid_providers_and_paid_openrouter_models():
    for pid in PAID_PROVIDER_IDS:
        with pytest.raises(PermissionError):
            ZeroCostPolicy.assert_allowed(pid)
    # Paid OpenRouter models must be hard-blocked!
    with pytest.raises(PermissionError):
        ZeroCostPolicy.assert_allowed("openrouter_free", "openai/gpt-4o")
    with pytest.raises(PermissionError):
        ZeroCostPolicy.assert_allowed("openrouter_free", "anthropic/claude-3.5-sonnet")
    # Verify retired & card-required providers are auto-disabled!
    for auto_disabled in ("github_models_free", "cerebras_free", "together_ai_paid", "deepinfra_paid", "fireworks_paid", "xai_grok_paid"):
        with pytest.raises(PermissionError):
            ZeroCostPolicy.assert_allowed(auto_disabled)
    # Free OpenRouter router & :free models allowed
    ZeroCostPolicy.assert_allowed("openrouter_free", "openrouter/free")
    ZeroCostPolicy.assert_allowed("openrouter_free", "meta-llama/llama-3.2-3b-instruct:free")


def test_encrypted_secret_store_roundtrip_and_no_leak():
    fake_key = "sk-test-secret-value-9876543210"
    try:
        st = set_provider_credentials("sambanova_free", {"SAMBANOVA_API_KEY": fake_key}, enabled=True)
        assert st["configured"] is True
        assert st["verified_date"] == "2026-12-28"
        assert fake_key not in str(st)
        assert st["fields"]["SAMBANOVA_API_KEY"]["masked_hint"] == mask_secret(fake_key)
        assert get_secret("SAMBANOVA_API_KEY") == fake_key
        assert fake_key not in redact_secrets_in_text(f"Error using {fake_key} on API")

        # Verify API endpoint never leaks plaintext key
        client = TestClient(app)
        r = client.get("/api/providers/credentials")
        assert r.status_code == 200
        assert fake_key not in r.text

        # Verify encrypted file on disk contains no plaintext
        from app.config import get_settings
        enc_file = get_settings().storage_dir / "secrets" / "provider_keys.enc"
        assert enc_file.is_file()
        assert fake_key.encode("utf-8") not in enc_file.read_bytes()
    finally:
        delete_provider_credentials("sambanova_free")


def test_task_specific_routing_never_includes_paid_providers():
    assert set(["research", "scriptwriting", "dialogue", "storyboard", "code", "seo", "qa"]).issubset(TASK_ROUTES.keys())
    assert TASK_ROUTES["code"][0] != TASK_ROUTES["storyboard"][0]
    for task, route in TASK_ROUTES.items():
        assert route[-1] == "ollama_local", f"Task '{task}' must fall back to local Ollama"
        assert PAID_PROVIDER_IDS.isdisjoint(route), f"Task '{task}' includes a paid provider!"


def test_enriched_resources_endpoint():
    client = TestClient(app)
    r = client.get("/api/resources")
    assert r.status_code == 200
    data = r.json()
    assert "jobs_summary" in data and "cloud_gpu" in data and "recommended_concurrency" in data
    assert data["recommended_concurrency"] >= 1

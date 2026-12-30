from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from app.config import get_fernet, get_settings

# Providers permanently forbidden under strict ₹0 zero-budget policy.
PAID_PROVIDER_IDS: frozenset[str] = frozenset({
    "gemini_image_paid",
    "gemini_video_paid",
    "lyria_4_api_paid",
    "runway_api",
    "luma_api",
    "kling_api",
    "replicate_api",
    "fal_ai_api",
    "huggingface_inference",
    "suno_udio",
    "cerebras_free",        # Verified 2026-12-28: requires payment card; $5 30-day trial only (no permanent free tier)
    "github_models_free",   # Verified 2026-12-28: officially retired 2026-07-30 (github.blog changelog)
    "together_ai_paid",
    "deepinfra_paid",
    "fireworks_paid",
    "xai_grok_paid",
})

VERIFICATION_DATE = "2026-12-28"

# Provider credential registry: maps provider_id -> env/Settings field name(s) + verification metadata.
MANAGED_CREDENTIALS: dict[str, dict[str, Any]] = {
    "gemini_free": {
        "label": "Google Gemini API (Free Tier)",
        "fields": ["GEMINI_API_KEY"],
        "docs": "https://aistudio.google.com/apikey",
        "card_required": False,
        "verified_date": VERIFICATION_DATE,
        "commercial_safe": True,
    },
    "groq_free": {
        "label": "Groq Cloud (Free Plan — 30 RPM / 1K RPD / 200K TPD)",
        "fields": ["GROQ_API_KEY"],
        "docs": "https://console.groq.com/keys",
        "card_required": False,
        "verified_date": VERIFICATION_DATE,
        "commercial_safe": True,
    },
    "openrouter_free": {
        "label": "OpenRouter (:free / openrouter/free ONLY — 20 RPM / 50 RPD)",
        "fields": ["OPENROUTER_API_KEY"],
        "docs": "https://openrouter.ai/keys",
        "card_required": False,
        "verified_date": VERIFICATION_DATE,
        "commercial_safe": True,
    },
    "cloudflare_workers_ai": {
        "label": "Cloudflare Workers AI (10k Neurons/day, resets 00:00 UTC)",
        "fields": ["CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN"],
        "docs": "https://dash.cloudflare.com/profile/api-tokens",
        "card_required": False,
        "verified_date": VERIFICATION_DATE,
        "commercial_safe": True,
    },
    "mistral_free": {
        "label": "Mistral La Plateforme (Free Experiment Mode — ~1 RPS)",
        "fields": ["MISTRAL_API_KEY"],
        "docs": "https://console.mistral.ai/api-keys",
        "card_required": False,
        "verified_date": VERIFICATION_DATE,
        "commercial_safe": True,
    },
    "sambanova_free": {
        "label": "SambaNova Cloud (Free Tier — 20 RPM / 20 RPD / 200K TPD)",
        "fields": ["SAMBANOVA_API_KEY"],
        "docs": "https://cloud.sambanova.ai/apis",
        "card_required": False,
        "verified_date": VERIFICATION_DATE,
        "commercial_safe": True,
    },
    "nvidia_free": {
        "label": "NVIDIA NIM Free Prototyping (Non-Commercial Dev Only)",
        "fields": ["NVIDIA_API_KEY"],
        "docs": "https://build.nvidia.com",
        "card_required": False,
        "verified_date": VERIFICATION_DATE,
        "commercial_safe": False,
    },
    "cohere_free": {
        "label": "Cohere Trial Key (Non-Commercial — 20 RPM / 1K calls/mo)",
        "fields": ["COHERE_API_KEY"],
        "docs": "https://dashboard.cohere.com/api-keys",
        "card_required": False,
        "verified_date": VERIFICATION_DATE,
        "commercial_safe": False,
    },
    "hf_zerogpu_video": {
        "label": "Hugging Face Free Read Token (Boosts ZeroGPU Cap)",
        "fields": ["HF_TOKEN"],
        "docs": "https://huggingface.co/settings/tokens",
        "card_required": False,
        "verified_date": VERIFICATION_DATE,
        "commercial_safe": True,
    },
    "pexels_api": {
        "label": "Pexels Free Stock API",
        "fields": ["PEXELS_API_KEY"],
        "docs": "https://www.pexels.com/api/",
        "card_required": False,
        "verified_date": VERIFICATION_DATE,
        "commercial_safe": True,
    },
    "pixabay_api": {
        "label": "Pixabay Free Stock API",
        "fields": ["PIXABAY_API_KEY"],
        "docs": "https://pixabay.com/api/docs/",
        "card_required": False,
        "verified_date": VERIFICATION_DATE,
        "commercial_safe": True,
    },
    "colab_open_video": {
        "label": "Free Self-Hosted GPU Worker (Colab T4 / Kaggle T4x2 — Wan 2.2 / LTX / FramePack)",
        "fields": ["COLAB_VIDEO_API_URL"],
        "docs": "https://github.com/Wan-Video/Wan2.2",
        "card_required": False,
        "verified_date": VERIFICATION_DATE,
        "commercial_safe": True,
    },
    "kaggle_batch_gpu": {
        "label": "Kaggle Free Dual-T4 Batch GPU (~30 hrs/wk, no card, official API)",
        "fields": ["KAGGLE_USERNAME", "KAGGLE_KEY"],
        "docs": "https://www.kaggle.com/docs/api",
        "card_required": False,
        "verified_date": VERIFICATION_DATE,
        "commercial_safe": True,
    },
}


class ZeroCostPolicy:
    """Central backend-enforced ₹0 guard blocking paid providers, credits, or paid model IDs."""

    @staticmethod
    def assert_allowed(provider_id: str, model_id: str = "") -> None:
        cfg = get_settings()
        if not cfg.caif_zero_budget_mode or cfg.caif_allow_paid_providers:
            raise PermissionError("CAIF safety violation: zero-budget mode must remain enabled.")
        if provider_id in PAID_PROVIDER_IDS:
            raise PermissionError(f"Blocked by ZeroCostPolicy (₹0): provider '{provider_id}' requires payment/credits.")
        if provider_id == "openrouter_free":
            mid = (model_id or cfg.openrouter_free_model or "").strip()
            if mid != "openrouter/free" and not mid.endswith(":free"):
                raise PermissionError(
                    f"Blocked by ZeroCostPolicy (₹0): OpenRouter model '{mid}' is not a free model "
                    "(must be 'openrouter/free' or end with ':free')."
                )


def _store_path() -> Path:
    cfg = get_settings()
    d = cfg.storage_dir / "secrets"
    d.mkdir(parents=True, exist_ok=True)
    return d / "provider_keys.enc"


def _load_raw_store() -> dict[str, Any]:
    path = _store_path()
    if not path.is_file():
        return {"secrets": {}, "enabled": {}}
    try:
        token = path.read_bytes()
        raw = get_fernet().decrypt(token).decode("utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            return {"secrets": {}, "enabled": {}}
        data.setdefault("secrets", {})
        data.setdefault("enabled", {})
        return data
    except Exception:
        return {"secrets": {}, "enabled": {}}


def _save_raw_store(data: dict[str, Any]) -> None:
    path = _store_path()
    payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
    encrypted = get_fernet().encrypt(payload)
    path.write_bytes(encrypted)


def mask_secret(val: str) -> str:
    clean = (val or "").strip()
    if not clean:
        return ""
    if len(clean) <= 6:
        return "•" * len(clean)
    return f"••••{clean[-4:]}"


def redact_secrets_in_text(text: str) -> str:
    if not text:
        return ""
    store = _load_raw_store()
    out = str(text)
    for sec in store.get("secrets", {}).values():
        s = str(sec or "").strip()
        if len(s) >= 6 and s in out:
            out = out.replace(s, "[REDACTED]")
    out = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]{8,}", r"\1[REDACTED]", out, flags=re.IGNORECASE)
    out = re.sub(r"(key=)[A-Za-z0-9._\-]{8,}", r"\1[REDACTED]", out, flags=re.IGNORECASE)
    return out


def get_secret(field_name: str) -> str:
    """Resolve secret from encrypted local store first, then environment/.env Settings."""
    store = _load_raw_store()
    val = str(store.get("secrets", {}).get(field_name) or "").strip()
    if val:
        return val
    env_val = os.getenv(field_name, "").strip()
    if env_val:
        return env_val
    cfg = get_settings()
    return str(getattr(cfg, field_name.lower(), "") or "").strip()


def is_provider_enabled(provider_id: str) -> bool:
    if provider_id in PAID_PROVIDER_IDS:
        return False
    store = _load_raw_store()
    flags = store.get("enabled", {})
    if provider_id in flags:
        return bool(flags[provider_id])
    return True


def set_provider_credentials(
    provider_id: str,
    values: dict[str, str] | None = None,
    enabled: bool | None = None,
) -> dict[str, Any]:
    if provider_id in PAID_PROVIDER_IDS:
        raise PermissionError(f"Cannot store credentials for paid-disabled provider '{provider_id}'.")
    if provider_id not in MANAGED_CREDENTIALS:
        raise ValueError(f"Unknown managed provider '{provider_id}'.")
    store = _load_raw_store()
    allowed_fields = set(MANAGED_CREDENTIALS[provider_id]["fields"])
    if values:
        for k, v in values.items():
            if k in allowed_fields and str(v or "").strip():
                store["secrets"][k] = str(v).strip()
    if enabled is not None:
        store["enabled"][provider_id] = bool(enabled)
    _save_raw_store(store)
    return get_provider_credential_status(provider_id)


def delete_provider_credentials(provider_id: str) -> dict[str, Any]:
    if provider_id not in MANAGED_CREDENTIALS:
        raise ValueError(f"Unknown managed provider '{provider_id}'.")
    store = _load_raw_store()
    for field in MANAGED_CREDENTIALS[provider_id]["fields"]:
        store["secrets"].pop(field, None)
    _save_raw_store(store)
    return get_provider_credential_status(provider_id)


def get_provider_credential_status(provider_id: str) -> dict[str, Any]:
    meta = MANAGED_CREDENTIALS[provider_id]
    store = _load_raw_store()
    fields_status: dict[str, dict[str, Any]] = {}
    all_set = True
    for field in meta["fields"]:
        enc_val = str(store.get("secrets", {}).get(field) or "").strip()
        env_val = str(os.getenv(field, "") or getattr(get_settings(), field.lower(), "") or "").strip()
        eff = enc_val or env_val
        if not eff:
            all_set = False
        fields_status[field] = {
            "configured": bool(eff),
            "masked_hint": mask_secret(eff),
            "source": "encrypted_store" if enc_val else ("env" if env_val else "none"),
        }
    return {
        "provider_id": provider_id,
        "label": meta["label"],
        "docs": meta["docs"],
        "card_required": meta["card_required"],
        "verified_date": meta.get("verified_date", VERIFICATION_DATE),
        "commercial_safe": meta.get("commercial_safe", True),
        "enabled": is_provider_enabled(provider_id),
        "configured": all_set,
        "fields": fields_status,
    }


def list_all_credential_statuses() -> list[dict[str, Any]]:
    return [get_provider_credential_status(pid) for pid in MANAGED_CREDENTIALS]

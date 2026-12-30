from __future__ import annotations

import importlib.util
import logging
import time
from typing import Any


def _module_installed(name: str) -> bool:
    return importlib.util.find_spec(name) is not None

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.providers.base import ProviderDescriptor, is_in_cooldown, record_provider_call
from app.providers.secrets_and_policy import (
    ZeroCostPolicy,
    get_secret,
    is_provider_enabled,
    redact_secrets_in_text,
)

logger = logging.getLogger(__name__)

# Task-specific free LLM routing priorities (verified 2026-12-28, zero card-required/retired providers, always ending in local Ollama).
TASK_ROUTES: dict[str, list[str]] = {
    "research": ["gemini_free", "groq_free", "mistral_free", "sambanova_free", "openrouter_free", "cloudflare_workers_ai", "nvidia_free", "cohere_free", "ollama_local"],
    "scriptwriting": ["gemini_free", "mistral_free", "sambanova_free", "groq_free", "openrouter_free", "nvidia_free", "cloudflare_workers_ai", "cohere_free", "ollama_local"],
    "story": ["gemini_free", "mistral_free", "sambanova_free", "openrouter_free", "nvidia_free", "groq_free", "cloudflare_workers_ai", "cohere_free", "ollama_local"],
    "dialogue": ["gemini_free", "mistral_free", "groq_free", "sambanova_free", "openrouter_free", "nvidia_free", "cloudflare_workers_ai", "cohere_free", "ollama_local"],
    "storyboard": ["groq_free", "sambanova_free", "cloudflare_workers_ai", "gemini_free", "mistral_free", "openrouter_free", "nvidia_free", "ollama_local"],
    "code": ["gemini_free", "sambanova_free", "mistral_free", "groq_free", "nvidia_free", "cloudflare_workers_ai", "openrouter_free", "cohere_free", "ollama_local"],
    "seo": ["groq_free", "cloudflare_workers_ai", "openrouter_free", "gemini_free", "mistral_free", "sambanova_free", "nvidia_free", "ollama_local"],
    "qa": ["groq_free", "gemini_free", "mistral_free", "sambanova_free", "cloudflare_workers_ai", "openrouter_free", "nvidia_free", "ollama_local"],
    "default": ["gemini_free", "groq_free", "mistral_free", "sambanova_free", "cloudflare_workers_ai", "openrouter_free", "nvidia_free", "cohere_free", "ollama_local"],
}


class LLMResult:
    def __init__(self, text: str, provider_id: str, model: str, mode: str, raw: dict | None = None):
        self.text = text
        self.provider_id = provider_id
        self.model = model
        self.mode = mode  # llm_ollama, llm_cloud
        self.raw = raw or {}


class LLMRouter:
    """Task-aware free LLM router backed by encrypted local secrets & central ZeroCostPolicy.

    Never silently falls back to paid providers or paid model IDs.
    """

    def list_ollama_models(self) -> tuple[bool, list[str], str]:
        cfg = get_settings()
        try:
            with httpx.Client(timeout=2.5) as client:
                r = client.get(f"{cfg.caif_ollama_base_url.rstrip('/')}/api/tags")
                r.raise_for_status()
                models = [m.get("name", "") for m in r.json().get("models", []) if m.get("name")]
                return True, models, ""
        except Exception as exc:
            return False, [], str(exc)

    def _call_ollama(self, prompt: str, system: str, model: str | None = None, db: Session | None = None) -> LLMResult:
        ZeroCostPolicy.assert_allowed("ollama_local")
        cfg = get_settings()
        target_model = model or cfg.caif_ollama_default_model
        payload: dict[str, Any] = {
            "model": target_model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.6, "num_predict": 900},
        }
        if system:
            payload["system"] = system
        with httpx.Client(timeout=120.0) as client:
            r = client.post(f"{cfg.caif_ollama_base_url.rstrip('/')}/api/generate", json=payload)
            r.raise_for_status()
            data = r.json()
        if db:
            record_provider_call(db, "ollama_local", "llm", units=1.0, status_code=r.status_code)
        return LLMResult(text=data.get("response", "").strip(), provider_id="ollama_local", model=target_model, mode="llm_ollama", raw=data)

    def _call_openai_compat(
        self,
        provider_id: str,
        endpoint_url: str,
        api_key: str,
        model_id: str,
        prompt: str,
        system: str,
        extra_headers: dict[str, str] | None = None,
        max_tokens: int = 900,
        timeout: float = 45.0,
        db: Session | None = None,
    ) -> LLMResult:
        ZeroCostPolicy.assert_allowed(provider_id, model_id)
        if not api_key:
            raise RuntimeError(f"{provider_id} API key not configured")
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        headers = {"Authorization": f"Bearer {api_key}", **(extra_headers or {})}
        last_err = ""
        for attempt in range(2):
            with httpx.Client(timeout=timeout) as client:
                r = client.post(endpoint_url, headers=headers, json={"model": model_id, "messages": messages, "temperature": 0.6, "max_tokens": max_tokens})
                rem = {
                    "remaining_requests": r.headers.get("x-ratelimit-remaining-requests"),
                    "remaining_tokens": r.headers.get("x-ratelimit-remaining-tokens"),
                }
                if r.status_code in (402, 429, 413):
                    last_err = f"{provider_id} free quota/rate limit (HTTP {r.status_code})"
                    if r.status_code == 429 and attempt == 0:
                        time.sleep(1.2)
                        continue
                    if db:
                        record_provider_call(db, provider_id, "llm", error=last_err, status_code=r.status_code, cooldown_seconds=120, remaining_headers=rem)
                    raise RuntimeError(last_err)
                r.raise_for_status()
                data = r.json()
            text = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
            if db:
                record_provider_call(db, provider_id, "llm", units=1.0, status_code=r.status_code, remaining_headers=rem)
            return LLMResult(text=text, provider_id=provider_id, model=model_id, mode="llm_cloud", raw=data)
        raise RuntimeError(last_err or f"{provider_id} failed")

    def _call_gemini(self, prompt: str, system: str, db: Session | None = None) -> LLMResult:
        cfg = get_settings()
        key = get_secret("GEMINI_API_KEY")
        ZeroCostPolicy.assert_allowed("gemini_free", cfg.gemini_free_model)
        if not key:
            raise RuntimeError("GEMINI_API_KEY not configured")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{cfg.gemini_free_model}:generateContent"
        contents = [{"role": "user", "parts": [{"text": f"{system}\n\n{prompt}" if system else prompt}]}]
        with httpx.Client(timeout=60.0) as client:
            r = client.post(url, params={"key": key}, json={"contents": contents})
            if r.status_code == 429:
                if db:
                    record_provider_call(db, "gemini_free", "llm", error="HTTP 429 quota/rate limit", status_code=429, cooldown_seconds=120)
                raise RuntimeError("Gemini free-tier quota/rate limit reached (HTTP 429)")
            r.raise_for_status()
            data = r.json()
        text = data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "").strip()
        if db:
            record_provider_call(db, "gemini_free", "llm", units=1.0, status_code=r.status_code)
        return LLMResult(text=text, provider_id="gemini_free", model=cfg.gemini_free_model, mode="llm_cloud", raw=data)

    def _call_groq(self, prompt: str, system: str, db: Session | None = None) -> LLMResult:
        cfg = get_settings()
        return self._call_openai_compat(
            "groq_free", "https://api.groq.com/openai/v1/chat/completions",
            get_secret("GROQ_API_KEY"), cfg.groq_free_model, prompt, system, db=db,
        )

    def _call_openrouter_free(self, prompt: str, system: str, db: Session | None = None) -> LLMResult:
        cfg = get_settings()
        return self._call_openai_compat(
            "openrouter_free", "https://openrouter.ai/api/v1/chat/completions",
            get_secret("OPENROUTER_API_KEY"), cfg.openrouter_free_model, prompt, system,
            extra_headers={"X-Title": "Creator AI Factory"}, max_tokens=800, db=db,
        )

    def _call_cloudflare(self, prompt: str, system: str, db: Session | None = None) -> LLMResult:
        cfg = get_settings()
        acct_id = get_secret("CLOUDFLARE_ACCOUNT_ID")
        token = get_secret("CLOUDFLARE_API_TOKEN")
        ZeroCostPolicy.assert_allowed("cloudflare_workers_ai", cfg.cloudflare_text_model)
        if not acct_id or not token:
            raise RuntimeError("Cloudflare Workers AI credentials not configured")
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        url = f"https://api.cloudflare.com/client/v4/accounts/{acct_id}/ai/run/{cfg.cloudflare_text_model}"
        with httpx.Client(timeout=60.0) as client:
            r = client.post(url, headers={"Authorization": f"Bearer {token}"}, json={"messages": messages})
            if r.status_code == 429:
                if db:
                    record_provider_call(db, "cloudflare_workers_ai", "llm", error="HTTP 429 daily neurons exhausted", status_code=429, cooldown_seconds=3600)
                raise RuntimeError("Cloudflare free neuron quota exhausted (HTTP 429)")
            r.raise_for_status()
            data = r.json()
        text = data.get("result", {}).get("response", "").strip()
        if db:
            record_provider_call(db, "cloudflare_workers_ai", "llm", units=1.0, status_code=r.status_code)
        return LLMResult(text=text, provider_id="cloudflare_workers_ai", model=cfg.cloudflare_text_model, mode="llm_cloud", raw=data)

    def _call_nvidia(self, prompt: str, system: str, db: Session | None = None) -> LLMResult:
        cfg = get_settings()
        return self._call_openai_compat(
            "nvidia_free", "https://integrate.api.nvidia.com/v1/chat/completions",
            get_secret("NVIDIA_API_KEY"), cfg.nvidia_free_model, prompt, system, db=db,
        )

    def _call_cerebras(self, prompt: str, system: str, db: Session | None = None) -> LLMResult:
        cfg = get_settings()
        return self._call_openai_compat(
            "cerebras_free", "https://api.cerebras.ai/v1/chat/completions",
            get_secret("CEREBRAS_API_KEY"), cfg.cerebras_free_model, prompt, system, db=db,
        )

    def _call_mistral(self, prompt: str, system: str, db: Session | None = None) -> LLMResult:
        cfg = get_settings()
        return self._call_openai_compat(
            "mistral_free", "https://api.mistral.ai/v1/chat/completions",
            get_secret("MISTRAL_API_KEY"), cfg.mistral_free_model, prompt, system, db=db,
        )

    def _call_sambanova(self, prompt: str, system: str, db: Session | None = None) -> LLMResult:
        cfg = get_settings()
        return self._call_openai_compat(
            "sambanova_free", "https://api.sambanova.ai/v1/chat/completions",
            get_secret("SAMBANOVA_API_KEY"), cfg.sambanova_free_model, prompt, system, db=db,
        )

    def _call_cohere(self, prompt: str, system: str, db: Session | None = None) -> LLMResult:
        cfg = get_settings()
        return self._call_openai_compat(
            "cohere_free", "https://api.cohere.ai/compatibility/v1/chat/completions",
            get_secret("COHERE_API_KEY"), cfg.cohere_free_model, prompt, system, db=db,
        )

    def _dispatch_provider(self, pid: str, prompt: str, system: str, db: Session | None = None) -> LLMResult | None:
        if not is_provider_enabled(pid):
            return None
        if pid == "gemini_free" and get_secret("GEMINI_API_KEY"):
            return self._call_gemini(prompt, system, db=db)
        if pid == "groq_free" and get_secret("GROQ_API_KEY"):
            return self._call_groq(prompt, system, db=db)
        if pid == "cloudflare_workers_ai" and get_secret("CLOUDFLARE_ACCOUNT_ID") and get_secret("CLOUDFLARE_API_TOKEN"):
            return self._call_cloudflare(prompt, system, db=db)
        if pid == "openrouter_free" and get_secret("OPENROUTER_API_KEY"):
            return self._call_openrouter_free(prompt, system, db=db)
        if pid == "nvidia_free" and get_secret("NVIDIA_API_KEY"):
            return self._call_nvidia(prompt, system, db=db)
        if pid == "mistral_free" and get_secret("MISTRAL_API_KEY"):
            return self._call_mistral(prompt, system, db=db)
        if pid == "sambanova_free" and get_secret("SAMBANOVA_API_KEY"):
            return self._call_sambanova(prompt, system, db=db)
        if pid == "cohere_free" and get_secret("COHERE_API_KEY"):
            return self._call_cohere(prompt, system, db=db)
        if pid == "ollama_local":
            online, models, err = self.list_ollama_models()
            if not online:
                raise RuntimeError(f"ollama_local offline ({err[:80]})")
            cfg = get_settings()
            chosen = cfg.caif_ollama_default_model if cfg.caif_ollama_default_model in models else (models[0] if models else cfg.caif_ollama_default_model)
            return self._call_ollama(prompt, system, model=chosen, db=db)
        return None

    def test_provider_connection(self, provider_id: str, db: Session | None = None) -> dict[str, Any]:
        """Safe live connection ping (redacts secrets; blocks paid providers via ZeroCostPolicy)."""
        try:
            ZeroCostPolicy.assert_allowed(provider_id)
            if provider_id == "hf_zerogpu_video":
                from gradio_client import Client
                cfg = get_settings()
                tok = get_secret("HF_TOKEN") or None
                Client(cfg.hf_video_space_id, token=tok, verbose=False)
                return {"ok": True, "provider_id": provider_id, "message": f"Connected to {cfg.hf_video_space_id} ({'authenticated HF_TOKEN' if tok else 'anonymous free tier'})."}
            res = self._dispatch_provider(provider_id, "Reply with the single word OK.", "", db=db)
            if res is None:
                return {"ok": False, "provider_id": provider_id, "error": "Provider not configured or disabled."}
            return {"ok": True, "provider_id": provider_id, "model": res.model, "sample": res.text[:40]}
        except Exception as exc:
            return {"ok": False, "provider_id": provider_id, "error": redact_secrets_in_text(str(exc))[:260]}

    def generate(
        self,
        prompt: str,
        system: str = "",
        db: Session | None = None,
        prefer_local: bool = False,
        task: str = "default",
    ) -> LLMResult:
        base_order = list(TASK_ROUTES.get(task, TASK_ROUTES["default"]))
        if prefer_local:
            order = ["ollama_local"] + [p for p in base_order if p != "ollama_local"]
        else:
            order = base_order
        errors: list[str] = []
        for pid in order:
            if not is_provider_enabled(pid):
                continue
            if db:
                cooling, until = is_in_cooldown(db, pid)
                if cooling:
                    errors.append(f"{pid}: cooling down until {until.isoformat() if until else 'soon'}")
                    continue
            try:
                out = self._dispatch_provider(pid, prompt, system, db=db)
                if out is not None:
                    return out
            except Exception as exc:
                safe_err = redact_secrets_in_text(str(exc))
                logger.warning("LLM provider %s failed: %s", pid, safe_err)
                errors.append(f"{pid}: {safe_err[:120]}")
                continue
        raise RuntimeError("No eligible free LLM provider available. " + " | ".join(errors))


def get_provider_catalog(db: Session | None = None) -> list[ProviderDescriptor]:
    cfg = get_settings()
    router = LLMRouter()
    ollama_up, ollama_models, ollama_err = router.list_ollama_models()
    ffmpeg_ok = bool(cfg.resolve_ffmpeg())
    blender_path = cfg.resolve_blender()
    from app.services.animator_3d import detect_blender_extensions
    bl_ext = detect_blender_extensions() if blender_path else {"mpfb2": False, "moveset": False, "camera_humanizer": False, "all_detected": []}
    bl_ext_label = ", ".join(k for k in ("MPFB2", "Moveset Free", "Camera Humanizer") if bl_ext.get({"MPFB2": "mpfb2", "Moveset Free": "moveset", "Camera Humanizer": "camera_humanizer"}[k]))

    def _status_with_cooldown(pid: str, configured: bool) -> tuple[str, str]:
        if not is_provider_enabled(pid):
            return "disabled_by_user", "Disabled in Provider Management."
        if db:
            cooling, until = is_in_cooldown(db, pid)
            if cooling:
                return "quota_exceeded", f"Cooldown until {until.isoformat() if until else 'later'}"
        return ("available" if configured else "not_configured"), ""

    g_ok = bool(get_secret("GEMINI_API_KEY"))
    gr_ok = bool(get_secret("GROQ_API_KEY"))
    or_ok = bool(get_secret("OPENROUTER_API_KEY"))
    cf_ok = bool(get_secret("CLOUDFLARE_ACCOUNT_ID") and get_secret("CLOUDFLARE_API_TOKEN"))
    nv_ok = bool(get_secret("NVIDIA_API_KEY"))
    ms_ok = bool(get_secret("MISTRAL_API_KEY"))
    sn_ok = bool(get_secret("SAMBANOVA_API_KEY"))
    co_ok = bool(get_secret("COHERE_API_KEY"))
    px_ok = bool(get_secret("PEXELS_API_KEY"))
    pb_ok = bool(get_secret("PIXABAY_API_KEY"))

    g_st, g_rsn = _status_with_cooldown("gemini_free", g_ok)
    gr_st, gr_rsn = _status_with_cooldown("groq_free", gr_ok)
    or_st, or_rsn = _status_with_cooldown("openrouter_free", or_ok)
    cf_st, cf_rsn = _status_with_cooldown("cloudflare_workers_ai", cf_ok)
    nv_st, nv_rsn = _status_with_cooldown("nvidia_free", nv_ok)
    ms_st, ms_rsn = _status_with_cooldown("mistral_free", ms_ok)
    sn_st, sn_rsn = _status_with_cooldown("sambanova_free", sn_ok)
    co_st, co_rsn = _status_with_cooldown("cohere_free", co_ok)

    vdate = "2026-12-28"
    return [
        # --- LLM (Verified 2026-12-28: Local Ollama + 8 Verified No-Card Free APIs; Retired/Card-Required Disabled) ---
        ProviderDescriptor("ollama_local", "Ollama (Local CPU Fallback)", "llm", "local_oss", False, False, True, is_provider_enabled("ollama_local"), "available" if ollama_up else "offline", None, "3B models recommended on 16 GiB RAM laptop (llama3.2:3b, qwen2.5:3b). Offline fallback.", "https://ollama.com", "" if ollama_up else f"Ollama server not running: {ollama_err[:80]}", {"models": ollama_models, "default_model": cfg.caif_ollama_default_model, "verified_date": vdate}),
        ProviderDescriptor("gemini_free", "Google Gemini API (Free Tier)", "llm", "limited_free", False, False, True, g_ok and is_provider_enabled("gemini_free"), g_st, 250, "Verified 2026-12-28: No card required. Flash free tier; inputs may improve Google products.", "https://ai.google.dev/gemini-api/docs/rate-limits", g_rsn or ("Add GEMINI_API_KEY securely below" if not g_ok else ""), {"model": cfg.gemini_free_model, "verified_date": vdate}),
        ProviderDescriptor("gemini_free_tts", "Google AI Studio TTS (gemini-3.8-flash-tts)", "tts", "limited_free", False, False, True, g_ok and is_provider_enabled("gemini_free"), g_st, 100, "Verified 2026-12-28: Free tier (no card) via v1beta. Studio-grade expressive speech, inline tags (<sigh>, <short pause>), multi-speaker dialogue, 100+ languages incl. Hindi. Free-tier inputs may improve Google products. Auto-falls back to Piper.", "https://ai.google.dev/gemini-api/docs/speech-generation", g_rsn or ("Add GEMINI_API_KEY securely below (aistudio.google.com/apikey)" if not g_ok else ""), {"model": "gemini-3.8-flash-tts", "api_version": "v1beta", "multi_speaker": True, "verified_date": vdate}),
        ProviderDescriptor("gemini_free_lite_tts", "Google AI Studio TTS Lite (gemini-3.8-flash-lite-tts)", "tts", "limited_free", False, False, True, g_ok and is_provider_enabled("gemini_free"), g_st, 250, "Verified 2026-12-28: Free tier (no card) via v1beta. Drop-in schema compatible, high-efficiency voice generation. Auto-falls back to Piper.", "https://ai.google.dev/gemini-api/docs/speech-generation", g_rsn or ("Add GEMINI_API_KEY securely below (aistudio.google.com/apikey)" if not g_ok else ""), {"model": "gemini-3.8-flash-lite-tts", "api_version": "v1beta", "verified_date": vdate}),
        ProviderDescriptor("groq_free", "Groq Cloud (Free Plan)", "llm", "limited_free", False, False, True, gr_ok and is_provider_enabled("groq_free"), gr_st, 1000, "Verified 2026-12-28: No card. 30 RPM, 1K RPD, 8K TPM, 200K TPD per org.", "https://console.groq.com/docs/rate-limits", gr_rsn or ("Add GROQ_API_KEY securely below" if not gr_ok else ""), {"model": cfg.groq_free_model, "verified_date": vdate}),
        ProviderDescriptor("openrouter_free", "OpenRouter (openrouter/free & :free ONLY)", "llm", "limited_free", False, False, True, or_ok and is_provider_enabled("openrouter_free"), or_st, 50, "Verified 2026-12-28: No card. 20 RPM, 50 RPD unfunded. Paid models hard-blocked by ZeroCostPolicy.", "https://openrouter.ai/docs/api-reference/limits", or_rsn or ("Add OPENROUTER_API_KEY securely below" if not or_ok else ""), {"model": cfg.openrouter_free_model, "verified_date": vdate}),
        ProviderDescriptor("cloudflare_workers_ai", "Cloudflare Workers AI (Text + FLUX)", "llm", "limited_free", False, False, True, cf_ok and is_provider_enabled("cloudflare_workers_ai"), cf_st, 10000, "Verified 2026-12-28: No card. 10,000 Neurons/day free (resets 00:00 UTC).", "https://developers.cloudflare.com/workers-ai/platform/pricing/", cf_rsn or ("Add Cloudflare ID + Token securely below" if not cf_ok else ""), {"text_model": cfg.cloudflare_text_model, "image_model": cfg.cloudflare_image_model, "verified_date": vdate}),
        ProviderDescriptor("mistral_free", "Mistral La Plateforme (Experiment Free)", "llm", "limited_free", False, False, True, ms_ok and is_provider_enabled("mistral_free"), ms_st, 500, "Verified 2026-12-28: No card. Experiment mode (~1 RPS, no automatic overages).", "https://docs.mistral.ai/admin/user-management-finops/tier", ms_rsn or ("Add MISTRAL_API_KEY securely below" if not ms_ok else ""), {"model": cfg.mistral_free_model, "verified_date": vdate}),
        ProviderDescriptor("sambanova_free", "SambaNova Cloud (Free Tier)", "llm", "limited_free", False, False, True, sn_ok and is_provider_enabled("sambanova_free"), sn_st, 20, "Verified 2026-12-28: No card. 20 RPM, 20 RPD, 200K TPD per model.", "https://cloud.sambanova.ai", sn_rsn or ("Add SAMBANOVA_API_KEY securely below" if not sn_ok else ""), {"model": cfg.sambanova_free_model, "verified_date": vdate}),
        ProviderDescriptor("nvidia_free", "NVIDIA NIM Free Prototyping", "llm", "limited_free", False, False, False, nv_ok and is_provider_enabled("nvidia_free"), nv_st, 1000, "Verified 2026-12-28: No card. Dynamic RPM; non-commercial dev/proto only.", "https://docs.api.nvidia.com/nim/reference/llm-apis", nv_rsn or ("Add NVIDIA_API_KEY securely below" if not nv_ok else ""), {"model": cfg.nvidia_free_model, "verified_date": vdate}),
        ProviderDescriptor("cohere_free", "Cohere Trial Key (Non-Commercial)", "llm", "limited_free", False, False, False, co_ok and is_provider_enabled("cohere_free"), co_st, 33, "Verified 2026-12-28: No card. 20 RPM, 1,000 calls/mo. STRICTLY NON-COMMERCIAL.", "https://cohere.com/pricing", co_rsn or ("Add COHERE_API_KEY securely below" if not co_ok else ""), {"model": cfg.cohere_free_model, "verified_date": vdate}),
        ProviderDescriptor("cerebras_free", "Cerebras Inference (Auto-Disabled: Card Required)", "llm", "paid_only_disabled", True, False, False, False, "disabled_paid", 0, "Verified 2026-12-28: Requires verified payment method; $5 30-day trial only (no permanent free tier).", "https://inference-docs.cerebras.ai/support/rate-limits", "Auto-disabled: payment method required / trial-only (₹0 policy).", {"verified_date": vdate}),
        ProviderDescriptor("github_models_free", "GitHub Models (Auto-Disabled: Retired 2026-07-30)", "llm", "paid_only_disabled", True, False, False, False, "disabled_paid", 0, "Verified 2026-12-28: Officially shut down on 2026-07-30.", "https://github.blog/changelog/2026-07-30-github-models-is-now-retired/", "Auto-disabled: service retired 2026-07-30.", {"verified_date": vdate}),
        ProviderDescriptor("sarvam_ai_trial", "Sarvam AI Indic (One-Time Credits Only)", "tts", "trial_only_disabled", True, False, False, False, "disabled_paid", 0, "Verified 2026-12-28: Hindi/Kannada Bulbul TTS & LLMs use one-time signup credits only (no permanent free tier).", "https://www.sarvam.ai", "Auto-disabled: one-time trial credits only (not permanent free).", {"verified_date": vdate}),
        ProviderDescriptor("huggingface_inference", "Hugging Face Inference Providers", "llm", "paid_only_disabled", True, False, False, False, "disabled_paid", 0, "Free accounts receive $0 monthly credits; requires PRO or prepaid credits.", "https://huggingface.co", "Disabled under ₹0 budget policy (requires paid credits/PRO)."),
        # --- Visuals & Image ---
        ProviderDescriptor("pexels_api", "Pexels Stock Photos & Videos", "image", "free", False, False, True, px_ok and is_provider_enabled("pexels_api"), "available" if px_ok else "not_configured", 4800, "200 req/hr, 20,000 req/mo. Supplementary B-roll & visual assets.", "https://www.pexels.com/api/documentation/", "Add PEXELS_API_KEY securely below" if not px_ok else ""),
        ProviderDescriptor("pixabay_api", "Pixabay Stock Photos & Videos", "image", "free", False, False, True, pb_ok and is_provider_enabled("pixabay_api"), "available" if pb_ok else "not_configured", 5000, "5,000 req/hr; cache responses >=24h.", "https://pixabay.com/api/docs/", "Add PIXABAY_API_KEY securely below" if not pb_ok else ""),
        ProviderDescriptor("unsplash_api", "Unsplash API", "image", "approval_gated", False, True, True, bool(cfg.unsplash_access_key), "available" if cfg.unsplash_access_key else "not_configured", 50, "Demo 50 req/hr; Production 5,000 req/hr after review.", "https://unsplash.com/developers", "Add UNSPLASH_ACCESS_KEY in .env" if not cfg.unsplash_access_key else ""),
        ProviderDescriptor("gemini_image_paid", "Gemini Image Gen (Nano Banana / Flash Image)", "image", "paid_only_disabled", True, False, False, False, "disabled_paid", 0, "No free tier on Gemini API; legacy Imagen endpoints retired.", "https://ai.google.dev", "Disabled under ₹0 budget policy (requires billing)."),
        # --- Animation & Video ---
        ProviderDescriptor("hf_zerogpu_video", "Hugging Face ZeroGPU Video (LTX-Video Distilled, Unattended API)", "video", "limited_free", False, False, True, is_provider_enabled("hf_zerogpu_video"), "available" if is_provider_enabled("hf_zerogpu_video") else "disabled_by_user", 4, "Verified live unattended gradio_client API (T2V/I2V/V2V, ~14s/clip at 768×480). Optional free HF_TOKEN increases daily cap.", "https://huggingface.co/spaces/Lightricks/ltx-video-distilled", "", {"space_id": cfg.hf_video_space_id}),
        ProviderDescriptor("caif_2d_animator", "CAIF Procedural 2D Character Animator", "video", "local_oss", False, False, True, ffmpeg_ok, "available" if ffmpeg_ok else "missing_binary", None, "Frame-by-frame articulated 2D rigs, lip-sync, gestures, parallax, particles, and DE animated diagrams piped to FFmpeg.", "local://backend/app/services/animator_2d.py", "" if ffmpeg_ok else "FFmpeg binary not found on PATH"),
        ProviderDescriptor("blender_3d_local", "Blender 5.x 3D Animation + MPFB2 Human Engine" if bl_ext.get("mpfb2") else "Blender Procedural 3D Animation", "video", "local_oss", False, False, True, bool(blender_path), "available" if blender_path else "missing_binary", None, f"Real bpy 3D rendering (Workbench/Eevee on CPU).{' Installed extensions: ' + bl_ext_label + ' (19k-vertex human anatomy; CGI, not live-action photorealism).' if bl_ext_label else ' Generates procedural 3D rigs, keyframes, lighting, camera orbits.'}", "https://www.blender.org", "" if blender_path else "Blender not installed. Install free via: winget install BlenderFoundation.Blender", {"blender_path": blender_path or "", "mpfb2_installed": bool(bl_ext.get("mpfb2")), "moveset_installed": bool(bl_ext.get("moveset")), "camera_humanizer_installed": bool(bl_ext.get("camera_humanizer")), "extensions": bl_ext.get("all_detected", [])}),
        ProviderDescriptor("gemini_video_paid", "Google Veo 3.1 / Omni Video Gen", "video", "paid_only_disabled", True, False, False, False, "disabled_paid", 0, "Verified 2026-12-28: NO free API tier (~$0.05-$0.60/s incl. native audio; standalone veo-3.1-generate-preview migrating to Omni Flash). Hard-blocked under ₹0 policy.", "https://ai.google.dev", "Disabled under ₹0 budget policy (no free API tier — requires billing).", {"verified_date": vdate}),
        ProviderDescriptor("runway_api", "Runway Developer API", "video", "paid_only_disabled", True, False, False, False, "disabled_paid", 0, "No ongoing free tier; pay-as-you-go credits.", "https://dev.runwayml.com", "Disabled under ₹0 budget policy."),
        ProviderDescriptor("luma_api", "Luma Dream Machine API", "video", "paid_only_disabled", True, False, False, False, "disabled_paid", 0, "No developer free tier.", "https://lumalabs.ai", "Disabled under ₹0 budget policy."),
        ProviderDescriptor("kling_api", "Kling Direct API (v2.6/v3.0 Native Dialogue)", "video", "paid_only_disabled", True, False, False, False, "disabled_paid", 0, "Verified 2026-12-28: Strong native lip-sync/dialogue & character retention, freemium consumer web app only; developer API requires paid credits.", "https://klingai.com", "Disabled under ₹0 budget policy (API requires payment; no automated web scraping).", {"native_audio": True, "verified_date": vdate}),
        ProviderDescriptor("sora_2_discontinued", "OpenAI Sora 2 (Discontinued)", "video", "disabled_policy", True, False, False, False, "disabled_policy", 0, "Verified 2026-12-28: OpenAI officially discontinued the Sora web app and developer API.", "https://openai.com", "Discontinued — removed from active routing.", {"verified_date": vdate}),
        ProviderDescriptor("replicate_api", "Replicate API (Video/Image/Audio)", "video", "paid_only_disabled", True, False, False, False, "disabled_paid", 0, "Per-second GPU compute billing; requires funded account.", "https://replicate.com/pricing", "Disabled under ₹0 budget policy (no ongoing free API tier)."),
        ProviderDescriptor("fal_ai_api", "fal.ai API (Video/Image/Audio)", "video", "paid_only_disabled", True, False, False, False, "disabled_paid", 0, "Prepaid credit model ($0.05–$0.40+/sec video); web playground only for small tests.", "https://fal.ai/pricing", "Disabled under ₹0 budget policy (prepaid credits required for API)."),
        ProviderDescriptor("modelscope_api_inference", "ModelScope Community API-Inference", "llm", "approval_gated", False, True, False, False, "not_configured", 200, "OpenAI-compatible free prototyping (~2,000 req/day total, ~200/model, single concurrency). Requires Alibaba Cloud real-name binding.", "https://modelscope.ai", "Requires Alibaba Cloud real-name verified account binding; prototype use only (not video SLA)."),
        ProviderDescriptor("wan22_oss", "Wan 2.2 / 2.5+ (Alibaba Open Weights)", "video", "local_oss", False, False, True, False, "hardware_blocked", None, "Apache-2.0 commercial-safe T2V/I2V with strong multi-character reference identity retention. Needs 12–16 GB VRAM (5B offload) / 24+ GB (14B) — run on free Kaggle/Colab GPU, not UHD 620.", "https://github.com/Wan-Video/Wan2.2", "Blocked on local Intel UHD 620 (no CUDA VRAM).", {"verified_date": vdate}),
        ProviderDescriptor("ltx_video_oss", "LTX-Video / LTX-2.x (Lightricks)", "video", "local_oss", False, False, True, False, "hardware_blocked", None, "LTX Community License (free under $10M revenue). Local weights blocked on UHD 620; use hf_zerogpu_video unattended API instead!", "https://github.com/Lightricks/LTX-Video", "Local weights blocked on Intel UHD 620 (use hf_zerogpu_video cloud option)."),
        ProviderDescriptor("hunyuan_video_oss", "HunyuanVideo (Tencent Open Weights)", "video", "local_oss", False, False, False, False, "hardware_blocked", None, "Tencent Community License (check commercial/geo terms). Needs ~22–30+ GB VRAM.", "https://github.com/Tencent/HunyuanVideo", "Blocked on local Intel UHD 620 (no CUDA VRAM)."),
        ProviderDescriptor("liveportrait_oss", "LivePortrait (Portrait Animation)", "video", "local_oss", False, False, False, False, "hardware_blocked", None, "Needs 8–12 GB VRAM; check fork license before commercial deployment.", "https://github.com/KwaiVGI/LivePortrait", "Blocked on local Intel UHD 620 (no CUDA VRAM)."),
        ProviderDescriptor("musetalk_oss", "MuseTalk (Real-Time Lip-Sync)", "lipsync", "local_oss", False, False, True, False, "hardware_blocked", None, "MIT code; needs 8–12 GB VRAM for audio-driven lip-sync.", "https://github.com/TMElyralab/MuseTalk", "Blocked on local Intel UHD 620 (no CUDA VRAM)."),
        # --- TTS & Audio ---
        ProviderDescriptor("windows_sapi5", "Windows SAPI5 Local Speech", "tts", "local_oss", False, False, True, True, "available", None, "Built-in offline Windows TTS via System.Speech (en-GB/en-US installed; no hi-IN/kn-IN desktop voice on this machine).", "local://windows-sapi5", ""),
        ProviderDescriptor("piper_tts_hindi", "Piper TTS Hindi (hi_IN ONNX — rohan/priyamvada)", "tts", "local_oss", False, False, True, (cfg.storage_dir / "models" / "piper" / "hi_IN-rohan-medium.onnx").is_file(), "available" if (cfg.storage_dir / "models" / "piper" / "hi_IN-rohan-medium.onnx").is_file() else "not_configured", None, "MIT License (commercial-safe), ~60 MB ONNX, fast Windows x64 CPU! Supports man, girl, PA announcer & eerie whisper voice shaping.", "https://huggingface.co/rhasspy/piper-voices", "" if (cfg.storage_dir / "models" / "piper" / "hi_IN-rohan-medium.onnx").is_file() else "Download hi_IN-rohan-medium.onnx into storage/models/piper/."),
        ProviderDescriptor("indic_f5_oss", "IndicF5 / F5-TTS (Zero-Shot Cloning)", "tts", "local_oss", False, False, False, False, "hardware_blocked", None, "Higher naturalness for Indian languages; slow diffusion inference on CPU-only laptop.", "https://github.com/SWivid/F5-TTS", "Best run on external GPU; too slow for long stories on UHD 620 CPU."),
        ProviderDescriptor("laps_diff_hindi_svs", "LAPS-Diff / OpenVPI DiffSinger (Hindi SVS)", "singing", "local_oss", False, False, False, False, "hardware_blocked", None, "Research Hindi singing synthesis (schwa deletion/melismas); heavy diffusion steps on CPU without CUDA.", "https://github.com/openvpi/DiffSinger", "Slow on CPU-only hardware; requires trained Hindi voicebank."),
        ProviderDescriptor("kokoro_onnx", "Kokoro-82M ONNX (Local TTS — 54 voices incl. 4 Hindi)", "tts", "local_oss", False, False, True, (cfg.storage_dir / "models" / "kokoro" / "kokoro-v1.0.onnx").is_file() and (cfg.storage_dir / "models" / "kokoro" / "voices-v1.0.bin").is_file(), "available" if ((cfg.storage_dir / "models" / "kokoro" / "kokoro-v1.0.onnx").is_file() and (cfg.storage_dir / "models" / "kokoro" / "voices-v1.0.bin").is_file()) else "not_configured", None, "Apache-2.0 neural CPU TTS (353.7 MB local ONNX, 54 voices including Hindi hf_alpha/hf_beta/hm_omega/hm_psi). Verified offline.", "https://github.com/hexgrad/kokoro", "" if (cfg.storage_dir / "models" / "kokoro" / "kokoro-v1.0.onnx").is_file() else "Download kokoro-v1.0.onnx + voices-v1.0.bin into storage/models/kokoro/."),
        ProviderDescriptor("manim_ce", "Manim CE 0.22 (Animated Tech/DE Diagrams + Pango)", "video", "local_oss", False, False, True, _module_installed("manim"), "available" if _module_installed("manim") else "not_configured", None, "MIT License. Broadcast-style animated Bronze/Silver/Gold pipelines & math diagrams on CPU (includes ManimPango 0.7.1 + pycairo 1.29).", "https://github.com/ManimCommunity/manim", "" if _module_installed("manim") else "pip install manim"),
        ProviderDescriptor("uharfbuzz_shaper", "HarfBuzz Text Shaper (uharfbuzz — Devanagari/Hindi)", "utility", "local_oss", False, False, True, _module_installed("uharfbuzz"), "available" if _module_installed("uharfbuzz") else "not_configured", None, "Old-MIT License. Proper Devanagari/Hindi conjunct shaping engine alongside ManimPango.", "https://github.com/harfbuzz/uharfbuzz", "" if _module_installed("uharfbuzz") else "pip install uharfbuzz"),
        ProviderDescriptor("yt_dlp_research", "yt-dlp (Public YouTube Metadata Research)", "trends", "local_oss", False, False, True, _module_installed("yt_dlp"), "available" if _module_installed("yt_dlp") else "not_configured", None, "Unlicense. Public metadata inspection for Shorts Trend Research (no copyrighted video downloads or bypassing).", "https://github.com/yt-dlp/yt-dlp", "" if _module_installed("yt_dlp") else "pip install yt-dlp"),
        ProviderDescriptor("edge_tts_unofficial", "edge-tts (Unofficial Edge Endpoint)", "tts", "unofficial_avoid", False, False, False, False, "disabled_policy", 0, "Unofficial consumer endpoint — ToS & sudden breakage risk.", "N/A", "Disabled by policy: unofficial endpoint."),
        ProviderDescriptor("elevenlabs_free", "ElevenLabs Free Tier", "tts", "limited_free", False, False, False, False, "disabled_policy", 0, "Non-commercial only + mandatory attribution on free tier.", "https://elevenlabs.io", "Disabled for monetized/production channels under licensing policy."),
        # --- Music & SFX ---
        ProviderDescriptor("ffmpeg_procedural_audio", "FFmpeg Procedural Music & SFX Engine", "music", "local_oss", False, False, True, ffmpeg_ok, "available" if ffmpeg_ok else "missing_binary", None, "Synthesizes original ambient music beds, chimes, whooshes, risers, rain, UI pops locally via lavfi.", "https://ffmpeg.org", ""),
        ProviderDescriptor("freesound_api", "Freesound API v2 (SFX)", "sfx", "approval_gated", False, True, False, bool(cfg.freesound_api_key), "available" if cfg.freesound_api_key else "not_configured", 1000, "Free non-commercial API; filter to CC0/CC-BY and store attribution.", "https://freesound.org/docs/api/", "Add FREESOUND_API_KEY in .env (non-commercial API tier)" if not cfg.freesound_api_key else ""),
        ProviderDescriptor("jamendo_api", "Jamendo API v3 (Music)", "music", "approval_gated", False, True, False, bool(cfg.jamendo_client_id), "available" if cfg.jamendo_client_id else "not_configured", 1166, "Non-commercial free tier: 35,000 req/month.", "https://developer.jamendo.com/", "Add JAMENDO_CLIENT_ID in .env (non-commercial API tier)" if not cfg.jamendo_client_id else ""),
        ProviderDescriptor("suno_udio", "Suno (Official API Invite-Only / Free Tier Non-Commercial)", "singing", "paid_only_disabled", True, True, False, False, "disabled_paid", 0, "Verified 2026-12-28: No self-serve public REST API (platform.suno.com is invite-only beta). Free web tier strictly prohibits commercial use; commercial rights require paid plan (non-retroactive). Official MCP (api.suno.com/mcp) uses consumer plan credits. Unofficial wrapper APIs banned.", "https://platform.suno.com", "Disabled under ₹0 budget policy (no permitted free self-serve API; free-tier tracks are non-commercial only).", {"verified_date": vdate}),
        ProviderDescriptor("lyria_4_api_paid", "Google Lyria 4 Music API (Flow Music Engine)", "music", "paid_only_disabled", True, False, False, False, "disabled_paid", 0, "Verified 2026-12-28: Developer API (`lyria-4`, v1beta) has NO free tier ($0.10/request, requires paid Cloud billing). Hard-blocked under ₹0 policy.", "https://ai.google.dev", "Disabled under ₹0 budget policy (API requires paid billing).", {"verified_date": vdate}),
        ProviderDescriptor("google_flow_music_web", "Google Flow Music (Consumer Web/Mobile — Manual Only)", "music", "limited_free", False, True, False, False, "manual_web_only", None, "Verified 2026-12-28: Free daily credits on consumer web/mobile app (Lyria 4). No free programmatic API; CAIF never scrapes/automates unsupported web UIs.", "https://labs.google", "Manual browser export only — upload resulting licensed audio into CAIF's 4-bus mixer.", {"verified_date": vdate}),
        # --- Trends & Publishing ---
        ProviderDescriptor("wikimedia_pageviews", "Wikimedia Pageviews API", "trends", "free", False, False, True, True, "available", 2000, "Public free API (requires descriptive User-Agent header).", "https://wikimedia.org/api/rest_v1/", ""),
        ProviderDescriptor("gdelt_doc_api", "GDELT DOC 2.0 API", "trends", "free", False, False, True, True, "available", 1000, "Free global news velocity API (~1 req/5s pacing).", "https://gdeltproject.org", ""),
        ProviderDescriptor("youtube_data_v3", "YouTube Data API v3 (Trends + Publishing)", "publishing", "limited_free", False, True, True, bool(cfg.youtube_api_key or cfg.youtube_client_id), "available" if (cfg.youtube_client_id and cfg.youtube_client_secret) else ("read_only" if cfg.youtube_api_key else "not_configured"), 100, "100 videos.insert/day bucket, 100 search.list/day bucket, 10,000 general units/day. Default private uploads.", "https://developers.google.com/youtube/v3", "Add YOUTUBE_CLIENT_ID/SECRET (or YOUTUBE_API_KEY for trends)" if not (cfg.youtube_api_key or cfg.youtube_client_id) else ""),
        ProviderDescriptor("instagram_graph_api", "Instagram Graph API (Official)", "publishing", "approval_gated", False, True, True, bool(cfg.instagram_app_id and cfg.instagram_app_secret), "available" if (cfg.instagram_app_id and cfg.instagram_public_media_base_url) else "not_configured", 50, "50 posts/24h. Requires Professional Account + public HTTPS media URL or rupload. Manual export ZIP ready as compliant fallback.", "https://developers.facebook.com/", "Needs Instagram Professional Account + App ID/Secret + Public HTTPS media URL" if not (cfg.instagram_app_id and cfg.instagram_public_media_base_url) else ""),
    ]


def route_capability(
    task: str,
    db: Session | None = None,
    commercial_required: bool = True,
    cloud_only: bool | None = None,
) -> dict[str, Any]:
    """Capability-aware strict-₹0 provider router.

    When `cloud_only` is True (default via `CAIF_PREFER_CLOUD_FREE_ONLY=true`),
    CAIF refuses to silently fall back to low-quality local laptop CPU rendering
    (Blender primitives / offline Piper / local Ollama) and honestly reports BLOCKED
    with exact free-cloud setup guidance until a free cloud key/GPU is configured.
    """
    cfg = get_settings()
    if cloud_only is None:
        cloud_only = bool(cfg.caif_prefer_cloud_free_only)
    catalog = {p.provider_id: p for p in get_provider_catalog(db)}
    task_low = (task or "").strip().lower()

    routes: dict[str, dict[str, Any]] = {
        "expressive_tts": {
            "order": ["gemini_free_tts", "gemini_free_lite_tts"] if cloud_only else ["gemini_free_tts", "gemini_free_lite_tts", "piper_tts_hindi"],
            "goal": "Expressive Hindi/multilingual narration with pauses and style control (free cloud first)",
            "honest_fallback": (
                "Cloud-free-only mode active (laptop TTS disabled for quality). Add free GEMINI_API_KEY (no card) at https://aistudio.google.com/apikey to enable Gemini 3.8 Flash TTS."
                if cloud_only
                else "Uses local MIT-licensed Piper ONNX (`hi_IN-rohan-medium`/`priyamvada-medium`) when GEMINI_API_KEY is absent or HTTP 429."
            ),
        },
        "efficient_tts": {
            "order": ["gemini_free_lite_tts", "gemini_free_tts"] if cloud_only else ["gemini_free_lite_tts", "piper_tts_hindi", "windows_sapi5"],
            "goal": "High-efficiency voice generation (free cloud first)",
            "honest_fallback": (
                "Cloud-free-only mode active. Add free GEMINI_API_KEY (no card) at https://aistudio.google.com/apikey."
                if cloud_only
                else "Local offline Piper ONNX / Windows SAPI5 (English)."
            ),
        },
        "multispeaker_dialogue": {
            "order": ["gemini_free_tts"] if cloud_only else ["gemini_free_tts", "piper_tts_hindi"],
            "goal": "Multi-character conversation with distinct consistent voices (free cloud first)",
            "honest_fallback": (
                "Cloud-free-only mode active (laptop TTS disabled). Add free GEMINI_API_KEY (no card) at https://aistudio.google.com/apikey for Gemini 3.8 multi-speaker dialogue."
                if cloud_only
                else "Per-turn local Piper (`rohan`/`priyamvada`) with distinct voice shaping and pause gaps."
            ),
        },
        "ai_video": {
            "order": ["hf_zerogpu_video"],
            "goal": "Genuine AI text-to-video / image-to-video (free cloud GPU — laptop never used for low-quality renders)",
            "blocked_alternatives": ["gemini_video_paid (Veo 3.1: NO free API tier, ~$0.05-$0.60/s)", "runway_api", "luma_api", "kling_api"],
            "honest_fallback": "Laptop local rendering disabled under cloud-free-only policy. Use free HF_TOKEN (`https://huggingface.co/settings/tokens`, no card) and/or free Kaggle/Colab T4 GPU (LTX-Video / Wan 2.2).",
        },
        "native_audio_video": {
            "order": [],
            "goal": "Single-pass AI video with native synchronized audio",
            "blocked_alternatives": ["gemini_video_paid (Veo 3.1: NO free API tier)"],
            "honest_fallback": "BLOCKED at ₹0 API tier — generate clip via `hf_zerogpu_video` (silent) and pair separately with `expressive_tts` + FFmpeg 4-bus mixer.",
        },
        "local_3d_cgi": {
            "order": [] if cloud_only else ["blender_3d_local", "caif_2d_animator"],
            "goal": "Local 3D human CGI animation (MPFB2 19k-vertex mesh + Moveset + Camera Humanizer)",
            "honest_fallback": (
                "Disabled by default under cloud-free-only mode (`CAIF_PREFER_CLOUD_FREE_ONLY=true`) because laptop CPU/UHD 620 output is lower quality than free cloud AI video. Pass `cloud_only=false` to opt in explicitly."
                if cloud_only
                else "CGI only — NOT photorealistic live-action cinema."
            ),
        },
        "real_singing": {
            "order": ["laps_diff_hindi_svs"],
            "goal": "Genuine sung vocals (melody + lyrics + rhythm)",
            "blocked_alternatives": ["suno_udio (No public free self-serve API; free web tier non-commercial only)"],
            "honest_fallback": "BLOCKED — NEVER label spoken TTS as singing. CAIF can compose original lyrics, melody/MIDI, and instrumental backing track while waiting for a verified free singing provider.",
        },
    }

    spec = routes.get(task_low)
    if not spec:
        return {"ok": False, "task": task_low, "error": f"Unknown capability task '{task_low}'. Valid: {sorted(routes)}"}

    selected = None
    skipped: list[dict[str, str]] = []
    for pid in spec["order"]:
        p = catalog.get(pid)
        if not p:
            continue
        if p.requires_billing:
            skipped.append({"provider_id": pid, "reason": "requires_billing (blocked by ₹0 policy)"})
            continue
        if commercial_required and not p.commercial_safe:
            skipped.append({"provider_id": pid, "reason": "non-commercial license"})
            continue
        if p.status != "available" or not p.enabled:
            skipped.append({"provider_id": pid, "reason": f"{p.status}: {p.unavailable_reason or 'unavailable'}"})
            continue
        selected = p
        break

    return {
        "ok": True,
        "task": task_low,
        "goal": spec["goal"],
        "zero_budget_enforced": True,
        "cloud_only": cloud_only,
        "commercial_required": commercial_required,
        "status": "READY" if selected else "BLOCKED",
        "selected": selected.to_dict() if selected else None,
        "skipped": skipped,
        "blocked_paid_or_policy": spec.get("blocked_alternatives", []),
        "honest_note": spec["honest_fallback"],
    }

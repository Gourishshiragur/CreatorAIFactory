"""External AI Resource Discovery, 7-Bucket Classifier & Real Gradio/API Execution Adapter.

Reuses CAIF's existing `DiscoveredResource`, `ProviderBenchmark`, `FFmpegService`, and
`secrets_and_policy.get_secret()`. Strict ₹0 policy (`allow_paid_providers = False`).
Zero login scraping, zero CAPTCHA/queue bypassing, zero fake 'connected' claims.
"""

from __future__ import annotations

import hashlib
import shutil
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import DiscoveredResource, ProviderBenchmark
from app.services.ffmpeg_service import FFmpegService

# Exact 7 required honest classifications
BUCKET_USABLE_NOW = "FREE_AND_USABLE_NOW"
BUCKET_QUOTA_LIMITED = "FREE_BUT_QUOTA_LIMITED"
BUCKET_DEMO_ONLY = "FREE_PUBLIC_DEMO_ONLY"
BUCKET_LOCAL_GPU = "OPEN_SOURCE_REQUIRES_LOCAL_GPU"
BUCKET_PAID_ONLY = "REQUIRES_PAID_API"
BUCKET_UNAVAILABLE = "UNAVAILABLE_OR_BROKEN"
BUCKET_LICENSE_REVIEW = "LICENSE_OR_USAGE_REQUIRES_REVIEW"


def classify_external_resource(
    is_paid: bool = False,
    has_public_space: bool = False,
    quota_limited: bool = False,
    requires_gpu_weights: bool = False,
    license_str: str = "unknown",
    reachable: bool = True,
) -> str:
    if is_paid:
        return BUCKET_PAID_ONLY
    if not reachable:
        return BUCKET_UNAVAILABLE
    low_lic = (license_str or "").lower()
    if any(k in low_lic for k in ("non-commercial", "nc", "research only", "unknown")):
        if not has_public_space:
            return BUCKET_LICENSE_REVIEW
    if has_public_space and quota_limited:
        return BUCKET_QUOTA_LIMITED
    if has_public_space:
        return BUCKET_DEMO_ONLY
    if requires_gpu_weights:
        return BUCKET_LOCAL_GPU
    return BUCKET_USABLE_NOW


def discover_and_persist_external_resources(db: Session, timeout: float = 10.0) -> dict[str, Any]:
    """Live multi-category discovery across GitHub & Hugging Face Spaces/Models -> persisted into `DiscoveredResource`."""
    now = datetime.now(timezone.utc)
    ua = {"User-Agent": "CreatorAIFactory/2.0 (https://github.com/Gourishshiragur/CreatorAIFactory)"}
    discovered: list[dict[str, Any]] = []
    source_results: dict[str, Any] = {}

    queries_hf_spaces = [
        ("video_generation", "wan 2.2"),
        ("video_generation", "ltx video"),
        ("hindi_tts", "hindi tts"),
        ("expressive_tts", "voxcpm"),
        ("music_generation", "musicgen"),
        ("lip_sync", "musetalk"),
        ("singing_svs", "singing voice"),
    ]
    queries_gh = [
        ("video_generation", "text to video"),
        ("2d_animation", "2d animation"),
        ("3d_rigging", "blender animation"),
        ("lip_sync", "lip sync"),
        ("hindi_tts", "hindi tts"),
    ]

    with httpx.Client(timeout=timeout, headers=ua, follow_redirects=True) as client:
        for cap, q in queries_hf_spaces:
            try:
                r = client.get(
                    "https://huggingface.co/api/spaces",
                    params={"search": q, "sort": "likes", "direction": "-1", "limit": 4},
                )
                if r.status_code != 200:
                    source_results[f"hf_space:{q}"] = f"HTTP {r.status_code}"
                    continue
                items = r.json()
                source_results[f"hf_space:{q}"] = f"ok:{len(items)}"
                for sp in items:
                    sid = str(sp.get("id") or "")
                    if not sid:
                        continue
                    sdk = str(sp.get("sdk") or "gradio")
                    likes = int(sp.get("likes") or 0)
                    is_zg = "zero" in sid.lower() or "zerogpu" in str(sp.get("tags") or []).lower()
                    bucket = classify_external_resource(
                        is_paid=False,
                        has_public_space=(sdk == "gradio"),
                        quota_limited=is_zg,
                        requires_gpu_weights=(sdk != "gradio"),
                        license_str=str(sp.get("license") or "verify_model_card"),
                        reachable=True,
                    )
                    discovered.append({
                        "resource_key": f"hf_space:{sid}",
                        "name": f"{sid} (HF Space)",
                        "adapter_type": "gradio_space" if sdk == "gradio" else "manual_only",
                        "endpoint_url": f"https://huggingface.co/spaces/{sid}",
                        "source_url": f"https://huggingface.co/spaces/{sid}",
                        "model_id": sid,
                        "capabilities": [cap, sdk, "external_hosted"],
                        "classification": bucket,
                        "license": str(sp.get("license") or "verify_space_card"),
                        "rate_limits": "Shared HF ZeroGPU daily quota" if is_zg else "Public queue / rate-limited",
                        "evidence": f"Discovered live {now.strftime('%Y-%m-%d')} via HF Spaces API ({likes} likes, sdk={sdk}).",
                    })
            except Exception as exc:
                source_results[f"hf_space:{q}"] = str(exc)[:100]

        for cap, q in queries_gh:
            try:
                r = client.get(
                    "https://api.github.com/search/repositories",
                    params={"q": f"{q} stars:>150", "sort": "stars", "order": "desc", "per_page": 3},
                    headers={"Accept": "application/vnd.github+json"},
                )
                if r.status_code != 200:
                    source_results[f"github:{q}"] = f"HTTP {r.status_code}"
                    continue
                items = r.json().get("items") or []
                source_results[f"github:{q}"] = f"ok:{len(items)}"
                for it in items:
                    full = str(it.get("full_name") or "")
                    if not full:
                        continue
                    lic = (it.get("license") or {}).get("spdx_id") or "unknown"
                    stars = int(it.get("stargazers_count") or 0)
                    bucket = classify_external_resource(
                        is_paid=False,
                        has_public_space=False,
                        requires_gpu_weights=cap in ("video_generation", "lip_sync"),
                        license_str=lic,
                        reachable=True,
                    )
                    discovered.append({
                        "resource_key": f"github:{full}",
                        "name": full,
                        "adapter_type": "manual_only",
                        "endpoint_url": str(it.get("html_url") or ""),
                        "source_url": str(it.get("html_url") or ""),
                        "model_id": full,
                        "capabilities": [cap, "open_source_repo"],
                        "classification": bucket,
                        "license": lic,
                        "rate_limits": "Open-source self-host (not hosted inference)",
                        "evidence": f"Discovered live {now.strftime('%Y-%m-%d')} via GitHub API ({stars} stars, license={lic}).",
                    })
            except Exception as exc:
                source_results[f"github:{q}"] = str(exc)[:100]

    # Persist into existing `DiscoveredResource` table cleanly (upsert by resource_key)
    inserted, updated = 0, 0
    for d in discovered:
        row = db.query(DiscoveredResource).filter(DiscoveredResource.resource_key == d["resource_key"]).first()
        if row:
            row.name = d["name"]
            row.classification = d["classification"]
            row.license = d["license"]
            row.rate_limits = d["rate_limits"]
            row.evidence = d["evidence"]
            row.last_checked_at = now
            updated += 1
        else:
            db.add(
                DiscoveredResource(
                    resource_key=d["resource_key"],
                    name=d["name"],
                    adapter_type=d["adapter_type"],
                    endpoint_url=d["endpoint_url"],
                    model_id=d["model_id"],
                    capabilities=d["capabilities"],
                    classification=d["classification"],
                    verification_status="pending_verification",
                    production_enabled=False,
                    card_required=False,
                    commercial_safe=d["license"].lower() in ("mit", "apache-2.0", "bsd-3-clause", "bsd-2-clause", "cc0-1.0"),
                    license=d["license"],
                    rate_limits=d["rate_limits"],
                    evidence=d["evidence"],
                    source_url=d["source_url"],
                    last_checked_at=now,
                    auto_discovered=True,
                )
            )
            inserted += 1
    db.commit()

    return {
        "ok": True,
        "checked_at": now.isoformat(),
        "total_discovered": len(discovered),
        "inserted": inserted,
        "updated": updated,
        "source_results": source_results,
        "by_bucket": {
            b: sum(1 for x in discovered if x["classification"] == b)
            for b in (BUCKET_USABLE_NOW, BUCKET_QUOTA_LIMITED, BUCKET_DEMO_ONLY, BUCKET_LOCAL_GPU, BUCKET_PAID_ONLY, BUCKET_UNAVAILABLE, BUCKET_LICENSE_REVIEW)
        },
        "sample_items": discovered[:15],
    }


def probe_gradio_space_api(space_id: str, timeout: float = 15.0) -> dict[str, Any]:
    """Connect to a public Gradio Space via official `gradio_client` & inspect its real callable endpoints."""
    from gradio_client import Client

    t0 = time.perf_counter()
    try:
        from app.providers.secrets_and_policy import get_secret
        tok = get_secret("HF_TOKEN") or None
        client = Client(space_id, token=tok, verbose=False)
        info = client.view_api(return_format="dict", print_info=False)
        endpoints = list((info.get("named_endpoints") or {}).keys())
        return {
            "ok": True,
            "space_id": space_id,
            "latency_ms": int((time.perf_counter() - t0) * 1000),
            "endpoints": endpoints[:10],
            "note": "API schema reachable — submit a permitted generation call to verify real output.",
        }
    except Exception as exc:
        return {
            "ok": False,
            "space_id": space_id,
            "latency_ms": int((time.perf_counter() - t0) * 1000),
            "error": str(exc)[:240],
        }


def run_gradio_generation_and_verify(
    space_id: str,
    api_name: str,
    args: tuple[Any, ...] = (),
    kwargs: dict[str, Any] | None = None,
    expected_media: str = "audio",
    db: Session | None = None,
    output_name: str = "",
) -> dict[str, Any]:
    """REAL external generation execution via official `gradio_client` + file retrieval + FFprobe check."""
    from gradio_client import Client
    from app.providers.secrets_and_policy import get_secret

    cfg = get_settings()
    out_dir = cfg.storage_dir / "external_tests"
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    try:
        tok = get_secret("HF_TOKEN") or None
        client = Client(space_id, token=tok, verbose=False)
        raw_out = client.predict(*args, **(kwargs or {}), api_name=api_name)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)

        # Locate returned file path (tuple/dict/str depending on Space output)
        candidates: list[str] = []
        if isinstance(raw_out, str):
            candidates.append(raw_out)
        elif isinstance(raw_out, (list, tuple)):
            for x in raw_out:
                if isinstance(x, str):
                    candidates.append(x)
                elif isinstance(x, dict) and x.get("path"):
                    candidates.append(str(x["path"]))
                elif isinstance(x, dict) and x.get("video"):
                    candidates.append(str(x["video"]))
        elif isinstance(raw_out, dict):
            for k in ("path", "video", "audio", "value"):
                if raw_out.get(k):
                    candidates.append(str(raw_out[k]))

        file_src = next((Path(c) for c in candidates if c and Path(c).is_file()), None)
        if not file_src:
            return {"ok": False, "space_id": space_id, "api_name": api_name, "latency_ms": elapsed_ms, "error": f"Space returned no readable media file: {str(raw_out)[:180]}"}

        ext = file_src.suffix.lower() or (".wav" if expected_media == "audio" else ".mp4")
        dest = out_dir / (output_name or f"{space_id.replace('/', '_')}_{uuid.uuid4().hex[:6]}{ext}")
        shutil.copy2(file_src, dest)
        probe = FFmpegService().probe(dest)
        sha = hashlib.sha256(dest.read_bytes()).hexdigest()
        ok_media = bool(probe.get("ok")) and float(probe.get("duration_sec") or 0) > 0.3

        if db is not None:
            now = datetime.now(timezone.utc)
            row = db.query(ProviderBenchmark).filter(ProviderBenchmark.provider_id == f"hf_space:{space_id}").first()
            if row:
                row.status = "COMPLETED" if ok_media else "FAILED"
                row.latency_ms = elapsed_ms
                row.last_message = f"Verified {dest.name} ({probe.get('duration_sec', 0):.2f}s)"
                row.evaluated_at = now
                row.success_count += 1 if ok_media else 0
            else:
                db.add(
                    ProviderBenchmark(
                        provider_id=f"hf_space:{space_id}",
                        capability=expected_media,
                        status="COMPLETED" if ok_media else "FAILED",
                        execution_location="ONLINE",
                        latency_ms=elapsed_ms,
                        quality_score=80.0 if ok_media else 0.0,
                        success_count=1 if ok_media else 0,
                        failure_count=0 if ok_media else 1,
                        last_message=f"Verified {dest.name} ({probe.get('duration_sec', 0):.2f}s)",
                        evaluated_at=now,
                    )
                )
            db.commit()

        return {
            "ok": ok_media,
            "space_id": space_id,
            "api_name": api_name,
            "latency_ms": elapsed_ms,
            "path": str(dest),
            "size_bytes": dest.stat().st_size,
            "sha256": sha,
            "duration_sec": round(float(probe.get("duration_sec") or 0), 2),
            "has_video": bool(probe.get("has_video")),
            "has_audio": bool(probe.get("has_audio")),
        }
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return {"ok": False, "space_id": space_id, "api_name": api_name, "latency_ms": elapsed_ms, "error": str(exc)[:260]}


def get_configured_capabilities_snapshot(db: Session) -> dict[str, Any]:
    """Unified zero-secret-leak snapshot of existing configured providers + verified online benchmarks."""
    from app.providers.secrets_and_policy import list_all_credential_statuses

    raw_creds = list_all_credential_statuses()
    configured = []
    missing_optional = []
    for c in raw_creds:
        entry = {
            "provider_id": c.get("provider_id"),
            "label": c.get("label"),
            "configured": bool(c.get("configured")),
            "card_required": bool(c.get("card_required")),
            "commercial_safe": bool(c.get("commercial_safe")),
            "source": next((f.get("source") for f in (c.get("fields") or {}).values() if f.get("configured")), "none"),
        }
        if entry["configured"]:
            configured.append(entry)
        else:
            missing_optional.append(entry)

    online_verified = (
        db.query(ProviderBenchmark)
        .filter(ProviderBenchmark.execution_location == "ONLINE", ProviderBenchmark.status == "COMPLETED")
        .all()
    )
    return {
        "ok": True,
        "zero_budget_enforced": True,
        "allow_paid_providers": False,
        "configured_providers": configured,
        "configured_count": len(configured),
        "missing_optional_providers": missing_optional,
        "discovered_resources_total": db.query(DiscoveredResource).count(),
        "verified_online_generations": [
            {
                "provider_id": b.provider_id,
                "capability": b.capability,
                "latency_ms": b.latency_ms,
                "last_message": b.last_message,
                "evaluated_at": b.evaluated_at.isoformat() if b.evaluated_at else "",
            }
            for b in online_verified
        ],
    }


def _assess_install_safety(domain: str, is_hf_space: bool, local_has_gpu: bool) -> dict[str, Any]:
    """Never blindly download multi-GB CUDA weights onto a CPU-only Intel laptop."""
    if is_hf_space:
        return {
            "install_mode": "REMOTE_FREE_INFERENCE",
            "safe_auto_install_local": False,
            "reason": "Accessed remotely via official gradio_client API under free quota; zero disk/VRAM footprint on laptop.",
        }
    if domain in ("ai_video_i2v_t2v", "lipsync_facial_animation", "hindi_dialogue_singing", "music_and_sfx") and not local_has_gpu:
        return {
            "install_mode": "REMOTE_FREE_GPU_ONLY",
            "safe_auto_install_local": False,
            "reason": "Requires CUDA GPU (6–24 GB VRAM) and multi-GB weights; excluded from blind local laptop download.",
        }
    if domain in ("3d_blender_rigging", "video_editing_rendering"):
        return {
            "install_mode": "LOCAL_APP_OR_SCRIPT",
            "safe_auto_install_local": False,
            "reason": "Blender 5.3.1 and FFmpeg are already installed locally; verify license before adding third-party add-ons.",
        }
    return {
        "install_mode": "EVALUATE_LIGHTWEIGHT_CPU",
        "safe_auto_install_local": False,
        "reason": "Open-source tool cataloged for review; verify license, disk size & Python compatibility before installing.",
    }


def discover_animation_studio_resources(db: Session, timeout: float = 10.0) -> dict[str, Any]:
    """Hardware-aware autonomous discovery across all 8 animation production domains (₹0, no blind downloads)."""
    from app.providers.hardware import get_system_resources

    now = datetime.now(timezone.utc)
    hw = get_system_resources()
    local_has_gpu = bool(hw.has_cuda)
    ua = {"User-Agent": "CreatorAIFactory/2.0 (https://github.com/Gourishshiragur/CreatorAIFactory)"}

    domain_queries_gh = [
        ("2d_animation_software", "opentoonz OR synfig OR pencil2d OR krita animation"),
        ("3d_blender_rigging", "blender rigging OR mpfb2 OR animation"),
        ("motion_capture_rigging", "freemocap OR rtmpose OR motion capture blender"),
        ("ai_video_i2v_t2v", "wan2.2 OR ltx-video OR framepack"),
        ("hindi_dialogue_singing", "hindi tts OR voxcpm OR singing voice synthesis"),
        ("music_and_sfx", "audiocraft musicgen OR sound effects generation"),
        ("lipsync_facial_animation", "musetalk OR latentsync OR liveportrait"),
        ("video_editing_rendering", "ffmpeg python video editing OR movis"),
    ]
    domain_queries_hf = [
        ("ai_video_i2v_t2v", "wan 2.2"),
        ("hindi_dialogue_singing", "hindi tts"),
        ("hindi_dialogue_singing", "singing voice"),
        ("music_and_sfx", "musicgen"),
        ("lipsync_facial_animation", "musetalk"),
    ]

    discovered: list[dict[str, Any]] = []
    source_results: dict[str, str] = {}

    with httpx.Client(timeout=timeout, headers=ua, follow_redirects=True) as client:
        for domain, q in domain_queries_hf:
            try:
                r = client.get("https://huggingface.co/api/spaces", params={"search": q, "sort": "likes", "direction": "-1", "limit": 3})
                if r.status_code != 200:
                    source_results[f"hf:{domain}:{q}"] = f"HTTP {r.status_code}"
                    continue
                items = r.json()
                source_results[f"hf:{domain}:{q}"] = f"ok:{len(items)}"
                for sp in items:
                    sid = str(sp.get("id") or "")
                    if not sid:
                        continue
                    sdk = str(sp.get("sdk") or "gradio")
                    likes = int(sp.get("likes") or 0)
                    is_zg = "zero" in sid.lower() or "zerogpu" in str(sp.get("tags") or []).lower()
                    safety = _assess_install_safety(domain, is_hf_space=True, local_has_gpu=local_has_gpu)
                    bucket = classify_external_resource(
                        is_paid=False,
                        has_public_space=(sdk == "gradio"),
                        quota_limited=is_zg,
                        requires_gpu_weights=(sdk != "gradio"),
                        license_str=str(sp.get("license") or "verify_space_card"),
                        reachable=True,
                    )
                    discovered.append({
                        "resource_key": f"hf_space:{sid}",
                        "name": f"{sid} (HF Space)",
                        "domain": domain,
                        "adapter_type": "gradio_space" if sdk == "gradio" else "manual_only",
                        "endpoint_url": f"https://huggingface.co/spaces/{sid}",
                        "source_url": f"https://huggingface.co/spaces/{sid}",
                        "model_id": sid,
                        "capabilities": [domain, sdk, "remote_free_inference"],
                        "classification": bucket,
                        "license": str(sp.get("license") or "verify_space_card"),
                        "rate_limits": "Shared HF ZeroGPU daily quota" if is_zg else "Public queue / rate-limited",
                        "install_safety": safety,
                        "evidence": f"Discovered {now.strftime('%Y-%m-%d')} ({likes} likes, {safety['install_mode']}).",
                    })
            except Exception as exc:
                source_results[f"hf:{domain}:{q}"] = str(exc)[:90]

        for domain, q in domain_queries_gh:
            try:
                r = client.get(
                    "https://api.github.com/search/repositories",
                    params={"q": f"{q} stars:>100", "sort": "stars", "order": "desc", "per_page": 2},
                    headers={"Accept": "application/vnd.github+json"},
                )
                if r.status_code != 200:
                    source_results[f"gh:{domain}"] = f"HTTP {r.status_code}"
                    continue
                items = r.json().get("items") or []
                source_results[f"gh:{domain}"] = f"ok:{len(items)}"
                for it in items:
                    full = str(it.get("full_name") or "")
                    if not full:
                        continue
                    lic = (it.get("license") or {}).get("spdx_id") or "unknown"
                    stars = int(it.get("stargazers_count") or 0)
                    safety = _assess_install_safety(domain, is_hf_space=False, local_has_gpu=local_has_gpu)
                    bucket = classify_external_resource(
                        is_paid=False,
                        has_public_space=False,
                        requires_gpu_weights=(safety["install_mode"] == "REMOTE_FREE_GPU_ONLY"),
                        license_str=lic,
                        reachable=True,
                    )
                    discovered.append({
                        "resource_key": f"github:{full}",
                        "name": full,
                        "domain": domain,
                        "adapter_type": "manual_only",
                        "endpoint_url": str(it.get("html_url") or ""),
                        "source_url": str(it.get("html_url") or ""),
                        "model_id": full,
                        "capabilities": [domain, "open_source_repo"],
                        "classification": bucket,
                        "license": lic,
                        "rate_limits": safety["reason"],
                        "install_safety": safety,
                        "evidence": f"Discovered {now.strftime('%Y-%m-%d')} ({stars} stars, lic={lic}, {safety['install_mode']}).",
                    })
            except Exception as exc:
                source_results[f"gh:{domain}"] = str(exc)[:90]

    inserted, updated = 0, 0
    for d in discovered:
        row = db.query(DiscoveredResource).filter(DiscoveredResource.resource_key == d["resource_key"]).first()
        if row:
            row.name = d["name"]
            row.classification = d["classification"]
            row.capabilities = d["capabilities"]
            row.license = d["license"]
            row.rate_limits = d["rate_limits"]
            row.evidence = d["evidence"]
            row.last_checked_at = now
            updated += 1
        else:
            db.add(
                DiscoveredResource(
                    resource_key=d["resource_key"],
                    name=d["name"],
                    adapter_type=d["adapter_type"],
                    endpoint_url=d["endpoint_url"],
                    model_id=d["model_id"],
                    capabilities=d["capabilities"],
                    classification=d["classification"],
                    verification_status="pending_verification",
                    production_enabled=False,
                    card_required=False,
                    commercial_safe=d["license"].lower() in ("mit", "apache-2.0", "bsd-3-clause", "bsd-2-clause", "cc0-1.0"),
                    license=d["license"],
                    rate_limits=d["rate_limits"],
                    evidence=d["evidence"],
                    source_url=d["source_url"],
                    last_checked_at=now,
                    auto_discovered=True,
                )
            )
            inserted += 1
    db.commit()

    by_domain: dict[str, int] = {}
    for d in discovered:
        by_domain[d["domain"]] = by_domain.get(d["domain"], 0) + 1

    return {
        "ok": len(discovered) > 0,
        "checked_at": now.isoformat(),
        "local_hardware": {
            "cpu_count": hw.cpu_count,
            "ram_total_gb": round(hw.total_ram_mb / 1024.0, 1),
            "cuda_gpu_available": local_has_gpu,
            "gpu_summary": hw.gpu_summary,
            "blind_large_downloads_blocked": True,
        },
        "total_discovered": len(discovered),
        "inserted": inserted,
        "updated": updated,
        "by_domain": by_domain,
        "source_results": source_results,
        "sample_items": discovered[:16],
    }

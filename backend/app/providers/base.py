from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.database.models import ProviderUsage


@dataclass
class ProviderDescriptor:
    provider_id: str
    name: str
    capability: str  # llm, image, video, tts, music, sfx, trends, publishing
    tier: str  # local_oss, free, limited_free, approval_gated, paid_only_disabled, unofficial_avoid
    requires_billing: bool
    requires_approval: bool
    commercial_safe: bool
    enabled: bool
    status: str  # available, not_configured, offline, disabled_paid, disabled_policy, quota_exceeded, missing_binary
    daily_limit_requests: int | None
    notes: str
    official_docs: str
    unavailable_reason: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "name": self.name,
            "capability": self.capability,
            "tier": self.tier,
            "requires_billing": self.requires_billing,
            "requires_approval": self.requires_approval,
            "commercial_safe": self.commercial_safe,
            "enabled": self.enabled,
            "status": self.status,
            "daily_limit_requests": self.daily_limit_requests,
            "notes": self.notes,
            "official_docs": self.official_docs,
            "unavailable_reason": self.unavailable_reason,
            "extra": self.extra,
        }


def _today_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def get_or_create_usage(db: Session, provider_id: str, capability: str) -> ProviderUsage:
    today = _today_utc()
    row = (
        db.query(ProviderUsage)
        .filter(ProviderUsage.provider_id == provider_id, ProviderUsage.usage_date == today)
        .first()
    )
    if not row:
        row = ProviderUsage(provider_id=provider_id, capability=capability, usage_date=today)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def record_provider_call(
    db: Session,
    provider_id: str,
    capability: str,
    units: float = 1.0,
    error: str = "",
    status_code: int | None = None,
    cooldown_seconds: int = 0,
    remaining_headers: dict | None = None,
) -> ProviderUsage:
    row = get_or_create_usage(db, provider_id, capability)
    row.request_count += 1
    row.unit_count += units
    if error:
        row.error_count += 1
        row.last_error = error[:500]
    if status_code is not None:
        row.last_status_code = status_code
    if cooldown_seconds > 0:
        row.cooldown_until = datetime.now(timezone.utc) + timedelta(seconds=cooldown_seconds)
    if remaining_headers:
        row.remaining_header = remaining_headers
    db.commit()
    db.refresh(row)
    return row


def is_in_cooldown(db: Session, provider_id: str) -> tuple[bool, datetime | None]:
    row = (
        db.query(ProviderUsage)
        .filter(ProviderUsage.provider_id == provider_id, ProviderUsage.usage_date == _today_utc())
        .first()
    )
    if not row or not row.cooldown_until:
        return False, None
    until = row.cooldown_until
    if until.tzinfo is None:
        until = until.replace(tzinfo=timezone.utc)
    if until > datetime.now(timezone.utc):
        return True, until
    return False, None

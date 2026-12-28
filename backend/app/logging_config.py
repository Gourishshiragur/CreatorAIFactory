from __future__ import annotations

import logging
import re
from typing import Pattern

_SECRET_PATTERNS: list[Pattern[str]] = [
    re.compile(r"(AIza[0-9A-Za-z\-_]{20,})"),
    re.compile(r"(gsk_[0-9A-Za-z]{20,})"),
    re.compile(r"(sk-or-v1-[0-9A-Za-z]{20,})"),
    re.compile(r"(ghp_[0-9A-Za-z]{20,})"),
    re.compile(r"(Bearer\s+)[A-Za-z0-9\-_\.=]{16,}", re.IGNORECASE),
    re.compile(r"(client_secret|access_token|refresh_token|api_key)(['\"]?\s*[:=]\s*['\"]?)[^'\"\s,&]+", re.IGNORECASE),
]


class SecretRedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            msg = record.msg
            for pattern in _SECRET_PATTERNS:
                if pattern.groups >= 2:
                    msg = pattern.sub(r"\1\2[REDACTED]", msg)
                elif pattern.groups == 1:
                    msg = pattern.sub("[REDACTED]", msg)
            record.msg = msg
        return True


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    if root.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
    )
    handler.addFilter(SecretRedactionFilter())
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.addHandler(handler)

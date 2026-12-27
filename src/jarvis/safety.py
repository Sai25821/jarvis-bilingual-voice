"""Safety confirmation gate preventing accidental destructive hands-free OS commands."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any


HIGH_RISK_INTENTS = {
    "system_shutdown",
    "system_restart",
    "system_sleep",
    "system_lock",
}


@dataclass
class PendingConfirmation:
    intent: str
    params: dict[str, Any]
    prompt_en: str
    prompt_te: str
    created_at: float
    ttl_seconds: float = 20.0

    def is_expired(self, now: float | None = None) -> bool:
        return ((now or time.time()) - self.created_at) > self.ttl_seconds


class SafetyGate:
    """Tracks pending spoken confirmations for high-risk actions."""

    def __init__(self, ttl_seconds: float = 20.0) -> None:
        self.ttl_seconds = ttl_seconds
        self.pending: PendingConfirmation | None = None

    def requires_confirmation(self, intent: str) -> bool:
        return intent in HIGH_RISK_INTENTS

    def create_pending(
        self,
        intent: str,
        params: dict[str, Any],
        prompt_en: str,
        prompt_te: str,
    ) -> PendingConfirmation:
        self.pending = PendingConfirmation(
            intent=intent,
            params=params,
            prompt_en=prompt_en,
            prompt_te=prompt_te,
            created_at=time.time(),
            ttl_seconds=self.ttl_seconds,
        )
        return self.pending

    def active_pending(self) -> PendingConfirmation | None:
        if self.pending and self.pending.is_expired():
            self.pending = None
        return self.pending

    def pop_pending(self) -> PendingConfirmation | None:
        p = self.active_pending()
        self.pending = None
        return p

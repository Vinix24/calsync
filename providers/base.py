"""Provider-neutraal event-model.

Elke provider (Google, Graph) vertaalt zijn eigen events naar deze CanonicalEvent
en accepteert hem terug voor create/update. Zo kent de engine geen API-details.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class CanonicalEvent:
    uid: str                  # event-id bij de bron-provider
    title: str
    start: datetime           # altijd tz-aware (UTC)
    end: datetime             # altijd tz-aware (UTC)
    all_day: bool = False
    location: str | None = None
    body: str | None = None
    show_as: str = "busy"     # busy | free
    origin: str | None = None # gezet als dit event een calsync-clone is (loop-guard)

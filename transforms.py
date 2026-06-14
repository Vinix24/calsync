"""Transforms bepalen wat er per richting wordt overgenomen.

Een transform krijgt het bron-event en geeft het gewenste doel-event terug.
De uid is hier leeg: die hoort bij de bron, niet bij de te schrijven clone.
"""
from __future__ import annotations

import config
from providers.base import CanonicalEvent


def full_copy(src: CanonicalEvent) -> CanonicalEvent:
    """Outlook -> Gmail: volledige details, echte events."""
    return CanonicalEvent(
        uid="",
        title=src.title or "(geen titel)",
        start=src.start,
        end=src.end,
        all_day=src.all_day,
        location=src.location,
        body=src.body,
        show_as=src.show_as or "busy",
    )


def busy_block(src: CanonicalEvent) -> CanonicalEvent:
    """Gmail -> Outlook: alleen geblokkeerde tijd, geen details."""
    return CanonicalEvent(
        uid="",
        title=config.BUSY_TITLE,
        start=src.start,
        end=src.end,
        all_day=src.all_day,
        location=None,
        body=None,
        show_as="busy",
    )

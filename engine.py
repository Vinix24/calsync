"""SyncEngine: een richting (pipe) draaien.

Per pipe: lees bron-events in het venster, sla clones over (loop-guard), maak/wijzig
de doel-clones, en verwijder clones waarvan het bron-event uit het venster verdween.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable

import config
from providers.base import CanonicalEvent


@dataclass
class Pipe:
    name: str                                       # bv. "outlook->google"
    src_name: str                                   # korte origin-tag, bv. "outlook"
    src: object                                     # bron-provider
    dst: object                                     # doel-provider
    transform: Callable[[CanonicalEvent], CanonicalEvent]
    # de-dup: sla het maken van een kloon over als het doel al een echt event heeft.
    #   "same_title_time" -> alleen bij gelijke titel EN starttijd (detail-richting)
    #   "covering_time"   -> als een echt doel-event die starttijd al dekt (Bezet-richting)
    #   "none"            -> geen de-dup
    dedup: str = "none"


def content_hash(e: CanonicalEvent) -> str:
    parts = [
        e.title or "",
        e.start.isoformat(),
        e.end.isoformat(),
        "1" if e.all_day else "0",
        e.location or "",
        e.body or "",
        e.show_as or "",
    ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]


class SyncEngine:
    def __init__(self, state, dry_run=False, logger=print):
        self.state = state
        self.dry_run = dry_run
        self.log = logger

    def run_pipe(self, pipe: Pipe):
        now = datetime.now(timezone.utc)
        win_start = now - timedelta(days=config.WINDOW_DAYS_PAST)
        win_end = now + timedelta(days=config.WINDOW_DAYS_AHEAD)

        src_events = pipe.src.list_window(win_start, win_end)
        real = [e for e in src_events if not e.origin]  # sla clones over -> geen loop

        # de-dup-index: echte (niet-kloon) events die al in de doel-agenda staan
        dst_real = []
        if pipe.dedup != "none":
            dst_real = [e for e in pipe.dst.list_window(win_start, win_end) if not e.origin]
        dst_titletime = {(e.title or "", e.start.isoformat()) for e in dst_real}

        def already_covered(start):
            return any(e.start <= start < e.end for e in dst_real)

        seen = set()
        created = updated = skipped = deleted = suppressed = 0

        for e in real:
            seen.add(e.uid)
            desired = pipe.transform(e)
            h = content_hash(desired)
            origin_tag = f"{pipe.src_name}:{e.uid}"
            src_start_iso = e.start.isoformat()
            stamp = now.isoformat()
            m = self.state.get(pipe.name, e.uid)

            if m is None:
                # sta het over als het doel dit event al echt bevat (geen dubbel maken)
                if pipe.dedup == "same_title_time" and (e.title or "", e.start.isoformat()) in dst_titletime:
                    suppressed += 1
                    continue
                if pipe.dedup == "covering_time" and already_covered(e.start):
                    suppressed += 1
                    continue
                if self.dry_run:
                    self.log(f"  [dry] NIEUW   {desired.title} @ {e.start:%Y-%m-%d %H:%M}")
                else:
                    dst_id = pipe.dst.create(desired, origin_tag)
                    self.state.put(pipe.name, e.uid, dst_id, h, src_start_iso, stamp)
                created += 1
            elif m["content_hash"] != h:
                if self.dry_run:
                    self.log(f"  [dry] WIJZIG  {desired.title} @ {e.start:%Y-%m-%d %H:%M}")
                else:
                    pipe.dst.update(m["dst_id"], desired, origin_tag)
                    self.state.update_hash(pipe.name, e.uid, h, src_start_iso, stamp)
                updated += 1
            else:
                skipped += 1

        for m in self.state.active_in_window(
            pipe.name, win_start.isoformat(), win_end.isoformat()
        ):
            if m["src_id"] not in seen:
                if self.dry_run:
                    self.log(f"  [dry] VERWIJDER dst={m['dst_id']}")
                else:
                    try:
                        pipe.dst.delete(m["dst_id"])
                    except Exception as ex:  # clone al weg of niet bereikbaar
                        self.log(f"  [waarschuwing] verwijderen mislukt dst={m['dst_id']}: {ex}")
                    self.state.remove(pipe.name, m["src_id"])
                deleted += 1

        self.log(
            f"[{pipe.name}] nieuw={created} wijzig={updated} verwijder={deleted} "
            f"ongewijzigd={skipped} al-in-beide={suppressed}  (van {len(real)} bron-events)"
        )
        return dict(
            created=created, updated=updated, deleted=deleted,
            skipped=skipped, suppressed=suppressed,
        )

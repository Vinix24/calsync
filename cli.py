"""calsync CLI.

  python3 cli.py --dry-run                 # toon wat er zou gebeuren, schrijf niets
  python3 cli.py                           # een keer syncen
  python3 cli.py --loop 5                  # blijf draaien, elke 5 minuten
  python3 cli.py --pipe outlook->google    # alleen die ene richting
"""
from __future__ import annotations

import argparse
import time
from datetime import datetime

from engine import Pipe, SyncEngine
from state import State
from transforms import busy_block, full_copy


def build_pipes():
    from providers.google_provider import GoogleProvider
    from providers.graph_provider import GraphProvider

    google = GoogleProvider()
    graph = GraphProvider()
    return [
        Pipe(
            name="outlook->google", src_name="outlook", src=graph, dst=google,
            transform=full_copy, dedup="same_title_time",
        ),
        Pipe(
            name="google->outlook", src_name="google", src=google, dst=graph,
            transform=busy_block, dedup="covering_time",
        ),
    ]


def main():
    ap = argparse.ArgumentParser(description="calsync: Outlook <-> Google kalendersync")
    ap.add_argument("--dry-run", action="store_true", help="laat zien wat er zou gebeuren, schrijf niets")
    ap.add_argument("--loop", type=int, metavar="MIN", help="blijf draaien, elke MIN minuten")
    ap.add_argument(
        "--pipe",
        choices=["outlook->google", "google->outlook"],
        help="alleen deze richting draaien",
    )
    args = ap.parse_args()

    state = State()
    pipes = build_pipes()  # auth gebeurt hier, een keer
    engine = SyncEngine(state, dry_run=args.dry_run)

    def cycle():
        for p in pipes:
            if args.pipe and p.name != args.pipe:
                continue
            print(f"\n=== {p.name} === {datetime.now():%Y-%m-%d %H:%M:%S}")
            engine.run_pipe(p)

    try:
        if args.loop:
            print(f"calsync loop actief: elke {args.loop} min. Ctrl+C om te stoppen.")
            while True:
                try:
                    cycle()
                except Exception as ex:
                    print(f"[fout] cyclus overgeslagen: {ex}")
                time.sleep(args.loop * 60)
        else:
            cycle()
    finally:
        state.close()


if __name__ == "__main__":
    main()

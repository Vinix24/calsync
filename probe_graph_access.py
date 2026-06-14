#!/usr/bin/env python3
"""Microsoft Graph toegangs-probe voor een Microsoft 365 (Outlook) werkagenda.

Beantwoordt de enige blokkerende vraag voor de hele calsync-build:
kan ik mijn werkaccount via een externe app aan Microsoft Graph koppelen, of
blokkeert de tenant dat met admin-consent?

Draait via device-code flow (geen lokale redirect-server nodig). Je logt in
op een tweede scherm/telefoon met je werkaccount.

Vereist:
    pip install -r requirements.txt
    export CALSYNC_GRAPH_CLIENT_ID="<client-id van je app-registratie>"
    # optioneel: forceer een specifieke tenant i.p.v. 'organizations'
    export CALSYNC_GRAPH_TENANT="<tenant-id-of-domein>"

Run:
    python3 probe_graph_access.py

Interpretatie van de uitkomst:
    [groen]  token + 200 + je events  -> delegated toegang werkt, solo bouwbaar
    [rood]   AADSTS65001              -> admin-consent vereist; vraag je
                                         Entra-beheerder om je app te consenten
    [rood]   AADSTS50020 / 'tenant'   -> account mag de app-tenant niet gebruiken;
                                         registreer de app multi-tenant
"""
from __future__ import annotations

import os
import sys

import msal
import requests

GRAPH = "https://graph.microsoft.com/v1.0"
SCOPES = ["Calendars.ReadWrite"]  # zelfde scope als de echte sync, zodat admin-consent dit in een keer dekt


def main() -> int:
    client_id = os.environ.get("CALSYNC_GRAPH_CLIENT_ID")
    if not client_id:
        print("[rood] CALSYNC_GRAPH_CLIENT_ID niet gezet.")
        print("       Registreer eerst een app (zie README) en zet de client-id als env var.")
        return 2

    tenant = os.environ.get("CALSYNC_GRAPH_TENANT", "organizations")
    authority = f"https://login.microsoftonline.com/{tenant}"

    app = msal.PublicClientApplication(client_id, authority=authority)

    flow = app.initiate_device_flow(scopes=SCOPES)
    if "user_code" not in flow:
        print("[rood] Kon geen device-flow starten. Antwoord van Microsoft:")
        print("       ", flow.get("error"), flow.get("error_description"))
        return 1

    print("\n" + flow["message"] + "\n")
    print("Log in met je werkaccount. Ik wacht...\n")

    result = app.acquire_token_by_device_flow(flow)

    if "access_token" not in result:
        err = result.get("error")
        desc = result.get("error_description", "")
        print(f"[rood] Geen token. error={err}")
        print(f"       {desc.splitlines()[0] if desc else ''}")
        if "AADSTS65001" in desc:
            print("\n  -> Diagnose: de tenant vereist ADMIN-CONSENT voor deze app.")
            print("     Solo niet te omzeilen. Vraag je Entra-beheerder om")
            print("     admin-consent op je app-registratie voor scope Calendars.ReadWrite.")
        elif "AADSTS50020" in desc:
            print("\n  -> Diagnose: je account hoort niet bij de app-tenant.")
            print("     Registreer de app als multi-tenant, of zet CALSYNC_GRAPH_TENANT")
            print("     op de juiste tenant-id.")
        return 1

    headers = {"Authorization": "Bearer " + result["access_token"]}

    me = requests.get(f"{GRAPH}/me", headers=headers, timeout=30)
    events = requests.get(
        f"{GRAPH}/me/events?$top=1&$select=subject,start,end",
        headers=headers,
        timeout=30,
    )

    if me.ok:
        acct = me.json()
        print(f"[groen] Ingelogd als: {acct.get('userPrincipalName') or acct.get('displayName')}")
    if events.ok:
        items = events.json().get("value", [])
        sample = items[0]["subject"] if items else "(agenda leeg of geen events in default calendar)"
        print(f"[groen] Agenda leesbaar. HTTP {events.status_code}. Voorbeeld-event: {sample}")
        print("\n  -> Toegang werkt. De sync is solo bouwbaar. Volgende stap: de echte")
        print("     scope is Calendars.ReadWrite (schrijven van busy-blocks).")
        return 0

    print(f"[rood] Token kreeg ik wel, maar /me/events gaf HTTP {events.status_code}.")
    print("       ", events.text[:400])
    return 1


if __name__ == "__main__":
    sys.exit(main())

"""Microsoft Graph provider (Microsoft 365 / Outlook werkagenda).

Auth via MSAL met persistente token-cache: na de eerste device-code-login wordt
het refresh-token bewaard en daarna stil vernieuwd (offline_access). Events worden
binnen een venster gelezen via calendarView, zodat terugkerende afspraken als losse
instances binnenkomen en er geen RRULE-vertaling nodig is.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import msal
import requests

import config
from providers.base import CanonicalEvent

GRAPH = "https://graph.microsoft.com/v1.0"
_EXT_ID = f"String {{{config.GRAPH_EXT_GUID}}} Name {config.ORIGIN_KEY}"


def _parse_dt(field):
    # field = {"dateTime": "2026-06-14T10:00:00.0000000", "timeZone": "UTC"}
    s = field["dateTime"].split(".")[0]
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def _fmt(dt, all_day):
    dt = dt.astimezone(timezone.utc)
    if all_day:
        return dt.strftime("%Y-%m-%dT00:00:00")
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


class GraphProvider:
    def __init__(self):
        if not config.GRAPH_CLIENT_ID or not config.GRAPH_TENANT:
            raise RuntimeError(
                "CALSYNC_GRAPH_CLIENT_ID en/of CALSYNC_GRAPH_TENANT ontbreken. "
                "Kopieer .env.example naar .env en vul je Entra client-id en tenant-id in."
            )
        self._cache_path = Path(config.GRAPH_TOKEN_CACHE)
        self._cache = msal.SerializableTokenCache()
        if self._cache_path.exists():
            self._cache.deserialize(self._cache_path.read_text())
        authority = f"https://login.microsoftonline.com/{config.GRAPH_TENANT}"
        self._app = msal.PublicClientApplication(
            config.GRAPH_CLIENT_ID, authority=authority, token_cache=self._cache
        )

    def _save_cache(self):
        if self._cache.has_state_changed:
            self._cache_path.write_text(self._cache.serialize())

    def _token(self):
        result = None
        accounts = self._app.get_accounts()
        if accounts:
            result = self._app.acquire_token_silent(config.GRAPH_SCOPES, account=accounts[0])
        if not result:
            flow = self._app.initiate_device_flow(scopes=config.GRAPH_SCOPES)
            print("\n" + flow["message"] + "\n")
            result = self._app.acquire_token_by_device_flow(flow)
        self._save_cache()
        if "access_token" not in result:
            raise RuntimeError(f"Graph-auth mislukt: {result.get('error_description')}")
        return result["access_token"]

    def _headers(self, with_json=False):
        h = {
            "Authorization": "Bearer " + self._token(),
            "Prefer": 'outlook.timezone="UTC"',
        }
        if with_json:
            h["Content-Type"] = "application/json"
        return h

    def list_window(self, start, end):
        params = {
            "startDateTime": start.astimezone(timezone.utc).isoformat(),
            "endDateTime": end.astimezone(timezone.utc).isoformat(),
            "$select": "id,subject,start,end,isAllDay,location,body,showAs",
            "$expand": f"singleValueExtendedProperties($filter=id eq '{_EXT_ID}')",
            "$top": "200",
        }
        url = f"{GRAPH}/me/calendarView"
        headers = self._headers()
        out = []
        while url:
            r = requests.get(url, headers=headers, params=params, timeout=60)
            r.raise_for_status()
            data = r.json()
            for ev in data.get("value", []):
                origin = None
                for p in ev.get("singleValueExtendedProperties", []) or []:
                    if p.get("id") == _EXT_ID:
                        origin = p.get("value")
                out.append(
                    CanonicalEvent(
                        uid=ev["id"],
                        title=ev.get("subject") or "",
                        start=_parse_dt(ev["start"]),
                        end=_parse_dt(ev["end"]),
                        all_day=ev.get("isAllDay", False),
                        location=(ev.get("location") or {}).get("displayName") or None,
                        body=(ev.get("body") or {}).get("content") or None,
                        show_as="free" if ev.get("showAs") == "free" else "busy",
                        origin=origin,
                    )
                )
            url = data.get("@odata.nextLink")
            params = None  # nextLink bevat de query al
        return out

    def _payload(self, e: CanonicalEvent, origin_tag):
        body = {
            "subject": e.title,
            "isAllDay": e.all_day,
            "showAs": "free" if e.show_as == "free" else "busy",
            "start": {"dateTime": _fmt(e.start, e.all_day), "timeZone": "UTC"},
            "end": {"dateTime": _fmt(e.end, e.all_day), "timeZone": "UTC"},
            "singleValueExtendedProperties": [{"id": _EXT_ID, "value": origin_tag}],
        }
        if e.body:
            body["body"] = {"contentType": "text", "content": e.body}
        if e.location:
            body["location"] = {"displayName": e.location}
        if e.title == config.BUSY_TITLE:
            body["sensitivity"] = "private"
        return body

    def create(self, e, origin_tag):
        r = requests.post(
            f"{GRAPH}/me/events",
            headers=self._headers(with_json=True),
            data=json.dumps(self._payload(e, origin_tag)),
            timeout=60,
        )
        r.raise_for_status()
        return r.json()["id"]

    def update(self, dst_id, e, origin_tag):
        r = requests.patch(
            f"{GRAPH}/me/events/{dst_id}",
            headers=self._headers(with_json=True),
            data=json.dumps(self._payload(e, origin_tag)),
            timeout=60,
        )
        r.raise_for_status()

    def delete(self, dst_id):
        r = requests.delete(f"{GRAPH}/me/events/{dst_id}", headers=self._headers(), timeout=60)
        if r.status_code not in (200, 204, 404):
            r.raise_for_status()

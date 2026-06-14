"""Google Calendar provider (persoonlijke Gmail-agenda).

Auth via OAuth2 desktop-flow (credentials.json uit Google Cloud Console). Het token
wordt bewaard en automatisch ververst. Events worden met singleEvents=true binnen
het venster gelezen, zodat terugkerende afspraken als losse instances binnenkomen.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

import config
from providers.base import CanonicalEvent

SCOPES = ["https://www.googleapis.com/auth/calendar"]


def _parse(field):
    if "dateTime" in field:
        dt = datetime.fromisoformat(field["dateTime"])
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc), False
    d = date.fromisoformat(field["date"])
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc), True


def _iso(dt):
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class GoogleProvider:
    def __init__(self):
        creds = None
        token_path = config.GOOGLE_TOKEN
        if token_path.exists():
            creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(config.GOOGLE_CREDENTIALS), SCOPES
                )
                creds = flow.run_local_server(port=0)
            token_path.write_text(creds.to_json())
        self._svc = build("calendar", "v3", credentials=creds, cache_discovery=False)
        self._cal = config.GOOGLE_CALENDAR_ID

    def list_window(self, start, end):
        out = []
        page = None
        while True:
            resp = (
                self._svc.events()
                .list(
                    calendarId=self._cal,
                    timeMin=_iso(start),
                    timeMax=_iso(end),
                    singleEvents=True,
                    orderBy="startTime",
                    maxResults=250,
                    pageToken=page,
                )
                .execute()
            )
            for ev in resp.get("items", []):
                if ev.get("status") == "cancelled":
                    continue
                start_dt, all_day = _parse(ev["start"])
                end_dt, _ = _parse(ev["end"])
                origin = (ev.get("extendedProperties", {}).get("private", {}) or {}).get(
                    config.ORIGIN_KEY
                )
                out.append(
                    CanonicalEvent(
                        uid=ev["id"],
                        title=ev.get("summary") or "",
                        start=start_dt,
                        end=end_dt,
                        all_day=all_day,
                        location=ev.get("location"),
                        body=ev.get("description"),
                        show_as="free" if ev.get("transparency") == "transparent" else "busy",
                        origin=origin,
                    )
                )
            page = resp.get("nextPageToken")
            if not page:
                break
        return out

    def _payload(self, e: CanonicalEvent, origin_tag):
        body = {
            "summary": e.title,
            "transparency": "transparent" if e.show_as == "free" else "opaque",
            "extendedProperties": {"private": {config.ORIGIN_KEY: origin_tag}},
        }
        if e.all_day:
            body["start"] = {"date": e.start.strftime("%Y-%m-%d")}
            body["end"] = {"date": e.end.strftime("%Y-%m-%d")}
        else:
            body["start"] = {"dateTime": _iso(e.start), "timeZone": "UTC"}
            body["end"] = {"dateTime": _iso(e.end), "timeZone": "UTC"}
        if e.body:
            body["description"] = e.body
        if e.location:
            body["location"] = e.location
        if e.title == config.BUSY_TITLE:
            body["visibility"] = "private"
        return body

    def create(self, e, origin_tag):
        ev = (
            self._svc.events()
            .insert(calendarId=self._cal, body=self._payload(e, origin_tag))
            .execute()
        )
        return ev["id"]

    def update(self, dst_id, e, origin_tag):
        self._svc.events().update(
            calendarId=self._cal, eventId=dst_id, body=self._payload(e, origin_tag)
        ).execute()

    def delete(self, dst_id):
        try:
            self._svc.events().delete(calendarId=self._cal, eventId=dst_id).execute()
        except HttpError as ex:
            if ex.resp.status not in (404, 410):
                raise

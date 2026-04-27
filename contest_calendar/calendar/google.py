from __future__ import annotations

import hashlib
from pathlib import Path

from ..config import CalendarConfig
from ..models import ContestEvent


class GoogleCalendarSync:
    provider = "google"

    def __init__(self, config: CalendarConfig):
        self.config = config
        self._service = None

    @property
    def enabled(self) -> bool:
        return self.config.enabled and not self.config.dry_run

    def authorize(self) -> None:
        self._calendar_service()

    def upsert(self, event: ContestEvent, calendar_event_id: str | None = None) -> str:
        body = self._event_body(event)
        if not self.enabled:
            action = "update" if calendar_event_id else "insert"
            print(f"[dry-run] {action} {event.id}: {body['summary']}")
            return calendar_event_id or f"dryrun-{event.id}"

        service = self._calendar_service()
        if calendar_event_id:
            result = (
                service.events()
                .update(
                    calendarId=self.config.calendar_id,
                    eventId=calendar_event_id,
                    body=body,
                )
                .execute()
            )
            return result["id"]

        body["id"] = google_event_id(event.id)
        try:
            result = (
                service.events()
                .insert(calendarId=self.config.calendar_id, body=body)
                .execute()
            )
            return result["id"]
        except Exception as exc:
            if "already exists" not in str(exc).lower():
                raise
            result = (
                service.events()
                .update(
                    calendarId=self.config.calendar_id,
                    eventId=body["id"],
                    body=body,
                )
                .execute()
            )
            return result["id"]

    def _event_body(self, event: ContestEvent) -> dict:
        summary = f"{self.config.event_prefix}{event.title}".strip()
        description_parts = [event.description, event.url, f"Source: {event.source}"]
        body = {
            "summary": summary,
            "location": event.location,
            "description": "\n".join(part for part in description_parts if part),
            "start": {
                "dateTime": event.start_time.isoformat(),
                "timeZone": "UTC",
            },
            "end": {
                "dateTime": event.end_time.isoformat(),
                "timeZone": "UTC",
            },
            "extendedProperties": {
                "private": {
                    "contest_event_id": event.id,
                    "source": event.source,
                    "external_id": event.external_id,
                    "tags": ",".join(event.tags),
                }
            },
        }
        if self.config.reminders:
            body["reminders"] = self.config.reminders
        return body

    def _calendar_service(self):
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build

        if self._service is not None:
            return self._service

        token_path = Path(self.config.token_file)
        credentials_path = Path(self.config.credentials_file)
        token_path.parent.mkdir(parents=True, exist_ok=True)

        creds = None
        if token_path.exists():
            creds = Credentials.from_authorized_user_file(token_path, self.config.scopes)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not credentials_path.exists():
                    raise FileNotFoundError(
                        f"Google OAuth client file not found: {credentials_path}"
                    )
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(credentials_path), self.config.scopes
                )
                creds = flow.run_local_server(port=0)
            token_path.write_text(creds.to_json(), encoding="utf-8")

        self._service = build("calendar", "v3", credentials=creds)
        return self._service


def google_event_id(value: str) -> str:
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()
    return f"cc{digest}"

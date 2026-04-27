from __future__ import annotations

from .calendar import GoogleCalendarSync
from .config import Config
from .db import Store
from .models import EventChange


class SyncService:
    def __init__(self, config: Config, store: Store):
        self.config = config
        self.store = store
        if config.calendar.provider != "google":
            raise ValueError(f"Unsupported calendar provider: {config.calendar.provider}")
        self.calendar = GoogleCalendarSync(config.calendar)

    def sync_changes(self, changes: list[EventChange]) -> None:
        for change in changes:
            event = change.event
            record = self.store.get_sync_record(event.id, self.calendar.provider)
            calendar_event_id = record["calendar_event_id"] if record else None
            new_calendar_event_id = self.calendar.upsert(event, calendar_event_id)
            self.store.save_sync_record(
                event_id=event.id,
                provider=self.calendar.provider,
                calendar_event_id=new_calendar_event_id,
                last_fingerprint=event.fingerprint(),
            )

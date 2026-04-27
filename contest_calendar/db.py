from __future__ import annotations

from pathlib import Path
import json
import sqlite3
from typing import Iterable

from .models import ContestEvent, EventChange, isoformat_utc, parse_utc, utc_now


class Store:
    def __init__(self, database_path: str):
        self.database_path = Path(database_path)
        if database_path == ":memory:":
            self.connection = sqlite3.connect(":memory:")
        else:
            self.database_path.parent.mkdir(parents=True, exist_ok=True)
            self.connection = sqlite3.connect(self.database_path)
        self.connection.row_factory = sqlite3.Row

    def close(self) -> None:
        self.connection.close()

    def init(self) -> None:
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS events (
                id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                external_id TEXT NOT NULL,
                title TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                timezone TEXT NOT NULL,
                url TEXT NOT NULL,
                location TEXT NOT NULL,
                description TEXT NOT NULL,
                tags TEXT NOT NULL,
                status TEXT NOT NULL,
                fingerprint TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE UNIQUE INDEX IF NOT EXISTS idx_events_source_external
            ON events(source, external_id);

            CREATE TABLE IF NOT EXISTS sync_records (
                event_id TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                calendar_event_id TEXT NOT NULL,
                last_fingerprint TEXT NOT NULL,
                synced_at TEXT NOT NULL
            );
            """
        )
        self.connection.commit()

    def upsert_events(self, events: Iterable[ContestEvent]) -> list[EventChange]:
        changes: list[EventChange] = []
        for event in events:
            change = self.upsert_event(event)
            if change.action in {"created", "updated"}:
                changes.append(change)
        self.connection.commit()
        return changes

    def upsert_event(self, event: ContestEvent) -> EventChange:
        event = event.normalized()
        fingerprint = event.fingerprint()
        now = isoformat_utc(utc_now())
        existing = self.connection.execute(
            "SELECT fingerprint FROM events WHERE id = ?", (event.id,)
        ).fetchone()

        if existing is None:
            self.connection.execute(
                """
                INSERT INTO events (
                    id, source, external_id, title, start_time, end_time,
                    timezone, url, location, description, tags, status,
                    fingerprint, last_seen_at, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.id,
                    event.source,
                    event.external_id,
                    event.title,
                    isoformat_utc(event.start_time),
                    isoformat_utc(event.end_time),
                    event.timezone,
                    event.url,
                    event.location,
                    event.description,
                    json.dumps(list(event.tags), ensure_ascii=False),
                    event.status,
                    fingerprint,
                    now,
                    now,
                    now,
                ),
            )
            return EventChange(action="created", event=event)

        previous = existing["fingerprint"]
        if previous == fingerprint:
            self.connection.execute(
                "UPDATE events SET last_seen_at = ? WHERE id = ?", (now, event.id)
            )
            return EventChange(action="unchanged", event=event, previous_fingerprint=previous)

        self.connection.execute(
            """
            UPDATE events
            SET title = ?, start_time = ?, end_time = ?, timezone = ?, url = ?,
                location = ?, description = ?, tags = ?, status = ?,
                fingerprint = ?, last_seen_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                event.title,
                isoformat_utc(event.start_time),
                isoformat_utc(event.end_time),
                event.timezone,
                event.url,
                event.location,
                event.description,
                json.dumps(list(event.tags), ensure_ascii=False),
                event.status,
                fingerprint,
                now,
                now,
                event.id,
            ),
        )
        return EventChange(action="updated", event=event, previous_fingerprint=previous)

    def all_events(self) -> list[ContestEvent]:
        rows = self.connection.execute("SELECT * FROM events ORDER BY start_time").fetchall()
        return [self._row_to_event(row) for row in rows]

    def events_needing_sync(self, provider: str) -> list[EventChange]:
        rows = self.connection.execute(
            """
            SELECT e.*
            FROM events e
            LEFT JOIN sync_records s
              ON e.id = s.event_id AND s.provider = ?
            WHERE s.event_id IS NULL
               OR s.last_fingerprint != e.fingerprint
               OR s.calendar_event_id LIKE 'dryrun-%'
            ORDER BY e.start_time
            """,
            (provider,),
        ).fetchall()
        return [EventChange(action="sync", event=self._row_to_event(row)) for row in rows]

    def get_sync_record(self, event_id: str, provider: str) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM sync_records WHERE event_id = ? AND provider = ?",
            (event_id, provider),
        ).fetchone()

    def save_sync_record(
        self,
        *,
        event_id: str,
        provider: str,
        calendar_event_id: str,
        last_fingerprint: str,
    ) -> None:
        now = isoformat_utc(utc_now())
        self.connection.execute(
            """
            INSERT INTO sync_records (
                event_id, provider, calendar_event_id, last_fingerprint, synced_at
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(event_id) DO UPDATE SET
                provider = excluded.provider,
                calendar_event_id = excluded.calendar_event_id,
                last_fingerprint = excluded.last_fingerprint,
                synced_at = excluded.synced_at
            """,
            (event_id, provider, calendar_event_id, last_fingerprint, now),
        )
        self.connection.commit()

    def _row_to_event(self, row: sqlite3.Row) -> ContestEvent:
        return ContestEvent(
            source=row["source"],
            external_id=row["external_id"],
            title=row["title"],
            start_time=parse_utc(row["start_time"]),
            end_time=parse_utc(row["end_time"]),
            timezone=row["timezone"],
            url=row["url"],
            location=row["location"],
            description=row["description"],
            tags=tuple(json.loads(row["tags"])),
            status=row["status"],
        )

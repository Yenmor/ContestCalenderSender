from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from typing import Iterable


UTC = timezone.utc


def utc_now() -> datetime:
    return datetime.now(tz=UTC)


def to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("datetime must be timezone-aware")
    return value.astimezone(UTC)


def isoformat_utc(value: datetime) -> str:
    return to_utc(value).isoformat().replace("+00:00", "Z")


def parse_utc(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    return datetime.fromisoformat(normalized).astimezone(UTC)


def stable_id(source: str, external_id: str) -> str:
    return f"{source}:{external_id}"


@dataclass(frozen=True)
class ContestEvent:
    source: str
    external_id: str
    title: str
    start_time: datetime
    end_time: datetime
    url: str
    timezone: str = "UTC"
    location: str = "Online"
    description: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)
    status: str = "scheduled"

    @property
    def id(self) -> str:
        return stable_id(self.source, self.external_id)

    def normalized(self) -> "ContestEvent":
        tags = tuple(sorted({tag.strip() for tag in self.tags if tag.strip()}))
        return ContestEvent(
            source=self.source.strip().lower(),
            external_id=str(self.external_id).strip(),
            title=self.title.strip(),
            start_time=to_utc(self.start_time),
            end_time=to_utc(self.end_time),
            url=self.url.strip(),
            timezone=self.timezone or "UTC",
            location=(self.location or "Online").strip(),
            description=(self.description or "").strip(),
            tags=tags,
            status=self.status.strip().lower() or "scheduled",
        )

    def fingerprint(self) -> str:
        event = self.normalized()
        payload = {
            "title": event.title,
            "start_time": isoformat_utc(event.start_time),
            "end_time": isoformat_utc(event.end_time),
            "url": event.url,
            "timezone": event.timezone,
            "location": event.location,
            "description": event.description,
            "tags": list(event.tags),
            "status": event.status,
        }
        encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class EventChange:
    action: str
    event: ContestEvent
    previous_fingerprint: str | None = None


def merge_tags(*groups: Iterable[str]) -> tuple[str, ...]:
    tags: set[str] = set()
    for group in groups:
        for tag in group:
            tag = tag.strip().lower()
            if tag:
                tags.add(tag)
    return tuple(sorted(tags))

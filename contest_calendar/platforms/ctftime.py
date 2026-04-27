from __future__ import annotations

from datetime import datetime, timedelta, timezone

from dateutil import parser as date_parser

from ..models import ContestEvent, merge_tags
from .base import PlatformClient


class CTFtimeClient(PlatformClient):
    name = "ctftime"

    def fetch(self) -> list[ContestEvent]:
        limit = int(self.option("limit", 100))
        start = int(datetime.now(tz=timezone.utc).timestamp())
        finish = int(self.lookahead_finish.timestamp())
        url = self.option("url", "https://ctftime.org/api/v1/events/")
        payload = self.get_json(url, limit=limit, start=start, finish=finish)
        return [self._parse_event(item) for item in payload]

    def _parse_event(self, item: dict) -> ContestEvent:
        start = date_parser.parse(item["start"]).astimezone(timezone.utc)
        finish_value = item.get("finish")
        end = (
            date_parser.parse(finish_value).astimezone(timezone.utc)
            if finish_value
            else start + timedelta(hours=24)
        )
        event_url = item.get("url") or item.get("ctftime_url") or "https://ctftime.org/"
        location = item.get("location") or "Online"
        details = [
            f"Format: {item.get('format')}" if item.get("format") else "",
            f"Restrictions: {item.get('restrictions')}"
            if item.get("restrictions")
            else "",
            f"Weight: {item.get('weight')}" if item.get("weight") is not None else "",
            f"CTFtime: {item.get('ctftime_url')}" if item.get("ctftime_url") else "",
        ]
        return ContestEvent(
            source=self.name,
            external_id=str(item["id"]),
            title=f"CTF: {item['title']}",
            start_time=start,
            end_time=end,
            url=event_url,
            timezone="UTC",
            location=location,
            description="\n".join(part for part in details if part),
            tags=merge_tags(self.platform_config.tags, ("ctf", "security")),
        )

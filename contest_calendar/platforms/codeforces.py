from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ..models import ContestEvent, merge_tags
from .base import PlatformClient


class CodeforcesClient(PlatformClient):
    name = "codeforces"

    def fetch(self) -> list[ContestEvent]:
        include_gym = bool(self.option("include_gym", False))
        url = self.option("url", "https://codeforces.com/api/contest.list")
        payload = self.get_json(url, gym=str(include_gym).lower())
        if payload.get("status") != "OK":
            comment = payload.get("comment", "unknown error")
            raise RuntimeError(f"Codeforces API returned {comment}")

        finish = self.lookahead_finish
        events: list[ContestEvent] = []
        for item in payload.get("result", []):
            if item.get("phase") != "BEFORE":
                continue
            if "startTimeSeconds" not in item:
                continue
            start = datetime.fromtimestamp(
                int(item["startTimeSeconds"]), tz=timezone.utc
            )
            if start > finish:
                continue
            events.append(self._parse_event(item, start))
        return events

    def _parse_event(self, item: dict, start: datetime) -> ContestEvent:
        duration_seconds = int(item.get("durationSeconds", 0))
        end = start + timedelta(seconds=max(duration_seconds, 0))
        contest_id = str(item["id"])
        url = f"https://codeforces.com/contest/{contest_id}"
        return ContestEvent(
            source=self.name,
            external_id=contest_id,
            title=f"Codeforces: {item['name']}",
            start_time=start,
            end_time=end,
            url=url,
            timezone="UTC",
            location="Online",
            description=f"Type: {item.get('type', 'contest')}",
            tags=merge_tags(self.platform_config.tags, ("algorithm", "codeforces")),
        )

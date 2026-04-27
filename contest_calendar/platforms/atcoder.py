from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re

from ..models import ContestEvent, merge_tags
from .base import PlatformClient


JST = timezone(timedelta(hours=9), name="JST")


class AtCoderClient(PlatformClient):
    name = "atcoder"

    def fetch(self) -> list[ContestEvent]:
        url = self.option("url", "https://atcoder.jp/contests/?lang=en")
        html = self.get_text(url)
        return self._parse_html(html)

    def _parse_html(self, html: str) -> list[ContestEvent]:
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")
        table_ids = self.option(
            "table_ids", ["contest-table-upcoming", "contest-table-active"]
        )
        events: list[ContestEvent] = []
        finish = self.lookahead_finish

        for table_id in table_ids:
            table = soup.find("div", id=table_id) or soup.find("table", id=table_id)
            if table is None:
                continue
            rows = table.select("tbody tr")
            for row in rows:
                event = self._parse_row(row)
                if event and event.start_time <= finish:
                    events.append(event)
        return events

    def _parse_row(self, row) -> ContestEvent | None:
        cells = row.find_all("td")
        if len(cells) < 2:
            return None

        start_text = cells[0].get_text(" ", strip=True)
        start = parse_atcoder_start(start_text)

        contest_link = cells[1].find("a", href=True)
        if contest_link is None:
            return None

        href = contest_link["href"]
        external_id = href.rstrip("/").split("/")[-1]
        title = contest_link.get_text(" ", strip=True)
        duration = parse_atcoder_duration(
            cells[2].get_text(" ", strip=True) if len(cells) >= 3 else ""
        )
        end = start + duration
        url = f"https://atcoder.jp{href}" if href.startswith("/") else href

        rated = cells[3].get_text(" ", strip=True) if len(cells) >= 4 else ""
        description = f"Rated range: {rated}" if rated else ""

        return ContestEvent(
            source=self.name,
            external_id=external_id,
            title=f"AtCoder: {title}",
            start_time=start,
            end_time=end,
            url=url,
            timezone="Asia/Tokyo",
            location="Online",
            description=description,
            tags=merge_tags(self.platform_config.tags, ("algorithm", "atcoder")),
        )


def parse_atcoder_start(value: str) -> datetime:
    cleaned = re.sub(r"\([A-Za-z]{3}\)", "", value).strip()
    cleaned = cleaned.replace("JST", "").strip()
    parsed = None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            parsed = datetime.strptime(cleaned, fmt)
            break
        except ValueError:
            continue
    if parsed is None:
        parsed = datetime.fromisoformat(cleaned)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=JST)
    return parsed.astimezone(timezone.utc)


def parse_atcoder_duration(value: str) -> timedelta:
    match = re.search(r"(\d{1,2}):(\d{2})", value)
    if not match:
        return timedelta(hours=2)
    hours = int(match.group(1))
    minutes = int(match.group(2))
    return timedelta(hours=hours, minutes=minutes)

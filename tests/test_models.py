from datetime import datetime, timedelta, timezone
import unittest

from contest_calendar.models import ContestEvent


class ContestEventTests(unittest.TestCase):
    def test_fingerprint_changes_when_time_changes(self):
        event = ContestEvent(
            source="codeforces",
            external_id="1",
            title="Codeforces: Test",
            start_time=datetime(2026, 1, 1, tzinfo=timezone.utc),
            end_time=datetime(2026, 1, 1, 2, tzinfo=timezone.utc),
            url="https://example.test",
        )
        changed = ContestEvent(
            source=event.source,
            external_id=event.external_id,
            title=event.title,
            start_time=event.start_time + timedelta(hours=1),
            end_time=event.end_time + timedelta(hours=1),
            url=event.url,
        )

        self.assertNotEqual(event.fingerprint(), changed.fingerprint())


if __name__ == "__main__":
    unittest.main()

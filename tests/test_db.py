from datetime import datetime, timezone
import unittest

from contest_calendar.db import Store
from contest_calendar.models import ContestEvent


class StoreTests(unittest.TestCase):
    def test_dryrun_record_still_needs_real_sync(self):
        store = Store(":memory:")
        try:
            store.init()
            event = ContestEvent(
                source="ctftime",
                external_id="42",
                title="CTF: Test",
                start_time=datetime(2026, 1, 1, tzinfo=timezone.utc),
                end_time=datetime(2026, 1, 2, tzinfo=timezone.utc),
                url="https://example.test",
            )
            store.upsert_events([event])
            store.save_sync_record(
                event_id=event.id,
                provider="google",
                calendar_event_id=f"dryrun-{event.id}",
                last_fingerprint=event.fingerprint(),
            )

            pending = store.events_needing_sync("google")

            self.assertEqual(len(pending), 1)
            self.assertEqual(pending[0].event.id, event.id)
        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()

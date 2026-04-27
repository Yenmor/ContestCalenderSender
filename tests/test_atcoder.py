from datetime import timedelta
import unittest

from contest_calendar.platforms.atcoder import (
    parse_atcoder_duration,
    parse_atcoder_start,
)


class AtCoderParserTests(unittest.TestCase):
    def test_parse_atcoder_duration(self):
        self.assertEqual(
            parse_atcoder_duration("02:30"),
            timedelta(hours=2, minutes=30),
        )

    def test_parse_atcoder_start_is_utc(self):
        parsed = parse_atcoder_start("2026-05-02(Sat) 21:00")
        self.assertIsNotNone(parsed.tzinfo)
        self.assertEqual(parsed.hour, 12)


if __name__ == "__main__":
    unittest.main()

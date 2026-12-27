import sys
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, "custom_components/wakepulse")
from schedule import upcoming

class Schedule(unittest.TestCase):
    def test_times(self):
        zone = ZoneInfo("Europe/Copenhagen")
        def check(start, time, expected, days=None):
            now = datetime.fromisoformat(start).replace(tzinfo=zone)
            alarm = dict(enabled=True, time=time, days=days or [])
            self.assertEqual(datetime.fromtimestamp(upcoming(alarm, now), zone).isoformat(), expected)
            alarm["enabled"] = False
            self.assertIsNone(upcoming(alarm, now))
        check("2026-12-27T09:00","09:00","2026-12-28T09:00:00+01:00")
        check("2026-12-27T06:00","08:30","2026-12-28T08:30:00+01:00",[0])
        check("2026-03-29T01:00","02:30","2026-03-30T02:30:00+02:00")
        check("2026-10-25T02:31","02:30","2026-10-26T02:30:00+01:00")

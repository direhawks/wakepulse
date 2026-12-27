"""Resolve wall-clock alarms, skipping absent minutes and avoiding double DST rings."""
from datetime import datetime, timedelta, timezone


def upcoming(item, now):
    if not item["enabled"]:
        return None
    h, m = map(int, item["time"].split(":"))
    for offset in range(15):
        day = now.date() + timedelta(days=offset)
        if item["days"] and day.weekday() not in item["days"]:
            continue
        target = datetime(day.year, day.month, day.day, h, m, tzinfo=now.tzinfo)
        utc = target.astimezone(timezone.utc)
        if utc.astimezone(now.tzinfo) != target:
            continue
        if utc > now.astimezone(timezone.utc):
            return utc.timestamp()
    raise ValueError("No matching day")

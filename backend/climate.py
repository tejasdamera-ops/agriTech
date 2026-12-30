"""Monthly historical weather context; no future weather forecast is inferred."""

import csv
from calendar import monthrange
from datetime import date, timedelta
from functools import lru_cache
from statistics import mean

from ml.data import ROOT


@lru_cache(maxsize=1)
def archive_rows():
    path = ROOT / "data/processed/weather_monthly.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def seasonal_context(district, start, duration):
    """Prorate historical calendar-month means by growing-period days."""
    cutoff = min(start.year, date.today().year) - 1
    months = {}
    years = set()
    for row in archive_rows():
        if row["district"] != district:
            continue
        year, month = map(int, row["month"].split("-"))
        days = int(row["days"])
        if year > cutoff or days != monthrange(year, month)[1]:
            continue
        months.setdefault(month, []).append(
            (float(row["temperature_c"]), float(row["rainfall_mm"]) / days)
        )
        years.add(year)
    end = start + timedelta(days=duration)
    cursor = start
    temp_total = rainfall = 0.0
    while cursor < end:
        next_month = date(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1)
        count = (min(next_month, end) - cursor).days
        records = months.get(cursor.month, [])
        if len(records) < 3:
            return None
        temp_total += mean(t for t, _ in records) * count
        rainfall += mean(r for _, r in records) * count
        cursor = next_month
    return {
        "temperature": round(temp_total / duration, 1),
        "rainfall": round(rainfall, 1),
        "period": f"{min(years)}–{max(years)}",
        "source": "Open-Meteo historical monthly reanalysis; prorated seasonal context",
    }

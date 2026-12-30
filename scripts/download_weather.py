"""Retrieve Open-Meteo daily reanalysis and aggregate complete months for context."""

import argparse
import csv
from collections import defaultdict
from datetime import date
from statistics import mean

import httpx

from ml.data import DISTRICTS, ROOT


def download(start: str, end: str):
    start_date, end_date = date.fromisoformat(start), date.fromisoformat(end)
    if not start_date <= end_date < date.today():
        raise ValueError("Select a completed period before today")

    rows = []
    grouped = defaultdict(list)
    with httpx.Client(timeout=30) as client:
        for district in DISTRICTS:
            response = client.get(
                "https://archive-api.open-meteo.com/v1/archive",
                params={
                    "latitude": district["lat"],
                    "longitude": district["lon"],
                    "start_date": start,
                    "end_date": end,
                    "daily": "temperature_2m_mean,precipitation_sum",
                    "timezone": "Asia/Kolkata",
                },
            )
            response.raise_for_status()
            daily = response.json()["daily"]
            count = 0
            for day, temp, rain in zip(
                daily["time"], daily["temperature_2m_mean"], daily["precipitation_sum"]
            ):
                if temp is None or rain is None:
                    continue
                row = {
                    "district": district["name"],
                    "date": day,
                    "temperature_c": temp,
                    "rainfall_mm": rain,
                    "provenance": "Open-Meteo gridded reanalysis",
                }
                rows.append(row)
                grouped[(district["name"], day[:7])].append((float(temp), float(rain)))
                count += 1
            print(district["name"], count, "daily records")
    if not rows:
        raise ValueError("No archive data was received")
    out = ROOT / "data/raw/weather_daily.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    monthly = ROOT / "data/processed/weather_monthly.csv"
    monthly.parent.mkdir(parents=True, exist_ok=True)
    with monthly.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=["district", "month", "temperature_c", "rainfall_mm", "days", "provenance"],
        )
        writer.writeheader()
        for (district, month), values in sorted(grouped.items()):
            writer.writerow(
                {
                    "district": district,
                    "month": month,
                    "temperature_c": round(mean(x[0] for x in values), 2),
                    "rainfall_mm": round(sum(x[1] for x in values), 2),
                    "days": len(values),
                    "provenance": "Open-Meteo gridded reanalysis",
                }
            )
    print(f"Saved {len(rows)} daily records and {len(grouped)} monthly summaries")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="2021-01-01")
    parser.add_argument("--end", default="2025-12-31")
    args = parser.parse_args()
    download(args.start, args.end)

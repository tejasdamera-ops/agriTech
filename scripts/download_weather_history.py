"""Long Open-Meteo daily reanalysis aligned with APY crop years, for yield-model features."""

import argparse
import csv
import json
import time

import httpx

from ml.data import DISTRICTS, ROOT

# District centres for the undivided Telangana districts named in the APY series.
EXTRA = {
    "ADILABAD": (19.6641, 78.5320),
    "MEDAK": (18.0460, 78.2630),
    "NALGONDA": (17.0575, 79.2671),
    "RANGAREDDI": (17.3000, 78.2000),
}
APY_NAME = {"Mahabubnagar": "MAHBUBNAGAR"}
VARIABLES = "temperature_2m_mean,temperature_2m_max,precipitation_sum,et0_fao_evapotranspiration"


def locations():
    places = {APY_NAME.get(d["name"], d["name"].upper()): (d["lat"], d["lon"]) for d in DISTRICTS}
    return {**places, **EXTRA}


def download(start, end):
    out = ROOT / "data/raw/weather_daily_history.csv"
    fields = ["district", "date", "tmean", "tmax", "rain_mm", "et0_mm", "provenance"]
    total = 0
    with httpx.Client(timeout=120) as client, out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for name, (lat, lon) in sorted(locations().items()):
            for attempt in range(6):
                try:
                    response = client.get(
                        "https://archive-api.open-meteo.com/v1/archive",
                        params={
                            "latitude": lat,
                            "longitude": lon,
                            "start_date": start,
                            "end_date": end,
                            "daily": VARIABLES,
                            "timezone": "Asia/Kolkata",
                        },
                    )
                    if response.status_code != 429:
                        break
                except httpx.TransportError:
                    if attempt == 5:
                        raise
                # Long archive requests count as many API calls; respect the per-minute limit.
                time.sleep(65 * (attempt + 1))
            response.raise_for_status()
            daily = response.json()["daily"]
            count = 0
            for values in zip(
                daily["time"],
                daily["temperature_2m_mean"],
                daily["temperature_2m_max"],
                daily["precipitation_sum"],
                daily["et0_fao_evapotranspiration"],
            ):
                if any(v is None for v in values):
                    continue
                writer.writerow(
                    dict(zip(fields, (name, *values, "Open-Meteo gridded reanalysis")))
                )
                count += 1
            total += count
            print(name, count, "daily records")
    (ROOT / "data/raw/weather_daily_history.json").write_text(
        json.dumps(
            {
                "source": "https://open-meteo.com/en/docs/historical-weather-api",
                "license": "CC BY 4.0",
                "period": [start, end],
                "variables": VARIABLES,
                "locations": {k: list(v) for k, v in locations().items()},
                "records": total,
                "note": "District-centre grid point; approximate for district-wide yields.",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Saved {total} daily records to {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="1997-01-01")
    parser.add_argument("--end", default="2020-05-31")
    args = parser.parse_args()
    download(args.start, args.end)

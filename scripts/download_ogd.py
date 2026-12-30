"""Download historical AGMARKNET mandi prices for Telangana from data.gov.in (OGD).

Default resource: "Variety-wise Daily Market Prices Data of Commodity" (2002 onward). The API key
is read from AGMARKNET_API_KEY in .env and never written to disk or logs.

Network notes (verified Dec 2026): the OGD gateway stalls requests that carry the default
python-httpx user agent, and some networks have a broken IPv6 route to it, so requests use IPv4
and a plain client name.
"""

import argparse
import csv
import os
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

from ml.data import ROOT

HISTORICAL = "35985678-0d79-46b4-9ed6-6f13308a1d24"
CURRENT = "9ef84268-d588-465a-a308-a864a43d0070"
COMMODITIES = ["Maize", "Cotton", "Paddy(Dhan)(Common)", "Groundnut", "Dry Chillies"]
DISTRICTS = ["Warangal", "Karimnagar", "Khammam", "Nizamabad", "Mahbubnagar"]
PAGE = 10000


def client():
    return httpx.Client(
        transport=httpx.HTTPTransport(local_address="0.0.0.0", retries=2),
        headers={"User-Agent": "AgriPlanAI/1.0", "Accept": "application/json"},
        timeout=httpx.Timeout(120, connect=30),
    )


def api_key():
    load_dotenv(ROOT / ".env")
    key = os.getenv("AGMARKNET_API_KEY")
    if not key:
        raise SystemExit("Set AGMARKNET_API_KEY in .env first.")
    return key


def fetch(http, resource, key, filters, offset, limit=PAGE):
    for attempt in range(5):
        try:
            response = http.get(
                f"https://api.data.gov.in/resource/{resource}",
                params={"api-key": key, "format": "json", "offset": offset, "limit": limit, **filters},
            )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError):
            if attempt == 4:
                raise SystemExit(
                    "OGD request failed repeatedly; check the key, connectivity and resource ID."
                ) from None
            time.sleep(5 * (attempt + 1))


def download(output, commodities=COMMODITIES, districts=DISTRICTS, resource=HISTORICAL):
    key = api_key()
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = None
    total = 0
    with client() as http, output.open("w", encoding="utf-8", newline="") as stream:
        writer = None
        for district in districts:
            for commodity in commodities:
                filters = {
                    "filters[State]": "Telangana",
                    "filters[District]": district,
                    "filters[Commodity]": commodity,
                }
                offset = 0
                while True:
                    payload = fetch(http, resource, key, filters, offset)
                    batch = payload.get("records") or []
                    if not batch:
                        break
                    if writer is None:
                        fields = list(batch[0])
                        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
                        writer.writeheader()
                    writer.writerows(batch)
                    offset += len(batch)
                    total += len(batch)
                    if offset >= int(payload.get("total") or 0) or len(batch) < PAGE:
                        break
                print(f"{district} / {commodity}: {offset} rows", flush=True)
    if not total:
        raise SystemExit("The resource returned no Telangana rows.")
    print(f"Downloaded {total} rows to {output}. Import with python -m ml.data --input ...")
    return total


def current(limit=1000):
    """Today's Telangana mandi prices from the current-day OGD resource (live)."""
    key = api_key()
    with client() as http:
        payload = fetch(http, CURRENT, key, {"filters[state.keyword]": "Telangana"}, 0, limit)
    return payload.get("records") or [], payload.get("updated_date")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=str(ROOT / "data/raw/ogd_telangana.csv"))
    parser.add_argument("--resource-id", default=HISTORICAL)
    args = parser.parse_args()
    download(args.output, resource=args.resource_id)

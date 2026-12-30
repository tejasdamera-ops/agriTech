"""Download district Area-Production-Yield (APY) history and keep Telangana-region rows.

The APY series is compiled by the Directorate of Economics and Statistics (DES), Ministry of
Agriculture & Farmers Welfare. Direct government endpoints (data.gov.in, aps.dac.gov.in) were not
reachable from the build environment, so a public GitHub mirror of the DES export is used and its
SHA-256 is recorded. Values are observed government statistics, never synthetic.
"""

import argparse
import csv
import hashlib
import io
import json
from datetime import date

import httpx

from ml.data import ROOT

MIRROR = (
    "https://raw.githubusercontent.com/codeMaster-2004/"
    "Analying-Crop-Production-Across-India/HEAD/APY.csv"
)
ORIGINAL = "https://data.desagri.gov.in/website/crops-apy-report-web"
# Undivided (pre-2014) Telangana districts appear under Andhra Pradesh in the APY export.
TELANGANA_REGION = {
    "ADILABAD",
    "HYDERABAD",
    "KARIMNAGAR",
    "KHAMMAM",
    "MAHBUBNAGAR",
    "MEDAK",
    "NALGONDA",
    "NIZAMABAD",
    "RANGAREDDI",
    "WARANGAL",
}
CROPS = {
    "Rice": "paddy",
    "Maize": "maize",
    "Cotton(lint)": "cotton",
    "Dry chillies": "chilli",
    "Groundnut": "groundnut",
}
FIELDS = ["state_reported", "district", "crop", "apy_crop", "crop_year", "season", "area_ha", "production", "yield"]


def filter_rows(text):
    kept = []
    for raw in csv.DictReader(io.StringIO(text)):
        row = {k.strip(): (v or "").strip() for k, v in raw.items() if k}
        state, district, crop = row["State"], row["District"].upper(), row["Crop"]
        in_region = state == "Telangana" or (
            state == "Andhra Pradesh" and district in TELANGANA_REGION
        )
        if not in_region or crop not in CROPS or row["Season"] not in ("Kharif", "Rabi"):
            continue
        try:
            area, production = float(row["Area"]), float(row["Production"])
        except ValueError:
            continue
        if area <= 0 or production <= 0:
            continue
        kept.append(
            {
                "state_reported": state,
                "district": district,
                "crop": CROPS[crop],
                "apy_crop": crop,
                "crop_year": int(row["Crop_Year"]),
                "season": row["Season"],
                "area_ha": area,
                "production": production,
                "yield": round(production / area, 4),
            }
        )
    return kept


def download(source=MIRROR):
    with httpx.Client(timeout=120, follow_redirects=True) as client:
        response = client.get(source)
        response.raise_for_status()
    payload = response.content
    rows = filter_rows(payload.decode("utf-8-sig"))
    if not rows:
        raise SystemExit("No Telangana-region APY rows found; inspect the source columns.")
    out = ROOT / "data/raw/apy_telangana.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: (r["district"], r["crop"], r["season"], r["crop_year"])))
    meta = {
        "provenance": "observed",
        "publisher": "Directorate of Economics and Statistics, MoA&FW (APY district statistics)",
        "original_url": ORIGINAL,
        "retrieved_from": source,
        "retrieved": date.today().isoformat(),
        "source_sha256": hashlib.sha256(payload).hexdigest(),
        "rows": len(rows),
        "years": [min(r["crop_year"] for r in rows), max(r["crop_year"] for r in rows)],
        "units": "area hectares; production tonnes (rice as milled rice, chillies dry) or bales of 170 kg (cotton lint); yield = production/area",
        "crop_year": "APY crop year Y = agricultural year Y to Y+1 (Kharif Jun-Oct Y, Rabi Nov Y-Mar Y+1)",
        "license": "Government Open Data License - India (verify on the DES export); mirror is unofficial",
        "limitations": "1997-2012 rows are undivided Telangana districts reported under Andhra Pradesh; districts were reorganised in Oct 2016, so later rows cover smaller areas under the same names.",
    }
    (ROOT / "data/raw/apy_telangana.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Saved {len(rows)} Telangana-region APY rows to {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default=MIRROR)
    download(parser.parse_args().source)

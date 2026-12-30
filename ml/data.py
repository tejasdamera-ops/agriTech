"""CSV generation and import. Market observations and demo rows remain separate."""

import argparse
import csv
import json
import math
import random
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
FIELDS = [
    "date",
    "state",
    "district",
    "market",
    "crop",
    "variety",
    "min_price",
    "max_price",
    "modal_price",
    "arrivals",
    "provenance",
]
CROPS = json.loads((ROOT / "data/crops.json").read_text(encoding="utf-8"))
DISTRICTS = json.loads((ROOT / "data/districts.json").read_text(encoding="utf-8"))
ALIASES = {
    "maize": "maize",
    "corn": "maize",
    "cotton": "cotton",
    "cotton kapas": "cotton",
    "paddy(dhan)(common)": "paddy",
    "paddy(dhan)(basmati)": "paddy",
    "paddy": "paddy",
    "groundnut": "groundnut",
    "dry chillies": "chilli",
    "chillies": "chilli",
    "chilli": "chilli",
    "chilli red": "chilli",
    "red chilli": "chilli",
}


# AGMARKNET spells some district names differently from the app's district list.
DISTRICT_ALIASES = {"Mahbubnagar": "Mahabubnagar", "Mahaboobnagar": "Mahabubnagar"}
# Products that are not comparable with the planner's yield basis (kapas, whole dry chilli).
EXCLUDED_VARIETIES = {("cotton", "cotton (ginned)"), ("chilli", "talu")}
OUTLIER_FACTOR = 3.0


def month_index(value):
    return value.year * 12 + value.month - 1


def month_date(index):
    return date(index // 12, index % 12 + 1, 1)


def generate_demo(path):
    rng = random.Random(42)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        for district in DISTRICTS:
            for crop in CROPS:
                shock = 0.0
                for i in range(month_index(date(2010, 1, 1)), month_index(date(2026, 12, 1))):
                    d = month_date(i)
                    shock = 0.65 * shock + rng.gauss(0, 0.045)
                    seasonal = 0.10 * math.sin((d.month + crop["duration"] / 30) * math.tau / 12)
                    drift = 0.76 + 0.0012 * (i - month_index(date(2010, 1, 1)))
                    price = round(
                        crop["base_price"]
                        * (drift + seasonal + shock + rng.uniform(-0.035, 0.035)),
                        2,
                    )
                    writer.writerow(
                        dict(
                            date=d.isoformat(),
                            state="Telangana",
                            district=district["name"],
                            market=district["market"],
                            crop=crop["id"],
                            variety="Synthetic unspecified",
                            min_price=round(price * 0.94, 2),
                            max_price=round(price * 1.06, 2),
                            modal_price=price,
                            arrivals=round(rng.uniform(50, 500)),
                            provenance="synthetic",
                        )
                    )
    return path


def parse_date(value):
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError("Invalid date")


def clean_csv(source, output, provenance, unit="quintal", min_months=0):
    if provenance not in ("observed", "synthetic"):
        raise ValueError("Provenance must be explicit")
    seen, cleaned, rejected = set(), [], 0
    with Path(source).open(encoding="utf-8-sig", newline="") as file:
        for raw in csv.DictReader(file):
            row = {
                k.lower().strip().replace(" ", "_"): str(v or "").strip()
                for k, v in raw.items()
                if k
            }
            try:
                crop = ALIASES[row.get("crop", row.get("commodity", "")).lower()]
                d = parse_date(row.get("date", row.get("arrival_date", "")))
                state = row.get("state", "Telangana").title()
                district, market = row["district"].title(), row["market"].title()
                # The newer OGD feed appends APMC to the same market names.
                market = market.removesuffix(" Apmc").strip()
                district = DISTRICT_ALIASES.get(district, district)
                variety = row.get("variety", "").lower()
                if (crop, variety) in EXCLUDED_VARIETIES or (
                    crop == "cotton" and "ginned" in variety and "unginned" not in variety
                ):
                    raise ValueError("Non-comparable product")
                if state != "Telangana" or not district or not market or d > date.today():
                    raise ValueError("Coverage/date")
                factor = {"quintal": 1, "kg": 100, "tonne": 0.1}[unit]
                modal = float(row["modal_price"].replace(",", "")) * factor
                low = float((row.get("min_price") or row["modal_price"]).replace(",", "")) * factor
                high = float((row.get("max_price") or row["modal_price"]).replace(",", "")) * factor
                if not (
                    0 < low <= modal <= high < 200000
                    and all(math.isfinite(x) for x in (low, modal, high))
                ):
                    raise ValueError("Inconsistent prices")
                arrivals = float(row["arrivals"]) if row.get("arrivals") else None
                if arrivals is not None and (not math.isfinite(arrivals) or arrivals < 0):
                    arrivals = None
                result = dict(
                    date=d.isoformat(),
                    state=state,
                    district=district,
                    market=market,
                    crop=crop,
                    variety=row.get("variety") or "Unspecified",
                    min_price=low,
                    max_price=high,
                    modal_price=modal,
                    arrivals=arrivals,
                    provenance=provenance,
                )
                key = tuple(result[k] for k in ("date", "district", "market", "crop", "variety"))
                if key in seen:
                    rejected += 1
                    continue
                seen.add(key)
                cleaned.append(result)
            except (ValueError, KeyError, TypeError):
                rejected += 1
    if not cleaned:
        raise ValueError("No usable rows; inspect columns, coverage, units and crop naming")
    # Remove likely unit or entry errors: modal prices far from that crop's month median.
    by_month = defaultdict(list)
    for row in cleaned:
        by_month[(row["crop"], row["date"][:7])].append(row["modal_price"])
    medians = {k: median(v) for k, v in by_month.items()}
    kept = [
        r
        for r in cleaned
        if 1 / OUTLIER_FACTOR
        <= r["modal_price"] / medians[(r["crop"], r["date"][:7])]
        <= OUTLIER_FACTOR
    ]
    # Markets reporting only sporadically cannot support a monthly forecast; drop them.
    months = defaultdict(set)
    for r in kept:
        months[(r["district"], r["market"])].add(r["date"][:7])
    kept = [r for r in kept if len(months[(r["district"], r["market"])]) >= min_months]
    rejected += len(cleaned) - len(kept)
    cleaned = sorted(kept, key=lambda r: (r["district"], r["market"], r["crop"], r["date"]))
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(cleaned)
    return {
        "accepted": len(cleaned),
        "rejected_or_duplicate": rejected,
        "provenance": provenance,
        "first_date": min((r["date"] for r in cleaned), default=None),
        "last_date": max((r["date"] for r in cleaned), default=None),
        "markets": len({(r["district"], r["market"]) for r in cleaned}),
        "districts": len({r["district"] for r in cleaned}),
    }


def load_monthly(path):
    groups = defaultdict(list)
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            groups[
                (
                    row["district"],
                    row["market"],
                    row["crop"],
                    row["provenance"],
                    month_index(parse_date(row["date"])),
                )
            ].append(float(row["modal_price"]))
    series = defaultdict(dict)
    for (*key, month), prices in groups.items():
        series[tuple(key)][month] = median(prices)
    return dict(series)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--input")
    parser.add_argument("--unit", choices=["quintal", "kg", "tonne"], default="quintal")
    parser.add_argument("--source-url")
    parser.add_argument("--license", default="Verify license on original resource")
    parser.add_argument("--min-months", type=int, default=36)
    args = parser.parse_args()
    if args.demo:
        print(generate_demo(ROOT / "data/demo/market_prices.csv"))
    elif args.input and args.source_url:
        result = clean_csv(
            args.input,
            ROOT / "data/processed/observed.csv",
            "observed",
            args.unit,
            min_months=args.min_months,
        )
        print(result)
        (ROOT / "data/processed/import_metadata.json").write_text(
            json.dumps(
                {
                    **result,
                    "source_url": args.source_url,
                    "import_date": date.today().isoformat(),
                    "input_unit": args.unit,
                    "license": args.license,
                    "coverage": "Telangana filtered market rows",
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    else:
        parser.error("Use --demo or --input FILE --source-url URL")

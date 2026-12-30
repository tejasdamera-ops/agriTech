"""SQLite persistence, with reference tables and saved plan snapshots."""

import os
import json
import hashlib
from datetime import datetime, timezone
from sqlalchemy import (
    create_engine,
    MetaData,
    Table,
    Column,
    Integer,
    String,
    Float,
    JSON,
    ForeignKey,
    UniqueConstraint,
    select,
    delete,
)
from sqlalchemy.dialects.sqlite import insert
from ml.data import ROOT, CROPS, DISTRICTS
from backend.forecast import metadata

engine = create_engine(
    os.getenv("AGRIPLAN_DB", f"sqlite:///{ROOT / 'agriplan.sqlite3'}"),
    connect_args={"check_same_thread": False},
)
schema = MetaData()
crops = Table(
    "crops",
    schema,
    Column("id", String, primary_key=True),
    Column("name", String, nullable=False),
    Column("te", String, nullable=False),
)
districts = Table(
    "districts",
    schema,
    Column("name", String, primary_key=True),
    Column("lat", Float),
    Column("lon", Float),
)
markets = Table(
    "markets",
    schema,
    Column("id", Integer, primary_key=True),
    Column("district", ForeignKey("districts.name")),
    Column("name", String),
    UniqueConstraint("district", "name"),
)
requirements = Table(
    "crop_requirements",
    schema,
    Column("crop_id", ForeignKey("crops.id"), primary_key=True),
    Column("details", JSON),
)
costs = Table(
    "cultivation_costs",
    schema,
    Column("crop_id", ForeignKey("crops.id"), primary_key=True),
    Column("breakdown", JSON),
    Column("provenance", String),
)
yields = Table(
    "historical_yields",
    schema,
    Column("crop_id", ForeignKey("crops.id"), primary_key=True),
    Column("year", String, primary_key=True),
    Column("kg_ha", Float),
    Column("source", String),
)
prices = Table(
    "historical_market_prices",
    schema,
    Column("id", Integer, primary_key=True),
    Column("crop_id", ForeignKey("crops.id")),
    Column("market_id", ForeignKey("markets.id")),
    Column("date", String),
    Column("variety", String),
    Column("min_price", Float),
    Column("max_price", Float),
    Column("modal_price", Float),
    Column("arrivals", Float),
    Column("provenance", String),
    UniqueConstraint("crop_id", "market_id", "date", "variety", "provenance"),
)
profiles = Table(
    "farm_profiles",
    schema,
    Column("id", Integer, primary_key=True),
    Column("details", JSON, nullable=False),
)
plans = Table(
    "crop_plans",
    schema,
    Column("id", Integer, primary_key=True),
    Column("profile_id", ForeignKey("farm_profiles.id")),
    Column("name", String),
    Column("created_at", String),
    Column("result", JSON),
)
recommendations = Table(
    "recommendations",
    schema,
    Column("plan_id", ForeignKey("crop_plans.id"), primary_key=True),
    Column("crop_id", ForeignKey("crops.id"), primary_key=True),
    Column("rank", Integer),
    Column("score", Float),
)
models = Table(
    "model_metadata",
    schema,
    Column("provenance", String, primary_key=True),
    Column("details", JSON),
)
sources = Table(
    "data_sources", schema, Column("name", String, primary_key=True), Column("details", JSON)
)
dataset_imports = Table(
    "dataset_imports",
    schema,
    Column("provenance", String, primary_key=True),
    Column("sha256", String, nullable=False),
)


def initialize():
    import csv

    schema.create_all(engine)
    with engine.begin() as con:
        for c in CROPS:
            con.execute(
                insert(crops)
                .values(id=c["id"], name=c["name"], te=c["te"])
                .on_conflict_do_update(
                    index_elements=["id"], set_={"name": c["name"], "te": c["te"]}
                )
            )
            details = {
                k: c[k]
                for k in ("duration", "seasons", "soils", "water", "temperature", "rainfall")
            }
            con.execute(
                insert(requirements)
                .values(
                    crop_id=c["id"],
                    details=details,
                )
                .on_conflict_do_update(index_elements=["crop_id"], set_={"details": details})
            )
            con.execute(
                insert(costs)
                .values(crop_id=c["id"], breakdown=c["costs"], provenance="synthetic")
                .on_conflict_do_update(
                    index_elements=["crop_id"],
                    set_={"breakdown": c["costs"], "provenance": "synthetic"},
                )
            )
            for year, value in zip(["2023-24", "2024-25"], c["yield_kg_ha"]):
                con.execute(
                    insert(yields)
                    .values(
                        crop_id=c["id"],
                        year=year,
                        kg_ha=value,
                        source="Telangana SEO 2026 Fig 5.15",
                    )
                    .on_conflict_do_update(
                        index_elements=["crop_id", "year"],
                        set_={"kg_ha": value, "source": "Telangana SEO 2026 Fig 5.15"},
                    )
                )
        for d in DISTRICTS:
            con.execute(
                insert(districts)
                .values(name=d["name"], lat=d["lat"], lon=d["lon"])
                .on_conflict_do_nothing()
            )
            con.execute(
                insert(markets)
                .values(district=d["name"], name=d["market"])
                .on_conflict_do_nothing()
            )
        for path in (ROOT / "data/demo/market_prices.csv", ROOT / "data/processed/observed.csv"):
            if not path.exists():
                continue
            provenance = "observed" if path.stem == "observed" else "synthetic"
            fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
            previous = con.execute(
                select(dataset_imports.c.sha256).where(dataset_imports.c.provenance == provenance)
            ).scalar_one_or_none()
            if previous == fingerprint:
                continue
            with path.open(encoding="utf-8-sig", newline="") as file:
                rows = list(csv.DictReader(file))
            for d, m in {(r["district"], r["market"]) for r in rows}:
                con.execute(insert(districts).values(name=d).on_conflict_do_nothing())
                con.execute(insert(markets).values(district=d, name=m).on_conflict_do_nothing())
            lookup = {(r.district, r.name): r.id for r in con.execute(select(markets))}
            payload = [
                dict(
                    crop_id=r["crop"],
                    market_id=lookup[r["district"], r["market"]],
                    date=r["date"],
                    variety=r["variety"],
                    min_price=float(r["min_price"]),
                    max_price=float(r["max_price"]),
                    modal_price=float(r["modal_price"]),
                    arrivals=float(r["arrivals"]) if r["arrivals"] else None,
                    provenance=r["provenance"],
                )
                for r in rows
            ]
            if payload:
                # These rows are a reproducible materialization of each separate CSV.
                con.execute(delete(prices).where(prices.c.provenance == payload[0]["provenance"]))
                for offset in range(0, len(payload), 10000):
                    con.execute(
                        insert(prices).on_conflict_do_nothing(), payload[offset : offset + 10000]
                    )
                statement = insert(dataset_imports).values(
                    provenance=provenance, sha256=fingerprint
                )
                con.execute(
                    statement.on_conflict_do_update(
                        index_elements=["provenance"], set_={"sha256": fingerprint}
                    )
                )
        for m in metadata():
            statement = insert(models).values(provenance=m["provenance"], details=m)
            con.execute(
                statement.on_conflict_do_update(index_elements=["provenance"], set_={"details": m})
            )
        for s in json.loads((ROOT / "data/sources.json").read_text(encoding="utf-8")):
            statement = insert(sources).values(name=s["name"], details=s)
            con.execute(
                statement.on_conflict_do_update(index_elements=["name"], set_={"details": s})
            )


def locations():
    with engine.connect() as con:
        return [
            dict(r._mapping)
            for r in con.execute(
                select(
                    districts.c.name.label("name"),
                    districts.c.lat,
                    districts.c.lon,
                    markets.c.name.label("market"),
                )
                .join(markets, markets.c.district == districts.c.name)
                .order_by(districts.c.name, markets.c.name)
            )
        ]


def save(name, result):
    with engine.begin() as con:
        pid = con.execute(profiles.insert().values(details=result["profile"])).inserted_primary_key[
            0
        ]
        plan_id = con.execute(
            plans.insert().values(
                profile_id=pid,
                name=name,
                created_at=datetime.now(timezone.utc).isoformat(),
                result=result,
            )
        ).inserted_primary_key[0]
        for i, c in enumerate(result["recommendations"], 1):
            con.execute(
                recommendations.insert().values(
                    plan_id=plan_id, crop_id=c["crop"], rank=i, score=c["score"]
                )
            )
    return plan_id


def list_plans():
    with engine.connect() as con:
        return [dict(r._mapping) for r in con.execute(select(plans).order_by(plans.c.id.desc()))]


if __name__ == "__main__":
    initialize()
    print("Database initialized")

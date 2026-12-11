"""Validate the historical case-study extraction independently of Virtual DRC."""

import csv
from datetime import date
from pathlib import Path

rows = list(csv.DictReader((Path(__file__).parent / "outbreaks.csv").open()))
for row in rows:
    assert date.fromisoformat(row["declared_start"]) <= date.fromisoformat(
        row["declared_end"]
    )
    assert 0 <= int(row["deaths"]) <= int(row["cases"])
    assert row["country"] == "COD" and row["value_kind"] == "observed"
    print(
        row["outbreak_id"],
        "reported deaths / reported cases",
        round(int(row["deaths"]) / int(row["cases"]), 4),
    )

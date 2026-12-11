"""Versioned historical report observations, separate from Virtual DRC."""

import hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def run():
    sources = {
        s["id"]: s
        for s in json.loads((ROOT / "data/phase3/sources.json").read_text())
        if s["path"].endswith(".html")
    }
    rows = []

    def add(
        id,
        outbreak,
        source,
        reported,
        start,
        end,
        cases,
        deaths,
        confirmed=None,
        probable=None,
        definition="confirmed and probable",
        onset_start=None,
        onset_end=None,
    ):
        rows.append(
            dict(
                data_as_of="2020-07-03" if id == "WHO-NK-20200703" else end,
                report_id=id,
                outbreak_id=outbreak,
                source_id=source,
                reported_on=reported,
                report_date_precision=(
                    "day" if reported else "not specified for this historical entry"
                ),
                observation_start=start,
                observation_end=end,
                observation_period_type="declared outbreak interval, not individual onset dates",
                onset_start=onset_start,
                onset_end=onset_end,
                cases=cases,
                deaths=deaths,
                confirmed=confirmed,
                probable=probable,
                case_definition=definition,
                value_kind="observed",
                revision_of=None,
                revision_status="source-specific snapshot; chronology of revision unverified",
                case_fatality_proportion=deaths / cases,
            )
        )

    add(
        "WHO-NK-20200703",
        "COD-east-2018-2020",
        "who-2018-2020",
        None,
        "2018-08-01",
        "2020-06-25",
        3481,
        2299,
        3323,
        158,
    )
    add(
        "WHO-EQ-20201118",
        "COD-equateur-2020",
        "who-2020",
        "2020-11-18",
        "2020-06-01",
        "2020-11-18",
        130,
        55,
        119,
        11,
    )
    add(
        "WHO-NK-20210504",
        "COD-northkivu-2021",
        "who-2021",
        "2021-05-04",
        "2021-02-07",
        "2021-05-03",
        12,
        6,
        11,
        1,
        onset_start="2021-01-25",
        onset_end="2021-02-26",
    )
    add(
        "CDC-NK-snapshot",
        "COD-east-2018-2020",
        "cdc-history",
        None,
        "2018-08-01",
        "2020-06-25",
        3481,
        2299,
        definition="reported cases; classification not restated in chronology",
    )
    add(
        "CDC-EQ-snapshot",
        "COD-equateur-2020",
        "cdc-history",
        None,
        "2020-06-01",
        "2020-11-18",
        130,
        55,
        definition="reported cases; classification not restated in chronology",
    )
    add(
        "CDC-NK2021-snapshot",
        "COD-northkivu-2021",
        "cdc-history",
        None,
        "2021-02-07",
        "2021-05-03",
        12,
        6,
        definition="reported cases; classification not restated in chronology",
    )
    add(
        "UKHSA-NK-snapshot",
        "COD-east-2018-2020",
        "ukhsa-history",
        None,
        "2018-08-01",
        "2020-06-25",
        3470,
        2287,
        definition="reported cases; classification not restated in historical entry",
    )
    comparisons = []
    for r in rows[3:]:
        reference = next(x for x in rows[:3] if x["outbreak_id"] == r["outbreak_id"])
        comparisons.append(
            dict(
                reference_report=reference["report_id"],
                comparison_report=r["report_id"],
                case_difference=r["cases"] - reference["cases"],
                death_difference=r["deaths"] - reference["deaths"],
                independent_data_collection=False,
                interpretation="Cross-publisher consistency check; shared surveillance origins, not independent ascertainment validation.",
            )
        )
    out = dict(
        schema_version=1,
        module="ebola",
        records=rows,
        sources=list(sources.values()),
        comparisons=comparisons,
        limitations=[
            "Pilot covers three historical outbreaks; not a complete DRC outbreak chronology.",
            "Cumulative end-of-outbreak records do not reconstruct an epidemic curve or transmission parameters.",
            "WHO 2018–2020 numbers are labelled as of 3 July 2020; this is a data cutoff, not a verified page publication date.",
            "CDC notes four Uganda-confirmed cross-border cases were recorded in both countries, with deaths in DRC. Avoid adding country totals.",
            "UKHSA discrepancy is retained unresolved; no source is silently overwritten.",
            "CFR here is a reported death/case ratio, not an infection-fatality estimate or adjusted risk.",
        ],
    )
    (ROOT / "modules/ebola/data/reports.json").write_text(
        json.dumps(out, indent=2) + "\n"
    )
    print("Ebola historical records", len(rows))


if __name__ == "__main__":
    run()

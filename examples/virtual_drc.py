"""Run after build: python examples/virtual_drc.py --database _site/drc.sqlite"""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from virtual_drc import VirtualDRC
from modules.ebola.interface import EbolaStudy


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--database",default="_site/drc.sqlite")
    args=p.parse_args()
    with VirtualDRC(args.database) as drc:
        province=next(p for p in drc.regions("provinces") if p["name"]=="Equateur")
        zones=drc.regions("zones",parent_id=province["id"])
        result={"snapshot":drc.metadata,"selected_zone":drc.profile(zones[0]["id"]),
            "female_cohorts":drc.cohorts(zones[0]["id"],sex="f"),
            "aggregated_population":drc.aggregate([z["id"] for z in zones])["population"],
            "population_comparison":drc.compare_population(province["id"]),
            "linked_reports":EbolaStudy(drc).reports(region_id=province["id"]),
            "household_scope":drc.household_statistics()["interpretation"]}
        print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=="__main__":main()

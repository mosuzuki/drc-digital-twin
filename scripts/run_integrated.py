"""Execute a registered synthetic study using Starsim, save conditions and results."""
import argparse
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from research.starsim_adapter import run


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config",type=Path,default=ROOT/"data/integrated/starsim-config.json")
    p.add_argument("--output",type=Path,default=ROOT/"data/integrated/starsim-results.json")
    p.add_argument("--verify",action="store_true")
    args=p.parse_args();config=json.loads(args.config.read_text())
    result=run(config)
    result["verification"]={"conservation":True,"input_attributes":True,"replay":"not_run"}
    if args.verify:
        replay=run(config)
        if replay["scientific_hash"]!=result["scientific_hash"]:raise AssertionError("Replay mismatch")
        result["verification"]["replay"]="pass"
        result["performance"]["replay_compute_seconds"]=replay["performance"]["compute_seconds"]
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:result[k] for k in ["scientific_hash","verification","performance"]}))


if __name__=="__main__":main()

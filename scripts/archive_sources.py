"""Create or verify a content-addressed local source archive, without changing inputs."""

import argparse, gzip, hashlib, json, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(destination):
    destination.mkdir(parents=True, exist_ok=True)
    snapshot = json.loads(
        gzip.decompress((ROOT / "data/phase2-snapshot.json.gz").read_bytes())
    )
    records = snapshot["sources"] + json.loads(
        (ROOT / "data/phase3/sources.json").read_text()
    )
    index = []
    for s in records:
        path = ROOT / s["path"]
        sha = s["sha256"]
        target = destination / sha
        if not target.exists():
            if not path.exists():
                raise FileNotFoundError(path)
            if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
                raise ValueError("Input checksum changed: " + str(path))
            shutil.copyfile(path, target)
        if hashlib.sha256(target.read_bytes()).hexdigest() != sha:
            raise ValueError("Archive checksum mismatch: " + sha)
        index.append(
            dict(path=s["path"], sha256=sha, url=s["url"], bytes=target.stat().st_size)
        )
    (destination / "index.json").write_text(json.dumps(index, indent=2) + "\n")
    print(
        json.dumps(
            dict(
                archived_files=len(index),
                bytes=sum(x["bytes"] for x in index),
                destination=str(destination),
            )
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    run(p.parse_args().destination)

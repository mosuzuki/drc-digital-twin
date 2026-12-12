"""Read NCAR/DART's supplied Lorenz-63 case without a Python NetCDF dependency."""

import math
import subprocess


def read(name, variable):
    text = subprocess.check_output(["ncdump", "-v", variable, name + ".nc"], text=True)
    field = text.split("\ndata:")[1].split("\n " + variable + " =")[1].split(";")[0]
    return [float(x) for x in field.strip().split(",")]


truth = read("true_state", "state")
assert len(truth) == 600
for stage in ("preassim", "analysis"):
    assert read(stage, "time") == read("true_state", "time")
    mean = read(stage, "state_mean")
    assert len(mean) == 600
    print(stage, math.sqrt(sum((a - b) ** 2 for a, b in zip(mean, truth)) / len(truth)))

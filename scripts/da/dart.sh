#!/usr/bin/env bash
# Pass a fresh clone of NCAR/DART (this builds in the clone).
set -eu
score=$(realpath "$(dirname "$0")/dart_score.py")
cd "$1"
test "$(git rev-parse HEAD)" = f27b7921d6b0455ed4438abb3c63d262aaa01f16
export NETCDF=${NETCDF:-/usr}
cp build_templates/mkmf.template.gfortran build_templates/mkmf.template
cd models/lorenz_63/work
./quickbuild.sh nompi perfect_model_obs
./quickbuild.sh nompi filter
rm -f obs_seq.out obs_seq.final
./perfect_model_obs
test -s obs_seq.out
./filter
test -s obs_seq.final
ncdump -h analysis.nc
sha256sum obs_seq.out obs_seq.final
python "$score"

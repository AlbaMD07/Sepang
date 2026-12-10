#!/bin/sh
# Sepang 1.1.10 (S1110): 1.1.9 plus the pit road's tarmac as EA's stock pit lane (surface SDT+, Bahrain's bumpiness,
# the race track material's tints and scales). Run from the repo root after build_s119.sh:
#   sh tools/sepang/build_s1110.sh <Sepang - 1.1.5 KMT.swoftyaddon> <EA's bahrain_common.erp>
#   PY = a python with numpy, scipy, zstandard (default: python3)
set -e
PY="${PY:-python3}"
SRC="$1"; BAH="$2"
W=work/s1110; B=builds/s1110
mkdir -p "$W" "$B"
$PY tools/sepang/pitroad.py work/s119/bahrain24.erp "$W/bahrain24.erp" "$B/pitroad.json"
sed 's/"version": "1.1.9"/"version": "1.1.10"/' work/s119/manifest.json > "$W/manifest.json"
# gates: only the collision, the terrain mesh and the pit-lane material changed (the AI, its records and the manifest's
# values are 1.1.9's); the pit road against EA's Bahrain; the race track untouched; drawn road on the collision
$PY tools/sepang/pitroad_check.py work/s119/bahrain24.erp "$W/bahrain24.erp" "$BAH" "$B/pitroad_check.json"
$PY - "$B" <<'PY'
import json, sys
b = sys.argv[1]
c = json.load(open(f"{b}/pitroad_check.json"))
json.dump(c["gates"], open(f"{b}/gates.json", "w"), indent=1)
sys.exit(0 if all(c["gates"].values()) else 1)
PY
$PY tools/sepang/deliver.py "$SRC" "$W/bahrain24.erp" "$W/manifest.json" 1.1.10 out "$B"

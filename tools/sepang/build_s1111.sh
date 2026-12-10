#!/bin/sh
# Sepang 1.1.11 (S1111): 1.1.10 plus the race track's rubbered line, at EA Bahrain's strength, along Sepang's own racing
# line (the track-info map and its tod TGA copy; nothing else). Run from the repo root after build_s1110.sh:
#   sh tools/sepang/build_s1111.sh <Sepang - 1.1.5 KMT.swoftyaddon> <EA's bahrain_common.erp>
#   PY = a python with numpy, scipy, zstandard, pillow, etcpak, texture2ddecoder (default: python3)
set -e
PY="${PY:-python3}"
SRC="$1"; BAH="$2"
W=work/s1111; B=builds/s1111
mkdir -p "$W" "$B"
$PY tools/sepang/trackinfo.py work/s1110/bahrain24.erp "$W/bahrain24.erp" "$B/trackinfo.json"
sed 's/"version": "1.1.10"/"version": "1.1.11"/' work/s1110/manifest.json > "$W/manifest.json"
# gates: only the map's two copies changed; the profile through the mesh as EA's; report: drawn surface vs collision
$PY tools/sepang/trackinfo_check.py work/s1110/bahrain24.erp "$W/bahrain24.erp" "$BAH" "$B/trackinfo_check.json"
$PY - "$B" <<'PY'
import json, sys
b = sys.argv[1]
c = json.load(open(f"{b}/trackinfo_check.json"))
json.dump(c["gates"], open(f"{b}/gates.json", "w"), indent=1)
sys.exit(0 if all(c["gates"].values()) else 1)
PY
$PY tools/sepang/deliver.py "$SRC" "$W/bahrain24.erp" "$W/manifest.json" 1.1.11 out "$B"

#!/bin/sh
# Sepang 1.1.6 (S116): the AI at EA's level, slider and lb_min_time from the levelled records, ERS cap by rule.
# Run from the repo root:  sh tools/sepang/build_s116.sh <Sepang - 1.1.5 KMT.swoftyaddon>
#   PY = a python with numpy, scipy, zstandard (default: python3)
# Reads KMT's and Dubai's tools in place (../kuwait-f1-mod, ../Dubai-Autodrome, ../Buddh-F1 data); changes none of them.
set -e
PY="${PY:-python3}"
SRC="$1"
W=work/s116; B=builds/s116
mkdir -p "$W/base" "$B" data/s115
unzip -o -q "$SRC" track/bahrain24.erp track/manifest.json -d "$W/base"
$PY tools/sepang/measure.py "$W/base/track/bahrain24.erp" "$W/base/track/manifest.json" data/s115/measure.json
$PY tools/sepang/pace_lint.py "$W/base/track/bahrain24.erp" data/s115/pace_lint.json
$PY tools/sepang/level.py "$W/base/track/bahrain24.erp" "$W/bahrain24.erp" "$B/level.json"
$PY tools/sepang/manifest_116.py "$W/bahrain24.erp" "$W/base/track/manifest.json" "$W/manifest.json" "$B/manifest_values.json"
# gates
$PY tools/sepang/measure.py "$W/bahrain24.erp" "$W/manifest.json" "$B/measure.json"
$PY tools/sepang/pace_lint.py "$W/bahrain24.erp" "$B/pace_lint.json"
$PY tools/sepang/cue_shift_check.py "$W/base/track/bahrain24.erp" "$W/bahrain24.erp" "$B/cue_shift.json"
(cd ../kuwait-f1-mod/tools/audit/community/audit && PYTHONPATH=.:../../../package:../../../egoformats \
    $PY origin_test.py "s116=$OLDPWD/$W/bahrain24.erp") | tee "$B/origin_test.txt"
$PY - "$B" <<'PY'
import json, sys
b = sys.argv[1]
m = json.load(open(f"{b}/measure.json")); p = json.load(open(f"{b}/pace_lint.json"))
ok = {"level inside EA p10-p90 at every step": all(m["level"]["inside_p10_p90"]),
      "difficulty 60 at EA's median (+-0.5%)": abs(m["level"]["vs_ea_median_pct"][4]) <= 0.5,
      "braking within 5% of EA's at every step": min(v["pct"] for v in m["braking"].values()) >= -5,
      "slider / records = 1": all(set(v) == {1.0} for v in m["slider_over_records"].values() if v),
      "ai.pace not FAIL": p["status"] != "FAIL"}
for k, v in ok.items():
    print("PASS" if v else "FAIL", k)
json.dump(ok, open(f"{b}/gates.json", "w"), indent=1)
sys.exit(0 if all(ok.values()) else 1)
PY
$PY tools/sepang/deliver.py "$SRC" "$W/bahrain24.erp" "$W/manifest.json" 1.1.6 out "$B"

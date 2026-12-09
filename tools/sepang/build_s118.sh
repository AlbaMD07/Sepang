#!/bin/sh
# Sepang 1.1.8 (S118): 1.1.7 plus the AI's pit entry (a corner round brake lines 908 and 909; the pit block without
# its surge into the pit-road bend). Run from the repo root after build_s117.sh:
#   sh tools/sepang/build_s118.sh <Sepang - 1.1.5 KMT.swoftyaddon>
#   PY = a python with numpy, scipy, zstandard (default: python3)
set -e
PY="${PY:-python3}"
SRC="$1"
W=work/s118; B=builds/s118
mkdir -p "$W" "$B"
$PY tools/sepang/pitentry.py work/s117/bahrain24.erp "$W/bahrain24.erp" "$B/pitentry.json"
sed 's/"version": "1.1.7"/"version": "1.1.8"/' work/s117/manifest.json > "$W/manifest.json"
# gates: 1.1.6's (the main block is byte for byte 1.1.7's), the pit entry's, and what changed
$PY tools/sepang/measure.py "$W/bahrain24.erp" "$W/manifest.json" "$B/measure.json"
$PY tools/sepang/pace_lint.py "$W/bahrain24.erp" "$B/pace_lint.json"
(cd ../kuwait-f1-mod/tools/audit/community/audit && PYTHONPATH=.:../../../package:../../../egoformats \
    $PY origin_test.py "s118=$OLDPWD/$W/bahrain24.erp") | tee "$B/origin_test.txt"
$PY tools/sepang/pit_check.py work/s117/bahrain24.erp "$W/bahrain24.erp" "$B/pitentry.json" "$B/pit_check.json"
$PY - "$B" <<'PY'
import json, sys
b = sys.argv[1]
m = json.load(open(f"{b}/measure.json")); p = json.load(open(f"{b}/pace_lint.json")); c = json.load(open(f"{b}/pit_check.json"))
ok = {"level inside EA p10-p90 at every step": all(m["level"]["inside_p10_p90"]),
      "difficulty 60 at EA's median (+-0.5%)": abs(m["level"]["vs_ea_median_pct"][4]) <= 0.5,
      "braking within 5% of EA's at every step": min(v["pct"] for v in m["braking"].values()) >= -5,
      "slider / records = 1": all(set(v) == {1.0} for v in m["slider_over_records"].values() if v),
      "ai.pace not FAIL": p["status"] != "FAIL",
      "every brake line inside a corner (EA)": c["all_lines_in_corners"],
      "only the AI spline and the pit blocks changed": c["only_expected"],
      "no pit block speeds up between the hairpin and the corner's end": c["no_surge"],
      "the pit limiter zone and the main blocks unchanged": c["rest_unchanged"]}
for k, v in ok.items():
    print("PASS" if v else "FAIL", k)
json.dump(ok, open(f"{b}/gates.json", "w"), indent=1)
sys.exit(0 if all(ok.values()) else 1)
PY
$PY tools/sepang/deliver.py "$SRC" "$W/bahrain24.erp" "$W/manifest.json" 1.1.8 out "$B"

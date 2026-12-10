#!/bin/sh
# Sepang 1.1.9 (S119): 1.1.8 plus the AI from T9 to T10 on the road as it is (the crest, the off-camber, the climb).
# Run from the repo root after build_s118.sh:
#   sh tools/sepang/build_s119.sh <Sepang - 1.1.5 KMT.swoftyaddon>
#   PY = a python with numpy, scipy, zstandard (default: python3)
set -e
PY="${PY:-python3}"
SRC="$1"
W=work/s119; B=builds/s119
mkdir -p "$W" "$B"
$PY tools/sepang/t9t10.py work/s118/bahrain24.erp "$W/bahrain24.erp" "$B/t9t10.json"
# the slider and lb_min_time follow the records (1.1.6's rule), from 1.1.5's manifest as 1.1.6 did
$PY tools/sepang/manifest_116.py "$W/bahrain24.erp" work/s116/base/track/manifest.json "$W/manifest.json" "$B/manifest_values.json"
sed -i 's/"version": "1.1.6"/"version": "1.1.9"/' "$W/manifest.json"
$PY tools/sepang/measure.py "$W/bahrain24.erp" "$W/manifest.json" "$B/measure.json"
$PY tools/sepang/pace_lint.py "$W/bahrain24.erp" "$B/pace_lint.json"
$PY tools/sepang/cue_shift_check.py work/s118/bahrain24.erp "$W/bahrain24.erp" "$B/cue_shift.json"
(cd ../kuwait-f1-mod/tools/audit/community/audit && PYTHONPATH=.:../../../package:../../../egoformats \
    $PY origin_test.py "s119=$OLDPWD/$W/bahrain24.erp") | tee "$B/origin_test.txt"
$PY tools/sepang/t9_check.py work/s118/bahrain24.erp "$W/bahrain24.erp" work/s118/manifest.json "$W/manifest.json" "$B/t9_check.json"
$PY - "$B" <<'PY'
import json, sys
b = sys.argv[1]
m = json.load(open(f"{b}/measure.json")); p = json.load(open(f"{b}/pace_lint.json")); c = json.load(open(f"{b}/t9_check.json"))
ok = {"level inside EA p10-p90 at every step": all(m["level"]["inside_p10_p90"]),
      "difficulty 60 at EA's median (+-0.5%)": abs(m["level"]["vs_ea_median_pct"][4]) <= 0.5,
      "braking within 5% of EA's at every step": min(v["pct"] for v in m["braking"].values()) >= -5,
      "slider / records = 1": all(set(v) == {1.0} for v in m["slider_over_records"].values() if v),
      "ai.pace not FAIL": p["status"] != "FAIL",
      "only the VPTimes changed (and the manifest's slider / lb_min_time)": c["only_expected"],
      "no record quicker anywhere; changes only from T9 to past T10": c["slower_only_in_zone"],
      "every braking zone unchanged": c["braking_unchanged"]}
for k, v in ok.items():
    print("PASS" if v else "FAIL", k)
json.dump(ok, open(f"{b}/gates.json", "w"), indent=1)
sys.exit(0 if all(ok.values()) else 1)
PY
$PY tools/sepang/deliver.py "$SRC" "$W/bahrain24.erp" "$W/manifest.json" 1.1.9 out "$B"

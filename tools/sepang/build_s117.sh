#!/bin/sh
# Sepang 1.1.7 (S117): 1.1.6 plus Sepang's own track-acclimatisation programme (Driver Career practice) and the
# track_data layer that names it. Run from the repo root after build_s116.sh:
#   sh tools/sepang/build_s117.sh <Sepang - 1.1.5 KMT.swoftyaddon> <the user's tracks/bahrain/wep/bahrain_common.erp>
#   PY = a python with numpy, scipy, zstandard (default: python3)
set -e
PY="${PY:-python3}"
SRC="$1"; BC="$2"
W=work/s117; B=builds/s117
mkdir -p "$W" "$B"
$PY tools/sepang/taprogram.py work/s116/bahrain24.erp "$BC" "$W/bahrain24.erp" "$B/taprogram.json"
sed 's/"version": "1.1.6"/"version": "1.1.7"/' work/s116/manifest.json > "$W/manifest.json"
# gates: 1.1.6's, unchanged (the AI records are byte for byte 1.1.6's)
$PY tools/sepang/measure.py "$W/bahrain24.erp" "$W/manifest.json" "$B/measure.json"
$PY tools/sepang/pace_lint.py "$W/bahrain24.erp" "$B/pace_lint.json"
(cd ../kuwait-f1-mod/tools/audit/community/audit && PYTHONPATH=.:../../../package:../../../egoformats \
    $PY origin_test.py "s117=$OLDPWD/$W/bahrain24.erp") | tee "$B/origin_test.txt"
$PY tools/sepang/ta_check.py work/s116/bahrain24.erp "$W/bahrain24.erp" "$B/taprogram.json" "$B/ta_check.json"
$PY - "$B" <<'PY'
import json, sys
b = sys.argv[1]
m = json.load(open(f"{b}/measure.json")); p = json.load(open(f"{b}/pace_lint.json")); t = json.load(open(f"{b}/ta_check.json"))
ok = {"level inside EA p10-p90 at every step": all(m["level"]["inside_p10_p90"]),
      "difficulty 60 at EA's median (+-0.5%)": abs(m["level"]["vs_ea_median_pct"][4]) <= 0.5,
      "braking within 5% of EA's at every step": min(v["pct"] for v in m["braking"].values()) >= -5,
      "slider / records = 1": all(set(v) == {1.0} for v in m["slider_over_records"].values() if v),
      "ai.pace not FAIL": p["status"] != "FAIL",
      "only the world changed; the layer and the programme added": t["only_expected"],
      "the world lists the track_data layer": t["layer_listed"],
      "every corner's slowest AI point within its gates (+-60 m)": t["slowest_in_gates"]}
for k, v in ok.items():
    print("PASS" if v else "FAIL", k)
json.dump(ok, open(f"{b}/gates.json", "w"), indent=1)
sys.exit(0 if all(ok.values()) else 1)
PY
$PY tools/sepang/deliver.py "$SRC" "$W/bahrain24.erp" "$W/manifest.json" 1.1.7 out "$B"

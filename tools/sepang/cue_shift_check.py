"""Where each braking zone starts and ends (McLaren 2026, difficulty 60 and 100, ERS 1, dry, 773 kg) in two track files:
the onset is the first 5 m where the speed has fallen 2 km/h below the zone's peak; the end is the slowest point.
The red cue follows the records' braking (Dubai lessons 48-52), so this is how far the cue can move.

    python cue_shift_check.py <erp before> <erp after> <out json>"""
import json, sys
import numpy as np
import common as C
from egoformats import bxml
from egoformats.erp import Erp
from kuwaitpkg import aigen as A
import level as LV


def zones_of(erp):
    res = Erp.read(erp).resources
    L = A.load_spline(bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data())).main.L
    r = next(r for r in res if r.type == "VPTimes" and f"{C.REF}/mclaren/" in r.name)
    recs = A.vpt_parse(r.fragments[0].data())[0]["recs"]
    out = {}
    for d in (0.625, 1.0):
        x = next(x for x in recs if x["head"][3] == 0 and x["head"][4] == 1 and round(x["head"][5]) == 773
                 and abs(x["head"][6] - 1) < 1e-3 and round(x["head"][2], 3) == d)
        t = np.asarray(x["t"]); ds = L / (len(t) - 1); w = ds / np.diff(t) * 3.6
        zs = []
        for p, m in LV.zones(w / 3.6):
            if w[p] - w[m] < 30:
                continue
            on = p + int(np.argmax(w[p:m + 1] < w[p] - 2.0))
            zs.append({"onset_m": round(on * ds), "slowest_m": round(m * ds), "from_kph": round(w[p]), "to_kph": round(w[m])})
        out[str(d)] = zs
    return out


a, b = zones_of(sys.argv[1]), zones_of(sys.argv[2])
rep = {}
for d in a:
    rep[d] = [{"slowest_m": za["slowest_m"], "kph_before": [za["from_kph"], za["to_kph"]], "kph_after": [zb["from_kph"], zb["to_kph"]],
               "onset_moved_m": zb["onset_m"] - za["onset_m"], "slowest_moved_m": zb["slowest_m"] - za["slowest_m"]}
              for za, zb in zip(a[d], b[d])]
    print(d, [(z["slowest_m"], z["onset_moved_m"], z["slowest_moved_m"]) for z in rep[d]])
open(sys.argv[3], "w").write(json.dumps(rep, indent=1) + "\n")

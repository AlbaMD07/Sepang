"""The manifest's values that follow the AI's pace, re-derived from the levelled records:

  ai_track_difficulties   each package's slider times = the field-median lap of its own records at each record
                          difficulty (ERS mode 0, the heaviest load: Dubai slider.pkg_laps, EA's definition, the same
                          definition KMT 1.1.x used), then its three ballast steps at the ratios they had (EA's median
                          ratios, KMT sep_db); difficulty_ratio and mass_ratio unchanged.  Gate: slider / records = 1.
  lb_min_time             0.933 x the F1 2026 slider's difficulty-100 time: EA's median on the 2026 calendar (Aragón
                          lesson 25, p10-p90 0.928-0.948, 25 tracks), as Aragón, Delhi and Watkins Glen.  Correctness
                          only: not a race-pace lever (Dubai 116-122).
  ERS                     race harvest cap 1.42 MJ/km of the AI lap (the user's standing rule, every track since Dubai);
                          the rest as KMT 1.1.3 set it (qualifying cap at its net-zero value, 7.2 MJ).

    python manifest_116.py <bahrain24.erp> <manifest in> <manifest out> <out json>"""
import json
import sys

import common as C
from egoformats import bxml
from egoformats.erp import Erp
from kuwaitpkg import aigen as A
import slider as SL

LB_RATIO = 0.933
ERS_MJ_PER_KM = 1.42
P = "ai_track_difficulties.%s.%s"


def main(erp, man_in, man_out, outj):
    res = Erp.read(erp).resources
    L = A.load_spline(bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data())).main.L
    man = json.loads(open(man_in).read())
    tov = man["activation"]["track_overrides"]
    by = {o["path"]: o for o in tov}
    rep = {"packages": {}}
    for pk in sorted({p.split(".")[1] for p in by if p.startswith("ai_track_difficulties.")}):
        o = by[P % (pk, "time")]
        old = [float(x) for x in o["value"].split(",")]
        ratio = [float(x) for x in by[P % (pk, "difficulty_ratio")]["value"].split(",")]
        diffs, lap = SL.pkg_laps(res, pk)
        assert [round(d, 3) for d in diffs] == [round(d, 3) for d in ratio[:7]], (pk, diffs, ratio)
        new = [lap[d] for d in diffs] + [lap[diffs[-1]] * x / old[6] for x in old[7:]]
        o["value"] = ",".join(f"{x:.3f}" for x in new)
        rep["packages"][pk] = {"before": old, "after": [round(x, 3) for x in new],
                               "ratio": [round(b / a, 4) for a, b in zip(old, new)]}
    best = float(by[P % (C.REF, "time")]["value"].split(",")[6])
    lb_old = by["lb_min_time"]["value"]
    by["lb_min_time"]["value"] = f"{LB_RATIO * best:.3f}"
    rep["lb_min_time"] = {"before": float(lb_old), "after": round(LB_RATIO * best, 3), "rule": "0.933 x difficulty 100"}
    ers = man["ers"]
    cap = int(round(ERS_MJ_PER_KM * L / 1000 * 1000)) * 1000          # J, to the kJ
    rep["ers"] = {"route_m": round(L, 1), "HarvestLimitMGUK": [ers["HarvestLimitMGUK"], cap],
                  "MJ_per_km": [round(ers["HarvestLimitMGUK"] / L / 1000, 3), round(cap / L / 1000, 3)],
                  "HarvestLimitQualifyingMGUK": ers["HarvestLimitQualifyingMGUK"]}
    ers["HarvestLimitMGUK"] = cap
    man["version"] = "1.1.6"
    open(man_out, "w").write(json.dumps(man, indent=1) + "\n")
    open(outj, "w").write(json.dumps(rep, indent=1) + "\n")
    print(json.dumps({k: v for k, v in rep.items() if k != "packages"}))
    for pk, v in rep["packages"].items():
        print(f"  {pk:32s} {v['after'][3]:8.3f} (was {v['before'][3]:8.3f}) x{v['ratio'][3]}")


if __name__ == "__main__":
    main(*sys.argv[1:])

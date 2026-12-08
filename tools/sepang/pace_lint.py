"""KMT lint's ai.pace on a track file alone (kuwaitpkg.lint.c_pace's measure; the lint itself needs gamedata):
every AI pace record (fom_car aside) against the game car's own braking and acceleration limits.

    python pace_lint.py <bahrain24.erp> [out json]"""
import json, sys
import numpy as np
import common as C  # noqa: F401
from egoformats import bxml
from egoformats.erp import Erp
from kuwaitpkg import aigen as A, reline as RL
from kuwaitpkg import lint as LT


def main(erp, outj=None):
    res = Erp.read(erp).resources
    _l, car = RL.car_envelope([r for r in res if RL.REF_TEAM in r.name])
    L = A.load_spline(bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data())).main.L
    wb, wa, n, ob, oa, at = 0.0, -99.0, 0, 0, 0, {}
    for r in res:
        if r.type != "VPTimes" or "/fom_car/" in r.name:
            continue
        T = np.stack([x["t"] for x in A.vpt_parse(r.fragments[0].data())[0]["recs"]])
        V = A._speeds(T, L); d = L / (T.shape[1] - 1)
        a = (V[:, 1:] ** 2 - V[:, :-1] ** 2) / (2 * d)
        b = -a / np.maximum(np.interp(V[:, 1:], car.v, car.brk), 1e-6)
        x = a - np.interp(V[:, :-1], car.v, car.acc)
        ob += int((b.max(1) > LT.BRAKE_WARN).sum()); oa += int((x.max(1) > LT.ACC_WARN_MS2).sum()); n += len(T)
        if b.max() > wb:
            wb = float(b.max()); at["braking"] = [r.name.split("/ai/")[1], int((np.unravel_index(b.argmax(), b.shape)[1] + 1) * d)]
        if x.max() > wa:
            wa = float(x.max()); at["accel"] = [r.name.split("/ai/")[1], int((np.unravel_index(x.argmax(), x.shape)[1] + 1) * d)]
    st = "FAIL" if wb > LT.BRAKE_FAIL or wa > LT.ACC_FAIL_MS2 else "WARN" if wb > LT.BRAKE_WARN or wa > LT.ACC_WARN_MS2 else "PASS"
    rep = {"status": st, "records": n, "worst_braking_of_limit": round(wb, 3), "worst_accel_beyond_ms2": round(wa, 2),
           "records_braking_over_warn": ob, "records_accel_over_warn": oa, "where": at,
           "marks": {"brake_warn": LT.BRAKE_WARN, "brake_fail": LT.BRAKE_FAIL, "acc_warn": LT.ACC_WARN_MS2, "acc_fail": LT.ACC_FAIL_MS2}}
    print(json.dumps(rep))
    if outj:
        open(outj, "w").write(json.dumps(rep, indent=1) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])

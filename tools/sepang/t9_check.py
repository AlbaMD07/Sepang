"""Checks 1.1.9 against 1.1.8: only the VPTimes changed in the track file, and only the slider times and lb_min_time
in the manifest; no record is quicker anywhere (to 0.05 km/h, the float32 rounding); every slower segment lies
between T9's slowest point and where the record meets its old speed past T10 (3,100-3,700 m along the line); no
record's braking changed (a segment slowing down is the same in both, to 0.05 km/h).
    python t9_check.py <1.1.8 erp> <1.1.9 erp> <1.1.8 manifest> <1.1.9 manifest> <out.json>"""
import json
import sys

import numpy as np

import common  # noqa: F401
from egoformats import bxml
from egoformats.erp import Erp
from kuwaitpkg import aigen as A

TOL = 0.05 / 3.6
LT = 5548.8
ZONE = (3100.0, 3700.0)


def flat(d, pre=""):
    out = {}
    for k, v in (d.items() if isinstance(d, dict) else enumerate(d)):
        out.update(flat(v, f"{pre}{k}.") if isinstance(v, (dict, list)) else {f"{pre}{k}": v})
    return out


def main(a_p, b_p, ma, mb, outj):
    a, b = Erp.read(a_p), Erp.read(b_p)
    A_ = {r.name: r for r in a.resources}
    B_ = {r.name: r for r in b.resources}
    changed = sorted(n for n in A_ if n in B_ and
                     [f.data() for f in A_[n].fragments] != [f.data() for f in B_[n].fragments])
    types = sorted({B_[n].type for n in changed})
    fa, fb = flat(json.load(open(ma))), flat(json.load(open(mb)))
    man_changed = sorted({k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k)})
    man_values = {fb.get(k.rsplit(".", 1)[0] + ".path") for k in man_changed if k.endswith(".value")}
    man_ok = all(k.endswith(".value") or k == "version" for k in man_changed) and \
        all(p and (p.startswith("ai_track_difficulties.") and p.endswith(".time") or p == "lb_min_time")
            for p in man_values)
    only = set(A_) == set(B_) and types == ["VPTimes"] and man_ok
    L = A.load_spline(bxml.parse(next(r for r in b.resources if r.type == "AISplineData").fragments[0].data())).main.L
    slower, brake, worst = True, True, 0.0
    for n in changed:
        X, Y = A.vpt_parse(A_[n].fragments[0].data()), A.vpt_parse(B_[n].fragments[0].data())
        T0 = np.stack([x["t"] for x in X[0]["recs"]]); T1 = np.stack([x["t"] for x in Y[0]["recs"]])
        ds = L / (T0.shape[1] - 1)
        m = (np.arange(T0.shape[1] - 1) + 0.5) * ds * LT / L
        V0, V1 = ds / np.diff(T0, axis=1), ds / np.diff(T1, axis=1)
        slower &= bool(np.all(V1 <= V0 + TOL))
        moved = np.abs(V1 - V0) > TOL
        slower &= bool(np.all((m[None, :] >= ZONE[0]) & (m[None, :] <= ZONE[1]) | ~moved))
        dec0 = np.diff(V0, axis=1) < 0
        brake &= bool(np.all(np.abs(V1[:, 1:] - V0[:, 1:])[dec0 & (m[None, 1:] < ZONE[0])] <= TOL))
        worst = max(worst, float(((V0 - V1) * 3.6).max()))
        if len(X) > 1:
            brake &= all(np.array_equal(np.asarray(p["t"]), np.asarray(q["t"])) for p, q in zip(X[1]["recs"], Y[1]["recs"]))
    rep = dict(track_file_changed_types=types, n_changed=len(changed), manifest_changed=man_changed[:40],
               only_expected=bool(only), slower_only_in_zone=bool(slower), braking_unchanged=bool(brake),
               largest_drop_kph=round(worst, 1))
    open(outj, "w").write(json.dumps(rep, indent=1) + "\n")
    print({k: v for k, v in rep.items() if k != "manifest_changed"}, len(man_changed), "manifest fields changed")


if __name__ == "__main__":
    main(*sys.argv[1:])

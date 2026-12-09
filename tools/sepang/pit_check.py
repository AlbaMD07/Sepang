"""Checks 1.1.8's pit entry against 1.1.7: every brake line inside a corner (EA's Bahrain 12/12, Autopolis 17/17);
only the AI spline and the VPTimes changed; in every record's pit block no segment between the hairpin's slowest point
and the new corner's end is faster than 1.1.7's slowest in the bend; every main block, and every pit segment before
the hairpin's slowest point and from the 910 line (the limiter) on, is 1.1.7's.
    python pit_check.py <1.1.7 bahrain24.erp> <1.1.8 bahrain24.erp> <pitentry.json> <out.json>"""
import json
import math
import sys

import numpy as np

import common  # noqa: F401
from egoformats import bxml
from egoformats.erp import Erp
from kuwaitpkg import aigen as A
import pitentry as PE

TOL = 0.05 / 3.6                 # m/s: the records' float32 times move speeds by ~0.004 km/h


def main(a_p, b_p, pj, outj):
    a, b = Erp.read(a_p), Erp.read(b_p)
    A_ = {r.name: r for r in a.resources}
    B_ = {r.name: r for r in b.resources}
    changed = sorted(n for n in A_ if n in B_ and
                     [f.data() for f in A_[n].fragments] != [f.data() for f in B_[n].fragments])
    types = sorted({B_[n].type for n in changed})
    only = set(A_) == set(B_) and set(types) <= {"AISplineData", "VPTimes"}
    doc = bxml.parse(next(r for r in b.resources if r.type == "AISplineData").fragments[0].data())
    inside = PE.lines_in_corners(doc)
    sp = A.load_spline(doc)
    pe = json.load(open(pj))
    s908, s909, s_end = pe["corner"]["holds"]["908"], pe["corner"]["holds"]["909"], pe["corner"]["end"]["pit_s"]
    s910 = sp.pit.s[sp.pit.gates.index(dict((i, g) for i, g in sp.brake)[910])]
    Lp = pe["pit_block_m"]
    surge, rest, worst = True, True, 0.0
    for n in changed:
        if B_[n].type != "VPTimes":
            continue
        X, Y = A.vpt_parse(A_[n].fragments[0].data()), A.vpt_parse(B_[n].fragments[0].data())
        rest &= all(np.allclose(p["t"], q["t"], atol=1e-6, rtol=0) for p, q in zip(X[0]["recs"], Y[0]["recs"]))
        T0 = np.stack([x["t"] for x in X[1]["recs"]]); T1 = np.stack([x["t"] for x in Y[1]["recs"]])
        d = (np.arange(T1.shape[1] - 1) + 0.5) * Lp / (T1.shape[1] - 1)
        V0, V1 = A._speeds(T0, Lp), A._speeds(T1, Lp)
        lo = int(np.searchsorted(d, s908 - 20)); hi = int(np.searchsorted(d, s_end))
        b909 = int(np.searchsorted(d, s909 - PE.BEND_FROM_909_M)); lim = int(np.searchsorted(d, s910))
        for v0, v1 in zip(V0, V1):
            i_min = lo + int(np.argmin(v1[lo:int(np.searchsorted(d, s909))]))
            seg = v1[i_min:hi + 1]
            worst = max(worst, float((seg.max() - seg[0]) * 3.6))
            surge &= bool(seg.max() <= v0[b909:hi + 1].min() + TOL)           # never above the bend's slowest
            rest &= bool(np.allclose(v0[:i_min], v1[:i_min], rtol=0, atol=TOL)) and bool(np.allclose(v0[lim:], v1[lim:], rtol=0, atol=TOL))
    rep = dict(changed_types=types, n_changed=len(changed), only_expected=only,
               all_lines_in_corners=all(inside.values()), lines=inside, no_surge=surge,
               rise_hairpin_to_corner_end_kph=round(worst, 1), rest_unchanged=bool(rest))
    open(outj, "w").write(json.dumps(rep, indent=1, default=str) + "\n")
    print({k: v for k, v in rep.items() if k != "lines"})


if __name__ == "__main__":
    main(*sys.argv[1:])

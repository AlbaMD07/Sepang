"""Checks 1.1.7's track-acclimatisation additions: only the common world changed and the track_data layer and the
programme were added; the world lists the layer; the programme reads back with 15 corners in both seasons; each
corner's slowest AI point (McLaren, top difficulty) on its own stretch lies within its gates, +-60 m (a corner
taken flat or slowest at its end, i.e. with no minimum of its own, is listed but not judged).
    python ta_check.py <1.1.6 bahrain24.erp> <1.1.7 bahrain24.erp> <taprogram.json> <out.json>"""
import json
import sys

import numpy as np

import common as C
from egoformats import bxml
from egoformats.erp import Erp
from kuwaitpkg import aigen as A
import taprogram as T


def main(a_p, b_p, tj, outj):
    a, b = Erp.read(a_p), Erp.read(b_p)
    A_ = {r.name: r for r in a.resources}
    B_ = {r.name: r for r in b.resources}
    added = sorted(n for n in B_ if n not in A_)
    removed = sorted(n for n in A_ if n not in B_)
    changed = sorted(n for n in A_ if n in B_ and
                     [f.data() for f in A_[n].fragments] != [f.data() for f in B_[n].fragments])
    only = added == sorted([T.LAYER, T.TA_NAME]) and not removed and changed == [T.WORLD]
    listed = T.LAYER.encode() in B_[T.WORLD].fragments[0].data()
    d = bxml.parse(B_[T.TA_NAME].fragments[0].data())
    ncorn = {p.name: len(p.elements("Corner")) for p in d.root.elements()}
    res = b.resources
    L = A.load_spline(bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data())).main.L
    r = next(r for r in res if r.type == "VPTimes" and f"{C.REF}/mclaren/" in r.name)
    x = max(A.vpt_parse(r.fragments[0].data())[0]["recs"], key=lambda x: x["head"][2])
    t = np.asarray(x["t"])
    s = np.linspace(0, L, len(t))
    v = np.gradient(s, t) * 3.6
    tp = json.load(open(tj))
    Lt = tp["line_m"]
    rows, inside = [], True
    for c in tp["corners"]:
        w = (s >= c["a"] * L / Lt) & (s <= c["b"] * L / Lt)    # the corner's own stretch only
        i = int(np.argmin(np.where(w, v, 1e9)))
        m = float(s[i] * Lt / L)
        edge = not (w[i - 3] and w[i + 3])                     # slowest at its end: no minimum of its own
        ok = edge or min(c["gates_m"]) - 60 <= m <= max(c["gates_m"]) + 60
        inside &= ok
        rows.append(dict(name=c["name"], apex=c["apex"], ai_slowest_m=round(m), ai_kmh=round(float(v[i])),
                         own_minimum=not edge, gates_m=c["gates_m"], ok=ok))
    rep = dict(added=added, removed=removed, changed=changed, only_expected=only, layer_listed=listed,
               corners=ncorn, slowest_in_gates=bool(inside and set(ncorn.values()) == {len(tp["corners"])}),
               rows=rows)
    open(outj, "w").write(json.dumps(rep, indent=1) + "\n")
    for k in ("only_expected", "layer_listed", "corners", "slowest_in_gates"):
        print(k, rep[k])


if __name__ == "__main__":
    main(*sys.argv[1:])

"""Sepang 1.1.8: the AI turns left into the pit-entry road.

The user (9 Dec, 1.1.7): "Most of the cars are crashing as they leave the tarmac into the road that leads to the
entrance of the pit lane; that intermediate tarmac ... is a left hander and the cars are crashing into the wall ahead
of them and not turning left into the pitlane entrance."

Measured (builds/s118/NOTES.md):
  * the pit route leaves the track at T15's hairpin and bends left round onto the pit-entry road (pit s 174-404,
    one continuous left turn of ~180 deg, radius down to ~57 m at s 304);
  * its two brake lines there, 908 (s 174, the hairpin) and 909 (s 304, the pit-road bend), lie inside no corner.
    In EA's Bahrain every brake line lies inside a corner (12/12; Autopolis 17/17: KMT TEST12 #1), and every other
    line on Sepang does too. In a race the AI takes its corner speeds from the brake lines (KMT H24, Dubai 64);
  * the pit block (the AI's pit-route speed records) accelerates out of the hairpin from 89 to 147 km/h by s 260,
    into the bend, then asks for 107 at s 320: the surge KMT H38 crashed on (the AI follows the block between
    brake lines and brakes only for brake lines).

Fix (nothing else changes):
  1 a corner round 908 and 909 on the pit route: its start CS_LEAD gates before 908 (EA: start, then the brake line
    3-17 gates later), its end at the first gate past 909 where the route has stopped turning (|turn| < 1 deg per
    gate); a new id, the other corners untouched;
  2 every record's pit block, from the hairpin's slowest point to the corner's end, capped at the block's own
    slowest speed in the bend (no surge); past the corner's end it accelerates again with the AI car's own
    acceleration (EA's tables), never faster than before. The main block, the limiter zone and the rest of the
    pit block are unchanged.

    python pitentry.py <in bahrain24.erp> <out bahrain24.erp> <report.json>"""
import copy
import json
import math
import sys

import numpy as np

import common  # noqa: F401  (paths)
from egoformats import bxml
from egoformats.erp import Erp
from kuwaitpkg import aigen as A
from kuwaitpkg import reline as RL

CS_LEAD = 4                      # gates from the corner's start to 908
STRAIGHT_DEG = 1.0               # the bend has ended where a gate turns less than this
BEND_FROM_909_M = 30.0           # the bend's slowest point is looked for from this far before 909 to the corner end


def turns(P):
    out = [0.0]
    for i in range(1, len(P) - 1):
        u, w = P[i] - P[i - 1], P[i + 1] - P[i]
        out.append(math.degrees(math.atan2(u[0] * w[1] - u[1] * w[0], u @ w)))
    return out + [0.0]


def add_corner(doc):
    sp = A.load_spline(doc)
    pit = sp.pit.gates
    bl = dict((i, g) for i, g in sp.brake)
    i908, i909 = pit.index(bl[908]), pit.index(bl[909])
    tu = turns(np.array([sp.pos[g][[0, 2]] for g in pit]))
    i_end = next(i for i in range(i909 + 1, len(pit)) if abs(tu[i]) < STRAIGHT_DEG)
    i_start = i908 - CS_LEAD
    # nothing else on the pit route may lie in it
    others = [(int(c["gate_id"]), int(e["gate_id"])) for c in sp.cstart for e in sp.cend
              if c["id"] == e["id"] and int(c["gate_id"]) in pit]
    for a, b in others:
        assert pit.index(b) < i_start or pit.index(a) > i_end, ("overlap", a, b)
    r = doc.root
    cs_n, ce_n = r.find("corner_start_lines"), r.find("corner_end_lines")
    new_id = str(max(int(e.get("id")) for e in cs_n.elements()) + 1)
    cs = copy.deepcopy(cs_n.elements()[-1]); cs.attrs = [("id", new_id), ("gate_id", str(pit[i_start]))]
    ce = copy.deepcopy(ce_n.elements()[-1]); ce.attrs = [("id", new_id), ("gate_id", str(pit[i_end]))]
    cs_n.children.append(cs); ce_n.children.append(ce)
    for n in (cs_n, ce_n):
        n.set(A._count_key(n), str(len(n.elements())))
    s = sp.pit.s
    return doc, {"id": int(new_id), "start": {"gate": pit[i_start], "pit_s": round(float(s[i_start]), 1)},
                 "end": {"gate": pit[i_end], "pit_s": round(float(s[i_end]), 1)},
                 "holds": {"908": round(float(s[i908]), 1), "909": round(float(s[i909]), 1)},
                 "turn_deg_total": round(float(sum(tu[i_start:i_end + 1])), 1)}, (float(s[i908]), float(s[i909]),
                                                                                  float(s[i_end]))


def lines_in_corners(doc):
    sp = A.load_spline(doc)
    ends = {e["id"]: int(e["gate_id"]) for e in sp.cend}
    spans = []
    for c in sp.cstart:
        a, b = int(c["gate_id"]), ends[c["id"]]
        route = sp.main if a in sp.main.gates else sp.pit
        spans.append((route, route.gates.index(a), route.gates.index(b)))
    out = {}
    for i, g in sp.brake:
        out[i] = any(g in rt.gates and ia <= rt.gates.index(g) <= ib for rt, ia, ib in spans)
    return out


def main(src, dst, outj):
    e = Erp.read(src)
    res = e.resources
    i_ai = next(i for i, r in enumerate(res) if r.type == "AISplineData")
    doc = bxml.parse(res[i_ai].fragments[0].data())
    before = lines_in_corners(doc)
    doc, corner, (s908, s909, s_end) = add_corner(doc)
    after = lines_in_corners(doc)
    res[i_ai] = A.replace_data(res[i_ai], [bxml.encode_stream(doc), bxml.string_stats(doc)])
    sp = A.load_spline(doc)
    knots = A.ts_knots(bxml.parse(next(r for r in res if r.type == "TrackSpace").fragments[0].data()))
    pk = knots["pit"]
    Lp = max(sp.pit.L, sum(math.dist(a, b) for a, b in zip(pk, pk[1:])))   # the block's own length (pitpace)
    car = RL.car_envelope(res)[0]
    teams, n = {}, 0
    for i, r in enumerate(res):
        if r.type != "VPTimes":
            continue
        B = A.vpt_parse(r.fragments[0].data())
        if len(B) < 2:
            continue
        T = np.stack([x["t"] for x in B[1]["recs"]])
        npit = T.shape[1]
        ds = Lp / (npit - 1)
        d = (np.arange(npit - 1) + 0.5) * ds                   # the middle of each segment
        V = A._speeds(T, Lp)                                   # m/s, per segment
        Vn = V.copy()
        lo = int(np.searchsorted(d, s908 - 20))
        hi = int(np.searchsorted(d, s_end))
        for j in range(len(V)):
            v = Vn[j]
            i_min = lo + int(np.argmin(v[lo:int(np.searchsorted(d, s909))]))      # the hairpin's slowest point
            cap = float(v[int(np.searchsorted(d, s909 - BEND_FROM_909_M)):hi + 1].min())
            v[i_min:hi + 1] = np.minimum(v[i_min:hi + 1], cap)
            for k in range(hi, len(v) - 1):                    # accelerate again, never faster than before
                a = float(np.interp(v[k], car.v, car.acc))
                v[k + 1] = min(v[k + 1], math.sqrt(v[k] ** 2 + 2 * max(a, 0.0) * ds))
        Tn = np.concatenate([T[:, :1], T[:, :1] + np.cumsum(np.where(Vn < V, ds / Vn, np.diff(T, axis=1)), 1)], 1)
        for x, t in zip(B[1]["recs"], Tn):
            x["t"] = t
        data = A.vpt_build(B)
        chk = A.vpt_parse(data)
        assert all(np.all(np.diff(x["t"]) > 0) for x in chk[1]["recs"])
        assert all(np.array_equal(np.asarray(a["t"]), np.asarray(b["t"])) for a, b in zip(chk[0]["recs"], B[0]["recs"]))
        res[i] = A.replace_data(r, [data] + [f.data() for f in r.fragments[1:]])
        n += len(Tn)
        key = r.name.split("/ai/")[1].rsplit("/", 1)[0]
        sel = (d >= s908) & (d <= s_end)
        teams[key] = {"bend_peak_kph_old_new": [round(float(V[:, sel][:, 10:].max() * 3.6)),
                                                round(float(Vn[:, sel][:, 10:].max() * 3.6))],
                      "pit_s_old_new": [round(float(np.median(T[:, -1] - T[:, 0])), 2),
                                        round(float(np.median(Tn[:, -1] - Tn[:, 0])), 2)]}
    e.write(dst)
    rep = {"corner": corner, "brake_lines_in_a_corner_before": {str(k): v for k, v in before.items()},
           "brake_lines_in_a_corner_after": {str(k): v for k, v in after.items()},
           "pit_block_m": round(Lp, 1), "records": n, "teams": teams}
    open(outj, "w").write(json.dumps(rep, indent=1) + "\n")
    t = next(iter(teams.items()))
    print(json.dumps(corner), "\nlines outside a corner before:", [k for k, v in before.items() if not v],
          "after:", [k for k, v in after.items() if not v], "\n", len(teams), "packages/teams, e.g.", t)


if __name__ == "__main__":
    main(*sys.argv[1:])

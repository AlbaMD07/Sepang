"""Sepang's AI at EA's level (Dubai lesson 65, the way Delhi D2 set it): one factor for every AI pace record, chosen so
that the AI's planned lap at difficulty 60 (the 2026 McLaren's step 0.625: dry, grip 1, 773 kg, ERS mode 1) over the
physics lap of the same car on Sepang's own line equals EA's median over 28 tracks at that step (measure.py).

Dubai's ai_level.py scales every record's times by the factor: speeds fall by 1/f everywhere and every braking zone
keeps its place, but its deceleration falls by 1/f^2 (3.8% at f = 1.019). Sepang's braking by difficulty is within
0.4-4% of EA's (KMT 1.1.1 brkcurve), so the uniform scale would put it 5-8% gentler, past the 5% pass mark (WG lesson
22). So here the braking zones keep their deceleration:

  outside braking   the record's speed / f (Dubai's scale)
  a braking zone    (from the speed peak to the slowest point, a drop of at least 3 m/s) keeps its own deceleration
                    profile against position, ending at the same slowest point: u'(s) = u(s_m - (s_m - s) f^2) / f^2
                    (u = speed^2), over the last l / f^2 of the zone; before that the car holds the peak's speed / f.
                    The zone is l (1 - 1/f^2) shorter (3.7%: ~4 m on a 100 m zone): the braking starts that much later
                    and ends where it did. Deceleration at each point of the zone is the original's.

Every corner's slowest point, every exit and every record's shape stay; the generic car (fom_car) is scaled too, so it
keeps its place behind McLaren (Aragón lesson 48: it is the equal-performance car, not only the safety car).
The factor is solved on McLaren's reference records and applied to every record of every package and team.

    python level.py <bahrain24.erp in> <bahrain24.erp out> <out json>"""
import json
import sys

import numpy as np

import common as C
from egoformats import bxml
from egoformats.erp import Erp
from kuwaitpkg import aigen as A
import measure as M

ANCHOR = 4           # step 0.0 then the slider's steps: the 5th = difficulty 60 (Sepang 0.625; Delhi 0.635 "= difficulty 60")
MIN_DROP = 3.0       # m/s: a speed drop smaller than this is a lift, scaled as the rest


def zones(w):
    """(peak, trough) index pairs of the segment speeds w where the speed falls by MIN_DROP or more."""
    ws = np.convolve(np.pad(w, 1, mode="edge"), np.ones(3) / 3, "valid")
    out, i, n = [], 1, len(ws)
    while i < n - 1:
        if ws[i] < ws[i - 1]:
            p = i - 1
            while i < n - 1 and ws[i + 1] < ws[i] + 1e-3:
                i += 1
            m = i
            if p > 0 and m < n - 1 and w[p] - w[m] >= MIN_DROP:
                p = int(np.argmax(w[p:m + 1])) + p          # the raw peak and trough inside the smoothed run
                m = int(np.argmin(w[p:m + 1])) + p
                out.append((p, m))
        i += 1
    return out


def level_record(t, L, f):
    ds = L / (len(t) - 1)
    w = ds / np.maximum(np.diff(t), 1e-4)
    u = w * w
    un = u / (f * f)
    xc = (np.arange(len(w)) + 0.5) * ds                    # segment centres
    for p, m in zones(w):
        sp, sm = xc[p], xc[m]
        ell = sm - sp
        start = sm - ell / (f * f)
        xs = xc[p:m + 1]
        x = sm - (sm - xs) * f * f                           # the original zone's point with the same distance to go
        un[p:m + 1] = np.where(xs <= start, u[p],            # hold the peak's speed until the shorter zone starts
                               np.interp(x, xs, u[p:m + 1])) / (f * f)
    wn = np.sqrt(un)
    return np.concatenate([[t[0]], t[0] + np.cumsum(ds / wn)])


def ref_lap(res, L, f):
    r = next(r for r in res if r.type == "VPTimes" and f"{C.REF}/mclaren/" in r.name)
    recs = A.vpt_parse(r.fragments[0].data())[0]["recs"]          # the lap records (ai_difficulty.curve's block)
    diffs, laps = sorted({round(x["head"][2], 3) for x in recs}), []
    d0 = diffs[ANCHOR]
    for x in recs:
        z, eff, diff, wet, ers, mass, grip = x["head"]
        if wet == 0 and ers == 1 and abs(grip - 1) < 1e-3 and round(mass) == 773 and round(diff, 3) == d0:
            laps.append(level_record(x["t"], L, f)[-1])
    return d0, float(np.median(laps))


def main(src, dst, outj):
    e = Erp.read(src)
    res = e.resources
    sp = A.load_spline(bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data()))
    L = sp.main.L
    tp, lt = M.level(res)
    ea = M.ea_steps()
    target = ea[50][ANCHOR] * tp                              # EA's median ratio x Sepang's physics lap
    d0, lap1 = ref_lap(res, L, 1.0)
    lo, hi = 1.0, 1.06
    for _ in range(40):                                       # bisection: the lap rises with f
        mid = (lo + hi) / 2
        if ref_lap(res, L, mid)[1] < target:
            lo = mid
        else:
            hi = mid
    f = (lo + hi) / 2
    n = 0
    for i, r in enumerate(res):
        if r.type != "VPTimes":
            continue
        B = A.vpt_parse(r.fragments[0].data())
        for b in B:
            for x in b["recs"]:
                x["t"] = level_record(np.asarray(x["t"]), L, f)
                n += 1
        res[i] = A.replace_data(r, [A.vpt_build(B)] + [fr.data() for fr in r.fragments[1:]])
    e.write(dst)
    rep = {"anchor_step": d0, "physics_lap_s": round(tp, 3), "ea_median_ratio": ea[50][ANCHOR],
           "target_lap_s": round(target, 3), "lap_before_s": round(lap1, 3), "factor": round(f, 6),
           "lap_after_s": round(ref_lap(res, L, 1.0)[1], 3), "records": n, "route_m": round(L, 1)}
    open(outj, "w").write(json.dumps(rep, indent=1) + "\n")
    print(json.dumps(rep))


if __name__ == "__main__":
    main(*sys.argv[1:])

"""Sepang 1.1.9: the AI out of T9 and through T10 on the road as it is (the crest, the off-camber, the climb).

The user (10 Dec, 1.1.8): spinning when accelerating from T9 towards T10 whatever the setup; Track Acclimatisation's
boxes after T9 are never purple without spinning. Measured on the collision along the AI line
(builds/s119/NOTES.md): from T9's apex the road climbs at up to 8%, crests at 3,220-3,250 m (vertical radius ~770 m)
and leans 3.6% to the outside of T10's right flick at 3,260 m (0.5% by 3,300 m), while the car accelerates from ~85 to
~225 km/h. The AI's pace records there were driven on a flat road (KMT's re-time on EA's flat car tables).

Here, from each record's slowest point at T9 to ZONE_END, the record's own effort (its acceleration over what the car
could do on a flat road at that speed) is kept, and what the car can do becomes what it can do on this road:
  * the crest: grip scales with the normal load, which falls by v^2 x the road's convex curvature against the load
    the car's own cornering table implies (its lateral limit / MU0, MU0 its low-speed limit / g); a dip never adds;
  * the camber: where the road leans to the outside of the AI line's bend, gravity's g x sin adds to the sideways
    load; where it leans the helpful way, nothing is added;
  * acceleration is the smaller of the engine's (EA's table) and the tyres' (grip left over from cornering, the
    friction ellipse), less g x the grade (the climb);
  * cornering speed is capped where the sideways load would pass the grip left on this road.
Past ZONE_END the record accelerates at its own effort until it meets its old speed and is unchanged from there.
Braking is not touched; no record gets quicker anywhere.

    python t9t10.py <in bahrain24.erp> <out bahrain24.erp> <report.json>"""
import json
import math
import sys

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

import common  # noqa: F401
from egoformats import bxml
from egoformats.erp import Erp
from egoformats.trn import TrackCollision
from kuwaitpkg import aigen as A
from kuwaitpkg import reline as RL

G = 9.81
T9_SEARCH = (3100.0, 3240.0)     # track metres (the trackspace line from the timing line) holding T9's slowest point
ZONE_END = 3340.0                # past T10's box at 3,312 m, where the road is straight across (camber 1%) again
SURF_FROM, SURF_TO = 3080.0, 3480.0
HALF_W = 1.5                     # camber measured 1.5 m either side of the line


def surface(res):
    trn = TrackCollision.parse(next(r for r in res if r.type == "TRN~").fragments[0].data())
    T, _, _ = trn.all_triangles()
    T = np.asarray(T, float)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    T = T[np.abs(n[:, 1]) > 0.6]
    kd = cKDTree(T.mean(1)[:, [0, 2]])

    def height(x, z, yref):
        best = None
        for j in kd.query_ball_point([x, z], 8.0):
            a, b, c = T[j]
            v0, v1, v2 = (b - a)[[0, 2]], (c - a)[[0, 2]], np.array([x - a[0], z - a[2]])
            d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
            den = d00 * d11 - d01 * d01
            if abs(den) < 1e-12:
                continue
            u = (d11 * (v2 @ v0) - d01 * (v2 @ v1)) / den
            w = (d00 * (v2 @ v1) - d01 * (v2 @ v0)) / den
            if u < -1e-6 or w < -1e-6 or u + w > 1 + 1e-6:
                continue
            y = a[1] + u * (b - a)[1] + w * (c - a)[1]
            if best is None or abs(y - yref) < abs(best - yref):
                best = y
        return best
    return height


def road(res, sp, Lt, s):
    """Per record sample in SURF_FROM..SURF_TO (track metres): the AI line's signed curvature, the grade, the road's
    vertical curvature and its camber (+ = leaning to the inside of the line's bend)."""
    L = sp.main.L
    P = np.array([sp.pos[g] for g in sp.main.gates])
    gs = np.r_[sp.main.s, L]
    P = np.vstack([P, P[:1]])
    cs = CubicSpline(gs, P, bc_type="periodic")
    # the records run from the timing line (trackspace knot 0), the route from its gate 0: find the line on the route
    K0 = np.array(A.ts_knots(bxml.parse(next(r for r in res if r.type == "TrackSpace").fragments[0].data()))["main"][0])
    fine = np.linspace(0, L, int(L * 4))
    s0 = float(fine[np.argmin(np.linalg.norm(cs(fine)[:, [0, 2]] - K0[[0, 2]], axis=1))])
    height = surface(res)
    m = s * Lt / L
    sel = np.where((m >= SURF_FROM) & (m <= SURF_TO))[0]
    sr = (s[sel] + s0) % L
    xyz = cs(sr)
    d1 = cs(sr, 1)
    t = d1[:, [0, 2]] / np.linalg.norm(d1[:, [0, 2]], axis=1, keepdims=True)
    side = np.stack([-t[:, 1], t[:, 0]], 1)                     # a horizontal normal (its side fixed below)
    ds = s[1] - s[0]
    xs = gaussian_filter1d(xyz[:, [0, 2]], 10.0 / ds, axis=0, mode="nearest")
    dx, dz = np.gradient(xs[:, 0], ds), np.gradient(xs[:, 1], ds)
    ddx, ddz = np.gradient(dx, ds), np.gradient(dz, ds)
    kh = (dx * ddz - dz * ddx) / np.maximum((dx * dx + dz * dz) ** 1.5, 1e-9)
    # the side the line bends towards: where the centre of the bend lies
    k_side = np.sign(np.einsum("ij,ij->i", np.stack([ddx, ddz], 1), side))
    y, yl, yr = [], [], []
    for p, nl in zip(xyz, side):
        y.append(height(p[0], p[2], p[1]))
        yl.append(height(*(p[[0, 2]] + HALF_W * nl), p[1]))
        yr.append(height(*(p[[0, 2]] - HALF_W * nl), p[1]))
    y, yl, yr = (np.array([np.nan if v is None else v for v in a]) for a in (y, yl, yr))
    for a in (y, yl, yr):
        ok = ~np.isnan(a)
        a[~ok] = np.interp(np.where(~ok)[0], np.where(ok)[0], a[ok])
    ys = gaussian_filter1d(y, 6.0 / ds, mode="nearest")
    grade = np.gradient(ys, ds)
    kv = gaussian_filter1d(np.gradient(grade, ds), 4.0 / ds, mode="nearest")     # + = a dip, - = a crest
    tilt = gaussian_filter1d((yl - yr) / (2 * HALF_W), 6.0 / ds, mode="nearest")  # + = the `side` normal's edge higher
    camber_in = tilt * k_side                                   # + = the inside of the bend higher: off-camber
    return sel, m[sel], np.abs(kh), grade, kv, camber_in, s0


def capacity(car, v, kh, grade, kv, camber_in, flat):
    """The car's longitudinal capacity (m/s^2) and its cornering speed cap (m/s) at speed v on this road (flat=True:
    the flat road the records were driven on)."""
    lat0 = np.interp(v, car.v, car.lat)
    mu0 = car.lat[0] / G
    if flat:
        w, off, gr = 1.0, 0.0, 0.0
    else:
        w = min(1.0, 1.0 + v * v * kv / (lat0 / mu0))             # crests take load; dips are not counted
        off, gr = G * max(0.0, camber_in), G * grade
    lat_cap = lat0 * w
    need = v * v * kh + off
    ell = math.sqrt(max(0.0, 1.0 - (need / lat_cap) ** 2)) if need < lat_cap else 0.0
    a = min(float(np.interp(v, car.v, car.acc)), lat_cap * ell) - gr
    vmax = math.sqrt(max(lat_cap - off, 1e-3) / max(kh, 1e-6))
    return a, vmax


def main(src, dst, outj):
    e = Erp.read(src)
    res = e.resources
    sp = A.load_spline(bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data()))
    L = sp.main.L
    Lt = 5548.8                                                 # the trackspace line (builds/s117/taprogram.json)
    car = RL.car_envelope(res)[1]                               # overtake ERS: the most the car can do
    roads, out_rows, teams, n = {}, [], {}, 0
    for i, r in enumerate(res):
        if r.type != "VPTimes":
            continue
        B = A.vpt_parse(r.fragments[0].data())
        T = np.stack([x["t"] for x in B[0]["recs"]]).astype(float)
        npts = T.shape[1]
        ds = L / (npts - 1)
        s = (np.arange(npts - 1) + 0.5) * ds                    # segment middles
        if npts not in roads:
            roads[npts] = road(res, sp, Lt, s)
        sel, m, kh, grade, kv, cin, s0 = roads[npts]
        V = ds / np.diff(T, axis=1)
        Vn = V.copy()
        lo = sel[np.searchsorted(m, T9_SEARCH[0])]
        hi9 = sel[np.searchsorted(m, T9_SEARCH[1])]
        zend = sel[np.searchsorted(m, ZONE_END)]
        for j in range(len(V)):
            v = Vn[j]
            i0 = lo + int(np.argmin(v[lo:hi9]))
            k = i0
            while k < len(v) - 1 and k < sel[-1]:
                q = k - sel[0]
                vo0, vo1 = V[j, k], V[j, k + 1]
                af, _ = capacity(car, vo0, kh[q], 0.0, 0.0, 0.0, True)
                eff = min(1.0, max(0.0, (vo1 * vo1 - vo0 * vo0) / (2 * ds)) / max(af, 1e-3))  # its effort, at most the car's
                in_zone = k < zend
                ab, vmax = capacity(car, v[k], kh[q + 1], grade[q], kv[q], cin[q], not in_zone)
                nxt = math.sqrt(max(v[k] ** 2 + 2 * eff * max(ab, 0.0) * ds, 1.0))
                if in_zone:
                    nxt = min(nxt, vmax)
                if not in_zone and nxt >= vo1:
                    break                                       # met its old speed: unchanged from here
                v[k + 1] = min(vo1, nxt)
                k += 1
        changed = Vn < V - 1e-9
        Tn = np.concatenate([T[:, :1], T[:, :1] + np.cumsum(np.where(changed, ds / Vn, np.diff(T, axis=1)), 1)], 1)
        for x, t in zip(B[0]["recs"], Tn):
            x["t"] = t
        data = A.vpt_build(B)
        chk = A.vpt_parse(data)
        assert all(np.all(np.diff(x["t"]) > 0) for x in chk[0]["recs"])
        res[i] = A.replace_data(r, [data] + [f.data() for f in r.fragments[1:]])
        n += len(Tn)
        key = r.name.split("/ai/")[1].rsplit("/", 1)[0]
        mm = s * Lt / L
        def at(VV, x):
            return float(np.median([np.interp(x, mm, row) for row in VV]) * 3.6)
        teams[key] = {"lap_s_median_old_new": [round(float(np.median(T[:, -1])), 3), round(float(np.median(Tn[:, -1])), 3)],
                      "kph_median_at_m": {str(x): [round(at(V, x)), round(at(Vn, x))] for x in (3220, 3260, 3312, 3392)}}
    e.write(dst)
    sel, m, kh, grade, kv, cin, s0 = next(iter(roads.values()))
    prof = [{"m": round(float(x), 0), "radius_m": round(1 / max(a, 1e-5)), "grade_pct": round(g * 100, 1),
             "vertical_radius_m": (round(1 / b) if abs(b) > 1e-5 else None), "camber_to_inside_pct": round(c * 100, 1)}
            for x, a, g, b, c in zip(m, kh, grade, kv, cin) if 3150 <= x <= 3360][::2]
    rep = {"timing_line_on_route_m": round(s0, 1), "zone_m": [T9_SEARCH[0], ZONE_END], "records": n, "road": prof, "teams": teams}
    open(outj, "w").write(json.dumps(rep, indent=1) + "\n")
    k = "f1_2026_vehicle_package/mclaren"
    print(json.dumps(teams[k]))
    for p in prof[::3]:
        print(p)


if __name__ == "__main__":
    main(*sys.argv[1:])

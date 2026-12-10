"""Checks 1.1.10's pit road (pitroad.py) against 1.1.9 and EA's Bahrain.

  * only the collision, the track terrain's mesh (TerrainRes, its index buffer, vertex positions) and the
    pit-lane material changed;
  * along the AI pit route, from where it leaves the race track to where it rejoins: the surface is SDT+ (as
    Bahrain's pit lane); how much the road's shape loads or unloads the car (v^2 x the profile's curvature, 1 m
    smoothing; 100 km/h on the entry and exit roads, 80 km/h in the lane) is within Bahrain's: its pit lane for the
    lane, its exit road for the two roads (max and p95); the short bumps (under 2 m) are no worse than before;
  * the race track's own collision under the AI line is unchanged (heights and surfaces, the whole lap);
  * the drawn road follows the collision: drawn minus collision under the pit route keeps its 1.1.9 offset (p99
    within 1 cm, nowhere more than 2 cm: the two meshes are triangulated differently, and 1.1.9's own offset there
    ranges up to 3 cm);
  * no step at the road's edges: next to every moved collision vertex, unmoved ground (not a wall) within 0.3 m
    changes its height difference by at most 2 cm; a wall's foot beside the road is nowhere left more than 3 cm
    above the road (a gap under it);
  * the terrain mesh passes KMT's structural check (ranges, indices, tile bounds).

    python pitroad_check.py <1.1.9 bahrain24.erp> <1.1.10 bahrain24.erp> <bahrain_common.erp> <out.json>"""
import json
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

import common  # noqa: F401
from egoformats import bxml
from egoformats.erp import Erp
from egoformats.trn import TrackCollision
from kuwaitpkg import aigen as A

sys.path.insert(0, str(common.KMT / "tools" / "terraingen"))
from terraingen.verify import check as mesh_check, mesh_from_erp  # noqa: E402

SEP = {"entry road": (250, 418, 100), "pit lane": (420, 1064, 80), "exit road": (1064, 1255, 100)}
BAH = {"pit lane": (202.5, 868.5, 80), "exit road": (872.5, 1100, 100)}
EXPECTED = {"TRN~", "TerrainRes", "GfxBufferRes", "GfxMaterialRes"}


class Ground:
    def __init__(self, erp):
        self.res = erp.resources
        self.trn = TrackCollision.parse(next(r for r in self.res if r.type == "TRN~").fragments[0].data())
        T, ids, _ = self.trn.all_triangles()
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        fl = np.abs(n[:, 1]) / np.maximum(np.linalg.norm(n, axis=1), 1e-9) > 0.6
        self.T, self.ids = T[fl], np.asarray(ids).astype(str)[fl]
        self.kd = cKDTree(self.T.mean(1)[:, [0, 2]])
        self.sp = A.load_spline(bxml.parse(next(r for r in self.res if r.type == "AISplineData").fragments[0].data()))

    def hit(self, x, z, yref):
        best = None
        for j in self.kd.query_ball_point([x, z], 8.0):
            a, b, c = self.T[j]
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
            if best is None or abs(y - yref) < abs(best[0] - yref):
                best = (y, self.ids[j])
        return best

    def profile(self, gates, step=0.5):
        P = np.array([self.sp.pos[g] for g in gates])
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, [0, 2]], axis=0), axis=1))]
        ss = np.arange(0, s[-1], step)
        Q = np.stack([np.interp(ss, s, P[:, i]) for i in range(3)], 1)
        hs = [self.hit(q[0], q[2], q[1]) for q in Q]
        y = np.array([h[0] if h else np.nan for h in hs])
        sid = np.array([h[1] if h else "-" for h in hs])
        ok = ~np.isnan(y)
        return ss, Q, np.interp(ss, ss[ok], y[ok]), sid


def feel(ss, y, sec):
    ys = gaussian_filter1d(y, 1.0 / 0.5)
    ypp = np.gradient(np.gradient(ys, 0.5), 0.5)
    fine = y - gaussian_filter1d(y, 2.0 / 0.5)
    out = {}
    for name, (a, b, v) in sec.items():
        m = (ss >= a) & (ss <= b)
        g = np.abs((v / 3.6) ** 2 * ypp[m] / 9.81)
        out[name] = {"kph": v, "load_max_g": round(float(g.max()), 3), "load_p95_g": round(float(np.percentile(g, 95)), 3),
                     "load_rms_g": round(float(np.sqrt((g ** 2).mean())), 3),
                     "bumps_under_2m_std_mm": round(float(fine[m].std() * 1000), 2)}
    return out


def drawn_minus_collision(erp, Q, y, terrain="sepang_terrain"):
    """Drawn road (top render triangle within 0.3 m of the collision) minus collision, under each route point."""
    tname = next(r.name for r in erp.resources if r.type == "TerrainRes" and
                 r.name.endswith(terrain + ".idf?context=render"))
    m = mesh_from_erp(erp, tname.split(".idf")[0])
    tris = []
    for k in range(len(m.res.materials)):
        if not m.res.material_streams[k]:
            continue
        F = m.material_triangles(k)
        if len(F):
            tris.append(m.stream_group(k)["position"][F].astype(np.float64))
    T = np.concatenate(tris)
    kd = cKDTree(T.mean(1)[:, [0, 2]])
    out = np.full(len(Q), np.nan)
    for i, (q, yc) in enumerate(zip(Q, y)):
        best = None
        for j in kd.query_ball_point([q[0], q[2]], 6.0):
            a, b, c = T[j]
            v0, v1, v2 = (b - a)[[0, 2]], (c - a)[[0, 2]], np.array([q[0] - a[0], q[2] - a[2]])
            d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
            den = d00 * d11 - d01 * d01
            if abs(den) < 1e-12:
                continue
            u = (d11 * (v2 @ v0) - d01 * (v2 @ v1)) / den
            w = (d00 * (v2 @ v1) - d01 * (v2 @ v0)) / den
            if u < -1e-6 or w < -1e-6 or u + w > 1 + 1e-6:
                continue
            yy = a[1] + u * (b - a)[1] + w * (c - a)[1]
            if abs(yy - yc) < 0.3 and (best is None or yy > best):
                best = yy
        if best is not None:
            out[i] = best - yc
    return out, m


def main(a_p, b_p, bah_p, outj):
    a, b = Erp.read(a_p), Erp.read(b_p)
    A_ = {r.name: r for r in a.resources}
    B_ = {r.name: r for r in b.resources}
    changed = sorted(n for n in A_ if n in B_ and [f.data() for f in A_[n].fragments] != [f.data() for f in B_[n].fragments])
    types = sorted({B_[n].type for n in changed})
    mats = [n.rsplit("/", 1)[-1] for n in changed if B_[n].type == "GfxMaterialRes"]
    rep = {"changed": {"types": types, "n": len(changed), "materials": mats},
           "only_expected": set(A_) == set(B_) and set(types) <= EXPECTED and mats == ["sep_pitlane_a.material"]}

    ga, gb, gh = Ground(a), Ground(b), Ground(Erp.read(bah_p))
    ss, Q, ya, sa = ga.profile(ga.sp.pit.gates)
    _, _, yb, sb = gb.profile(gb.sp.pit.gates)
    sh, _, yh, _ = gh.profile(gh.sp.pit.gates)
    rep["feel"] = {"bahrain": feel(sh, yh, BAH), "1.1.9": feel(ss, ya, SEP), "1.1.10": feel(ss, yb, SEP)}
    road = (ss >= 250) & (ss <= 1143)
    rep["surface_on_pit_road"] = {"1.1.9": dict(zip(*np.unique(sa[road], return_counts=True))),
                                  "1.1.10": dict(zip(*np.unique(sb[road], return_counts=True)))}
    rep["surface_on_pit_road"] = {k: {str(x): int(n) for x, n in v.items()} for k, v in rep["surface_on_pit_road"].items()}
    # the race track under the AI line, the whole lap
    sm, _, ma, ia = ga.profile(ga.sp.main.gates, 1.0)
    _, _, mb, ib = gb.profile(gb.sp.main.gates, 1.0)
    rep["race_line_unchanged"] = {"max_height_change_mm": round(float(np.abs(mb - ma).max() * 1000), 2),
                                  "surfaces_changed": int((ia != ib).sum())}
    # drawn vs collision
    da, _ = drawn_minus_collision(a, Q, ya)
    db, mb_mesh = drawn_minus_collision(b, Q, yb)
    ok = road & ~np.isnan(da) & ~np.isnan(db)
    rep["drawn_minus_collision"] = {"points": int(ok.sum()),
                                    "1.1.9_mean_mm": round(float(np.mean(da[ok]) * 1000), 1),
                                    "1.1.10_mean_mm": round(float(np.mean(db[ok]) * 1000), 1),
                                    "change_max_mm": round(float(np.abs(db[ok] - da[ok]).max() * 1000), 1),
                                    "change_p99_mm": round(float(np.percentile(np.abs(db[ok] - da[ok]), 99) * 1000), 1)}
    # edge steps: unmoved ground vertices beside moved ones
    worst, wall_gap = 0.0, 0.0
    from egoformats.trn import WALL_MATERIALS
    for name, ca in ga.trn.cells.items():
        cb = gb.trn.cells[name]
        dy = cb.vertices[:, 1].astype(float) - ca.vertices[:, 1].astype(float)
        mv = np.abs(dy) > 1e-4
        if not mv.any() or mv.all():
            continue
        wall_t = np.isin(ca.surface_ids.astype(str), list(WALL_MATERIALS))
        wall_v = np.zeros(len(dy), bool)
        wall_v[np.unique(ca.triangles[wall_t])] = True
        V = ca.vertices.astype(float)
        kd = cKDTree(V[mv][:, [0, 2]])
        um = np.nonzero(~mv)[0]
        d, j = kd.query(V[um][:, [0, 2]], distance_upper_bound=0.3)
        near = np.isfinite(d)
        near[near] &= np.abs(V[um][near, 1] - V[mv][j[near], 1]) < 0.3
        if not near.any():
            continue
        uu, jj = um[near], j[near]
        g = ~wall_v[uu]
        if g.any():
            worst = max(worst, float(np.abs(dy[mv][jj[g]]).max()))
        w = wall_v[uu]
        if w.any():   # the wall's foot above the moved road
            gap = V[uu[w], 1] - (V[mv][jj[w], 1] + dy[mv][jj[w]])
            gap0 = V[uu[w], 1] - V[mv][jj[w], 1]
            opened = gap[(gap > 0) & (gap > gap0)]
            if len(opened):
                wall_gap = max(wall_gap, float(opened.max()))
    rep["edge_step_change_max_mm"] = round(worst * 1000, 1)
    rep["wall_foot_gap_max_mm"] = round(wall_gap * 1000, 1)
    errs = mesh_check(mb_mesh)
    rep["mesh_check_errors"] = errs[:10]

    fb, fa, fh = rep["feel"]["1.1.10"], rep["feel"]["1.1.9"], rep["feel"]["bahrain"]
    ok = {"only the collision, the terrain mesh and sep_pitlane_a changed": rep["only_expected"],
          "pit road all SDT+ (no PDT+), as Bahrain": "PDT+" not in rep["surface_on_pit_road"]["1.1.10"],
          "pit lane: road shape's load within Bahrain's pit lane (max, p95)":
              fb["pit lane"]["load_max_g"] <= fh["pit lane"]["load_max_g"] and fb["pit lane"]["load_p95_g"] <= fh["pit lane"]["load_p95_g"],
          "entry and exit roads: within Bahrain's exit road (max, p95)":
              all(fb[k]["load_max_g"] <= fh["exit road"]["load_max_g"] and fb[k]["load_p95_g"] <= fh["exit road"]["load_p95_g"]
                  for k in ("entry road", "exit road")),
          "short bumps no worse than 1.1.9 anywhere": all(fb[k]["bumps_under_2m_std_mm"] <= fa[k]["bumps_under_2m_std_mm"] for k in fb),
          "race track under the AI line unchanged": rep["race_line_unchanged"]["max_height_change_mm"] < 0.5 and
              rep["race_line_unchanged"]["surfaces_changed"] == 0,
          "drawn road follows the collision (offset kept: p99 <= 1 cm, max <= 2 cm)":
              rep["drawn_minus_collision"]["change_p99_mm"] <= 10 and rep["drawn_minus_collision"]["change_max_mm"] <= 20,
          "no step at the road's edges (ground <= 2 cm; no wall foot left > 3 cm above the road)":
              rep["edge_step_change_max_mm"] <= 20 and rep["wall_foot_gap_max_mm"] <= 30,
          "terrain mesh structurally sound": not errs}
    rep["gates"] = ok
    for k, v in ok.items():
        print("PASS" if v else "FAIL", k)
    open(outj, "w").write(json.dumps(rep, indent=1, default=str) + "\n")
    print(json.dumps({k: rep[k] for k in ("feel", "race_line_unchanged", "drawn_minus_collision",
                                          "edge_step_change_max_mm", "wall_foot_gap_max_mm", "surface_on_pit_road")}, indent=1, default=str))
    sys.exit(0 if all(ok.values()) else 1)


if __name__ == "__main__":
    main(*sys.argv[1:5])

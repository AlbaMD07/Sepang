"""Checks 1.1.11's rubbered line (trackinfo.py) against 1.1.10 and EA's Bahrain, and reports the race track's drawn
surface against its collision.

Gates:
  * only the track-info texture's image and the tod trackinfotex changed;
  * the TGA copy is the texture's image: BC7 error p99 <= 10 levels (EA Bahrain's own copies differ by p99 7-8,
    p99.9 13-15, max 28: one image, BC7-encoded);
    G (grain) is 1.1.10's; A = max(R, 105);
  * read through each track's own mesh uv1 against its own AI line, as EA's Bahrain: R by distance from the line
    within 30 levels of Bahrain's median in every bin (fast and slow corners); under the line (< 1 m) mean >= 240;
    off the line (> 5 m) mean <= 15; the lap rubbered (10 m stretches whose R under the line >= 204) >= 90%.
Report only (no gate): the drawn race surface minus its collision across the width (5 lanes, every 2 m), with the
largest places listed; anything found is shown to the user before any fix.

    python trackinfo_check.py <1.1.10 bahrain24.erp> <1.1.11 bahrain24.erp> <bahrain_common.erp> <out.json>"""
import json
import sys

import numpy as np
from scipy.spatial import cKDTree

import common  # noqa: F401
import trackinfo as TI
import pitroad as PR
import pitroad_check as PC
from pitroad_check import Ground
from egoformats import bxml
from egoformats.erp import Erp

BINS = [(0, 0.5), (0.5, 1), (1, 1.5), (1.5, 2), (2, 2.5), (2.5, 3), (3, 4), (4, 5), (5, 7), (7, 10)]
EXPECTED = {TI.TEX + ".image", TI.TGA}


def read_through_mesh(e, R, terrain, mat):
    line, v = TI.racing_line(e)
    xz, row, col, _ = TI.mesh_samples(e, terrain, mat, per_m2=0.05, seed=1)
    d, j = cKDTree(line).query(xz)
    r = R[row, col].astype(float)
    out = {}
    for cls, sel in (("fast", v[j] > 150), ("slow", v[j] <= 125)):
        out[cls] = [float(np.median(r[sel & (d >= a) & (d < b)])) if (sel & (d >= a) & (d < b)).sum() > 50 else None
                    for a, b in BINS]
    on = d < 0.5
    st = (j[on] * 0.1 // 10).astype(int)
    med = np.array([np.median(r[on][st == k]) for k in np.unique(st)])
    out.update(on_line_mean=round(float(r[d < 1].mean()), 1), off_line_mean=round(float(r[d > 5].mean()), 1),
               lap_rubbered=round(float((med >= 204).mean()), 3))
    return out


def drawn_report(e, terrain=TI.TERRAIN):
    doc = bxml.parse(next(r for r in e.resources if r.type == "AISplineData").fragments[0].data())
    G = PR.gates(doc)
    g = Ground(e)
    race = PR.Race(G, list(g.sp.main.gates), g.T[g.ids == "RMBL"].mean(1)[:, [0, 2]])
    idx = np.arange(0, len(race.P), 4)                              # every 2 m
    Q, y, where = [], [], []
    for f in (-0.9, -0.45, 0.0, 0.45, 0.9):
        for i in idx:
            lo, hi = race.left[i], race.right[i]
            lat = (lo + hi) / 2 + f * (hi - lo) / 2
            p = race.P[i] + race.sign * lat * race.rv[i]
            h = g.hit(p[0], p[2], race.P[i][1])
            if h is None or h[1] not in ("SDT+", "MKNG", "RMBL"):
                continue
            Q.append([p[0], h[0], p[2]]); y.append(h[0]); where.append((float(race.ss[i]), f, h[1]))
    Q, y = np.array(Q), np.array(y)
    dm, _ = PC.drawn_minus_collision(e, Q, y, terrain)
    ok = ~np.isnan(dm)
    a = np.abs(dm[ok]) * 1000
    w = [where[k] for k in np.flatnonzero(ok)]
    top = np.argsort(-a)[:12]
    rep = {"points": int(len(Q)), "found": int(ok.sum()), "abs_mm_p50": round(float(np.median(a)), 1),
           "abs_mm_p99": round(float(np.percentile(a, 99)), 1), "abs_mm_max": round(float(a.max()), 1),
           "over_20mm": int((a > 20).sum()), "over_50mm": int((a > 50).sum()),
           "worst": [{"s": round(w[k][0], 1), "lane": w[k][1], "surface": w[k][2],
                      "drawn_minus_collision_mm": round(float(dm[ok][k] * 1000), 1)} for k in top]}
    return rep


def main(a_p, b_p, bah_p, outj):
    a, b, bah = Erp.read(a_p), Erp.read(b_p), Erp.read(bah_p)
    A_, B_ = {r.name: r for r in a.resources}, {r.name: r for r in b.resources}
    changed = {n for n in A_ if n in B_ and [f.data() for f in A_[n].fragments] != [f.data() for f in B_[n].fragments]}
    gates, rep = {}, {"changed": sorted(changed)}
    gates["only the map changed"] = changed == EXPECTED and set(A_) == set(B_)
    tex, tga, old = TI.decode(b), TI.tga(b), TI.decode(a)
    diff = np.abs(tex.astype(int) - tga.astype(int))
    rep["tex_vs_tga_p99_p999_max"] = [int(np.percentile(diff, q)) for q in (99, 99.9, 100)]
    gates["TGA is the texture's image (BC7 error as EA's: p99 <= 10)"] = rep["tex_vs_tga_p99_p999_max"][0] <= 10
    gates["G kept"] = bool(np.array_equal(tga[..., 1], TI.tga(a)[..., 1]) or np.array_equal(tga[..., 1], old[..., 1]))
    gates["A = max(R,105)"] = bool(np.array_equal(tga[..., 3], np.maximum(tga[..., 0], 105)))
    bah_r = TI.decode(bah, "eaid://environment_package/tracks/bahrain/terrain/textures/bah_trackinfo_a_01_inf.tif")[..., 0]
    rep["bahrain"] = read_through_mesh(bah, bah_r, "bahrain_terrain", "bah_track_a_01_main.material")
    rep["sepang_1.1.10"] = read_through_mesh(a, old[..., 0], TI.TERRAIN, TI.MAT)
    rep["sepang_1.1.11"] = read_through_mesh(b, tex[..., 0], TI.TERRAIN, TI.MAT)
    E, S = rep["bahrain"], rep["sepang_1.1.11"]
    dev = [abs(x - y) for c in ("fast", "slow") for x, y in zip(E[c], S[c]) if x is not None and y is not None]
    rep["max_bin_deviation"] = max(dev)
    gates["profile as EA's (bins within 30)"] = max(dev) <= 30
    gates["under the line >= 240"] = S["on_line_mean"] >= 240
    gates["off the line <= 15"] = S["off_line_mean"] <= 15
    gates["lap rubbered >= 90%"] = S["lap_rubbered"] >= 0.9
    rep["drawn_vs_collision_report_only"] = drawn_report(b)
    rep["drawn_vs_collision_bahrain"] = drawn_report(bah, "bahrain_terrain")
    rep["gates"] = gates
    rep["pass"] = all(gates.values())
    json.dump(rep, open(outj, "w"), indent=1, default=float)
    print(json.dumps(rep, indent=1, default=float))
    return 0 if rep["pass"] else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:5]))

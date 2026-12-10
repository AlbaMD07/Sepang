"""Sepang 1.1.10: the pit road's tarmac as EA's stock pit lane: the surface it is, how bumpy it is, how it looks.

The user (10 Dec, 1.1.9): "replace the tarmac in the pitlane with the pitlane tarmac of stock tracks. Not only the
texture change but also how bumpy it feels", from leaving the race track to rejoining it.

Measured against EA's Bahrain (builds/s1110/NOTES.md):
  * surface: Sepang's pit road is PDT+; Bahrain has no PDT+ at all: its pit lane is SDT+, as its race track;
  * bumps (collision height along the AI pit route, wavelengths under 10 m / 2 m): entry road 43.7 / 5.2 mm,
    pit lane 9.5 / 1.9 mm, exit road 14.8 / 1.6 mm; Bahrain's pit lane 6.6 / 0.9 mm;
  * look: Bahrain draws its pit lane (bah_offtrack_a_01) with every parameter of its race track's material
    (bah_track_a_01_main), only the info map differs (no rubbered racing line). Sepang's pit road (sep_track_a, the
    run-off asphalt, the same EA textures as its race track) is tinted 1.0 / 0.91 against the race track's 0.65 and
    scales the tarmac's world-space detail at 0.3 against 0.5: a lighter, coarser grey than the track it leaves.

What this changes, only on the pit road (ZONE below: the pit surface within LANE_M of the AI pit route, never the
race track, i.e. nothing inside the track limits):
  1. collision surface: the pit road's PDT+ triangles become SDT+ (the cell's own SDT+ slot, or the PDT+ slot renamed
     when every PDT+ triangle of the cell is in the zone, or a free trailing slot);
  2. collision heights: the pit road's vertices go onto a local-plane fit (Gaussian-weighted least squares, SIGMA_M)
     of the road itself, so slopes, camber and the road's shape longer than ~10 m are kept and the short bumps go;
     blended to nothing over EDGE_M at the zone's edge and over JOIN_M from the race track, so no seam or step;
  3. the drawn road: its vertices (asphalt, lines, decals lying on it) move by the same amount, so the cars sit on
     what is drawn; the pit road's run-off asphalt triangles are drawn with sep_pitlane_a (the same shader, textures
     and vertices: Sepang's own pit-lane material) whose tints and scales are set to the race track material's
     values, as EA's pit lane does. Darker grey, not desaturated (a grey tint on a grey asphalt).

The collision cells are version 0x20002 (no leaf heights), patched in place: vertex y, the cell bbox's y, triangle
material slots and the 8 surface ids. Sizes and the xz quadtree are unchanged.

    python pitroad.py <in bahrain24.erp> <out bahrain24.erp> <report.json>"""
import json
import struct
import sys

import numpy as np
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.spatial import cKDTree

import common  # noqa: F401
from egoformats import bxml
from egoformats.erp import Erp
from egoformats.material import Material
from egoformats.terrain import encode_stream
from egoformats.trn import HEADER_SIZE, Jpak, TrackCollision
from kuwaitpkg import aigen as A

sys.path.insert(0, str(common.KMT / "tools" / "terraingen"))
from terraingen.verify import mesh_from_erp  # noqa: E402

CELL = 0.25          # raster, m
SIGMA_M = float(__import__("os").environ.get("PITROAD_SIGMA", "2.0"))   # local-plane fit Gaussian
GROW_M = 1.5         # the fields reach this far past the zone's raster, so the road's own edge vertices move fully
GORE_RINGS, GORE_M, GORE_INSIDE_M = 2, 8.0, 1.0   # the split's and merge's gore (drawn only; see below)
FEATHER_M = 3.0      # the ground beside the road (white lines, grass, run-off) follows it, fading out over this
NEAR_ROAD_M = 0.5    # ... only ground within this of the road's height (never a bridge deck or a roof above it)
SNAP_M = 0.02        # a vertex within this (xz and y) of a moved road vertex moves with it: no crack, no step
JOIN_M = 1.0         # blend from the race track's limits (sideways)
LONG_M = float(__import__("os").environ.get("PITROAD_LONG", "8.0"))   # the profile along the road (8 m: entry road inside EA's spread)
RAMP_S = 3.0         # ... blended in over this from where the pit road leaves the race track and out where it rejoins
RACE_MARGIN = 0.3    # beyond the track limits before anything is touched
LANE_M = 25.0        # pit surface within this of the AI pit route (the lane and the boxes; not the paddock)
PIT_S0 = 150.0       # pit route metres before which the route is on the race track
ENTRY_EXIT = ((PIT_S0, 420.0), (1000.0, 1e9))   # where the pit road is SDT+ too (entry and exit roads)
ROAD_IDS = ("PDT+", "SDT+")
RENDER_FROM, RENDER_TO = "sep_track_a.material", "sep_pitlane_a.material"
LOOK = ("me_roughTintColour", "me_smoothTintColour", "me_tarmacWSMScale", "me_wetWSMScale")
TRACK_MAT = "sep_maintrack_a.material"


def gates(doc):
    """{id: (pos, normal, left_limit, right_limit)} of the AI spline's gates."""
    out = {}
    for g in doc.root.find("gates").elements("gate"):
        p = dict(g.find("position").attrs)
        n = dict(g.find("normal").attrs)
        lim = {w.get("type"): float(w.get("length")) for w in g.find("waypoints").elements("waypoint")}
        out[int(g.get("id"))] = (np.array([float(p["x"]), float(p["y"]), float(p["z"])]),
                                 np.array([float(n["x"]), float(n["y"]), float(n["z"])]),
                                 lim.get("left_track_limit", -6.0), lim.get("right_track_limit", 6.0))
    return out


def dense(points, step=0.25):
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points[:, [0, 2]], axis=0), axis=1))]
    ss = np.arange(0, s[-1], step)
    return ss, np.stack([np.interp(ss, s, points[:, i]) for i in range(points.shape[1])], 1)


class Race:
    """Inside the race track's limits (left/right track limit waypoints of the main gates), with the lateral sign
    checked against the kerbs (RMBL) the collision puts just outside them."""

    def __init__(self, G, main_gates, kerbs):
        R = np.array([np.r_[G[g][0], G[g][1], G[g][2], G[g][3]] for g in main_gates + main_gates[:1]])
        self.ss, D = dense(R, 0.5)
        self.P = D[:, 0:3]
        nv = D[:, 3:6]
        self.left, self.right = D[:, 6], D[:, 7]
        rv = np.stack([nv[:, 0], np.zeros(len(nv)), nv[:, 2]], 1)   # the gate normal lies across the track
        self.rv = rv / np.linalg.norm(rv, axis=1, keepdims=True)
        self.kd = cKDTree(self.P[:, [0, 2]])
        inside = {}
        for sign in (1.0, -1.0):
            self.sign = sign
            inside[sign] = float(np.mean(self.outside(kerbs) < -0.3))
        self.sign = min(inside, key=inside.get)
        self.kerbs_inside = inside

    def outside(self, xz):
        """Signed distance outside the limits (m, negative inside)."""
        d, j = self.kd.query(xz)
        lat = self.sign * ((xz[:, 0] - self.P[j, 0]) * self.rv[j, 0] + (xz[:, 1] - self.P[j, 2]) * self.rv[j, 2])
        return np.maximum(self.left[j] - lat, lat - self.right[j])


def cell_tris(c):
    V = c.vertices.astype(np.float64)
    return V, V[c.triangles]


def rasterise(T, lo, shape, H):
    """Height of the triangles (n,3,3) at the cell centres (nan elsewhere), written into H (nx, nz)."""
    for t in T:
        x, z = t[:, 0], t[:, 2]
        i0 = max(int(np.floor((x.min() - lo[0]) / CELL)), 0)
        i1 = min(int(np.ceil((x.max() - lo[0]) / CELL)), shape[0] - 1)
        j0 = max(int(np.floor((z.min() - lo[1]) / CELL)), 0)
        j1 = min(int(np.ceil((z.max() - lo[1]) / CELL)), shape[1] - 1)
        if i1 < i0 or j1 < j0:
            continue
        gx = lo[0] + (np.arange(i0, i1 + 1) + 0.5) * CELL
        gz = lo[1] + (np.arange(j0, j1 + 1) + 0.5) * CELL
        X, Z = np.meshgrid(gx, gz, indexing="ij")
        a, b, c = t
        v0, v1 = (b - a)[[0, 2]], (c - a)[[0, 2]]
        den = v0[0] * v1[1] - v0[1] * v1[0]
        if abs(den) < 1e-12:
            continue
        px, pz = X - a[0], Z - a[2]
        u = (px * v1[1] - pz * v1[0]) / den
        w = (v0[0] * pz - v0[1] * px) / den
        m = (u >= -1e-6) & (w >= -1e-6) & (u + w <= 1 + 1e-6)
        if m.any():
            y = a[1] + u * (b - a)[1] + w * (c - a)[1]
            sub = H[i0:i1 + 1, j0:j1 + 1]
            sub[m] = np.where(np.isnan(sub[m]), y[m], np.maximum(sub[m], y[m]))


def plane_fit(H, sigma_cells):
    """Gaussian-weighted local-plane fit of H (nan = no road) evaluated at every cell: the intercept."""
    W = (~np.isnan(H)).astype(np.float64)
    Y = np.nan_to_num(H)
    nx, nz = H.shape
    X, Z = np.meshgrid(np.arange(nx, dtype=np.float64), np.arange(nz, dtype=np.float64), indexing="ij")
    f = lambda a: gaussian_filter(a, sigma_cells, mode="constant", truncate=3.0)  # noqa: E731
    S0, Sx, Sz = f(W), f(W * X), f(W * Z)
    Sxx, Sxz, Szz = f(W * X * X), f(W * X * Z), f(W * Z * Z)
    Sy, Sxy, Szy = f(W * Y), f(W * X * Y), f(W * Z * Y)
    # centred at each cell: moments of (1, x - px, z - pz)
    cx, cz = Sx - X * S0, Sz - Z * S0
    cxx = Sxx - 2 * X * Sx + X * X * S0
    czz = Szz - 2 * Z * Sz + Z * Z * S0
    cxz = Sxz - X * Sz - Z * Sx + X * Z * S0
    cxy, czy = Sxy - X * Sy, Szy - Z * Sy
    M = np.stack([np.stack([S0, cx, cz], -1), np.stack([cx, cxx, cxz], -1), np.stack([cz, cxz, czz], -1)], -2)
    rhs = np.stack([Sy, cxy, czy], -1)
    ok = S0 > 1e-3
    out = np.full(H.shape, np.nan)
    M[~ok] = np.eye(3)
    rhs[~ok] = 0
    sol = np.linalg.solve(M, rhs[..., None])[..., 0]
    out[ok] = sol[..., 0][ok]
    return out


def main(src, dst, report):
    e = Erp.read(src)
    res = e.resources
    rep = {"constants": {"SIGMA_M": SIGMA_M, "GROW_M": GROW_M, "SNAP_M": SNAP_M, "LONG_M": LONG_M, "RAMP_S": RAMP_S, "JOIN_M": JOIN_M, "LANE_M": LANE_M, "CELL": CELL}}
    doc = bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data())
    sp = A.load_spline(doc)
    G = gates(doc)
    i_trn = next(i for i, r in enumerate(res) if r.type == "TRN~")
    jp = Jpak.parse(res[i_trn].fragments[0].data())
    trn = TrackCollision.parse(res[i_trn].fragments[0].data())

    # ---------------------------------------------------------------- the zone
    T_all, ids_all, _ = trn.all_triangles()
    ids_all = ids_all.astype(str)
    kerbs = T_all[ids_all == "RMBL"].mean(1)[:, [0, 2]]
    race = Race(G, list(sp.main.gates), kerbs)
    rep["race_limits_sign"] = {"sign": race.sign, "kerb_centroids_inside_limits": race.kerbs_inside}
    pq, Q = dense(np.array([sp.pos[g] for g in sp.pit.gates]), 0.5)
    kq = cKDTree(Q[:, [0, 2]])

    def in_zone(T, ids):
        c = T.mean(1)
        d, j = kq.query(c[:, [0, 2]])
        s = pq[j]
        road = np.isin(ids, ROAD_IDS)
        sdt_ok = np.zeros(len(c), bool)
        for a, b in ENTRY_EXIT:
            sdt_ok |= (s >= a) & (s <= b)
        kind = (ids == "PDT+") | ((ids == "SDT+") & sdt_ok)
        out = race.outside(c[:, [0, 2]])
        # nearer the pit route than the race track's edge (the pit wall lies between them)
        return road & kind & (d < LANE_M) & (s >= PIT_S0) & (out > RACE_MARGIN) & (d < out + 2.0) \
            & (np.abs(c[:, 1] - Q[j, 1]) < 3.0)

    zone_tris = []
    zmask = {}
    for name, c in trn.cells.items():
        V, T = cell_tris(c)
        m = in_zone(T, c.surface_ids.astype(str))
        zmask[name] = m
        if m.any():
            zone_tris.append(T[m])
    ZT = np.concatenate(zone_tris)
    rep["zone"] = {"collision_triangles": int(len(ZT)),
                   "area_m2": round(float(0.5 * np.linalg.norm(np.cross(ZT[:, 1] - ZT[:, 0], ZT[:, 2] - ZT[:, 0]),
                                                               axis=1).sum()), 1)}

    lo = ZT[:, :, [0, 2]].reshape(-1, 2).min(0) - 4 * SIGMA_M
    hi = ZT[:, :, [0, 2]].reshape(-1, 2).max(0) + 4 * SIGMA_M
    shape = tuple(np.ceil((hi - lo) / CELL).astype(int))
    H = np.full(shape, np.nan)
    rasterise(ZT, lo, shape, H)
    Fit = plane_fit(H, SIGMA_M / CELL)
    inside = ~np.isnan(H)
    gx = lo[0] + (np.arange(shape[0]) + 0.5) * CELL
    gz = lo[1] + (np.arange(shape[1]) + 0.5) * CELL
    GX, GZ = np.meshgrid(gx, gz, indexing="ij")
    out_race = race.outside(np.c_[GX.ravel(), GZ.ravel()]).reshape(shape)
    interp = lambda A_, xz: RegularGridInterpolator((gx, gz), A_, bounds_error=False, fill_value=0.0)(xz)  # noqa
    # the profile along the road: the fitted surface under the AI pit route, smoothed along it (LONG_M) between
    # where the pit road leaves the race track and where it rejoins; the change is the same across the road at
    # each station, so the camber is kept exactly, and it is blended in and out over RAMP_S at the two joins
    FitF0 = np.where(np.isnan(Fit), 0.0, Fit)
    on = interp(inside.astype(np.float64), Q[:, [0, 2]]) > 0.99
    on &= pq >= PIT_S0
    sa, sb = pq[on].min(), pq[on].max()
    # the race track's own heights under the route (never changed) are the smoothing's context at the joins
    Hall = np.full(shape, np.nan)
    rasterise(T_all[np.isin(ids_all, ROAD_IDS) & (np.abs(T_all.mean(1)[:, 1] - Q[kq.query(
        T_all.mean(1)[:, [0, 2]])[1], 1]) < 3.0)], lo, shape, Hall)
    hall = interp(np.where(np.isnan(Hall), 0.0, Hall), Q[:, [0, 2]])
    hok = interp((~np.isnan(Hall)).astype(np.float64), Q[:, [0, 2]]) > 0.99
    yc = np.where(on, interp(FitF0, Q[:, [0, 2]]), hall)
    good = on | hok
    yc = np.interp(pq, pq[good], yc[good])
    # least curvature with the race track's heights held: lam * |y''|^2 + |y - yc|^2 over the pit road's stations,
    # the two stations either side of it fixed (so it leaves and rejoins at the track's own height and slope)
    from scipy.sparse import diags
    from scipy.sparse.linalg import spsolve
    h = 0.5
    i0, i1 = int(np.searchsorted(pq, sa)), int(np.searchsorted(pq, sb, side="right"))
    a, b = max(i0 - 2, 0), min(i1 + 2, len(pq))
    y0 = yc[a:b]
    n = b - a
    D2 = diags([np.ones(n - 2), -2 * np.ones(n - 2), np.ones(n - 2)], [0, 1, 2], shape=(n - 2, n)).tocsc() / h ** 2
    lam = (LONG_M ** 4) / 4.0
    free = np.zeros(n, bool)
    free[i0 - a:i1 - a] = True
    Af = D2[:, free]
    Ax = D2[:, ~free]
    Msys = (lam * (Af.T @ Af) + diags(np.ones(free.sum()))).tocsc()
    rhs = y0[free] - lam * (Af.T @ (Ax @ y0[~free]))
    ys = yc.copy()
    seg = y0.copy()
    seg[free] = spsolve(Msys, rhs)
    ys[a:b] = seg
    shift_s = np.where((pq >= sa) & (pq <= sb), ys - yc, 0.0)
    _, jcell = kq.query(np.c_[GX.ravel(), GZ.ravel()])
    Shift = shift_s[jcell].reshape(shape)
    rep["profile"] = {"pit_s_from": round(float(sa), 1), "pit_s_to": round(float(sb), 1), "LONG_M": LONG_M,
                      "max_station_shift_mm": round(float(np.abs(shift_s).max() * 1000), 1)}
    Fit = Fit + Shift
    Wt = np.clip((out_race - RACE_MARGIN) / JOIN_M, 0, 1)
    Wt[~inside] = 0
    Delta = np.where(inside, Wt * (Fit - H), 0.0)
    # grow every field GROW_M past the zone (nearest road cell's value): vertices on the road's edge get the full change
    dist, (ni, nj) = distance_transform_edt(~inside, return_indices=True)
    grow = (dist * CELL <= GROW_M)
    def grown(A_):
        out = A_[ni, nj].copy()
        out[~grow] = np.nan if A_.dtype.kind == "f" else 0
        return out
    WtG = np.nan_to_num(grown(Wt))
    nearest = lambda A_, xz: A_[np.clip(((xz[:, 0] - lo[0]) / CELL).astype(int), 0, shape[0] - 1),  # noqa
                                np.clip(((xz[:, 1] - lo[1]) / CELL).astype(int), 0, shape[1] - 1)]
    FitF = np.nan_to_num(grown(Fit))
    # beside the road: the change fades out over FEATHER_M (and never reaches inside the race track's limits)
    fdist = dist * CELL
    band = (~inside) & (fdist <= FEATHER_M)
    DeltaF = np.where(inside, Delta, 0.0)
    DeltaF[band] = (Delta[ni, nj] * (1 - fdist / FEATHER_M) * np.clip((out_race - RACE_MARGIN) / JOIN_M, 0, 1))[band]
    Hnear = np.where(inside | band, H[ni, nj], np.nan)
    from egoformats.trn import WALL_MATERIALS
    rep["raster"] = {"cells": list(shape), "road_cells": int(inside.sum()),
                     "delta_mm": {"max_abs": round(float(np.abs(Delta).max() * 1000), 1),
                                  "p99_abs": round(float(np.percentile(np.abs(Delta[inside]), 99) * 1000), 1),
                                  "rms": round(float(np.sqrt((Delta[inside] ** 2).mean()) * 1000), 1)}}

    # ---------------------------------------------------------------- collision: heights and surface ids
    new_entries = []
    crep = {"cells_changed": 0, "vertices_moved": 0, "pdt_to_sdt": 0, "slot": {"reassigned": 0, "renamed": 0,
                                                                                "free_slot": 0}}
    moved_xz, moved_y, moved_dy = [], [], []
    for name, c in trn.cells.items():
        m = zmask[name]
        if not m.any():
            continue
        V = c.vertices.astype(np.float64)
        vz = np.unique(c.triangles[m])
        xz = V[vz][:, [0, 2]]
        w = nearest(WtG, xz)
        fit = interp(FitF, xz)
        dy = np.clip(np.where(w > 0, w * (fit - V[vz, 1]), 0.0), -0.25, 0.25)
        moved_xz.append(xz)
        moved_y.append(V[vz, 1])
        moved_dy.append(dy)
    moved_xz, moved_y, moved_dy = map(np.concatenate, (moved_xz, moved_y, moved_dy))
    kmv = cKDTree(moved_xz)
    crep["snapped_outside_zone"] = 0
    for name, blob in jp.entries:
        if name not in trn.cells:
            new_entries.append((name, blob))
            continue
        c = trn.cells[name]
        m = zmask[name]
        V = c.vertices.astype(np.float64)
        d, j = kmv.query(V[:, [0, 2]], distance_upper_bound=SNAP_M)
        hit = np.isfinite(d)
        hit[hit] &= np.abs(V[hit, 1] - moved_y[j[hit]]) < SNAP_M
        dy = np.zeros(len(V))
        dy[hit] = moved_dy[j[hit]]
        # ground beside the road, not a wall: the feathered change
        Tc = V[c.triangles]
        nrm = np.cross(Tc[:, 1] - Tc[:, 0], Tc[:, 2] - Tc[:, 0])
        steep = np.abs(nrm[:, 1]) / np.maximum(np.linalg.norm(nrm, axis=1), 1e-12) < 0.6
        wall_t = np.isin(c.surface_ids.astype(str), list(WALL_MATERIALS)) | steep
        wall_v = np.zeros(len(V), bool)
        wall_v[np.unique(c.triangles[wall_t])] = True
        zone_v = np.zeros(len(V), bool)
        if m.any():
            zone_v[np.unique(c.triangles[m])] = True
        cand = ~hit & ~zone_v & ~wall_v
        cand &= (V[:, 0] > lo[0]) & (V[:, 0] < hi[0]) & (V[:, 2] > lo[1]) & (V[:, 2] < hi[1])
        if cand.any():
            ci = np.nonzero(cand)[0]
            hn = nearest(Hnear, V[ci][:, [0, 2]])
            ok_ = ~np.isnan(hn) & (np.abs(V[ci, 1] - np.nan_to_num(hn)) < NEAR_ROAD_M)
            dy[ci[ok_]] = np.clip(nearest(DeltaF, V[ci[ok_]][:, [0, 2]]), -0.25, 0.25)
            crep["feathered"] = crep.get("feathered", 0) + int((np.abs(dy[ci[ok_]]) > 1e-6).sum())
        dy[np.abs(dy) < 1e-6] = 0
        if not dy.any() and not m.any():
            new_entries.append((name, blob))
            continue
        b = bytearray(blob)
        mv = np.nonzero(dy)[0]
        newy = (V[mv, 1] + dy[mv]).astype(np.float32)
        for k, vi in enumerate(mv):
            struct.pack_into("<f", b, HEADER_SIZE + 16 * int(vi) + 4, float(newy[k]))
        crep["vertices_moved"] += int(len(mv))
        zv = np.zeros(len(V), bool)
        zv[np.unique(c.triangles[m])] = True if m.any() else False
        crep["snapped_outside_zone"] += int((dy != 0)[~zv].sum())
        Vn = V.copy()
        Vn[mv, 1] = newy
        lo_y, hi_y = float(Vn[:, 1].min()) - 0.1, float(Vn[:, 1].max()) + 0.1
        bb = list(struct.unpack_from("<6f", b, 4))
        bb[1], bb[4] = min(bb[1], lo_y), max(bb[4], hi_y)
        struct.pack_into("<6f", b, 4, *bb)
        # surface ids
        mats = list(c.materials)
        sid = c.surface_ids.astype(str)
        pd = m & (sid == "PDT+")
        if pd.any():
            crep["pdt_to_sdt"] += int(pd.sum())
            slot_new = None
            used = set(c.tri_material.tolist())
            if "SDT+" in mats and mats.index("SDT+") in used:
                slot_new = mats.index("SDT+")
                crep["slot"]["reassigned"] += 1
            elif "SDT+" in mats:
                slot_new = mats.index("SDT+")
                crep["slot"]["reassigned"] += 1
            pslots = {int(s) for s in c.tri_material[pd]}
            all_pdt = (sid == "PDT+")
            if slot_new is None and (all_pdt == pd).all():
                for s in pslots:
                    mats[s] = "SDT+"
                crep["slot"]["renamed"] += 1
            elif slot_new is None:
                free = [k for k in range(8) if k not in used]
                assert free, f"{name}: no free surface slot"
                slot_new = free[0]
                for k in free:          # unused trailing slots repeat the last used id
                    mats[k] = "SDT+"
                crep["slot"]["free_slot"] += 1
            if slot_new is not None:
                to = HEADER_SIZE + 16 * len(c.vertices) + 2 * len(c.nodes)
                for t in np.nonzero(pd)[0]:
                    o = to + 4 * int(t)
                    b[o] = (b[o] & ~(7 << 2)) | (slot_new << 2)
            for k in range(8):
                b[80 + 4 * k:84 + 4 * k] = mats[k].encode("latin-1")
        crep["cells_changed"] += 1
        new_entries.append((name, bytes(b)))
    jp.entries = new_entries
    trn_bytes = jp.to_bytes()
    back = TrackCollision.parse(trn_bytes)
    T2, ids2, _ = back.all_triangles()
    assert len(T2) == len(T_all)
    ids2 = ids2.astype(str)
    zall = np.concatenate([zmask[n] for n in trn.cells])
    crep["check"] = {"pdt_left_in_zone": int(((ids2 == "PDT+") & zall).sum()),
                     "ids_changed_outside_zone": int(((ids2 != ids_all) & ~zall).sum()),
                     "max_xz_change": float(np.abs(T2[:, :, [0, 2]] - T_all[:, :, [0, 2]]).max()),
                     "max_y_change_m": round(float(np.abs(T2[:, :, 1] - T_all[:, :, 1]).max()), 4)}
    rep["collision"] = crep
    res[i_trn] = A.replace_data(res[i_trn], [trn_bytes])
    # the drawn road goes onto the new collision itself (keeping its offset to it), the ground beside on the feather
    Hnew = np.full(shape, np.nan)
    rasterise(T2[zall], lo, shape, Hnew)
    DeltaR = DeltaF.copy()
    okr = inside & ~np.isnan(Hnew)
    DeltaR[okr] = (Hnew - H)[okr]

    # ---------------------------------------------------------------- the drawn road
    by = {r.name: i for i, r in enumerate(res)}
    tname = next(r.name for r in res if r.type == "TerrainRes" and r.name.endswith("sepang_terrain.idf?context=render"))
    mesh = mesh_from_erp(e, tname.split(".idf")[0])
    t = mesh.res
    k_from = next(i for i, n in enumerate(t.materials) if n.endswith("/" + RENDER_FROM))
    k_to = next(i for i, n in enumerate(t.materials) if n.endswith("/" + RENDER_TO))
    gid = t.material_streams[k_from][0]
    assert t.material_streams[k_to][0] == gid, "the two materials must share their vertex group"
    # every drawn vertex (any group: asphalt, lines, decals) lying on the road surface in the zone moves with it
    roles = ("position", "normal", "tangent", "colour", "uv0", "uv1")
    rrep = {"vertices_moved": 0, "max_move_mm": 0.0}
    newpos_by = {}
    for g0, grp in mesh.groups.items():
        pos = grp["position"].astype(np.float64)
        xz = pos[:, [0, 2]]
        inz = np.nonzero((xz[:, 0] > lo[0]) & (xz[:, 0] < hi[0]) & (xz[:, 1] > lo[1]) & (xz[:, 1] < hi[1]))[0]
        h_here = nearest(np.where(np.isnan(Hnear), -1e9, Hnear), xz[inz])
        on = np.abs(pos[inz, 1] - h_here) < NEAR_ROAD_M
        idx = inz[on]
        dyr = np.clip(nearest(DeltaR, xz[idx]), -0.25, 0.25)
        newpos = pos.copy()
        newpos[idx, 1] += dyr
        newpos_by[g0] = newpos
        rrep["vertices_moved"] += int((np.abs(dyr) > 1e-5).sum())
        if len(dyr):
            rrep["max_move_mm"] = max(rrep["max_move_mm"], round(float(np.abs(dyr).max() * 1000), 1))
        g_streams = next(sl for sl in t.material_streams if sl and sl[0] == g0)
        pname = t.vb_names[g_streams[0]]
        pr = res[by[pname]]
        res[by[pname]] = A.replace_data(pr, [pr.fragments[0].data(),
                                             encode_stream("position", newpos.astype(np.float32))])
    newpos = newpos_by[gid]

    # material: the zone's run-off asphalt triangles drawn with the pit-lane material
    tor = t.tile_of_range()
    keyed = {}
    order_ib = sorted(range(len(t.ranges)), key=lambda i: t.ranges[i].index_start)
    sel_by = {}
    for i in order_ib:
        r = t.ranges[i]
        if r.material != k_from:
            continue
        loc = mesh.ib[r.index_start:r.index_start + r.index_count].reshape(-1, 3)
        cen = newpos[loc.astype(np.int64) + r.base_vertex].mean(1)
        sel = np.zeros(len(loc), bool)
        box = (cen[:, 0] > lo[0]) & (cen[:, 0] < hi[0]) & (cen[:, 2] > lo[1]) & (cen[:, 2] < hi[1])
        if box.any():
            ins = nearest(inside.astype(np.float64), cen[box][:, [0, 2]]) > 0
            near_road = np.abs(cen[box][:, 1] - interp(np.where(np.isnan(Fit), -1e9, FitF), cen[box][:, [0, 2]])) < 0.5
            sel[np.nonzero(box)[0]] = ins & near_road
        sel_by[i] = (loc, cen, sel)
    # the gore where the pit road leaves and rejoins (run-off asphalt on the track-limit line): drawn as the pit road
    # too, so its colour starts at the split: run-off triangles touching it (GORE_RINGS), near the route, not deep
    # inside the track's limits. Material only: their heights are the race track's and stay.
    key_of = lambda P: {tuple(np.round(p, 2)) for p in P}  # noqa: E731
    grew = 0
    for _ in range(GORE_RINGS):
        pts = set()
        for i, (loc, cen, sel) in sel_by.items():
            if sel.any():
                pts |= key_of(newpos[loc[sel].astype(np.int64).ravel() + t.ranges[i].base_vertex][:, [0, 2]])
        for i, (loc, cen, sel) in sel_by.items():
            cand = np.nonzero(~sel)[0]
            if not len(cand):
                continue
            d, jq = kq.query(cen[cand][:, [0, 2]])
            okc = (d < GORE_M) & (pq[jq] >= PIT_S0) & (race.outside(cen[cand][:, [0, 2]]) > -GORE_INSIDE_M)
            for c_ in cand[okc]:
                P = newpos[loc[c_].astype(np.int64) + t.ranges[i].base_vertex][:, [0, 2]]
                if key_of(P) & pts:
                    sel[c_] = True
                    grew += 1
    rrep["gore_triangles"] = grew
    moved = 0
    for i in order_ib:
        r = t.ranges[i]
        loc = mesh.ib[r.index_start:r.index_start + r.index_count].reshape(-1, 3)
        key = (r.material, r.base_vertex, int(tor[i]))
        if r.material == k_from:
            sel = sel_by[i][2]
            if sel.any():
                moved += int(sel.sum())
                keyed.setdefault((k_to, r.base_vertex, int(tor[i])), []).append(loc[sel])
            keyed.setdefault(key, []).append(loc[~sel])
        else:
            keyed.setdefault(key, []).append(loc)
    keyed = {k: np.concatenate(v) for k, v in keyed.items()}
    keyed = {k: v for k, v in keyed.items() if len(v)}
    ib_order = sorted(keyed)                                   # material-major, then base vertex, then tile
    start, pos_ib, ib_parts = {}, 0, []
    for k in ib_order:
        start[k] = pos_ib
        ib_parts.append(keyed[k].reshape(-1))
        pos_ib += keyed[k].size
    new_ib = np.concatenate(ib_parts).astype("<u2")
    assert len(new_ib) == len(mesh.ib)
    from egoformats.terrain import DrawRange
    ranges, tiles = [], t.tiles
    for ti, tl in enumerate(tiles):
        ks = sorted((k for k in keyed if k[2] == ti), key=lambda k: (k[0], k[1]))
        tl.first_range = tl.first_range2 = len(ranges)
        tl.range_count = len(ks)
        for k in ks:
            ranges.append(DrawRange(start[k], keyed[k].size, k[1], k[0], 0))
        # bounds follow the moved vertices
        if ks:
            V = np.concatenate([newpos_by[t.material_streams[k[0]][0]][keyed[k].astype(np.int64) + k[1]].reshape(-1, 3)
                                for k in ks if t.material_streams[k[0]]] or [np.zeros((0, 3))])
            if len(V):
                tl.bmin = (tl.bmin[0], min(tl.bmin[1], float(V[:, 1].min())), tl.bmin[2])
                tl.bmax = (tl.bmax[0], max(tl.bmax[1], float(V[:, 1].max())), tl.bmax[2])
    t.ranges = ranges
    rrep["triangles_to_pitlane_material"] = moved
    rrep["ranges"] = len(ranges)
    ti = by[tname]
    res[ti] = A.replace_data(res[ti], [t.to_bytes()] + [f.data() for f in res[ti].fragments[1:]])
    ibr = res[by[t.ib_name]]
    res[by[t.ib_name]] = A.replace_data(ibr, [ibr.fragments[0].data(), new_ib.tobytes()])

    # the pit-lane material's look: the race track material's tints and scales (EA's pit lane = its track's values)
    def mat(nm):
        i = next(i for i, r in enumerate(res) if r.type == "GfxMaterialRes" and r.name.endswith("/" + nm))
        return i, Material.parse(res[i].fragments[0].data())
    _, mt = mat(TRACK_MAT)
    ip, mp = mat(RENDER_TO)
    look = {}
    for p in mp.params:
        if p.name in LOOK:
            q = next(x for x in mt.params if x.name == p.name)
            n = max(1, p.type >> 16)
            old = struct.unpack_from(f"<{n}f", mp.cb, p.value_off)
            new = struct.unpack_from(f"<{n}f", mt.cb, q.value_off)
            struct.pack_into(f"<{n}f", mp.cb, p.value_off, *new)
            look[p.name] = {"was": [round(x, 4) for x in old], "now": [round(x, 4) for x in new]}
    res[ip] = A.replace_data(res[ip], [mp.to_bytes()] + [f.data() for f in res[ip].fragments[1:]])
    rrep["pitlane_material"] = look
    rep["render"] = rrep
    e.write(dst)
    json.dump(rep, open(report, "w"), indent=1, default=float)
    print(json.dumps(rep, indent=1, default=float))


if __name__ == "__main__":
    main(*sys.argv[1:4])

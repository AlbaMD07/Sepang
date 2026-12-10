"""Sepang 1.1.11: the race track's rubbered line, at EA's strength, along Sepang's own racing line.

    python tools/sepang/trackinfo.py <bahrain24.erp in> <bahrain24.erp out> <report.json> [preview.png]

The race asphalt (sep_maintrack_a) reads rubber (R), grain (G) and wetness mask (A) from a track-space map,
ast_trackinfo_a_01_inf.tif (16384 x 64, BC7, 5 mips), through the mesh's own uv1.zw. The tod
sepang_trackinfo.trackinfotex holds the same image as a TGA in EA's tracks (Bahrain's two copies are
identical). Sepang's map is not a line: under the AI line R is 121 on average and the share of the lap
rubbered (R >= 204) is 9% (Bahrain: 255 and 93%); off the line (> 5 m) it averages 79 (Bahrain 6), in
0/255 patches; and its TGA copy is a different image (R correlation 0.18).

This lays R from EA Bahrain's own profile (measured through Bahrain's mesh uv1 against Bahrain's AI line,
by distance and speed), at each texel's distance to Sepang's AI racing line, with a smooth jitter of the
distance that gives EA's spread. G is Sepang's own grain, kept. A = max(R, 105), as both maps. The texel
positions come from Sepang's mesh: the maintrack triangles are sampled densely and splatted through their
uv1, so the map lines up with what the game draws whatever the uv layout. Both copies get the one image.
Nothing else changes.
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d, distance_transform_edt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402,F401
sys.path.insert(0, str(common.KMT / "tools/terraingen"))
from egoformats.erp import Erp  # noqa: E402
from egoformats import bxml  # noqa: E402
from egoformats.texture import read_texture  # noqa: E402
from kuwaitpkg import aigen as A, aerozones as AZ  # noqa: E402
from kuwaitpkg.asphalt import bc7_chain, MIPS  # noqa: E402
from terraingen.verify import mesh_from_erp  # noqa: E402

TEX = "eaid://environment_package/tracks/sepang/terrain/textures/ast_trackinfo_a_01_inf.tif"
TGA = "eaid://environment_package/tracks/sepang/tod/sepang_trackinfo.trackinfotex"
TERRAIN, MAT = "sepang_terrain", "sep_maintrack_a.material"
W, H = 16384, 64
# EA Bahrain: median R by distance to the AI line (bin centres, m), fast (> 150 km/h) and slow (< 125 km/h)
# corners (tools/sepang/trackinfo_check.py measures it again on every build).
D_M = [0.0, 0.75, 1.25, 1.75, 2.25, 2.75, 3.5, 4.5]
R_FAST = [255, 255, 249, 164, 88, 38, 5, 0]
R_SLOW = [255, 255, 255, 228, 140, 75, 16, 0]
JITTER_M, JITTER_ALONG, JITTER_ACROSS = 0.32, 4.0, 2.0     # distance jitter sd (m), smoothing (columns, rows)
SAMPLE_M2 = 0.01                                           # one mesh sample per 0.01 m² (~9 per texel)
SEED = 11


def racing_line(e):
    sp = A.load_spline(bxml.parse(next(r for r in e.resources if r.type == "AISplineData").fragments[0].data()))
    s = np.arange(0, sp.main.L, 0.1)
    L = np.array([AZ.route_point(sp, x) for x in s])
    for k in (0, 2):
        L[:, k] = gaussian_filter1d(L[:, k], 30, mode="wrap")     # 3 m, as the calibration
    t = np.gradient(L[:, [0, 2]], axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    hd = np.unwrap(np.arctan2(t[:, 1], t[:, 0]))
    kap = gaussian_filter1d(np.gradient(hd, 0.1), 100, mode="wrap")
    v = np.minimum(330 / 3.6, np.sqrt(35.0 / np.maximum(np.abs(kap), 1e-6))) * 3.6
    return L[:, [0, 2]], v


def mesh_samples(e, terrain=TERRAIN, mat=MAT, per_m2=SAMPLE_M2, seed=0):
    n = next(r.name for r in e.resources if r.type == "TerrainRes" and r.name.endswith(terrain + ".idf?context=render"))
    m = mesh_from_erp(e, n.split(".idf")[0])
    k = [i for i, nm in enumerate(m.res.materials) if nm.endswith("/" + mat)][0]
    F = m.material_triangles(k)
    g = m.stream_group(k)
    X = g["position"][F].astype(float)
    U = g["uv1"][F][:, :, 2:4].astype(float)
    ok = np.ptp(U[:, :, 0], axis=1) < 0.25                         # no triangle across the seam
    X, U = X[ok], U[ok]
    area = 0.5 * np.linalg.norm(np.cross(X[:, 1] - X[:, 0], X[:, 2] - X[:, 0]), axis=1)
    cnt = np.maximum(1, np.ceil(area / per_m2)).astype(int)
    tri = np.repeat(np.arange(len(X)), cnt)
    rng = np.random.default_rng(seed)
    a, b = rng.random(len(tri)), rng.random(len(tri))
    f = a + b > 1
    a[f], b[f] = 1 - a[f], 1 - b[f]
    P = X[tri, 0] + a[:, None] * (X[tri, 1] - X[tri, 0]) + b[:, None] * (X[tri, 2] - X[tri, 0])
    UV = U[tri, 0] + a[:, None] * (U[tri, 1] - U[tri, 0]) + b[:, None] * (U[tri, 2] - U[tri, 0])
    col = (np.mod(UV[:, 0], 1) * W).astype(int) % W
    row = np.clip((UV[:, 1] * H).astype(int), 0, H - 1)
    return P[:, [0, 2]], row, col, int(ok.sum())


def decode(e, name=TEX):
    import texture2ddecoder as T
    h, d, _ = read_texture(e, name)
    return np.frombuffer(T.decode_bc7(d[:h.width * h.height], h.width, h.height), np.uint8).reshape(
        h.height, h.width, 4)[:, :, [2, 1, 0, 3]].copy()


def tga(e, name=TGA):
    t = next(r for r in e.resources if r.name == name).fragments[0].data()
    o = 18 + t[0]
    px = np.frombuffer(t[o:o + W * H * 4], np.uint8).reshape(H, W, 4)[:, :, [2, 1, 0, 3]]
    return px if t[17] & 0x20 else px[::-1].copy()


def profile(d, v):
    w = np.clip((175 - v) / 50, 0, 1)
    return (1 - w) * np.interp(d, D_M, R_FAST) + w * np.interp(d, D_M, R_SLOW)


def build(e):
    from scipy.spatial import cKDTree
    line, vline = racing_line(e)
    xz, row, col, ntri = mesh_samples(e)
    d, j = cKDTree(line).query(xz)
    idx = row * W + col
    n = np.bincount(idx, minlength=W * H)
    D = (np.bincount(idx, d, W * H) / np.maximum(n, 1)).reshape(H, W)
    V = (np.bincount(idx, vline[j], W * H) / np.maximum(n, 1)).reshape(H, W)
    hit = (n > 0).reshape(H, W)
    _, (ri, ci) = distance_transform_edt(~hit, return_indices=True)   # texels no triangle covers: nearest
    D, V = D[ri, ci], V[ri, ci]
    rng = np.random.default_rng(SEED)
    jit = gaussian_filter(rng.standard_normal((H, W)), (JITTER_ACROSS, JITTER_ALONG), mode="wrap")
    jit *= JITTER_M / jit.std()
    R = np.clip(np.round(profile(np.maximum(D + jit, 0), V)), 0, 255).astype(np.uint8)
    old = decode(e)
    rgba = old.copy()
    rgba[:, :, 0] = R
    rgba[:, :, 3] = np.maximum(R, 105)
    info = {"triangles": ntri, "samples": int(len(xz)), "texels_covered": round(float(hit.mean()), 4),
            "lap_m": round(len(line) * 0.1, 1)}
    return rgba, old, info


def patch(e, rgba):
    res = list(e.resources)
    i = next(i for i, r in enumerate(res) if r.name == TEX + ".image")
    hdr = res[i].fragments[0].data()
    chain = bc7_chain(rgba, MIPS)
    assert len(chain) == len(res[i].fragments[1].data()), "mip chain size differs"
    res[i] = A.replace_data(res[i], [hdr, chain])
    k = next(i for i, r in enumerate(res) if r.name == TGA)
    t = res[k].fragments[0].data()
    idl, w, h, desc = t[0], int.from_bytes(t[12:14], "little"), int.from_bytes(t[14:16], "little"), t[17]
    assert (w, h, t[16]) == (W, H, 32)
    px = rgba[..., [2, 1, 0, 3]]
    if not desc & 0x20:                       # bottom-up rows
        px = px[::-1]
    o = 18 + idl
    res[k] = A.replace_data(res[k], [t[:o] + np.ascontiguousarray(px, np.uint8).tobytes() + t[o + W * H * 4:]])
    e.resources = res


def main():
    src, dst, rep = sys.argv[1:4]
    e = Erp.read(src)
    rgba, old, info = build(e)
    patch(e, rgba)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    e.write(dst)
    info.update({"R_mean_old": round(float(old[..., 0].mean()), 1), "R_mean_new": round(float(rgba[..., 0].mean()), 1),
                 "G_kept": True, "A_rule": "max(R,105)"})
    if len(sys.argv) > 4:
        from PIL import Image
        Image.fromarray(np.vstack([old[:, :4096, 0], np.full((4, 4096), 128, np.uint8), rgba[:, :4096, 0]])).save(sys.argv[4])
    Path(rep).write_text(json.dumps(info, indent=1) + "\n")
    print(json.dumps(info))


if __name__ == "__main__":
    main()

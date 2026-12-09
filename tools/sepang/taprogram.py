"""Sepang's own track-acclimatisation programme (career practice), and the world layer that points to it.

Pajko's worlds have no `track_data` layer (GeneralTrackData -> trackAcclimatisation) and the file no `.taprogram`
(docs/PRACTICE_PROGRAMMES.md §3); every track built since KMT carries both. Made here from EA's Bahrain
(`wep/bahrain_common.erp`, the user's game files):

  programme   Bahrain's `bahrain.taprogram` (two programmes, practice_programmes_25 and _26, 15 corners each) re-filled
              with Sepang's 15 official turns, found on Sepang's own track-space line (`main`, knot 0 = the timing
              line; progressDelta = fraction of it from there, checked on Bahrain: every EA gate sits on a corner of
              Bahrain's line that way). Gates by EA's own pattern on Bahrain: one at the apex (the corner's peak
              curvature), one ~100 m before it at the turn-in and one 60-90 m after at the exit, where the
              neighbouring corner leaves 40 m of room; a sweeper over 150 m long (T3, T5, T6, T13; Bahrain's T12) has
              its apex gate at its curvature-weighted middle and the others 20 m outside its turn-in and turn-out. Speed window: EA's minimum 0.75 /
              optimum 0.90; the first corner's apex 0.85, as EA's Bahrain T1. Map marker: KMT's frame (route7.taprogram:
              the track-space bounding box x 1.02, screen x along world z, screen y along world x), which fits EA's
              Bahrain markers to ~3% of the map. DRS / straight-mode marker parameters: one per zone (Bahrain: 3 DRS
              zones -> 3, 4 straight-mode zones -> 4); Sepang has 2 DRS zones (Bahrain's first two values) and 4
              straight-mode zones (Bahrain's four).
  layer       Bahrain's `bahrain-track_data.layer` (one GeneralTrackData), renamed into Sepang's layer set and pointed
              at the programme; listed in `bahrain24_common.wep` after the ai layer, as in Bahrain's world.

The programme's own name is `kmt_sepang.taprogram`, so it cannot meet a stock resource of the same name.

    python taprogram.py <bahrain24.erp in> <bahrain_common.erp (EA)> <bahrain24.erp out> <out json>"""
import copy
import hashlib
import json
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d

import common as C  # noqa: F401
from egoformats import bxml
from egoformats.erp import Erp, Resource
from kuwaitpkg import aigen as A
from kuwaitpkg.assemble import pkg_bytes_fresh
from kuwaitpkg.pkgfmt import Pkg, Val

TA_NAME = "eaid://game_package/practice_programs/track_acclimatisation/kmt_sepang.taprogram"
LAYER = "eaid://environment_package/tracks/sepang/wep/sepang-track_data.layer"
WORLD = "eaid://environment_package/tracks/bahrain24/wep/bahrain24_common.wep"
AFTER = "eaid://environment_package/tracks/sepang/wep/sepang-ai.layer"
# Sepang's official turns on its own track-space line (metres from the timing line; L = 5,548.8 m), read off the
# line's curvature (work: + = right): R L R R L R R R L R R L R R L, as the circuit's turn plan.
TURNS = [("T1", 595, 755, "R"), ("T2", 755, 858, "L"), ("T3", 858, 1218, "R"), ("T4", 1565, 1648, "R"),
         ("T5", 1830, 2112, "L"), ("T6", 2112, 2308, "R"), ("T7", 2552, 2628, "R"), ("T8", 2672, 2738, "R"),
         ("T9", 3150, 3232, "L"), ("T10", 3262, 3362, "R"), ("T11", 3500, 3598, "R"), ("T12", 3822, 3934, "L"),
         ("T13", 3968, 4192, "R"), ("T14", 4192, 4290, "R"), ("T15", 5096, 5252, "L")]
ROOM = 40.0          # m between gates of neighbouring corners
BEFORE, AFTER_M = 100.0, 90.0


def line(res):
    ts = next(r for r in res if r.type == "TrackSpace")
    kn = A.ts_knots(bxml.parse(ts.fragments[0].data()))
    K = np.array(kn.get("maintrack") or kn["main"])
    seg = np.linalg.norm(np.diff(np.vstack([K, K[:1]]), axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    s = np.arange(0, cum[-1], 2.0)
    P = np.stack([np.interp(s, cum, np.r_[K[:, j], K[0, j]]) for j in (0, 1, 2)], 1)
    d = np.gradient(P[:, [0, 2]], axis=0)
    h = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    k = gaussian_filter1d(np.gradient(h) / 2.0, 5, mode="wrap")
    return K, s, P, k, float(cum[-1])


def gates(s, k, L):
    ks = gaussian_filter1d(k, 8, mode="wrap")                  # ~16 m: a plateau's middle, a hairpin's peak
    out = []
    for name, a, b, side in TURNS:
        w = (s >= a) & (s <= b)
        sign = 1 if side == "R" else -1
        assert np.median(np.sign(k[w])) == sign, (name, "turns the wrong way")
        kk = ks[w] * sign
        core = (s[w] >= a + 15) & (s[w] <= b - 15)              # the neighbours' curvature bleeds into the ends
        on = s[w][kk > 0.15 * kk[core].max()]
        if b - a > 150:                                          # a long sweeper: its curvature-weighted middle
            wt = np.clip(k[w] * sign, 0, None)
            apex = float(round(np.sum(s[w] * wt) / np.sum(wt) / 2.0) * 2.0)
        else:
            apex = float(s[w][core][np.argmax(kk[core])])
        out.append(dict(name=name, side=side, a=a, b=b, apex=apex, turn_in=float(on[0]), turn_out=float(on[-1]),
                        long=b - a > 150, peak_R=round(1 / kk[core].max(), 1)))
    for i, c in enumerate(out):
        prev_last = out[i - 1]["apex"] if i else -1e9            # gates never cross the neighbour's apex
        nxt_first = out[i + 1]["apex"] if i + 1 < len(out) else L + 1e9
        g = []
        e = c["turn_in"] - 20 if c["long"] else max(c["apex"] - BEFORE, c["turn_in"] - 30)
        if e - prev_last >= ROOM and c["apex"] - e >= 25:
            g.append(e)
        g.append(c["apex"])
        x = c["turn_out"] + 20 if c["long"] else min(c["apex"] + AFTER_M, c["turn_out"] + 30)
        if nxt_first - x >= ROOM and x - c["apex"] >= 25:
            g.append(x)
        c["gates_m"] = [round(v, 1) for v in g]
    for i in range(1, len(out)):                               # tidy: 40 m between neighbouring corners' gates
        if out[i]["gates_m"][0] - out[i - 1]["gates_m"][-1] < ROOM:
            a, b = out[i - 1], out[i]
            drop_b = lambda: len(b["gates_m"]) > 1 and b["gates_m"][0] != b["apex"]
            drop_a = lambda: len(a["gates_m"]) > 1 and a["gates_m"][-1] != a["apex"]
            if b["long"] and not a["long"] and drop_a():            # a sweeper keeps its turn-in gate
                a["gates_m"] = a["gates_m"][:-1]
            elif a["long"] and not b["long"] and drop_b():          # and its turn-out gate
                b["gates_m"] = b["gates_m"][1:]
            elif drop_b():
                b["gates_m"] = b["gates_m"][1:]
            elif drop_a():
                a["gates_m"] = a["gates_m"][:-1]
    return out


def program(d0: bytes, corners, K, s, P, L):
    doc = bxml.parse(d0)
    xz = K[:, [0, 2]]
    c, E = (xz.min(0) + xz.max(0)) / 2, float((xz.max(0) - xz.min(0)).max()) * 1.02
    ndrs = {"practice_programmes_25": 2, "practice_programmes_26": 4}
    for prog in doc.root.elements():
        mp = prog.find("DRSActivationSettings").find("MarkerParameters")
        keep = [(kk, v) for kk, v in mp.attrs if kk.startswith("offset_")][:ndrs[prog.name]]
        assert len(keep) == ndrs[prog.name], (prog.name, mp.attrs)
        mp.attrs = keep
        olds = prog.elements("Corner")
        tmpl = next(x for x in olds if len(x.elements("Apex")) == 2)
        ap0 = tmpl.elements("Apex")[1]
        out = []
        for i, cr in enumerate(corners):
            n = copy.deepcopy(tmpl)
            n.children = [ch for ch in n.children if not (ch.kind == "e" and ch.name == "Apex")]
            for ch in n.children:
                if ch.kind == "t":
                    ch.name = ch.name.replace(ch.name.strip(), str(i + 1), 1)
            aps = []
            for gm in cr["gates_m"]:
                ap = copy.deepcopy(ap0)
                ap.find("Position").set("progressDelta", f"{(gm / L) % 1:.6f}")
                ap.find("Speed").set("minimum", "0.750000")
                ap.find("Speed").set("optimum", "0.850000" if (i == 0 and gm == cr["apex"]) else "0.900000")
                aps.append(ap)
            ui = next(j for j, ch in enumerate(n.children) if ch.kind == "e" and ch.name == "UIMarker")
            n.children[ui:ui] = aps
            p = P[int(round(cr["apex"] / 2.0)) % len(P)]
            u = 0.5 + (p[2] - c[1]) / E, 0.5 + (p[0] - c[0]) / E
            n.find("UIMarker").find("Position").attrs = [("x", f"{u[0]:.6f}"), ("y", f"{u[1]:.6f}")]
            cr.setdefault("ui", [round(float(u[0]), 4), round(float(u[1]), 4)])
            out.append(n)
        first = next(i for i, ch in enumerate(prog.children) if ch is olds[0])
        oid = {id(x) for x in olds}
        rest = [ch for ch in prog.children if id(ch) not in oid]
        prog.children = rest[:first] + out + rest[first:]
    return doc


def main(src, bahrain_common, dst, outj):
    e = Erp.read(src)
    res = e.resources
    assert not any(r.type == "PracticeTA" for r in res) and not any(r.name == LAYER for r in res), "already there"
    B = {r.name: r for r in Erp.read(bahrain_common).resources}
    bta = B["eaid://game_package/practice_programs/track_acclimatisation/bahrain.taprogram"]
    blay = B["eaid://environment_package/tracks/bahrain/wep/bahrain-track_data.layer"]
    K, s, P, k, L = line(res)
    corners = gates(s, k, L)
    doc = program(bta.fragments[0].data(), corners, K, s, P, L)
    ta = Resource.like(TA_NAME, bta, [bxml.encode_stream(doc), bxml.string_stats(doc)])
    lp = Pkg.parse(blay.fragments[0].data())
    inst = lp.root.get("instances").items[0]
    inst.get("uniqueid").value = hashlib.md5(b"bahrain24:track_data$GeneralTrackData").digest()
    inst.get("overrides").get("GeneralTrackData").get("trackAcclimatisation").value = TA_NAME
    lay = Resource.like(LAYER, blay, [pkg_bytes_fresh(lp)])
    wi = next(i for i, r in enumerate(res) if r.name == WORLD)
    w = Pkg.parse(res[wi].fragments[0].data())
    items = w.root.get("layers").items
    at = next(i for i, v in enumerate(items) if str(v.value) == AFTER)
    items.insert(at + 1, Val.str(LAYER))
    res[wi] = Resource.like(WORLD, res[wi], [pkg_bytes_fresh(w)])
    li = next(i for i, r in enumerate(res) if r.name == AFTER)
    res.insert(li + 1, lay)
    ai = next(i for i, r in enumerate(res) if r.type == "AISplineData")
    res.insert(ai, ta)
    e.write(dst)
    xml = bxml.to_xml(doc)
    rep = {"line_m": round(L, 1), "programme": TA_NAME, "layer": LAYER, "world": WORLD,
           "corners": corners, "gates": sum(len(c["gates_m"]) for c in corners),
           "bahrain_gates": sum(len(x.elements("Apex")) for x in bxml.parse(bta.fragments[0].data()).root.elements()[0].elements("Corner")),
           "drs_markers": {"practice_programmes_25": 2, "practice_programmes_26": 4}}
    open(outj, "w").write(json.dumps(rep, indent=1) + "\n")
    open(dst + ".taprogram.xml", "w").write(xml)                   # beside the track file: EA-derived, out of git
    for c in corners:
        print(f"{c['name']:4s} {c['side']} R{c['peak_R']:6.1f} apex {c['apex']:6.0f}  gates {c['gates_m']}  ui {c['ui']}")
    print("gates", rep["gates"], "(Bahrain", rep["bahrain_gates"], ")")


if __name__ == "__main__":
    main(*sys.argv[1:])
